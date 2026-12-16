"""Tests for extracting alarm messages from an SNS event."""

import pytest

from src.core.alarm import AlarmParseError
from src.core.event import extract_alarm_messages


def build_event(*messages: str) -> dict[str, object]:
    """Build a minimal SNS event with one record per message."""
    return {
        "Records": [
            {"EventSource": "aws:sns", "Sns": {"Message": message}}
            for message in messages
        ]
    }


def test_extract_single_message() -> None:
    """A valid event with one record yields that record's message."""
    # Arrange
    event = build_event("first message")

    # Act
    messages = extract_alarm_messages(event)

    # Assert
    assert messages == ["first message"]


def test_extract_multiple_messages_in_order() -> None:
    """A valid event with several records yields every message, in order."""
    # Arrange
    event = build_event("first message", "second message")

    # Act
    messages = extract_alarm_messages(event)

    # Assert
    assert messages == ["first message", "second message"]


@pytest.mark.parametrize("event", [{}, {"Records": []}])
def test_extract_rejects_missing_or_empty_records(event: dict[str, object]) -> None:
    """An event with no Records, or an empty Records list, is rejected."""
    # Arrange: the event is supplied by the parameterize

    # Act
    with pytest.raises(AlarmParseError) as excinfo:
        extract_alarm_messages(event)

    # Assert
    assert "event must contain at least one record" in str(excinfo.value)


@pytest.mark.parametrize("records", ["abc", 5, {"key": "value"}])
def test_extract_rejects_non_list_records(records: object) -> None:
    """A records value that is not a list is rejected."""
    # Arrange
    event = {"Records": records}

    # Act
    with pytest.raises(AlarmParseError) as excinfo:
        extract_alarm_messages(event)

    # Assert
    assert "Records must be a list" in str(excinfo.value)


@pytest.mark.parametrize(
    "record",
    [
        "text",
        {},
        {"Sns": "text"},
        {"Sns": {}},
        {"Sns": {"Message": 123}},
    ],
)
def test_extract_rejects_invalid_record(record: object) -> None:
    """A record without a string Sns.Message is rejected."""
    # Arrange
    event = {"Records": [record]}

    # Act
    with pytest.raises(AlarmParseError) as excinfo:
        extract_alarm_messages(event)

    # Assert
    assert "each record must contain an Sns.Message string" in str(excinfo.value)
