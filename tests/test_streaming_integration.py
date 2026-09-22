from fire_drill.models import ExperimentPlan, Observation
from fire_drill.streaming_integration import StreamingSnapshot, build_streaming_envelope


def test_streaming_envelope_preserves_safety_and_correlation() -> None:
    plan = ExperimentPlan(
        service="payment-events",
        environment="staging",
        scenario="network-latency",
        duration_seconds=120,
        blast_radius_percent=10,
        rollback_command="remove latency rule",
        stop_conditions=["consumer lag above 10000"],
        approved_by="reliability-reviewer",
    )
    snapshot = StreamingSnapshot(
        cluster="local-redpanda",
        workload_id="payment-stream",
        topic="payments",
        consumer_group="fraud-detector",
        produced_total=100_000,
        consumed_total=80_000,
        consumer_lag=20_000,
    )
    envelope = build_streaming_envelope(plan, snapshot, "drill-123", Observation(
        availability_percent=99.5, error_rate_percent=0.5, alert_fired=True,
        detection_seconds=12, recovered_within_seconds=45,
    ))
    assert envelope.schema_version == "1.0"
    assert envelope.source == "fire-drill"
    assert envelope.experiment_id == "drill-123"
    assert envelope.approved_by == "reliability-reviewer"
    assert envelope.plan_digest.startswith("sha256:")
    assert envelope.snapshot.consumer_lag == 20_000
    assert envelope.report_card.detection_seconds == 12
    assert envelope.report_card.recovery_seconds == 45


def test_identical_plan_has_stable_digest() -> None:
    values = dict(
        service="payment-events",
        environment="development",
        scenario="network-latency",
        duration_seconds=60,
        blast_radius_percent=5,
        rollback_command="remove latency rule",
        stop_conditions=["consumer lag above 10000"],
    )
    snapshot = StreamingSnapshot(
        cluster="local-redpanda", workload_id="payment-stream",
        produced_total=100, consumed_total=100, consumer_lag=0,
    )
    observation = Observation(availability_percent=100, error_rate_percent=0,
                              alert_fired=True, recovered_within_seconds=20)
    first = build_streaming_envelope(ExperimentPlan(**values), snapshot, "one", observation)
    second = build_streaming_envelope(ExperimentPlan(**values), snapshot, "two", observation)
    assert first.plan_digest == second.plan_digest
