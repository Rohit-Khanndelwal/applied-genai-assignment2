#!/usr/bin/env python3
"""Re-score saved evaluation runs with the current scoring (eval/scoring.py) - no model calls.

    python eval/rescore.py                 # every run under eval/results/
    python eval/rescore.py --results DIR

Model outputs, schema validity, repair counts, latency and tokens are left exactly as recorded; only the
task metrics and failure categories are recomputed. The original files are kept once as
per_case.v1.jsonl / summary.v1.json so the change is auditable.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from eval.scoring import canonical_expected, score_case, summarise_task  # noqa: E402
from registry import PromptRegistry  # noqa: E402

CSV_KEYS = ["prompt_id", "version", "model", "n_cases", "schema_valid_first_pass", "schema_valid_after_repair",
            "primary_metric", "primary_value", "latency_p50_s", "latency_p95_s", "avg_input_tokens",
            "avg_output_tokens", "est_cost_usd_total"]


def rescore_run(run_dir: Path, golden: dict, registry: PromptRegistry) -> bool:
    per_case_path, summary_path = run_dir / "per_case.jsonl", run_dir / "summary.json"
    if not (per_case_path.exists() and summary_path.exists()):
        return False
    for src, backup in ((per_case_path, "per_case.v1.jsonl"), (summary_path, "summary.v1.json")):
        if not (run_dir / backup).exists():
            shutil.copy2(src, run_dir / backup)
    rows = [json.loads(line) for line in per_case_path.read_text().splitlines() if line.strip()]
    summary = json.loads(summary_path.read_text())
    by_prompt: dict[tuple, list] = {}
    for r in rows:
        case = golden.get(r["case_id"], {})
        schema = registry.get(r["prompt_id"], r["version"]).output_schema
        expected = canonical_expected(case.get("expected", {}).get(r["prompt_id"], r["expected"]), schema)
        parsed = bool(r.get("after_repair_valid"))
        sc = score_case(r["prompt_id"], expected, r.get("actual") or {}, parsed,
                        tags=case.get("tags", []), call_error=r.get("call_error"))
        r.update(sc, expected=expected, tags=case.get("tags", []))
        by_prompt.setdefault((r["prompt_id"], r["version"]), []).append(r)
    for s in summary["summary"]:
        group = by_prompt.get((s["prompt_id"], s["version"]), [])
        if not group:
            continue
        primary, value, extra = summarise_task(s["prompt_id"], group)
        for stale in ("accuracy", "macro_f1", "rouge_l_f1", "rule_violation_count"):
            s.pop(stale, None)
        s.update(primary_metric=primary, primary_value=value, **extra)
    per_case_path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    summary_path.write_text(json.dumps(summary, indent=2))
    (run_dir / "summary.csv").write_text(
        ",".join(CSV_KEYS) + "\n"
        + "\n".join(",".join(str(s.get(k)) for k in CSV_KEYS) for s in summary["summary"]) + "\n")
    return True


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=str(ROOT / "eval" / "results"))
    args = ap.parse_args()
    golden = {c["case_id"]: c for c in
              (json.loads(line) for line in (ROOT / "data" / "golden_set.jsonl").read_text().splitlines() if line.strip())}
    registry = PromptRegistry(ROOT)
    done = [d for d in sorted(Path(args.results).glob("*/*")) if d.is_dir() and rescore_run(d, golden, registry)]
    for d in done:
        print(f"rescored {d.relative_to(Path(args.results))}")
    print(f"{len(done)} run(s) rescored")


if __name__ == "__main__":
    main()
