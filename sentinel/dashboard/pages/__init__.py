"""Dashboard pages."""

from sentinel.dashboard.pages.overview import render_overview_page
from sentinel.dashboard.pages.drift import render_drift_page
from sentinel.dashboard.pages.features import render_features_page
from sentinel.dashboard.pages.alerts import render_alerts_page

__all__ = [
    "render_overview_page",
    "render_drift_page",
    "render_features_page",
    "render_alerts_page",
]
