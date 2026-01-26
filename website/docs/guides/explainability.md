---
sidebar_position: 13
title: Model Explainability
description: Track and monitor model explanations for interpretability.
---

# Model Explainability

Sentinel supports logging and monitoring of model explanations for interpretability and compliance requirements.

## Overview

Explainability features help you:

- **Log feature attributions** with predictions
- **Monitor explanation consistency** over time
- **Detect explanation drift** when important features change
- **Generate compliance reports** with explanation summaries

## Logging Explanations

### With Predictions

Include feature attributions when logging predictions:

```python
from sentinel.sdk import SentinelClient

client = SentinelClient("http://localhost:8000")

# Log prediction with SHAP values
client.log_prediction(
    model_id=model_id,
    features={
        "age": 35,
        "income": 65000,
        "credit_score": 720,
    },
    prediction=1,
    prediction_proba=[0.2, 0.8],
    metadata={
        "explanations": {
            "method": "shap",
            "feature_attributions": {
                "age": 0.15,
                "income": 0.45,
                "credit_score": 0.25,
            },
            "base_value": 0.35,
        },
    },
)
```

### SHAP Integration

```python
import shap

# Create SHAP explainer
explainer = shap.TreeExplainer(model)

def predict_with_explanation(features: dict) -> dict:
    # Make prediction
    X = pd.DataFrame([features])
    prediction = model.predict(X)[0]
    proba = model.predict_proba(X)[0]

    # Get SHAP values
    shap_values = explainer.shap_values(X)

    # Log to Sentinel
    client.log_prediction(
        model_id=model_id,
        features=features,
        prediction=int(prediction),
        prediction_proba=proba.tolist(),
        metadata={
            "explanations": {
                "method": "shap",
                "feature_attributions": {
                    name: float(shap_values[0][i])
                    for i, name in enumerate(features.keys())
                },
                "base_value": float(explainer.expected_value),
            },
        },
    )

    return {"prediction": prediction, "probability": proba[1]}
```

### LIME Integration

```python
from lime.lime_tabular import LimeTabularExplainer

# Create LIME explainer
explainer = LimeTabularExplainer(
    training_data=X_train.values,
    feature_names=feature_names,
    class_names=["no_default", "default"],
    mode="classification",
)

def predict_with_lime(features: dict) -> dict:
    X = pd.DataFrame([features])
    prediction = model.predict(X)[0]

    # Get LIME explanation
    exp = explainer.explain_instance(
        X.values[0],
        model.predict_proba,
        num_features=len(features),
    )

    # Extract attributions
    attributions = dict(exp.as_list())

    # Log to Sentinel
    client.log_prediction(
        model_id=model_id,
        features=features,
        prediction=int(prediction),
        metadata={
            "explanations": {
                "method": "lime",
                "feature_attributions": attributions,
                "intercept": exp.intercept[1],
            },
        },
    )

    return {"prediction": prediction}
```

## Explanation Schema

Standard schema for logging explanations:

```python
{
    "explanations": {
        # Method used
        "method": "shap" | "lime" | "integrated_gradients" | "attention",

        # Feature-level attributions
        "feature_attributions": {
            "feature_name": float,  # Attribution score
        },

        # Method-specific fields
        "base_value": float,        # SHAP expected value
        "intercept": float,         # LIME intercept

        # For text/image models
        "token_attributions": [...],
        "attention_weights": [...],

        # Metadata
        "explanation_time_ms": float,
        "version": str,
    }
}
```

## Monitoring Explanation Consistency

### Track Top Features

Monitor which features drive predictions over time:

```python
from collections import Counter

def analyze_top_features(model_id: str, n_days: int = 7) -> dict:
    """Analyze most important features over time."""
    predictions = client.get_predictions(
        model_id=model_id,
        start_time=datetime.utcnow() - timedelta(days=n_days),
    )

    feature_importance = Counter()
    feature_values = defaultdict(list)

    for pred in predictions:
        if "explanations" in pred.metadata:
            attrs = pred.metadata["explanations"]["feature_attributions"]

            # Count top feature
            top_feature = max(attrs, key=lambda k: abs(attrs[k]))
            feature_importance[top_feature] += 1

            # Track attribution values
            for feature, value in attrs.items():
                feature_values[feature].append(abs(value))

    return {
        "top_features": feature_importance.most_common(10),
        "avg_importance": {
            f: np.mean(vals)
            for f, vals in feature_values.items()
        },
    }
```

