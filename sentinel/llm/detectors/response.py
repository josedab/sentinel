"""Response format and style drift detector for LLM outputs."""

import logging
import re
from collections import Counter
from typing import Any

import numpy as np
from scipy import stats

from sentinel.core.types import DriftStatus
from sentinel.llm.models import LLMDriftResult, LLMPrediction
from sentinel.llm.types import LLMDriftType

logger = logging.getLogger(__name__)


class ResponseDriftDetector:
    """Detects drift in LLM response characteristics.

    Monitors:
    - Response format (JSON validity, markdown structure)
    - Writing style (sentence length, vocabulary)
    - Sentiment distribution
    - Topic distribution
    """

    name: str = "response_drift"

    def __init__(
        self,
        warning_threshold: float = 0.1,
        critical_threshold: float = 0.2,
    ) -> None:
        """Initialize response drift detector.

        Args:
            warning_threshold: Threshold for warning status.
            critical_threshold: Threshold for critical status.
        """
        self.warning_threshold = warning_threshold
        self.critical_threshold = critical_threshold

    def detect(
        self,
        reference_predictions: list[LLMPrediction],
        current_predictions: list[LLMPrediction],
    ) -> list[LLMDriftResult]:
        """Detect response format and style drift.

        Args:
            reference_predictions: Predictions from reference period.
            current_predictions: Predictions from current period.

        Returns:
            List of LLMDriftResult for different response dimensions.
        """
        results = []

        # Format drift
        format_result = self._detect_format_drift(reference_predictions, current_predictions)
        if format_result:
            results.append(format_result)

        # Style drift
        style_result = self._detect_style_drift(reference_predictions, current_predictions)
        if style_result:
            results.append(style_result)

        # Sentiment drift
        sentiment_result = self._detect_sentiment_drift(reference_predictions, current_predictions)
        if sentiment_result:
            results.append(sentiment_result)

        return results

    def _detect_format_drift(
        self,
        reference: list[LLMPrediction],
        current: list[LLMPrediction],
    ) -> LLMDriftResult | None:
        """Detect drift in response format characteristics."""
        ref_formats = [self._analyze_format(p.response) for p in reference]
        cur_formats = [self._analyze_format(p.response) for p in current]

        # Compare format distributions
        ref_json_rate = np.mean([f["is_json"] for f in ref_formats])
        cur_json_rate = np.mean([f["is_json"] for f in cur_formats])

        ref_markdown_rate = np.mean([f["has_markdown"] for f in ref_formats])
        cur_markdown_rate = np.mean([f["has_markdown"] for f in cur_formats])

        ref_code_rate = np.mean([f["has_code_block"] for f in ref_formats])
        cur_code_rate = np.mean([f["has_code_block"] for f in cur_formats])

        ref_list_rate = np.mean([f["has_list"] for f in ref_formats])
        cur_list_rate = np.mean([f["has_list"] for f in cur_formats])

        # Compute format divergence
        divergences = [
            abs(cur_json_rate - ref_json_rate),
            abs(cur_markdown_rate - ref_markdown_rate),
            abs(cur_code_rate - ref_code_rate),
            abs(cur_list_rate - ref_list_rate),
        ]

        drift_score = np.mean(divergences)
        status = self._determine_status(drift_score)

        return LLMDriftResult(
            drift_type=LLMDriftType.FORMAT,
            statistic=float(np.max(divergences)),
            drift_score=drift_score,
            status=status,
            threshold_warning=self.warning_threshold,
            threshold_critical=self.critical_threshold,
            details={
                "ref_json_rate": ref_json_rate,
                "cur_json_rate": cur_json_rate,
                "ref_markdown_rate": ref_markdown_rate,
                "cur_markdown_rate": cur_markdown_rate,
                "ref_code_rate": ref_code_rate,
                "cur_code_rate": cur_code_rate,
                "ref_list_rate": ref_list_rate,
                "cur_list_rate": cur_list_rate,
                "n_reference": len(reference),
                "n_current": len(current),
            },
        )

    def _detect_style_drift(
        self,
        reference: list[LLMPrediction],
        current: list[LLMPrediction],
    ) -> LLMDriftResult | None:
        """Detect drift in writing style."""
        ref_styles = [self._analyze_style(p.response) for p in reference]
        cur_styles = [self._analyze_style(p.response) for p in current]

        # Compare style metrics using KS test
        style_metrics = ["avg_sentence_length", "vocabulary_richness", "avg_word_length"]
        ks_stats = []

        for metric in style_metrics:
            ref_values = [s[metric] for s in ref_styles]
            cur_values = [s[metric] for s in cur_styles]

            if len(ref_values) >= 10 and len(cur_values) >= 10:
                ks_stat, _ = stats.ks_2samp(ref_values, cur_values)
                ks_stats.append(ks_stat)

        if not ks_stats:
            return None

        drift_score = float(np.mean(ks_stats))
        status = self._determine_status(drift_score)

        return LLMDriftResult(
            drift_type=LLMDriftType.STYLE,
            statistic=float(np.max(ks_stats)),
            drift_score=drift_score,
            status=status,
            threshold_warning=self.warning_threshold,
            threshold_critical=self.critical_threshold,
            reference_mean=float(np.mean([s["avg_sentence_length"] for s in ref_styles])),
            current_mean=float(np.mean([s["avg_sentence_length"] for s in cur_styles])),
            details={
                "ref_avg_sentence_length": np.mean([s["avg_sentence_length"] for s in ref_styles]),
                "cur_avg_sentence_length": np.mean([s["avg_sentence_length"] for s in cur_styles]),
                "ref_vocabulary_richness": np.mean([s["vocabulary_richness"] for s in ref_styles]),
                "cur_vocabulary_richness": np.mean([s["vocabulary_richness"] for s in cur_styles]),
                "n_reference": len(reference),
                "n_current": len(current),
            },
        )

    def _detect_sentiment_drift(
        self,
        reference: list[LLMPrediction],
        current: list[LLMPrediction],
    ) -> LLMDriftResult | None:
        """Detect drift in response sentiment."""
        ref_sentiments = [self._analyze_sentiment(p.response) for p in reference]
        cur_sentiments = [self._analyze_sentiment(p.response) for p in current]

        # Compare sentiment distributions
        ref_scores = [s["compound"] for s in ref_sentiments]
        cur_scores = [s["compound"] for s in cur_sentiments]

        if len(ref_scores) < 10 or len(cur_scores) < 10:
            return None

        ks_stat, p_value = stats.ks_2samp(ref_scores, cur_scores)

        ref_mean = np.mean(ref_scores)
        cur_mean = np.mean(cur_scores)

        # Check for significant sentiment shift
        mean_shift = abs(cur_mean - ref_mean)

        drift_score = 0.6 * ks_stat + 0.4 * min(mean_shift, 1.0)
        status = self._determine_status(drift_score)

        return LLMDriftResult(
            drift_type=LLMDriftType.SENTIMENT,
            statistic=ks_stat,
            drift_score=drift_score,
            status=status,
            threshold_warning=self.warning_threshold,
            threshold_critical=self.critical_threshold,
            reference_mean=float(ref_mean),
            current_mean=float(cur_mean),
            reference_std=float(np.std(ref_scores)),
            current_std=float(np.std(cur_scores)),
            details={
                "ks_statistic": ks_stat,
                "p_value": p_value,
                "sentiment_shift": mean_shift,
                "ref_positive_rate": np.mean([s["positive"] > 0.5 for s in ref_sentiments]),
                "cur_positive_rate": np.mean([s["positive"] > 0.5 for s in cur_sentiments]),
                "n_reference": len(reference),
                "n_current": len(current),
            },
        )

    def _analyze_format(self, text: str) -> dict[str, Any]:
        """Analyze response format characteristics."""
        is_json = False
        try:
            import json
            json.loads(text.strip())
            is_json = True
        except (json.JSONDecodeError, ValueError):
            pass

        return {
            "is_json": is_json,
            "has_markdown": bool(re.search(r"[#*_`]", text)),
            "has_code_block": "```" in text,
            "has_list": bool(re.search(r"^\s*[-*\d]+[.\)]\s", text, re.MULTILINE)),
            "has_headers": bool(re.search(r"^#+\s", text, re.MULTILINE)),
            "has_links": bool(re.search(r"\[.*?\]\(.*?\)", text)),
        }

    def _analyze_style(self, text: str) -> dict[str, float]:
        """Analyze writing style characteristics."""
        # Tokenize into sentences
        sentences = re.split(r"[.!?]+", text)
        sentences = [s.strip() for s in sentences if s.strip()]

        # Tokenize into words
        words = re.findall(r"\b\w+\b", text.lower())

        if not words:
            return {
                "avg_sentence_length": 0.0,
                "vocabulary_richness": 0.0,
                "avg_word_length": 0.0,
            }

        # Calculate metrics
        avg_sentence_length = len(words) / max(len(sentences), 1)
        vocabulary_richness = len(set(words)) / len(words)
        avg_word_length = np.mean([len(w) for w in words])

        return {
            "avg_sentence_length": float(avg_sentence_length),
            "vocabulary_richness": float(vocabulary_richness),
            "avg_word_length": float(avg_word_length),
        }

    def _analyze_sentiment(self, text: str) -> dict[str, float]:
        """Analyze sentiment of text.

        Uses a simple lexicon-based approach. For production,
        consider using specialized models.
        """
        # Simple positive/negative word lists
        positive_words = {
            "good", "great", "excellent", "amazing", "wonderful", "fantastic",
            "helpful", "happy", "love", "best", "thank", "perfect", "awesome",
            "glad", "pleased", "excited", "beautiful", "enjoy", "success",
        }
        negative_words = {
            "bad", "terrible", "awful", "horrible", "poor", "wrong", "hate",
            "sad", "angry", "fail", "error", "problem", "issue", "sorry",
            "unfortunately", "difficult", "frustrating", "disappointing",
        }

        words = re.findall(r"\b\w+\b", text.lower())

        if not words:
            return {"positive": 0.5, "negative": 0.0, "compound": 0.0}

        pos_count = sum(1 for w in words if w in positive_words)
        neg_count = sum(1 for w in words if w in negative_words)

        total = len(words)
        positive = pos_count / total if total > 0 else 0
        negative = neg_count / total if total > 0 else 0

        # Compound score: -1 (most negative) to 1 (most positive)
        compound = (positive - negative) / max(positive + negative, 0.001)

        return {
            "positive": positive,
            "negative": negative,
            "compound": float(np.clip(compound, -1, 1)),
        }

    def _determine_status(self, drift_score: float) -> DriftStatus:
        """Determine drift status from score."""
        if drift_score >= self.critical_threshold:
            return DriftStatus.CRITICAL
        if drift_score >= self.warning_threshold:
            return DriftStatus.WARNING
        return DriftStatus.NO_DRIFT
