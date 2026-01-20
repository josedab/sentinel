"""Main Streamlit dashboard application."""

import os

import streamlit as st

from sentinel.core.config import get_config
from sentinel.sdk.client import SentinelClient


def get_client() -> SentinelClient:
    """Get or create Sentinel client."""
    config = get_config()
    api_url = os.getenv("SENTINEL_API_URL", config.dashboard.api_url)

    if "client" not in st.session_state:
        st.session_state.client = SentinelClient(base_url=api_url)

    return st.session_state.client


def main_page() -> None:
    """Render main dashboard page."""
    st.set_page_config(
        page_title="Sentinel - ML Monitoring",
        page_icon="🛡️",
        layout="wide",
    )

    st.title("🛡️ Sentinel ML Monitoring")
    st.markdown("Real-time monitoring for ML model drift and performance")

    client = get_client()

    # Check API health
    try:
        health = client.health_check()
        st.sidebar.success(f"API: {health.get('status', 'unknown')}")
    except Exception as e:
        st.sidebar.error(f"API Error: {e}")
        st.error("Cannot connect to Sentinel API. Please check the API is running.")
        return

    # Navigation
    page = st.sidebar.selectbox(
        "Navigation",
        ["Overview", "Drift Analysis", "Feature Explorer", "Alerts"],
    )

    if page == "Overview":
        render_overview(client)
    elif page == "Drift Analysis":
        render_drift_analysis(client)
    elif page == "Feature Explorer":
        render_feature_explorer(client)
    elif page == "Alerts":
        render_alerts(client)


def render_overview(client: SentinelClient) -> None:
    """Render overview page."""
    st.header("Model Overview")

    # Get models
    try:
        models, total = client.list_models()
    except Exception as e:
        st.error(f"Failed to load models: {e}")
        return

    if not models:
        st.info("No models registered. Use the SDK to register your first model.")
        return

    # Model cards
    cols = st.columns(3)
    for i, model in enumerate(models):
        with cols[i % 3]:
            with st.container():
                st.subheader(model.name)
                st.caption(f"Version: {model.version}")

                # Get drift status
                try:
                    status = client.get_drift_status(model.id)
                    drift_status = status.get("status", "unknown")
                    score = status.get("overall_score", 0)

                    if drift_status == "no_drift":
                        st.success(f"Status: No Drift")
                    elif drift_status == "warning":
                        st.warning(f"Status: Warning (Score: {score:.3f})")
                    elif drift_status == "critical":
                        st.error(f"Status: Critical (Score: {score:.3f})")
                    else:
                        st.info(f"Status: {drift_status}")

                except Exception:
                    st.info("No drift data available")

                st.caption(f"ID: {model.id[:8]}...")


def render_drift_analysis(client: SentinelClient) -> None:
    """Render drift analysis page."""
    st.header("Drift Analysis")

    # Model selector
    try:
        models, _ = client.list_models()
        model_names = {m.name: m.id for m in models}
    except Exception as e:
        st.error(f"Failed to load models: {e}")
        return

    if not models:
        st.info("No models registered.")
        return

    selected_name = st.selectbox("Select Model", list(model_names.keys()))
    model_id = model_names[selected_name]

    # Get drift history
    try:
        reports, total = client.get_drift_history(model_id, page_size=20)
    except Exception as e:
        st.error(f"Failed to load drift history: {e}")
        return

    if not reports:
        st.info("No drift reports available for this model.")
        return

    # Display drift score over time
    st.subheader("Drift Score Over Time")

    import plotly.express as px
    import pandas as pd

    df = pd.DataFrame([
        {
            "timestamp": r.timestamp,
            "score": r.overall_score,
            "status": r.overall_status.value,
        }
        for r in reports
    ])

    fig = px.line(
        df,
        x="timestamp",
        y="score",
        color="status",
        title="Drift Score Trend",
    )
    fig.add_hline(y=0.1, line_dash="dash", annotation_text="Warning")
    fig.add_hline(y=0.2, line_dash="dash", annotation_text="Critical")
    st.plotly_chart(fig, use_container_width=True)

    # Latest report details
    st.subheader("Latest Report")
    latest = reports[0]

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Overall Score", f"{latest.overall_score:.4f}")
    with col2:
        st.metric("Status", latest.overall_status.value)
    with col3:
        st.metric("Drifted Features", len(latest.drifted_features))

    if latest.feature_results:
        st.subheader("Feature Drift Details")

        feature_df = pd.DataFrame([
            {
                "Feature": r.feature_name,
                "Score": r.drift_score,
                "Status": r.status.value,
                "Detector": r.detector_type,
            }
            for r in latest.feature_results
        ])

        st.dataframe(feature_df, use_container_width=True)


