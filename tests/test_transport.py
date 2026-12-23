"""Tests for the urllib HTTPS transport."""

import http.client
import io
import urllib.error
import urllib.request
from typing import NoReturn, Self

import pytest

from src.infrastructure import transport
from src.infrastructure.jira import HttpResponse, JiraError
from src.infrastructure.transport import (
    DEFAULT_TIMEOUT_SECONDS,
    RefuseRedirects,
    build_request,
    opener_handlers,
    to_response,
    urllib_send,
)

UNSAFE_URLS = [
    "http://api.atlassian.com/ex/jira/x/rest/api/3/issue",
    "https://evil.example.com/rest/api/3/issue",
    "https://api.atlassian.com.evil.example/rest/api/3/issue",
    "file:///etc/passwd",
]


class FakeReply:
    """A stand-in for the reply object that urllib returns."""

    def __init__(
        self,
        status: int,
        body: bytes,
        headers: dict[str, str],
    ) -> None:
        """Store the canned status, body and headers."""
        self.status = status
        self.headers = headers
        self._body = body

    def __enter__(self) -> Self:
        """Return the reply itself, as a real reply does in a with block."""
        return self

    def __exit__(self, *args: object) -> None:
        """Do nothing when the with block ends."""

    def read(self) -> bytes:
        """Return the canned body."""
        return self._body


class FakeOpener:
    """A stand-in for a urllib opener that records requests instead of sending them."""

    def __init__(self, reply: FakeReply) -> None:
        """Store the reply to the hand back."""
        self.reply = reply
        self.calls: list[tuple[urllib.request.Request, float]] = []

    def open(self, fullurl: urllib.request.Request, *, timeout: float) -> FakeReply:
        """Record the request and timeout, then return the canned reply."""
        self.calls.append((fullurl, timeout))
        return self.reply


class FailingOpener:
    """A stand-in opener that raise the given error instead of replying."""

    def __init__(self, error: Exception) -> None:
        """Store the error to raise."""
        self.error = error

    def open(self, fullurl: urllib.request.Request, *, timeout: float) -> NoReturn:
        """Raise the stored error."""
        raise self.error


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


def test_refuse_redirects_raises_instead_of_following() -> None:
    """A redirect becomes an HTTPError with the redirect status, never a new request."""
    # Arrange
    handler = RefuseRedirects()
    request = urllib.request.Request(
        "https://api.atlassian.com/ex/jira/x/rest/api/3/issue"
    )

    # Act
    with pytest.raises(urllib.error.HTTPError) as exc_info:
        handler.redirect_request(
            request,
            io.BytesIO(b""),
            302,
            "Found",
            http.client.HTTPMessage(),
            "https://evil.example/",
        )

    # Assert
    assert exc_info.value.code == 302


def test_urllib_send_returns_the_reply_from_the_opener() -> None:
    """A successful reply comes back as an HttpResponse, using the default timeout."""
    # Arrange
    url = "https://api.atlassian.com/ex/jira/x/rest/api/3/issue"
    reply = FakeReply(201, b'{"key": "IT-1"}', {"Content-Type": "application/json"})
    opener = FakeOpener(reply)

    # Act
    response = urllib_send("POST", url, {}, {"fields": {}}, opener=opener)

    # Assert
    assert response == HttpResponse(
        status=201,
        body='{"key": "IT-1"}',
        headers={"content-type": "application/json"},
    )
    assert len(opener.calls) == 1
    request, timeout = opener.calls[0]
    assert request.full_url == url
    assert timeout == DEFAULT_TIMEOUT_SECONDS


def test_urllib_send_returns_an_http_error_as_a_reply() -> None:
    """A 4xx or 5xx reply comes back as an HttpResponse so retry rules can read it."""
    # Arrange
    url = "https://api.atlassian.com/ex/jira/x/rest/api/3/issue"
    headers = http.client.HTTPMessage()
    headers["Retry-After"] = "30"
    error = urllib.error.HTTPError(
        url, 503, "Service Unavailable", headers, io.BytesIO(b"{}")
    )
    opener = FailingOpener(error)

    # Act
    response = urllib_send("POST", url, {}, {"fields": {}}, opener=opener)

    # Assert
    assert response == HttpResponse(
        status=503, body="{}", headers={"retry-after": "30"}
    )


@pytest.mark.parametrize(
    "error", [urllib.error.URLError("name lookup failed"), TimeoutError("timed out")]
)
def test_urllib_send_raises_a_retryable_error_when_no_reply_arrives(
    error: Exception,
) -> None:
    """A network failure or timeout raises a retryable JiraError."""
    # Arrange
    url = "https://api.atlassian.com/ex/jira/x/rest/api/3/issue"
    opener = FailingOpener(error)

    # Act
    with pytest.raises(JiraError) as exc_info:
        urllib_send("POST", url, {}, {"fields": {}}, opener=opener)

    # Assert
    assert exc_info.value.retryable is True


def test_opener_handlers_refuse_redirects_and_verify_https() -> None:
    """The real opener is built from the redirect refusal and a verifying HTTPS handler."""
    # Act
    handlers = opener_handlers()

    # Assert
    assert [type(handler) for handler in handlers] == [
        RefuseRedirects,
        urllib.request.HTTPSHandler,
    ]


def test_urllib_send_uses_the_default_opener_when_none_is_given(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Without an injected opener, the real default opener is used."""
    # Arrange
    url = "https://api.atlassian.com/ex/jira/x/rest/api/3/issue"
    opener = FakeOpener(FakeReply(200, b"{}", {}))
    monkeypatch.setattr(transport, "default_opener", lambda: opener)

    # Act
    response = urllib_send("POST", url, {}, {"fields": {}})

    # Assert
    assert response.status == 200
    assert len(opener.calls) == 1
