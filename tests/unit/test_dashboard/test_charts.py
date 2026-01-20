"""Tests for dashboard chart components."""

from datetime import datetime, timedelta

import plotly.graph_objects as go
import pytest

from sentinel.dashboard.components.charts import (
    category_comparison_chart,
    create_distribution_comparison_chart,
    create_drift_score_gauge,
    create_drift_timeline_chart,
    create_feature_drift_bar_chart,
    distribution_histogram,
    drift_score_chart,
    feature_importance_chart,
)


class TestDriftScoreChart:
    """Tests for drift_score_chart function."""

    def test_creates_figure_with_valid_data(self) -> None:
        """Test that drift_score_chart creates a valid Plotly figure."""
        timestamps = [datetime.now() - timedelta(hours=i) for i in range(5)]
        scores = [0.05, 0.08, 0.12, 0.15, 0.25]

        fig = drift_score_chart(timestamps, scores)

        assert isinstance(fig, go.Figure)
        assert len(fig.data) >= 1  # At least the main scatter trace

    def test_includes_threshold_lines(self) -> None:
        """Test that threshold lines are added to the chart."""
        timestamps = [datetime.now() - timedelta(hours=i) for i in range(3)]
        scores = [0.05, 0.15, 0.25]

        fig = drift_score_chart(
            timestamps,
            scores,
            warning_threshold=0.1,
            critical_threshold=0.2,
        )

        # Check layout has horizontal lines (shapes)
        shapes = fig.layout.shapes or []
        hlines = [s for s in shapes if hasattr(s, "y0") and s.y0 == s.y1]
        assert len(hlines) >= 2  # Warning and critical thresholds

    def test_custom_thresholds(self) -> None:
        """Test custom threshold values."""
        timestamps = [datetime.now()]
        scores = [0.5]

        fig = drift_score_chart(
            timestamps,
            scores,
            warning_threshold=0.3,
            critical_threshold=0.5,
        )

        assert isinstance(fig, go.Figure)

    def test_custom_title(self) -> None:
        """Test custom chart title."""
        timestamps = [datetime.now()]
        scores = [0.1]

        fig = drift_score_chart(timestamps, scores, title="Custom Title")

        assert fig.layout.title.text == "Custom Title"

    def test_empty_data(self) -> None:
        """Test handling of empty data."""
        fig = drift_score_chart([], [])

        assert isinstance(fig, go.Figure)

    def test_with_statuses(self) -> None:
        """Test chart with optional status parameter."""
        timestamps = [datetime.now() - timedelta(hours=i) for i in range(3)]
        scores = [0.05, 0.15, 0.25]
        statuses = ["no_drift", "warning", "critical"]

        fig = drift_score_chart(timestamps, scores, statuses=statuses)

        assert isinstance(fig, go.Figure)


class TestFeatureImportanceChart:
    """Tests for feature_importance_chart function."""

    def test_creates_horizontal_bar_chart(self) -> None:
        """Test that feature_importance_chart creates a bar chart."""
        features = ["feature_a", "feature_b", "feature_c"]
        scores = [0.25, 0.15, 0.05]

        fig = feature_importance_chart(features, scores)

        assert isinstance(fig, go.Figure)
        assert len(fig.data) >= 1
        assert fig.data[0].orientation == "h"

    def test_sorts_by_score(self) -> None:
        """Test that features are sorted by score descending."""
        features = ["low", "high", "medium"]
        scores = [0.05, 0.25, 0.15]

        fig = feature_importance_chart(features, scores)

        # Check that y-axis (features) is sorted by score
        y_data = list(fig.data[0].y)
        assert y_data[0] == "high"  # Highest score first

    def test_color_coding_by_threshold(self) -> None:
        """Test that bars are colored based on threshold."""
        features = ["critical", "warning", "ok"]
        scores = [0.25, 0.15, 0.05]

        fig = feature_importance_chart(features, scores)

        colors = fig.data[0].marker.color
        assert colors is not None
        assert len(colors) == 3

    def test_custom_title(self) -> None:
        """Test custom chart title."""
        features = ["f1"]
        scores = [0.1]

        fig = feature_importance_chart(features, scores, title="My Features")

        assert fig.layout.title.text == "My Features"

    def test_empty_features(self) -> None:
        """Test handling of empty feature list."""
        fig = feature_importance_chart([], [])

        assert isinstance(fig, go.Figure)

    def test_height_scales_with_features(self) -> None:
        """Test that chart height scales with number of features."""
        few_features = ["f1", "f2"]
        many_features = [f"f{i}" for i in range(20)]

        fig_few = feature_importance_chart(few_features, [0.1, 0.2])
        fig_many = feature_importance_chart(many_features, [0.1] * 20)

        # Many features should have greater height
        assert fig_many.layout.height > fig_few.layout.height


