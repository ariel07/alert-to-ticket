"""Tests for the Jira client."""

from typing import Any

import pytest

from src.core.process import TicketError
from src.infrastructure.jira import (
    HttpResponse,
    JiraClient,
    JiraError,
    Send,
    api_url,
    auth_header,
)


def make_client(send: Send) -> JiraClient:
    """Build a client for a fake demo site that uses the given transport."""
    return JiraClient(
        cloud_id="11111111-2222-3333-4444-555555555555",
        email="demo@example.com",
        token="fake-token-123",  # noqa: S106
        send=send,
    )


def fake_reply(
    status: int, body: str, *, headers: dict[str, str] | None = None
) -> Send:
    """Build a transport that always answers with a fixed reply."""

    def send(
        method: str,
        url: str,
        headers_sent: dict[str, str],
        payload: dict[str, Any] | None,
    ) -> HttpResponse:
        return HttpResponse(status=status, body=body, headers=headers or {})

    return send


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


def test_create_issue_returns_the_new_ticket_key() -> None:
    """A successful create reply gives back the ticket key."""
    # Arrange
    client = make_client(fake_reply(201, '{"id":"10001", "key": "IT-1"}'))

    # Act
    key = client.create_issue({"fields": {}})

    # Assert
    assert key == "IT-1"


def test_create_issue_posts_the_payload_to_the_issue_url() -> None:
    """The client sends one POST to the issue URL with the basic auth."""
    # Arrange
    calls: list[tuple[str, str, dict[str, str], dict[str, Any] | None]] = []

    def recording_send(
        method: str,
        url: str,
        headers: dict[str, str],
        body: dict[str, Any] | None,
    ) -> HttpResponse:
        calls.append((method, url, headers, body))
        return HttpResponse(status=201, body='{"id": "10001", "key": "IT-1"}')

    client = make_client(recording_send)
    payload: dict[str, Any] = {"fields": {"summary": "demo"}}

    # Act
    client.create_issue(payload)

    # Assert
    assert len(calls) == 1
    method, url, headers, body = calls[0]
    assert method == "POST"
    assert url == (
        "https://api.atlassian.com/ex/jira/"
        "11111111-2222-3333-4444-555555555555/rest/api/3/issue"
    )
    assert headers["Authorization"] == auth_header("demo@example.com", "fake-token-123")
    assert body == payload


def test_create_issue_raises_on_an_error_status() -> None:
    """An error status from Jira raises JiraError instead of returning a key."""
    # Arrange
    client = make_client(fake_reply(400, "{}"))

    # Act / Assert
    with pytest.raises(JiraError):
        client.create_issue({"fields": {}})


def test_create_issue_marks_a_rate_limit_as_retryable() -> None:
    """A 429 reply raises a JiraError flagged as retryable."""
    # Arrange
    client = make_client(fake_reply(429, "{}"))

    # Act
    with pytest.raises(JiraError) as exc_info:
        client.create_issue({"fields": {}})

    # Assert
    assert exc_info.value.retryable is True


@pytest.mark.parametrize("status", [400, 401, 403])
def test_create_issue_marks_a_client_error_as_not_retryable(status: int) -> None:
    """Bad request, bad credentials and no permissions are not retried."""
    # Arrange
    client = make_client(fake_reply(status, "{}"))

    # Act
    with pytest.raises(JiraError) as exc_info:
        client.create_issue({"fields": {}})

    # Assert
    assert exc_info.value.retryable is False


def test_create_issue_raises_on_a_reply_that_is_not_json() -> None:
    """A success status with an unreadable body raises a non-retryable JiraError."""
    # Arrange
    client = make_client(fake_reply(201, "not json"))

    # Act
    with pytest.raises(JiraError) as exc_info:
        client.create_issue({"fields": {}})

    # Assert
    assert exc_info.value.retryable is False


