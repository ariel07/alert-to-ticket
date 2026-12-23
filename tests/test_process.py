"""Tests for processing one alarm against a ticket system."""

from pathlib import Path
from typing import Any

from src.core.alarm import Alarm, parse_alarm_message
from src.core.dedupe import build_dedupe_label
from src.core.process import process_alarm
from src.core.ticket import build_issue_payload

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
