from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from pydantic import BaseModel, Field, model_validator


class Environment(str, Enum):
    development = "development"
    staging = "staging"


class ExperimentPlan(BaseModel):
    service: str = Field(pattern=r"^[a-z][a-z0-9-]{2,40}$")
    environment: Environment
    scenario: str
    duration_seconds: int = Field(ge=10, le=1800)
    blast_radius_percent: int = Field(ge=1, le=25)
    rollback_command: str = Field(min_length=3)
    stop_conditions: list[str] = Field(min_length=1)
    approved_by: str | None = None

    @model_validator(mode="after")
    def approval_required(self):
        if self.environment == Environment.staging and not self.approved_by:
            raise ValueError("staging experiments require an approver")
        return self


class Observation(BaseModel):
    availability_percent: float = Field(ge=0, le=100)
    error_rate_percent: float = Field(ge=0, le=100)
    alert_fired: bool
    detection_seconds: int | None = Field(default=None, ge=0)
    recovered_within_seconds: int = Field(ge=0)


class ReportCard(BaseModel):
    service: str
    scenario: str
    executed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    resilience: str
    detection: str
    recovery: str
    verdict: str
    detection_seconds: int | None = None
    recovery_seconds: int
