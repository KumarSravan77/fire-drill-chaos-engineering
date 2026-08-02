from __future__ import annotations

import argparse
import json
from pathlib import Path
import yaml

from .agent import FireDrillAgent
from .agent_models import EKSExperimentSpec
from .aws import create_session
from .fis import FISAdapter, build_eks_template
from .store import RunStore


def main() -> int:
    parser = argparse.ArgumentParser(description="Approval-gated AWS FIS agent for EKS")
    parser.add_argument("--state-db", type=Path, default=Path("fire-drill.db"))
    parser.add_argument("--profile")
    parser.add_argument("--region")
    commands = parser.add_subparsers(dest="command", required=True)
    propose = commands.add_parser("propose")
    propose.add_argument("spec", type=Path)
    propose.add_argument("--principal-pattern")
    render = commands.add_parser("render")
    render.add_argument("spec", type=Path)
    approve = commands.add_parser("approve")
    approve.add_argument("run_id")
    approve.add_argument("--approver", required=True)
    approve.add_argument("--digest", required=True)
    execute = commands.add_parser("execute")
    execute.add_argument("run_id")
    execute.add_argument("--actor", required=True)
    status = commands.add_parser("status")
    status.add_argument("run_id")
    stop = commands.add_parser("stop")
    stop.add_argument("run_id")
    stop.add_argument("--actor", required=True)
    args = parser.parse_args()

    if args.command == "render":
        spec = EKSExperimentSpec.model_validate(yaml.safe_load(args.spec.read_text()))
        print(json.dumps(build_eks_template(spec), indent=2))
        return 0
    store = RunStore(args.state_db)
    if args.command == "approve":
        # Approval is deliberately offline: it binds an approver to the stored
        # digest without requiring AWS credentials or network access.
        agent = FireDrillAgent(None, None, store)
    else:
        session = create_session(args.profile, args.region)
        agent = FireDrillAgent(session, FISAdapter(session), store)
    if args.command == "propose":
        spec = EKSExperimentSpec.model_validate(yaml.safe_load(args.spec.read_text()))
        result = agent.propose(spec, args.principal_pattern)
    elif args.command == "approve":
        result = agent.approve(args.run_id, args.approver, args.digest)
    elif args.command == "execute":
        result = agent.execute(args.run_id, args.actor)
    elif args.command == "status":
        result = agent.refresh(args.run_id)
    else:
        result = agent.stop(args.run_id, args.actor)
    payload = result.model_dump(mode="json")
    payload["audit"] = store.history(result.id)
    print(json.dumps(payload, indent=2))
    return 0
