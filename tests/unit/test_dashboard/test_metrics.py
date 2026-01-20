"""Tests for dashboard metric components."""

from unittest.mock import MagicMock, patch

import pytest


class TestMetricCard:
    """Tests for metric_card function."""

    @patch("sentinel.dashboard.components.metrics.st")
    def test_displays_basic_metric(self, mock_st: MagicMock) -> None:
        """Test that metric_card calls st.metric with correct args."""
        from sentinel.dashboard.components.metrics import metric_card

        metric_card(label="Test", value=100)

        mock_st.metric.assert_called_once_with(
            label="Test",
            value=100,
            delta=None,
            delta_color="normal",
            help=None,
        )

    @patch("sentinel.dashboard.components.metrics.st")
    def test_displays_metric_with_delta(self, mock_st: MagicMock) -> None:
        """Test metric_card with delta value."""
        from sentinel.dashboard.components.metrics import metric_card

        metric_card(label="Score", value=85, delta=5)

        mock_st.metric.assert_called_once_with(
            label="Score",
            value=85,
            delta=5,
            delta_color="normal",
            help=None,
        )

    @patch("sentinel.dashboard.components.metrics.st")
    def test_displays_metric_with_inverse_delta(self, mock_st: MagicMock) -> None:
        """Test metric_card with inverse delta color."""
        from sentinel.dashboard.components.metrics import metric_card

        metric_card(label="Errors", value=10, delta=-2, delta_color="inverse")

        mock_st.metric.assert_called_once_with(
            label="Errors",
            value=10,
            delta=-2,
            delta_color="inverse",
            help=None,
        )

    @patch("sentinel.dashboard.components.metrics.st")
    def test_displays_metric_with_help(self, mock_st: MagicMock) -> None:
        """Test metric_card with help text."""
        from sentinel.dashboard.components.metrics import metric_card

        metric_card(label="Accuracy", value="95%", help_text="Model accuracy")

        mock_st.metric.assert_called_once_with(
            label="Accuracy",
            value="95%",
            delta=None,
            delta_color="normal",
            help="Model accuracy",
        )


class TestStatusBadge:
    """Tests for status_badge function."""

    @patch("sentinel.dashboard.components.metrics.st")
    def test_displays_no_drift_badge(self, mock_st: MagicMock) -> None:
        """Test status_badge for no_drift status."""
        from sentinel.dashboard.components.metrics import status_badge

        status_badge(status="no_drift")

        mock_st.markdown.assert_called_once()
        call_args = mock_st.markdown.call_args
        html_content = call_args[0][0]
        assert "#28a745" in html_content  # Green color
        assert "Healthy" in html_content

    @patch("sentinel.dashboard.components.metrics.st")
    def test_displays_warning_badge(self, mock_st: MagicMock) -> None:
        """Test status_badge for warning status."""
        from sentinel.dashboard.components.metrics import status_badge

        status_badge(status="warning")

        call_args = mock_st.markdown.call_args
        html_content = call_args[0][0]
        assert "#ffc107" in html_content  # Yellow/orange color
        assert "Warning" in html_content

    @patch("sentinel.dashboard.components.metrics.st")
    def test_displays_critical_badge(self, mock_st: MagicMock) -> None:
        """Test status_badge for critical status."""
        from sentinel.dashboard.components.metrics import status_badge

        status_badge(status="critical")

        call_args = mock_st.markdown.call_args
        html_content = call_args[0][0]
        assert "#dc3545" in html_content  # Red color
        assert "Critical" in html_content

    @patch("sentinel.dashboard.components.metrics.st")
    def test_displays_unknown_badge(self, mock_st: MagicMock) -> None:
        """Test status_badge for unknown status."""
        from sentinel.dashboard.components.metrics import status_badge

        status_badge(status="unknown")

        call_args = mock_st.markdown.call_args
        html_content = call_args[0][0]
        assert "#6c757d" in html_content  # Gray color
        assert "Unknown" in html_content

    @patch("sentinel.dashboard.components.metrics.st")
    def test_different_sizes(self, mock_st: MagicMock) -> None:
        """Test status_badge with different sizes."""
        from sentinel.dashboard.components.metrics import status_badge

        status_badge(status="no_drift", size="small")
        html_small = mock_st.markdown.call_args[0][0]
        assert "12px" in html_small

        mock_st.reset_mock()
        status_badge(status="no_drift", size="large")
        html_large = mock_st.markdown.call_args[0][0]
        assert "18px" in html_large

    @patch("sentinel.dashboard.components.metrics.st")
    def test_unknown_status_uses_title_case(self, mock_st: MagicMock) -> None:
        """Test that unknown status values are title-cased."""
        from sentinel.dashboard.components.metrics import status_badge

        status_badge(status="custom_status")

        call_args = mock_st.markdown.call_args
        html_content = call_args[0][0]
        assert "Custom_Status" in html_content


