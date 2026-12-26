"""AWS Lambda entry point: wires settings, the Jira client and event processing."""

import os
from collections.abc import Mapping
from typing import Any

from src.core.config import load_config
from src.core.process import handle_event
from src.infrastructure.jira import JiraClient, Send
from src.infrastructure.secret_store import SecretsClient, read_secret, secrets_client
from src.infrastructure.transport import urllib_send


def run(
    event: dict[str, Any],
    *,
    env: Mapping[str, str],
    send: Send,
    secrets: SecretsClient,
) -> None:
    """Process one Lambda event with the given settings and transport.

    Args:
        event: The SNS event delivered to the Lambda function.
        env: The settings, such as the process environment.
        send: The HTTP transport for Jira requests.
        secrets: The client that reads the Jira token.

    Raises:
        ConfigError: If a required setting is missing.
        SecretError: If the secret holds no token.
    """
    config = load_config(env)
    token = read_secret(secrets, config.token_secret_arn)
    client = JiraClient(
        cloud_id=config.cloud_id, email=config.email, token=token, send=send
    )
    handle_event(
        event,
        tickets=client,
        project_key=config.project_key,
        issue_type_id=config.issue_type_id,
    )


def lambda_handler(event: dict[str, Any], context: object) -> None:
    """Handle one SNS event from AWS Lambda.

    Args:
        event: The SNS event delivered to the Lambda function.
        context: The Lambda context object, which is not used.
    """
    run(event, env=os.environ, send=urllib_send, secrets=secrets_client())
