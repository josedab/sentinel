"""CLI configuration management."""

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, ConfigDict, Field


class CLIConfig(BaseModel):
    """CLI configuration stored at ~/.sentinel/config.yaml."""

    model_config = ConfigDict(extra="allow")

    api_url: str = Field(default="http://localhost:8000")
    api_key: str | None = Field(default=None)
    timeout: float = Field(default=30.0)
    output_format: str = Field(default="table")  # table, json, yaml


def get_config_dir() -> Path:
    """Get the config directory path.

    Returns:
        Path to ~/.sentinel directory.
    """
    config_dir = Path.home() / ".sentinel"
    config_dir.mkdir(parents=True, exist_ok=True)
    return config_dir


def get_config_path() -> Path:
    """Get the config file path.

    Returns:
        Path to ~/.sentinel/config.yaml.
    """
    return get_config_dir() / "config.yaml"


def load_config() -> CLIConfig:
    """Load CLI configuration from file.

    Returns:
        CLIConfig instance.
    """
    config_path = get_config_path()

    if not config_path.exists():
        return CLIConfig()

    try:
        with open(config_path) as f:
            data = yaml.safe_load(f) or {}
        return CLIConfig(**data)
    except Exception:
        return CLIConfig()


def save_config(config: CLIConfig) -> None:
    """Save CLI configuration to file.

    Args:
        config: Configuration to save.
    """
    config_path = get_config_path()

    with open(config_path, "w") as f:
        yaml.dump(config.model_dump(exclude_none=True), f, default_flow_style=False)


def get_config_value(key: str) -> Any:
    """Get a specific config value.

    Args:
        key: Configuration key.

    Returns:
        Configuration value or None.
    """
    config = load_config()
    return getattr(config, key, None)


def set_config_value(key: str, value: Any) -> None:
    """Set a specific config value.

    Args:
        key: Configuration key.
        value: Value to set.
    """
    config = load_config()

    # Type conversion for known fields
    if key == "timeout":
        value = float(value)

    setattr(config, key, value)
    save_config(config)
