"""Extraction of alarm messages from an SNS event."""

from typing import Any

from src.core.alarm import AlarmParseError


def extract_alarm_messages(event: dict[str, Any]) -> list[str]:
    """Return the alarm message strings carried by an SNS event.

    Args:
        event: The event Lambda recieved from SNS.

    Returns:
        The raw message string of each record, in order.

    Raises:
        AlarmParseError: If the event has no records.
    """
    records = event.get("Records")
    if not records:
        raise AlarmParseError("event must contain at least one record")
    return [record["Sns"]["Message"] for record in event["Records"]]
