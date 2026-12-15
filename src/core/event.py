"""Extraction of alarm messages from an SNS event."""

from typing import Any


def extract_alarm_messages(event: dict[str, Any]) -> list[str]:
    """Return the alarm messages strings carried by an SNS event.

    Args:
        event: The event lambda recieved from SNS.

    Returns:
        The raw message string of each record, in order.
    """
    return [record["Sns"]["Message"] for record in event["Records"]]
