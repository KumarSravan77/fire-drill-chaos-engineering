# Fire Drill — Chaos Engineering

A vendor-neutral, safety-first toolkit for planning controlled resilience
experiments and grading service resilience, detection, and recovery separately.

The public version contains no organization-specific integrations, services,
hostnames, runbooks, credentials, or operational data. It does not execute cloud
mutations. Instead, it validates an experiment contract and produces a preflight
checklist and auditable report card; a deployment team can implement a reviewed
adapter for its own platform.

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

```bash
pip install -e '.[dev]'
fire-drill examples/plan.yml
pytest -q
```
