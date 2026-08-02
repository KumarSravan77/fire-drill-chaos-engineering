import argparse
import json
from pathlib import Path
import yaml

from .engine import grade, validate_plan
from .models import ExperimentPlan, Observation


def main():
    parser = argparse.ArgumentParser(description="Plan and grade safe chaos experiments")
    parser.add_argument("plan", type=Path)
    parser.add_argument("--observation", type=Path)
    args = parser.parse_args()
    plan = ExperimentPlan.model_validate(yaml.safe_load(args.plan.read_text()))
    checklist = validate_plan(plan)
    output = {"plan": plan.model_dump(mode="json"), "preflight": checklist, "execution": "not_started"}
    if args.observation:
        observation = Observation.model_validate_json(args.observation.read_text())
        output["report_card"] = grade(plan, observation).model_dump(mode="json")
    print(json.dumps(output, indent=2))
