"""Reusable chart components for the dashboard."""

from datetime import datetime
from typing import Any

import plotly.express as px
import plotly.graph_objects as go


def drift_score_chart(
    timestamps: list[datetime],
    scores: list[float],
    statuses: list[str] | None = None,
    warning_threshold: float = 0.1,
    critical_threshold: float = 0.2,
    title: str = "Drift Score Over Time",
) -> go.Figure:
    """Create a drift score time series chart.

    Args:
        timestamps: List of timestamps.
        scores: List of drift scores.
        statuses: Optional list of drift statuses for coloring.
        warning_threshold: Warning threshold line.
        critical_threshold: Critical threshold line.
        title: Chart title.

    Returns:
        Plotly figure.
    """
    fig = go.Figure()

    # Main line
    fig.add_trace(
        go.Scatter(
            x=timestamps,
            y=scores,
            mode="lines+markers",
            name="Drift Score",
            line=dict(color="#1f77b4", width=2),
            marker=dict(size=8),
        )
    )

    # Threshold lines
    fig.add_hline(
        y=warning_threshold,
        line_dash="dash",
        line_color="orange",
        annotation_text="Warning",
        annotation_position="right",
    )
    fig.add_hline(
        y=critical_threshold,
        line_dash="dash",
        line_color="red",
        annotation_text="Critical",
        annotation_position="right",
    )

    fig.update_layout(
        title=title,
        xaxis_title="Time",
        yaxis_title="Drift Score",
        hovermode="x unified",
        template="plotly_white",
    )

    return fig


def feature_importance_chart(
    features: list[str],
    scores: list[float],
    title: str = "Feature Drift Scores",
) -> go.Figure:
    """Create a horizontal bar chart of feature drift scores.

    Args:
        features: Feature names.
        scores: Drift scores.
        title: Chart title.

    Returns:
        Plotly figure.
    """
    # Sort by score
    sorted_data = sorted(zip(features, scores), key=lambda x: x[1], reverse=True)
    features, scores = zip(*sorted_data) if sorted_data else ([], [])

    # Color based on threshold
    colors = [
        "#dc3545" if s >= 0.2 else "#ffc107" if s >= 0.1 else "#28a745"
        for s in scores
    ]

    fig = go.Figure(
        go.Bar(
            x=list(scores),
            y=list(features),
            orientation="h",
            marker_color=colors,
        )
    )

    fig.update_layout(
        title=title,
        xaxis_title="Drift Score",
        yaxis_title="Feature",
        template="plotly_white",
        height=max(300, len(features) * 30),
    )

    # Add threshold lines
    fig.add_vline(x=0.1, line_dash="dash", line_color="orange")
    fig.add_vline(x=0.2, line_dash="dash", line_color="red")

    return fig


def distribution_histogram(
    reference_values: list[float],
    current_values: list[float],
    feature_name: str = "Feature",
    n_bins: int = 30,
) -> go.Figure:
    """Create overlaid histograms comparing distributions.

    Args:
        reference_values: Reference distribution values.
        current_values: Current distribution values.
        feature_name: Name of the feature.
        n_bins: Number of histogram bins.

    Returns:
        Plotly figure.
    """
    fig = go.Figure()

    fig.add_trace(
        go.Histogram(
            x=reference_values,
            name="Reference",
            opacity=0.7,
            nbinsx=n_bins,
            marker_color="#1f77b4",
        )
    )

    fig.add_trace(
        go.Histogram(
            x=current_values,
            name="Current",
            opacity=0.7,
            nbinsx=n_bins,
            marker_color="#ff7f0e",
        )
    )

    fig.update_layout(
        title=f"Distribution Comparison: {feature_name}",
        xaxis_title=feature_name,
        yaxis_title="Count",
        barmode="overlay",
        template="plotly_white",
        legend=dict(yanchor="top", y=0.99, xanchor="right", x=0.99),
    )

    return fig


