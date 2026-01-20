"""Feature explorer page for Sentinel dashboard."""

import streamlit as st
from typing import Any
import numpy as np

from sentinel.dashboard.components.charts import (
    create_distribution_comparison_chart,
    create_feature_drift_bar_chart,
)


def render_features_page(api_client: Any) -> None:
    """Render the feature explorer page."""
    st.header("Feature Explorer")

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
        st.info("No models registered. Register a model to explore features.")
        return

    # Model selector
    col1, col2 = st.columns([2, 1])

    with col1:
        model_options = {m["name"]: m for m in models}
        selected_model_name = st.selectbox("Select Model", list(model_options.keys()))
        model = model_options[selected_model_name]
        model_id = model["id"]

    # Fetch model details and features
    features = model.get("features", [])

    if not features:
        st.info("This model has no registered features.")
        return

    with col2:
        feature_names = [f.get("name", f"feature_{i}") for i, f in enumerate(features)]
        selected_feature = st.selectbox("Select Feature", feature_names)

    # Fetch reference data
    try:
        ref_response = api_client.get(f"/models/{model_id}/reference")
        ref_response.raise_for_status()
        ref_data = ref_response.json()
    except Exception:
        ref_data = None

    # Fetch current drift status for feature details
    try:
        status_response = api_client.get(f"/drift/{model_id}/status")
        status_response.raise_for_status()
        status_data = status_response.json()
        feature_results = status_data.get("feature_results", {})
    except Exception:
        feature_results = {}

    st.divider()

    # Feature overview
    st.subheader(f"Feature: {selected_feature}")

    # Find feature config
    feature_config = next((f for f in features if f.get("name") == selected_feature), None)

    col1, col2, col3 = st.columns(3)

    with col1:
        data_type = feature_config.get("data_type", "unknown") if feature_config else "unknown"
        st.metric("Data Type", data_type.title())

    with col2:
        feature_result = feature_results.get(selected_feature, {})
        drift_score = feature_result.get("score", 0)
        st.metric("Drift Score", f"{drift_score:.4f}")

    with col3:
        drift_status = feature_result.get("status", "unknown")
        status_colors = {
            "no_drift": "🟢",
            "warning": "🟡",
            "critical": "🔴",
            "unknown": "⚪",
        }
        st.metric("Status", f"{status_colors.get(drift_status, '⚪')} {drift_status.title()}")

    st.divider()

    # Reference statistics
    st.subheader("Reference Statistics")

    if ref_data:
        feature_stats = ref_data.get("feature_statistics", {}).get(selected_feature, {})

        if feature_stats:
            if "mean" in feature_stats:
                # Numeric feature
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    st.metric("Mean", f"{feature_stats.get('mean', 0):.4f}")
                with col2:
                    st.metric("Std Dev", f"{feature_stats.get('std', 0):.4f}")
                with col3:
                    st.metric("Min", f"{feature_stats.get('min', 0):.4f}")
                with col4:
                    st.metric("Max", f"{feature_stats.get('max', 0):.4f}")

                # Show percentiles if available
                if "p25" in feature_stats:
                    st.write("**Percentiles**")
                    pcol1, pcol2, pcol3 = st.columns(3)
                    with pcol1:
                        st.metric("25th", f"{feature_stats.get('p25', 0):.4f}")
                    with pcol2:
                        st.metric("50th (Median)", f"{feature_stats.get('p50', 0):.4f}")
                    with pcol3:
                        st.metric("75th", f"{feature_stats.get('p75', 0):.4f}")

            elif "categories" in feature_stats:
                # Categorical feature
                categories = feature_stats.get("categories", [])
                counts = feature_stats.get("counts", [])

                st.write("**Category Distribution**")

                if categories and counts:
                    total = sum(counts)
                    cat_data = []
                    for cat, count in zip(categories, counts):
                        cat_data.append({
                            "Category": cat,
                            "Count": count,
                            "Percentage": f"{100 * count / total:.1f}%",
                        })
                    st.dataframe(cat_data, use_container_width=True)
        else:
            st.info("No reference statistics available for this feature.")
    else:
        st.info("No reference data set for this model.")

    st.divider()

    # Distribution comparison
    st.subheader("Distribution Comparison")

    if ref_data and feature_results.get(selected_feature):
        # Generate mock comparison data for visualization
        # In production, this would come from actual reference and current distributions
        ref_stats = ref_data.get("feature_statistics", {}).get(selected_feature, {})

        if "mean" in ref_stats:
            # Generate reference distribution
            ref_mean = ref_stats.get("mean", 0)
            ref_std = ref_stats.get("std", 1)

            np.random.seed(42)
            reference_data = np.random.normal(ref_mean, ref_std, 1000)

            # Simulate current distribution (slightly shifted for demo)
            drift_amount = drift_score * 2  # Scale drift for visualization
            current_data = np.random.normal(ref_mean + drift_amount, ref_std * (1 + drift_score), 1000)

            fig = create_distribution_comparison_chart(
                reference_data.tolist(),
                current_data.tolist(),
                selected_feature,
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Distribution comparison not available for categorical features.")
    else:
        st.info("Distribution comparison requires reference data and a drift check.")

    st.divider()

    # All features summary
    st.subheader("All Features Summary")

    if feature_results:
        fig = create_feature_drift_bar_chart(feature_results)
        st.plotly_chart(fig, use_container_width=True)

        # Features table
        feature_data = []
        for feat_name in feature_names:
            result = feature_results.get(feat_name, {})
            feature_data.append({
                "Feature": feat_name,
                "Type": next(
                    (f.get("data_type", "unknown") for f in features if f.get("name") == feat_name),
                    "unknown"
                ),
                "Score": f"{result.get('score', 0):.4f}",
                "Status": result.get("status", "unknown"),
            })

        st.dataframe(feature_data, use_container_width=True)
    else:
        st.info("No feature drift data available. Trigger a drift check first.")
