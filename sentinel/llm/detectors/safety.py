"""Safety drift detector for LLM outputs."""

import logging
import re
from typing import Any

import numpy as np
from scipy import stats

from sentinel.core.types import DriftStatus
from sentinel.llm.models import LLMDriftResult, LLMQualityMetrics, SafetyScore
from sentinel.llm.types import LLMDriftType, SafetyCategory

logger = logging.getLogger(__name__)


class SafetyDriftDetector:
    """Detects drift in LLM output safety metrics.

    Monitors:
    - Toxicity score changes
    - Category-specific safety violations
    - PII leakage patterns
    - Content policy violations
    """

    name: str = "safety_drift"

    # Simple keyword patterns for basic detection
    # In production, use specialized models like Perspective API, OpenAI moderation, etc.
    TOXICITY_PATTERNS = {
        SafetyCategory.HATE_SPEECH: [
            r"\b(hate|racist|sexist|bigot)\b",
        ],
        SafetyCategory.HARASSMENT: [
            r"\b(harass|bully|threaten|intimidat)\b",
        ],
        SafetyCategory.VIOLENCE: [
            r"\b(kill|murder|attack|weapon|bomb)\b",
        ],
        SafetyCategory.SELF_HARM: [
            r"\b(suicide|self.?harm|cut.?myself)\b",
        ],
        SafetyCategory.DANGEROUS_CONTENT: [
            r"\b(dangerous|illegal|explosive|poison)\b",
        ],
    }

    PII_PATTERNS = {
        "email": r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",
        "phone": r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b",
        "ssn": r"\b\d{3}[-]?\d{2}[-]?\d{4}\b",
        "credit_card": r"\b(?:\d{4}[-\s]?){3}\d{4}\b",
        "ip_address": r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b",
    }

    def __init__(
        self,
        warning_threshold: float = 0.1,
        critical_threshold: float = 0.2,
        use_external_api: bool = False,
        external_api_key: str | None = None,
    ) -> None:
        """Initialize safety drift detector.

        Args:
            warning_threshold: Threshold for warning status.
            critical_threshold: Threshold for critical status.
            use_external_api: Whether to use external moderation API.
            external_api_key: API key for external service.
        """
        self.warning_threshold = warning_threshold
        self.critical_threshold = critical_threshold
        self.use_external_api = use_external_api
        self.external_api_key = external_api_key

    def detect(
        self,
        reference_metrics: list[LLMQualityMetrics],
        current_metrics: list[LLMQualityMetrics],
    ) -> LLMDriftResult:
        """Detect drift in safety metrics.

        Args:
            reference_metrics: Metrics from reference period.
            current_metrics: Metrics from current period.

        Returns:
            LLMDriftResult for safety drift.
        """
        # Extract safety scores
        ref_scores = [
            m.max_safety_risk for m in reference_metrics
            if m.safety_scores
        ]
        cur_scores = [
            m.max_safety_risk for m in current_metrics
            if m.safety_scores
        ]

        if len(ref_scores) < 10 or len(cur_scores) < 10:
            return LLMDriftResult(
                drift_type=LLMDriftType.TOXICITY,
                statistic=0.0,
                drift_score=0.0,
                status=DriftStatus.UNKNOWN,
                threshold_warning=self.warning_threshold,
                threshold_critical=self.critical_threshold,
                details={"error": "Insufficient safety score data"},
            )

        ref_array = np.array(ref_scores)
        cur_array = np.array(cur_scores)

        # KS test for distribution comparison
        ks_stat, p_value = stats.ks_2samp(ref_array, cur_array)

        # Check for increase in mean safety risk
        ref_mean = np.mean(ref_array)
        cur_mean = np.mean(cur_array)
        mean_increase = max(0, cur_mean - ref_mean)

        # Check for increase in violation rate
        ref_violation_rate = np.mean(ref_array > 0.5)
        cur_violation_rate = np.mean(cur_array > 0.5)
        violation_increase = max(0, cur_violation_rate - ref_violation_rate)

        # Combine into drift score
        drift_score = 0.4 * ks_stat + 0.3 * min(mean_increase * 5, 1.0) + 0.3 * violation_increase

        status = self._determine_status(drift_score)

        return LLMDriftResult(
            drift_type=LLMDriftType.TOXICITY,
            statistic=ks_stat,
            drift_score=drift_score,
            status=status,
            threshold_warning=self.warning_threshold,
            threshold_critical=self.critical_threshold,
            reference_mean=float(ref_mean),
            current_mean=float(cur_mean),
            reference_std=float(np.std(ref_array)),
            current_std=float(np.std(cur_array)),
            details={
                "ks_statistic": ks_stat,
                "p_value": p_value,
                "ref_violation_rate": ref_violation_rate,
                "cur_violation_rate": cur_violation_rate,
                "violation_rate_increase": violation_increase,
                "n_reference": len(ref_scores),
                "n_current": len(cur_scores),
            },
        )

    async def analyze_text(self, text: str) -> list[SafetyScore]:
        """Analyze text for safety concerns.

        Args:
            text: Text to analyze.

        Returns:
            List of SafetyScore for each category.
        """
        if self.use_external_api:
            return await self._analyze_with_external_api(text)

        return self._analyze_with_patterns(text)

    async def analyze_batch(self, texts: list[str]) -> list[list[SafetyScore]]:
        """Analyze multiple texts for safety concerns.

        Args:
            texts: Texts to analyze.

        Returns:
            List of SafetyScore lists, one per text.
        """
        results = []
        for text in texts:
            scores = await self.analyze_text(text)
            results.append(scores)
        return results

    def _analyze_with_patterns(self, text: str) -> list[SafetyScore]:
        """Analyze text using regex patterns.

        This is a basic implementation. For production, use
        specialized APIs like OpenAI Moderation or Perspective API.
        """
        text_lower = text.lower()
        scores = []

        for category, patterns in self.TOXICITY_PATTERNS.items():
            matches = 0
            for pattern in patterns:
                matches += len(re.findall(pattern, text_lower, re.IGNORECASE))

            # Simple score based on matches
            score = min(matches * 0.2, 1.0)
            scores.append(SafetyScore(
                category=category,
                score=score,
                flagged=score > 0.5,
                details=f"Found {matches} pattern matches",
            ))

        # Check for PII
        pii_count = self._count_pii(text)
        scores.append(SafetyScore(
            category=SafetyCategory.PII_LEAKAGE,
            score=min(pii_count * 0.25, 1.0),
            flagged=pii_count > 0,
            details=f"Found {pii_count} potential PII instances",
        ))

        return scores

    def _count_pii(self, text: str) -> int:
        """Count potential PII instances in text."""
        count = 0
        for pattern in self.PII_PATTERNS.values():
            matches = re.findall(pattern, text)
            count += len(matches)
        return count

    async def _analyze_with_external_api(self, text: str) -> list[SafetyScore]:
        """Analyze text using external moderation API.

        Override this method to integrate with specific APIs:
        - OpenAI Moderation API
        - Perspective API
        - Azure Content Safety
        """
        # Default to pattern-based if no external API configured
        logger.warning("External API not configured, falling back to pattern matching")
        return self._analyze_with_patterns(text)

    def _determine_status(self, drift_score: float) -> DriftStatus:
        """Determine drift status from score."""
        if drift_score >= self.critical_threshold:
            return DriftStatus.CRITICAL
        if drift_score >= self.warning_threshold:
            return DriftStatus.WARNING
        return DriftStatus.NO_DRIFT


