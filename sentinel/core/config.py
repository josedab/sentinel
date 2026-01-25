"""Configuration management for Sentinel."""

import os
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from sentinel.core.types import StorageBackend


class StorageConfig(BaseModel):
    """Storage configuration."""

    backend: StorageBackend = Field(default=StorageBackend.SQLITE)
    sqlite_path: str = Field(default="sentinel.db")
    sqlite_wal_mode: bool = Field(default=True)
    connection_pool_size: int = Field(default=5, ge=1, le=100)


class APIConfig(BaseModel):
    """API server configuration."""

    host: str = Field(default="0.0.0.0")
    port: int = Field(default=8000, ge=1, le=65535)
    workers: int = Field(default=1, ge=1)
    reload: bool = Field(default=False)
    cors_origins: list[str] = Field(default_factory=lambda: ["*"])
    api_key: str | None = Field(default=None)
    rate_limit_requests: int = Field(default=1000, ge=1)
    rate_limit_window_seconds: int = Field(default=60, ge=1)


class DriftConfig(BaseModel):
    """Drift detection configuration."""

    default_warning_threshold: float = Field(default=0.1, ge=0.0, le=1.0)
    default_critical_threshold: float = Field(default=0.2, ge=0.0, le=1.0)
    min_samples: int = Field(default=100, ge=10)
    psi_num_bins: int = Field(default=10, ge=2, le=100)
    ks_test_alpha: float = Field(default=0.05, ge=0.001, le=0.5)
    js_num_bins: int = Field(default=20, ge=2, le=100)


class MonitoringConfig(BaseModel):
    """Monitoring configuration."""

    check_interval_seconds: int = Field(default=300, ge=10)
    sliding_window_hours: int = Field(default=24, ge=1)
    max_predictions_in_memory: int = Field(default=100000, ge=1000)
    batch_size: int = Field(default=1000, ge=1)


class AlertConfig(BaseModel):
    """Alert configuration."""

    deduplication_window_minutes: int = Field(default=60, ge=1)
    max_alerts_per_hour: int = Field(default=100, ge=1)

    # Email settings
    smtp_host: str | None = Field(default=None)
    smtp_port: int = Field(default=587, ge=1, le=65535)
    smtp_username: str | None = Field(default=None)
    smtp_password: str | None = Field(default=None)
    smtp_from_email: str | None = Field(default=None)
    smtp_use_tls: bool = Field(default=True)

    # Slack settings
    slack_webhook_url: str | None = Field(default=None)

    # PagerDuty settings
    pagerduty_routing_key: str | None = Field(default=None)

    # Generic webhook
    webhook_url: str | None = Field(default=None)
    webhook_headers: dict[str, str] = Field(default_factory=dict)


class DashboardConfig(BaseModel):
    """Dashboard configuration."""

    host: str = Field(default="0.0.0.0")
    port: int = Field(default=8501, ge=1, le=65535)
    api_url: str = Field(default="http://localhost:8000")
    refresh_interval_seconds: int = Field(default=30, ge=5)


class MetricsConfig(BaseModel):
    """Prometheus metrics configuration."""

    enabled: bool = Field(default=True)
    collect_interval_seconds: float = Field(default=30.0, ge=5.0, le=300.0)
    include_process_metrics: bool = Field(default=False)


