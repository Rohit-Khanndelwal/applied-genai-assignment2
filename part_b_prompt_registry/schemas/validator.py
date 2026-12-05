"""Prompt 3 - sla_policy_validator: incident + classification -> SLAAssessment."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

from .classifier import RootCauseClassification
from .common import Priority
from .extractor import IncidentRecord

RuleId = Literal["SLA-R1", "SLA-R2", "SLA-R3", "SLA-R4", "SLA-R5"]


class ValidatorInput(BaseModel):
    incident: IncidentRecord
    classification: RootCauseClassification
    sla_policy_version: str = Field(default="CLT-BNK-SLA-2026.1", pattern=r"^CLT-[A-Z]{3}-SLA-\d{4}\.\d+$")


class Violation(BaseModel):
    rule_id: RuleId
    severity: Literal["major", "minor"]
    detail: str = Field(min_length=10, max_length=300)


class SLAAssessment(BaseModel):
    priority: Priority
    response_minutes: int | None = Field(default=None, ge=0)
    resolution_minutes: int | None = Field(default=None, ge=0)
    response_sla_met: bool | None = None
    resolution_sla_met: bool | None = None
    bridge_sla_met: bool | None = None
    violations: list[Violation] = Field(default_factory=list, max_length=10)
    problem_record_required: bool
    rca_required: bool
    compliance_status: Literal["compliant", "compliant_with_observations", "breached", "insufficient_data"]
    notes: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def _business_rules(self) -> "SLAAssessment":
        majors = [v for v in self.violations if v.severity == "major"]
        # BR-V1: compliance status must agree with the violation list.
        if self.compliance_status == "compliant" and self.violations:
            raise ValueError("BR-V1: 'compliant' cannot carry violations")
        if self.compliance_status == "breached" and not majors:
            raise ValueError("BR-V1: 'breached' requires at least one major violation")
        if self.compliance_status == "compliant_with_observations" and (majors or not self.violations):
            raise ValueError("BR-V1: 'compliant_with_observations' means minor violations only")
        # BR-V2: P1/P2 incidents always require an RCA.
        if self.priority in (Priority.P1, Priority.P2) and not self.rca_required:
            raise ValueError("BR-V2: P1/P2 incidents always require an RCA")
        # BR-V3: a P1/P2 resolution breach must open a problem record.
        if (self.priority in (Priority.P1, Priority.P2) and self.resolution_sla_met is False
                and not self.problem_record_required):
            raise ValueError("BR-V3: P1/P2 resolution breach requires a problem record")
        # BR-V4: met/not-met flags need the underlying minutes.
        if self.response_sla_met is not None and self.response_minutes is None:
            raise ValueError("BR-V4: response_sla_met set without response_minutes")
        if self.resolution_sla_met is not None and self.resolution_minutes is None:
            raise ValueError("BR-V4: resolution_sla_met set without resolution_minutes")
        return self
