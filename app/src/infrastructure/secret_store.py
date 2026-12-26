"""Reading a secret from AWS Secrets Manager."""

from collections.abc import Mapping
from functools import cache
from typing import Protocol

import boto3
from botocore.config import Config

_CLIENT_CONFIG = Config(
    connect_timeout=2, read_timeout=3, retries={"total_max_attempts": 2}
)


class SecretError(Exception):
    """The secret could not be read or has no usable value."""


class SecretsClient(Protocol):
    """The part of the Secrets Manager client that this module uses."""

    def get_secret_value(self, *, SecretId: str) -> Mapping[str, object]:
        """Return the reply that holds the secret's value."""


def read_secret(client: SecretsClient, secret_arn: str) -> str:
    """Read the text value of a secret.

    Args:
        client: The Secrets Manager client.
        secret_arn: The ARN of the secret to read.

    Returns:
        The text value without leading or trailing whitespace.

    Raises:
        SecretError: If the secret has no usable text value.
    """
    value = client.get_secret_value(SecretId=secret_arn).get("SecretString")
    if not isinstance(value, str) or not value.strip():
        raise SecretError("secret has no text value")
    return value.strip()


@cache
def secrets_client() -> SecretsClient:
    """Create the Secrets Manager client once and reuse it.

    Returns:
        A client that gives up well before the function timeout.
    """
    client: SecretsClient = boto3.client("secretsmanager", config=_CLIENT_CONFIG)
    return client
