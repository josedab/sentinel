"""Drift commands for Sentinel CLI."""

from datetime import datetime, timedelta
from typing import Annotated

import typer

from sentinel.cli.client import get_client
from sentinel.cli.output import (
    console,
    print_drift_history_table,
    print_drift_status,
    print_error,
    print_json,
    print_success,
    print_yaml,
)

app = typer.Typer(help="Drift detection commands")


@app.command("status")
def drift_status(
    model_id: Annotated[str, typer.Argument(help="Model ID or name")],
    output: Annotated[
        str, typer.Option("--output", "-o", help="Output format: table, json, yaml")
    ] = "table",
) -> None:
    """Get current drift status for a model."""
    try:
        client = get_client()

        # Resolve model ID
        model_id = _resolve_model_id(client, model_id)

        status = client.get_drift_status(model_id)

        if output == "json":
            print_json(status)
        elif output == "yaml":
            print_yaml(status)
        else:
            print_drift_status(status)

    except typer.Exit:
        raise
    except Exception as e:
        print_error(f"Failed to get drift status: {e}")
        raise typer.Exit(1)


@app.command("check")
def drift_check(
    model_id: Annotated[str, typer.Argument(help="Model ID or name")],
    hours: Annotated[
        int, typer.Option("--hours", "-h", help="Hours of data to analyze")
    ] = 24,
    output: Annotated[
        str, typer.Option("--output", "-o", help="Output format: table, json, yaml")
    ] = "table",
) -> None:
    """Trigger an immediate drift check."""
    try:
        client = get_client()

        # Resolve model ID
        model_id = _resolve_model_id(client, model_id)

        end_time = datetime.utcnow()
        start_time = end_time - timedelta(hours=hours)

        console.print(f"[dim]Running drift check for last {hours} hours...[/dim]")

        report = client.trigger_drift_check(
            model_id=model_id,
            start_time=start_time,
            end_time=end_time,
        )

        print_success("Drift check completed")

        if output == "json":
            print_json(report)
        elif output == "yaml":
            print_yaml(report)
        else:
            # Convert report to status format for display
            status = {
                "overall_status": report.overall_status.value,
                "overall_score": report.overall_score,
                "timestamp": report.timestamp,
                "feature_results": [
                    {
                        "feature_name": r.feature_name,
                        "drift_score": r.drift_score,
                        "status": r.status.value,
                        "detector_type": r.detector_type,
                    }
                    for r in report.feature_results
                ],
            }
            print_drift_status(status)

    except typer.Exit:
        raise
    except Exception as e:
        print_error(f"Failed to run drift check: {e}")
        raise typer.Exit(1)


@app.command("history")
def drift_history(
    model_id: Annotated[str, typer.Argument(help="Model ID or name")],
    page: Annotated[int, typer.Option("--page", "-p", help="Page number")] = 1,
    page_size: Annotated[
        int, typer.Option("--page-size", "-s", help="Items per page")
    ] = 20,
    output: Annotated[
        str, typer.Option("--output", "-o", help="Output format: table, json, yaml")
    ] = "table",
) -> None:
    """View drift report history for a model."""
    try:
        client = get_client()

        # Resolve model ID
        model_id = _resolve_model_id(client, model_id)

        reports, total = client.get_drift_history(
            model_id=model_id,
            page=page,
            page_size=page_size,
        )

        if not reports:
            console.print("[dim]No drift reports found[/dim]")
            return

        if output == "json":
            print_json({
                "items": [r.model_dump() for r in reports],
                "total": total,
            })
        elif output == "yaml":
            print_yaml({
                "items": [r.model_dump() for r in reports],
                "total": total,
            })
        else:
            print_drift_history_table(reports)
            console.print(f"\n[dim]Showing {len(reports)} of {total} reports[/dim]")

    except typer.Exit:
        raise
    except Exception as e:
        print_error(f"Failed to get drift history: {e}")
        raise typer.Exit(1)


def _resolve_model_id(client: "SentinelClient", model_id_or_name: str) -> str:  # noqa: F821
    """Resolve a model ID or name to an ID.

    Args:
        client: Sentinel client.
        model_id_or_name: Model ID or name.

    Returns:
        Model ID.
    """
    # Try by ID first
    try:
        model = client.get_model(model_id_or_name)
        return model.id
    except Exception:
        pass

    # Try by name
    model = client.get_model_by_name(model_id_or_name)
    if model is None:
        print_error(f"Model not found: {model_id_or_name}")
        raise typer.Exit(1)
    return model.id
