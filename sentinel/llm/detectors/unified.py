"""Unified LLM drift detector combining all detection methods."""

import logging
from datetime import datetime
from typing import Any

import numpy as np

from sentinel.core.types import DriftStatus
from sentinel.llm.detectors.quality import QualityDriftDetector
from sentinel.llm.detectors.response import ResponseDriftDetector
from sentinel.llm.detectors.safety import SafetyDriftDetector
from sentinel.llm.detectors.semantic import SemanticDriftDetector
from sentinel.llm.embeddings.base import EmbeddingProvider
from sentinel.llm.models import (
    LLMDriftResult,
    LLMPrediction,
    LLMQualityMetrics,
    SemanticDriftReport,
)
from sentinel.llm.types import EmbeddingVector, LLMDriftType

logger = logging.getLogger(__name__)


class UnifiedLLMDriftDetector:
    """Unified drift detector for comprehensive LLM monitoring.

    Combines:
    - Semantic drift detection (embedding-based)
    - Quality drift detection (metrics-based)
    - Safety drift detection (toxicity/content)
    - Response drift detection (format/style)

    Provides aggregated drift reports with prioritized findings.
    """

    def __init__(
        self,
        embedding_provider: EmbeddingProvider,
        semantic_warning: float = 0.15,
        semantic_critical: float = 0.30,
        quality_warning: float = 0.10,
        quality_critical: float = 0.20,
        safety_warning: float = 0.10,
        safety_critical: float = 0.20,
    ) -> None:
        """Initialize unified detector.

        Args:
            embedding_provider: Provider for semantic embeddings.
            semantic_warning: Warning threshold for semantic drift.
            semantic_critical: Critical threshold for semantic drift.
            quality_warning: Warning threshold for quality drift.
            quality_critical: Critical threshold for quality drift.
            safety_warning: Warning threshold for safety drift.
            safety_critical: Critical threshold for safety drift.
        """
        self.embedding_provider = embedding_provider

        # Initialize sub-detectors
        self.semantic_detector = SemanticDriftDetector(
            embedding_provider=embedding_provider,
            warning_threshold=semantic_warning,
            critical_threshold=semantic_critical,
        )
        self.quality_detector = QualityDriftDetector(
            warning_threshold=quality_warning,
            critical_threshold=quality_critical,
        )
        self.safety_detector = SafetyDriftDetector(
            warning_threshold=safety_warning,
            critical_threshold=safety_critical,
        )
        self.response_detector = ResponseDriftDetector(
            warning_threshold=quality_warning,
            critical_threshold=quality_critical,
        )

    async def detect(
        self,
        reference_predictions: list[LLMPrediction],
        current_predictions: list[LLMPrediction],
        model_id: str,
        reference_period: tuple[datetime, datetime] | None = None,
        current_period: tuple[datetime, datetime] | None = None,
    ) -> SemanticDriftReport:
        """Run comprehensive drift detection.

        Args:
            reference_predictions: LLM predictions from reference period.
            current_predictions: LLM predictions from current period.
            model_id: Model identifier for the report.
            reference_period: Optional explicit reference time range.
            current_period: Optional explicit current time range.

        Returns:
            SemanticDriftReport with all findings.
        """
        all_results: list[LLMDriftResult] = []

        # 1. Semantic drift detection
        semantic_result = await self._detect_semantic_drift(
            reference_predictions, current_predictions
        )
        if semantic_result:
            all_results.append(semantic_result)

        # 2. Quality drift detection
        quality_results = self._detect_quality_drift(
            reference_predictions, current_predictions
        )
        all_results.extend(quality_results)

        # 3. Safety drift detection
        safety_result = self._detect_safety_drift(
            reference_predictions, current_predictions
        )
        if safety_result:
            all_results.append(safety_result)

        # 4. Response format/style drift
        response_results = self.response_detector.detect(
            reference_predictions, current_predictions
        )
        all_results.extend(response_results)

        # Compute aggregate scores
        semantic_score = self._get_score_for_type(all_results, LLMDriftType.SEMANTIC)
        quality_score = self._compute_quality_aggregate(all_results)
        safety_score = self._get_score_for_type(all_results, LLMDriftType.TOXICITY)

        # Overall score (weighted average)
        overall_score = (
            0.4 * semantic_score +
            0.3 * quality_score +
            0.3 * safety_score
        )

        # Determine overall status
        overall_status = self._determine_overall_status(all_results)

        # Find top drifted dimensions
        top_drifted = self._get_top_drifted(all_results)

        # Determine time ranges
        ref_start, ref_end = self._get_time_range(reference_predictions, reference_period)
        cur_start, cur_end = self._get_time_range(current_predictions, current_period)

        return SemanticDriftReport(
            model_id=model_id,
            reference_start=ref_start,
            reference_end=ref_end,
            current_start=cur_start,
            current_end=cur_end,
            n_reference=len(reference_predictions),
            n_current=len(current_predictions),
            embedding_model=self.embedding_provider.name,
            embedding_dimension=self.embedding_provider.dimension,
            drift_results=all_results,
            semantic_drift_score=semantic_score,
            quality_drift_score=quality_score,
            safety_drift_score=safety_score,
            overall_status=overall_status,
            overall_score=overall_score,
            top_drifted_dimensions=top_drifted,
        )

    async def detect_with_embeddings(
        self,
        reference_embeddings: list[EmbeddingVector],
        current_embeddings: list[EmbeddingVector],
        reference_metrics: list[LLMQualityMetrics] | None = None,
        current_metrics: list[LLMQualityMetrics] | None = None,
        model_id: str = "unknown",
    ) -> SemanticDriftReport:
        """Detect drift using pre-computed embeddings.

        Args:
            reference_embeddings: Pre-computed reference embeddings.
            current_embeddings: Pre-computed current embeddings.
            reference_metrics: Optional quality metrics for reference.
            current_metrics: Optional quality metrics for current.
            model_id: Model identifier.

        Returns:
            SemanticDriftReport with findings.
        """
        all_results: list[LLMDriftResult] = []

        # Semantic drift
        semantic_result = await self.semantic_detector.detect(
            reference_embeddings, current_embeddings
        )
        all_results.append(semantic_result)

        # Quality drift (if metrics provided)
        quality_score = 0.0
        if reference_metrics and current_metrics:
            quality_results = self.quality_detector.detect(
                reference_metrics, current_metrics
            )
            all_results.extend(quality_results)
            quality_score = self._compute_quality_aggregate(quality_results)

            # Safety drift
            safety_result = self.safety_detector.detect(
                reference_metrics, current_metrics
            )
            all_results.append(safety_result)

        semantic_score = semantic_result.drift_score
        safety_score = self._get_score_for_type(all_results, LLMDriftType.TOXICITY)

        overall_score = 0.5 * semantic_score + 0.3 * quality_score + 0.2 * safety_score
        overall_status = self._determine_overall_status(all_results)

        now = datetime.utcnow()

        return SemanticDriftReport(
            model_id=model_id,
            reference_start=now,
            reference_end=now,
            current_start=now,
            current_end=now,
            n_reference=len(reference_embeddings),
            n_current=len(current_embeddings),
            embedding_model=self.embedding_provider.name,
            embedding_dimension=self.embedding_provider.dimension,
            drift_results=all_results,
            semantic_drift_score=semantic_score,
            quality_drift_score=quality_score,
            safety_drift_score=safety_score,
            overall_status=overall_status,
            overall_score=overall_score,
            top_drifted_dimensions=self._get_top_drifted(all_results),
        )

    async def _detect_semantic_drift(
        self,
        reference: list[LLMPrediction],
        current: list[LLMPrediction],
    ) -> LLMDriftResult | None:
        """Detect semantic drift from predictions."""
        # Extract embeddings or compute them
        ref_embeddings = []
        cur_embeddings = []

        # Use pre-computed embeddings if available
        for p in reference:
            if p.response_embedding:
                ref_embeddings.append(np.array(p.response_embedding))
        for p in current:
            if p.response_embedding:
                cur_embeddings.append(np.array(p.response_embedding))

        # If not enough pre-computed, generate them
        if len(ref_embeddings) < 10:
            ref_texts = [p.response for p in reference]
            ref_embeddings = await self.embedding_provider.embed_batch(ref_texts)

        if len(cur_embeddings) < 10:
            cur_texts = [p.response for p in current]
            cur_embeddings = await self.embedding_provider.embed_batch(cur_texts)

        if len(ref_embeddings) < 10 or len(cur_embeddings) < 10:
            return None

        return await self.semantic_detector.detect(ref_embeddings, cur_embeddings)

    def _detect_quality_drift(
        self,
        reference: list[LLMPrediction],
        current: list[LLMPrediction],
    ) -> list[LLMDriftResult]:
        """Detect quality drift from predictions."""
        ref_metrics = [p.quality_metrics for p in reference if p.quality_metrics]
        cur_metrics = [p.quality_metrics for p in current if p.quality_metrics]

        if len(ref_metrics) < 30 or len(cur_metrics) < 30:
            return []

        return self.quality_detector.detect(ref_metrics, cur_metrics)

    def _detect_safety_drift(
        self,
        reference: list[LLMPrediction],
        current: list[LLMPrediction],
    ) -> LLMDriftResult | None:
        """Detect safety drift from predictions."""
        ref_metrics = [p.quality_metrics for p in reference if p.quality_metrics]
        cur_metrics = [p.quality_metrics for p in current if p.quality_metrics]

        if len(ref_metrics) < 30 or len(cur_metrics) < 30:
            return None

        return self.safety_detector.detect(ref_metrics, cur_metrics)

    def _get_score_for_type(
        self,
        results: list[LLMDriftResult],
        drift_type: LLMDriftType,
    ) -> float:
        """Get drift score for a specific type."""
        for result in results:
            if result.drift_type == drift_type:
                return result.drift_score
        return 0.0

    def _compute_quality_aggregate(
        self,
        results: list[LLMDriftResult],
    ) -> float:
        """Compute aggregate quality drift score."""
        quality_types = {
            LLMDriftType.QUALITY,
            LLMDriftType.LENGTH,
            LLMDriftType.LATENCY,
        }
        quality_results = [r for r in results if r.drift_type in quality_types]

        if not quality_results:
            return 0.0

        return float(np.mean([r.drift_score for r in quality_results]))

    def _determine_overall_status(
        self,
        results: list[LLMDriftResult],
    ) -> DriftStatus:
        """Determine overall drift status from all results."""
        if not results:
            return DriftStatus.UNKNOWN

        # If any critical, overall is critical
        if any(r.status == DriftStatus.CRITICAL for r in results):
            return DriftStatus.CRITICAL

        # If any warning, overall is warning
        if any(r.status == DriftStatus.WARNING for r in results):
            return DriftStatus.WARNING

        return DriftStatus.NO_DRIFT

    def _get_top_drifted(
        self,
        results: list[LLMDriftResult],
        top_n: int = 5,
    ) -> list[str]:
        """Get top drifted dimensions."""
        drifted = [
            (r.drift_type.value, r.drift_score)
            for r in results
            if r.status.is_drifted
        ]
        drifted.sort(key=lambda x: x[1], reverse=True)
        return [d[0] for d in drifted[:top_n]]

    def _get_time_range(
        self,
        predictions: list[LLMPrediction],
        explicit_range: tuple[datetime, datetime] | None,
    ) -> tuple[datetime, datetime]:
        """Get time range from predictions or explicit range."""
        if explicit_range:
            return explicit_range

        if not predictions:
            now = datetime.utcnow()
            return now, now

        timestamps = [p.timestamp for p in predictions]
        return min(timestamps), max(timestamps)
