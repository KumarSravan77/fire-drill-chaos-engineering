from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from pydantic import BaseModel, Field, model_validator


class EKSAction(str, Enum):
    pod_delete = "pod-delete"
    cpu_stress = "pod-cpu-stress"
    network_latency = "pod-network-latency"


class RunState(str, Enum):
    proposed = "proposed"
    approved = "approved"
    running = "running"
    completed = "completed"
    stopped = "stopped"
    failed = "failed"


class EKSExperimentSpec(BaseModel):
    requester: str = Field(min_length=2, max_length=80)
    service: str = Field(pattern=r"^[a-z][a-z0-9-]{2,50}$")
    environment: str = Field(pattern=r"^(development|staging)$")
    account_id: str = Field(pattern=r"^\d{12}$")
    region: str = Field(pattern=r"^[a-z]{2}(?:-gov)?-[a-z]+-\d$")
    cluster: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,99}$")
    namespace: str = Field(pattern=r"^[a-z0-9](?:[-a-z0-9]*[a-z0-9])?$")
    label_selector: str = Field(min_length=3, max_length=200)
    kubernetes_service_account: str = Field(pattern=r"^[a-z0-9](?:[-a-z0-9]*[a-z0-9])?$")
    action: EKSAction
    duration_seconds: int = Field(ge=10, le=600)
    selection_count: int = Field(ge=1, le=5)
    fis_role_arn: str
    stop_condition_alarm_arns: list[str] = Field(min_length=1, max_length=5)
    cpu_percent: int = Field(default=80, ge=1, le=95)
    network_delay_ms: int = Field(default=200, ge=1, le=2000)
    network_jitter_ms: int = Field(default=20, ge=0, le=500)
    tags: dict[str, str] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_arns(self):
        role_prefix = f"arn:aws:iam::{self.account_id}:role/"
        alarm_prefix = f"arn:aws:cloudwatch:{self.region}:{self.account_id}:alarm:"
        if not self.fis_role_arn.startswith(role_prefix):
            raise ValueError("FIS role must belong to the allowlisted account")
        if any(not arn.startswith(alarm_prefix) for arn in self.stop_condition_alarm_arns):
            raise ValueError("every stop alarm must belong to the allowlisted account and region")
        return self


class AgentRun(BaseModel):
    id: str
    state: RunState
    spec: EKSExperimentSpec
    plan_digest: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    approved_at: datetime | None = None
    approver: str | None = None
    template_id: str | None = None
    experiment_id: str | None = None
    status_reason: str | None = None
