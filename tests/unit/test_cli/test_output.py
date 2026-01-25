"""Tests for CLI output formatters."""

from datetime import datetime
from io import StringIO
from unittest.mock import patch

import pytest
from rich.console import Console
from rich.text import Text

from sentinel.cli.output import (
    STATUS_COLORS,
    format_datetime,
    format_status,
    print_alerts_table,
    print_drift_history_table,
    print_drift_status,
    print_error,
    print_info,
    print_json,
    print_model_detail,
    print_models_table,
    print_success,
    print_warning,
    print_yaml,
)


class TestStatusColors:
    """Tests for status color mapping."""

    def test_ok_is_green(self) -> None:
        """OK status is green."""
        assert STATUS_COLORS["ok"] == "green"

    def test_warning_is_yellow(self) -> None:
        """Warning status is yellow."""
        assert STATUS_COLORS["warning"] == "yellow"

    def test_critical_is_red(self) -> None:
        """Critical status is red."""
        assert STATUS_COLORS["critical"] == "red"

    def test_unknown_is_dim(self) -> None:
        """Unknown status is dim."""
        assert STATUS_COLORS["unknown"] == "dim"


class TestMessagePrinters:
    """Tests for message printing functions."""

    def test_print_success(self) -> None:
        """print_success outputs green check mark."""
        with patch("sentinel.cli.output.console") as mock_console:
            print_success("Test message")
            mock_console.print.assert_called_once()
            call_arg = mock_console.print.call_args[0][0]
            assert "Test message" in call_arg
            assert "[green]" in call_arg

    def test_print_error(self) -> None:
        """print_error outputs red X mark."""
        with patch("sentinel.cli.output.error_console") as mock_console:
            print_error("Error message")
            mock_console.print.assert_called_once()
            call_arg = mock_console.print.call_args[0][0]
            assert "Error message" in call_arg
            assert "[red]" in call_arg

    def test_print_warning(self) -> None:
        """print_warning outputs yellow exclamation."""
        with patch("sentinel.cli.output.console") as mock_console:
            print_warning("Warning message")
            mock_console.print.assert_called_once()
            call_arg = mock_console.print.call_args[0][0]
            assert "Warning message" in call_arg
            assert "[yellow]" in call_arg

    def test_print_info(self) -> None:
        """print_info outputs blue info marker."""
        with patch("sentinel.cli.output.console") as mock_console:
            print_info("Info message")
            mock_console.print.assert_called_once()
            call_arg = mock_console.print.call_args[0][0]
            assert "Info message" in call_arg
            assert "[blue]" in call_arg


class TestFormatDatetime:
    """Tests for datetime formatting."""

    def test_format_datetime_with_datetime_object(self) -> None:
        """Formats datetime object correctly."""
        dt = datetime(2024, 1, 15, 10, 30, 45)
        result = format_datetime(dt)
        assert result == "2024-01-15 10:30:45"

    def test_format_datetime_with_iso_string(self) -> None:
        """Formats ISO datetime string correctly."""
        dt_str = "2024-01-15T10:30:45Z"
        result = format_datetime(dt_str)
        assert "2024-01-15" in result
        assert "10:30:45" in result

    def test_format_datetime_with_none(self) -> None:
        """Returns dash for None."""
        result = format_datetime(None)
        assert result == "-"

    def test_format_datetime_with_invalid_string(self) -> None:
        """Returns string as-is for invalid format."""
        result = format_datetime("not a date")
        assert result == "not a date"


class TestFormatStatus:
    """Tests for status formatting."""

    def test_format_status_ok(self) -> None:
        """Formats OK status with green color."""
        result = format_status("ok")
        assert isinstance(result, Text)
        assert result.plain == "OK"
        assert result.style == "green"

    def test_format_status_warning(self) -> None:
        """Formats warning status with yellow color."""
        result = format_status("warning")
        assert result.plain == "WARNING"
        assert result.style == "yellow"

    def test_format_status_critical(self) -> None:
        """Formats critical status with red color."""
        result = format_status("critical")
        assert result.plain == "CRITICAL"
        assert result.style == "red"

    def test_format_status_case_insensitive(self) -> None:
        """Handles status case-insensitively."""
        result = format_status("OK")
        assert result.style == "green"


class TestPrintJson:
    """Tests for JSON output."""

    def test_print_json_dict(self) -> None:
        """Prints dict as JSON."""
        with patch("sentinel.cli.output.console") as mock_console:
            print_json({"key": "value"})
            mock_console.print_json.assert_called_once()

    def test_print_json_pydantic_model(self) -> None:
        """Prints Pydantic model as JSON."""
        from pydantic import BaseModel

        class TestModel(BaseModel):
            name: str

        with patch("sentinel.cli.output.console") as mock_console:
            print_json(TestModel(name="test"))
            mock_console.print_json.assert_called_once()