def render_feature_explorer(client: SentinelClient) -> None:
    """Render feature explorer page."""
    st.header("Feature Explorer")

    # Model selector
    try:
        models, _ = client.list_models()
        model_names = {m.name: m.id for m in models}
    except Exception as e:
        st.error(f"Failed to load models: {e}")
        return

    if not models:
        st.info("No models registered.")
        return

    selected_name = st.selectbox("Select Model", list(model_names.keys()))
    model_id = model_names[selected_name]

    # Get model details
    try:
        model = client.get_model(model_id)
    except Exception as e:
        st.error(f"Failed to load model: {e}")
        return

    # Display features
    st.subheader("Registered Features")

    if model.features:
        import pandas as pd

        feature_df = pd.DataFrame([
            {
                "Name": f.name,
                "Type": f.data_type.value if f.data_type else "unknown",
                "Description": f.description or "-",
                "Importance": f.importance if f.importance else "-",
            }
            for f in model.features
        ])

        st.dataframe(feature_df, use_container_width=True)
    else:
        st.info("No features defined for this model.")

    # Get reference data
    st.subheader("Reference Data")
    try:
        ref_data = client.get_reference_data(model_id)
        st.write(f"Samples: {ref_data.n_samples}")
        st.write(f"Created: {ref_data.created_at}")

        if ref_data.feature_statistics:
            st.json(ref_data.feature_statistics)
    except Exception:
        st.info("No reference data available.")


def render_alerts(client: SentinelClient) -> None:
    """Render alerts page."""
    st.header("Alerts")

    # Filter options
    col1, col2 = st.columns(2)
    with col1:
        show_acknowledged = st.checkbox("Show Acknowledged", value=False)
    with col2:
        try:
            models, _ = client.list_models()
            model_options = ["All Models"] + [m.name for m in models]
            selected_model = st.selectbox("Filter by Model", model_options)
        except Exception:
            selected_model = "All Models"

    # Get alerts
    try:
        model_filter = None
        if selected_model != "All Models":
            for m in models:
                if m.name == selected_model:
                    model_filter = m.id
                    break

        acknowledged_filter = None if show_acknowledged else False
        alerts, total = client.list_alerts(
            model_id=model_filter,
            acknowledged=acknowledged_filter,
            page_size=50,
        )
    except Exception as e:
        st.error(f"Failed to load alerts: {e}")
        return

    st.write(f"Total: {total} alerts")

    if not alerts:
        st.success("No alerts to display!")
        return

    # Display alerts
    for alert in alerts:
        severity_colors = {
            "info": "blue",
            "warning": "orange",
            "critical": "red",
        }
        color = severity_colors.get(alert.severity.value, "gray")

        with st.expander(
            f"[{alert.severity.value.upper()}] {alert.title}",
            expanded=not alert.acknowledged,
        ):
            st.write(alert.message)
            st.caption(f"Model: {alert.model_id}")
            st.caption(f"Time: {alert.timestamp}")

            if not alert.acknowledged:
                if st.button(f"Acknowledge", key=f"ack_{alert.id}"):
                    try:
                        client.acknowledge_alert(alert.id)
                        st.success("Acknowledged!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Failed: {e}")
            else:
                st.caption(f"Acknowledged by: {alert.acknowledged_by or 'unknown'}")


def main() -> None:
    """Run the Streamlit dashboard."""
    main_page()


if __name__ == "__main__":
    main()
