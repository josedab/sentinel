# Dashboard

Sentinel includes a Streamlit-based dashboard for visualizing drift patterns and managing alerts.

## Starting the Dashboard

```bash
# Using the CLI
sentinel-dashboard

# Or with Streamlit directly
streamlit run sentinel/dashboard/app.py
```

The dashboard will be available at `http://localhost:8501`.

## Dashboard Pages

### Overview

The overview page provides a high-level view of all monitored models:

- **Model Status Grid**: Quick view of each model's drift status
- **Recent Alerts**: Latest alerts across all models
- **System Health**: API and storage status

### Drift Analysis

Detailed drift analysis for a selected model:

- **Drift Score Timeline**: Historical drift scores over time
- **Feature Breakdown**: Per-feature drift scores and status
- **Distribution Comparison**: Visual comparison of reference vs current distributions

### Feature Analysis

Deep dive into individual features:

- **Distribution Plots**: Histograms and density plots
- **Statistical Summary**: Mean, std, min, max, quantiles
- **Drift History**: How this feature's drift has changed over time

### Alerts

Alert management interface:

- **Active Alerts**: Unacknowledged alerts requiring attention
- **Alert History**: Historical alerts with filtering
- **Acknowledge Alerts**: One-click acknowledgment

## Configuration

### Environment Variables

```bash
# Dashboard-specific settings
export SENTINEL_DASHBOARD_THEME=dark
export SENTINEL_API_URL=http://localhost:8000
```

### Custom Styling

Create a `.streamlit/config.toml` in your project:

```toml
[theme]
primaryColor = "#6366f1"
backgroundColor = "#0f172a"
secondaryBackgroundColor = "#1e293b"
textColor = "#f8fafc"
font = "sans serif"
```

## Dashboard Components

### Charts

Sentinel uses Plotly for interactive charts:

```python
from sentinel.dashboard.components.charts import (
    drift_timeline_chart,
    feature_distribution_chart,
    status_breakdown_chart,
)

# Create drift timeline
fig = drift_timeline_chart(drift_reports)
st.plotly_chart(fig)
```

### Metrics

Display key metrics:

```python
from sentinel.dashboard.components.metrics import (
    drift_status_metric,
    feature_count_metric,
    alert_count_metric,
)

col1, col2, col3 = st.columns(3)
with col1:
    drift_status_metric(current_status)
with col2:
    feature_count_metric(drifted_features)
with col3:
    alert_count_metric(active_alerts)
```

## Extending the Dashboard

### Adding Custom Pages

Create a new page in `sentinel/dashboard/pages/`:

```python
# sentinel/dashboard/pages/custom.py
import streamlit as st
from sentinel.dashboard.components import charts

def render():
    st.title("Custom Analysis")

    # Your custom visualization logic
    model_id = st.selectbox("Select Model", get_model_ids())

    if model_id:
        data = fetch_custom_data(model_id)
        fig = create_custom_chart(data)
        st.plotly_chart(fig)
```

### Custom Metrics

```python
# Add to components/metrics.py
def custom_metric(value: float, label: str) -> None:
    """Display a custom metric."""
    delta = calculate_change(value)
    st.metric(
        label=label,
        value=f"{value:.2f}",
        delta=f"{delta:+.2f}",
        delta_color="inverse",
    )
```

## Screenshots

### Overview Page
```
┌─────────────────────────────────────────────────────────┐
│  Sentinel Dashboard                           [dark]    │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  Model Status                                           │
│  ┌───────────┐  ┌───────────┐  ┌───────────┐           │
│  │ Model A   │  │ Model B   │  │ Model C   │           │
│  │   ✓ OK    │  │ ⚠ Warning │  │   ✓ OK    │           │
│  │  0.05     │  │   0.15    │  │  0.03     │           │
│  └───────────┘  └───────────┘  └───────────┘           │
│                                                         │
│  Recent Alerts                                          │
│  ┌─────────────────────────────────────────────────┐   │
│  │ ⚠ Model B: Drift detected in feature 'income'  │   │
│  │    2 hours ago • Warning • Not acknowledged     │   │
│  └─────────────────────────────────────────────────┘   │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

## Troubleshooting

### Dashboard Not Loading

1. Check if the API is running: `curl http://localhost:8000/health`
2. Verify Streamlit is installed: `pip install streamlit`
3. Check for port conflicts on 8501

### Charts Not Rendering

1. Ensure Plotly is installed: `pip install plotly`
2. Check browser console for JavaScript errors
3. Try clearing Streamlit cache: `streamlit cache clear`

### Slow Performance

1. Reduce the time range for queries
2. Increase `drift_check_interval_minutes` to reduce data volume
3. Consider sampling predictions instead of logging all

## Next Steps

- [API Reference](../api-reference/rest-api.md) - Underlying API endpoints
- [Alerting](alerting.md) - Configure alert channels
