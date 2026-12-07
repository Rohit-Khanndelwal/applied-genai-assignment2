"""Run the full Part B cross-model evaluation with one command.

    python eval/run_all.py --hardware "Colab T4 16 GB; Ollama"
    python eval/run_all.py --resume            # skip runs that already completed (e.g. after a Colab disconnect)
    python eval/run_all.py --models qwen3-8b   # run a subset
"""
from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS = ("qwen3-8b", "deepseek-r1-distill-qwen-7b", "gpt-oss-20b")
RUNS = (
    ("cross-model", []),
    ("version-comparison", ["--prompt-id", "rootcause_classifier", "--prompt-version", "1.0.0"]),
)


def n_golden_cases() -> int:
    path = ROOT / "data" / "golden_set.jsonl"
    return sum(1 for line in path.read_text().splitlines() if line.strip())


def already_complete(model: str, tag: str) -> bool:
    """True if a finished run (summary.json written) exists for this model/tag on the current golden set."""
    n_cases = n_golden_cases()
    for summary in (ROOT / "eval" / "results" / model).glob(f"*_isolated_{tag}/summary.json"):
        meta = json.loads(summary.read_text()).get("meta", {})
        if meta.get("n_cases") == n_cases:
            return True
    return False


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the full Part B cross-model evaluation.")
    parser.add_argument(
        "--hardware",
        default=f"{platform.platform()}; accelerator unspecified",
        help="hardware description to record in each result",
    )
    parser.add_argument("--models", nargs="+", default=list(MODELS), choices=list(MODELS))
    parser.add_argument("--resume", action="store_true", help="skip model/run pairs that already completed")
    args = parser.parse_args()

    for model in args.models:
        for tag, extra in RUNS:
            if args.resume and already_complete(model, tag):
                print(f"[run_all] skip {model} {tag}: completed run found", flush=True)
                continue
            print(f"[run_all] start {model} {tag}", flush=True)
            subprocess.run(
                [sys.executable, str(ROOT / "eval" / "evaluate.py"), "--model", model,
                 "--tag", tag, "--hardware", args.hardware, *extra],
                cwd=ROOT,
                check=True,
            )

    subprocess.run(
        [sys.executable, str(ROOT / "eval" / "compare.py"), "--baseline", "qwen3-8b", "--candidate", "gpt-oss-20b"],
        cwd=ROOT,
        check=True,
    )


if __name__ == "__main__":
    main()
