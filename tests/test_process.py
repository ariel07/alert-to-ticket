"""Tests for processing one alarm against a ticket system."""

import logging
from dataclasses import replace
from pathlib import Path
from typing import Any, NoReturn, override

import pytest

from src.core.action import Action
from src.core.alarm import Alarm, AlarmState, parse_alarm_message
from src.core.dedupe import build_dedupe_label
from src.core.process import TicketError, handle_event, process_alarm
from src.core.ticket import build_comment, build_issue_payload
from src.infrastructure.jira import HttpResponse, JiraClient, auth_header

FIXTURES = Path(__file__).parent.parent / "scripts" / "fixtures"


def load_alarm() -> Alarm:
    """Parse the synthetic ALARM fixture."""
    raw = (FIXTURES / "metric_alarm_alarm.json").read_text(encoding="utf-8")
    return parse_alarm_message(raw)


class FakeTicketSystem:
    """Records ticket operations instead of calling Jira."""

    def __init__(self, open_issue: str | None = None) -> None:
        """Store the key the search should return."""
        self.open_issue = open_issue
        self.calls: list[tuple[str, Any]] = []

    def find_open_issue(self, *, project_key: str, label: str) -> str | None:
        """Record the search and return the configured key."""
        self.calls.append(("find", (project_key, label)))
        return self.open_issue

    def create_issue(self, payload: dict[str, Any]) -> str:
        """Record the create and return a fixed key."""
        self.calls.append(("create", payload))
        return "IT-9"

    def add_comment(self, *, issue_key: str, comment: dict[str, Any]) -> None:
        """Record the comment."""
        self.calls.append(("comment", (issue_key, comment)))


class FailingTicketSystem(FakeTicketSystem):
    """A ticket system whose search fails with the given error."""

    def __init__(self, error: TicketError) -> None:
        """Store the error the search should raise."""
        super().__init__()
        self.error = error

    @override
    def find_open_issue(self, *, project_key: str, label: str) -> NoReturn:
        """Raise the stored error instead of searching."""
        raise self.error


def make_event(*messages: str) -> dict[str, Any]:
    """Wrap alarm messages in an SNS event."""
    return {"Records": [{"Sns": {"Message": message}} for message in messages]}


def test_process_alarm_creates_a_ticket_when_none_is_open() -> None:
    """An ALARM with no open ticket searches by label, then creates one."""
    # Arrange
    alarm = load_alarm()
    tickets = FakeTicketSystem(open_issue=None)

    # Act
    process_alarm(alarm, tickets=tickets, project_key="IT", issue_type_id="10003")

    # Assert
    label = build_dedupe_label(alarm.arn)
    payload = build_issue_payload(alarm, project_key="IT", issue_type_id="10003")
    assert tickets.calls == [("find", ("IT", label)), ("create", payload)]


@pytest.mark.parametrize("state", [AlarmState.ALARM, AlarmState.OK])
def test_process_alarm_comments_on_the_open_ticket(state: AlarmState) -> None:
    """A repeat ALARM or a recovery comments on the open ticket instead of creating."""
    # Arrange
    alarm = replace(load_alarm(), state=state)
    tickets = FakeTicketSystem(open_issue="IT-7")

    # Act
    process_alarm(alarm, tickets=tickets, project_key="IT", issue_type_id="10003")

    # Assert
    assert tickets.calls[1:] == [("comment", ("IT-7", build_comment(alarm)))]


@pytest.mark.parametrize("state", [AlarmState.OK, AlarmState.INSUFFICIENT_DATA])
def test_process_alarm_ignores_states_that_need_no_ticket(state: AlarmState) -> None:
    """OK with no open ticket, and INSUFFICIENT_DATA, change nothing in Jira."""
    # Arrange
    alarm = replace(load_alarm(), state=state)
    tickets = FakeTicketSystem(open_issue=None)

    # Act
    action = process_alarm(
        alarm, tickets=tickets, project_key="IT", issue_type_id="10003"
    )

    # Assert
    assert action is Action.IGNORE
    assert [name for name, _ in tickets.calls] == ["find"]


def test_handle_event_processes_each_alarm_and_logs_the_action(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Each alarm in the event is processed and its action is logged at INFO."""
    # Arrange
    raw = (FIXTURES / "metric_alarm_alarm.json").read_text(encoding="utf-8")
    tickets = FakeTicketSystem()
    caplog.set_level(logging.INFO)

    # Act
    handle_event(
        make_event(raw), tickets=tickets, project_key="IT", issue_type_id="10003"
    )

    # Assert
    assert [name for name, _ in tickets.calls] == ["find", "create"]
    assert "action=create_ticket" in caplog.text


def test_handle_event_skips_a_malformed_alarm_and_continues(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A bad alarm is logged as an error and the next alarm is still processed."""
    # Arrange
    raw = (FIXTURES / "metric_alarm_alarm.json").read_text(encoding="utf-8")
    tickets = FakeTicketSystem()

    # Act
    handle_event(
        make_event("not json", raw),
        tickets=tickets,
        project_key="IT",
        issue_type_id="10003",
    )

    # Assert
    assert [name for name, _ in tickets.calls] == ["find", "create"]
    assert "rejected alarm" in caplog.text


def test_handle_event_rejects_a_malformed_event_without_raising(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """An event without records is logged as an error and nothing is sent to Jira."""
    # Arrange
    tickets = FakeTicketSystem()

    # Act
    handle_event(
        {"Records": []}, tickets=tickets, project_key="IT", issue_type_id="10003"
    )

    # Assert
    assert tickets.calls == []
    assert "rejected event" in caplog.text


def test_handle_event_reraises_a_retryable_ticket_error() -> None:
    """A failure a retry may fix is raised again, so Lambda retries the event."""
    # Arrange
    raw = (FIXTURES / "metric_alarm_alarm.json").read_text(encoding="utf-8")
    tickets = FailingTicketSystem(TicketError("busy", retryable=True))

    # Act / Assert
    with pytest.raises(TicketError):
        handle_event(
            make_event(raw), tickets=tickets, project_key="IT", issue_type_id="10003"
        )


def test_handle_event_logs_a_non_retryable_ticket_error(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A failure a retry cannot fix is logged as an error and not raised."""
    # Arrange
    raw = (FIXTURES / "metric_alarm_alarm.json").read_text(encoding="utf-8")
    tickets = FailingTicketSystem(TicketError("bad request", retryable=False))

    # Act
    handle_event(
        make_event(raw), tickets=tickets, project_key="IT", issue_type_id="10003"
    )

    # Assert
    assert "ticket update failed: bad request" in caplog.text


def test_handle_event_never_logs_the_jira_token(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """When Jira rejects the token, no log line contains it or its Base64 form."""
    # Arrange
    raw = (FIXTURES / "metric_alarm_alarm.json").read_text(encoding="utf-8")
    token = "fake-token-123"  # noqa: S105

    def reject(
        method: str, url: str, headers: dict[str, str], body: dict[str, Any] | None
    ) -> HttpResponse:
        return HttpResponse(status=401, body='{"message": "unauthorized"}')

    client = JiraClient(
        cloud_id="11111111-2222-3333-4444-555555555555",
        email="demo@example.com",
        token=token,
        send=reject,
    )
    caplog.set_level(logging.DEBUG)

    # Act
    handle_event(
        make_event(raw), tickets=client, project_key="IT", issue_type_id="10003"
    )

    # Assert
    encoded = auth_header("demo@example.com", token).removeprefix("Basic ")
    assert "ticket update failed" in caplog.text
    assert token not in caplog.text
    assert encoded not in caplog.text
