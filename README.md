# Fire Drill — Chaos Engineering

A vendor-neutral, safety-first toolkit for planning and running controlled
resilience experiments, then grading service resilience, detection, and
recovery separately.

The public version contains no organization-specific integrations, services,
hostnames, runbooks, credentials, or operational data.

## Agent-driven EKS experiments

The `fire-drill-agent` workflow uses AWS Fault Injection Service (FIS) to target
pods in an EKS namespace. It supports bounded pod deletion, CPU stress, and
network latency experiments.

```mermaid
flowchart LR
  P[Propose YAML plan] --> V[Verify AWS identity and EKS target]
  V --> A[Independent approval + plan digest]
  A --> F[Create immutable FIS template]
  F --> X[Start experiment]
  X --> M[Monitor state and CloudWatch stop alarms]
  M --> R[Durable SQLite audit trail]
```

Render the generated template locally first (no AWS call):

```bash
fire-drill-agent render examples/eks-plan.yml
```

Then use a non-production AWS profile to move through each explicit gate:

```bash
fire-drill-agent --profile chaos-dev --region us-east-1 propose examples/eks-plan.yml
fire-drill-agent approve <run-id> --approver reliability-reviewer --digest <plan-digest>
fire-drill-agent --profile chaos-dev --region us-east-1 execute <run-id> --actor demo-operator
fire-drill-agent --profile chaos-dev --region us-east-1 status <run-id>
fire-drill-agent --profile chaos-dev --region us-east-1 stop <run-id> --actor demo-operator
```

`propose` and `execute` both verify the active account, region, and EKS cluster.
The requester cannot approve their own plan. Execution is limited to development
or staging, one to five pods, ten minutes or less, and requires at least one
CloudWatch alarm as a FIS stop condition. Every transition is recorded in a
local SQLite audit database. See [EKS setup](docs/eks-setup.md) before using the
execution command.

## Standard AWS authentication

Fire Drill uses boto3's standard credential provider chain and never accepts,
prints, or persists access keys. Developers should authenticate with short-lived
credentials through a named AWS profile. Use an established IAM Identity Center
profile with `aws sso login --profile <name>`, or AWS CLI 2.32+ `aws login
--profile <name>`. Workloads should use an ECS task role, EC2 instance profile,
EKS Pod Identity/IRSA, or CI OIDC role instead of user credentials.

Before a future AWS FIS adapter can run, the current identity must pass an STS
preflight against explicit non-production account and region allowlists:

```bash
fire-drill examples/plan.yml --aws-preflight \
  --profile chaos-dev \
  --region us-east-1 \
  --allowed-account 111122223333 \
  --allowed-region us-east-1 \
  --required-principal-pattern 'arn:aws:sts::111122223333:assumed-role/ChaosOperator/.+'
```

The output contains only the account ID, principal ARN, region, and provider
method—not credential values. Profile-based role assumption is preferred because
botocore can refresh temporary credentials automatically.

## Safety properties

- Production is not a valid environment.
- Blast radius is capped at 25 percent.
- Staging requires an explicit approver.
- Every plan requires rollback steps and monitored stop conditions.
- Detection is graded independently from technical survival.
- EKS experiments require an independent approver and digest-bound plan.
- Native FIS stop conditions are mandatory; an empty alarm list is rejected.
- No static AWS access keys are accepted, logged, or stored.

## Cross-platform streaming fire drill

`fire_drill.streaming_integration` emits a versioned, deterministic evidence
envelope from a plan and streaming observations. The local contract demo uses
synthetic data; constructing this envelope alone does not prove that an AWS FIS
experiment ran or that the listed approver acted. Live experiments still use
the separately audited `fire-drill-agent` approval and execution flow. The
contract marks this evidence as `synthetic` and rejects an unverified live claim.
The envelope carries a plan digest, approver field, blast radius, stop conditions,
Kafka-compatible observations, and a correlation ID. OpenModelOps evaluates
the streaming SLO and ARIA performs read-only Kafka investigation.

See the end-to-end runbook in OpenModelOps under
`examples/streaming-fire-drill/README.md`.

```bash
pip install -e '.[dev]'
fire-drill examples/plan.yml
pytest -q
```
