"""Tests for configuration management."""

import json
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest

from sentinel.core.config import (
    AlertConfig,
    APIConfig,
    DashboardConfig,
    DriftConfig,
    MonitoringConfig,
    SentinelConfig,
    StorageConfig,
    get_config,
    reset_config,
    set_config,
)
from sentinel.core.types import StorageBackend


class TestStorageConfig:
    """Tests for StorageConfig."""

    def test_default_values(self) -> None:
        """Test default storage configuration values."""
        config = StorageConfig()

        assert config.backend == StorageBackend.SQLITE
        assert config.sqlite_path == "sentinel.db"
        assert config.sqlite_wal_mode is True
        assert config.connection_pool_size == 5

    def test_custom_values(self) -> None:
        """Test custom storage configuration."""
        config = StorageConfig(
            backend=StorageBackend.MEMORY,
            sqlite_path="/custom/path.db",
            sqlite_wal_mode=False,
            connection_pool_size=10,
        )

        assert config.backend == StorageBackend.MEMORY
        assert config.sqlite_path == "/custom/path.db"
        assert config.sqlite_wal_mode is False
        assert config.connection_pool_size == 10

    def test_connection_pool_size_validation(self) -> None:
        """Test connection pool size validation."""
        # Valid minimum
        config = StorageConfig(connection_pool_size=1)
        assert config.connection_pool_size == 1

        # Valid maximum
        config = StorageConfig(connection_pool_size=100)
        assert config.connection_pool_size == 100

        # Invalid: too low
        with pytest.raises(ValueError):
            StorageConfig(connection_pool_size=0)

        # Invalid: too high
        with pytest.raises(ValueError):
            StorageConfig(connection_pool_size=101)


class TestAPIConfig:
    """Tests for APIConfig."""

    def test_default_values(self) -> None:
        """Test default API configuration values."""
        config = APIConfig()

        assert config.host == "0.0.0.0"
        assert config.port == 8000
        assert config.workers == 1
        assert config.reload is False
        assert config.cors_origins == ["*"]
        assert config.api_key is None
        assert config.rate_limit_requests == 1000
        assert config.rate_limit_window_seconds == 60

    def test_custom_values(self) -> None:
        """Test custom API configuration."""
        config = APIConfig(
            host="127.0.0.1",
            port=9000,
            workers=4,
            reload=True,
            cors_origins=["http://localhost:3000"],
            api_key="secret-key",
        )

        assert config.host == "127.0.0.1"
        assert config.port == 9000
        assert config.workers == 4
        assert config.reload is True
        assert config.cors_origins == ["http://localhost:3000"]
        assert config.api_key == "secret-key"

    def test_port_validation(self) -> None:
        """Test port number validation."""
        # Valid ports
        config = APIConfig(port=1)
        assert config.port == 1

        config = APIConfig(port=65535)
        assert config.port == 65535

        # Invalid: too low
        with pytest.raises(ValueError):
            APIConfig(port=0)

        # Invalid: too high
        with pytest.raises(ValueError):
            APIConfig(port=65536)


class TestDriftConfig:
    """Tests for DriftConfig."""

    def test_default_values(self) -> None:
        """Test default drift configuration values."""
        config = DriftConfig()

        assert config.default_warning_threshold == 0.1
        assert config.default_critical_threshold == 0.2
        assert config.min_samples == 100
        assert config.psi_num_bins == 10
        assert config.ks_test_alpha == 0.05
        assert config.js_num_bins == 20

    def test_threshold_validation(self) -> None:
        """Test threshold validation."""
        # Valid thresholds
        config = DriftConfig(
            default_warning_threshold=0.0,
            default_critical_threshold=1.0,
        )
        assert config.default_warning_threshold == 0.0
        assert config.default_critical_threshold == 1.0

        # Invalid: threshold too low
        with pytest.raises(ValueError):
            DriftConfig(default_warning_threshold=-0.1)

        # Invalid: threshold too high
        with pytest.raises(ValueError):
            DriftConfig(default_critical_threshold=1.1)

    def test_min_samples_validation(self) -> None:
        """Test minimum samples validation."""
        # Valid minimum
        config = DriftConfig(min_samples=10)
        assert config.min_samples == 10

        # Invalid: too low
        with pytest.raises(ValueError):
            DriftConfig(min_samples=9)


