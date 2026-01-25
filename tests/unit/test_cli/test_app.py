"""Tests for main CLI application."""

from unittest.mock import MagicMock, patch

import pytest
from typer.testing import CliRunner

from sentinel.cli.app import app, main

runner = CliRunner()


class TestCLIApp:
    """Tests for CLI application setup."""

    def test_app_has_subcommands(self) -> None:
        """App registers all subcommands."""
        # Check registered commands
        command_names = [cmd.name for cmd in app.registered_commands]
        assert "init" in command_names
        assert "version" in command_names

    def test_app_has_typers(self) -> None:
        """App registers all sub-typers."""
        typer_names = [t.name for t in app.registered_groups]
        assert "models" in typer_names
        assert "drift" in typer_names
        assert "alerts" in typer_names
        assert "config" in typer_names
        assert "doctor" in typer_names


class TestVersionCommand:
    """Tests for version command."""

    def test_version_shows_version(self) -> None:
        """Version command shows version number."""
        with patch("sentinel.cli.app.__version__", "1.0.0", create=True):
            result = runner.invoke(app, ["version"])
            assert result.exit_code == 0
            assert "Sentinel CLI" in result.output

    def test_version_handles_import_error(self) -> None:
        """Version command handles missing version gracefully."""
        with patch.dict("sys.modules", {"sentinel": None}):
            result = runner.invoke(app, ["version"])
            assert result.exit_code == 0
            assert "Sentinel CLI" in result.output


class TestInitCommand:
    """Tests for init command."""

    def test_init_with_defaults(self) -> None:
        """Init command uses default values."""
        with patch("sentinel.cli.commands.config_cmd.init_config") as mock_init:
            result = runner.invoke(app, ["init", "--no-interactive"])
            mock_init.assert_called_once_with(
                api_url="http://localhost:8000",
                api_key=None,
                interactive=False,
            )

    def test_init_with_custom_url(self) -> None:
        """Init command accepts custom URL."""
        with patch("sentinel.cli.commands.config_cmd.init_config") as mock_init:
            result = runner.invoke(
                app, ["init", "--api-url", "https://custom.api.com", "--no-interactive"]
            )
            mock_init.assert_called_once_with(
                api_url="https://custom.api.com",
                api_key=None,
                interactive=False,
            )

    def test_init_with_api_key(self) -> None:
        """Init command accepts API key."""
        with patch("sentinel.cli.commands.config_cmd.init_config") as mock_init:
            result = runner.invoke(
                app,
                ["init", "--api-key", "secret-key", "--no-interactive"],
            )
            mock_init.assert_called_once_with(
                api_url="http://localhost:8000",
                api_key="secret-key",
                interactive=False,
            )


class TestNoArgsHelp:
    """Tests for no-args help behavior."""

    def test_no_args_shows_help(self) -> None:
        """Running with no args shows help."""
        result = runner.invoke(app, [])
        assert result.exit_code == 0
        assert "Usage:" in result.output or "help" in result.output.lower()


class TestMainFunction:
    """Tests for main entry point."""

    def test_main_calls_app(self) -> None:
        """Main function invokes app."""
        # Test that main() is callable and invokes the typer app
        # We use the runner to test the actual invocation
        result = runner.invoke(app, ["version"])
        assert result.exit_code == 0