@pytest.mark.parametrize("body", ["{}", "[]", '{"key": null}', '{"key": ""}'])
def test_create_issue_raises_when_the_reply_has_no_usable_key(body: str) -> None:
    """A success reply without a non-empty string key raises a JiraError."""
    # Arrange
    client = make_client(fake_reply(201, body))

    # Act
    with pytest.raises(JiraError) as exc_info:
        client.create_issue({"fields": {}})

    # Assert
    assert exc_info.value.retryable is False


def test_client_repr_does_not_reveal_the_token() -> None:
    """Printing the client never shows the token or its Base64 form."""
    # Arrange
    client = make_client(fake_reply(201, '{"key": "IT-1"}'))
    encoded = auth_header("demo@example.com", "fake-token-123").removeprefix("Basic ")

    # Act
    printed = repr(client)

    # Assert
    assert "fake-token-123" not in printed
    assert encoded not in printed


def test_create_issue_marks_a_503_with_retry_after_as_retryable() -> None:
    """A 503 that carries Retry-After raises a retryable JiraError."""
    # Arrange
    client = make_client(fake_reply(503, "{}", headers={"retry-after": "30"}))

    # Act
    with pytest.raises(JiraError) as exc_info:
        client.create_issue({"fields": {}})

    # Assert
    assert exc_info.value.retryable is True


def test_create_issue_marks_a_503_without_retry_after_as_not_retryable() -> None:
    """A 503 with no Retry-After header raises a non-retryable JiraError."""
    # Arrange
    client = make_client(fake_reply(503, "{}"))

    # Act
    with pytest.raises(JiraError) as exc_info:
        client.create_issue({"fields": {}})

    # Assert
    assert exc_info.value.retryable is False


def test_find_open_issue_returns_the_key_of_a_match() -> None:
    """A search reply with one issue gives back that issue's key."""
    # Arrange
    reply = '{"issues": [{"id": "10000", "key": "IT-1"}], "isLast": true}'
    client = make_client(fake_reply(200, reply))

    # Act
    key = client.find_open_issue(project_key="IT", label="a2t-abc123")

    # Assert
    assert key == "IT-1"


def test_find_open_issue_returns_none_when_nothing_matches() -> None:
    """An empty search reply means there is no open issue with the label."""
    # Arrange
    client = make_client(fake_reply(200, '{"issues": [], "isLast": true}'))

    # Act
    key = client.find_open_issue(project_key="IT", label="a2t-abc123")

    # Assert
    assert key is None


def test_find_open_issue_posts_the_label_search() -> None:
    """The client sends one POST to the search URL with the label JQL."""
    # Arrange
    calls: list[tuple[str, str, dict[str, Any] | None]] = []

    def recording_send(
        method: str,
        url: str,
        headers: dict[str, str],
        body: dict[str, Any] | None,
    ) -> HttpResponse:
        calls.append((method, url, body))
        return HttpResponse(status=200, body='{"issues": [], "isLast": true}')

    client = make_client(recording_send)

    # Act
    client.find_open_issue(project_key="IT", label="a2t-abc123")

    # Assert
    assert calls == [
        (
            "POST",
            (
                "https://api.atlassian.com/ex/jira/"
                "11111111-2222-3333-4444-555555555555/rest/api/3/search/jql"
            ),
            {
                "jql": 'project = IT AND labels = "a2t-abc123" AND statusCategory != Done ORDER BY created ASC',
                "fields": ["key"],
                "maxResults": 2,
            },
        )
    ]


@pytest.mark.parametrize(("status", "retryable"), [(429, True), (401, False)])
def test_find_open_issue_raises_on_an_error_status(
    status: int, retryable: bool
) -> None:
    """An error status from search raises a JiraError with the shared retry rule."""
    # Arrange
    client = make_client(fake_reply(status, "{}"))

    # Act
    with pytest.raises(JiraError) as exc_info:
        client.find_open_issue(project_key="IT", label="a2t-abc123")

    # Assert
    assert exc_info.value.retryable is retryable


