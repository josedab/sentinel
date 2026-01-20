"""Kolmogorov-Smirnov test for drift detection."""

from typing import Any

import numpy as np
import numpy.typing as npt
from scipy import stats

from sentinel.core.models import DriftResult
from sentinel.core.types import DataType
from sentinel.drift.base import DriftDetector


class KSTestDetector(DriftDetector):
    """Drift detector using two-sample Kolmogorov-Smirnov test.

    The KS test measures the maximum distance between the cumulative
    distribution functions of two samples. It's particularly useful
    for detecting shifts in continuous distributions.

    The drift score is derived from the p-value:
    - drift_score = 1 - p_value

    Lower p-values (higher drift scores) indicate more significant
    differences between distributions.
    """

    name: str = "ks_test"
    supported_types: list[DataType] = [DataType.NUMERIC]

    def __init__(
        self,
        warning_threshold: float = 0.1,
        critical_threshold: float = 0.2,
        alpha: float = 0.05,
    ) -> None:
        """Initialize KS test detector.

        Args:
            warning_threshold: Threshold for warning drift status.
            critical_threshold: Threshold for critical drift status.
            alpha: Significance level for the test.
        """
        super().__init__(warning_threshold, critical_threshold)
        self.alpha = alpha

    def detect(
        self,
        reference: npt.NDArray[Any],
        current: npt.NDArray[Any],
        feature_name: str = "feature",
    ) -> DriftResult:
        """Detect drift using two-sample KS test.

        Args:
            reference: Reference distribution samples.
            current: Current distribution samples.
            feature_name: Name of the feature being analyzed.

        Returns:
            DriftResult containing KS test results.
        """
        ref_clean, cur_clean = self._validate_inputs(reference, current)

        # Perform two-sample KS test
        statistic, p_value = stats.ks_2samp(ref_clean, cur_clean)

        # Convert p-value to drift score (lower p = higher drift)
        drift_score = 1.0 - p_value

        return self._create_result(
            feature_name=feature_name,
            statistic=float(statistic),
            drift_score=float(drift_score),
            p_value=float(p_value),
            metadata={
                "n_reference": len(ref_clean),
                "n_current": len(cur_clean),
                "alpha": self.alpha,
                "significant": p_value < self.alpha,
                "ref_mean": float(np.mean(ref_clean)),
                "ref_std": float(np.std(ref_clean)),
                "cur_mean": float(np.mean(cur_clean)),
                "cur_std": float(np.std(cur_clean)),
            },
        )
