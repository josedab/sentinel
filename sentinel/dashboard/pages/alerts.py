"""Alerts page for Sentinel dashboard."""

import streamlit as st
from typing import Any
from datetime import datetime, timedelta


def render_alerts_page(api_client: Any) -> None:
    """Render the alerts page."""
    st.header("Alerts")

    # Alert summary
    try:
        summary_response = api_client.get("/alerts/summary")
        summary_response.raise_for_status()
        summary = summary_response.json()
    except Exception as e:
        st.error(f"Failed to fetch alert summary: {e}")
        summary = {"total": 0, "unacknowledged": 0, "by_severity": {}}

    # Summary metrics
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric("Total Alerts", summary.get("total", 0))

    with col2:
        st.metric("Unacknowledged", summary.get("unacknowledged", 0))

    with col3:
        by_severity = summary.get("by_severity", {})
        st.metric("Critical", by_severity.get("critical", 0))

    with col4:
        st.metric("Warning", by_severity.get("warning", 0))

    st.divider()

    # Filters
    st.subheader("Alert Filters")
    filter_col1, filter_col2, filter_col3 = st.columns(3)

    with filter_col1:
        severity_filter = st.selectbox(
            "Severity",
            ["All", "Critical", "Warning", "Info"],
        )

    with filter_col2:
        status_filter = st.selectbox(
            "Status",
            ["All", "Unacknowledged", "Acknowledged"],
        )

    with filter_col3:
        time_filter = st.selectbox(
            "Time Range",
            ["Last 24 hours", "Last 7 days", "Last 30 days", "All time"],
        )

    # Build query params
    params: dict[str, int | str | bool] = {"limit": 50}

    if severity_filter != "All":
        params["severity"] = severity_filter.lower()

    if status_filter == "Unacknowledged":
        params["acknowledged"] = False
    elif status_filter == "Acknowledged":
        params["acknowledged"] = True

    time_deltas = {
        "Last 24 hours": timedelta(hours=24),
        "Last 7 days": timedelta(days=7),
        "Last 30 days": timedelta(days=30),
        "All time": timedelta(days=365 * 10),
    }

    if time_filter != "All time":
        start_time = datetime.utcnow() - time_deltas[time_filter]
        params["start_time"] = start_time.isoformat()

    st.divider()

    # Alert list
    st.subheader("Alert History")

    # Bulk actions
    action_col1, action_col2 = st.columns([1, 4])
    with action_col1:
        if st.button("Acknowledge All Visible"):
            st.info("Bulk acknowledge would be triggered here")

    try:
        alerts_response = api_client.get("/alerts", params=params)
        alerts_response.raise_for_status()
        alerts_data = alerts_response.json()
        alerts = alerts_data.get("items", [])
    except Exception as e:
        st.error(f"Failed to fetch alerts: {e}")
        return

    if not alerts:
        st.info("No alerts match the current filters.")
        return

    # Display alerts
    for alert in alerts:
        severity = alert.get("severity", "info")
        acknowledged = alert.get("acknowledged", False)

        # Severity icons and colors
        severity_config = {
            "critical": {"icon": "🚨", "color": "#ff4444"},
            "warning": {"icon": "⚠️", "color": "#ffaa00"},
            "info": {"icon": "ℹ️", "color": "#4488ff"},
        }

        config = severity_config.get(severity, severity_config["info"])

        with st.container():
            # Alert header
            header_col1, header_col2, header_col3 = st.columns([1, 8, 2])

            with header_col1:
                st.write(config["icon"])

            with header_col2:
                title = alert.get("title", "Alert")
                if acknowledged:
                    st.write(f"~~**{title}**~~")
                else:
                    st.write(f"**{title}**")

            with header_col3:
                created_at = alert.get("created_at", "")[:19].replace("T", " ")
                st.caption(created_at)

            # Alert details
            detail_col1, detail_col2 = st.columns([8, 2])

            with detail_col1:
                st.write(alert.get("message", ""))

                # Show metadata
                model_id = alert.get("model_id")
                if model_id:
                    st.caption(f"Model ID: {model_id}")

                # Show drift details if available
                details = alert.get("details", {})
                if details:
                    with st.expander("Details"):
                        st.json(details)

            with detail_col2:
                if not acknowledged:
                    if st.button("Acknowledge", key=f"ack_{alert['id']}", type="secondary"):
                        try:
                            ack_response = api_client.post(f"/alerts/{alert['id']}/acknowledge")
                            if ack_response.status_code in (200, 204):
                                st.success("Acknowledged!")
                                st.rerun()
                            else:
                                st.error("Failed to acknowledge")
                        except Exception as e:
                            st.error(f"Error: {e}")
                else:
                    st.caption("✓ Acknowledged")
                    if alert.get("acknowledged_at"):
                        ack_time = alert["acknowledged_at"][:19].replace("T", " ")
                        st.caption(f"at {ack_time}")

            st.divider()

    # Pagination info
    total = alerts_data.get("total", len(alerts))
    st.caption(f"Showing {len(alerts)} of {total} alerts")

    # Alert configuration section
    st.divider()
    st.subheader("Alert Configuration")

    with st.expander("Configure Alert Channels"):
        st.write("**Email Alerts**")
        email_enabled = st.checkbox("Enable email alerts", value=False)
        if email_enabled:
            st.text_input("SMTP Host", placeholder="smtp.gmail.com")
            st.text_input("Recipient Email", placeholder="alerts@example.com")

        st.write("**Slack Alerts**")
        slack_enabled = st.checkbox("Enable Slack alerts", value=False)
        if slack_enabled:
            st.text_input("Slack Webhook URL", placeholder="https://hooks.slack.com/...")

        st.write("**PagerDuty Alerts**")
        pagerduty_enabled = st.checkbox("Enable PagerDuty alerts", value=False)
        if pagerduty_enabled:
            st.text_input("PagerDuty Routing Key", type="password")

        if st.button("Save Configuration"):
            st.success("Configuration saved! (Demo only)")
