"""Loading and validating the lambda configuration."""

from collections.abc import Mapping
from dataclasses import dataclass

_REQUIRED_SETTINGS = (
    "JIRA_CLOUD_ID",
    "JIRA_EMAIL",
    "JIRA_PROJECT_KEY",
    "JIRA_ISSUE_TYPE_ID",
    "JIRA_TOKEN_PARAMETER",
)


class ConfigError(ValueError):
    """Raised when the configuration is missing or invalid."""


@dataclass(frozen=True, slots=True)
class Config:
    """The settings the Lambda needs to create Jira tickets.

    Attributes:
        cloud_id: The Atlassian cloud ID of the Jira site.
        email: The email of the Jira account that owns the API token.
        project_key: The key of the Jira project that receives tickets.
        issue_type_id: The ID of the Jira issue type to create.
        token_parameter: The name of the secret store entry that holds the
            Jira API token. The token itself is never kept here.
    """

    cloud_id: str
    email: str
    project_key: str
    issue_type_id: str
    token_parameter: str


def load_config(env: Mapping[str, str]) -> Config:
    """Build the configuration from environment-style settings.

    Args:
        env: The settings, keyed by environment variable name.

    Returns:
        The validated configuration.

    Raises:
        ConfigError: If a required setting is missing or blank.
    """
    missing = [name for name in _REQUIRED_SETTINGS if not env.get(name, "").strip()]
    if missing:
        raise ConfigError(f"missing settings: {', '.join(missing)}")
    return Config(
        cloud_id=env["JIRA_CLOUD_ID"],
        email=env["JIRA_EMAIL"],
        project_key=env["JIRA_PROJECT_KEY"],
        issue_type_id=env["JIRA_ISSUE_TYPE_ID"],
        token_parameter=env["JIRA_TOKEN_PARAMETER"],
    )
