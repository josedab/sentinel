"""Config commands for Sentinel CLI."""

from typing import Annotated, Optional

import typer

from sentinel.cli.config import (
    get_config_path,
    get_config_value,
    load_config,
    save_config,
    set_config_value,
)
from sentinel.cli.output import console, print_error, print_json, print_success, print_yaml

app = typer.Typer(help="Configuration commands")


@app.command("show")
def show_config(
    output: Annotated[
        str, typer.Option("--output", "-o", help="Output format: table, json, yaml")
    ] = "yaml",
) -> None:
    """Show current configuration."""
    config = load_config()
    config_path = get_config_path()

    console.print(f"[dim]Config file: {config_path}[/dim]\n")

    if output == "json":
        print_json(config.model_dump(exclude_none=True))
    else:
        print_yaml(config.model_dump(exclude_none=True))


@app.command("get")
def get_config(
    key: Annotated[str, typer.Argument(help="Configuration key")],
) -> None:
    """Get a specific configuration value."""
    value = get_config_value(key)

    if value is None:
        print_error(f"Configuration key not found: {key}")
        raise typer.Exit(1)

    console.print(value)


@app.command("set")
def set_config(
    key: Annotated[str, typer.Argument(help="Configuration key")],
    value: Annotated[str, typer.Argument(help="Value to set")],
) -> None:
    """Set a configuration value.

    Example:
        sentinel config set api_url http://localhost:8000
    """
    # Validate known keys
    known_keys = {"api_url", "api_key", "timeout", "output_format"}
    if key not in known_keys:
        print_error(f"Unknown configuration key: {key}")
        console.print(f"[dim]Valid keys: {', '.join(known_keys)}[/dim]")
        raise typer.Exit(1)

    # Handle None/empty values for api_key
    if key == "api_key" and value.lower() in ("none", "null", ""):
        value = None  # type: ignore[assignment]

    set_config_value(key, value)
    print_success(f"Set {key} = {value}")


@app.command("init")
def init_config(
    api_url: Annotated[
        str, typer.Option("--api-url", "-u", help="Sentinel API URL")
    ] = "http://localhost:8000",
    api_key: Annotated[
        Optional[str], typer.Option("--api-key", "-k", help="API key for authentication")
    ] = None,
    interactive: Annotated[
        bool, typer.Option("--interactive", "-i", help="Interactive setup")
    ] = False,
) -> None:
    """Initialize CLI configuration.

    Creates a configuration file at ~/.sentinel/config.yaml
    """
    if interactive:
        api_url = typer.prompt("API URL", default=api_url)
        api_key = typer.prompt("API key (leave empty if none)", default="", show_default=False)
        if not api_key:
            api_key = None

    from sentinel.cli.config import CLIConfig

    config = CLIConfig(api_url=api_url, api_key=api_key)
    save_config(config)

    config_path = get_config_path()
    print_success(f"Configuration saved to {config_path}")

    # Test connection
    console.print("\n[dim]Testing connection...[/dim]")
    try:
        from sentinel.cli.client import check_connection, create_client

        client = create_client(api_url=api_url, api_key=api_key)
        health = check_connection(client)
        print_success(f"Connected to Sentinel API v{health.get('version', 'unknown')}")
    except Exception as e:
        print_error(f"Connection failed: {e}")
        console.print("[dim]You can still use the CLI, but API calls will fail[/dim]")


@app.command("path")
def config_path() -> None:
    """Show configuration file path."""
    console.print(str(get_config_path()))