class SentinelConfig(BaseModel):
    """Main Sentinel configuration."""

    storage: StorageConfig = Field(default_factory=StorageConfig)
    api: APIConfig = Field(default_factory=APIConfig)
    drift: DriftConfig = Field(default_factory=DriftConfig)
    monitoring: MonitoringConfig = Field(default_factory=MonitoringConfig)
    alerts: AlertConfig = Field(default_factory=AlertConfig)
    dashboard: DashboardConfig = Field(default_factory=DashboardConfig)
    metrics: MetricsConfig = Field(default_factory=MetricsConfig)

    log_level: str = Field(default="INFO")
    debug: bool = Field(default=False)

    @classmethod
    def from_env(cls) -> "SentinelConfig":
        """Load configuration from environment variables.

        Environment variables follow the pattern SENTINEL_<section>_<key>.
        For example: SENTINEL_API_PORT=8080
        """
        env_values: dict[str, Any] = {}

        # Storage settings
        storage_values: dict[str, Any] = {}
        if backend := os.getenv("SENTINEL_STORAGE_BACKEND"):
            storage_values["backend"] = backend
        if sqlite_path := os.getenv("SENTINEL_STORAGE_SQLITE_PATH"):
            storage_values["sqlite_path"] = sqlite_path
        if storage_values:
            env_values["storage"] = StorageConfig(**storage_values)

        # API settings
        api_values: dict[str, Any] = {}
        if host := os.getenv("SENTINEL_API_HOST"):
            api_values["host"] = host
        if port := os.getenv("SENTINEL_API_PORT"):
            api_values["port"] = int(port)
        if api_key := os.getenv("SENTINEL_API_KEY"):
            api_values["api_key"] = api_key
        if cors := os.getenv("SENTINEL_API_CORS_ORIGINS"):
            api_values["cors_origins"] = cors.split(",")
        if api_values:
            env_values["api"] = APIConfig(**api_values)

        # Drift settings
        drift_values: dict[str, Any] = {}
        if warning := os.getenv("SENTINEL_DRIFT_WARNING_THRESHOLD"):
            drift_values["default_warning_threshold"] = float(warning)
        if critical := os.getenv("SENTINEL_DRIFT_CRITICAL_THRESHOLD"):
            drift_values["default_critical_threshold"] = float(critical)
        if min_samples := os.getenv("SENTINEL_DRIFT_MIN_SAMPLES"):
            drift_values["min_samples"] = int(min_samples)
        if drift_values:
            env_values["drift"] = DriftConfig(**drift_values)

        # Alert settings
        alert_values: dict[str, Any] = {}
        if smtp_host := os.getenv("SENTINEL_SMTP_HOST"):
            alert_values["smtp_host"] = smtp_host
        if smtp_port := os.getenv("SENTINEL_SMTP_PORT"):
            alert_values["smtp_port"] = int(smtp_port)
        if smtp_user := os.getenv("SENTINEL_SMTP_USERNAME"):
            alert_values["smtp_username"] = smtp_user
        if smtp_pass := os.getenv("SENTINEL_SMTP_PASSWORD"):
            alert_values["smtp_password"] = smtp_pass
        if smtp_from := os.getenv("SENTINEL_SMTP_FROM_EMAIL"):
            alert_values["smtp_from_email"] = smtp_from
        if slack_url := os.getenv("SENTINEL_SLACK_WEBHOOK_URL"):
            alert_values["slack_webhook_url"] = slack_url
        if pd_key := os.getenv("SENTINEL_PAGERDUTY_ROUTING_KEY"):
            alert_values["pagerduty_routing_key"] = pd_key
        if webhook_url := os.getenv("SENTINEL_WEBHOOK_URL"):
            alert_values["webhook_url"] = webhook_url
        if alert_values:
            env_values["alerts"] = AlertConfig(**alert_values)

        # Dashboard settings
        dashboard_values: dict[str, Any] = {}
        if api_url := os.getenv("SENTINEL_DASHBOARD_API_URL"):
            dashboard_values["api_url"] = api_url
        if dashboard_values:
            env_values["dashboard"] = DashboardConfig(**dashboard_values)

        # Metrics settings
        metrics_values: dict[str, Any] = {}
        if metrics_enabled := os.getenv("SENTINEL_METRICS_ENABLED"):
            metrics_values["enabled"] = metrics_enabled.lower() in ("true", "1", "yes")
        if metrics_interval := os.getenv("SENTINEL_METRICS_COLLECT_INTERVAL"):
            metrics_values["collect_interval_seconds"] = float(metrics_interval)
        if metrics_values:
            env_values["metrics"] = MetricsConfig(**metrics_values)

        # Top-level settings
        if log_level := os.getenv("SENTINEL_LOG_LEVEL"):
            env_values["log_level"] = log_level
        if debug := os.getenv("SENTINEL_DEBUG"):
            env_values["debug"] = debug.lower() in ("true", "1", "yes")

        return cls(**env_values)

    @classmethod
    def from_file(cls, path: str | Path) -> "SentinelConfig":
        """Load configuration from a TOML or JSON file.

        Args:
            path: Path to configuration file.

        Returns:
            Loaded configuration.
        """
        import json

        path = Path(path)
        content = path.read_text()

        if path.suffix == ".json":
            data = json.loads(content)
        elif path.suffix == ".toml":
            try:
                import tomllib
            except ImportError:
                import tomli as tomllib  # type: ignore[import-not-found]
            data = tomllib.loads(content)
        else:
            raise ValueError(f"Unsupported config file format: {path.suffix}")

        return cls(**data)

    def save(self, path: str | Path) -> None:
        """Save configuration to a JSON file.

        Args:
            path: Output file path.
        """
        import json

        path = Path(path)
        path.write_text(json.dumps(self.model_dump(), indent=2))


# Global configuration instance
_config: SentinelConfig | None = None


def get_config() -> SentinelConfig:
    """Get the global configuration instance.

    Returns:
        Global SentinelConfig instance.
    """
    global _config
    if _config is None:
        _config = SentinelConfig.from_env()
    return _config


def set_config(config: SentinelConfig) -> None:
    """Set the global configuration instance.

    Args:
        config: Configuration to set as global.
    """
    global _config
    _config = config


def reset_config() -> None:
    """Reset the global configuration to None."""
    global _config
    _config = None
