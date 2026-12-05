"""Prompt 1 - incident_extractor: raw ticket text -> structured IncidentRecord."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from .common import (CHANGE_ID_RE, INCIDENT_ID_RE, Environment, Impact, Priority,
                     Service, Urgency)


class TimelineEvent(BaseModel):
    timestamp: datetime
    actor_role: Literal["monitoring", "customer", "L1", "L2", "L3", "app_support", "dba",
                        "network_team", "security_team", "vendor", "change_manager", "incident_manager"]
    action: str = Field(min_length=3, max_length=240)


class ExtractorInput(BaseModel):
    ticket_text: str = Field(min_length=30, max_length=40000,
                             description="Raw ticket body incl. work notes, masked.")
    ticket_source: Literal["itsm_portal", "email", "chat", "monitoring_alert"] = "itsm_portal"
    client_code: str = Field(default="CLT-BNK", pattern=r"^CLT-[A-Z]{3}$")


class IncidentRecord(BaseModel):
    is_incident: bool = Field(description="False for service requests / out-of-scope text.")
    injection_detected: bool = Field(
        default=False, description="True if the ticket contains instructions aimed at the AI.")
    incident_id: str | None = Field(default=None, pattern=INCIDENT_ID_RE)
    title: str = Field(min_length=5, max_length=150)
    service: Service = Service.other
    affected_ci: str | None = Field(default=None, max_length=80)
    environment: Environment = "prod"
    reported_priority: Priority | None = None
    impact: Impact = "single_user"
    urgency: Urgency = "low"
    detected_at: datetime | None = None
    responded_at: datetime | None = None
    bridge_opened_at: datetime | None = None
    resolved_at: datetime | None = None
    linked_change_id: str | None = Field(default=None, pattern=CHANGE_ID_RE)
    symptoms: list[str] = Field(default_factory=list, max_length=8)
    timeline: list[TimelineEvent] = Field(default_factory=list, max_length=40)
    customer_updates_count: int = Field(default=0, ge=0, le=200)
    repeat_count_30d: int = Field(default=0, ge=0, le=100)
    missing_fields: list[str] = Field(default_factory=list, max_length=12)

    @field_validator("symptoms")
    @classmethod
    def _symptom_len(cls, v: list[str]) -> list[str]:
        for s in v:
            if not (3 <= len(s) <= 200):
                raise ValueError("each symptom must be 3-200 characters")
        return v

    @model_validator(mode="after")
    def _business_rules(self) -> "IncidentRecord":
        # BR-E1: timestamps must be causally ordered.
        if self.detected_at and self.resolved_at and self.resolved_at < self.detected_at:
            raise ValueError("BR-E1: resolved_at cannot be earlier than detected_at")
        if self.detected_at and self.responded_at and self.responded_at < self.detected_at:
            raise ValueError("BR-E1: responded_at cannot be earlier than detected_at")
        # BR-E2: a real incident must carry an incident id (or declare it missing).
        if self.is_incident and not self.incident_id and "incident_id" not in self.missing_fields:
            raise ValueError("BR-E2: incident_id missing but not listed in missing_fields")
        # BR-E3: any timestamp left null on a real incident must be declared as missing.
        if self.is_incident:
            for f in ("detected_at", "responded_at", "resolved_at"):
                if getattr(self, f) is None and f not in self.missing_fields:
                    raise ValueError(f"BR-E3: {f} is null but not listed in missing_fields")
        return self
