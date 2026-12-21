"""Client for the Jira Cloud REST API."""

import base64
import json
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

_GATEWAY = "https://api.atlassian.com/ex/jira"
_REST_PATH = "rest/api/3"
_PROJECT_KEY_PATTERN = re.compile(r"[A-Z][A-Z0-9_]*")
_LABEL_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,255}")
_ISSUE_KEY_PATTERN = re.compile(r"[A-Z][A-Z0-9_]*-[0-9]+")


class JiraError(Exception):
    """Jira returned a reply the client cannot use."""

    def __init__(self, message: str, *, retryable: bool) -> None:
        """Store the message and whether a retry may succeed.

        Args:
            message: What failed, without secrets or reply bodies.
            retryable: True if the same request may succeed later.
        """
        super().__init__(message)
        self.retryable = retryable


@dataclass(frozen=True, slots=True)
class HttpResponse:
    """The parts of an HTTP reply the client uses.

    # Attributes:
        status: The HTTP status code.
        body: The reply body as text.
        headers: Reply header names in lowercase, mapped to their values.
    """

    status: int
    body: str
    headers: Mapping[str, str] = field(default_factory=dict)


type Send = Callable[[str, str, dict[str, str], dict[str, Any] | None], HttpResponse]


def api_url(cloud_id: str, path: str) -> str:
    """Build a Jira Cloud REST API v3 URL.

    Args:
        cloud_id: The Jira site's cloud id.
        path: The part of the path after `rest/api/3`, such as `issue`.

    Returns:
        The full HTTPS URL on the Atlassian gateway.
    """
    return f"{_GATEWAY}/{cloud_id}/{_REST_PATH}/{path}"


def auth_header(email: str, token: str) -> str:
    """Build the HTTP Basic `Authorization` header value.

    Args:
        email: The Atlassian account email.
        token: The Jira API token.

    Returns:
        `Basic` followed by the Base64 text of `email:token`.
    """
    credentials = f"{email}:{token}".encode()
    return "Basic " + base64.b64encode(credentials).decode("ascii")


def _is_retryable(response: HttpResponse) -> bool:
    """Tell whether an error reply says the same request may succeed later.

    Args:
        response: The error reply from Jira.

    Returns:
        True for 429, and for 503 only when it carries a Retry-After header.
    """
    if response.status == 429:
        return True
    return response.status == 503 and "retry-after" in response.headers


def _read_json(response: HttpResponse, *, operation: str, retryable: bool) -> Any:
    """Parse a Jira reply body as JSON.

    Args:
        response: The reply from Jira.
        operation: A short name for error messages, such as `create issue`.
        retryable: Whether repeating the request is safe if the body is unreadable.

    Returns:
        The parsed JSON value, not yet checked for shape.

    Raises:
        JiraError: If the body is not valid JSON.
    """
    try:
        return json.loads(response.body)
    except json.JSONDecodeError as exc:
        raise JiraError(
            f"{operation} reply is not valid JSON", retryable=retryable
        ) from exc


class JiraClient:
    """Class the Jira Cloud REST API through injected transport."""

    def __init__(self, *, cloud_id: str, email: str, token: str, send: Send) -> None:
        """Store the site, the credentials and the transport.

        Args:
            cloud_id: The Jira site's cloud id.
            email: The Atlassian account email.
            token: The Jira API token.
            send: The function that performs the HTTP request.
        """
        self._cloud_id = cloud_id
        self._auth = auth_header(email, token)
        self._send = send

    def create_issue(self, payload: dict[str, Any]) -> str:
        """Create a Jira issue.

        Args:
            payload: The create_issue request body.

        Returns:
            The new issue's key, such as `IT-1`.
        """
        response = self._post("issue", payload, operation="create_issue")
        data = _read_json(response, operation="create issue", retryable=False)

        key = data.get("key") if isinstance(data, dict) else None
        if not isinstance(key, str) or not key:
            raise JiraError("create issue reply has no issue key", retryable=False)
        return key

    def find_open_issue(self, *, project_key: str, label: str) -> str | None:
        """Find the open issue in a project that carries a label.

        Args:
            project_key: The Jira project key, such as `IT`.
            label: The dedupe label to look for.

        Returns:
            The key of the oldest open issue with the label, or None when there is none.
        """
        if not _PROJECT_KEY_PATTERN.fullmatch(project_key):
            raise ValueError("project_key has characters that are not allowed")
        if not _LABEL_PATTERN.fullmatch(label):
            raise ValueError("label has characters that are not allowed")
        jql = f'project = {project_key} AND labels = "{label}" AND statusCategory != Done ORDER BY created ASC'
        body: dict[str, Any] = {"jql": jql, "fields": ["key"], "maxResults": 2}
        response = self._post("search/jql", body, operation="find open issue")

        data = _read_json(response, operation="find open issue", retryable=True)
        issues = data.get("issues") if isinstance(data, dict) else None
        if not isinstance(issues, list):
            raise JiraError("find open issue reply has no issues list", retryable=True)
        if not issues:
            return None
        first = issues[0]
        key = first.get("key") if isinstance(first, dict) else None
        if not isinstance(key, str) or not key:
            raise JiraError("find open issue reply has no issue key", retryable=True)
        return key

    def add_comment(self, *, issue_key: str, comment: dict[str, Any]) -> None:
        """Add a comment to the Jira issue.

        Args:
            issue_key: The issue key, such as `IT-1`.
            comment: The comment bodyas an Atlassian Document Format document.

        Raises:
            JiraError: If Jira does not accept the comment.
            ValueError: If the issue key is not a plain Jira key such as IT-1.
        """
        if not _ISSUE_KEY_PATTERN.fullmatch(issue_key):
            raise ValueError("issue_key has characters that are not allowed")
        self._post(
            f"issue/{issue_key}/comment", {"body": comment}, operation="add comment"
        )

    def _post(self, path: str, body: dict[str, Any], *, operation: str) -> HttpResponse:
        """Send a POST request to Jira and check the reply status.

        Args:
            path: The part of the path after `rest/api/3`, such as `issue`.
            body: The JSON request body.
            operation: A short name for error message, such as `create issue`.

        Returns:
            The reply, when its status is 2xx.

        Raises:
            JiraError: If the reply status is not 2xxx.
        """
        headers = {
            "Authorization": self._auth,
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        response = self._send("POST", api_url(self._cloud_id, path), headers, body)
        if not 200 <= response.status < 300:
            raise JiraError(
                f"{operation} failed with status {response.status}",
                retryable=_is_retryable(response),
            )
        return response
