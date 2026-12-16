"""Extraction of alarm messages from an SNS event."""

from typing import Any

from src.core.alarm import AlarmParseError


def _get_message(record: object) -> str:
    """Return the Sns.Message string of one SNS record.

    Args:
        record: One element of the event's Record list.

    Returns:
        The message string of the record.

    Raises:
        AlarmParseError: If the record has no Sns.Message string.
    """
    if isinstance(record, dict):
        sns = record.get("Sns")
        if isinstance(sns, dict):
            message = sns.get("Message")
            if isinstance(message, str):
                return message
    raise AlarmParseError("each record must contain an Sns.Message string")


def extract_alarm_messages(event: dict[str, Any]) -> list[str]:
    """Return the alarm message strings carried by an SNS event.

    Args:
        event: The event Lambda received from SNS.

    Returns:
        The raw message string of each record, in order.

    Raises:
        AlarmParseError: If the event has no records or Records is not a list.
            or a record has no Sns.Message string.
    """
    records = event.get("Records")
    if not records:
        raise AlarmParseError("event must contain at least one record")
    if not isinstance(records, list):
        raise AlarmParseError("Records must be a list")
    return [_get_message(record) for record in records]
