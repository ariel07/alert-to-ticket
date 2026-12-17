"""Building the dedupe label that identifies an alarm on a Jira ticket."""

import hashlib

_LABEL_PREFIX = "a2t-"


def build_dedupe_label(alarm_arn: str) -> str:
    """Build the Jira label that identifies an alarm.

    The label is a fixed prefix followed by the SHA-256 hash of the alarm ARN
    in lowercase hex. It has no spaces or colons, and it does not reveal the
    ARN.

    Args:
        alarm_arn: The ARN of the alarm.

    Returns:
        The label, 68 characters long.
    """
    digest = hashlib.sha256(alarm_arn.encode("utf-8")).hexdigest()
    return f"{_LABEL_PREFIX}{digest}"
