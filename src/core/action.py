"""Deciding what to do with an alarm state change."""

from enum import StrEnum

from src.core.alarm import AlarmState


class Action(StrEnum):
    """What the handler should do for an alarm state change."""

    CREATE_TICKET = "create_ticket"
    ADD_COMMENT = "add_comment"


def decide_action(state: AlarmState, *, has_open_ticket: bool) -> Action:
    """Decide what to do with an alarm state change.

    Args:
        state: The new state of the alarm.
        has_open_ticket: whether an open ticket already exists for the alarm.

    Returns:
        The action the handler should take.
    """
    if has_open_ticket:
        return Action.ADD_COMMENT
    return Action.CREATE_TICKET
