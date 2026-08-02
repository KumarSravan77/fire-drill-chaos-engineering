# EKS experiment setup

Fire Drill uses native AWS FIS EKS pod actions. Complete these one-time steps in
a dedicated development or staging account before executing an approved run.

1. Create an AWS FIS experiment role with only the EKS, CloudWatch, and logging
   permissions required for the selected actions and target cluster.
2. Grant that role access to the EKS cluster using an EKS access entry or a
   reviewed Kubernetes RBAC mapping.
3. Create a namespace-scoped Kubernetes service account for the FIS fault pod.
   Bind only the pod permissions required by the chosen FIS action. Do not grant
   cluster-admin.
4. Create CloudWatch alarms for customer-impact signals such as availability,
   latency, or error rate. Put every required alarm ARN in the plan's
   `stop_condition_alarm_arns` list.
5. Configure centralized FIS experiment logging and retain the Fire Drill SQLite
   audit database as a workflow record.
6. Start with `selection_count: 1`, a development namespace, and a workload that
   has multiple healthy replicas and a tested recovery path.

AWS FIS creates fault-injection pods in the specified namespace. Some actions
use ephemeral containers. Confirm that the cluster version, container runtime,
pod security policy, and workload security context support the selected action.
Network faults have additional limitations on EKS Fargate, so validate them on
the actual compute type before approval.

The example account number, role, cluster, namespace, alarms, and selectors are
placeholders. Replace them with reviewed non-production resources. Never commit
credentials or kubeconfig files.
