"""Checks on who may use the role that GitHub Actions signs in with."""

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
        "sub": "repo:ariel07@8596393/alert-to-ticket@1493547336:environment:dev",
    }
