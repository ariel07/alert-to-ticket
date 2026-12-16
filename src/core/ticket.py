"""Building Jira ticket content from an alarm."""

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
