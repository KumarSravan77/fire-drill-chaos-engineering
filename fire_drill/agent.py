from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime, timezone

from .agent_models import AgentRun, EKSExperimentSpec, RunState
from .aws import verify_context
from .store import RunStore


TERMINAL_FIS_STATES = {"completed", "stopped", "failed"}


def now() -> datetime:
    return datetime.now(timezone.utc)


def plan_digest(spec: EKSExperimentSpec) -> str:
    canonical = json.dumps(spec.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


class FireDrillAgent:
    def __init__(self, session, adapter, store: RunStore):
        self.session = session
        self.adapter = adapter
        self.store = store

    def propose(self, spec: EKSExperimentSpec, required_principal_pattern: str | None = None) -> AgentRun:
        verify_context(self.session, {spec.account_id}, {spec.region}, required_principal_pattern)
        self.adapter.validate_cluster(spec)
        run = AgentRun(id=str(uuid.uuid4()), state=RunState.proposed, spec=spec,
                       plan_digest=plan_digest(spec))
        self.store.save(run)
        self.store.audit(run.id, "plan_proposed", spec.requester, run.created_at.isoformat())
        return run

    def approve(self, run_id: str, approver: str, expected_digest: str) -> AgentRun:
        run = self.store.load(run_id)
        if run.state != RunState.proposed:
            raise ValueError("only proposed runs can be approved")
        if approver == run.spec.requester:
            raise PermissionError("requester cannot approve their own experiment")
        if expected_digest != run.plan_digest:
            raise ValueError("plan digest changed or does not match")
        run.state = RunState.approved
        run.approver = approver
        run.approved_at = now()
        self.store.save(run)
        self.store.audit(run.id, "plan_approved", approver, run.approved_at.isoformat())
        return run

    def execute(self, run_id: str, actor: str) -> AgentRun:
        run = self.store.load(run_id)
        if run.state != RunState.approved:
            raise PermissionError("experiment must be approved before execution")
        if actor != run.spec.requester:
            raise PermissionError("only the original requester can start the approved plan")
        verify_context(self.session, {run.spec.account_id}, {run.spec.region})
        self.adapter.validate_cluster(run.spec)
        run.template_id = self.adapter.create_template(run.spec, f"template-{run.id}")
        run.experiment_id = self.adapter.start(run.template_id, f"start-{run.id}", run.id)
        run.state = RunState.running
        self.store.save(run)
        self.store.audit(run.id, "experiment_started", actor, now().isoformat())
        return run

    def refresh(self, run_id: str, actor: str = "agent") -> AgentRun:
        run = self.store.load(run_id)
        if run.state != RunState.running or not run.experiment_id:
            return run
        status, reason = self.adapter.status(run.experiment_id)
        run.status_reason = reason
        if status in TERMINAL_FIS_STATES:
            run.state = RunState(status)
            self.store.audit(run.id, f"experiment_{status}", actor, now().isoformat())
        self.store.save(run)
        return run

    def stop(self, run_id: str, actor: str) -> AgentRun:
        run = self.store.load(run_id)
        if run.state != RunState.running or not run.experiment_id:
            raise ValueError("only a running experiment can be stopped")
        status, reason = self.adapter.stop(run.experiment_id)
        run.status_reason = reason
        run.state = RunState.stopped if status in {"stopping", "stopped"} else RunState.failed
        self.store.save(run)
        self.store.audit(run.id, "experiment_stop_requested", actor, now().isoformat())
        return run
