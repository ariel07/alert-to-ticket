"""Building Jira ticket content from an alarm."""

from typing import Any

from src.core.alarm import Alarm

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


def build_description(alarm: Alarm) -> dict[str, Any]:
    """Build the ticket description as an ADF document.

    Args:
        alarm: The parsed alarm._

    Returns:
        An Atlassian Document Format document.
    """
    return {
        "version": 1,
        "type": "doc",
        "content": [
            {
                "type": "paragraph",
                "content": [{"type": "text", "text": f"Reason: {alarm.reason}"}],
            },
            {
                "type": "paragraph",
                "content": [
                    {
                        "type": "text",
                        "text": f"State changed at: {alarm.state_change_time}",
                    }
                ],
            },
        ],
    }
