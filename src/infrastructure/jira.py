"""Client for the Jira Cloud REST API."""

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
