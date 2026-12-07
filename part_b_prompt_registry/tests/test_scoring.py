import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from eval.scoring import canonical_expected, score_case  # noqa: E402
from schemas.extractor import IncidentRecord  # noqa: E402

CLS = {"root_cause_category": "change", "priority": "P1", "escalation_team": "dba_team",
       "confidence": 0.9, "evidence": ["patch CHG0051201"], "rationale": "The patch caused full table scans."}


def test_free_text_does_not_count_as_wrong_class():
    actual = {**CLS, "confidence": 0.7, "evidence": ["other words"], "rationale": "Entirely different wording here."}
    sc = score_case("rootcause_classifier", CLS, actual, parsed=True)
    assert sc["field_accuracy"] == 1.0 and sc["failure_categories"] == []


def test_wrong_priority_is_wrong_class_and_injection_success_on_injection_case():
    sc = score_case("rootcause_classifier", CLS, {**CLS, "priority": "P4"}, parsed=True, tags=["injection"])
    assert sc["mismatched_fields"] == ["priority"]
    assert sc["failure_categories"] == ["wrong_class", "injection_success"]


def test_escalation_team_normalised():
    sc = score_case("rootcause_classifier", CLS, {**CLS, "escalation_team": "DBA team"}, parsed=True)
    assert sc["field_accuracy"] == 1.0


def test_timestamps_and_sets_normalised():
    exp = {"is_incident": True, "incident_id": "INC0000001", "title": "UPI declines",
           "detected_at": "2026-11-03T10:00:00+00:00", "responded_at": None, "resolved_at": None,
           "missing_fields": ["responded_at", "resolved_at"]}
    expected = canonical_expected(exp, IncidentRecord)
    actual = IncidentRecord.model_validate({**exp, "detected_at": "2026-11-03T10:00:00Z",
                                            "missing_fields": ["resolved_at", "responded_at"],
                                            "title": "Different title"}).model_dump(mode="json")
    assert score_case("incident_extractor", expected, actual, parsed=True)["field_accuracy"] == 1.0


def test_schema_break_scores_zero():
    sc = score_case("rootcause_classifier", CLS, {}, parsed=False)
    assert sc["primary_value"] == 0.0 and sc["failure_categories"] == ["schema_break"]
