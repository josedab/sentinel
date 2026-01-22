"""SHAP-based model explainability for Sentinel.

This module provides SHAP integration for explaining model
predictions and understanding feature importance.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable

import numpy as np

logger = logging.getLogger(__name__)


class ExplainerType(str, Enum):
    """Types of SHAP explainers."""

    TREE = "tree"
    LINEAR = "linear"
    KERNEL = "kernel"
    DEEP = "deep"
    AUTO = "auto"


@dataclass
class FeatureContribution:
    """Contribution of a single feature to prediction.

    Attributes:
        feature_name: Name of the feature.
        feature_value: Value of the feature for this prediction.
        shap_value: SHAP value (contribution to prediction).
        baseline_value: Expected value without this feature.
    """

    feature_name: str
    feature_value: Any
    shap_value: float
    baseline_value: float | None = None
    percentile: float | None = None  # Where this value falls in distribution


@dataclass
class SHAPExplanation:
    """SHAP explanation for a prediction.

    Attributes:
        prediction_id: ID of explained prediction.
        model_id: Model identifier.
        predicted_value: The prediction value.
        base_value: Expected prediction value (average).
        contributions: Feature contributions.
        timestamp: Explanation timestamp.
    """

    prediction_id: str
    model_id: str
    predicted_value: Any
    base_value: float
    contributions: list[FeatureContribution] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def top_contributors(self) -> list[FeatureContribution]:
        """Get top contributing features by absolute SHAP value."""
        return sorted(
            self.contributions,
            key=lambda c: abs(c.shap_value),
            reverse=True,
        )

    def get_contribution(self, feature_name: str) -> FeatureContribution | None:
        """Get contribution for a specific feature."""
        for c in self.contributions:
            if c.feature_name == feature_name:
                return c
        return None

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "prediction_id": self.prediction_id,
            "model_id": self.model_id,
            "predicted_value": self.predicted_value,
            "base_value": self.base_value,
            "contributions": [
                {
                    "feature": c.feature_name,
                    "value": c.feature_value,
                    "shap_value": c.shap_value,
                }
                for c in self.contributions
            ],
            "timestamp": self.timestamp.isoformat(),
        }


class SHAPExplainer:
    """SHAP-based model explainer.

    Provides SHAP-based explanations for model predictions,
    helping understand which features drive each prediction.

    Example:
        ```python
        # Create explainer with model
        explainer = SHAPExplainer(
            model=sklearn_model,
            background_data=training_data,
            explainer_type=ExplainerType.TREE,
        )

        # Explain a single prediction
        explanation = await explainer.explain(
            prediction_id="pred-123",
            model_id="my-model",
            features={"age": 25, "income": 50000},
            predicted_value=0.85,
        )

        # Batch explanations
        explanations = await explainer.explain_batch(predictions)
        ```
    """

    def __init__(
        self,
        model: Any = None,
        background_data: Any = None,
        explainer_type: ExplainerType = ExplainerType.AUTO,
        feature_names: list[str] | None = None,
        model_predict_fn: Callable[..., Any] | None = None,
    ) -> None:
        """Initialize SHAP explainer.

        Args:
            model: ML model to explain (sklearn, xgboost, etc.).
            background_data: Background dataset for SHAP.
            explainer_type: Type of SHAP explainer to use.
            feature_names: Names of features.
            model_predict_fn: Custom prediction function.
        """
        self.model = model
        self.background_data = background_data
        self.explainer_type = explainer_type
        self.feature_names = feature_names
        self.model_predict_fn = model_predict_fn

        self._explainer: Any = None
        self._base_value: float | None = None

    def initialize(self) -> None:
        """Initialize the SHAP explainer."""
        if self._explainer is not None:
            return

        try:
            import shap

            if self.explainer_type == ExplainerType.AUTO:
                self._explainer = self._auto_select_explainer(shap)
            elif self.explainer_type == ExplainerType.TREE:
                self._explainer = shap.TreeExplainer(self.model, self.background_data)
            elif self.explainer_type == ExplainerType.LINEAR:
                self._explainer = shap.LinearExplainer(self.model, self.background_data)
            elif self.explainer_type == ExplainerType.KERNEL:
                predict_fn = self.model_predict_fn or self.model.predict
                self._explainer = shap.KernelExplainer(predict_fn, self.background_data)
            elif self.explainer_type == ExplainerType.DEEP:
                self._explainer = shap.DeepExplainer(self.model, self.background_data)

            # Get base value
            if hasattr(self._explainer, "expected_value"):
                self._base_value = float(
                    np.mean(self._explainer.expected_value)
                    if isinstance(self._explainer.expected_value, np.ndarray)
                    else self._explainer.expected_value
                )

            logger.info(f"Initialized {self.explainer_type.value} SHAP explainer")

        except ImportError:
            logger.warning("SHAP not installed. Using fallback explainer.")
            self._explainer = "fallback"

    def _auto_select_explainer(self, shap: Any) -> Any:
        """Automatically select best explainer for model type."""
        model_type = type(self.model).__name__.lower()

        # Tree-based models
        tree_models = ["randomforest", "gradientboosting", "xgb", "lgbm", "catboost"]
        if any(t in model_type for t in tree_models):
            return shap.TreeExplainer(self.model, self.background_data)

        # Linear models
        linear_models = ["linear", "logistic", "ridge", "lasso"]
        if any(t in model_type for t in linear_models):
            return shap.LinearExplainer(self.model, self.background_data)

        # Default to kernel
        predict_fn = self.model_predict_fn or self.model.predict
        return shap.KernelExplainer(predict_fn, self.background_data)

    async def explain(
        self,
        prediction_id: str,
        model_id: str,
        features: dict[str, Any],
        predicted_value: Any,
    ) -> SHAPExplanation:
        """Explain a single prediction.

        Args:
            prediction_id: Prediction identifier.
            model_id: Model identifier.
            features: Feature values.
            predicted_value: The prediction result.

        Returns:
            SHAP explanation.
        """
        self.initialize()

        if self._explainer == "fallback":
            return self._fallback_explain(
                prediction_id, model_id, features, predicted_value
            )

        # Convert features to array
        feature_names = self.feature_names or list(features.keys())
        feature_array = np.array([[features.get(f, 0) for f in feature_names]])

        # Calculate SHAP values
        shap_values = self._explainer.shap_values(feature_array)

        # Handle multi-output models
        if isinstance(shap_values, list):
            shap_values = shap_values[1] if len(shap_values) > 1 else shap_values[0]

        # Create contributions
        contributions = []
        for i, (name, value) in enumerate(zip(feature_names, feature_array[0])):
            contributions.append(FeatureContribution(
                feature_name=name,
                feature_value=value,
                shap_value=float(shap_values[0][i]),
                baseline_value=self._base_value,
            ))

        return SHAPExplanation(
            prediction_id=prediction_id,
            model_id=model_id,
            predicted_value=predicted_value,
            base_value=self._base_value or 0.0,
            contributions=contributions,
        )

    async def explain_batch(
        self,
        predictions: list[dict[str, Any]],
    ) -> list[SHAPExplanation]:
        """Explain multiple predictions.

        Args:
            predictions: List of prediction dicts with id, model_id, features, predicted_value.

        Returns:
            List of SHAP explanations.
        """
        explanations = []
        for pred in predictions:
            explanation = await self.explain(
                prediction_id=pred["prediction_id"],
                model_id=pred["model_id"],
                features=pred["features"],
                predicted_value=pred["predicted_value"],
            )
            explanations.append(explanation)
        return explanations

    def _fallback_explain(
        self,
        prediction_id: str,
        model_id: str,
        features: dict[str, Any],
        predicted_value: Any,
    ) -> SHAPExplanation:
        """Provide fallback explanation without SHAP.

        Uses simple feature importance based on model coefficients
        or feature variance.
        """
        contributions = []

        # Try to get model coefficients
        if self.model and hasattr(self.model, "coef_"):
            coefs = np.array(self.model.coef_)
            if coefs.ndim > 1:
                coefs = coefs[0]

            feature_names = self.feature_names or list(features.keys())
            for i, (name, value) in enumerate(zip(feature_names, features.values())):
                coef = coefs[i] if i < len(coefs) else 0.0
                contributions.append(FeatureContribution(
                    feature_name=name,
                    feature_value=value,
                    shap_value=float(coef * value),
                ))

        else:
            # Simple variance-based importance
            for name, value in features.items():
                contributions.append(FeatureContribution(
                    feature_name=name,
                    feature_value=value,
                    shap_value=0.0,  # Unknown
                ))

        return SHAPExplanation(
            prediction_id=prediction_id,
            model_id=model_id,
            predicted_value=predicted_value,
            base_value=0.0,
            contributions=contributions,
            metadata={"fallback": True},
        )

    async def get_global_importance(
        self,
        sample_data: Any,
        top_k: int = 10,
    ) -> list[dict[str, Any]]:
        """Calculate global feature importance.

        Args:
            sample_data: Sample data for importance calculation.
            top_k: Number of top features to return.

        Returns:
            List of features with importance scores.
        """
        self.initialize()

        if self._explainer == "fallback":
            return []

        # Calculate SHAP values for sample
        shap_values = self._explainer.shap_values(sample_data)

        if isinstance(shap_values, list):
            shap_values = shap_values[1] if len(shap_values) > 1 else shap_values[0]

        # Calculate mean absolute SHAP values
        mean_abs_shap = np.abs(shap_values).mean(axis=0)

        feature_names = self.feature_names or [f"feature_{i}" for i in range(len(mean_abs_shap))]

        # Sort by importance
        importance = [
            {"feature": name, "importance": float(value)}
            for name, value in zip(feature_names, mean_abs_shap)
        ]
        importance.sort(key=lambda x: x["importance"], reverse=True)

        return importance[:top_k]

    async def get_interaction_effects(
        self,
        sample_data: Any,
        feature_pairs: list[tuple[str, str]] | None = None,
    ) -> dict[str, float]:
        """Calculate feature interaction effects.

        Args:
            sample_data: Sample data for interaction calculation.
            feature_pairs: Specific pairs to analyze (None for all).

        Returns:
            Dictionary of interaction strengths.
        """
        self.initialize()

        if self._explainer == "fallback":
            return {}

        try:
            import shap

            shap_values = self._explainer.shap_values(sample_data)
            if isinstance(shap_values, list):
                shap_values = shap_values[1] if len(shap_values) > 1 else shap_values[0]

            # Calculate interaction values
            if hasattr(self._explainer, "shap_interaction_values"):
                interaction_values = self._explainer.shap_interaction_values(sample_data)
            else:
                # Approximate interactions
                return {"message": "Interaction values not available for this explainer type"}

            # Summarize interactions
            feature_names = self.feature_names or [f"f{i}" for i in range(interaction_values.shape[1])]

            interactions = {}
            for i, name_i in enumerate(feature_names):
                for j, name_j in enumerate(feature_names):
                    if i < j:
                        pair_key = f"{name_i}_{name_j}"
                        if feature_pairs and (name_i, name_j) not in feature_pairs:
                            continue
                        interactions[pair_key] = float(
                            np.abs(interaction_values[:, i, j]).mean()
                        )

            return interactions

        except Exception as e:
            logger.warning(f"Error calculating interactions: {e}")
            return {}
