"""Tests for dashboard components."""

from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest


class TestMetricComponents:
    """Tests for metric display components."""

    def test_metric_card(self) -> None:
        """Test metric_card function."""
        with patch("sentinel.dashboard.components.metrics.st") as mock_st:
            from sentinel.dashboard.components.metrics import metric_card

            metric_card(
                label="Test Metric",
                value=42,
                delta=5,
                delta_color="normal",
                help_text="Help text",
            )

            mock_st.metric.assert_called_once_with(
                label="Test Metric",
                value=42,
                delta=5,
                delta_color="normal",
                help="Help text",
            )

    def test_metric_card_minimal(self) -> None:
        """Test metric_card with minimal parameters."""
        with patch("sentinel.dashboard.components.metrics.st") as mock_st:
            from sentinel.dashboard.components.metrics import metric_card

            metric_card(label="Count", value=100)

            mock_st.metric.assert_called_once_with(
                label="Count",
                value=100,
                delta=None,
                delta_color="normal",
                help=None,
            )

    def test_status_badge_no_drift(self) -> None:
        """Test status_badge for no drift status."""
        with patch("sentinel.dashboard.components.metrics.st") as mock_st:
            from sentinel.dashboard.components.metrics import status_badge

            status_badge(status="no_drift", size="normal")

            mock_st.markdown.assert_called_once()
            call_args = mock_st.markdown.call_args[0][0]
            assert "Healthy" in call_args
            assert "#28a745" in call_args

    def test_status_badge_warning(self) -> None:
        """Test status_badge for warning status."""
        with patch("sentinel.dashboard.components.metrics.st") as mock_st:
            from sentinel.dashboard.components.metrics import status_badge

            status_badge(status="warning")

            call_args = mock_st.markdown.call_args[0][0]
            assert "Warning" in call_args
            assert "#ffc107" in call_args

    def test_status_badge_critical(self) -> None:
        """Test status_badge for critical status."""
        with patch("sentinel.dashboard.components.metrics.st") as mock_st:
            from sentinel.dashboard.components.metrics import status_badge

            status_badge(status="critical")

            call_args = mock_st.markdown.call_args[0][0]
            assert "Critical" in call_args
            assert "#dc3545" in call_args

    def test_status_badge_unknown(self) -> None:
        """Test status_badge for unknown status."""
        with patch("sentinel.dashboard.components.metrics.st") as mock_st:
            from sentinel.dashboard.components.metrics import status_badge

            status_badge(status="unknown")

            call_args = mock_st.markdown.call_args[0][0]
            assert "Unknown" in call_args
            assert "#6c757d" in call_args

    def test_status_badge_sizes(self) -> None:
        """Test status_badge with different sizes."""
        with patch("sentinel.dashboard.components.metrics.st") as mock_st:
            from sentinel.dashboard.components.metrics import status_badge

            status_badge(status="no_drift", size="small")
            assert "12px" in mock_st.markdown.call_args[0][0]

            status_badge(status="no_drift", size="large")
            assert "18px" in mock_st.markdown.call_args[0][0]

    def test_render_status_badge_alias(self) -> None:
        """Test render_status_badge is alias for status_badge."""
        with patch("sentinel.dashboard.components.metrics.st") as mock_st:
            from sentinel.dashboard.components.metrics import render_status_badge

            render_status_badge(status="warning")

            mock_st.markdown.assert_called_once()
            assert "Warning" in mock_st.markdown.call_args[0][0]

    def test_model_health_card(self) -> None:
        """Test model_health_card component."""
        with patch("sentinel.dashboard.components.metrics.st") as mock_st:
            mock_st.columns.return_value = [MagicMock(), MagicMock()]
            mock_st.container.return_value.__enter__ = MagicMock()
            mock_st.container.return_value.__exit__ = MagicMock()

            from sentinel.dashboard.components.metrics import model_health_card

            model_health_card(
                name="Test Model",
                model_id="model-123456789",
                status="warning",
                score=0.15,
                last_check="2024-01-01T12:00:00",
            )

            mock_st.markdown.assert_called()
            call_args = mock_st.markdown.call_args_list[0][0][0]
            assert "Test Model" in call_args
            assert "#ffc107" in call_args  # Warning color

    def test_model_health_card_no_last_check(self) -> None:
        """Test model_health_card without last check timestamp."""
        with patch("sentinel.dashboard.components.metrics.st") as mock_st:
            mock_st.columns.return_value = [MagicMock(), MagicMock()]
            mock_st.container.return_value.__enter__ = MagicMock()
            mock_st.container.return_value.__exit__ = MagicMock()

            from sentinel.dashboard.components.metrics import model_health_card

            model_health_card(
                name="Model",
                model_id="abc123",
                status="no_drift",
                score=0.05,
            )

            # Should not call caption without last_check
            caption_calls = [c for c in mock_st.caption.call_args_list]
            assert len(caption_calls) == 0

    def test_render_metric_card(self) -> None:
        """Test render_metric_card function."""
        with patch("sentinel.dashboard.components.metrics.st") as mock_st:
            from sentinel.dashboard.components.metrics import render_metric_card

            render_metric_card(
                label="Total",
                value="42",
                icon="📊",
                color="green",
            )

            mock_st.markdown.assert_called_once()
            call_args = mock_st.markdown.call_args[0][0]
            assert "Total" in call_args
            assert "📊 42" in call_args
            assert "#28a745" in call_args  # Green color

    def test_render_metric_card_no_color(self) -> None:
        """Test render_metric_card without color."""
        with patch("sentinel.dashboard.components.metrics.st") as mock_st:
            from sentinel.dashboard.components.metrics import render_metric_card

            render_metric_card(label="Value", value="100")

            call_args = mock_st.markdown.call_args[0][0]
            assert "#333" in call_args  # Default color

    def test_render_model_health_card(self) -> None:
        """Test render_model_health_card function."""
        with patch("sentinel.dashboard.components.metrics.st") as mock_st:
            mock_st.columns.return_value = [MagicMock(), MagicMock()]
            mock_st.container.return_value.__enter__ = MagicMock()
            mock_st.container.return_value.__exit__ = MagicMock()

            from sentinel.dashboard.components.metrics import render_model_health_card

            render_model_health_card(
                model_name="Test Model",
                model_version="1.0.0",
                status="critical",
                drift_score=0.25,
                last_check="2024-01-01T12:00:00",
            )

            mock_st.markdown.assert_called()
            # Should include version in display
            call_args = mock_st.markdown.call_args_list[0][0][0]
            assert "Test Model v1.0.0" in call_args

    def test_alert_card(self) -> None:
        """Test alert_card component."""
        with patch("sentinel.dashboard.components.metrics.st") as mock_st:
            from sentinel.dashboard.components.metrics import alert_card

            alert_card(
                severity="critical",
                title="High Drift Alert",
                message="Significant drift detected in income feature",
                timestamp="2024-01-01 12:00:00",
                model_id="model-123",
                acknowledged=False,
            )

            mock_st.markdown.assert_called_once()
            call_args = mock_st.markdown.call_args[0][0]
            assert "High Drift Alert" in call_args
            assert "#dc3545" in call_args  # Critical color
            assert "model-123" in call_args

    def test_alert_card_acknowledged(self) -> None:
        """Test alert_card when acknowledged."""
        with patch("sentinel.dashboard.components.metrics.st") as mock_st:
            from sentinel.dashboard.components.metrics import alert_card

            alert_card(
                severity="warning",
                title="Drift Alert",
                message="Minor drift detected",
                timestamp="2024-01-01 12:00:00",
                model_id="model-456",
                acknowledged=True,
            )

            call_args = mock_st.markdown.call_args[0][0]
            assert "Acknowledged" in call_args
            assert "0.6" in call_args  # Reduced opacity


