"""Tests for CLI client wrapper."""

from unittest.mock import MagicMock, patch

import pytest

from sentinel.cli.client import check_connection, create_client, get_client
from sentinel.cli.config import CLIConfig


class TestGetClient:
    """Tests for get_client function."""

    def test_get_client_uses_config(self) -> None:
        """get_client uses values from config."""
        mock_config = CLIConfig(
            api_url="https://test-api.com",
            api_key="test-key",
            timeout=45.0,
        )

        # Clear the lru_cache
        get_client.cache_clear()

        with patch("sentinel.cli.client.load_config", return_value=mock_config), patch(
            "sentinel.cli.client.SentinelClient"
        ) as mock_client_class:
            get_client()

            mock_client_class.assert_called_once_with(
                base_url="https://test-api.com",
                api_key="test-key",
                timeout=45.0,
            )

    def test_get_client_cached(self) -> None:
        """get_client returns cached instance."""
        mock_config = CLIConfig()

        # Clear the lru_cache
        get_client.cache_clear()

        with patch("sentinel.cli.client.load_config", return_value=mock_config), patch(
            "sentinel.cli.client.SentinelClient"
        ) as mock_client_class:
            mock_client_class.return_value = MagicMock()

            client1 = get_client()
            client2 = get_client()

            # Should only be called once due to caching
            assert mock_client_class.call_count == 1
            assert client1 is client2


class TestCreateClient:
    """Tests for create_client function."""

    def test_create_client_with_defaults(self) -> None:
        """create_client uses config defaults."""
        mock_config = CLIConfig(
            api_url="https://default.com",
            api_key="default-key",
            timeout=30.0,
        )

        with patch("sentinel.cli.client.load_config", return_value=mock_config), patch(
            "sentinel.cli.client.SentinelClient"
        ) as mock_client_class:
            create_client()

            mock_client_class.assert_called_once_with(
                base_url="https://default.com",
                api_key="default-key",
                timeout=30.0,
            )

    def test_create_client_with_overrides(self) -> None:
        """create_client accepts overrides."""
        mock_config = CLIConfig(
            api_url="https://default.com",
            api_key="default-key",
            timeout=30.0,
        )

        with patch("sentinel.cli.client.load_config", return_value=mock_config), patch(
            "sentinel.cli.client.SentinelClient"
        ) as mock_client_class:
            create_client(
                api_url="https://override.com",
                api_key="override-key",
                timeout=60.0,
            )

            mock_client_class.assert_called_once_with(
                base_url="https://override.com",
                api_key="override-key",
                timeout=60.0,
            )

    def test_create_client_partial_overrides(self) -> None:
        """create_client allows partial overrides."""
        mock_config = CLIConfig(
            api_url="https://default.com",
            api_key="default-key",
            timeout=30.0,
        )

        with patch("sentinel.cli.client.load_config", return_value=mock_config), patch(
            "sentinel.cli.client.SentinelClient"
        ) as mock_client_class:
            create_client(api_url="https://override.com")

            mock_client_class.assert_called_once_with(
                base_url="https://override.com",
                api_key="default-key",
                timeout=30.0,
            )


class TestCheckConnection:
    """Tests for check_connection function."""

    def test_check_connection_with_default_client(self) -> None:
        """check_connection uses default client."""
        mock_client = MagicMock()
        mock_client.health_check.return_value = {"status": "healthy"}

        # Clear the lru_cache
        get_client.cache_clear()

        with patch("sentinel.cli.client.get_client", return_value=mock_client):
            result = check_connection()

            mock_client.health_check.assert_called_once()
            assert result == {"status": "healthy"}

    def test_check_connection_with_custom_client(self) -> None:
        """check_connection accepts custom client."""
        mock_client = MagicMock()
        mock_client.health_check.return_value = {"status": "healthy"}

        result = check_connection(client=mock_client)

        mock_client.health_check.assert_called_once()
        assert result == {"status": "healthy"}

    def test_check_connection_raises_on_error(self) -> None:
        """check_connection propagates exceptions."""
        mock_client = MagicMock()
        mock_client.health_check.side_effect = ConnectionError("Failed")

        with pytest.raises(ConnectionError):
            check_connection(client=mock_client)
