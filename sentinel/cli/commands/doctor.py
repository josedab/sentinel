"""Doctor command for Sentinel CLI."""

from typing import Annotated

import typer

from sentinel.cli.config import get_config_path, load_config
from sentinel.cli.output import console, print_error, print_success, print_warning

app = typer.Typer(help="Diagnose connectivity and configuration issues")


@app.callback(invoke_without_command=True)
def doctor(
    ctx: typer.Context,
    verbose: Annotated[bool, typer.Option("--verbose", "-v", help="Verbose output")] = False,
) -> None:
    """Run diagnostic checks on Sentinel CLI configuration and connectivity."""
    if ctx.invoked_subcommand is not None:
        return

    console.print("[bold]Sentinel CLI Doctor[/bold]\n")

    all_passed = True

    # Check 1: Config file
    console.print("[bold]1. Configuration[/bold]")
    config_path = get_config_path()

    if config_path.exists():
        print_success(f"Config file exists: {config_path}")
        config = load_config()
        if verbose:
            console.print(f"   API URL: {config.api_url}")
            console.print(f"   API Key: {'***' if config.api_key else 'Not set'}")
            console.print(f"   Timeout: {config.timeout}s")
    else:
        print_warning(f"Config file not found: {config_path}")
        console.print("   [dim]Run 'sentinel config init' to create one[/dim]")
        config = load_config()  # Use defaults

    # Check 2: API connectivity
    console.print("\n[bold]2. API Connectivity[/bold]")
    try:
        from sentinel.cli.client import create_client

        client = create_client()

        # Health check
        health = client.health_check()
        print_success(f"Health check passed: {health.get('status', 'unknown')}")

        if verbose:
            console.print(f"   Version: {health.get('version', 'unknown')}")

    except Exception as e:
        print_error(f"Health check failed: {e}")
        all_passed = False

    # Check 3: Readiness
    console.print("\n[bold]3. API Readiness[/bold]")
    try:
        from sentinel.cli.client import create_client

        client = create_client()
        ready = client.readiness_check()
        status = ready.get("status", "unknown")

        if status == "ready":
            print_success(f"Readiness check passed: {status}")
        else:
            print_warning(f"Readiness check: {status}")

        if verbose:
            components = ready.get("components", {})
            for name, comp_status in components.items():
                if comp_status == "healthy":
                    console.print(f"   {name}: [green]{comp_status}[/green]")
                else:
                    console.print(f"   {name}: [yellow]{comp_status}[/yellow]")

    except Exception as e:
        print_error(f"Readiness check failed: {e}")
        all_passed = False

    # Check 4: Models access
    console.print("\n[bold]4. API Access[/bold]")
    try:
        from sentinel.cli.client import create_client

        client = create_client()
        models, total = client.list_models(page_size=1)
        print_success(f"Can list models: {total} models found")

    except Exception as e:
        print_error(f"API access failed: {e}")
        if "401" in str(e) or "Unauthorized" in str(e):
            console.print("   [dim]Check your API key configuration[/dim]")
        all_passed = False

    # Summary
    console.print("\n" + "=" * 40)
    if all_passed:
        print_success("All checks passed!")
    else:
        print_error("Some checks failed. See details above.")
        raise typer.Exit(1)