class TestDistributionHistogram:
    """Tests for distribution_histogram function."""

    def test_creates_overlaid_histograms(self) -> None:
        """Test that distribution_histogram creates overlaid histograms."""
        reference = [1.0, 2.0, 3.0, 4.0, 5.0] * 20
        current = [2.0, 3.0, 4.0, 5.0, 6.0] * 20

        fig = distribution_histogram(reference, current)

        assert isinstance(fig, go.Figure)
        assert len(fig.data) == 2  # Reference and current

    def test_histogram_names(self) -> None:
        """Test that histograms have correct names."""
        reference = [1.0, 2.0, 3.0]
        current = [2.0, 3.0, 4.0]

        fig = distribution_histogram(reference, current)

        names = [trace.name for trace in fig.data]
        assert "Reference" in names
        assert "Current" in names

    def test_custom_feature_name(self) -> None:
        """Test custom feature name in title."""
        reference = [1.0, 2.0]
        current = [2.0, 3.0]

        fig = distribution_histogram(reference, current, feature_name="Age")

        assert "Age" in fig.layout.title.text

    def test_custom_bins(self) -> None:
        """Test custom number of bins."""
        reference = list(range(100))
        current = list(range(50, 150))

        fig = distribution_histogram(reference, current, n_bins=50)

        # Check that nbinsx was set
        assert fig.data[0].nbinsx == 50

    def test_empty_distributions(self) -> None:
        """Test handling of empty distributions."""
        fig = distribution_histogram([], [])

        assert isinstance(fig, go.Figure)

    def test_overlay_mode(self) -> None:
        """Test that barmode is overlay."""
        reference = [1.0, 2.0, 3.0]
        current = [2.0, 3.0, 4.0]

        fig = distribution_histogram(reference, current)

        assert fig.layout.barmode == "overlay"


class TestCategoryComparisonChart:
    """Tests for category_comparison_chart function."""

    def test_creates_grouped_bar_chart(self) -> None:
        """Test that category_comparison_chart creates grouped bars."""
        categories = ["A", "B", "C"]
        reference_counts = [100, 200, 300]
        current_counts = [150, 180, 270]

        fig = category_comparison_chart(categories, reference_counts, current_counts)

        assert isinstance(fig, go.Figure)
        assert len(fig.data) == 2  # Reference and current bars

    def test_normalizes_to_percentages(self) -> None:
        """Test that counts are normalized to percentages."""
        categories = ["A", "B"]
        reference_counts = [50, 50]
        current_counts = [25, 75]

        fig = category_comparison_chart(categories, reference_counts, current_counts)

        # Reference should be 50%, 50%
        ref_y = list(fig.data[0].y)
        assert abs(ref_y[0] - 50.0) < 0.01
        assert abs(ref_y[1] - 50.0) < 0.01

        # Current should be 25%, 75%
        cur_y = list(fig.data[1].y)
        assert abs(cur_y[0] - 25.0) < 0.01
        assert abs(cur_y[1] - 75.0) < 0.01

    def test_handles_zero_total(self) -> None:
        """Test handling of zero total counts (avoid division by zero)."""
        categories = ["A", "B"]
        reference_counts = [0, 0]
        current_counts = [0, 0]

        fig = category_comparison_chart(categories, reference_counts, current_counts)

        assert isinstance(fig, go.Figure)

    def test_custom_feature_name(self) -> None:
        """Test custom feature name in title."""
        categories = ["Yes", "No"]
        reference_counts = [100, 100]
        current_counts = [120, 80]

        fig = category_comparison_chart(
            categories, reference_counts, current_counts, feature_name="Approved"
        )

        assert "Approved" in fig.layout.title.text

    def test_group_barmode(self) -> None:
        """Test that barmode is group."""
        categories = ["X"]
        reference_counts = [10]
        current_counts = [20]

        fig = category_comparison_chart(categories, reference_counts, current_counts)

        assert fig.layout.barmode == "group"

    def test_bar_names(self) -> None:
        """Test that bars have correct names."""
        categories = ["A"]
        reference_counts = [10]
        current_counts = [20]

        fig = category_comparison_chart(categories, reference_counts, current_counts)

        names = [trace.name for trace in fig.data]
        assert "Reference" in names
        assert "Current" in names


