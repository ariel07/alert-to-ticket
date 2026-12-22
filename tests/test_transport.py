"""Tests for the urllib HTTPS transport."""

import pytest

from src.infrastructure.jira import HttpResponse
from src.infrastructure.transport import build_request, to_response, urllib_send

UNSAFE_URLS = [
    "http://api.atlassian.com/ex/jira/x/rest/api/3/issue",
    "https://evil.example.com/rest/api/3/issue",
    "https://api.atlassian.com.evil.example/rest/api/3/issue",
    "file:///etc/passwd",
]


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


def test_build_request_sends_the_body_as_json_bytes() -> None:
    """The request carries the method, the URL and the body as JSON bytes."""
    # Arrange
    url = "https://api.atlassian.com/ex/jira/x/rest/api/3/issue"

    # Act
    request = build_request("POST", url, {}, {"fields": {"summary": "demo"}})

    # Assert
    assert request.get_method() == "POST"
    assert request.full_url == url
    assert request.data == b'{"fields": {"summary": "demo"}}'


@pytest.mark.parametrize("url", UNSAFE_URLS)
def test_build_request_refuses_urls_outside_the_atlassian_gateway(url: str) -> None:
    """A request object is never built for a URL outside the Atlassian gateway."""
    # Act / Assert
    with pytest.raises(ValueError):
        build_request("POST", url, {}, None)


def test_to_response_lowercases_header_names() -> None:
    """The reply keeps its status and body text, with header names in lowercase."""
    # Arrange
    header_items = [("Content-type", "application/json"), ("Retry-After", "30")]

    # Act
    response = to_response(503, b'{"x": 1}', header_items)

    # Assert
    assert response == HttpResponse(
        status=503,
        body='{"x": 1}',
        headers={"content-type": "application/json", "retry-after": "30"},
    )


def test_to_response_replaces_bytes_that_are_not_utf8() -> None:
    """Invalid UTF-8 in the body becomes replacement characters, not a crash."""
    # Arrange
    body = b'{"key": "IT-\xff"}'

    # Act
    response = to_response(200, body, [])

    # Assert
    assert response.body == '{"key": "IT-\ufffd"}'
