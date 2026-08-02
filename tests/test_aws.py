import pytest
from fire_drill.aws import verify_context


class FakeCredentials:
    method = "sso"


class FakeSTS:
    def __init__(self, account="111122223333", arn="arn:aws:sts::111122223333:assumed-role/ChaosOperator/test"):
        self.identity = {"Account": account, "Arn": arn}

    def get_caller_identity(self):
        return self.identity


class FakeSession:
    region_name = "us-east-1"

    def __init__(self, account="111122223333"):
        self.sts = FakeSTS(account=account)

    def client(self, service, config=None):
        assert service == "sts"
        return self.sts

    def get_credentials(self):
        return FakeCredentials()


def test_accepts_allowlisted_temporary_identity():
    context = verify_context(FakeSession(), {"111122223333"}, {"us-east-1"},
                             r"arn:aws:sts::111122223333:assumed-role/ChaosOperator/.+")
    assert context.credential_source == "sso"


def test_rejects_wrong_account():
    with pytest.raises(PermissionError, match="not allowlisted"):
        verify_context(FakeSession("999900001111"), {"111122223333"}, {"us-east-1"})


def test_rejects_wrong_region_before_network_call():
    with pytest.raises(PermissionError, match="region"):
        verify_context(FakeSession(), {"111122223333"}, {"ca-central-1"})


def test_requires_explicit_account_allowlist():
    with pytest.raises(ValueError, match="account"):
        verify_context(FakeSession(), set(), {"us-east-1"})
