"""Explainability and root cause analysis module for Sentinel.

This module provides tools for understanding model behavior and
analyzing the root causes of drift and performance degradation.

Features:
- SHAP-based feature importance
- Drift attribution analysis
- Root cause detection
- Explanation generation
"""

from sentinel.explainability.shap_explainer import (
    SHAPExplainer,
    SHAPExplanation,
    FeatureContribution,
)
from sentinel.explainability.drift_attribution import (
    DriftAttributor,
    DriftAttribution,
    FeatureDriftContribution,
)
from sentinel.explainability.root_cause import (
    RootCauseAnalyzer,
    RootCause,
    RootCauseReport,
)

__all__ = [
    # SHAP
    "SHAPExplainer",
    "SHAPExplanation",
    "FeatureContribution",
    # Drift Attribution
    "DriftAttributor",
    "DriftAttribution",
    "FeatureDriftContribution",
    # Root Cause
    "RootCauseAnalyzer",
    "RootCause",
    "RootCauseReport",
]
