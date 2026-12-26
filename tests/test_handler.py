"""Tests for the Lambda entry point wiring."""

from base64 import b64encode
from pathlib import Path
from typing import Any, NoReturn

import pytest
from botocore.exceptions import ClientError

from handler import run
from src.core.config import ConfigError
from src.infrastructure.jira import HttpResponse
from src.infrastructure.secret_store import SecretError

FIXTURES = Path(__file__).parent.parent / "scripts" / "fixtures"


def valid_env() -> dict[str, str]:
    """Return settings for a fake demo site."""
    return {
        "JIRA_CLOUD_ID": "11111111-2222-3333-4444-555555555555",
        "JIRA_EMAIL": "demo@example.com",
        "JIRA_PROJECT_KEY": "IT",
        "JIRA_ISSUE_TYPE_ID": "10003",
        "JIRA_TOKEN_SECRET_ARN": "arn:demo",
    }


class FakeSecrets:
    """A stand-in for Secrets Manager that returns a value or raises an error."""

    def __init__(self, value: str = "", error: Exception | None = None) -> None:
        """Keep the value to return or the error to raise."""
        self.value = value
        self.error = error

    def get_secret_value(self, *, SecretId: str) -> dict[str, object]:
        """Raise the error if there is one, otherwise return the value."""
        if self.error:
            raise self.error
        return {"SecretString": self.value}


def alarm_event() -> dict[str, Any]:
    """Wrap the synthetic ALARM fixture in an SNS event."""
    raw = (FIXTURES / "metric_alarm_alarm.json").read_text(encoding="utf-8")
    return {"Records": [{"Sns": {"Message": raw}}]}


def never_send(
    method: str, url: str, headers: dict[str, str], body: dict[str, Any] | None
) -> NoReturn:
    """Fail the test if any request is attempted."""
    raise AssertionError("no request may be sent")


def test_run_searches_then_creates_a_ticket_for_a_new_alarm() -> None:
    """The wiring sends the search, then the create, through the given transport."""
    # Arrange
    paths: list[str] = []
    logins: set[str] = set()

    def fake_jira(
        method: str, url: str, headers: dict[str, str], body: dict[str, Any] | None
    ) -> HttpResponse:
        paths.append(url.split("/rest/api/3/")[1])
        logins.add(headers["Authorization"])
        if url.endswith("/search/jql"):
            return HttpResponse(status=200, body='{"issues": [], "isLast": true}')
        return HttpResponse(status=201, body='{"id": "10001", "key": "IT-9"}')

    # Act
    secrets = FakeSecrets("fake-token-123")
    run(alarm_event(), env=valid_env(), send=fake_jira, secrets=secrets)

    # Assert
    assert paths == ["search/jql", "issue"]
    login = b64encode(b"demo@example.com:fake-token-123").decode()
    assert logins == {f"Basic {login}"}


def test_run_fails_fast_when_a_setting_is_missing() -> None:
    """A missing setting stops the run before any request, naming the setting."""
    # Arrange
    env = valid_env()
    del env["JIRA_TOKEN_SECRET_ARN"]

    # Act / Assert
    with pytest.raises(ConfigError, match="JIRA_TOKEN_SECRET_ARN"):
        run(alarm_event(), env=env, send=never_send, secrets=FakeSecrets())


def test_run_fails_fast_when_the_secret_is_blank() -> None:
    """A secret without a token stops the run before any Jira request."""
    # Arrange
    secrets = FakeSecrets("  ")

    # Act / Assert
    with pytest.raises(SecretError):
        run(alarm_event(), env=valid_env(), send=never_send, secrets=secrets)


def test_run_fails_fast_when_access_to_the_secret_is_denied() -> None:
    """An AWS error while reading the secret stops the run before any request."""
    # Arrange
    denied = ClientError({"Error": {"Code": "AccessDenied"}}, "GetSecretValue")
    secrets = FakeSecrets(error=denied)

    # Act / Assert
    with pytest.raises(ClientError):
        run(alarm_event(), env=valid_env(), send=never_send, secrets=secrets)
