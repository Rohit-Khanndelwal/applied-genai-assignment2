import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eval.compare import load_runs


def _write_run(directory: Path, drop_case: bool = False) -> None:
    cases = [
        json.loads(line)
        for line in (ROOT / "data/golden_set.jsonl").read_text().splitlines()
        if line.strip()
    ]
    counts = Counter(
        prompt_id for case in cases for prompt_id in case.get("expected", {})
    )
    run_dir = directory / "qwen3-8b" / "20261206_complete"
    run_dir.mkdir(parents=True)
    summary = {
        "meta": {"provider": "ollama", "mode": "isolated", "n_cases": len(cases)},
        "summary": [
            {"prompt_id": prompt_id, "n_cases": count}
            for prompt_id, count in counts.items()
        ],
    }
    (run_dir / "summary.json").write_text(json.dumps(summary))
    rows = [
        {"prompt_id": prompt_id, "case_id": case["case_id"]}
        for case in cases
        for prompt_id in case.get("expected", {})
    ]
    if drop_case:
        rows.pop()
    (run_dir / "per_case.jsonl").write_text(
        "".join(json.dumps(row) + "\n" for row in rows)
    )


def test_load_runs_accepts_complete_current_golden_set(tmp_path):
    _write_run(tmp_path)

    runs = load_runs("isolated", tmp_path)

    assert len(runs) == 1


def test_load_runs_ignores_incomplete_per_case_logs(tmp_path):
    _write_run(tmp_path, drop_case=True)

    assert load_runs("isolated", tmp_path) == []
