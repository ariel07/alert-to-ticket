"""Checks on who may use the GitHub Actions role, and what it may do."""

import re
from pathlib import Path

TEMPLATE = Path(__file__).parent.parent / "infra" / "github-access.yaml"


def test_only_the_dev_environment_of_this_repository_can_sign_in() -> None:
    """A missing or looser condition would let other repositories in."""
    # Arrange
    text = TEMPLATE.read_text(encoding="utf-8")

    # Act
    block = text.split("StringEquals:")[1].split("Outputs:")[0]
    conditions = re.findall(r"githubusercontent\.com:(\w+): (\S+)", block)

    # Assert
    assert text.count("sts:AssumeRoleWithWebIdentity") == 1
    assert dict(conditions) == {
        "aud": "sts.amazonaws.com",
        "ref": "refs/heads/main",
        "sub": "repo:ariel07@8596393/alert-to-ticket@1493547336:environment:dev",
    }


def test_the_role_can_only_use_the_listed_services() -> None:
    """The pipeline must never manage permissions or read the Jira token."""
    # Arrange
    text = TEMPLATE.read_text(encoding="utf-8")

    # Act
    actions = re.findall(r"(?:- |Action: )([\w-]+:[\w*]+)$", text, flags=re.MULTILINE)
    services = {action.split(":")[0] for action in actions}
    iam_actions = [action for action in actions if action.startswith("iam:")]

    # Assert
    assert services == {
        "cloudformation",
        "iam",
        "lambda",
        "logs",
        "s3",
        "sns",
        "sqs",
        "sts",
    }
    assert iam_actions == [
        "iam:GetRole",
        "iam:GetRolePolicy",
        "iam:ListAttachedRolePolicies",
        "iam:ListRolePolicies",
        "iam:PassRole",
    ]
    assert "*" not in "".join(actions)
    assert '"*"' not in text
