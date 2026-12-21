"""Tests for the urllib HTTPS transport."""

import pytest

from src.infrastructure.transport import urllib_send


@pytest.mark.parametrize(
    "url",
    [
        "http://api.atlassian.com/ex/jira/x/rest/api/3/issue",
        "https://evil.example.com/rest/api/3/issue",
        "https://api.atlassian.com.evil.example/rest/api/3/issue",
        "file:///etc/passwd",
    ],
)
def test_urllib_send_refuses_urls_outside_atlassian_gateway(url: str) -> None:
    """Only HTTPS requests to the Atlassian API gateway are allowed."""
    # Act / Assert
    with pytest.raises(ValueError):
        urllib_send("POST", url, {}, None)
