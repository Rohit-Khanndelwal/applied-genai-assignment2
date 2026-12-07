import json
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from schemas.extractor import IncidentRecord
from schemas.validator import SLAAssessment


def test_incident_null_timestamp_must_be_declared_missing():
    cases = [
        json.loads(line)
        for line in (ROOT / "data/golden_set.jsonl").read_text().splitlines()
        if line.strip()
    ]
    incident = next(
        case["input"]["incident"]
        for case in cases
        if isinstance(case.get("input", {}).get("incident"), dict)
        and case["input"]["incident"].get("detected_at") is None
    )
    invalid = {**incident, "missing_fields": ["responded_at", "resolved_at"]}

    with pytest.raises(ValidationError, match="BR-E3"):
        IncidentRecord.model_validate(invalid)


def test_sla_compliant_status_cannot_include_violations():
    assessment = {
        "priority": "P3",
        "response_minutes": 10,
        "resolution_minutes": 60,
        "response_sla_met": True,
        "resolution_sla_met": True,
        "bridge_sla_met": True,
        "violations": [
            {"rule_id": "SLA-R1", "severity": "major", "detail": "Major response breach"}
        ],
        "problem_record_required": False,
        "rca_required": False,
        "compliance_status": "compliant",
        "notes": "",
    }

    with pytest.raises(ValidationError, match="BR-V1"):
        SLAAssessment.model_validate(assessment)
