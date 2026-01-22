"""Ground truth tracking for model performance evaluation.

This module provides mechanisms for collecting and matching
ground truth data with model predictions.
"""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Callable
from uuid import uuid4

logger = logging.getLogger(__name__)


class MatchStatus(str, Enum):
    """Status of ground truth matching."""

    MATCHED = "matched"
    PENDING = "pending"
    EXPIRED = "expired"
    ORPHANED = "orphaned"


@dataclass
class GroundTruth:
    """Ground truth record.

    Represents the actual outcome for a prediction.

    Attributes:
        ground_truth_id: Unique identifier.
        model_id: Model this ground truth belongs to.
        prediction_id: ID of associated prediction (if matched).
        actual_value: The actual/true outcome.
        timestamp: When the ground truth was observed.
        metadata: Additional metadata.
    """

    ground_truth_id: str
    model_id: str
    actual_value: Any
    timestamp: datetime = field(default_factory=datetime.utcnow)
    prediction_id: str | None = None
    correlation_key: str | None = None  # Key for matching with predictions
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def create(
        cls,
        model_id: str,
        actual_value: Any,
        prediction_id: str | None = None,
        correlation_key: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> "GroundTruth":
        """Create a new ground truth record.

        Args:
            model_id: Model identifier.
            actual_value: Actual outcome value.
            prediction_id: Optional prediction ID for direct matching.
            correlation_key: Key for correlation-based matching.
            metadata: Additional metadata.

        Returns:
            New GroundTruth instance.
        """
        return cls(
            ground_truth_id=str(uuid4()),
            model_id=model_id,
            actual_value=actual_value,
            prediction_id=prediction_id,
            correlation_key=correlation_key,
            metadata=metadata or {},
        )


@dataclass
class MatchResult:
    """Result of matching ground truth with prediction.

    Attributes:
        match_id: Unique identifier for this match.
        prediction_id: ID of matched prediction.
        ground_truth_id: ID of matched ground truth.
        predicted_value: The predicted value.
        actual_value: The actual value.
        is_correct: Whether prediction was correct.
        match_timestamp: When match was made.
        latency_seconds: Time between prediction and ground truth.
    """

    match_id: str
    prediction_id: str
    ground_truth_id: str
    predicted_value: Any
    actual_value: Any
    is_correct: bool
    match_timestamp: datetime = field(default_factory=datetime.utcnow)
    latency_seconds: float = 0.0
    confidence: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class GroundTruthCollector:
    """Collector for ground truth data.

    Handles ingestion of ground truth records from various sources
    with support for batching and async processing.

    Example:
        ```python
        collector = GroundTruthCollector(storage)

        # Log single ground truth
        await collector.log(
            model_id="my-model",
            actual_value=1,
            prediction_id="pred-123",
        )

        # Log batch
        await collector.log_batch([
            GroundTruth.create("model", 1, prediction_id="p1"),
            GroundTruth.create("model", 0, prediction_id="p2"),
        ])
        ```
    """

    def __init__(
        self,
        storage: Any,
        buffer_size: int = 100,
        flush_interval_seconds: int = 5,
    ) -> None:
        """Initialize collector.

        Args:
            storage: Storage backend.
            buffer_size: Buffer size before auto-flush.
            flush_interval_seconds: Interval for periodic flush.
        """
        self.storage = storage
        self.buffer_size = buffer_size
        self.flush_interval_seconds = flush_interval_seconds

        self._buffer: list[GroundTruth] = []
        self._lock = asyncio.Lock()
        self._flush_task: asyncio.Task[Any] | None = None
        self._running = False

    async def start(self) -> None:
        """Start the collector with periodic flushing."""
        self._running = True
        self._flush_task = asyncio.create_task(self._flush_loop())
        logger.info("Ground truth collector started")

    async def stop(self) -> None:
        """Stop the collector and flush remaining data."""
        self._running = False
        if self._flush_task:
            self._flush_task.cancel()
            try:
                await self._flush_task
            except asyncio.CancelledError:
                pass
        await self.flush()
        logger.info("Ground truth collector stopped")

    async def log(
        self,
        model_id: str,
        actual_value: Any,
        prediction_id: str | None = None,
        correlation_key: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> GroundTruth:
        """Log a ground truth record.

        Args:
            model_id: Model identifier.
            actual_value: Actual outcome.
            prediction_id: Optional prediction ID.
            correlation_key: Key for matching.
            metadata: Additional metadata.

        Returns:
            Created ground truth record.
        """
        gt = GroundTruth.create(
            model_id=model_id,
            actual_value=actual_value,
            prediction_id=prediction_id,
            correlation_key=correlation_key,
            metadata=metadata,
        )

        async with self._lock:
            self._buffer.append(gt)
            if len(self._buffer) >= self.buffer_size:
                await self._flush_internal()

        return gt

    async def log_batch(self, ground_truths: list[GroundTruth]) -> None:
        """Log multiple ground truth records.

        Args:
            ground_truths: List of ground truth records.
        """
        async with self._lock:
            self._buffer.extend(ground_truths)
            if len(self._buffer) >= self.buffer_size:
                await self._flush_internal()

    async def flush(self) -> None:
        """Flush buffer to storage."""
        async with self._lock:
            await self._flush_internal()

    async def _flush_internal(self) -> None:
        """Internal flush without lock."""
        if not self._buffer:
            return

        batch = self._buffer.copy()
        self._buffer.clear()

        try:
            await self.storage.save_ground_truths(batch)
            logger.debug(f"Flushed {len(batch)} ground truth records")
        except Exception as e:
            logger.error(f"Error flushing ground truth: {e}")
            # Put back on failure
            self._buffer.extend(batch)

    async def _flush_loop(self) -> None:
        """Periodic flush loop."""
        while self._running:
            await asyncio.sleep(self.flush_interval_seconds)
            await self.flush()


class GroundTruthMatcher:
    """Matches ground truth records with predictions.

    Supports multiple matching strategies:
    - Direct: Match by prediction_id
    - Correlation key: Match by custom correlation key
    - Time window: Match within a time window

    Example:
        ```python
        matcher = GroundTruthMatcher(storage)

        # Process unmatched ground truths
        matches = await matcher.process_pending()

        # Get match statistics
        stats = await matcher.get_statistics("my-model")
        ```
    """

    def __init__(
        self,
        storage: Any,
        match_window_minutes: int = 60,
        expiry_hours: int = 24,
    ) -> None:
        """Initialize matcher.

        Args:
            storage: Storage backend.
            match_window_minutes: Time window for matching.
            expiry_hours: Hours after which unmatched records expire.
        """
        self.storage = storage
        self.match_window_minutes = match_window_minutes
        self.expiry_hours = expiry_hours

    async def match(self, ground_truth: GroundTruth) -> MatchResult | None:
        """Match a single ground truth with a prediction.

        Args:
            ground_truth: Ground truth to match.

        Returns:
            Match result if found, None otherwise.
        """
        # Try direct match first
        if ground_truth.prediction_id:
            prediction = await self.storage.get_prediction(ground_truth.prediction_id)
            if prediction and prediction.model_id == ground_truth.model_id:
                return self._create_match(prediction, ground_truth)

        # Try correlation key match
        if ground_truth.correlation_key:
            prediction = await self.storage.get_prediction_by_correlation_key(
                ground_truth.model_id,
                ground_truth.correlation_key,
            )
            if prediction:
                return self._create_match(prediction, ground_truth)

        # Try time window match
        window_start = ground_truth.timestamp - timedelta(minutes=self.match_window_minutes)
        predictions = await self.storage.get_predictions(
            model_id=ground_truth.model_id,
            start_time=window_start,
            end_time=ground_truth.timestamp,
            unmatched_only=True,
        )

        if predictions:
            # Match with closest prediction
            closest = min(
                predictions,
                key=lambda p: abs((p.timestamp - ground_truth.timestamp).total_seconds()),
            )
            return self._create_match(closest, ground_truth)

        return None

    async def process_pending(
        self,
        model_id: str | None = None,
        limit: int = 1000,
    ) -> list[MatchResult]:
        """Process pending (unmatched) ground truths.

        Args:
            model_id: Optional model filter.
            limit: Maximum records to process.

        Returns:
            List of match results.
        """
        pending = await self.storage.get_unmatched_ground_truths(
            model_id=model_id,
            limit=limit,
        )

        matches = []
        for gt in pending:
            match = await self.match(gt)
            if match:
                await self.storage.save_match(match)
                matches.append(match)

        logger.info(f"Matched {len(matches)} of {len(pending)} ground truths")
        return matches

    async def expire_old_records(self, model_id: str | None = None) -> int:
        """Expire old unmatched records.

        Args:
            model_id: Optional model filter.

        Returns:
            Number of expired records.
        """
        cutoff = datetime.utcnow() - timedelta(hours=self.expiry_hours)
        count = await self.storage.expire_ground_truths(
            model_id=model_id,
            before=cutoff,
        )
        logger.info(f"Expired {count} old ground truth records")
        return count

    async def get_statistics(self, model_id: str) -> dict[str, Any]:
        """Get matching statistics.

        Args:
            model_id: Model identifier.

        Returns:
            Statistics dictionary.
        """
        stats = await self.storage.get_ground_truth_stats(model_id)
        return {
            "model_id": model_id,
            "total_ground_truths": stats.get("total", 0),
            "matched": stats.get("matched", 0),
            "pending": stats.get("pending", 0),
            "expired": stats.get("expired", 0),
            "match_rate": (
                stats.get("matched", 0) / stats.get("total", 1)
                if stats.get("total", 0) > 0
                else 0
            ),
            "avg_match_latency_seconds": stats.get("avg_latency", 0),
        }

    def _create_match(self, prediction: Any, ground_truth: GroundTruth) -> MatchResult:
        """Create a match result.

        Args:
            prediction: Matched prediction.
            ground_truth: Ground truth record.

        Returns:
            Match result.
        """
        latency = (ground_truth.timestamp - prediction.timestamp).total_seconds()
        is_correct = self._check_correctness(prediction.prediction, ground_truth.actual_value)

        return MatchResult(
            match_id=str(uuid4()),
            prediction_id=prediction.prediction_id,
            ground_truth_id=ground_truth.ground_truth_id,
            predicted_value=prediction.prediction,
            actual_value=ground_truth.actual_value,
            is_correct=is_correct,
            latency_seconds=latency,
            confidence=prediction.metadata.get("confidence"),
            metadata={
                "model_id": prediction.model_id,
                "prediction_timestamp": prediction.timestamp.isoformat(),
                "ground_truth_timestamp": ground_truth.timestamp.isoformat(),
            },
        )

    def _check_correctness(self, predicted: Any, actual: Any) -> bool:
        """Check if prediction matches actual.

        Args:
            predicted: Predicted value.
            actual: Actual value.

        Returns:
            True if correct.
        """
        # Handle numeric comparison with tolerance
        if isinstance(predicted, float) and isinstance(actual, float):
            return abs(predicted - actual) < 1e-6

        # Handle classification
        if isinstance(predicted, dict) and "class" in predicted:
            predicted = predicted["class"]

        return predicted == actual
