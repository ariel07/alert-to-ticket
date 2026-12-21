"""HTTPS transport for the Jira client, built on the standard library."""

from typing import Any
from urllib.parse import urlsplit

from src.infrastructure.jira import HttpResponse

_ALLOWED_HOST = "api.atlassian.com"


def urllib_send(
    method: str,
    url: str,
    headers: dict[str, str],
    body: dict[str, Any] | None,
) -> HttpResponse:
    """Send one HTTPS request to the Atlassian API gateway.

    Args:
        method: The HTTP method, such as `POST`.
        url: The full request URL.
        headers: The request headers.
        body: The JSON request body, or None for no body.

    Returns:
        ValueError: If the URL is not HTTPS on the Atlassian API gateway.
    """
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname != _ALLOWED_HOST:
        raise ValueError("url is not an HTTPS address on the Atlassian API gateway")
    raise NotImplementedError("sending is not implemented yet")