@pytest.mark.parametrize(
    "body",
    [
        "not json",
        "[]",
        "{}",
        '{"issues": {}}',
        '{"issues": [{}]}',
        '{"issues": [{"key": ""}]}',
    ],
)
def test_find_open_issue_raises_on_an_unusable_reply(body: str) -> None:
    """A success reply that cannot be read raises a retryable JiraError."""
    # Arrange
    client = make_client(fake_reply(200, body))

    # Act
    with pytest.raises(JiraError) as exc_info:
        client.find_open_issue(project_key="IT", label="a2t-abc123")

    # Assert
    assert exc_info.value.retryable is True


@pytest.mark.parametrize(
    ("project_key", "label"),
    [
        ("IT OR project = OTHER", "a2t-abc123"),
        ("IT", 'a2t-abc" OR labels = "x'),
        ("", "a2t-abc123"),
        ("IT", ""),
    ],
)
def test_find_open_issue_rejects_unsafe_query_values(
    project_key: str, label: str
) -> None:
    """Values that could change the JQL are rejected before any request is sent."""
    # Arrange
    calls: list[str] = []

    def recording_send(
        method: str,
        url: str,
        headers: dict[str, str],
        body: dict[str, Any] | None,
    ) -> HttpResponse:
        calls.append(url)
        return HttpResponse(status=200, body='{"issues": [], "isLast": true}')

    client = make_client(recording_send)

    # Act
    with pytest.raises(ValueError):
        client.find_open_issue(project_key=project_key, label=label)

    # Assert
    assert calls == []


def test_add_comment_posts_the_comment_to_the_issue() -> None:
    """The client posts the ADF comment to the issue's comment URL."""
    # Arrange
    calls: list[tuple[str, str, dict[str, Any] | None]] = []

    def recording_send(
        method: str,
        url: str,
        headers: dict[str, str],
        body: dict[str, Any] | None,
    ) -> HttpResponse:
        calls.append((method, url, body))
        return HttpResponse(status=201, body="{}")

    client = make_client(recording_send)
    comment: dict[str, Any] = {"version": 1, "type": "doc", "content": []}

    # Act
    client.add_comment(issue_key="IT-1", comment=comment)

    # Assert
    assert calls == [
        (
            "POST",
            (
                "https://api.atlassian.com/ex/jira/"
                "11111111-2222-3333-4444-555555555555/rest/api/3/issue/IT-1/comment"
            ),
            {"body": comment},
        )
    ]


@pytest.mark.parametrize(("status", "retryable"), [(429, True), (404, False)])
def test_add_comment_raises_on_an_error_status(status: int, retryable: bool) -> None:
    """An error status when commenting raises a JiraError with the shared retry rule."""
    # Arrange
    client = make_client(fake_reply(status, "{}"))
    comment: dict[str, Any] = {"version": 1, "type": "doc", "content": []}

    # Act
    with pytest.raises(JiraError) as exc_info:
        client.add_comment(issue_key="IT-1", comment=comment)

    # Assert
    assert exc_info.value.retryable is retryable


@pytest.mark.parametrize("issue_key", ["IT-1/../../myself", "IT-1?x=1", "IT-1 ", ""])
def test_add_comment_rejects_an_unsafe_issue_key(issue_key: str) -> None:
    """A key that could change the request path is rejected before sending."""
    # Arrange
    calls: list[str] = []

    def recording_send(
        method: str,
        url: str,
        headers: dict[str, str],
        body: dict[str, Any] | None,
    ) -> HttpResponse:
        calls.append(url)
        return HttpResponse(status=201, body="{}")

    client = make_client(recording_send)
    comment: dict[str, Any] = {"version": 1, "type": "doc", "content": []}

    # Act
    with pytest.raises(ValueError):
        client.add_comment(issue_key=issue_key, comment=comment)

    # Assert
    assert calls == []


def test_jira_error_is_a_ticket_error() -> None:
    """Core code can catch Jira failures without importing the Jira client."""
    # Act
    error = JiraError("failed", retryable=True)

    # Assert
    assert isinstance(error, TicketError)
    assert error.retryable is True
