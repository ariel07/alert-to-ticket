"""Tests for CloudWatch alarm message parsing."""

import json
from pathlib import Path

import pytest

from src.core.alarm import AlarmParseError, AlarmState, parse_alarm_message

FIXTURES = Path(__file__).resolve().parent.parent / "scripts" / "fixtures"
ALARM_ARN = "arn:aws:cloudwatch:us-east-1:123456789012:alarm:demo-api-errors"


def load_fixture_text() -> str:
    """Return the text of the valid metric alarm fixture."""
    return (FIXTURES / "metric_alarm_alarm.json").read_text(encoding="utf-8")


def test_parse_valid_metric_alarm() -> None:
    """A valid metric alarm message is parsed into an Alarm."""
    # Arrange
    raw = load_fixture_text()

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
    data = json.loads(load_fixture_text())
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


@pytest.mark.parametrize("field", ["NewStateValue", "OldStateValue"])
def test_parse_rejects_unknown_state(field: str) -> None:
    """A state value outside the documented states is rejected."""
    # Arrange
    data = json.loads(load_fixture_text())
    data[field] = "BROKEN"
    raw = json.dumps(data)

    # Act
    with pytest.raises(AlarmParseError) as excinfo:
        parse_alarm_message(raw)

    # Assert
    message = str(excinfo.value)
    assert field in message
    assert "BROKEN" not in message


@pytest.mark.parametrize("raw", ["5", "null", "[]", '"text"'])
def test_parse_rejects_non_object_json(raw: str) -> None:
    """A message that is a valid JSON but not an object is rejected."""
    # Act
    with pytest.raises(AlarmParseError) as excinfo:
        parse_alarm_message(raw)
    # Assert
    assert "must be a JSON object" in str(excinfo.value)


@pytest.mark.parametrize("bad_value", [None, 123])
@pytest.mark.parametrize(
    "field",
    [
        "AlarmName",
        "AlarmArn",
        "NewStateReason",
        "StateChangeTime",
        "AWSAccountId",
    ],
)
def test_parse_rejects_non_string_field(field: str, bad_value: object) -> None:
    """A required text field that is not a string is rejected."""
    # Arrange
    data = json.loads(load_fixture_text())
    assert field in data
    data[field] = bad_value
    # Act
    with pytest.raises(AlarmParseError) as excinfo:
        parse_alarm_message(json.dumps(data))

    # Assert
    assert f"{field} must be a string" in str(excinfo.value)


@pytest.mark.parametrize("bad_value", [123, ["text"]])
def test_parse_rejects_non_string_description(bad_value: object) -> None:
    """An optional description that is present but not a string is rejected."""
    # Arrange
    data = json.loads(load_fixture_text())
    assert "AlarmDescription" in data
    data["AlarmDescription"] = bad_value

    # Act
    with pytest.raises(AlarmParseError) as excinfo:
        parse_alarm_message(json.dumps(data))

    # Assert
    assert "AlarmDescription must be a string" in str(excinfo.value)


def test_parse_accepts_null_description() -> None:
    """A null description is accepted and stored as None."""
    # Arrange
    field = "AlarmDescription"
    data = json.loads(load_fixture_text())
    assert field in data
    data[field] = None

    # Act
    alarm = parse_alarm_message(json.dumps(data))

    # Assert
    assert alarm.description is None


def test_parse_accepts_missing_description() -> None:
    """A message without description is accepted and stored as None."""
    # Arrange
    data = json.loads(load_fixture_text())
    del data["AlarmDescription"]

    # Act
    alarm = parse_alarm_message(json.dumps(data))

    # Assert
    assert alarm.description is None


@pytest.mark.parametrize("bad_value", ["not-a-time", ""])
def test_parse_rejects_invalid_state_change_time(bad_value: str) -> None:
    """A StateChangeTime that is not a valid timestamp is rejected."""
    # Arrange
    field = "StateChangeTime"
    data = json.loads(load_fixture_text())
    assert field in data
    data[field] = bad_value

    # Act
    with pytest.raises(AlarmParseError) as excinfo:
        parse_alarm_message(json.dumps(data))

    # Assert
    assert f"{field} must be a valid timestamp" in str(excinfo.value)


def test_parse_rejects_composite_alarm() -> None:
    """A composite alarm message is rejected as unsupported."""
    # Arrange
    data = json.loads(load_fixture_text())
    del data["Trigger"]
    data["AlarmRule"] = "ALARM(demo-api-errors)"
    data["TriggeringChildren"] = []

    # Act
    with pytest.raises(AlarmParseError) as excinfo:
        parse_alarm_message(json.dumps(data))

    # Assert
    assert "composite alarms are not supported" in str(excinfo.value)


def test_parse_rejects_log_alarm() -> None:
    """A log alarm message is rejected as unsupported."""
    # Arrange
    data = json.loads(load_fixture_text())
    del data["Trigger"]
    data["LogGroups"] = ["demo-log-group"]
    data["QueryString"] = "fields @message"
    data["AggregationExpression"] = "count(*)"
    data["QueryExecutionId"] = "demo-query-id"

    # Act
    with pytest.raises(AlarmParseError) as excinfo:
        parse_alarm_message(json.dumps(data))

    # Assert
    assert "log alarms are not supported" in str(excinfo.value)


def test_parse_rejects_contributor_alarm() -> None:
    """A contributor alarm message is rejected as unsupported."""
    # Arrange
    data = json.loads(load_fixture_text())
    data["AlarmContributorId"] = "demo-contributor-id"
    data["AlarmContributorAttributes"] = {"demo-key": "demo-value"}

    # Act
    with pytest.raises(AlarmParseError) as excinfo:
        parse_alarm_message(json.dumps(data))

    # Assert
    assert "contributor alarms are not supported" in str(excinfo.value)