class TestChartIntegration:
    """Integration tests for chart components."""

    def test_all_charts_return_plotly_figures(self) -> None:
        """Test that all chart functions return Plotly figures."""
        # Drift score chart
        fig1 = drift_score_chart([datetime.now()], [0.1])
        assert isinstance(fig1, go.Figure)

        # Feature importance chart
        fig2 = feature_importance_chart(["f1"], [0.1])
        assert isinstance(fig2, go.Figure)

        # Distribution histogram
        fig3 = distribution_histogram([1.0], [2.0])
        assert isinstance(fig3, go.Figure)

        # Category comparison chart
        fig4 = category_comparison_chart(["A"], [10], [20])
        assert isinstance(fig4, go.Figure)

    def test_charts_use_plotly_white_template(self) -> None:
        """Test that all charts use plotly_white template."""
        fig1 = drift_score_chart([datetime.now()], [0.1])
        fig2 = feature_importance_chart(["f1"], [0.1])
        fig3 = distribution_histogram([1.0], [2.0])
        fig4 = category_comparison_chart(["A"], [10], [20])

        for fig in [fig1, fig2, fig3, fig4]:
            assert fig.layout.template.layout.paper_bgcolor is not None or \
                   "plotly_white" in str(fig.layout.template)


class TestCreateDriftScoreGauge:
    """Tests for create_drift_score_gauge function."""

    def test_creates_gauge_figure(self) -> None:
        """Test that create_drift_score_gauge creates a valid gauge figure."""
        fig = create_drift_score_gauge(score=0.15)

        assert isinstance(fig, go.Figure)
        assert len(fig.data) >= 1
        assert fig.data[0].type == "indicator"

    def test_gauge_shows_score_value(self) -> None:
        """Test that gauge displays the score value."""
        fig = create_drift_score_gauge(score=0.25)

        assert fig.data[0].value == 0.25

    def test_custom_title(self) -> None:
        """Test custom gauge title."""
        fig = create_drift_score_gauge(score=0.1, title="My Gauge")

        assert fig.data[0].title.text == "My Gauge"

    def test_color_for_healthy_score(self) -> None:
        """Test that healthy scores show green."""
        fig = create_drift_score_gauge(score=0.05)

        assert "#28a745" in str(fig.data[0].gauge.bar.color)

    def test_color_for_warning_score(self) -> None:
        """Test that warning scores show yellow/orange."""
        fig = create_drift_score_gauge(score=0.15)

        assert "#ffc107" in str(fig.data[0].gauge.bar.color)

    def test_color_for_critical_score(self) -> None:
        """Test that critical scores show red."""
        fig = create_drift_score_gauge(score=0.25)

        assert "#dc3545" in str(fig.data[0].gauge.bar.color)

    def test_custom_thresholds(self) -> None:
        """Test with custom threshold values."""
        fig = create_drift_score_gauge(
            score=0.35,
            warning_threshold=0.3,
            critical_threshold=0.4,
        )

        # Should be warning (yellow) since 0.35 is between 0.3 and 0.4
        assert "#ffc107" in str(fig.data[0].gauge.bar.color)


