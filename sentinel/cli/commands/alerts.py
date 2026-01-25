"""Alerts commands for Sentinel CLI."""

from typing import Annotated, Optional

import typer

from sentinel.cli.client import get_client
from sentinel.cli.output import (
    console,
    print_alerts_table,
    print_error,
    print_json,
    print_success,
    print_yaml,
)

app = typer.Typer(help="Alert management commands")


@app.command("list")
def list_alerts(
    model_id: Annotated[
        Optional[str], typer.Option("--model", "-m", help="Filter by model ID")
    ] = None,
    acknowledged: Annotated[
        Optional[bool], typer.Option("--ack/--no-ack", help="Filter by acknowledgment status")
    ] = None,
    page: Annotated[int, typer.Option("--page", "-p", help="Page number")] = 1,
    page_size: Annotated[
        int, typer.Option("--page-size", "-s", help="Items per page")
    ] = 50,
    output: Annotated[
        str, typer.Option("--output", "-o", help="Output format: table, json, yaml")
    ] = "table",
) -> None:
    """List alerts with optional filtering."""
    try:
        client = get_client()

        alerts, total = client.list_alerts(
            model_id=model_id,
            acknowledged=acknowledged,
            page=page,
            page_size=page_size,
        )

        if not alerts:
            console.print("[dim]No alerts found[/dim]")
            return

        if output == "json":
            print_json({"items": [a.model_dump() for a in alerts], "total": total})
        elif output == "yaml":
            print_yaml({"items": [a.model_dump() for a in alerts], "total": total})
        else:
            print_alerts_table(alerts)
            console.print(f"\n[dim]Showing {len(alerts)} of {total} alerts[/dim]")

    except Exception as e:
        print_error(f"Failed to list alerts: {e}")
        raise typer.Exit(1)


@app.command("ack")
def acknowledge_alert(
    alert_id: Annotated[str, typer.Argument(help="Alert ID to acknowledge")],
    by: Annotated[
        Optional[str], typer.Option("--by", "-b", help="Who is acknowledging")
    ] = None,
) -> None:
    """Acknowledge an alert."""
    try:
        client = get_client()

        alert = client.acknowledge_alert(alert_id=alert_id, acknowledged_by=by)

        print_success(f"Alert acknowledged: {alert.id}")

    except Exception as e:
        print_error(f"Failed to acknowledge alert: {e}")
        raise typer.Exit(1)


@app.command("summary")
def alerts_summary(
    output: Annotated[
        str, typer.Option("--output", "-o", help="Output format: table, json, yaml")
    ] = "table",
) -> None:
    """Show alerts summary."""
    try:
        client = get_client()

        # Get unacknowledged alerts
        unacked, unacked_total = client.list_alerts(acknowledged=False, page_size=1)

        # Get acknowledged alerts
        acked, acked_total = client.list_alerts(acknowledged=True, page_size=1)

        # Count by severity
        all_alerts, total = client.list_alerts(page_size=1000)

        severity_counts = {"warning": 0, "critical": 0, "info": 0}
        for alert in all_alerts:
            sev = alert.severity.value.lower()
            if sev in severity_counts:
                severity_counts[sev] += 1

        summary = {
            "total": total,
            "unacknowledged": unacked_total,
            "acknowledged": acked_total,
            "by_severity": severity_counts,
        }

        if output == "json":
            print_json(summary)
        elif output == "yaml":
            print_yaml(summary)
        else:
            console.print("\n[bold]Alerts Summary[/bold]")
            console.print(f"  Total:          {total}")
            console.print(f"  Unacknowledged: [red]{unacked_total}[/red]")
            console.print(f"  Acknowledged:   [green]{acked_total}[/green]")
            console.print("\n[bold]By Severity:[/bold]")
            console.print(f"  Critical: [red]{severity_counts['critical']}[/red]")
            console.print(f"  Warning:  [yellow]{severity_counts['warning']}[/yellow]")
            console.print(f"  Info:     [blue]{severity_counts['info']}[/blue]")

    except Exception as e:
        print_error(f"Failed to get alerts summary: {e}")
        raise typer.Exit(1)
