import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eval.metrics import macro_f1, rouge_l_f1


def test_macro_f1_accepts_iterators():
    assert macro_f1(iter(["a", "b"]), iter(["a", "b"])) == 1.0


def test_macro_f1_rejects_unequal_lengths():
    with pytest.raises(ValueError, match="same number of items"):
        macro_f1(["a"], ["a", "b"])


def test_rouge_l_f1_scores_ordered_overlap():
    assert rouge_l_f1("service was restored", "service was restored") == 1.0
    assert 0 < rouge_l_f1("service was restored", "service is restored") < 1.0


def test_rouge_l_f1_no_overlap_is_zero_not_error():
    assert rouge_l_f1("database failover", "vendor outage") == 0.0


def test_rouge_l_f1_handles_null_fields():
    assert rouge_l_f1(None, "owner team") == 0.0
    assert rouge_l_f1(None, None) == 1.0
    assert rouge_l_f1(["restart", None], "restart") > 0
