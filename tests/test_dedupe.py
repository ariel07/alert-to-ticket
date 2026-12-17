"""Tests for building the dedup label of an alarm."""

from src.core.dedupe import build_dedupe_label

ARN = "arn:aws:cloudwatch:us-east-1:123456789012:alarm:demo-api-errors"


def test_build_dedupe_label_has_a_safe_format() -> None:
    """The label is a prefix plus a lowercase hex digests, with no spaces."""
    # Arrange
    arn = ARN

    # Act
    label = build_dedupe_label(arn)

    # Assert
    assert label.startswith("a2t-")
    assert len(label) == 68
    assert all(char in "0123456789abcdef" for char in label[4])


def test_build_dedupe_label_identifies_one_alarm() -> None:
    """The same ARN always gives the same label; another ARN gives another."""
    # Arrange
    other_arn = ARN.replace("demo-api-errors", "demo-api-latency")

    # Act
    first = build_dedupe_label(ARN)
    second = build_dedupe_label(ARN)
    other = build_dedupe_label(other_arn)

    # Assert
    assert first == second
    assert first != other