def category_comparison_chart(
    categories: list[str],
    reference_counts: list[int],
    current_counts: list[int],
    feature_name: str = "Feature",
) -> go.Figure:
    """Create grouped bar chart for categorical distribution comparison.

    Args:
        categories: Category names.
        reference_counts: Reference category counts.
        current_counts: Current category counts.
        feature_name: Name of the feature.

    Returns:
        Plotly figure.
    """
    fig = go.Figure()

    # Normalize to percentages
    ref_total = sum(reference_counts) or 1
    cur_total = sum(current_counts) or 1

    ref_pcts = [c / ref_total * 100 for c in reference_counts]
    cur_pcts = [c / cur_total * 100 for c in current_counts]

    fig.add_trace(
        go.Bar(
            x=categories,
            y=ref_pcts,
            name="Reference",
            marker_color="#1f77b4",
        )
    )

    fig.add_trace(
        go.Bar(
            x=categories,
            y=cur_pcts,
            name="Current",
            marker_color="#ff7f0e",
        )
    )

    fig.update_layout(
        title=f"Category Distribution: {feature_name}",
        xaxis_title="Category",
        yaxis_title="Percentage",
        barmode="group",
        template="plotly_white",
    )

    return fig


def create_drift_score_gauge(
    score: float,
    title: str = "Drift Score",
    warning_threshold: float = 0.1,
    critical_threshold: float = 0.2,
) -> go.Figure:
    """Create a gauge chart for drift score visualization.

    Args:
        score: Drift score value (0-1 typically).
        title: Chart title.
        warning_threshold: Warning threshold.
        critical_threshold: Critical threshold.

    Returns:
        Plotly figure.
    """
    # Determine color based on thresholds
    if score >= critical_threshold:
        bar_color = "#dc3545"
    elif score >= warning_threshold:
        bar_color = "#ffc107"
    else:
        bar_color = "#28a745"

    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=score,
            domain={"x": [0, 1], "y": [0, 1]},
            title={"text": title},
            number={"suffix": "", "valueformat": ".4f"},
            gauge={
                "axis": {"range": [0, max(0.5, score * 1.2)], "tickwidth": 1},
                "bar": {"color": bar_color},
                "bgcolor": "white",
                "borderwidth": 2,
                "bordercolor": "gray",
                "steps": [
                    {"range": [0, warning_threshold], "color": "#e8f5e9"},
                    {"range": [warning_threshold, critical_threshold], "color": "#fff3e0"},
                    {"range": [critical_threshold, max(0.5, score * 1.2)], "color": "#ffebee"},
                ],
                "threshold": {
                    "line": {"color": "red", "width": 4},
                    "thickness": 0.75,
                    "value": score,
                },
            },
        )
    )

    fig.update_layout(
        template="plotly_white",
        height=300,
    )

    return fig


def create_drift_timeline_chart(
    reports: list[dict[str, Any]],
    warning_threshold: float = 0.1,
    critical_threshold: float = 0.2,
) -> go.Figure:
    """Create a timeline chart from drift report history.

    Args:
        reports: List of drift report dictionaries with 'created_at' and 'overall_score'.
        warning_threshold: Warning threshold line.
        critical_threshold: Critical threshold line.

    Returns:
        Plotly figure.
    """
    if not reports:
        fig = go.Figure()
        fig.add_annotation(
            text="No drift history available",
            xref="paper",
            yref="paper",
            x=0.5,
            y=0.5,
            showarrow=False,
        )
        return fig

    timestamps = []
    scores = []

    for report in reports:
        created_at = report.get("created_at", "")
        if created_at:
            try:
                ts = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
                timestamps.append(ts)
                scores.append(report.get("overall_score", 0))
            except ValueError:
                continue

    return drift_score_chart(
        timestamps=timestamps,
        scores=scores,
        warning_threshold=warning_threshold,
        critical_threshold=critical_threshold,
        title="Drift Score History",
    )


def create_feature_drift_bar_chart(
    feature_results: dict[str, dict[str, Any]],
    title: str = "Feature Drift Scores",
) -> go.Figure:
    """Create a bar chart from feature drift results.

    Args:
        feature_results: Dictionary mapping feature names to result dicts with 'score'.
        title: Chart title.

    Returns:
        Plotly figure.
    """
    features = list(feature_results.keys())
    scores = [result.get("score", 0) for result in feature_results.values()]

    return feature_importance_chart(
        features=features,
        scores=scores,
        title=title,
    )


def create_distribution_comparison_chart(
    reference_values: list[float],
    current_values: list[float],
    feature_name: str = "Feature",
) -> go.Figure:
    """Create a distribution comparison chart. Alias for distribution_histogram.

    Args:
        reference_values: Reference distribution values.
        current_values: Current distribution values.
        feature_name: Name of the feature.

    Returns:
        Plotly figure.
    """
    return distribution_histogram(
        reference_values=reference_values,
        current_values=current_values,
        feature_name=feature_name,
    )
