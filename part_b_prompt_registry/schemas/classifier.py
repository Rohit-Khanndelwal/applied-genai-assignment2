from typing import Literal
from pydantic import BaseModel, Field, model_validator
from .common import Priority
from .extractor import IncidentRecord


class RootCauseInput(BaseModel):
    incident: IncidentRecord
    evidence_notes: str = Field(default="", min_length=0, max_length=40000)


class RootCauseClassification(BaseModel):
    root_cause_category: Literal["software", "infrastructure", "configuration", "change", "security", "vendor", "human_error", "unknown"]
    confidence: float = Field(ge=0.0, le=1.0)
    priority: Priority
    escalation_team: str = Field(min_length=3, max_length=120)
    evidence: list[str] = Field(min_length=1, max_length=8)
    rationale: str = Field(min_length=20, max_length=1000)

    @model_validator(mode="after")
    def priority_requires_escalation(self):
        if self.priority in (Priority.P1, Priority.P2) and not self.escalation_team:
            raise ValueError("P1/P2 incidents require an escalation team")
        return self
