"""Checks on the SAM template that the SAM linter does not make."""

import re
from pathlib import Path

from src.core.config import load_config

TEMPLATE = Path(__file__).parent.parent / "infra" / "template.yaml"


def test_every_reference_names_a_declared_item() -> None:
    """A misspelled !Ref or !GetAtt is caught before a deployment."""
    # Arrange
    text = TEMPLATE.read_text(encoding="utf-8")
    declared = set(re.findall(r"^  (\w+):$", text, flags=re.MULTILINE))

    # Act
    used = set(re.findall(r"!(?:Ref|GetAtt) (\w+)(?!\w*::)", text))

    # Assert
    assert used - declared == set()


def test_the_template_passes_every_required_setting() -> None:
    """A setting that the code needs cannot be forgotten in the template."""
    # Arrange
    text = TEMPLATE.read_text(encoding="utf-8")
    names = re.findall(r"^ +(JIRA_\w+):", text, flags=re.MULTILINE)

    # Act
    config = load_config(dict.fromkeys(names, "value"))

    # Assert
    assert config.project_key == "value"
