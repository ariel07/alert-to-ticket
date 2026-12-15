"""Parsing of CloudWatch alarm state-change messages."""

import json
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class AlarmParseError(ValueError):
    """Raised when an alarm message is invalid and cannot be parsed."""


_REQUIRED_FIELDS = (
    "AlarmName",
    "AlarmArn",
    "NewStateValue",
    "OldStateValue",
    "NewStateReason",
    "StateChangeTime",
    "AWSAccountId",
)

_UNSUPPORTED_SHAPES = (
    ("AlarmRule", "composite alarms are not supported"),
    ("QueryString", "log alarms are not supported"),
    ("AlarmContributorId", "contributor alarms are not supported"),
)


class AlarmState(StrEnum):
    """Documented CloudWatch alarm state values."""

    OK = "OK"
    ALARM = "ALARM"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


@dataclass(frozen=True, slots=True)
class Alarm:
    """A CloudWatch alarm state change, reduced to the fields we use."""

    name: str
    arn: str
    state: AlarmState
    previous_state: AlarmState
    reason: str
    state_change_time: str
    account_id: str
    description: str | None


def _parse_state(value: str, field: str) -> AlarmState:
    """Convert a raw state value to an AlarmState.

    Args:
        value: The raw string value from the alarm message.
        field: The message field the value came from, used in the error.

    Returns:
        The matching AlarmState.

    Raises:
        AlarmParseError: If value is not a documented alarm state.
    """
    try:
        return AlarmState(value)
    except ValueError as exc:
        raise AlarmParseError(f"{field} is not a documented alarm state") from exc


def _get_text(data: dict[str, object], field: str) -> str:
    """Return a required message field which must be a string.

    Args:
        data: The decoded alarm message.
        field: The name of the filed to read.

    Returns:
        The value of the field.

    Raises:
        AlarmParseError: If the value is not a string.
    """
    value = data[field]
    if not isinstance(value, str):
        raise AlarmParseError(f"{field} must be a string")
    return value


def _get_optional_text(data: dict[str, object], field: str) -> str | None:
    """Return an optional message field, which must be a string if present.

    Args:
        data: The decoded alarm message.
        field: The name of the field to read.

    Returns:
        The value of the field, of None if it is absent or null.

    Raises:
        AlarmParseError: If the value is present but not a string.
    """
    value = data.get(field)
    if value is None:
        return None
    if not isinstance(value, str):
        raise AlarmParseError(f"{field} must be a string")
    return value


def _get_timestamp(data: dict[str, object], field: str) -> str:
    """Return a required message field, which must be an ISO 8601 timestamp.

    Args:
        data: The decoded alarm message.
        field: The name of the field to read.

    Returns:
        The value of the field, unchanged.

    Raises:
        AlarmParseError: If the value is not a string or not a valid timestamp.
    """
    value = _get_text(data, field)
    try:
        datetime.fromisoformat(value)
    except ValueError as exc:
        raise AlarmParseError(f"{field} must be a valid timestamp") from exc
    return value


def parse_alarm_message(raw: str) -> Alarm:
    """Parse the JSON text of a CloudWatch metric alarm message.

    Args:
        raw: The JSON string found in the Message field of an SNS record.

    Returns:
        The parsed alarm.

    Raises:
        AlarmParseError: If raw is not valid JSON or not a JSON object, the
            alarm shape is not supported, a required field is missing or not
            a string, an optional field is not a string, a state value is
            not documented, or StateChangeTime is not a valid timestamp.
    """
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise AlarmParseError("alarm message is not valid JSON") from exc

    if not isinstance(data, dict):
        raise AlarmParseError("alarm message must be a JSON object")

    for marker, message in _UNSUPPORTED_SHAPES:
        if marker in data:
            raise AlarmParseError(message)

    missing = [field for field in _REQUIRED_FIELDS if field not in data]
    if missing:
        raise AlarmParseError(
            "alarm message is missing required fields: " + ", ".join(missing)
        )

    return Alarm(
        name=_get_text(data, "AlarmName"),
        arn=_get_text(data, "AlarmArn"),
        state=_parse_state(data["NewStateValue"], "NewStateValue"),
        previous_state=_parse_state(data["OldStateValue"], "OldStateValue"),
        reason=_get_text(data, "NewStateReason"),
        state_change_time=_get_timestamp(data, "StateChangeTime"),
        account_id=_get_text(data, "AWSAccountId"),
        description=_get_optional_text(data, "AlarmDescription"),
    )
