from __future__ import annotations

import re
from dataclasses import dataclass

import boto3
from botocore.config import Config


CLIENT_CONFIG = Config(
    retries={"total_max_attempts": 2, "mode": "standard"},
    connect_timeout=5,
    read_timeout=10,
    user_agent_extra="fire-drill/0.1",
)


@dataclass(frozen=True)
class AWSContext:
    account_id: str
    principal_arn: str
    region: str
    credential_source: str


def create_session(profile: str | None = None, region: str | None = None):
    """Use the standard boto3 provider chain; never accept raw keys as arguments."""
    return boto3.Session(profile_name=profile, region_name=region)


def verify_context(session, allowed_accounts: set[str], allowed_regions: set[str],
                   required_principal_pattern: str | None = None) -> AWSContext:
    if not allowed_accounts:
        raise ValueError("at least one non-production account must be allowlisted")
    if not allowed_regions:
        raise ValueError("at least one AWS region must be allowlisted")
    region = session.region_name
    if not region:
        raise ValueError("AWS region is not configured")
    if region not in allowed_regions:
        raise PermissionError(f"AWS region {region} is not allowlisted")

    identity = session.client("sts", config=CLIENT_CONFIG).get_caller_identity()
    account_id = identity["Account"]
    principal_arn = identity["Arn"]
    if account_id not in allowed_accounts:
        raise PermissionError(f"AWS account {account_id} is not allowlisted")
    if required_principal_pattern and not re.fullmatch(required_principal_pattern, principal_arn):
        raise PermissionError("active AWS principal does not match the required role pattern")

    credentials = session.get_credentials()
    source = getattr(credentials, "method", "unknown") if credentials else "unknown"
    return AWSContext(account_id, principal_arn, region, source)