class TestModelHealthCard:
    """Tests for model_health_card function."""

    @patch("sentinel.dashboard.components.metrics.st")
    def test_displays_model_info(self, mock_st: MagicMock) -> None:
        """Test that model_health_card displays model information."""
        from sentinel.dashboard.components.metrics import model_health_card

        # Mock container context manager
        mock_st.container.return_value.__enter__ = MagicMock()
        mock_st.container.return_value.__exit__ = MagicMock()
        mock_st.columns.return_value = [MagicMock(), MagicMock()]

        model_health_card(
            name="Test Model",
            model_id="abc123def456",
            status="no_drift",
            score=0.05,
        )

        # Check that markdown was called with model info
        markdown_calls = [str(c) for c in mock_st.markdown.call_args_list]
        assert any("Test Model" in str(c) for c in markdown_calls)

    @patch("sentinel.dashboard.components.metrics.st")
    def test_displays_last_check(self, mock_st: MagicMock) -> None:
        """Test that last_check is displayed when provided."""
        from sentinel.dashboard.components.metrics import model_health_card

        mock_st.container.return_value.__enter__ = MagicMock()
        mock_st.container.return_value.__exit__ = MagicMock()
        mock_st.columns.return_value = [MagicMock(), MagicMock()]

        model_health_card(
            name="Model",
            model_id="abc123",
            status="warning",
            score=0.15,
            last_check="2024-01-15 10:30:00",
        )

        mock_st.caption.assert_called()
        caption_text = str(mock_st.caption.call_args)
        assert "2024-01-15 10:30:00" in caption_text

    @patch("sentinel.dashboard.components.metrics.st")
    def test_truncates_model_id(self, mock_st: MagicMock) -> None:
        """Test that long model IDs are truncated."""
        from sentinel.dashboard.components.metrics import model_health_card

        mock_st.container.return_value.__enter__ = MagicMock()
        mock_st.container.return_value.__exit__ = MagicMock()
        mock_st.columns.return_value = [MagicMock(), MagicMock()]

        long_id = "abcdefghijklmnopqrstuvwxyz"
        model_health_card(
            name="Model",
            model_id=long_id,
            status="no_drift",
            score=0.02,
        )

        markdown_calls = mock_st.markdown.call_args_list
        # Check that ID is truncated (only first 8 chars shown)
        assert any("abcdefgh..." in str(c) for c in markdown_calls)

    @patch("sentinel.dashboard.components.metrics.st")
    def test_border_color_by_status(self, mock_st: MagicMock) -> None:
        """Test that border color changes based on status."""
        from sentinel.dashboard.components.metrics import model_health_card

        mock_st.container.return_value.__enter__ = MagicMock()
        mock_st.container.return_value.__exit__ = MagicMock()
        mock_st.columns.return_value = [MagicMock(), MagicMock()]

        # Test critical status
        model_health_card(
            name="Model",
            model_id="123",
            status="critical",
            score=0.3,
        )

        markdown_html = mock_st.markdown.call_args_list[0][0][0]
        assert "#dc3545" in markdown_html  # Red border for critical


class TestAlertCard:
    """Tests for alert_card function."""

    @patch("sentinel.dashboard.components.metrics.st")
    def test_displays_alert_info(self, mock_st: MagicMock) -> None:
        """Test that alert_card displays alert information."""
        from sentinel.dashboard.components.metrics import alert_card

        alert_card(
            severity="warning",
            title="Drift Detected",
            message="Feature 'age' has drifted",
            timestamp="2024-01-15 10:30:00",
            model_id="model-123",
        )

        mock_st.markdown.assert_called_once()
        html_content = mock_st.markdown.call_args[0][0]
        assert "Drift Detected" in html_content
        assert "Feature 'age' has drifted" in html_content

    @patch("sentinel.dashboard.components.metrics.st")
    def test_severity_colors(self, mock_st: MagicMock) -> None:
        """Test that severity determines the color."""
        from sentinel.dashboard.components.metrics import alert_card

        alert_card(
            severity="critical",
            title="Critical Alert",
            message="Test",
            timestamp="now",
            model_id="123",
        )

        html_content = mock_st.markdown.call_args[0][0]
        assert "#dc3545" in html_content  # Red for critical

    @patch("sentinel.dashboard.components.metrics.st")
    def test_acknowledged_alert_opacity(self, mock_st: MagicMock) -> None:
        """Test that acknowledged alerts have reduced opacity."""
        from sentinel.dashboard.components.metrics import alert_card

        alert_card(
            severity="info",
            title="Info",
            message="Test",
            timestamp="now",
            model_id="123",
            acknowledged=True,
        )

        html_content = mock_st.markdown.call_args[0][0]
        assert "0.6" in html_content  # Reduced opacity
        assert "Acknowledged" in html_content

    @patch("sentinel.dashboard.components.metrics.st")
    def test_truncates_long_messages(self, mock_st: MagicMock) -> None:
        """Test that long messages are truncated."""
        from sentinel.dashboard.components.metrics import alert_card

        long_message = "A" * 300  # 300 characters
        alert_card(
            severity="warning",
            title="Alert",
            message=long_message,
            timestamp="now",
            model_id="123",
        )

        html_content = mock_st.markdown.call_args[0][0]
        # Should be truncated to 200 chars with ellipsis
        assert "..." in html_content

    @patch("sentinel.dashboard.components.metrics.st")
    def test_displays_timestamp_and_model(self, mock_st: MagicMock) -> None:
        """Test that timestamp and model ID are displayed."""
        from sentinel.dashboard.components.metrics import alert_card

        alert_card(
            severity="info",
            title="Test",
            message="Test message",
            timestamp="2024-01-15 12:00:00",
            model_id="test-model-id",
        )

        html_content = mock_st.markdown.call_args[0][0]
        assert "2024-01-15 12:00:00" in html_content
        assert "test-model-id" in html_content

    @patch("sentinel.dashboard.components.metrics.st")
    def test_info_severity(self, mock_st: MagicMock) -> None:
        """Test info severity color."""
        from sentinel.dashboard.components.metrics import alert_card

        alert_card(
            severity="info",
            title="Info Alert",
            message="Information",
            timestamp="now",
            model_id="123",
        )

        html_content = mock_st.markdown.call_args[0][0]
        assert "#17a2b8" in html_content  # Info blue color


