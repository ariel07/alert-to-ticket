"""Deciding what to do with an alarm state change."""

from enum import StrEnum

from src.core.alarm import AlarmState


class Action(StrEnum):
    """What the handler should do for an alarm state change."""

    CREATE_TICKET = "create_ticket"
    ADD_COMMENT = "add_comment"
    IGNORE = "ignore"


def decide_action(state: AlarmState, *, has_open_ticket: bool) -> Action:
    """Decide what to do with an alarm state change.

    Args:
        state: The new state of the alarm.
        has_open_ticket: whether an open ticket already exists for the alarm.

    Returns:
        The action the handler should take.
    """
    if state == AlarmState.INSUFFICIENT_DATA:
        return Action.IGNORE
    if has_open_ticket:
        return Action.ADD_COMMENT
    if state == AlarmState.OK:
        return Action.IGNORE
    return Action.CREATE_TICKET
