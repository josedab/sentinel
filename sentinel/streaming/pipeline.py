"""Streaming pipeline components for Sentinel.

This module provides high-level pipeline components for:
- Consuming predictions from streams
- Publishing drift events
- Streaming alerts to external systems
"""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable

from sentinel.core.models import DriftReport, Prediction, Alert
from sentinel.streaming.base import (
    Message,
    MessageBatch,
    StreamingBackend,
    StreamingConfig,
)

logger = logging.getLogger(__name__)


@dataclass
class PipelineConfig:
    """Configuration for streaming pipeline."""

    # Topic names
    predictions_topic: str = "sentinel.predictions"
    drift_events_topic: str = "sentinel.drift-events"
    alerts_topic: str = "sentinel.alerts"

    # Processing configuration
    batch_size: int = 100
    batch_timeout_ms: int = 1000
    max_concurrent_handlers: int = 10

    # Error handling
    max_retries: int = 3
    retry_delay_ms: int = 1000
    dead_letter_topic: str | None = "sentinel.dlq"


class StreamingPipeline:
    """Main streaming pipeline for Sentinel.

    Coordinates streaming of predictions, drift events, and alerts
    through the configured backend.

    Example:
        ```python
        backend = KafkaBackend(config)
        pipeline = StreamingPipeline(backend, pipeline_config)

        await pipeline.start()

        # Pipeline will now process predictions and publish drift events
        ```
    """

    def __init__(
        self,
        backend: StreamingBackend,
        config: PipelineConfig,
        sentinel_client: Any | None = None,
    ) -> None:
        """Initialize streaming pipeline.

        Args:
            backend: Streaming backend (Kafka/Pulsar).
            config: Pipeline configuration.
            sentinel_client: Optional Sentinel API client.
        """
        self.backend = backend
        self.config = config
        self.sentinel = sentinel_client

        self._running = False
        self._tasks: list[asyncio.Task[Any]] = []
        self._handlers: dict[str, list[Callable[[Any], Any]]] = {}

    async def start(self) -> None:
        """Start the streaming pipeline."""
        await self.backend.connect()

        # Ensure topics exist
        await self._ensure_topics()

        self._running = True

        # Start consumer task
        self._tasks.append(
            asyncio.create_task(self._consume_predictions())
        )

        logger.info("Streaming pipeline started")

    async def stop(self) -> None:
        """Stop the streaming pipeline."""
        self._running = False
        self.backend.stop()

        # Cancel all tasks
        for task in self._tasks:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass

        await self.backend.disconnect()
        logger.info("Streaming pipeline stopped")

    async def _ensure_topics(self) -> None:
        """Ensure all required topics exist."""
        topics = [
            self.config.predictions_topic,
            self.config.drift_events_topic,
            self.config.alerts_topic,
        ]

        if self.config.dead_letter_topic:
            topics.append(self.config.dead_letter_topic)

        for topic in topics:
            if not await self.backend.topic_exists(topic):
                await self.backend.create_topic(topic)

    def add_handler(self, event_type: str, handler: Callable[[Any], Any]) -> None:
        """Add event handler.

        Args:
            event_type: Type of event (prediction, drift, alert).
            handler: Async handler function.
        """
        if event_type not in self._handlers:
            self._handlers[event_type] = []
        self._handlers[event_type].append(handler)

    async def _consume_predictions(self) -> None:
        """Consume and process predictions from stream."""
        async for message in self.backend.stream([self.config.predictions_topic]):
            if not self._running:
                break

            try:
                prediction = self._parse_prediction(message)

                # Call handlers
                for handler in self._handlers.get("prediction", []):
                    try:
                        result = handler(prediction)
                        if asyncio.iscoroutine(result):
                            await result
                    except Exception as e:
                        logger.error(f"Handler error: {e}")

                # Store prediction if client available
                if self.sentinel:
                    await self.sentinel.log_prediction(prediction)

            except Exception as e:
                logger.error(f"Error processing prediction: {e}")
                await self._handle_error(message, e)

    def _parse_prediction(self, message: Message) -> Prediction:
        """Parse message into Prediction object."""
        data = message.value

        return Prediction(
            model_id=data.get("model_id", message.key or ""),
            features=data.get("features", {}),
            prediction=data.get("prediction"),
            timestamp=datetime.fromisoformat(data["timestamp"])
            if data.get("timestamp")
            else datetime.utcnow(),
            metadata=data.get("metadata", {}),
        )

    async def _handle_error(self, message: Message, error: Exception) -> None:
        """Handle processing error."""
        if self.config.dead_letter_topic:
            dlq_message = Message(
                topic=self.config.dead_letter_topic,
                key=message.key,
                value={
                    "original_topic": message.topic,
                    "original_value": message.value,
                    "error": str(error),
                    "timestamp": datetime.utcnow().isoformat(),
                },
            )
            await self.backend.produce(dlq_message)

    async def publish_prediction(self, prediction: Prediction) -> None:
        """Publish prediction to stream.

        Args:
            prediction: Prediction to publish.
        """
        message = Message(
            topic=self.config.predictions_topic,
            key=prediction.model_id,
            value={
                "model_id": prediction.model_id,
                "features": prediction.features,
                "prediction": prediction.prediction,
                "timestamp": prediction.timestamp.isoformat(),
                "metadata": prediction.metadata,
            },
        )
        await self.backend.produce(message)

    async def publish_drift_event(self, report: DriftReport) -> None:
        """Publish drift event to stream.

        Args:
            report: Drift report to publish.
        """
        message = Message(
            topic=self.config.drift_events_topic,
            key=report.model_id,
            value={
                "model_id": report.model_id,
                "timestamp": report.timestamp.isoformat(),
                "overall_status": report.overall_status,
                "overall_score": report.overall_score,
                "feature_reports": [
                    {
                        "feature_name": fr.feature_name,
                        "drift_score": fr.drift_score,
                        "drift_detected": fr.drift_detected,
                        "method": fr.method,
                    }
                    for fr in report.feature_reports
                ],
            },
            headers={
                "status": report.overall_status,
            },
        )
        await self.backend.produce(message)

    async def publish_alert(self, alert: Alert) -> None:
        """Publish alert to stream.

        Args:
            alert: Alert to publish.
        """
        message = Message(
            topic=self.config.alerts_topic,
            key=alert.model_id,
            value={
                "alert_id": alert.alert_id,
                "model_id": alert.model_id,
                "severity": alert.severity,
                "title": alert.title,
                "message": alert.message,
                "timestamp": alert.timestamp.isoformat(),
                "metadata": alert.metadata,
            },
            headers={
                "severity": alert.severity,
            },
        )
        await self.backend.produce(message)


