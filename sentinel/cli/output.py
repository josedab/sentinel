"""Rich output formatters for CLI."""

import json
from datetime import datetime
from typing import Any

import yaml
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

console = Console()
error_console = Console(stderr=True)


# Status colors
STATUS_COLORS = {
    "ok": "green",
    "warning": "yellow",
    "critical": "red",
    "unknown": "dim",
    "healthy": "green",
    "unhealthy": "red",
}


def print_success(message: str) -> None:
    """Print a success message.

    Args:
        message: Message to print.
    """
    console.print(f"[green]✓[/green] {message}")


def print_error(message: str) -> None:
    """Print an error message.

    Args:
        message: Message to print.
    """
    error_console.print(f"[red]✗[/red] {message}")


def print_warning(message: str) -> None:
    """Print a warning message.

    Args:
        message: Message to print.
    """
    console.print(f"[yellow]![/yellow] {message}")


def print_info(message: str) -> None:
    """Print an info message.

    Args:
        message: Message to print.
    """
    console.print(f"[blue]i[/blue] {message}")


def format_datetime(dt: datetime | str | None) -> str:
    """Format a datetime for display.

    Args:
        dt: Datetime to format.

    Returns:
        Formatted string.
    """
    if dt is None:
        return "-"
    if isinstance(dt, str):
        try:
            dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
        except ValueError:
            return dt
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def format_status(status: str) -> Text:
    """Format a status with color.

    Args:
        status: Status string.

    Returns:
        Rich Text object.
    """
    color = STATUS_COLORS.get(status.lower(), "white")
    return Text(status.upper(), style=color)


def print_json(data: Any) -> None:
    """Print data as JSON.

    Args:
        data: Data to print.
    """
    if hasattr(data, "model_dump"):
        data = data.model_dump()
    console.print_json(json.dumps(data, default=str, indent=2))


def print_yaml(data: Any) -> None:
    """Print data as YAML.

    Args:
        data: Data to print.
    """
    if hasattr(data, "model_dump"):
        data = data.model_dump()
    console.print(yaml.dump(data, default_flow_style=False))


def print_models_table(models: list[Any]) -> None:
    """Print models in a table format.

    Args:
        models: List of model configs.
    """
    table = Table(title="Models")
    table.add_column("ID", style="cyan", no_wrap=True)
    table.add_column("Name", style="bold")
    table.add_column("Version")
    table.add_column("Type")
    table.add_column("Features", justify="right")
    table.add_column("Created")

    for model in models:
        if hasattr(model, "model_dump"):
            model = model.model_dump()
        table.add_row(
            model.get("id", "")[:8] + "...",
            model.get("name", ""),
            model.get("version", ""),
            model.get("prediction_type", ""),
            str(len(model.get("features", []))),
            format_datetime(model.get("created_at")),
        )

    console.print(table)


def print_model_detail(model: Any) -> None:
    """Print model details.

    Args:
        model: Model config.
    """
    if hasattr(model, "model_dump"):
        model = model.model_dump()

    content = []
    content.append(f"[bold]ID:[/bold] {model.get('id', '')}")
    content.append(f"[bold]Name:[/bold] {model.get('name', '')}")
    content.append(f"[bold]Version:[/bold] {model.get('version', '')}")
    content.append(f"[bold]Type:[/bold] {model.get('prediction_type', '')}")
    content.append(f"[bold]Description:[/bold] {model.get('description', '-')}")
    content.append(f"[bold]Created:[/bold] {format_datetime(model.get('created_at'))}")
    content.append(f"[bold]Updated:[/bold] {format_datetime(model.get('updated_at'))}")

    # Thresholds
    content.append("")
    content.append(
        f"[bold]Warning Threshold:[/bold] {model.get('warning_threshold', 0.1)}"
    )
    content.append(
        f"[bold]Critical Threshold:[/bold] {model.get('critical_threshold', 0.2)}"
    )

    console.print(
        Panel("\n".join(content), title=f"Model: {model.get('name', '')}", expand=False)
    )

    # Features table
    features = model.get("features", [])
    if features:
        feat_table = Table(title="Features")
        feat_table.add_column("Name", style="cyan")
        feat_table.add_column("Type")
        feat_table.add_column("Importance", justify="right")
        feat_table.add_column("Description")

        for feat in features:
            feat_table.add_row(
                feat.get("name", ""),
                feat.get("data_type", ""),
                str(feat.get("importance", "-")),
                feat.get("description", "-"),
            )

        console.print(feat_table)


def print_drift_status(status: dict[str, Any]) -> None:
    """Print drift status.

    Args:
        status: Drift status dict.
    """
    overall = status.get("overall_status", "unknown")
    score = status.get("overall_score", 0)

    panel_content = []
    panel_content.append(f"[bold]Status:[/bold] {format_status(overall)}")
    panel_content.append(f"[bold]Score:[/bold] {score:.4f}")
    panel_content.append(f"[bold]Last Check:[/bold] {format_datetime(status.get('timestamp'))}")

    console.print(
        Panel("\n".join(panel_content), title="Drift Status", expand=False)
    )

    # Feature results
    feature_results = status.get("feature_results", [])
    if feature_results:
        feat_table = Table(title="Feature Drift")
        feat_table.add_column("Feature", style="cyan")
        feat_table.add_column("Score", justify="right")
        feat_table.add_column("Status")
        feat_table.add_column("Detector")

        for result in feature_results:
            feat_table.add_row(
                result.get("feature_name", ""),
                f"{result.get('drift_score', 0):.4f}",
                format_status(result.get("status", "unknown")),
                result.get("detector_type", ""),
            )

        console.print(feat_table)


def print_alerts_table(alerts: list[Any]) -> None:
    """Print alerts in a table format.

    Args:
        alerts: List of alerts.
    """
    table = Table(title="Alerts")
    table.add_column("ID", style="cyan", no_wrap=True)
    table.add_column("Model")
    table.add_column("Severity")
    table.add_column("Title")
    table.add_column("Acknowledged")
    table.add_column("Time")

    for alert in alerts:
        if hasattr(alert, "model_dump"):
            alert = alert.model_dump()

        ack_status = "[green]Yes[/green]" if alert.get("acknowledged") else "[red]No[/red]"
        severity = alert.get("severity", "unknown")
        sev_color = STATUS_COLORS.get(severity, "white")

        table.add_row(
            alert.get("id", "")[:8] + "...",
            alert.get("model_id", "")[:8] + "...",
            Text(severity.upper(), style=sev_color),
            alert.get("title", ""),
            ack_status,
            format_datetime(alert.get("timestamp")),
        )

    console.print(table)


def print_drift_history_table(reports: list[Any]) -> None:
    """Print drift history in a table format.

    Args:
        reports: List of drift reports.
    """
    table = Table(title="Drift History")
    table.add_column("ID", style="cyan", no_wrap=True)
    table.add_column("Status")
    table.add_column("Score", justify="right")
    table.add_column("Samples", justify="right")
    table.add_column("Drifted Features", justify="right")
    table.add_column("Time")

    for report in reports:
        if hasattr(report, "model_dump"):
            report = report.model_dump()

        status = report.get("overall_status", "unknown")
        feature_results = report.get("feature_results", [])
        drifted_count = sum(
            1 for r in feature_results if r.get("status", "").lower() in ("warning", "critical")
        )

        table.add_row(
            report.get("id", "")[:8] + "...",
            format_status(status),
            f"{report.get('overall_score', 0):.4f}",
            str(report.get("n_current", 0)),
            str(drifted_count),
            format_datetime(report.get("timestamp")),
        )

    console.print(table)
