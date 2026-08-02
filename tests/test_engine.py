import pytest
from fire_drill.engine import grade, validate_plan
from fire_drill.models import ExperimentPlan, Observation


def plan(**overrides):
    values = dict(service="checkout-api", environment="development", scenario="container-stop",
                  duration_seconds=120, blast_radius_percent=10, rollback_command="restore deployment",
                  stop_conditions=["errors above five percent"])
    values.update(overrides)
    return ExperimentPlan(**values)


def test_valid_plan_returns_preflight():
    assert len(validate_plan(plan())) == 4


def test_staging_requires_separate_approval():
    with pytest.raises(ValueError, match="approver"):
        plan(environment="staging")


def test_blast_radius_is_bounded():
    with pytest.raises(ValueError):
        plan(blast_radius_percent=50)


def test_report_grades_detection_separately():
    report = grade(plan(), Observation(availability_percent=100, error_rate_percent=0,
                   alert_fired=False, recovered_within_seconds=20))
    assert report.resilience == "PASS"
    assert report.detection == "FAIL"
    assert report.verdict == "ACTION_REQUIRED"