class PredictionConsumer:
    """High-throughput prediction consumer.

    Optimized for consuming large volumes of predictions
    with batching and parallel processing.
    """

    def __init__(
        self,
        backend: StreamingBackend,
        topic: str,
        handler: Callable[[list[Prediction]], Any],
        batch_size: int = 100,
        batch_timeout_ms: int = 1000,
        concurrency: int = 4,
    ) -> None:
        """Initialize prediction consumer.

        Args:
            backend: Streaming backend.
            topic: Topic to consume from.
            handler: Batch handler function.
            batch_size: Maximum batch size.
            batch_timeout_ms: Maximum time to wait for batch.
            concurrency: Number of concurrent handlers.
        """
        self.backend = backend
        self.topic = topic
        self.handler = handler
        self.batch_size = batch_size
        self.batch_timeout_ms = batch_timeout_ms
        self.concurrency = concurrency

        self._running = False
        self._batch: list[Prediction] = []
        self._batch_start: float = 0
        self._semaphore = asyncio.Semaphore(concurrency)

    async def start(self) -> None:
        """Start consuming predictions."""
        self._running = True
        self.backend.subscribe([self.topic])

        while self._running:
            messages = await self.backend.poll(timeout_ms=100)

            for message in messages:
                try:
                    prediction = self._parse_message(message)
                    self._batch.append(prediction)

                    if len(self._batch) == 1:
                        self._batch_start = asyncio.get_event_loop().time()

                except Exception as e:
                    logger.error(f"Error parsing prediction: {e}")

            # Check if batch should be processed
            if self._should_flush_batch():
                await self._flush_batch()

        # Final flush
        if self._batch:
            await self._flush_batch()

    async def stop(self) -> None:
        """Stop consuming."""
        self._running = False

    def _should_flush_batch(self) -> bool:
        """Check if batch should be flushed."""
        if not self._batch:
            return False

        if len(self._batch) >= self.batch_size:
            return True

        elapsed_ms = (asyncio.get_event_loop().time() - self._batch_start) * 1000
        return elapsed_ms >= self.batch_timeout_ms

    async def _flush_batch(self) -> None:
        """Flush current batch to handler."""
        if not self._batch:
            return

        batch = self._batch.copy()
        self._batch.clear()

        async with self._semaphore:
            try:
                result = self.handler(batch)
                if asyncio.iscoroutine(result):
                    await result
            except Exception as e:
                logger.error(f"Error processing batch: {e}")

    def _parse_message(self, message: Message) -> Prediction:
        """Parse message to Prediction."""
        data = message.value

        return Prediction(
            model_id=data.get("model_id", ""),
            features=data.get("features", {}),
            prediction=data.get("prediction"),
            timestamp=datetime.fromisoformat(data["timestamp"])
            if data.get("timestamp")
            else datetime.utcnow(),
            metadata=data.get("metadata", {}),
        )


