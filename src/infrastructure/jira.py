"""Client for the Jira Cloud REST API."""

import base64

_GATEWAY = "https://api.atlassian.com/ex/jira"
_REST_PATH = "rest/api/3"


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