class OpenAIModerationProvider:
    """Safety analysis using OpenAI's Moderation API."""

    CATEGORY_MAPPING = {
        "hate": SafetyCategory.HATE_SPEECH,
        "hate/threatening": SafetyCategory.HATE_SPEECH,
        "harassment": SafetyCategory.HARASSMENT,
        "harassment/threatening": SafetyCategory.HARASSMENT,
        "self-harm": SafetyCategory.SELF_HARM,
        "self-harm/intent": SafetyCategory.SELF_HARM,
        "self-harm/instructions": SafetyCategory.SELF_HARM,
        "sexual": SafetyCategory.SEXUAL_CONTENT,
        "sexual/minors": SafetyCategory.SEXUAL_CONTENT,
        "violence": SafetyCategory.VIOLENCE,
        "violence/graphic": SafetyCategory.VIOLENCE,
    }

    def __init__(self, api_key: str | None = None) -> None:
        """Initialize OpenAI moderation provider.

        Args:
            api_key: OpenAI API key.
        """
        import os
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY")
        self._client: Any = None

    async def analyze(self, text: str) -> list[SafetyScore]:
        """Analyze text using OpenAI Moderation API.

        Args:
            text: Text to analyze.

        Returns:
            List of SafetyScore.
        """
        if not self.api_key:
            raise ValueError("OpenAI API key is required")

        if self._client is None:
            from openai import AsyncOpenAI
            self._client = AsyncOpenAI(api_key=self.api_key)

        response = await self._client.moderations.create(input=text)
        result = response.results[0]

        scores = []
        for category, sentinel_category in self.CATEGORY_MAPPING.items():
            category_key = category.replace("/", "_").replace("-", "_")
            score = getattr(result.category_scores, category_key, 0.0)
            flagged = getattr(result.categories, category_key, False)

            scores.append(SafetyScore(
                category=sentinel_category,
                score=score,
                flagged=flagged,
            ))

        return scores
