"""CLI client wrapper for SDK."""

from functools import lru_cache
from typing import Any

from sentinel.cli.config import load_config
from sentinel.sdk.client import SentinelClient


@lru_cache(maxsize=1)
def get_client() -> SentinelClient:
    """Get a configured SentinelClient instance.

    Returns:
        Configured SentinelClient.
    """
    config = load_config()
    return SentinelClient(
        base_url=config.api_url,
        api_key=config.api_key,
        timeout=config.timeout,
    )


def create_client(
    api_url: str | None = None,
    api_key: str | None = None,
    timeout: float | None = None,
) -> SentinelClient:
    """Create a client with optional overrides.

    Args:
        api_url: Override API URL.
        api_key: Override API key.
        timeout: Override timeout.

    Returns:
        Configured SentinelClient.
    """
    config = load_config()
    return SentinelClient(
        base_url=api_url or config.api_url,
        api_key=api_key or config.api_key,
        timeout=timeout or config.timeout,
    )


def check_connection(client: SentinelClient | None = None) -> dict[str, Any]:
    """Check API connection.

    Args:
        client: Optional client to use.

    Returns:
        Health check response.

    Raises:
        Exception: If connection fails.
    """
    if client is None:
        client = get_client()

    return client.health_check()
