import argparse
import json
from pathlib import Path
import yaml
from botocore.exceptions import ClientError

from .aws import create_session, verify_context
from .engine import grade, validate_plan
from .models import ExperimentPlan, Observation


def main():
    parser = argparse.ArgumentParser(description="Plan and grade safe chaos experiments")
    parser.add_argument("plan", type=Path)
    parser.add_argument("--observation", type=Path)
    parser.add_argument("--aws-preflight", action="store_true", help="Verify active AWS identity without starting an experiment")
    parser.add_argument("--profile", help="AWS named profile; omit to use the default provider chain")
    parser.add_argument("--region", help="AWS region override")
    parser.add_argument("--allowed-account", action="append", default=[], help="Approved non-production account ID; repeatable")
    parser.add_argument("--allowed-region", action="append", default=[], help="Approved AWS region; repeatable")
    parser.add_argument("--required-principal-pattern", help="Full regular expression for the approved role ARN")
    args = parser.parse_args()
    plan = ExperimentPlan.model_validate(yaml.safe_load(args.plan.read_text()))
    checklist = validate_plan(plan)
    output = {"plan": plan.model_dump(mode="json"), "preflight": checklist, "execution": "not_started"}
    if args.aws_preflight:
        try:
            context = verify_context(create_session(args.profile, args.region), set(args.allowed_account),
                                     set(args.allowed_region), args.required_principal_pattern)
            output["aws_context"] = {
                "account_id": context.account_id,
                "principal_arn": context.principal_arn,
                "region": context.region,
                "credential_source": context.credential_source,
            }
        except ClientError as error:
            output["aws_error"] = error.response["Error"]["Code"]
            print(json.dumps(output, indent=2))
            return 1
    if args.observation:
        observation = Observation.model_validate_json(args.observation.read_text())
        output["report_card"] = grade(plan, observation).model_dump(mode="json")
    print(json.dumps(output, indent=2))
    return 0
