from __future__ import annotations

from .agent_models import EKSAction, EKSExperimentSpec
from .aws import CLIENT_CONFIG


ACTION_IDS = {
    EKSAction.pod_delete: "aws:eks:pod-delete",
    EKSAction.cpu_stress: "aws:eks:pod-cpu-stress",
    EKSAction.network_latency: "aws:eks:pod-network-latency",
}


def iso_duration(seconds: int) -> str:
    minutes, remaining = divmod(seconds, 60)
    if minutes and remaining:
        return f"PT{minutes}M{remaining}S"
    if minutes:
        return f"PT{minutes}M"
    return f"PT{remaining}S"


def build_eks_template(spec: EKSExperimentSpec) -> dict:
    parameters = {"kubernetesServiceAccount": spec.kubernetes_service_account, "maxErrorsPercent": "0"}
    if spec.action == EKSAction.pod_delete:
        parameters["gracePeriodSeconds"] = "30"
    elif spec.action == EKSAction.cpu_stress:
        parameters.update(duration=iso_duration(spec.duration_seconds), percent=str(spec.cpu_percent))
    elif spec.action == EKSAction.network_latency:
        parameters.update(duration=iso_duration(spec.duration_seconds),
                          delayMilliseconds=str(spec.network_delay_ms),
                          jitterMilliseconds=str(spec.network_jitter_ms), sources="0.0.0.0/0")
    return {
        "description": f"Fire Drill: {spec.action.value} for {spec.service} in {spec.environment}",
        "targets": {"Pods": {
            "resourceType": "aws:eks:pod",
            "parameters": {"clusterIdentifier": spec.cluster, "namespace": spec.namespace,
                           "selectorType": "labelSelector", "selectorValue": spec.label_selector},
            "selectionMode": f"COUNT({spec.selection_count})",
        }},
        "actions": {"InjectFault": {"actionId": ACTION_IDS[spec.action], "parameters": parameters,
                                      "targets": {"Pods": "Pods"}}},
        "stopConditions": [{"source": "aws:cloudwatch:alarm", "value": arn}
                           for arn in spec.stop_condition_alarm_arns],
        "roleArn": spec.fis_role_arn,
        "tags": {"managed-by": "fire-drill", "service": spec.service,
                 "environment": spec.environment, **spec.tags},
    }


class FISAdapter:
    def __init__(self, session):
        self.fis = session.client("fis", config=CLIENT_CONFIG)
        self.eks = session.client("eks", config=CLIENT_CONFIG)

    def validate_cluster(self, spec: EKSExperimentSpec) -> dict:
        cluster = self.eks.describe_cluster(name=spec.cluster)["cluster"]
        arn = cluster["arn"]
        expected = f"arn:aws:eks:{spec.region}:{spec.account_id}:cluster/{spec.cluster}"
        if arn != expected:
            raise PermissionError("EKS cluster identity does not match the approved target")
        if cluster["status"] != "ACTIVE":
            raise ValueError("EKS cluster must be ACTIVE")
        return {"arn": arn, "version": cluster.get("version"), "status": cluster["status"]}

    def create_template(self, spec: EKSExperimentSpec, token: str) -> str:
        response = self.fis.create_experiment_template(clientToken=token, **build_eks_template(spec))
        return response["experimentTemplate"]["id"]

    def start(self, template_id: str, token: str, run_id: str) -> str:
        response = self.fis.start_experiment(clientToken=token, experimentTemplateId=template_id,
                                             experimentOptions={"actionsMode": "run-all"},
                                             tags={"fire-drill-run": run_id})
        return response["experiment"]["id"]

    def status(self, experiment_id: str) -> tuple[str, str]:
        state = self.fis.get_experiment(id=experiment_id)["experiment"]["state"]
        return state["status"], state.get("reason", "")

    def stop(self, experiment_id: str) -> tuple[str, str]:
        state = self.fis.stop_experiment(id=experiment_id)["experiment"]["state"]
        return state["status"], state.get("reason", "")
