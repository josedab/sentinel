"""Semantic drift detector using embedding similarity."""

import logging
from typing import Any

import numpy as np
import numpy.typing as npt
from scipy import stats

from sentinel.core.types import DriftStatus
from sentinel.llm.embeddings.base import EmbeddingProvider
from sentinel.llm.models import LLMDriftResult
from sentinel.llm.types import EmbeddingVector, LLMDriftType

logger = logging.getLogger(__name__)


class SemanticDriftDetector:
    """Detects semantic drift in LLM outputs using embedding similarity.

    This detector compares the semantic meaning of LLM outputs between
    reference and current periods using embedding vectors. It supports
    multiple detection methods:

    1. Centroid Distance: Compare centroids of reference and current embeddings
    2. Distribution Shift: Compare distributions using statistical tests
    3. Nearest Neighbor: Compare average distance to reference samples
    """

    name: str = "semantic_drift"

    def __init__(
        self,
        embedding_provider: EmbeddingProvider,
        warning_threshold: float = 0.15,
        critical_threshold: float = 0.30,
        method: str = "centroid",
    ) -> None:
        """Initialize semantic drift detector.

        Args:
            embedding_provider: Provider for generating embeddings.
            warning_threshold: Threshold for warning status.
            critical_threshold: Threshold for critical status.
            method: Detection method ('centroid', 'distribution', 'nearest_neighbor').
        """
        self.embedding_provider = embedding_provider
        self.warning_threshold = warning_threshold
        self.critical_threshold = critical_threshold
        self.method = method

    async def detect(
        self,
        reference_embeddings: list[EmbeddingVector],
        current_embeddings: list[EmbeddingVector],
    ) -> LLMDriftResult:
        """Detect semantic drift between reference and current embeddings.

        Args:
            reference_embeddings: Embeddings from reference period.
            current_embeddings: Embeddings from current period.

        Returns:
            LLMDriftResult with drift detection results.
        """
        if len(reference_embeddings) < 10:
            raise ValueError("Need at least 10 reference embeddings for drift detection")
        if len(current_embeddings) < 10:
            raise ValueError("Need at least 10 current embeddings for drift detection")

        ref_array = np.array(reference_embeddings)
        cur_array = np.array(current_embeddings)

        if self.method == "centroid":
            result = self._detect_centroid(ref_array, cur_array)
        elif self.method == "distribution":
            result = self._detect_distribution(ref_array, cur_array)
        elif self.method == "nearest_neighbor":
            result = self._detect_nearest_neighbor(ref_array, cur_array)
        else:
            raise ValueError(f"Unknown detection method: {self.method}")

        return result

    async def detect_from_texts(
        self,
        reference_texts: list[str],
        current_texts: list[str],
    ) -> LLMDriftResult:
        """Detect semantic drift from raw texts.

        Args:
            reference_texts: Text outputs from reference period.
            current_texts: Text outputs from current period.

        Returns:
            LLMDriftResult with drift detection results.
        """
        reference_embeddings = await self.embedding_provider.embed_batch(reference_texts)
        current_embeddings = await self.embedding_provider.embed_batch(current_texts)

        return await self.detect(reference_embeddings, current_embeddings)

    def detect_from_reference(
        self,
        reference_centroid: npt.NDArray[Any],
        reference_std: float,
        current_embeddings: list[EmbeddingVector],
    ) -> LLMDriftResult:
        """Detect drift using pre-computed reference statistics.

        Args:
            reference_centroid: Pre-computed centroid of reference embeddings.
            reference_std: Pre-computed standard deviation.
            current_embeddings: Current embeddings to compare.

        Returns:
            LLMDriftResult with drift detection results.
        """
        if len(current_embeddings) < 10:
            raise ValueError("Need at least 10 current embeddings for drift detection")

        cur_array = np.array(current_embeddings)
        cur_centroid = np.mean(cur_array, axis=0)
        cur_std = np.std(np.linalg.norm(cur_array - cur_centroid, axis=1))

        # Compute cosine distance between centroids
        cosine_sim = self._cosine_similarity(reference_centroid, cur_centroid)
        drift_score = 1.0 - cosine_sim  # Convert to distance

        # Also compute Euclidean distance normalized by std
        euclidean_dist = np.linalg.norm(reference_centroid - cur_centroid)
        normalized_dist = euclidean_dist / (reference_std + 1e-8)

        # Combine metrics
        combined_score = 0.7 * drift_score + 0.3 * min(normalized_dist / 3.0, 1.0)

        status = self._determine_status(combined_score)

        return LLMDriftResult(
            drift_type=LLMDriftType.SEMANTIC,
            statistic=cosine_sim,
            drift_score=combined_score,
            status=status,
            threshold_warning=self.warning_threshold,
            threshold_critical=self.critical_threshold,
            reference_mean=float(np.linalg.norm(reference_centroid)),
            current_mean=float(np.linalg.norm(cur_centroid)),
            reference_std=reference_std,
            current_std=cur_std,
            details={
                "method": "centroid_from_reference",
                "cosine_similarity": cosine_sim,
                "euclidean_distance": euclidean_dist,
                "normalized_distance": normalized_dist,
                "n_current": len(current_embeddings),
            },
        )

    def _detect_centroid(
        self,
        ref_array: npt.NDArray[Any],
        cur_array: npt.NDArray[Any],
    ) -> LLMDriftResult:
        """Detect drift using centroid distance method.

        Computes the centroid (mean) of each distribution and measures
        the cosine distance between them.
        """
        ref_centroid = np.mean(ref_array, axis=0)
        cur_centroid = np.mean(cur_array, axis=0)

        # Cosine similarity between centroids
        cosine_sim = self._cosine_similarity(ref_centroid, cur_centroid)
        drift_score = 1.0 - cosine_sim

        # Compute within-cluster variance for context
        ref_distances = np.linalg.norm(ref_array - ref_centroid, axis=1)
        cur_distances = np.linalg.norm(cur_array - cur_centroid, axis=1)

        ref_std = float(np.std(ref_distances))
        cur_std = float(np.std(cur_distances))

        status = self._determine_status(drift_score)

        return LLMDriftResult(
            drift_type=LLMDriftType.SEMANTIC,
            statistic=cosine_sim,
            drift_score=drift_score,
            status=status,
            threshold_warning=self.warning_threshold,
            threshold_critical=self.critical_threshold,
            reference_mean=float(np.mean(ref_distances)),
            current_mean=float(np.mean(cur_distances)),
            reference_std=ref_std,
            current_std=cur_std,
            details={
                "method": "centroid",
                "cosine_similarity": cosine_sim,
                "euclidean_distance": float(np.linalg.norm(ref_centroid - cur_centroid)),
                "n_reference": len(ref_array),
                "n_current": len(cur_array),
            },
        )

    def _detect_distribution(
        self,
        ref_array: npt.NDArray[Any],
        cur_array: npt.NDArray[Any],
    ) -> LLMDriftResult:
        """Detect drift using distribution comparison.

        Uses the Maximum Mean Discrepancy (MMD) test to compare
        the full distributions of embeddings.
        """
        # Compute MMD (simplified using random projections)
        n_projections = 100
        dim = ref_array.shape[1]

        # Random projections
        np.random.seed(42)  # For reproducibility
        projections = np.random.randn(n_projections, dim)
        projections = projections / np.linalg.norm(projections, axis=1, keepdims=True)

        # Project both sets
        ref_proj = ref_array @ projections.T
        cur_proj = cur_array @ projections.T

        # Compare distributions using KS test on each projection
        ks_stats = []
        p_values = []
        for i in range(n_projections):
            stat, p_val = stats.ks_2samp(ref_proj[:, i], cur_proj[:, i])
            ks_stats.append(stat)
            p_values.append(p_val)

        # Aggregate: use mean KS statistic
        mean_ks = float(np.mean(ks_stats))
        mean_p = float(np.mean(p_values))

        # Scale to 0-1 range
        drift_score = min(mean_ks * 2, 1.0)

        status = self._determine_status(drift_score)

        return LLMDriftResult(
            drift_type=LLMDriftType.SEMANTIC,
            statistic=mean_ks,
            drift_score=drift_score,
            status=status,
            threshold_warning=self.warning_threshold,
            threshold_critical=self.critical_threshold,
            details={
                "method": "distribution",
                "mean_ks_statistic": mean_ks,
                "mean_p_value": mean_p,
                "n_projections": n_projections,
                "significant_dimensions": sum(1 for p in p_values if p < 0.05),
                "n_reference": len(ref_array),
                "n_current": len(cur_array),
            },
        )

    def _detect_nearest_neighbor(
        self,
        ref_array: npt.NDArray[Any],
        cur_array: npt.NDArray[Any],
    ) -> LLMDriftResult:
        """Detect drift using nearest neighbor distances.

        For each current embedding, find its nearest neighbor in the
        reference set and compute the average distance.
        """
        # Compute pairwise distances (current vs reference)
        # Using cosine similarity
        ref_norms = np.linalg.norm(ref_array, axis=1, keepdims=True)
        cur_norms = np.linalg.norm(cur_array, axis=1, keepdims=True)

        ref_normalized = ref_array / (ref_norms + 1e-8)
        cur_normalized = cur_array / (cur_norms + 1e-8)

        # Similarity matrix
        similarity_matrix = cur_normalized @ ref_normalized.T

        # For each current sample, find max similarity (nearest neighbor)
        max_similarities = np.max(similarity_matrix, axis=1)
        min_distances = 1.0 - max_similarities

        # Drift score is based on average nearest neighbor distance
        avg_distance = float(np.mean(min_distances))
        std_distance = float(np.std(min_distances))

        # Compute baseline: average NN distance within reference set
        ref_sim_matrix = ref_normalized @ ref_normalized.T
        np.fill_diagonal(ref_sim_matrix, -np.inf)  # Exclude self
        ref_max_similarities = np.max(ref_sim_matrix, axis=1)
        ref_baseline = float(np.mean(1.0 - ref_max_similarities))

        # Drift score is relative increase in distance
        relative_increase = (avg_distance - ref_baseline) / (ref_baseline + 1e-8)
        drift_score = min(max(relative_increase, 0.0), 1.0)

        status = self._determine_status(drift_score)

        return LLMDriftResult(
            drift_type=LLMDriftType.SEMANTIC,
            statistic=avg_distance,
            drift_score=drift_score,
            status=status,
            threshold_warning=self.warning_threshold,
            threshold_critical=self.critical_threshold,
            reference_mean=ref_baseline,
            current_mean=avg_distance,
            reference_std=0.0,
            current_std=std_distance,
            details={
                "method": "nearest_neighbor",
                "avg_nn_distance": avg_distance,
                "std_nn_distance": std_distance,
                "reference_baseline": ref_baseline,
                "relative_increase": relative_increase,
                "n_reference": len(ref_array),
                "n_current": len(cur_array),
            },
        )

    @staticmethod
    def _cosine_similarity(vec1: npt.NDArray[Any], vec2: npt.NDArray[Any]) -> float:
        """Compute cosine similarity between two vectors."""
        norm1 = np.linalg.norm(vec1)
        norm2 = np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return float(np.dot(vec1, vec2) / (norm1 * norm2))

    def _determine_status(self, drift_score: float) -> DriftStatus:
        """Determine drift status from score."""
        if drift_score >= self.critical_threshold:
            return DriftStatus.CRITICAL
        if drift_score >= self.warning_threshold:
            return DriftStatus.WARNING
        return DriftStatus.NO_DRIFT
