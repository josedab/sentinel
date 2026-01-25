"""Tests for CLI configuration management."""

import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest
import yaml

from sentinel.cli.config import (
    CLIConfig,
    get_config_dir,
    get_config_path,
    get_config_value,
    load_config,
    save_config,
    set_config_value,
)


class TestCLIConfig:
    """Tests for CLIConfig model."""

    def test_default_values(self) -> None:
        """Config has sensible defaults."""
        config = CLIConfig()
        assert config.api_url == "http://localhost:8000"
        assert config.api_key is None
        assert config.timeout == 30.0
        assert config.output_format == "table"

    def test_custom_values(self) -> None:
        """Config accepts custom values."""
        config = CLIConfig(
            api_url="https://api.example.com",
            api_key="secret-key",
            timeout=60.0,
            output_format="json",
        )
        assert config.api_url == "https://api.example.com"
        assert config.api_key == "secret-key"
        assert config.timeout == 60.0
        assert config.output_format == "json"

    def test_extra_fields_allowed(self) -> None:
        """Config allows extra fields for extensibility."""
        config = CLIConfig(custom_field="value")
        assert config.custom_field == "value"


class TestConfigPaths:
    """Tests for config path functions."""

    def test_get_config_dir_returns_path(self) -> None:
        """get_config_dir returns a Path object."""
        with patch.object(Path, "home", return_value=Path("/home/test")):
            with patch.object(Path, "mkdir"):
                config_dir = get_config_dir()
                assert isinstance(config_dir, Path)
                assert str(config_dir).endswith(".sentinel")

    def test_get_config_path_returns_yaml_file(self) -> None:
        """get_config_path returns path to config.yaml."""
        with patch("sentinel.cli.config.get_config_dir") as mock_get_dir:
            mock_get_dir.return_value = Path("/home/test/.sentinel")
            config_path = get_config_path()
            assert config_path == Path("/home/test/.sentinel/config.yaml")


class TestLoadConfig:
    """Tests for config loading."""

    def test_load_config_returns_defaults_when_no_file(self) -> None:
        """Returns default config when file doesn't exist."""
        with tempfile.TemporaryDirectory() as tmpdir:
            with patch(
                "sentinel.cli.config.get_config_path",
                return_value=Path(tmpdir) / "nonexistent.yaml",
            ):
                config = load_config()
                assert config.api_url == "http://localhost:8000"

    def test_load_config_reads_existing_file(self) -> None:
        """Loads config from existing file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_path = Path(tmpdir) / "config.yaml"
            config_data = {
                "api_url": "https://custom.api.com",
                "api_key": "my-key",
                "timeout": 45.0,
            }
            with open(config_path, "w") as f:
                yaml.dump(config_data, f)

            with patch(
                "sentinel.cli.config.get_config_path",
                return_value=config_path,
            ):
                config = load_config()
                assert config.api_url == "https://custom.api.com"
                assert config.api_key == "my-key"
                assert config.timeout == 45.0

    def test_load_config_handles_empty_file(self) -> None:
        """Handles empty config file gracefully."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_path = Path(tmpdir) / "config.yaml"
            config_path.touch()

            with patch(
                "sentinel.cli.config.get_config_path",
                return_value=config_path,
            ):
                config = load_config()
                assert config.api_url == "http://localhost:8000"

    def test_load_config_handles_invalid_yaml(self) -> None:
        """Handles invalid YAML gracefully."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_path = Path(tmpdir) / "config.yaml"
            with open(config_path, "w") as f:
                f.write("invalid: yaml: content: [")

            with patch(
                "sentinel.cli.config.get_config_path",
                return_value=config_path,
            ):
                config = load_config()
                assert config.api_url == "http://localhost:8000"


class TestSaveConfig:
    """Tests for config saving."""

    def test_save_config_creates_file(self) -> None:
        """Save creates config file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_path = Path(tmpdir) / "config.yaml"
            config = CLIConfig(
                api_url="https://saved.api.com",
                api_key="saved-key",
            )

            with patch(
                "sentinel.cli.config.get_config_path",
                return_value=config_path,
            ):
                save_config(config)

            assert config_path.exists()
            with open(config_path) as f:
                saved_data = yaml.safe_load(f)
            assert saved_data["api_url"] == "https://saved.api.com"
            assert saved_data["api_key"] == "saved-key"

    def test_save_config_excludes_none_values(self) -> None:
        """Save excludes None values from output."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_path = Path(tmpdir) / "config.yaml"
            config = CLIConfig(
                api_url="https://api.com",
                api_key=None,  # Should be excluded
            )

            with patch(
                "sentinel.cli.config.get_config_path",
                return_value=config_path,
            ):
                save_config(config)

            with open(config_path) as f:
                saved_data = yaml.safe_load(f)
            assert "api_key" not in saved_data


class TestGetSetConfigValue:
    """Tests for get/set config value functions."""

    def test_get_config_value(self) -> None:
        """get_config_value retrieves specific key."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_path = Path(tmpdir) / "config.yaml"
            config_data = {"api_url": "https://test.com", "timeout": 60.0}
            with open(config_path, "w") as f:
                yaml.dump(config_data, f)

            with patch(
                "sentinel.cli.config.get_config_path",
                return_value=config_path,
            ):
                assert get_config_value("api_url") == "https://test.com"
                assert get_config_value("timeout") == 60.0

    def test_get_config_value_returns_none_for_unknown_key(self) -> None:
        """get_config_value returns None for unknown keys."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_path = Path(tmpdir) / "nonexistent.yaml"

            with patch(
                "sentinel.cli.config.get_config_path",
                return_value=config_path,
            ):
                assert get_config_value("unknown_key") is None

    def test_set_config_value(self) -> None:
        """set_config_value updates config file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_path = Path(tmpdir) / "config.yaml"

            with patch(
                "sentinel.cli.config.get_config_path",
                return_value=config_path,
            ):
                set_config_value("api_url", "https://new-url.com")

            with open(config_path) as f:
                saved_data = yaml.safe_load(f)
            assert saved_data["api_url"] == "https://new-url.com"

    def test_set_config_value_converts_timeout_to_float(self) -> None:
        """set_config_value converts timeout to float."""
        with tempfile.TemporaryDirectory() as tmpdir:
            config_path = Path(tmpdir) / "config.yaml"

            with patch(
                "sentinel.cli.config.get_config_path",
                return_value=config_path,
            ):
                set_config_value("timeout", "45")

            with open(config_path) as f:
                saved_data = yaml.safe_load(f)
            assert saved_data["timeout"] == 45.0
            assert isinstance(saved_data["timeout"], float)