class TestMonitoringConfig:
    """Tests for MonitoringConfig."""

    def test_default_values(self) -> None:
        """Test default monitoring configuration values."""
        config = MonitoringConfig()

        assert config.check_interval_seconds == 300
        assert config.sliding_window_hours == 24
        assert config.max_predictions_in_memory == 100000
        assert config.batch_size == 1000

    def test_validation(self) -> None:
        """Test monitoring config validation."""
        # Valid minimum check interval
        config = MonitoringConfig(check_interval_seconds=10)
        assert config.check_interval_seconds == 10

        # Invalid: too low
        with pytest.raises(ValueError):
            MonitoringConfig(check_interval_seconds=9)


class TestAlertConfig:
    """Tests for AlertConfig."""

    def test_default_values(self) -> None:
        """Test default alert configuration values."""
        config = AlertConfig()

        assert config.deduplication_window_minutes == 60
        assert config.max_alerts_per_hour == 100
        assert config.smtp_host is None
        assert config.smtp_port == 587
        assert config.smtp_use_tls is True
        assert config.slack_webhook_url is None
        assert config.pagerduty_routing_key is None
        assert config.webhook_url is None
        assert config.webhook_headers == {}

    def test_smtp_configuration(self) -> None:
        """Test SMTP configuration."""
        config = AlertConfig(
            smtp_host="smtp.example.com",
            smtp_port=465,
            smtp_username="user",
            smtp_password="pass",
            smtp_from_email="alerts@example.com",
            smtp_use_tls=False,
        )

        assert config.smtp_host == "smtp.example.com"
        assert config.smtp_port == 465
        assert config.smtp_username == "user"
        assert config.smtp_password == "pass"
        assert config.smtp_from_email == "alerts@example.com"
        assert config.smtp_use_tls is False

    def test_slack_configuration(self) -> None:
        """Test Slack configuration."""
        config = AlertConfig(
            slack_webhook_url="https://hooks.slack.com/services/xxx"
        )

        assert config.slack_webhook_url == "https://hooks.slack.com/services/xxx"

    def test_webhook_configuration(self) -> None:
        """Test generic webhook configuration."""
        config = AlertConfig(
            webhook_url="https://api.example.com/webhook",
            webhook_headers={"Authorization": "Bearer token"},
        )

        assert config.webhook_url == "https://api.example.com/webhook"
        assert config.webhook_headers == {"Authorization": "Bearer token"}


class TestDashboardConfig:
    """Tests for DashboardConfig."""

    def test_default_values(self) -> None:
        """Test default dashboard configuration values."""
        config = DashboardConfig()

        assert config.host == "0.0.0.0"
        assert config.port == 8501
        assert config.api_url == "http://localhost:8000"
        assert config.refresh_interval_seconds == 30

    def test_custom_values(self) -> None:
        """Test custom dashboard configuration."""
        config = DashboardConfig(
            host="127.0.0.1",
            port=8502,
            api_url="http://api.example.com:9000",
            refresh_interval_seconds=60,
        )

        assert config.host == "127.0.0.1"
        assert config.port == 8502
        assert config.api_url == "http://api.example.com:9000"
        assert config.refresh_interval_seconds == 60


class TestSentinelConfig:
    """Tests for main SentinelConfig."""

    def test_default_values(self) -> None:
        """Test default configuration values."""
        config = SentinelConfig()

        assert isinstance(config.storage, StorageConfig)
        assert isinstance(config.api, APIConfig)
        assert isinstance(config.drift, DriftConfig)
        assert isinstance(config.monitoring, MonitoringConfig)
        assert isinstance(config.alerts, AlertConfig)
        assert isinstance(config.dashboard, DashboardConfig)
        assert config.log_level == "INFO"
        assert config.debug is False

    def test_custom_nested_config(self) -> None:
        """Test custom nested configuration."""
        config = SentinelConfig(
            storage=StorageConfig(backend=StorageBackend.MEMORY),
            api=APIConfig(port=9000),
            log_level="DEBUG",
            debug=True,
        )

        assert config.storage.backend == StorageBackend.MEMORY
        assert config.api.port == 9000
        assert config.log_level == "DEBUG"
        assert config.debug is True


