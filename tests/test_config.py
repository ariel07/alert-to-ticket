"""Tests for loading and validating the configuration."""

import pytest

from src.core.config import Config, ConfigError, load_config


def test_load_config_reads_all_settings() -> None:
    """All required settings are read from the environment mapping."""
    # Arrange
    env = {
        "JIRA_CLOUD_ID": "11111111-2222-3333-4444-555555555555",
        "JIRA_EMAIL": "demo@example.com",
        "JIRA_PROJECT_KEY": "IT",
        "JIRA_ISSUE_TYPE_ID": "10003",
        "JIRA_TOKEN_PARAMETER": "/alert-to-ticket/jira-token",
    }

    # Act
    config = load_config(env)

    # Assert
    assert config == Config(
        cloud_id="11111111-2222-3333-4444-555555555555",
        email="demo@example.com",
        project_key="IT",
        issue_type_id="10003",
        token_parameter="/alert-to-ticket/jira-token",  # noqa: S106
    )


def test_load_config_rejects_missing_settings() -> None:
    """An empty environment is rejected with a ConfigError."""
    # Arrange
    env: dict[str, str] = {}

    # Act /Assert
    with pytest.raises(ConfigError):
        load_config(env)


def test_load_config_names_the_missing_settings() -> None:
    """The error message lists every missing setting by name."""
    # Arrange
    env = {
        "JIRA_CLOUD_ID": "11111111-2222-3333-4444-555555555555",
        "JIRA_ISSUE_TYPE_ID": "10003",
        "JIRA_TOKEN_PARAMETER": "/alert-to-ticket/jira-token",
    }

    # Act
    with pytest.raises(ConfigError) as excinfo:
        load_config(env)

    # Assert
    assert str(excinfo.value) == "missing settings: JIRA_EMAIL, JIRA_PROJECT_KEY"


@pytest.mark.parametrize("value", ["", "   "])
def test_load_config_treats_blank_settings_as_missing(value: str) -> None:
    """A setting that is empty or only spaces counts as missing."""
    # Arrange
    env = {
        "JIRA_CLOUD_ID": "11111111-2222-3333-4444-555555555555",
        "JIRA_EMAIL": value,
        "JIRA_PROJECT_KEY": "IT",
        "JIRA_ISSUE_TYPE_ID": "10003",
        "JIRA_TOKEN_PARAMETER": "/alert-to-ticket/jira-token",
    }

    # Act
    with pytest.raises(ConfigError) as excinfo:
        load_config(env)

    # Assert
    assert str(excinfo.value) == "missing settings: JIRA_EMAIL"
