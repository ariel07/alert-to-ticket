"""Parsing of CloudWatch alarm state-change messages."""

import json
from dataclasses import dataclass
from enum import StrEnum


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
    """
    data = json.loads(raw)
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
