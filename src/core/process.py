"""Processing one alarm against a ticket system."""

from typing import Any, Protocol

from src.core.action import Action, decide_action
from src.core.alarm import Alarm
from src.core.dedupe import build_dedupe_label
from src.core.ticket import build_comment, build_issue_payload


class TicketError(Exception):
    """A ticket system operation failed."""

    def __init__(self, message: str, *, retryable: bool) -> None:
        """Store the message and whether a retry may succeed.

        Args:
            message: What failed, without secrets or reply bodies.
            retryable: True if the same request may succeed later.
        """
        super().__init__(message)
        self.retryable = retryable


class TicketSystem(Protocol):
    """The ticket operations that alarm processing needs."""

    def find_open_issue(self, *, project_key: str, label: str) -> str | None:
        """Return the key of the oldest open issue with the label, or None."""
        ...

    def create_issue(self, payload: dict[str, Any]) -> str:
        """Create an issue and return its key."""
        ...

    def add_comment(self, *, issue_key: str, comment: dict[str, Any]) -> None:
        """Add a comment to an issue."""
        ...


def process_alarm(
    alarm: Alarm, *, tickets: TicketSystem, project_key: str, issue_type_id: str
) -> Action:
    """Create or update the ticket for one alarm.

    Args:
        alarm: The parsed alarm.
        tickets: The ticket system to search and update.
        project_key: The Jira project key, such as `IT`.
        issue_type_id: The issue type id for new tickets.

    Returns:
        The action that was taken.
    """
    label = build_dedupe_label(alarm.arn)
    open_key = tickets.find_open_issue(project_key=project_key, label=label)
    action = decide_action(alarm.state, has_open_ticket=open_key is not None)
    if action is Action.CREATE_TICKET:
        payload = build_issue_payload(
            alarm, project_key=project_key, issue_type_id=issue_type_id
        )
        tickets.create_issue(payload)
    elif action is Action.ADD_COMMENT and open_key is not None:
        tickets.add_comment(issue_key=open_key, comment=build_comment(alarm))
    return action
