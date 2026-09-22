from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field

from .engine import grade
from .models import ExperimentPlan, Observation, ReportCard


class StreamingSnapshot(BaseModel):
    cluster: str = Field(min_length=2, max_length=128)
    workload_id: str = Field(min_length=2, max_length=128)
    topic: str | None = Field(default=None, max_length=249)
    consumer_group: str | None = Field(default=None, max_length=255)
    produced_total: int = Field(ge=0)
    consumed_total: int = Field(ge=0)
    eligible_events_total: int | None = Field(default=None, ge=0)
    completed_within_objective_total: int | None = Field(default=None, ge=0)
    consumer_lag: int = Field(ge=0)
    partition_lag: dict[str, int] = Field(default_factory=dict)
    rebalances_5m: int = Field(default=0, ge=0)
    under_replicated_partitions: int = Field(default=0, ge=0)
    offline_partitions: int = Field(default=0, ge=0)
    schema_errors_5m: int = Field(default=0, ge=0)
    duplicate_rate: float = Field(default=0, ge=0, le=1)
    dlq_rate: float = Field(default=0, ge=0, le=1)
    disk_used_percent: float = Field(default=0, ge=0, le=100)
    p99_latency_ms: float = Field(default=0, ge=0)


class StreamingDrillEnvelope(BaseModel):
    schema_version: Literal["1.0"] = "1.0"
    source: Literal["fire-drill"] = "fire-drill"
    evidence_mode: Literal["synthetic"] = "synthetic"
    event_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    experiment_id: str
    service: str
    environment: str
    scenario: str
    phase: Literal["observed"] = "observed"
    observed_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    plan_digest: str
    approved_by: str | None
    blast_radius_percent: int
    stop_conditions: list[str]
    report_card: ReportCard
    snapshot: StreamingSnapshot


def experiment_digest(plan: ExperimentPlan) -> str:
    canonical = json.dumps(plan.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(canonical.encode()).hexdigest()


def build_streaming_envelope(
    plan: ExperimentPlan,
    snapshot: StreamingSnapshot,
    experiment_id: str,
    observation: Observation,
) -> StreamingDrillEnvelope:
    return StreamingDrillEnvelope(
        experiment_id=experiment_id,
        service=plan.service,
        environment=plan.environment.value,
        scenario=plan.scenario,
        plan_digest=experiment_digest(plan),
        approved_by=plan.approved_by,
        blast_radius_percent=plan.blast_radius_percent,
        stop_conditions=plan.stop_conditions,
        report_card=grade(plan, observation),
        snapshot=snapshot,
    )


def main() -> None:
    import sys

    request = json.load(sys.stdin)
    envelope = build_streaming_envelope(
        ExperimentPlan.model_validate(request["plan"]),
        StreamingSnapshot.model_validate(request["snapshot"]),
        request["experiment_id"],
        Observation.model_validate(request["observation"]),
    )
    print(envelope.model_dump_json())


if __name__ == "__main__":
    main()
