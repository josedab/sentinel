"""Population Stability Index (PSI) for drift detection."""

from typing import Any

import numpy as np
import numpy.typing as npt

from sentinel.core.models import DriftResult
from sentinel.core.types import DataType
from sentinel.drift.base import DriftDetector
from sentinel.drift.utils import (
    align_distributions,
    bin_data,
    compute_category_counts,
    compute_quantile_bins,
)


class PSIDetector(DriftDetector):
    """Drift detector using Population Stability Index (PSI).

    PSI is widely used in credit scoring and financial services to
    measure how much a distribution has shifted. It compares binned
    distributions using a formula similar to KL divergence.

    PSI = sum((actual% - expected%) * ln(actual% / expected%))

    Standard thresholds:
    - PSI < 0.1: No significant change
    - 0.1 <= PSI < 0.2: Moderate change (investigate)
    - PSI >= 0.2: Significant change (action required)
    """

    name: str = "psi"
    supported_types: list[DataType] = [DataType.NUMERIC, DataType.CATEGORICAL]

    def __init__(
        self,
        warning_threshold: float = 0.1,
        critical_threshold: float = 0.2,
        n_bins: int = 10,
    ) -> None:
        """Initialize PSI detector.

        Args:
            warning_threshold: PSI threshold for warning (default 0.1).
            critical_threshold: PSI threshold for critical (default 0.2).
            n_bins: Number of bins for numeric data (default 10).
        """
        super().__init__(warning_threshold, critical_threshold)
        self.n_bins = n_bins

    def detect(
        self,
        reference: npt.NDArray[Any],
        current: npt.NDArray[Any],
        feature_name: str = "feature",
    ) -> DriftResult:
        """Detect drift using PSI.

        Args:
            reference: Reference distribution samples.
            current: Current distribution samples.
            feature_name: Name of the feature being analyzed.

        Returns:
            DriftResult containing PSI results.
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

        # Compute quantile-based bins from reference
        bin_edges = compute_quantile_bins(ref_clean, self.n_bins)

        # Compute binned distributions
        ref_probs = bin_data(ref_clean, bin_edges)
        cur_probs = bin_data(cur_clean, bin_edges)

        # Compute PSI
        psi_value = self._compute_psi(ref_probs, cur_probs)

        return self._create_result(
            feature_name=feature_name,
            statistic=psi_value,
            drift_score=psi_value,
            metadata={
                "n_reference": len(ref_clean),
                "n_current": len(cur_clean),
                "n_bins": len(bin_edges) - 1,
                "bin_contributions": self._compute_bin_contributions(
                    ref_probs, cur_probs
                ).tolist(),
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

        psi_value = self._compute_psi(ref_probs, cur_probs)

        return self._create_result(
            feature_name=feature_name,
            statistic=psi_value,
            drift_score=psi_value,
            metadata={
                "n_reference": len(reference),
                "n_current": len(current),
                "n_categories": len(ref_probs),
                "ref_categories": {str(k): v for k, v in ref_counts.items()},
                "cur_categories": {str(k): v for k, v in cur_counts.items()},
            },
        )

    def _compute_psi(
        self,
        expected: npt.NDArray[np.floating[Any]],
        actual: npt.NDArray[np.floating[Any]],
        epsilon: float = 1e-10,
    ) -> float:
        """Compute PSI between expected and actual distributions.

        Args:
            expected: Expected (reference) probability distribution.
            actual: Actual (current) probability distribution.
            epsilon: Small value to prevent division by zero.

        Returns:
            PSI value.
        """
        # Add epsilon to prevent log(0)
        expected = expected + epsilon
        actual = actual + epsilon

        # Normalize
        expected = expected / expected.sum()
        actual = actual / actual.sum()

        psi = np.sum((actual - expected) * np.log(actual / expected))
        return float(psi)

    def _compute_bin_contributions(
        self,
        expected: npt.NDArray[np.floating[Any]],
        actual: npt.NDArray[np.floating[Any]],
        epsilon: float = 1e-10,
    ) -> npt.NDArray[np.floating[Any]]:
        """Compute per-bin PSI contributions."""
        expected = expected + epsilon
        actual = actual + epsilon
        expected = expected / expected.sum()
        actual = actual / actual.sum()
        return (actual - expected) * np.log(actual / expected)