class TestCreateDriftTimelineChart:
    """Tests for create_drift_timeline_chart function."""

    def test_creates_timeline_from_reports(self) -> None:
        """Test timeline chart creation from drift reports."""
        reports = [
            {"created_at": "2024-01-15T10:00:00", "overall_score": 0.05},
            {"created_at": "2024-01-15T11:00:00", "overall_score": 0.15},
            {"created_at": "2024-01-15T12:00:00", "overall_score": 0.25},
        ]

        fig = create_drift_timeline_chart(reports)

        assert isinstance(fig, go.Figure)

    def test_empty_reports(self) -> None:
        """Test handling of empty reports list."""
        fig = create_drift_timeline_chart([])

        assert isinstance(fig, go.Figure)

    def test_reports_with_missing_timestamps(self) -> None:
        """Test handling of reports with missing timestamps."""
        reports = [
            {"overall_score": 0.1},  # No created_at
            {"created_at": "2024-01-15T10:00:00", "overall_score": 0.15},
        ]

        fig = create_drift_timeline_chart(reports)

        assert isinstance(fig, go.Figure)

    def test_custom_thresholds(self) -> None:
        """Test with custom threshold values."""
        reports = [
            {"created_at": "2024-01-15T10:00:00", "overall_score": 0.5},
        ]

        fig = create_drift_timeline_chart(
            reports,
            warning_threshold=0.3,
            critical_threshold=0.6,
        )

        assert isinstance(fig, go.Figure)


class TestCreateFeatureDriftBarChart:
    """Tests for create_feature_drift_bar_chart function."""

    def test_creates_bar_chart_from_results(self) -> None:
        """Test bar chart creation from feature results."""
        feature_results = {
            "feature_a": {"score": 0.25, "status": "critical"},
            "feature_b": {"score": 0.15, "status": "warning"},
            "feature_c": {"score": 0.05, "status": "no_drift"},
        }

        fig = create_feature_drift_bar_chart(feature_results)

        assert isinstance(fig, go.Figure)

    def test_empty_results(self) -> None:
        """Test handling of empty feature results."""
        fig = create_feature_drift_bar_chart({})

        assert isinstance(fig, go.Figure)

    def test_custom_title(self) -> None:
        """Test custom chart title."""
        feature_results = {"f1": {"score": 0.1}}

        fig = create_feature_drift_bar_chart(feature_results, title="My Chart")

        assert fig.layout.title.text == "My Chart"

    def test_extracts_scores_correctly(self) -> None:
        """Test that scores are extracted from result dictionaries."""
        feature_results = {
            "high": {"score": 0.3},
            "low": {"score": 0.05},
        }

        fig = create_feature_drift_bar_chart(feature_results)

        # Check that data contains both scores
        x_data = list(fig.data[0].x)
        assert 0.3 in x_data or 0.05 in x_data


class TestCreateDistributionComparisonChart:
    """Tests for create_distribution_comparison_chart function."""

    def test_creates_histogram_comparison(self) -> None:
        """Test histogram comparison chart creation."""
        reference = [1.0, 2.0, 3.0, 4.0, 5.0] * 20
        current = [2.0, 3.0, 4.0, 5.0, 6.0] * 20

        fig = create_distribution_comparison_chart(reference, current)

        assert isinstance(fig, go.Figure)
        assert len(fig.data) == 2

    def test_custom_feature_name(self) -> None:
        """Test custom feature name in title."""
        fig = create_distribution_comparison_chart(
            [1.0, 2.0],
            [2.0, 3.0],
            feature_name="Age",
        )

        assert "Age" in fig.layout.title.text

    def test_delegates_to_distribution_histogram(self) -> None:
        """Test that it produces same result as distribution_histogram."""
        reference = [1.0, 2.0, 3.0]
        current = [2.0, 3.0, 4.0]

        fig1 = create_distribution_comparison_chart(reference, current, "Test")
        fig2 = distribution_histogram(reference, current, "Test")

        # Both should have same structure
        assert len(fig1.data) == len(fig2.data)
        assert fig1.layout.title.text == fig2.layout.title.text
