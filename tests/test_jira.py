"""Tests for the Jira client."""

from src.infrastructure.jira import api_url, auth_header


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


def test_auth_header_is_basic_with_base64_email_and_token() -> None:
    """The header is `Basic` plus the Base64 of `email:token`."""
    # Arrange
    email = "demo@example.com"
    token = "fake-token-123"  # noqa: S105

    # Act
    header = auth_header(email, token)

    # Assert
    assert header == "Basic ZGVtb0BleGFtcGxlLmNvbTpmYWtlLXRva2VuLTEyMw=="
