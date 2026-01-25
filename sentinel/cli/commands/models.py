"""Models commands for Sentinel CLI."""

from typing import Annotated, Optional

import typer

from sentinel.cli.client import get_client
from sentinel.cli.output import (
    console,
    print_error,
    print_json,
    print_model_detail,
    print_models_table,
    print_success,
    print_yaml,
)
from sentinel.core.models import Feature
from sentinel.core.types import DataType

app = typer.Typer(help="Model management commands")


@app.command("list")
def list_models(
    page: Annotated[int, typer.Option("--page", "-p", help="Page number")] = 1,
    page_size: Annotated[
        int, typer.Option("--page-size", "-s", help="Items per page")
    ] = 50,
    output: Annotated[
        str, typer.Option("--output", "-o", help="Output format: table, json, yaml")
    ] = "table",
) -> None:
    """List all registered models."""
    try:
        client = get_client()
        models, total = client.list_models(page=page, page_size=page_size)

        if not models:
            console.print("[dim]No models found[/dim]")
            return

        if output == "json":
            print_json({"items": [m.model_dump() for m in models], "total": total})
        elif output == "yaml":
            print_yaml({"items": [m.model_dump() for m in models], "total": total})
        else:
            print_models_table(models)
            console.print(f"\n[dim]Showing {len(models)} of {total} models[/dim]")

    except Exception as e:
        print_error(f"Failed to list models: {e}")
        raise typer.Exit(1)


@app.command("get")
def get_model(
    model_id: Annotated[str, typer.Argument(help="Model ID or name")],
    output: Annotated[
        str, typer.Option("--output", "-o", help="Output format: table, json, yaml")
    ] = "table",
) -> None:
    """Get details of a specific model."""
    try:
        client = get_client()

        # Try by ID first, then by name
        try:
            model = client.get_model(model_id)
        except Exception:
            model = client.get_model_by_name(model_id)
            if model is None:
                print_error(f"Model not found: {model_id}")
                raise typer.Exit(1)

        if output == "json":
            print_json(model)
        elif output == "yaml":
            print_yaml(model)
        else:
            print_model_detail(model)

    except typer.Exit:
        raise
    except Exception as e:
        print_error(f"Failed to get model: {e}")
        raise typer.Exit(1)


@app.command("register")
def register_model(
    name: Annotated[str, typer.Argument(help="Model name")],
    version: Annotated[str, typer.Option("--version", "-v", help="Model version")] = "1.0.0",
    description: Annotated[
        Optional[str], typer.Option("--description", "-d", help="Model description")
    ] = None,
    prediction_type: Annotated[
        str, typer.Option("--type", "-t", help="Prediction type: classification or regression")
    ] = "classification",
    features: Annotated[
        Optional[list[str]], typer.Option("--feature", "-f", help="Feature in format name:type")
    ] = None,
    warning_threshold: Annotated[
        float, typer.Option("--warning", help="Warning drift threshold")
    ] = 0.1,
    critical_threshold: Annotated[
        float, typer.Option("--critical", help="Critical drift threshold")
    ] = 0.2,
    output: Annotated[
        str, typer.Option("--output", "-o", help="Output format: table, json, yaml")
    ] = "table",
) -> None:
    """Register a new model.

    Example:
        sentinel models register my-model -f age:numeric -f gender:categorical
    """
    try:
        client = get_client()

        # Parse features
        feature_list = []
        if features:
            for feat_str in features:
                parts = feat_str.split(":")
                feat_name = parts[0]
                feat_type = DataType.UNKNOWN
                if len(parts) > 1:
                    try:
                        feat_type = DataType(parts[1].lower())
                    except ValueError:
                        print_error(f"Invalid feature type: {parts[1]}")
                        print_error("Valid types: numeric, categorical, text, unknown")
                        raise typer.Exit(1)

                feature_list.append(Feature(name=feat_name, data_type=feat_type))

        model = client.register_model(
            name=name,
            version=version,
            description=description,
            prediction_type=prediction_type,
            features=feature_list if feature_list else None,
            warning_threshold=warning_threshold,
            critical_threshold=critical_threshold,
        )

        print_success(f"Model registered: {model.id}")

        if output == "json":
            print_json(model)
        elif output == "yaml":
            print_yaml(model)
        else:
            print_model_detail(model)

    except typer.Exit:
        raise
    except Exception as e:
        print_error(f"Failed to register model: {e}")
        raise typer.Exit(1)


@app.command("delete")
def delete_model(
    model_id: Annotated[str, typer.Argument(help="Model ID")],
    force: Annotated[bool, typer.Option("--force", "-f", help="Skip confirmation")] = False,
) -> None:
    """Delete a model and all associated data."""
    try:
        client = get_client()

        # Get model info first
        try:
            model = client.get_model(model_id)
        except Exception:
            model = client.get_model_by_name(model_id)
            if model is None:
                print_error(f"Model not found: {model_id}")
                raise typer.Exit(1)
            model_id = model.id

        if not force:
            confirm = typer.confirm(
                f"Are you sure you want to delete model '{model.name}'? "
                "This will delete all associated predictions and drift reports."
            )
            if not confirm:
                console.print("[dim]Cancelled[/dim]")
                return

        client.delete_model(model_id)
        print_success(f"Model deleted: {model.name}")

    except typer.Exit:
        raise
    except Exception as e:
        print_error(f"Failed to delete model: {e}")
        raise typer.Exit(1)