class TestChartComponents:
    """Tests for chart components."""

    def test_drift_score_chart(self) -> None:
        """Test drift_score_chart function."""
        from sentinel.dashboard.components.charts import drift_score_chart

        timestamps = [
            datetime(2024, 1, 1, i)
            for i in range(5)
        ]
        scores = [0.05, 0.08, 0.12, 0.15, 0.10]

        fig = drift_score_chart(
            timestamps=timestamps,
            scores=scores,
            warning_threshold=0.1,
            critical_threshold=0.2,
        )

        assert fig is not None
        assert fig.layout.title.text == "Drift Score Over Time"
        assert len(fig.data) >= 1

    def test_drift_score_chart_with_statuses(self) -> None:
        """Test drift_score_chart with status coloring."""
        from sentinel.dashboard.components.charts import drift_score_chart

        timestamps = [datetime(2024, 1, 1, i) for i in range(3)]
        scores = [0.05, 0.15, 0.25]
        statuses = ["no_drift", "warning", "critical"]

        fig = drift_score_chart(
            timestamps=timestamps,
            scores=scores,
            statuses=statuses,
            title="Custom Title",
        )

        assert fig.layout.title.text == "Custom Title"

    def test_feature_importance_chart(self) -> None:
        """Test feature_importance_chart function."""
        from sentinel.dashboard.components.charts import feature_importance_chart

        features = ["age", "income", "category", "score"]
        scores = [0.25, 0.15, 0.05, 0.12]

        fig = feature_importance_chart(features=features, scores=scores)

        assert fig is not None
        assert fig.layout.title.text == "Feature Drift Scores"
        # Features should be sorted by score
        assert len(fig.data) == 1

    def test_feature_importance_chart_empty(self) -> None:
        """Test feature_importance_chart with empty data."""
        from sentinel.dashboard.components.charts import feature_importance_chart

        fig = feature_importance_chart(features=[], scores=[])

        assert fig is not None

    def test_distribution_histogram(self) -> None:
        """Test distribution_histogram function."""
        from sentinel.dashboard.components.charts import distribution_histogram
        import random

        random.seed(42)
        reference = [random.gauss(0, 1) for _ in range(100)]
        current = [random.gauss(0.5, 1.2) for _ in range(100)]

        fig = distribution_histogram(
            reference_values=reference,
            current_values=current,
            feature_name="age",
            n_bins=20,
        )

        assert fig is not None
        assert "age" in fig.layout.title.text
        assert len(fig.data) == 2  # Reference and current

    def test_category_comparison_chart(self) -> None:
        """Test category_comparison_chart function."""
        from sentinel.dashboard.components.charts import category_comparison_chart

        categories = ["A", "B", "C", "D"]
        ref_counts = [400, 300, 200, 100]
        cur_counts = [350, 350, 200, 100]

        fig = category_comparison_chart(
            categories=categories,
            reference_counts=ref_counts,
            current_counts=cur_counts,
            feature_name="category",
        )

        assert fig is not None
        assert len(fig.data) == 2

    def test_category_comparison_chart_empty(self) -> None:
        """Test category_comparison_chart with empty data."""
        from sentinel.dashboard.components.charts import category_comparison_chart

        fig = category_comparison_chart(
            categories=[],
            reference_counts=[],
            current_counts=[],
        )

        assert fig is not None

    def test_create_drift_score_gauge_no_drift(self) -> None:
        """Test gauge chart for healthy score."""
        from sentinel.dashboard.components.charts import create_drift_score_gauge

        fig = create_drift_score_gauge(score=0.05)

        assert fig is not None
        assert fig.data[0].gauge.bar.color == "#28a745"  # Green

    def test_create_drift_score_gauge_warning(self) -> None:
        """Test gauge chart for warning score."""
        from sentinel.dashboard.components.charts import create_drift_score_gauge

        fig = create_drift_score_gauge(score=0.15)

        assert fig is not None
        assert fig.data[0].gauge.bar.color == "#ffc107"  # Yellow

    def test_create_drift_score_gauge_critical(self) -> None:
        """Test gauge chart for critical score."""
        from sentinel.dashboard.components.charts import create_drift_score_gauge

        fig = create_drift_score_gauge(score=0.25)

        assert fig is not None
        assert fig.data[0].gauge.bar.color == "#dc3545"  # Red

    def test_create_drift_score_gauge_custom_thresholds(self) -> None:
        """Test gauge chart with custom thresholds."""
        from sentinel.dashboard.components.charts import create_drift_score_gauge

        fig = create_drift_score_gauge(
            score=0.15,
            warning_threshold=0.2,
            critical_threshold=0.3,
        )

        # With higher thresholds, 0.15 should be green
        assert fig.data[0].gauge.bar.color == "#28a745"

    def test_create_drift_timeline_chart_with_data(self) -> None:
        """Test timeline chart with report data."""
        from sentinel.dashboard.components.charts import create_drift_timeline_chart

        reports = [
            {"created_at": "2024-01-01T10:00:00Z", "overall_score": 0.05},
            {"created_at": "2024-01-01T11:00:00Z", "overall_score": 0.08},
            {"created_at": "2024-01-01T12:00:00Z", "overall_score": 0.12},
        ]

        fig = create_drift_timeline_chart(reports=reports)

        assert fig is not None
        assert len(fig.data) >= 1

    def test_create_drift_timeline_chart_empty(self) -> None:
        """Test timeline chart with no data."""
        from sentinel.dashboard.components.charts import create_drift_timeline_chart

        fig = create_drift_timeline_chart(reports=[])

        assert fig is not None
        # Should have an annotation about no data
        assert len(fig.layout.annotations) > 0

    def test_create_drift_timeline_chart_invalid_timestamps(self) -> None:
        """Test timeline chart with invalid timestamps."""
        from sentinel.dashboard.components.charts import create_drift_timeline_chart

        reports = [
            {"created_at": "invalid-date", "overall_score": 0.1},
            {"created_at": "2024-01-01T12:00:00Z", "overall_score": 0.15},
        ]

        fig = create_drift_timeline_chart(reports=reports)

        assert fig is not None
        # Should only include valid timestamps

    def test_create_feature_drift_bar_chart(self) -> None:
        """Test feature drift bar chart creation."""
        from sentinel.dashboard.components.charts import create_feature_drift_bar_chart

        feature_results = {
            "age": {"score": 0.25},
            "income": {"score": 0.15},
            "category": {"score": 0.05},
        }

        fig = create_feature_drift_bar_chart(feature_results=feature_results)

        assert fig is not None
        assert fig.layout.title.text == "Feature Drift Scores"

    def test_create_distribution_comparison_chart(self) -> None:
        """Test distribution comparison chart alias."""
        from sentinel.dashboard.components.charts import create_distribution_comparison_chart

        ref = [1.0, 2.0, 3.0, 4.0, 5.0]
        cur = [1.5, 2.5, 3.5, 4.5, 5.5]

        fig = create_distribution_comparison_chart(
            reference_values=ref,
            current_values=cur,
            feature_name="test_feature",
        )

        assert fig is not None
        assert "test_feature" in fig.layout.title.text
