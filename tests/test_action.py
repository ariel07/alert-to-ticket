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
