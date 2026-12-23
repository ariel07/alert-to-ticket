"""Building Jira ticket content from an alarm."""

from typing import Any

from src.core.alarm import Alarm
from src.core.dedupe import build_dedupe_label

SUMMARY_MAX_LENGTH = 250
_ELLIPSIS = "..."


def build_summary(alarm: Alarm) -> str:
    """Build the ticket summary line from an alarm.

    Args:
        alarm: The parsed alarm.

    Returns:
        The state in brackets followed by the alarm name.
    """
    summary = f"[{alarm.state}] {alarm.name}"
    if len(summary) > SUMMARY_MAX_LENGTH:
        return summary[: SUMMARY_MAX_LENGTH - len(_ELLIPSIS)] + _ELLIPSIS
    return summary


def _paragraph(text: str) -> dict[str, Any]:
    """Build an ADF paragraph holding one plain text node.

    Args:
        text: The paragraph text. It is plain text, never markup.

    Returns:
        An ADF paragraph node.
    """
    return {"type": "paragraph", "content": [{"type": "text", "text": text}]}


def build_description(alarm: Alarm) -> dict[str, Any]:
    """Build the ticket description as an ADF document.

    Args:
        alarm: The parsed alarm._

    Returns:
        An Atlassian Document Format document.
    """
    paragraphs = [
        _paragraph(f"Reason: {alarm.reason}"),
        _paragraph(f"State changed at: {alarm.state_change_time}"),
        _paragraph(f"Alarm ARN: {alarm.arn}"),
        _paragraph(f"AWS account: {alarm.account_id}"),
    ]
    if alarm.description:
        paragraphs.append(_paragraph(f"Alarm description: {alarm.description}"))
    return {"version": 1, "type": "doc", "content": paragraphs}


def build_comment(alarm: Alarm) -> dict[str, Any]:
    """Build the ADF comment for an alarm that changed state on an open ticket.

    Args:
        alarm: The parsed alarm.

    Returns:
        An Atlassian Document Format document with the new state, reason and time.
    """
    return {
        "version": 1,
        "type": "doc",
        "content": [
            _paragraph(f"Alarm is now {alarm.state}."),
            _paragraph(f"Reason: {alarm.reason}"),
            _paragraph(f"State changed at: {alarm.state_change_time}"),
        ],
    }


def build_issue_payload(
    alarm: Alarm, *, project_key: str, issue_type_id: str
) -> dict[str, Any]:
    """Build the request body for creating a Jira issue.

    Args:
        alarm: The parsed alarm.
        project_key: The key of the Jira project that recieves the issue.
        issue_type_id: The ID of the Jira issue type to create.

    Returns:
        The JSON body for the create-issue request.
    """
    return {
        "fields": {
            "project": {"key": project_key},
            "issuetype": {"id": issue_type_id},
            "summary": build_summary(alarm),
            "description": build_description(alarm),
            "labels": [build_dedupe_label(alarm.arn)],
        }
    }