class DriftEventProducer:
    """Producer for drift events with buffering."""

    def __init__(
        self,
        backend: StreamingBackend,
        topic: str,
        buffer_size: int = 100,
        flush_interval_ms: int = 1000,
    ) -> None:
        """Initialize drift event producer.

        Args:
            backend: Streaming backend.
            topic: Topic to produce to.
            buffer_size: Maximum buffer size.
            flush_interval_ms: Interval for automatic flush.
        """
        self.backend = backend
        self.topic = topic
        self.buffer_size = buffer_size
        self.flush_interval_ms = flush_interval_ms

        self._buffer: MessageBatch = MessageBatch()
        self._lock = asyncio.Lock()
        self._flush_task: asyncio.Task[Any] | None = None

    async def start(self) -> None:
        """Start producer with automatic flushing."""
        self._flush_task = asyncio.create_task(self._flush_loop())

    async def stop(self) -> None:
        """Stop producer and flush remaining events."""
        if self._flush_task:
            self._flush_task.cancel()
            try:
                await self._flush_task
            except asyncio.CancelledError:
                pass

        await self.flush()

    async def _flush_loop(self) -> None:
        """Periodic flush loop."""
        while True:
            await asyncio.sleep(self.flush_interval_ms / 1000)
            await self.flush()

    async def publish(self, report: DriftReport) -> None:
        """Publish drift report to buffer.

        Args:
            report: Drift report to publish.
        """
        message = Message(
            topic=self.topic,
            key=report.model_id,
            value={
                "model_id": report.model_id,
                "timestamp": report.timestamp.isoformat(),
                "overall_status": report.overall_status,
                "overall_score": report.overall_score,
                "feature_reports": [
                    fr.model_dump() for fr in report.feature_reports
                ],
            },
        )

        async with self._lock:
            self._buffer.add(message)

            if len(self._buffer) >= self.buffer_size:
                await self._flush_internal()

    async def flush(self) -> None:
        """Flush buffer to backend."""
        async with self._lock:
            await self._flush_internal()

    async def _flush_internal(self) -> None:
        """Internal flush without lock."""
        if not self._buffer.messages:
            return

        batch = self._buffer
        self._buffer = MessageBatch()

        try:
            await self.backend.produce_batch(batch)
            logger.debug(f"Flushed {len(batch)} drift events")
        except Exception as e:
            logger.error(f"Error flushing drift events: {e}")
            # Put back in buffer
            for msg in batch:
                self._buffer.add(msg)


class AlertProducer:
    """Producer for streaming alerts."""

    def __init__(
        self,
        backend: StreamingBackend,
        topic: str,
    ) -> None:
        """Initialize alert producer.

        Args:
            backend: Streaming backend.
            topic: Topic to produce to.
        """
        self.backend = backend
        self.topic = topic

    async def publish(self, alert: Alert) -> None:
        """Publish alert immediately.

        Args:
            alert: Alert to publish.
        """
        message = Message(
            topic=self.topic,
            key=alert.model_id,
            value={
                "alert_id": alert.alert_id,
                "model_id": alert.model_id,
                "severity": alert.severity,
                "title": alert.title,
                "message": alert.message,
                "timestamp": alert.timestamp.isoformat(),
                "metadata": alert.metadata,
                "acknowledged": alert.acknowledged,
            },
            headers={
                "severity": alert.severity,
                "model_id": alert.model_id,
            },
        )

        await self.backend.produce(message)
        logger.info(f"Published alert: {alert.alert_id}")
