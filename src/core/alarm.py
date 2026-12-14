"""Parsing of CloudWatch alarm state-change messages."""

import json
from dataclasses import dataclass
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


def parse_alarm_message(raw: str) -> Alarm:
    """Parse the JSON text of a CloudWatch metric alarm message.

    Args:
        raw: The JSON string found in the Message field of an SNS record.

    Returns:
        The parsed alarm.

    Raises:
        AlarmParseError: If raw is not valid JSON or a required field is missing.
    """
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise AlarmParseError("alarm message is not valid JSON") from exc

    missing = [field for field in _REQUIRED_FIELDS if field not in data]
    if missing:
        raise AlarmParseError(
            "alarm message is missing required fields: " + ", ".join(missing)
        )

    return Alarm(
        name=data["AlarmName"],
        arn=data["AlarmArn"],
        state=AlarmState(data["NewStateValue"]),
        previous_state=AlarmState(data["OldStateValue"]),
        reason=data["NewStateReason"],
        state_change_time=data["StateChangeTime"],
        account_id=data["AWSAccountId"],
        description=data.get("AlarmDescription"),
    )
