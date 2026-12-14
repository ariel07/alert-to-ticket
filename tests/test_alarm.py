"""Tests for CloudWatch alarm message parsing."""

import json
from pathlib import Path

import pytest

from src.core.alarm import AlarmParseError, AlarmState, parse_alarm_message

FIXTURES = Path(__file__).resolve().parent.parent / "scripts" / "fixtures"
ALARM_ARN = "arn:aws:cloudwatch:us-east-1:123456789012:alarm:demo-api-errors"


def test_parse_valid_metric_alarm() -> None:
    """A valid metric alarm message is parsed into an Alarm."""
    # Arrange
    raw = (FIXTURES / "metric_alarm_alarm.json").read_text(encoding="utf-8")

    # Act
    alarm = parse_alarm_message(raw)

    # Assert
    assert alarm.name == "demo-api-errors"
    assert alarm.arn == ALARM_ARN
    assert alarm.state is AlarmState.ALARM
    assert alarm.previous_state is AlarmState.OK
    assert alarm.account_id == "123456789012"
    assert alarm.state_change_time == "2026-12-13T05:30:00.000+0000"
    assert alarm.description == "Synthetic demo alarm for the Alert-to-Ticket project"


def test_parse_rejects_invalid_json() -> None:
    """Text that is not valid JSON raises AlarmParseError."""
    # Arrange
    raw = "not json"

    # Act
    with pytest.raises(AlarmParseError) as excinfo:
        parse_alarm_message(raw)

    # Assert
    assert raw not in str(excinfo.value)


def test_parse_reports_all_missing_fields() -> None:
    """Every missing required field is named in the error."""
    # Arrange
    fixture = FIXTURES / "metric_alarm_alarm.json"
    data = json.loads(fixture.read_text(encoding="utf-8"))
    del data["AlarmName"]
    del data["NewStateReason"]
    raw = json.dumps(data)

    # Act
    with pytest.raises(AlarmParseError) as excinfo:
        parse_alarm_message(raw)

    # Assert
    message = str(excinfo.value)
    assert "AlarmName" in message
    assert "NewStateReason" in message
    assert "AlarmArn" not in message
