"""Tests for processing one alarm against a ticket system."""

from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from src.core.action import Action
from src.core.alarm import Alarm, AlarmState, parse_alarm_message
from src.core.dedupe import build_dedupe_label
from src.core.process import process_alarm
from src.core.ticket import build_comment, build_issue_payload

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
