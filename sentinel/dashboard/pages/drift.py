"""Drift analysis page for Sentinel dashboard."""

import streamlit as st
from typing import Any
from datetime import datetime, timedelta

from sentinel.dashboard.components.charts import (
    create_drift_timeline_chart,
    create_drift_score_gauge,
    create_feature_drift_bar_chart,
)
from sentinel.dashboard.components.metrics import render_status_badge


def render_drift_page(api_client: Any) -> None:
    """Render the drift analysis page."""
    st.header("Drift Analysis")

    # Fetch models for selection
    try:
        models_response = api_client.get("/models", params={"limit": 100})
        models_response.raise_for_status()
        models_data = models_response.json()
        models = models_data.get("items", [])
    except Exception as e:
        st.error(f"Failed to fetch models: {e}")
        return

    if not models:
        st.info("No models registered. Register a model to start drift analysis.")
        return

    # Model selector
    model_options = {m["name"]: m["id"] for m in models}
    selected_model_name = st.selectbox("Select Model", list(model_options.keys()))
    model_id = model_options[selected_model_name]

    # Fetch current drift status
    try:
        status_response = api_client.get(f"/drift/{model_id}/status")
        status_response.raise_for_status()
        status_data = status_response.json()
    except Exception as e:
        st.error(f"Failed to fetch drift status: {e}")
        return

    # Current status section
    st.subheader("Current Status")
    col1, col2, col3 = st.columns(3)

    with col1:
        status = status_data.get("status", "unknown")
        render_status_badge(status)

    with col2:
        score = status_data.get("overall_score", 0)
        st.metric("Overall Drift Score", f"{score:.4f}")

    with col3:
        last_check = status_data.get("last_check_time")
        if last_check:
            st.metric("Last Check", last_check[:19].replace("T", " "))
        else:
            st.metric("Last Check", "Never")

    # Drift score gauge
    fig = create_drift_score_gauge(score, "Overall Drift Score")
    st.plotly_chart(fig, use_container_width=True)

    # Trigger manual check button
    if st.button("🔄 Trigger Drift Check", type="primary"):
        with st.spinner("Running drift check..."):
            try:
                check_response = api_client.post(f"/drift/{model_id}/check")
                check_response.raise_for_status()
                st.success("Drift check completed!")
                st.rerun()
            except Exception as e:
                st.error(f"Failed to trigger drift check: {e}")

    st.divider()

    # Feature-level drift
    st.subheader("Feature-Level Drift")

    feature_results = status_data.get("feature_results", {})
    if feature_results:
        # Create feature drift bar chart
        fig = create_feature_drift_bar_chart(feature_results)
        st.plotly_chart(fig, use_container_width=True)

        # Detailed feature table
        st.write("**Feature Details**")

        feature_data = []
        for feature_name, result in feature_results.items():
            feature_data.append({
                "Feature": feature_name,
                "Score": f"{result.get('score', 0):.4f}",
                "Status": result.get("status", "unknown"),
                "Algorithm": result.get("algorithm", "unknown"),
                "P-Value": f"{result.get('p_value', 0):.4f}" if result.get("p_value") else "N/A",
            })

        st.dataframe(feature_data, use_container_width=True)
    else:
        st.info("No feature-level drift data available. Trigger a drift check to generate data.")

    st.divider()

    # Drift history
    st.subheader("Drift History")

    # Time range selector
    time_range = st.selectbox(
        "Time Range",
        ["Last 24 hours", "Last 7 days", "Last 30 days", "All time"],
    )

    time_deltas = {
        "Last 24 hours": timedelta(hours=24),
        "Last 7 days": timedelta(days=7),
        "Last 30 days": timedelta(days=30),
        "All time": timedelta(days=365 * 10),
    }

    start_time = datetime.utcnow() - time_deltas[time_range]

    try:
        history_response = api_client.get(
            f"/drift/{model_id}/history",
            params={
                "start_time": start_time.isoformat(),
                "limit": 100,
            },
        )
        history_response.raise_for_status()
        history_data = history_response.json()
        reports = history_data.get("items", [])

        if reports:
            # Create timeline chart
            fig = create_drift_timeline_chart(reports)
            st.plotly_chart(fig, use_container_width=True)

            # Reports table
            st.write("**Recent Reports**")
            report_data = []
            for report in reports[:10]:
                report_data.append({
                    "Time": report.get("created_at", "")[:19].replace("T", " "),
                    "Status": report.get("overall_status", "unknown"),
                    "Score": f"{report.get('overall_score', 0):.4f}",
                    "Drifted Features": ", ".join(report.get("drifted_features", [])) or "None",
                })

            st.dataframe(report_data, use_container_width=True)
        else:
            st.info("No drift history available.")
    except Exception as e:
        st.warning(f"Could not load drift history: {e}")
