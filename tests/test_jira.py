"""Tests for the Jira client."""

from src.infrastructure.jira import api_url


def test_api_url_points_at_the_jira_gateway() -> None:
    """The URL uses the Atlassian gateway, the cloud id and the v3 REST path."""
    # Arrange
    cloud_id = "11111111-2222-3333-4444-555555555555"

    # Act
    url = api_url(cloud_id, "issue")

    # Assert
    assert url == (
        "https://api.atlassian.com/ex/jira/"
        "11111111-2222-3333-4444-555555555555/rest/api/3/issue"
    )
