"""HTTPS transport for the Jira client, built on the standard library."""

import json
import ssl
import urllib.error
import urllib.request
from collections.abc import Iterable
from http.client import HTTPMessage
from typing import IO, Any, NoReturn, Protocol, override
from urllib.parse import urlsplit

from src.infrastructure.jira import HttpResponse, JiraError

_ALLOWED_HOST = "api.atlassian.com"
DEFAULT_TIMEOUT_SECONDS = 10.0


def _check_url(url: str) -> None:
    """Refuse any URL that is not HTTPS on the Atlassian API gateway.

    Args:
        url: The full request URL.

    Raises:
        ValueError: If the scheme is not HTTPS or the host is not the gateway.
    """
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname != _ALLOWED_HOST:
        raise ValueError("url is not an HTTPS address on the Atlassian API gateway.")


class Opener(Protocol):
    """Anything that can open a urllib request with a timeout."""

    def open(self, fullurl: urllib.request.Request, *, timeout: float) -> Any:
        """Send the request and return the reply."""
        ...


def urllib_send(
    method: str,
    url: str,
    headers: dict[str, str],
    body: dict[str, Any] | None,
    *,
    opener: Opener | None = None,
    timeout: float = DEFAULT_TIMEOUT_SECONDS,
) -> HttpResponse:
    """Send one HTTPS request to the Atlassian API gateway.

    Args:
        method: The HTTP method, such as `POST`.
        url: The full request URL.
        headers: The request headers.
        body: The JSON request body, or None for no body.
        opener: The object that sends the request.
        timeout: Seconds to wait before giving up on the connection.

    Returns:
        The reply status, body and headers, including 4xx and 5xx replies.

    Raises:
        ValueError: If the URL is not HTTPS on the Atlassian API gateway.
        JiraError: If no reply arrives, such as on a network failure or timeout.
    """
    request = build_request(method, url, headers, body)
    active = opener if opener is not None else default_opener()
    try:
        with active.open(request, timeout=timeout) as reply:
            return to_response(reply.status, reply.read(), reply.headers.items())
    except urllib.error.HTTPError as exc:
        with exc:
            return to_response(exc.code, exc.read(), exc.headers.items())
    except (urllib.error.URLError, TimeoutError) as exc:
        raise JiraError("no reply from Jira", retryable=True) from exc


def build_request(
    method: str,
    url: str,
    headers: dict[str, str],
    body: dict[str, Any] | None,
) -> urllib.request.Request:
    """Build a standard-library request from the transport arguments.

    Args:
        method: The HTTP method, such as `POST`.
        url: The full request URL.
        headers: The request headers.
        body: The JSON request body, or None for no body.

    Returns:
        A request whose body is encoded as UTF-8 JSON bytes.

    Raises:
        ValueError: If the URL is not HTTPS on the Atlassian API gateway.
    """
    _check_url(url)
    data = None if body is None else json.dumps(body).encode("utf-8")
    # The URL passed _check_url above, so only HTTPS to the gateway reahces here
    return urllib.request.Request(url, data=data, headers=headers, method=method)  # noqa: S310


def to_response(
    status: int, body: bytes, header_items: Iterable[tuple[str, str]]
) -> HttpResponse:
    """Convert a raw HTTP reply into the client's reply type.

    Args:
        status: The HTTP status code.
        body: The raw reply body.
        header_items: The reply headers as name and value pairs.

    Returns:
        The reply with the body as text (Invalid UTF-8 replaced) and header names in lowercase.
    """
    return HttpResponse(
        status=status,
        body=body.decode("utf-8", errors="replace"),
        headers={name.lower(): value for name, value in header_items},
    )


class RefuseRedirects(urllib.request.HTTPRedirectHandler):
    """Redirect handler that never follows a redirect.

    Following a redirect would send the request handlers, including the
    Authorization header, to whatever address the redirect names.
    """

    @override
    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: IO[bytes],
        code: int,
        msg: str,
        headers: HTTPMessage,
        newurl: str,
    ) -> NoReturn:
        """Refuse the redirect by raising instead of returning a new request.

        Args:
            req: The original request.
            fp: The redirect reply body.
            code: The redirect status code, such as 302.
            msg: The status message, such as `Found`.
            headers: The redirect reply headers.
            newurl: The address the redirect points to.

        Raises:
            HTTPError: Always, with the redirect status code.
        """
        raise urllib.error.HTTPError(req.full_url, code, msg, headers, fp)


def opener_handlers() -> list[urllib.request.BaseHandler]:
    """List the handlers the real opener is built from.

    Returns:
        A handler that refuses redirects, and an HTTPS handler that requires
        a valid server certificate for the exact host name.
    """
    context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH)
    return [RefuseRedirects(), urllib.request.HTTPSHandler(context=context)]


def default_opener() -> urllib.request.OpenerDirector:
    """Build the opener used for real requests.

    Returns:
        An opener that refuses redirects and verifies HTTPS certificates.
    """
    return urllib.request.build_opener(*opener_handlers())
