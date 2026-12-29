"""Tests for building Jira ticket content from an alarm."""

from dataclasses import replace

import pytest

from src.core.alarm import Alarm, AlarmState
from src.core.dedupe import build_dedupe_label
from src.core.ticket import (
    build_comment,
    build_description,
    build_issue_payload,
    build_summary,
)


def make_alarm(name: str = "demo-api-errors") -> Alarm:
    """Build a synthetic alarm for tests."""
    return Alarm(
        name=name,
        arn=f"arn:aws:cloudwatch:us-east-1:123456789012:alarm:{name}",
        state=AlarmState.ALARM,
        previous_state=AlarmState.OK,
        reason="Threshold Crossed",
        state_change_time="2026-12-13T05:30:00.000+0000",
        account_id="123456789012",
        description=None,
    )


def test_build_summary_for_alarm() -> None:
    """The summary shows the state and the alarm name."""
    # Arrange
    alarm = make_alarm()

    # Act
    summary = build_summary(alarm)

    # Assert
    assert summary == "[ALARM] demo-api-errors"


def test_build_summary_truncate_long_names() -> None:
    """A summary longer than the limit is cut and ends with an ellipsis."""
    # Arrange
    alarm = make_alarm("a" * 300)

    # Act
    summary = build_summary(alarm)

    # Assert
    assert len(summary) == 250
    assert summary.endswith("...")


def test_build_description_is_an_adf_document() -> None:
    """The description is an ADF document."""
    # Arrange
    alarm = make_alarm()

    # Act
    description = build_description(alarm)

    # Assert
    assert description["version"] == 1
    assert description["type"] == "doc"


def test_build_description_starts_with_the_reason() -> None:
    """The first paragraph states why the alarm changed state."""
    # Arrange
    alarm = make_alarm()

    # Act
    description = build_description(alarm)

    # Assert
    assert description["content"][0] == {
        "type": "paragraph",
        "content": [{"type": "text", "text": "Reason: Threshold Crossed"}],
    }


def test_build_description_includes_the_state_change_time() -> None:
    """The second paragraph states when the alarm changed state."""
    # Arrange
    alarm = make_alarm()

    # Act
    description = build_description(alarm)

    # Assert
    assert description["content"][1] == {
        "type": "paragraph",
        "content": [
            {"type": "text", "text": "State changed at: 2026-12-13T05:30:00.000+0000"}
        ],
    }


def test_build_description_includes_the_alarm_arn() -> None:
    """The third paragraph states the ARN that identifies the alarm."""
    # Arrange
    alarm = make_alarm()

    # Act
    description = build_description(alarm)

    # Assert
    assert description["content"][2] == {
        "type": "paragraph",
        "content": [{"type": "text", "text": f"Alarm ARN: {alarm.arn}"}],
    }


def test_build_description_includes_the_account_id() -> None:
    """The fourth paragraph states the AWS account of the alarm."""
    # Arrange
    alarm = make_alarm()

    # Act
    description = build_description(alarm)

    # Assert
    assert description["content"][3] == {
        "type": "paragraph",
        "content": [{"type": "text", "text": f"AWS account: {alarm.account_id}"}],
    }


def test_build_description_includes_the_alarm_description() -> None:
    """The fifth paragraph shows the alarm's own description when it has one."""
    # Arrange
    alarm = replace(make_alarm(), description="Errors on the demo API")

    # Act
    description = build_description(alarm)

    # Assert
    assert description["content"][4] == {
        "type": "paragraph",
        "content": [
            {"type": "text", "text": "Alarm description: Errors on the demo API"}
        ],
    }


@pytest.mark.parametrize("value", [None, ""])
def test_build_description_skips_a_missing_alarm_description(value: str | None) -> None:
    """An absent or empty alarm description adds no paragraph."""
    # Arrange
    alarm = replace(make_alarm(), description=value)

    # Act
    description = build_description(alarm)

    # Assert
    assert len(description["content"]) == 4


def test_build_description_keeps_markup_as_plain_text() -> None:
    """Markup-like text in the alarm description is passed through unchanged."""
    # Arrange
    markup = "<b>bold</b> {code} *star* [link|http://example.invalid]"
    alarm = replace(make_alarm(), description=markup)

    # Act
    description = build_description(alarm)

    # Assert
    text_node = description["content"][4]["content"][0]
    assert text_node["text"] == f"Alarm description: {markup}"


def test_build_summary_truncates_non_ascii_names_cleanly() -> None:
    """A long non-ASCII name is cut on character boundaries."""
    # Arrange
    alarm = make_alarm("é" * 300)

    # Act
    summary = build_summary(alarm)

    # Assert
    assert len(summary) == 250
    assert summary.endswith("...")
    assert summary.encode("utf-8").decode("utf-8") == summary


def test_build_issue_payload_sets_project_and_issue_type() -> None:
    """The payload names the project by key and the issue type by id."""
    # Arrange
    alarm = make_alarm()

    # Act
    payload = build_issue_payload(alarm, project_key="IT", issue_type_id="10003")

    # Assert
    assert payload["fields"]["project"] == {"key": "IT"}
    assert payload["fields"]["issuetype"] == {"id": "10003"}


def test_build_issue_payload_includes_the_summary() -> None:
    """The payload carries the summary built from the alarm."""
    # Arrange
    alarm = make_alarm()

    # Act
    payload = build_issue_payload(alarm, project_key="IT", issue_type_id="10003")

    # Assert
    assert payload["fields"]["summary"] == "[ALARM] demo-api-errors"


def test_build_issue_payload_includes_the_description() -> None:
    """The payload carries the ADF description built from the alarm."""
    # Arrange
    alarm = make_alarm()

    # Act
    payload = build_issue_payload(alarm, project_key="IT", issue_type_id="10003")

    # Assert
    assert payload["fields"]["description"] == build_description(alarm)


def test_build_issue_payload_includes_the_dedupe_label() -> None:
    """The payload labels the issue with the alarm's dedupe label."""
    # Arrange
    alarm = make_alarm()

    # Act
    payload = build_issue_payload(alarm, project_key="IT", issue_type_id="10003")

    # Assert
    assert payload["fields"]["labels"] == [build_dedupe_label(alarm.arn)]


def test_build_comment_states_the_new_state_reason_and_time() -> None:
    """A comment says which state the alarm moved to, why and when."""
    # Arrange
    alarm = make_alarm()

    # Act
    comment = build_comment(alarm)

    # Assert
    assert comment == {
        "version": 1,
        "type": "doc",
        "content": [
            {
                "type": "paragraph",
                "content": [{"type": "text", "text": f"Alarm is now {alarm.state}."}],
            },
            {
                "type": "paragraph",
                "content": [{"type": "text", "text": f"Reason: {alarm.reason}"}],
            },
            {
                "type": "paragraph",
                "content": [
                    {
                        "type": "text",
                        "text": f"State changed at: {alarm.state_change_time}",
                    }
                ],
            },
        ],
    }
