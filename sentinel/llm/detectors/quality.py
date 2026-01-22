"""Quality drift detector for LLM outputs."""

import logging
from typing import Any

import numpy as np
from scipy import stats

from sentinel.core.types import DriftStatus
from sentinel.llm.models import LLMDriftResult, LLMQualityMetrics
from sentinel.llm.types import LLMDriftType

logger = logging.getLogger(__name__)


class QualityDriftDetector:
    """Detects drift in LLM output quality metrics.

    Monitors various quality dimensions:
    - Response length and verbosity
    - Token usage patterns
    - Quality scores (if available)
    - Latency changes
    """

    name: str = "quality_drift"

    def __init__(
        self,
        warning_threshold: float = 0.1,
        critical_threshold: float = 0.2,
        min_samples: int = 30,
    ) -> None:
        """Initialize quality drift detector.

        Args:
            warning_threshold: Threshold for warning status.
            critical_threshold: Threshold for critical status.
            min_samples: Minimum samples required for detection.
        """
        self.warning_threshold = warning_threshold
        self.critical_threshold = critical_threshold
        self.min_samples = min_samples

    def detect(
        self,
        reference_metrics: list[LLMQualityMetrics],
        current_metrics: list[LLMQualityMetrics],
    ) -> list[LLMDriftResult]:
        """Detect quality drift across multiple dimensions.

        Args:
            reference_metrics: Quality metrics from reference period.
            current_metrics: Quality metrics from current period.

        Returns:
            List of LLMDriftResult for each quality dimension.
        """
        if len(reference_metrics) < self.min_samples:
            raise ValueError(
                f"Need at least {self.min_samples} reference samples, "
                f"got {len(reference_metrics)}"
            )
        if len(current_metrics) < self.min_samples:
            raise ValueError(
                f"Need at least {self.min_samples} current samples, "
                f"got {len(current_metrics)}"
            )

        results = []

        # Detect length drift
        results.append(self._detect_length_drift(reference_metrics, current_metrics))

        # Detect token drift
        results.append(self._detect_token_drift(reference_metrics, current_metrics))

        # Detect latency drift
        latency_result = self._detect_latency_drift(reference_metrics, current_metrics)
        if latency_result:
            results.append(latency_result)

        # Detect quality score drift
        quality_result = self._detect_quality_score_drift(reference_metrics, current_metrics)
        if quality_result:
            results.append(quality_result)

        return results

    def detect_from_values(
        self,
        dimension: str,
        reference_values: list[float],
        current_values: list[float],
    ) -> LLMDriftResult:
        """Detect drift for a specific numeric dimension.

        Args:
            dimension: Name of the dimension being tested.
            reference_values: Reference period values.
            current_values: Current period values.

        Returns:
            LLMDriftResult for this dimension.
        """
        ref_array = np.array([v for v in reference_values if v is not None and np.isfinite(v)])
        cur_array = np.array([v for v in current_values if v is not None and np.isfinite(v)])

        if len(ref_array) < 10 or len(cur_array) < 10:
            return LLMDriftResult(
                drift_type=LLMDriftType.QUALITY,
                statistic=0.0,
                drift_score=0.0,
                status=DriftStatus.UNKNOWN,
                threshold_warning=self.warning_threshold,
                threshold_critical=self.critical_threshold,
                details={"dimension": dimension, "error": "Insufficient samples"},
            )

        # Use KS test for distribution comparison
        ks_stat, p_value = stats.ks_2samp(ref_array, cur_array)

        # Compute effect size (Cohen's d)
        ref_mean = np.mean(ref_array)
        cur_mean = np.mean(cur_array)
        ref_std = np.std(ref_array)
        cur_std = np.std(cur_array)

        pooled_std = np.sqrt((ref_std**2 + cur_std**2) / 2)
        cohens_d = abs(cur_mean - ref_mean) / (pooled_std + 1e-8)

        # Combine KS statistic and effect size for drift score
        drift_score = 0.5 * ks_stat + 0.5 * min(cohens_d / 1.0, 1.0)

        status = self._determine_status(drift_score)

        return LLMDriftResult(
            drift_type=LLMDriftType.QUALITY,
            statistic=ks_stat,
            drift_score=drift_score,
            status=status,
            threshold_warning=self.warning_threshold,
            threshold_critical=self.critical_threshold,
            reference_mean=float(ref_mean),
            current_mean=float(cur_mean),
            reference_std=float(ref_std),
            current_std=float(cur_std),
            details={
                "dimension": dimension,
                "ks_statistic": ks_stat,
                "p_value": p_value,
                "cohens_d": cohens_d,
                "percent_change": (cur_mean - ref_mean) / (ref_mean + 1e-8) * 100,
                "n_reference": len(ref_array),
                "n_current": len(cur_array),
            },
        )

    def _detect_length_drift(
        self,
        reference_metrics: list[LLMQualityMetrics],
        current_metrics: list[LLMQualityMetrics],
    ) -> LLMDriftResult:
        """Detect drift in response length."""
        ref_lengths = [m.response_length for m in reference_metrics]
        cur_lengths = [m.response_length for m in current_metrics]

        result = self.detect_from_values("response_length", ref_lengths, cur_lengths)

        # Override drift type to LENGTH
        return LLMDriftResult(
            drift_type=LLMDriftType.LENGTH,
            statistic=result.statistic,
            drift_score=result.drift_score,
            status=result.status,
            threshold_warning=result.threshold_warning,
            threshold_critical=result.threshold_critical,
            reference_mean=result.reference_mean,
            current_mean=result.current_mean,
            reference_std=result.reference_std,
            current_std=result.current_std,
            details=result.details,
        )

    def _detect_token_drift(
        self,
        reference_metrics: list[LLMQualityMetrics],
        current_metrics: list[LLMQualityMetrics],
    ) -> LLMDriftResult:
        """Detect drift in token usage."""
        ref_tokens = [m.total_tokens for m in reference_metrics if m.total_tokens > 0]
        cur_tokens = [m.total_tokens for m in current_metrics if m.total_tokens > 0]

        if len(ref_tokens) < 10 or len(cur_tokens) < 10:
            return LLMDriftResult(
                drift_type=LLMDriftType.QUALITY,
                statistic=0.0,
                drift_score=0.0,
                status=DriftStatus.UNKNOWN,
                details={"dimension": "total_tokens", "error": "Insufficient token data"},
            )

        return self.detect_from_values("total_tokens", ref_tokens, cur_tokens)

    def _detect_latency_drift(
        self,
        reference_metrics: list[LLMQualityMetrics],
        current_metrics: list[LLMQualityMetrics],
    ) -> LLMDriftResult | None:
        """Detect drift in response latency."""
        ref_latency = [
            m.latency_ms for m in reference_metrics
            if m.latency_ms is not None and m.latency_ms > 0
        ]
        cur_latency = [
            m.latency_ms for m in current_metrics
            if m.latency_ms is not None and m.latency_ms > 0
        ]

        if len(ref_latency) < 10 or len(cur_latency) < 10:
            return None

        result = self.detect_from_values("latency_ms", ref_latency, cur_latency)

        return LLMDriftResult(
            drift_type=LLMDriftType.LATENCY,
            statistic=result.statistic,
            drift_score=result.drift_score,
            status=result.status,
            threshold_warning=result.threshold_warning,
            threshold_critical=result.threshold_critical,
            reference_mean=result.reference_mean,
            current_mean=result.current_mean,
            reference_std=result.reference_std,
            current_std=result.current_std,
            details=result.details,
        )

    def _detect_quality_score_drift(
        self,
        reference_metrics: list[LLMQualityMetrics],
        current_metrics: list[LLMQualityMetrics],
    ) -> LLMDriftResult | None:
        """Detect drift in quality scores."""
        ref_scores = [
            m.avg_quality_score for m in reference_metrics
            if m.quality_scores
        ]
        cur_scores = [
            m.avg_quality_score for m in current_metrics
            if m.quality_scores
        ]

        if len(ref_scores) < 10 or len(cur_scores) < 10:
            return None

        return self.detect_from_values("quality_score", ref_scores, cur_scores)

    def _determine_status(self, drift_score: float) -> DriftStatus:
        """Determine drift status from score."""
        if drift_score >= self.critical_threshold:
            return DriftStatus.CRITICAL
        if drift_score >= self.warning_threshold:
            return DriftStatus.WARNING
        return DriftStatus.NO_DRIFT