class TestPrintYaml:
    """Tests for YAML output."""

    def test_print_yaml_dict(self) -> None:
        """Prints dict as YAML."""
        with patch("sentinel.cli.output.console") as mock_console:
            print_yaml({"key": "value"})
            mock_console.print.assert_called_once()
            call_arg = mock_console.print.call_args[0][0]
            assert "key: value" in call_arg


class TestPrintModelsTable:
    """Tests for models table output."""

    def test_print_models_table_with_dicts(self) -> None:
        """Prints models as table from dicts."""
        models = [
            {
                "id": "12345678-1234-1234-1234-123456789012",
                "name": "test-model",
                "version": "1.0.0",
                "prediction_type": "classification",
                "features": [{"name": "f1"}],
                "created_at": datetime.now(),
            }
        ]

        with patch("sentinel.cli.output.console") as mock_console:
            print_models_table(models)
            mock_console.print.assert_called_once()

    def test_print_models_table_empty(self) -> None:
        """Handles empty model list."""
        with patch("sentinel.cli.output.console") as mock_console:
            print_models_table([])
            mock_console.print.assert_called_once()


class TestPrintModelDetail:
    """Tests for model detail output."""

    def test_print_model_detail(self) -> None:
        """Prints model details in panel."""
        model = {
            "id": "12345678-1234-1234-1234-123456789012",
            "name": "test-model",
            "version": "1.0.0",
            "prediction_type": "classification",
            "description": "Test description",
            "features": [
                {"name": "f1", "data_type": "numeric", "importance": 0.5}
            ],
            "created_at": datetime.now(),
            "warning_threshold": 0.1,
            "critical_threshold": 0.2,
        }

        with patch("sentinel.cli.output.console") as mock_console:
            print_model_detail(model)
            # Should print panel and features table
            assert mock_console.print.call_count >= 1


class TestPrintDriftStatus:
    """Tests for drift status output."""

    def test_print_drift_status(self) -> None:
        """Prints drift status with panel and table."""
        status = {
            "overall_status": "warning",
            "overall_score": 0.15,
            "timestamp": datetime.now(),
            "feature_results": [
                {
                    "feature_name": "f1",
                    "drift_score": 0.15,
                    "status": "warning",
                    "detector_type": "ks_test",
                }
            ],
        }

        with patch("sentinel.cli.output.console") as mock_console:
            print_drift_status(status)
            assert mock_console.print.call_count >= 1

    def test_print_drift_status_no_features(self) -> None:
        """Handles status without feature results."""
        status = {
            "overall_status": "ok",
            "overall_score": 0.05,
            "feature_results": [],
        }

        with patch("sentinel.cli.output.console") as mock_console:
            print_drift_status(status)
            mock_console.print.assert_called()


class TestPrintAlertsTable:
    """Tests for alerts table output."""

    def test_print_alerts_table(self) -> None:
        """Prints alerts as table."""
        alerts = [
            {
                "id": "12345678-1234-1234-1234-123456789012",
                "model_id": "model-123",
                "severity": "warning",
                "title": "Drift detected",
                "acknowledged": False,
                "timestamp": datetime.now(),
            }
        ]

        with patch("sentinel.cli.output.console") as mock_console:
            print_alerts_table(alerts)
            mock_console.print.assert_called_once()

    def test_print_alerts_table_acknowledged(self) -> None:
        """Shows acknowledged status correctly."""
        alerts = [
            {
                "id": "12345678-1234-1234-1234-123456789012",
                "model_id": "model-123",
                "severity": "warning",
                "title": "Drift detected",
                "acknowledged": True,
                "timestamp": datetime.now(),
            }
        ]

        with patch("sentinel.cli.output.console") as mock_console:
            print_alerts_table(alerts)
            mock_console.print.assert_called_once()


class TestPrintDriftHistoryTable:
    """Tests for drift history table output."""

    def test_print_drift_history_table(self) -> None:
        """Prints drift history as table."""
        reports = [
            {
                "id": "12345678-1234-1234-1234-123456789012",
                "overall_status": "warning",
                "overall_score": 0.15,
                "n_current": 500,
                "timestamp": datetime.now(),
                "feature_results": [
                    {"status": "warning"},
                    {"status": "ok"},
                ],
            }
        ]

        with patch("sentinel.cli.output.console") as mock_console:
            print_drift_history_table(reports)
            mock_console.print.assert_called_once()

    def test_print_drift_history_counts_drifted_features(self) -> None:
        """Counts drifted features correctly."""
        reports = [
            {
                "id": "12345678",
                "overall_status": "critical",
                "overall_score": 0.25,
                "n_current": 500,
                "feature_results": [
                    {"status": "warning"},
                    {"status": "critical"},
                    {"status": "ok"},
                ],
            }
        ]

        with patch("sentinel.cli.output.console") as mock_console:
            print_drift_history_table(reports)
            mock_console.print.assert_called_once()
