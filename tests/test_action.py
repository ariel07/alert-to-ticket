"""Tests for deciding what to do with an alarm state change."""

from src.core.action import Action, decide_action
from src.core.alarm import AlarmState


def test_alarm_without_an_open_ticket_creates_one() -> None:
    """Anew ALARM with no open ticket creates a ticket."""
    # Arrange
    state = AlarmState.ALARM

    # Act
    action = decide_action(state, has_open_ticket=False)

    # Assert
    assert action == Action.CREATE_TICKET


def test_alarm_with_an_open_ticket_adds_a_comment() -> None:
    """A new ALARM with an open ticket comment on it instead."""
    # Arrange
    state = AlarmState.ALARM

    # Act
    action = decide_action(state, has_open_ticket=True)

    # Assert
    assert action == Action.ADD_COMMENT


def test_recovery_without_an_open_ticket_is_ignored() -> None:
    """An OK state with no open ticket needs no action."""
    # Arrange
    state = AlarmState.OK

    # Act
    action = decide_action(state, has_open_ticket=False)

    # Assert
    assert action == Action.IGNORE


def test_insufficient_data_is_ignored() -> None:
    """An INSUFFICIENT_DATA state needs no action."""
    # Arrange
    state = AlarmState.INSUFFICIENT_DATA

    # Act
    action = decide_action(state, has_open_ticket=False)

    # Assert
    assert action == Action.IGNORE
