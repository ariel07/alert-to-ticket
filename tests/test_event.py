"""Tests for extracting alarm messages from an SNS event."""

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
