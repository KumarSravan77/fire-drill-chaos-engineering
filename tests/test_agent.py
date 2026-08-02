from pathlib import Path

import pytest
from pydantic import ValidationError

from fire_drill.agent import FireDrillAgent
from fire_drill.agent_models import EKSExperimentSpec, RunState
from fire_drill.fis import build_eks_template
from fire_drill.store import RunStore


def spec(**overrides):
    payload = {
        "requester": "demo-operator",
        "service": "checkout-api",
        "environment": "development",
        "account_id": "111122223333",
        "region": "us-east-1",
        "cluster": "resilience-lab",
        "namespace": "checkout",
        "label_selector": "app=checkout-api",
        "kubernetes_service_account": "fis-experiment",
        "action": "pod-network-latency",
        "duration_seconds": 60,
        "selection_count": 1,
        "fis_role_arn": "arn:aws:iam::111122223333:role/fis-experiment",
        "stop_condition_alarm_arns": [
            "arn:aws:cloudwatch:us-east-1:111122223333:alarm:checkout-errors"
        ],
    }
    payload.update(overrides)
    return EKSExperimentSpec.model_validate(payload)


class FakeCredentials:
    method = "sso"


class FakeSTS:
    def get_caller_identity(self):
        return {"Account": "111122223333", "Arn": "arn:aws:sts::111122223333:assumed-role/ChaosOperator/test"}


class FakeSession:
    region_name = "us-east-1"

    def client(self, service, config=None):
        assert service == "sts"
        return FakeSTS()

    def get_credentials(self):
        return FakeCredentials()


class FakeAdapter:
    def validate_cluster(self, value):
        return {"status": "ACTIVE"}

    def create_template(self, value, token):
        return "EXT123"

    def start(self, template_id, token, run_id):
        return "EXP123"

    def status(self, experiment_id):
        return "completed", "all actions completed"

    def stop(self, experiment_id):
        return "stopping", "operator requested"


def test_template_is_bounded_and_has_native_stop_condition():
    template = build_eks_template(spec())
    assert template["targets"]["Pods"]["selectionMode"] == "COUNT(1)"
    assert template["actions"]["InjectFault"]["actionId"] == "aws:eks:pod-network-latency"
    assert template["stopConditions"][0]["source"] == "aws:cloudwatch:alarm"
    assert template["actions"]["InjectFault"]["parameters"]["duration"] == "PT1M"


def test_cross_account_role_and_missing_alarm_are_rejected():
    with pytest.raises(ValidationError):
        spec(fis_role_arn="arn:aws:iam::999900001111:role/fis-experiment")
    with pytest.raises(ValidationError):
        spec(stop_condition_alarm_arns=[])


def test_agent_requires_independent_digest_bound_approval(tmp_path: Path):
    agent = FireDrillAgent(FakeSession(), FakeAdapter(), RunStore(tmp_path / "state.db"))
    run = agent.propose(spec(), required_principal_pattern=r"arn:aws:sts::111122223333:assumed-role/ChaosOperator/.+")
    with pytest.raises(PermissionError):
        agent.approve(run.id, "demo-operator", run.plan_digest)
    with pytest.raises(ValueError):
        agent.approve(run.id, "reliability-reviewer", "changed")
    approved = agent.approve(run.id, "reliability-reviewer", run.plan_digest)
    assert approved.state == RunState.approved


def test_approved_agent_run_executes_and_reaches_terminal_state(tmp_path: Path):
    store = RunStore(tmp_path / "state.db")
    agent = FireDrillAgent(FakeSession(), FakeAdapter(), store)
    run = agent.propose(spec())
    with pytest.raises(PermissionError):
        agent.execute(run.id, "demo-operator")
    agent.approve(run.id, "reliability-reviewer", run.plan_digest)
    running = agent.execute(run.id, "demo-operator")
    assert running.state == RunState.running
    assert running.template_id == "EXT123"
    assert running.experiment_id == "EXP123"
    completed = agent.refresh(run.id)
    assert completed.state == RunState.completed
    assert [event["event"] for event in store.history(run.id)] == [
        "plan_proposed", "plan_approved", "experiment_started", "experiment_completed"
    ]
