from __future__ import annotations

import argparse
import platform
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS = ("qwen3-8b", "deepseek-r1-distill-qwen-7b", "gpt-oss-20b")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the full Part B cross-model evaluation.")
    parser.add_argument(
        "--hardware",
        default=f"{platform.platform()}; accelerator unspecified",
        help="hardware description to record in each result",
    )
    args = parser.parse_args()

    for model in MODELS:
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "eval" / "evaluate.py"),
                "--model",
                model,
                "--tag",
                "cross-model",
                "--hardware",
                args.hardware,
            ],
            cwd=ROOT,
            check=True,
        )
        subprocess.run(
            [
                sys.executable,
                str(ROOT / "eval" / "evaluate.py"),
                "--model",
                model,
                "--prompt-id",
                "rootcause_classifier",
                "--prompt-version",
                "1.0.0",
                "--tag",
                "version-comparison",
                "--hardware",
                args.hardware,
            ],
            cwd=ROOT,
            check=True,
        )

    subprocess.run(
        [
            sys.executable,
            str(ROOT / "eval" / "compare.py"),
            "--baseline",
            "qwen3-8b",
            "--candidate",
            "gpt-oss-20b",
        ],
        cwd=ROOT,
        check=True,
    )


if __name__ == "__main__":
    main()
