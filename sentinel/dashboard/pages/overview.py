"""Overview page for Sentinel dashboard."""

import streamlit as st
from typing import Any

from sentinel.dashboard.components.metrics import (
    render_status_badge,
    render_metric_card,
    render_model_health_card,
)
from sentinel.dashboard.components.charts import (
    create_drift_score_gauge,
    create_drift_timeline_chart,
)


def render_overview_page(api_client: Any) -> None:
    """Render the overview page with model health status."""
    st.header("Model Health Overview")

    # Fetch models
    try:
        models_response = api_client.get("/models", params={"limit": 100})
        models_response.raise_for_status()
        models_data = models_response.json()
        models = models_data.get("items", [])
    except Exception as e:
        st.error(f"Failed to fetch models: {e}")
        return

    if not models:
        st.info("No models registered yet. Register a model to start monitoring.")
        return

    # Summary metrics
    col1, col2, col3, col4 = st.columns(4)

    total_models = len(models)
    healthy_count = 0
    warning_count = 0
    critical_count = 0

    model_statuses = {}
    for model in models:
        try:
            status_response = api_client.get(f"/drift/{model['id']}/status")
            if status_response.status_code == 200:
                status_data = status_response.json()
                model_statuses[model["id"]] = status_data
                status = status_data.get("status", "unknown")
                if status == "no_drift":
                    healthy_count += 1
                elif status == "warning":
                    warning_count += 1
                elif status == "critical":
                    critical_count += 1
        except Exception:
            pass

    with col1:
        render_metric_card("Total Models", str(total_models), "📊")

    with col2:
        render_metric_card("Healthy", str(healthy_count), "✅", color="green")

    with col3:
        render_metric_card("Warning", str(warning_count), "⚠️", color="orange")

    with col4:
        render_metric_card("Critical", str(critical_count), "🚨", color="red")

    st.divider()

    # Model cards
    st.subheader("Models")

    # Filter options
    filter_col1, filter_col2 = st.columns([2, 1])
    with filter_col1:
        search_term = st.text_input("Search models", placeholder="Enter model name...")
    with filter_col2:
        status_filter = st.selectbox(
            "Filter by status",
            ["All", "Healthy", "Warning", "Critical", "Unknown"],
        )

    # Filter models
    filtered_models = models
    if search_term:
        filtered_models = [
            m for m in filtered_models
            if search_term.lower() in m.get("name", "").lower()
        ]

    if status_filter != "All":
        status_map = {
            "Healthy": "no_drift",
            "Warning": "warning",
            "Critical": "critical",
            "Unknown": "unknown",
        }
        target_status = status_map.get(status_filter, "unknown")
        filtered_models = [
            m for m in filtered_models
            if model_statuses.get(m["id"], {}).get("status", "unknown") == target_status
        ]

    # Display models in grid
    cols = st.columns(3)
    for i, model in enumerate(filtered_models):
        with cols[i % 3]:
            status_data = model_statuses.get(model["id"], {"status": "unknown", "overall_score": 0})
            render_model_health_card(
                model_name=model.get("name", "Unknown"),
                model_version=model.get("version", ""),
                status=status_data.get("status", "unknown"),
                drift_score=status_data.get("overall_score", 0),
                last_check=status_data.get("last_check_time"),
            )

    # Recent alerts section
    st.divider()
    st.subheader("Recent Alerts")

    try:
        alerts_response = api_client.get("/alerts", params={"limit": 5})
        alerts_response.raise_for_status()
        alerts_data = alerts_response.json()
        alerts = alerts_data.get("items", [])

        if alerts:
            for alert in alerts:
                severity = alert.get("severity", "info")
                icon = {"info": "ℹ️", "warning": "⚠️", "critical": "🚨"}.get(severity, "📢")
                with st.container():
                    col1, col2, col3 = st.columns([1, 6, 2])
                    with col1:
                        st.write(icon)
                    with col2:
                        st.write(f"**{alert.get('title', 'Alert')}**")
                        st.caption(alert.get("message", ""))
                    with col3:
                        if not alert.get("acknowledged"):
                            if st.button("Acknowledge", key=f"ack_{alert['id']}"):
                                try:
                                    api_client.post(f"/alerts/{alert['id']}/acknowledge")
                                    st.rerun()
                                except Exception:
                                    st.error("Failed to acknowledge")
        else:
            st.info("No recent alerts")
    except Exception as e:
        st.warning(f"Could not load alerts: {e}")