class TestSentinelConfigFromEnv:
    """Tests for loading configuration from environment variables."""

    def test_from_env_empty(self) -> None:
        """Test loading with no environment variables set."""
        with patch.dict(os.environ, {}, clear=True):
            config = SentinelConfig.from_env()

            # Should use defaults
            assert config.api.port == 8000
            assert config.log_level == "INFO"

    def test_from_env_storage_settings(self) -> None:
        """Test loading storage settings from environment."""
        env = {
            "SENTINEL_STORAGE_BACKEND": "memory",
            "SENTINEL_STORAGE_SQLITE_PATH": "/custom/path.db",
        }

        with patch.dict(os.environ, env, clear=True):
            config = SentinelConfig.from_env()

            assert config.storage.backend == StorageBackend.MEMORY
            assert config.storage.sqlite_path == "/custom/path.db"

    def test_from_env_api_settings(self) -> None:
        """Test loading API settings from environment."""
        env = {
            "SENTINEL_API_HOST": "127.0.0.1",
            "SENTINEL_API_PORT": "9000",
            "SENTINEL_API_KEY": "secret-key",
            "SENTINEL_API_CORS_ORIGINS": "http://localhost:3000,http://localhost:8080",
        }

        with patch.dict(os.environ, env, clear=True):
            config = SentinelConfig.from_env()

            assert config.api.host == "127.0.0.1"
            assert config.api.port == 9000
            assert config.api.api_key == "secret-key"
            assert config.api.cors_origins == [
                "http://localhost:3000",
                "http://localhost:8080",
            ]

    def test_from_env_drift_settings(self) -> None:
        """Test loading drift settings from environment."""
        env = {
            "SENTINEL_DRIFT_WARNING_THRESHOLD": "0.15",
            "SENTINEL_DRIFT_CRITICAL_THRESHOLD": "0.25",
            "SENTINEL_DRIFT_MIN_SAMPLES": "200",
        }

        with patch.dict(os.environ, env, clear=True):
            config = SentinelConfig.from_env()

            assert config.drift.default_warning_threshold == 0.15
            assert config.drift.default_critical_threshold == 0.25
            assert config.drift.min_samples == 200

    def test_from_env_alert_settings(self) -> None:
        """Test loading alert settings from environment."""
        env = {
            "SENTINEL_SMTP_HOST": "smtp.example.com",
            "SENTINEL_SMTP_PORT": "465",
            "SENTINEL_SMTP_USERNAME": "user",
            "SENTINEL_SMTP_PASSWORD": "pass",
            "SENTINEL_SMTP_FROM_EMAIL": "alerts@example.com",
            "SENTINEL_SLACK_WEBHOOK_URL": "https://hooks.slack.com/xxx",
            "SENTINEL_PAGERDUTY_ROUTING_KEY": "pd-key",
            "SENTINEL_WEBHOOK_URL": "https://webhook.example.com",
        }

        with patch.dict(os.environ, env, clear=True):
            config = SentinelConfig.from_env()

            assert config.alerts.smtp_host == "smtp.example.com"
            assert config.alerts.smtp_port == 465
            assert config.alerts.smtp_username == "user"
            assert config.alerts.smtp_password == "pass"
            assert config.alerts.smtp_from_email == "alerts@example.com"
            assert config.alerts.slack_webhook_url == "https://hooks.slack.com/xxx"
            assert config.alerts.pagerduty_routing_key == "pd-key"
            assert config.alerts.webhook_url == "https://webhook.example.com"

    def test_from_env_dashboard_settings(self) -> None:
        """Test loading dashboard settings from environment."""
        env = {
            "SENTINEL_DASHBOARD_API_URL": "http://api.example.com:9000",
        }

        with patch.dict(os.environ, env, clear=True):
            config = SentinelConfig.from_env()

            assert config.dashboard.api_url == "http://api.example.com:9000"

    def test_from_env_top_level_settings(self) -> None:
        """Test loading top-level settings from environment."""
        env = {
            "SENTINEL_LOG_LEVEL": "DEBUG",
            "SENTINEL_DEBUG": "true",
        }

        with patch.dict(os.environ, env, clear=True):
            config = SentinelConfig.from_env()

            assert config.log_level == "DEBUG"
            assert config.debug is True

    def test_from_env_debug_values(self) -> None:
        """Test various debug boolean values."""
        for value in ["true", "1", "yes", "TRUE", "Yes"]:
            with patch.dict(os.environ, {"SENTINEL_DEBUG": value}, clear=True):
                config = SentinelConfig.from_env()
                assert config.debug is True

        for value in ["false", "0", "no", "FALSE"]:
            with patch.dict(os.environ, {"SENTINEL_DEBUG": value}, clear=True):
                config = SentinelConfig.from_env()
                assert config.debug is False


