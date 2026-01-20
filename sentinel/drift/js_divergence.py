"""Jensen-Shannon divergence for drift detection."""

from typing import Any

import numpy as np
import numpy.typing as npt

from sentinel.core.models import DriftResult
from sentinel.core.types import DataType
from sentinel.drift.base import DriftDetector
from sentinel.drift.utils import (
    add_smoothing,
    align_distributions,
    compute_category_counts,
    compute_histogram,
)


class JSDivergenceDetector(DriftDetector):
    """Drift detector using Jensen-Shannon divergence.

    The JS divergence is a symmetric, bounded measure derived from
    KL divergence. It ranges from 0 (identical distributions) to 1
    (completely different distributions when using log base 2).

    JS(P || Q) = 0.5 * KL(P || M) + 0.5 * KL(Q || M)
    where M = (P + Q) / 2

    This makes it more suitable for drift detection than KL divergence
    since it's symmetric and always defined.
    """

    name: str = "js_divergence"
    supported_types: list[DataType] = [DataType.NUMERIC, DataType.CATEGORICAL]

    def __init__(
        self,
        warning_threshold: float = 0.1,
        critical_threshold: float = 0.2,
        n_bins: int = 20,
    ) -> None:
        """Initialize JS divergence detector.

        Args:
            warning_threshold: Threshold for warning drift status.
            critical_threshold: Threshold for critical drift status.
            n_bins: Number of bins for histogram (numeric data).
        """
        super().__init__(warning_threshold, critical_threshold)
        self.n_bins = n_bins

    def detect(
        self,
        reference: npt.NDArray[Any],
        current: npt.NDArray[Any],
        feature_name: str = "feature",
    ) -> DriftResult:
        """Detect drift using JS divergence.

        Args:
            reference: Reference distribution samples.
            current: Current distribution samples.
            feature_name: Name of the feature being analyzed.

        Returns:
            DriftResult containing JS divergence results.
        """
        # Determine if data is categorical
        if self._is_categorical(reference):
            return self._detect_categorical(reference, current, feature_name)
        return self._detect_numeric(reference, current, feature_name)

    def _is_categorical(self, data: npt.NDArray[Any]) -> bool:
        """Check if data appears to be categorical."""
        try:
            arr = np.asarray(data, dtype=float)
            unique_ratio = len(np.unique(arr)) / len(arr)
            return unique_ratio < 0.05 or len(np.unique(arr)) < 10
        except (ValueError, TypeError):
            return True

    def _detect_numeric(
        self,
        reference: npt.NDArray[Any],
        current: npt.NDArray[Any],
        feature_name: str,
    ) -> DriftResult:
        """Detect drift in numeric data."""
        ref_clean, cur_clean = self._validate_inputs(reference, current)

        # Determine common range for histogram
        combined_min = min(ref_clean.min(), cur_clean.min())
        combined_max = max(ref_clean.max(), cur_clean.max())
        range_vals = (combined_min, combined_max)

        # Compute histograms with same bins
        ref_probs, _ = compute_histogram(ref_clean, self.n_bins, range_vals)
        cur_probs, _ = compute_histogram(cur_clean, self.n_bins, range_vals)

        # Compute JS divergence
        js_value = self._compute_js_divergence(ref_probs, cur_probs)

        return self._create_result(
            feature_name=feature_name,
            statistic=js_value,
            drift_score=js_value,
            metadata={
                "n_reference": len(ref_clean),
                "n_current": len(cur_clean),
                "n_bins": self.n_bins,
                "range": [combined_min, combined_max],
                "ref_mean": float(np.mean(ref_clean)),
                "cur_mean": float(np.mean(cur_clean)),
            },
        )

    def _detect_categorical(
        self,
        reference: npt.NDArray[Any],
        current: npt.NDArray[Any],
        feature_name: str,
    ) -> DriftResult:
        """Detect drift in categorical data."""
        ref_counts = compute_category_counts(reference)
        cur_counts = compute_category_counts(current)

        ref_probs, cur_probs = align_distributions(ref_counts, cur_counts)

        js_value = self._compute_js_divergence(ref_probs, cur_probs)

        return self._create_result(
            feature_name=feature_name,
            statistic=js_value,
            drift_score=js_value,
            metadata={
                "n_reference": len(reference),
                "n_current": len(current),
                "n_categories": len(ref_probs),
            },
        )

    def _compute_js_divergence(
        self,
        p: npt.NDArray[np.floating[Any]],
        q: npt.NDArray[np.floating[Any]],
    ) -> float:
        """Compute Jensen-Shannon divergence.

        Args:
            p: First probability distribution.
            q: Second probability distribution.

        Returns:
            JS divergence value in [0, 1].
        """
        # Add smoothing and normalize
        p = add_smoothing(p)
        q = add_smoothing(q)

        # Compute mixture distribution
        m = (p + q) / 2

        # Compute JS divergence using log base 2 for [0, 1] range
        kl_pm = np.sum(p * np.log2(p / m))
        kl_qm = np.sum(q * np.log2(q / m))

        return float(0.5 * kl_pm + 0.5 * kl_qm)