class TestRenderMetricCard:
    """Tests for render_metric_card function."""

    @patch("sentinel.dashboard.components.metrics.st")
    def test_displays_basic_metric(self, mock_st: MagicMock) -> None:
        """Test render_metric_card displays a styled metric card."""
        from sentinel.dashboard.components.metrics import render_metric_card

        render_metric_card(label="Total", value="100")

        mock_st.markdown.assert_called_once()
        html_content = mock_st.markdown.call_args[0][0]
        assert "Total" in html_content
        assert "100" in html_content

    @patch("sentinel.dashboard.components.metrics.st")
    def test_displays_with_icon(self, mock_st: MagicMock) -> None:
        """Test render_metric_card with icon."""
        from sentinel.dashboard.components.metrics import render_metric_card

        render_metric_card(label="Count", value="50", icon="📊")

        html_content = mock_st.markdown.call_args[0][0]
        assert "📊" in html_content
        assert "50" in html_content

    @patch("sentinel.dashboard.components.metrics.st")
    def test_displays_with_color(self, mock_st: MagicMock) -> None:
        """Test render_metric_card with custom color."""
        from sentinel.dashboard.components.metrics import render_metric_card

        render_metric_card(label="Status", value="OK", color="green")

        html_content = mock_st.markdown.call_args[0][0]
        assert "#28a745" in html_content


class TestRenderStatusBadge:
    """Tests for render_status_badge function."""

    @patch("sentinel.dashboard.components.metrics.st")
    def test_calls_status_badge(self, mock_st: MagicMock) -> None:
        """Test that render_status_badge delegates to status_badge."""
        from sentinel.dashboard.components.metrics import render_status_badge

        render_status_badge("no_drift")

        mock_st.markdown.assert_called_once()
        html_content = mock_st.markdown.call_args[0][0]
        assert "#28a745" in html_content
        assert "Healthy" in html_content


class TestRenderModelHealthCard:
    """Tests for render_model_health_card function."""

    @patch("sentinel.dashboard.components.metrics.st")
    def test_displays_model_info(self, mock_st: MagicMock) -> None:
        """Test render_model_health_card displays model information."""
        from sentinel.dashboard.components.metrics import render_model_health_card

        mock_st.container.return_value.__enter__ = MagicMock()
        mock_st.container.return_value.__exit__ = MagicMock()
        mock_st.columns.return_value = [MagicMock(), MagicMock()]

        render_model_health_card(
            model_name="Test Model",
            model_version="1.0",
            status="no_drift",
            drift_score=0.05,
        )

        markdown_calls = [str(c) for c in mock_st.markdown.call_args_list]
        assert any("Test Model" in str(c) for c in markdown_calls)
        assert any("v1.0" in str(c) for c in markdown_calls)

    @patch("sentinel.dashboard.components.metrics.st")
    def test_displays_last_check(self, mock_st: MagicMock) -> None:
        """Test render_model_health_card with last_check."""
        from sentinel.dashboard.components.metrics import render_model_health_card

        mock_st.container.return_value.__enter__ = MagicMock()
        mock_st.container.return_value.__exit__ = MagicMock()
        mock_st.columns.return_value = [MagicMock(), MagicMock()]

        render_model_health_card(
            model_name="Model",
            model_version="",
            status="warning",
            drift_score=0.15,
            last_check="2024-01-15T10:30:00",
        )

        mock_st.caption.assert_called()
        caption_text = str(mock_st.caption.call_args)
        assert "2024-01-15 10:30:00" in caption_text

    @patch("sentinel.dashboard.components.metrics.st")
    def test_border_color_by_status(self, mock_st: MagicMock) -> None:
        """Test that border color changes based on status."""
        from sentinel.dashboard.components.metrics import render_model_health_card

        mock_st.container.return_value.__enter__ = MagicMock()
        mock_st.container.return_value.__exit__ = MagicMock()
        mock_st.columns.return_value = [MagicMock(), MagicMock()]

        render_model_health_card(
            model_name="Model",
            model_version="",
            status="critical",
            drift_score=0.3,
        )

        markdown_html = mock_st.markdown.call_args_list[0][0][0]
        assert "#dc3545" in markdown_html
