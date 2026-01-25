"""Main CLI application for Sentinel."""

from typing import Optional

import typer

from sentinel.cli.commands import alerts, config_cmd, doctor, drift, models

app = typer.Typer(
    name="sentinel",
    help="Sentinel ML Monitoring CLI - Monitor ML models for drift and anomalies",
    no_args_is_help=True,
)

# Add subcommands
app.add_typer(models.app, name="models", help="Model management")
app.add_typer(drift.app, name="drift", help="Drift detection")
app.add_typer(alerts.app, name="alerts", help="Alert management")
app.add_typer(config_cmd.app, name="config", help="Configuration")
app.add_typer(doctor.app, name="doctor", help="Diagnostics")


@app.command("init")
def init(
    api_url: str = typer.Option(
        "http://localhost:8000", "--api-url", "-u", help="Sentinel API URL"
    ),
    api_key: Optional[str] = typer.Option(
        None, "--api-key", "-k", help="API key for authentication"
    ),
    interactive: bool = typer.Option(
        True, "--interactive/--no-interactive", "-i", help="Interactive setup"
    ),
) -> None:
    """Initialize Sentinel CLI configuration.

    This is an alias for 'sentinel config init'.
    """
    config_cmd.init_config(api_url=api_url, api_key=api_key, interactive=interactive)


@app.command("version")
def version() -> None:
    """Show Sentinel CLI version."""
    try:
        from sentinel import __version__

        typer.echo(f"Sentinel CLI v{__version__}")
    except ImportError:
        typer.echo("Sentinel CLI (version unknown)")


def main() -> None:
    """Main entry point for the CLI."""
    app()


if __name__ == "__main__":
    main()
