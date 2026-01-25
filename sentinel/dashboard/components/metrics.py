"""Metric display components for the dashboard."""

from typing import Any, Literal

import streamlit as st

DeltaColor = Literal["normal", "inverse", "off"]


def metric_card(
    label: str,
    value: Any,
    delta: Any = None,
    delta_color: DeltaColor = "normal",
    help_text: str | None = None,
) -> None:
    """Display a metric card.

    Args:
        label: Metric label.
        value: Metric value.
        delta: Optional delta value.
        delta_color: Color for delta ('normal', 'inverse', 'off').
        help_text: Optional help text.
    """
    st.metric(
        label=label,
        value=value,
        delta=delta,
        delta_color=delta_color,
        help=help_text,
    )


def status_badge(
    status: str,
    size: str = "normal",
) -> None:
    """Display a status badge.

    Args:
        status: Status string ('no_drift', 'warning', 'critical', 'unknown').
        size: Badge size ('small', 'normal', 'large').
    """
    colors = {
        "no_drift": "#28a745",
        "warning": "#ffc107",
        "critical": "#dc3545",
        "unknown": "#6c757d",
    }

    labels = {
        "no_drift": "Healthy",
        "warning": "Warning",
        "critical": "Critical",
        "unknown": "Unknown",
    }

    color = colors.get(status, colors["unknown"])
    label = labels.get(status, status.title())

    font_size = {"small": "12px", "normal": "14px", "large": "18px"}.get(
        size, "14px"
    )

    st.markdown(
        f"""
        <span style="
            background-color: {color};
            color: white;
            padding: 4px 12px;
            border-radius: 4px;
            font-size: {font_size};
            font-weight: bold;
        ">{label}</span>
        """,
        unsafe_allow_html=True,
    )


def model_health_card(
    name: str,
    model_id: str,
    status: str,
    score: float,
    last_check: str | None = None,
) -> None:
    """Display a model health card.

    Args:
        name: Model name.
        model_id: Model ID.
        status: Drift status.
        score: Drift score.
        last_check: Last check timestamp.
    """
    border_colors = {
        "no_drift": "#28a745",
        "warning": "#ffc107",
        "critical": "#dc3545",
        "unknown": "#6c757d",
    }
    border_color = border_colors.get(status, "#6c757d")

    with st.container():
        st.markdown(
            f"""
            <div style="
                border-left: 4px solid {border_color};
                padding: 10px 15px;
                margin: 10px 0;
                background-color: #f8f9fa;
                border-radius: 0 4px 4px 0;
            ">
                <h4 style="margin: 0;">{name}</h4>
                <p style="color: #666; margin: 5px 0; font-size: 12px;">
                    ID: {model_id[:8]}...
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        col1, col2 = st.columns(2)
        with col1:
            status_badge(status)
        with col2:
            st.write(f"Score: {score:.4f}")

        if last_check:
            st.caption(f"Last check: {last_check}")


def alert_card(
    severity: str,
    title: str,
    message: str,
    timestamp: str,
    model_id: str,
    acknowledged: bool = False,
) -> None:
    """Display an alert card.

    Args:
        severity: Alert severity.
        title: Alert title.
        message: Alert message.
        timestamp: Alert timestamp.
        model_id: Model ID.
        acknowledged: Whether alert is acknowledged.
    """
    severity_colors = {
        "info": "#17a2b8",
        "warning": "#ffc107",
        "critical": "#dc3545",
    }
    color = severity_colors.get(severity, "#6c757d")

    opacity = "0.6" if acknowledged else "1.0"

    st.markdown(
        f"""
        <div style="
            border-left: 4px solid {color};
            padding: 15px;
            margin: 10px 0;
            background-color: rgba(248, 249, 250, {opacity});
            border-radius: 0 4px 4px 0;
        ">
            <div style="display: flex; justify-content: space-between; align-items: center;">
                <span style="
                    background-color: {color};
                    color: white;
                    padding: 2px 8px;
                    border-radius: 3px;
                    font-size: 11px;
                    font-weight: bold;
                ">{severity.upper()}</span>
                <span style="color: #666; font-size: 12px;">{timestamp}</span>
            </div>
            <h4 style="margin: 10px 0 5px 0;">{title}</h4>
            <p style="margin: 5px 0; color: #333;">{message[:200]}{'...' if len(message) > 200 else ''}</p>
            <p style="color: #666; font-size: 12px; margin: 5px 0;">
                Model: {model_id}
                {'• Acknowledged' if acknowledged else ''}
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_metric_card(
    label: str,
    value: str,
    icon: str | None = None,
    color: str | None = None,
) -> None:
    """Render a styled metric card.

    Args:
        label: Metric label.
        value: Metric value.
        icon: Optional icon.
        color: Optional color name ('green', 'orange', 'red').
    """
    color_map = {
        "green": "#28a745",
        "orange": "#ffc107",
        "red": "#dc3545",
    }
    text_color = color_map.get(color, "#333") if color else "#333"

    display_value = f"{icon} {value}" if icon else value

    st.markdown(
        f"""
        <div style="
            text-align: center;
            padding: 10px;
        ">
            <p style="color: #666; margin: 0; font-size: 14px;">{label}</p>
            <p style="color: {text_color}; margin: 5px 0; font-size: 24px; font-weight: bold;">{display_value}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_status_badge(status: str) -> None:
    """Render a status badge. Alias for status_badge.

    Args:
        status: Status string ('no_drift', 'warning', 'critical', 'unknown').
    """
    status_badge(status)


def render_model_health_card(
    model_name: str,
    model_version: str,
    status: str,
    drift_score: float,
    last_check: str | None = None,
) -> None:
    """Render a model health card with drift information.

    Args:
        model_name: Model name.
        model_version: Model version.
        status: Drift status.
        drift_score: Drift score.
        last_check: Last check timestamp.
    """
    border_colors = {
        "no_drift": "#28a745",
        "warning": "#ffc107",
        "critical": "#dc3545",
        "unknown": "#6c757d",
    }
    border_color = border_colors.get(status, "#6c757d")

    version_display = f" v{model_version}" if model_version else ""

    with st.container():
        st.markdown(
            f"""
            <div style="
                border-left: 4px solid {border_color};
                padding: 10px 15px;
                margin: 10px 0;
                background-color: #f8f9fa;
                border-radius: 0 4px 4px 0;
            ">
                <h4 style="margin: 0;">{model_name}{version_display}</h4>
            </div>
            """,
            unsafe_allow_html=True,
        )

        col1, col2 = st.columns(2)
        with col1:
            status_badge(status)
        with col2:
            st.write(f"Score: {drift_score:.4f}")

        if last_check:
            formatted_time = last_check[:19].replace("T", " ") if "T" in last_check else last_check
            st.caption(f"Last check: {formatted_time}")
