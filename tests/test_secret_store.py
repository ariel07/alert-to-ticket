"""Tests for reading a secret from Secrets Manager."""

import boto3
import pytest
from botocore.config import Config

from src.infrastructure.secret_store import SecretError, read_secret, secrets_client

DEMO_ARN = "arn:aws:secretsmanager:ap-southeast-1:123456789012:secret:demo"


class FakeSecretsClient:
    """A stand-in for the Secrets Manager client that returns a fixed reply."""

    def __init__(self, reply: dict[str, object]) -> None:
        """Keep the reply to return and start an empty list of requests."""
        self.reply = reply
        self.requested: list[str] = []

    def get_secret_value(self, *, SecretId: str) -> dict[str, object]:
        """Record the requested secret and return the fixed reply."""
        self.requested.append(SecretId)
        return self.reply


def test_read_secret_returns_the_trimmed_text_value() -> None:
    """The value of the requested secret is returned without outer spaces."""
    # Arrange
    client = FakeSecretsClient({"SecretString": "demo-value\n"})

    # Act
    value = read_secret(client, DEMO_ARN)

    # Assert
    assert value == "demo-value"
    assert client.requested == [DEMO_ARN]


@pytest.mark.parametrize(
    "reply", [{}, {"SecretString": None}, {"SecretString": ""}, {"SecretString": "  "}]
)
def test_read_secret_rejects_a_secret_without_text(reply: dict[str, object]) -> None:
    """A secret with no usable text raises a clear error."""
    # Arrange
    client = FakeSecretsClient(reply)

    # Act / Assert
    with pytest.raises(SecretError, match="secret has no text value"):
        read_secret(client, DEMO_ARN)


def test_secrets_client_is_created_once_with_short_timeouts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The client is reused and cannot wait longer than a few seconds."""
    # Arrange
    created: list[tuple[str, Config]] = []

    def fake_client(service: str, *, config: Config) -> object:
        created.append((service, config))
        return object()

    monkeypatch.setattr(boto3, "client", fake_client)
    secrets_client.cache_clear()

    # Act
    first = secrets_client()
    second = secrets_client()
    secrets_client.cache_clear()

    # Assert
    assert first is second
    [(service, config)] = created
    assert service == "secretsmanager"
    assert (config.connect_timeout, config.read_timeout) == (2, 3)
    assert config.retries == {"total_max_attempts": 2}
