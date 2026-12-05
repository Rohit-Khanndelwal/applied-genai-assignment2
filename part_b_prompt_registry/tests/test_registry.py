import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from registry import PromptRegistry


def test_four_prompts_and_version():
    reg = PromptRegistry(ROOT)
    prompts = dict(reg.list())
    assert len(prompts) == 4
    assert "rootcause_classifier" in prompts
    assert len(prompts["rootcause_classifier"]) >= 2


def test_golden_set_size_and_edge_cases():
    lines = [json.loads(line) for line in (ROOT / "data/golden_set.jsonl").read_text().splitlines() if line]
    assert len(lines) >= 20
    assert sum(line["category"] in ("edge", "adversarial", "out-of-scope", "missing") for line in lines) >= 4


def test_all_schemas_validate():
    reg = PromptRegistry(ROOT)
    for prompt_id, versions in reg.list():
        rp = reg.get(prompt_id, versions[-1])
        assert rp.input_schema is not None
        assert rp.output_schema is not None
