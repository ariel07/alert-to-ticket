"""Tests for the Lambda entry point wiring."""

from pathlib import Path
from typing import Any, NoReturn

import pytest

from handler import run
from src.core.config import ConfigError
from src.infrastructure.jira import HttpResponse

FIXTURES = Path(__file__).parent.parent / "scripts" / "fixtures"


def valid_env() -> dict[str, str]:
    """Return settings for a fake demo site, with the token in JIRA_TOKEN."""
    return {
        "JIRA_CLOUD_ID": "11111111-2222-3333-4444-555555555555",
        "JIRA_EMAIL": "demo@example.com",
        "JIRA_PROJECT_KEY": "IT",
        "JIRA_ISSUE_TYPE_ID": "10003",
        "JIRA_TOKEN_PARAMETER": "JIRA_TOKEN",
        "JIRA_TOKEN": "fake-token-123",
    }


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

    def fake_jira(
        method: str, url: str, headers: dict[str, str], body: dict[str, Any] | None
    ) -> HttpResponse:
        paths.append(url.split("/rest/api/3/")[1])
        if url.endswith("/search/jql"):
            return HttpResponse(status=200, body='{"issues": [], "isLast": true}')
        return HttpResponse(status=201, body='{"id": "10001", "key": "IT-9"}')

    # Act
    run(alarm_event(), env=valid_env(), send=fake_jira)

    # Assert
    assert paths == ["search/jql", "issue"]


def test_run_fails_fast_when_the_token_is_missing() -> None:
    """A missing token stops the run before any request, naming the setting."""
    # Arrange
    env = valid_env()
    del env["JIRA_TOKEN"]

    # Act / Assert
    with pytest.raises(ConfigError, match="JIRA_TOKEN"):
        run(alarm_event(), env=env, send=never_send)


@pytest.mark.parametrize("token", ["", "   "])
def test_run_fails_fast_when_the_token_is_blank(token: str) -> None:
    """A blank token counts as missing."""
    # Arrange
    env = valid_env() | {"JIRA_TOKEN": token}

    # Act / Assert
    with pytest.raises(ConfigError, match="JIRA_TOKEN"):
        run(alarm_event(), env=env, send=never_send)