### Detect Explanation Drift

Monitor for changes in explanation patterns:

```python
def detect_explanation_drift(
    model_id: str,
    reference_period: int = 30,
    current_period: int = 7,
) -> dict:
    """Detect drift in feature attributions."""
    now = datetime.utcnow()

    # Get reference attributions
    ref_predictions = client.get_predictions(
        model_id=model_id,
        start_time=now - timedelta(days=reference_period),
        end_time=now - timedelta(days=current_period),
    )

    # Get current attributions
    current_predictions = client.get_predictions(
        model_id=model_id,
        start_time=now - timedelta(days=current_period),
    )

    # Compare distributions
    ref_attrs = extract_attributions(ref_predictions)
    current_attrs = extract_attributions(current_predictions)

    drift_scores = {}
    for feature in ref_attrs:
        if feature in current_attrs:
            # Use KS test on attribution distributions
            stat, p_value = stats.ks_2samp(
                ref_attrs[feature],
                current_attrs[feature],
            )
            drift_scores[feature] = {
                "score": stat,
                "p_value": p_value,
                "drifted": p_value < 0.05,
            }

    return drift_scores
```

## Compliance Reporting

Generate explanation reports for compliance:

```python
def generate_explanation_report(
    model_id: str,
    start_date: datetime,
    end_date: datetime,
) -> dict:
    """Generate explanation compliance report."""
    predictions = client.get_predictions(
        model_id=model_id,
        start_time=start_date,
        end_time=end_date,
    )

    total = len(predictions)
    with_explanation = sum(
        1 for p in predictions
        if "explanations" in p.metadata
    )

    # Analyze explanations
    feature_summary = defaultdict(list)
    for pred in predictions:
        if "explanations" in pred.metadata:
            attrs = pred.metadata["explanations"]["feature_attributions"]
            for feature, value in attrs.items():
                feature_summary[feature].append(abs(value))

    return {
        "model_id": model_id,
        "period": {
            "start": start_date.isoformat(),
            "end": end_date.isoformat(),
        },
        "coverage": {
            "total_predictions": total,
            "with_explanations": with_explanation,
            "coverage_rate": with_explanation / total if total > 0 else 0,
        },
        "feature_importance": {
            feature: {
                "mean": np.mean(values),
                "std": np.std(values),
                "median": np.median(values),
            }
            for feature, values in feature_summary.items()
        },
        "top_features": sorted(
            feature_summary.keys(),
            key=lambda f: np.mean(feature_summary[f]),
            reverse=True,
        )[:5],
    }
```

## Deep Learning Explanations

### Attention Weights

For transformer models:

```python
def log_attention_prediction(inputs, outputs, attention_weights):
    client.log_prediction(
        model_id=model_id,
        features={"input_text": inputs},
        prediction=outputs,
        metadata={
            "explanations": {
                "method": "attention",
                "attention_weights": attention_weights.tolist(),
                "attention_heads": attention_heads,
            },
        },
    )
```

### Integrated Gradients

For neural networks:

```python
from captum.attr import IntegratedGradients

ig = IntegratedGradients(model)

def predict_with_ig(inputs):
    # Get attributions
    attributions = ig.attribute(inputs, target=predicted_class)

    client.log_prediction(
        model_id=model_id,
        features=features,
        prediction=prediction,
        metadata={
            "explanations": {
                "method": "integrated_gradients",
                "feature_attributions": {
                    name: float(attributions[0][i])
                    for i, name in enumerate(feature_names)
                },
                "steps": 50,
            },
        },
    )
```

## Best Practices

### Performance

- **Sample explanations** - Don't compute for every prediction in high-volume systems
- **Async computation** - Generate explanations asynchronously
- **Cache explanations** - For identical inputs

### Storage

- **Compress attributions** - For models with many features
- **Set retention policies** - Based on compliance requirements
- **Archive old explanations** - To cold storage

### Validation

- **Verify attribution sums** - SHAP values should approximately sum to prediction
- **Cross-validate methods** - Compare SHAP, LIME, etc. for consistency
- **Test edge cases** - Ensure explanations make sense for extreme inputs

## Related Documentation

- [Compliance & Audit](/docs/guides/compliance-audit) - Audit trail configuration
- [LLM Observability](/docs/guides/llm-observability) - LLM-specific explanations
- [Performance Tracking](/docs/guides/performance-tracking) - Model performance
