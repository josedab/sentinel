"""Drift simulation for demo data generation."""

import random
from typing import Any

from demo.generators.models import DemoFeature, DemoModel


class DriftSimulator:
    """Simulates data drift for demo models."""

    def __init__(self, seed: int | None = None) -> None:
        """Initialize drift simulator.

        Args:
            seed: Random seed for reproducibility.
        """
        self.rng = random.Random(seed)

    def generate_reference_value(self, feature: DemoFeature) -> Any:
        """Generate a value for reference distribution.

        Args:
            feature: Feature definition.

        Returns:
            Generated value.
        """
        if feature.data_type == "categorical":
            if feature.categories:
                return self.rng.choice(feature.categories)
            return "unknown"

        # Numeric
        min_val = feature.min_value or 0.0
        max_val = feature.max_value or 100.0

        # Normal distribution centered in the middle
        mean = (min_val + max_val) / 2
        std = (max_val - min_val) / 6  # 99.7% within range

        value = self.rng.gauss(mean, std)
        return max(min_val, min(max_val, value))

    def generate_drifted_value(
        self,
        feature: DemoFeature,
        drift_progress: float,
    ) -> Any:
        """Generate a value with drift applied.

        Args:
            feature: Feature definition.
            drift_progress: How much drift to apply (0.0 = none, 1.0 = full).

        Returns:
            Generated value with drift.
        """
        if not feature.drift_target or drift_progress <= 0:
            return self.generate_reference_value(feature)

        if feature.data_type == "categorical":
            # For categorical, bias toward first category
            if feature.categories and self.rng.random() < drift_progress * feature.drift_amount:
                return feature.categories[0]
            return self.generate_reference_value(feature)

        # Numeric - shift the mean
        min_val = feature.min_value or 0.0
        max_val = feature.max_value or 100.0

        original_mean = (min_val + max_val) / 2
        shift_amount = (max_val - min_val) * feature.drift_amount * drift_progress
        new_mean = original_mean + shift_amount

        std = (max_val - min_val) / 6
        value = self.rng.gauss(new_mean, std)
        return max(min_val, min(max_val, value))

    def generate_features(
        self,
        model: DemoModel,
        drift_progress: float = 0.0,
    ) -> dict[str, Any]:
        """Generate feature values for a prediction.

        Args:
            model: Model definition.
            drift_progress: How much drift to apply.

        Returns:
            Dict of feature name to value.
        """
        features = {}
        for feat in model.features:
            if drift_progress > 0:
                features[feat.name] = self.generate_drifted_value(feat, drift_progress)
            else:
                features[feat.name] = self.generate_reference_value(feat)
        return features

    def generate_prediction(
        self,
        model: DemoModel,
        features: dict[str, Any],
    ) -> tuple[Any, list[float] | None]:
        """Generate a prediction value.

        Args:
            model: Model definition.
            features: Input features.

        Returns:
            Tuple of (prediction, probabilities or None).
        """
        if model.prediction_type == "classification":
            if model.prediction_classes:
                pred = self.rng.choice(model.prediction_classes)
                # Generate probabilities
                n_classes = len(model.prediction_classes)
                probs = [self.rng.random() for _ in range(n_classes)]
                total = sum(probs)
                probs = [p / total for p in probs]
                return pred, probs
            return 0, [0.5, 0.5]

        # Regression
        # Generate based on feature values
        total = sum(v for v in features.values() if isinstance(v, (int, float)))
        noise = self.rng.gauss(0, total * 0.1)
        return round(total + noise, 2), None