class TestSentinelConfigFromFile:
    """Tests for loading configuration from files."""

    def test_from_json_file(self) -> None:
        """Test loading configuration from JSON file."""
        config_data = {
            "log_level": "DEBUG",
            "debug": True,
            "api": {"port": 9000},
            "storage": {"backend": "memory"},
        }

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump(config_data, f)
            f.flush()

            config = SentinelConfig.from_file(f.name)

            assert config.log_level == "DEBUG"
            assert config.debug is True
            assert config.api.port == 9000
            assert config.storage.backend == StorageBackend.MEMORY

        os.unlink(f.name)

    def test_from_toml_file(self) -> None:
        """Test loading configuration from TOML file."""
        toml_content = """
log_level = "DEBUG"
debug = true

[api]
port = 9000

[storage]
backend = "memory"
"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".toml", delete=False
        ) as f:
            f.write(toml_content)
            f.flush()

            config = SentinelConfig.from_file(f.name)

            assert config.log_level == "DEBUG"
            assert config.debug is True
            assert config.api.port == 9000
            assert config.storage.backend == StorageBackend.MEMORY

        os.unlink(f.name)

    def test_from_file_unsupported_format(self) -> None:
        """Test loading from unsupported file format."""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".yaml", delete=False
        ) as f:
            f.write("key: value")
            f.flush()

            with pytest.raises(ValueError, match="Unsupported config file format"):
                SentinelConfig.from_file(f.name)

        os.unlink(f.name)

    def test_from_file_with_path_object(self) -> None:
        """Test loading from file using Path object."""
        config_data = {"log_level": "WARNING"}

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            json.dump(config_data, f)
            f.flush()

            config = SentinelConfig.from_file(Path(f.name))

            assert config.log_level == "WARNING"

        os.unlink(f.name)


class TestSentinelConfigSave:
    """Tests for saving configuration to files."""

    def test_save_to_json(self) -> None:
        """Test saving configuration to JSON file."""
        config = SentinelConfig(
            log_level="DEBUG",
            debug=True,
            api=APIConfig(port=9000),
        )

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".json", delete=False
        ) as f:
            config.save(f.name)

            with open(f.name) as saved_file:
                saved_data = json.load(saved_file)

            assert saved_data["log_level"] == "DEBUG"
            assert saved_data["debug"] is True
            assert saved_data["api"]["port"] == 9000

        os.unlink(f.name)

    def test_save_with_path_object(self) -> None:
        """Test saving configuration using Path object."""
        config = SentinelConfig(log_level="ERROR")

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "config.json"
            config.save(path)

            with open(path) as f:
                saved_data = json.load(f)

            assert saved_data["log_level"] == "ERROR"


class TestGlobalConfigFunctions:
    """Tests for global configuration functions."""

    def teardown_method(self) -> None:
        """Reset config after each test."""
        reset_config()

    def test_get_config_creates_from_env(self) -> None:
        """Test that get_config creates config from environment."""
        # Reset config first to ensure we get a fresh config from environment
        reset_config()
        with patch.dict(os.environ, {"SENTINEL_LOG_LEVEL": "DEBUG"}, clear=True):
            config = get_config()

            assert isinstance(config, SentinelConfig)
            assert config.log_level == "DEBUG"

    def test_get_config_returns_same_instance(self) -> None:
        """Test that get_config returns the same instance."""
        config1 = get_config()
        config2 = get_config()

        assert config1 is config2

    def test_set_config(self) -> None:
        """Test setting global configuration."""
        custom_config = SentinelConfig(log_level="ERROR")
        set_config(custom_config)

        config = get_config()

        assert config is custom_config
        assert config.log_level == "ERROR"

    def test_reset_config(self) -> None:
        """Test resetting global configuration."""
        set_config(SentinelConfig(log_level="ERROR"))
        reset_config()

        # Should create new config from environment
        with patch.dict(os.environ, {"SENTINEL_LOG_LEVEL": "WARNING"}, clear=True):
            config = get_config()

            assert config.log_level == "WARNING"

    def test_reset_and_get_new_config(self) -> None:
        """Test that reset allows getting new config."""
        config1 = get_config()
        reset_config()
        config2 = get_config()

        assert config1 is not config2
