from .models import ExperimentPlan, Observation, ReportCard


PRODUCTION_ALIASES = {"prod", "prd", "production", "live"}
SCENARIOS = {
    "container-cpu-stress": "Raise CPU load on a bounded percentage of containers.",
    "container-stop": "Stop bounded container instances and observe replacement.",
    "network-latency": "Add reversible latency to a dependency path.",
    "database-failover": "Initiate a managed database failover in a non-production environment.",
}


def validate_plan(plan: ExperimentPlan) -> list[str]:
    if str(plan.environment).lower() in PRODUCTION_ALIASES:
        raise ValueError("production experiments are prohibited")
    if plan.scenario not in SCENARIOS:
        raise ValueError(f"unknown scenario: {plan.scenario}")
    return [
        "Verify rollback command in a dry run",
        "Confirm stop-condition monitoring is active",
        f"Confirm blast radius is limited to {plan.blast_radius_percent}%",
        "Record the incident-channel owner",
    ]


def grade(plan: ExperimentPlan, observation: Observation) -> ReportCard:
    resilience = "PASS" if observation.availability_percent >= 99 and observation.error_rate_percent <= 1 else "FAIL"
    detection = "PASS" if observation.alert_fired else "FAIL"
    recovery = "PASS" if observation.recovered_within_seconds <= plan.duration_seconds else "FAIL"
    verdict = "PASS" if {resilience, detection, recovery} == {"PASS"} else "ACTION_REQUIRED"
    return ReportCard(service=plan.service, scenario=plan.scenario, resilience=resilience,
                      detection=detection, recovery=recovery, verdict=verdict,
                      detection_seconds=observation.detection_seconds,
                      recovery_seconds=observation.recovered_within_seconds)
