from pydantic import BaseModel, Field


class RCAInput(BaseModel):
    incident_id: str = Field(pattern=r"^INC\d{7}$")
    title: str = Field(min_length=5, max_length=150)
    root_cause_category: str = Field(min_length=3, max_length=60)
    timeline_summary: str = Field(min_length=20, max_length=5000)
    corrective_actions: list[str] = Field(default_factory=list, max_length=10)


class RCAReport(BaseModel):
    executive_summary: str = Field(min_length=40, max_length=1000)
    impact: str = Field(min_length=20, max_length=1000)
    timeline_summary: str = Field(min_length=20, max_length=2000)
    root_cause: str = Field(min_length=20, max_length=1000)
    contributing_factors: list[str] = Field(min_length=1, max_length=10)
    corrective_actions: list[str] = Field(min_length=1, max_length=10)
    preventive_actions: list[str] = Field(min_length=1, max_length=10)
    follow_up_owner: str = Field(min_length=3, max_length=120)
