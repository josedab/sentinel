"""Chi-square test for categorical drift detection."""

from typing import Any

import numpy as np
import numpy.typing as npt
from scipy import stats

from sentinel.core.models import DriftResult
from sentinel.core.types import DataType
from sentinel.drift.base import DriftDetector
from sentinel.drift.utils import align_distributions, compute_category_counts


class ChiSquareDetector(DriftDetector):
    """Drift detector using Chi-square test for categorical data.

    The Chi-square test measures whether observed frequencies differ
    significantly from expected frequencies. It's particularly suitable
    for categorical features with multiple categories.

    The drift score is derived from the p-value:
    - drift_score = 1 - p_value

    Lower p-values indicate more significant differences between
    the categorical distributions.
    """

    name: str = "chi_square"
    supported_types: list[DataType] = [DataType.CATEGORICAL, DataType.BOOLEAN]

    def __init__(
        self,
        warning_threshold: float = 0.1,
        critical_threshold: float = 0.2,
        alpha: float = 0.05,
        min_expected_freq: float = 5.0,
    ) -> None:
        """Initialize Chi-square detector.

        Args:
            warning_threshold: Threshold for warning drift status.
            critical_threshold: Threshold for critical drift status.
            alpha: Significance level for the test.
            min_expected_freq: Minimum expected frequency per category.
        """
        super().__init__(warning_threshold, critical_threshold)
        self.alpha = alpha
        self.min_expected_freq = min_expected_freq

    def detect(
        self,
        reference: npt.NDArray[Any],
        current: npt.NDArray[Any],
        feature_name: str = "feature",
    ) -> DriftResult:
        """Detect drift using Chi-square test.

        Args:
            reference: Reference distribution samples.
            current: Current distribution samples.
            feature_name: Name of the feature being analyzed.

        Returns:
            DriftResult containing Chi-square test results.
        """
        # Compute category counts
        ref_counts = compute_category_counts(reference)
        cur_counts = compute_category_counts(current)

        # Align categories and get frequencies
        ref_probs, cur_probs = align_distributions(ref_counts, cur_counts)

        # Convert to frequencies for chi-square test
        n_current = len(current)
        n_reference = len(reference)

        observed = cur_probs * n_current
        expected = ref_probs * n_current

        # Check for low expected frequencies
        low_freq_categories = np.sum(expected < self.min_expected_freq)

        # Perform chi-square test
        # Add small epsilon to avoid division by zero
        expected = np.maximum(expected, 1e-10)

        if len(observed) < 2:
            # Cannot perform chi-square with less than 2 categories
            return self._create_result(
                feature_name=feature_name,
                statistic=0.0,
                drift_score=0.0,
                p_value=1.0,
                metadata={
                    "n_reference": n_reference,
                    "n_current": n_current,
                    "n_categories": len(observed),
                    "warning": "Insufficient categories for chi-square test",
                },
            )

        # Use scipy's chisquare test
        statistic, p_value = stats.chisquare(observed, expected)

        # Convert p-value to drift score
        drift_score = 1.0 - p_value

        return self._create_result(
            feature_name=feature_name,
            statistic=float(statistic),
            drift_score=float(drift_score),
            p_value=float(p_value),
            metadata={
                "n_reference": n_reference,
                "n_current": n_current,
                "n_categories": len(observed),
                "degrees_of_freedom": len(observed) - 1,
                "alpha": self.alpha,
                "significant": p_value < self.alpha,
                "low_freq_categories": int(low_freq_categories),
                "ref_distribution": {
                    str(k): v for k, v in ref_counts.items()
                },
                "cur_distribution": {
                    str(k): v for k, v in cur_counts.items()
                },
            },
        )
