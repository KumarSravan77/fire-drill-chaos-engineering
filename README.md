# Fire Drill — Chaos Engineering

A vendor-neutral, safety-first toolkit for planning controlled resilience
experiments and grading service resilience, detection, and recovery separately.

The public version contains no organization-specific integrations, services,
hostnames, runbooks, credentials, or operational data. It does not execute cloud
mutations. Instead, it validates an experiment contract and produces a preflight
checklist and auditable report card; a deployment team can implement a reviewed
adapter for its own platform.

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
