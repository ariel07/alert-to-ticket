"""Building Jira ticket content from an alarm."""

from src.core.alarm import Alarm


def build_summary(alarm: Alarm) -> str:
    """Build the ticket summary line from an alarm.

    Args:
        alarm: The parsed alarm.

    Returns:
        The state in brackets followed by the alarm name.
    """
    return f"[{alarm.state}] {alarm.name}"
