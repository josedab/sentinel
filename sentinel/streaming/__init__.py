"""Real-time streaming pipeline for Sentinel.

This module provides integrations with message streaming platforms:
- Apache Kafka
- Apache Pulsar
- Generic async message queue interface

Features:
- Prediction streaming for high-throughput logging
- Real-time drift event publishing
- Alert streaming to external systems
- Backpressure handling and batching
"""

from sentinel.streaming.base import (
    StreamingBackend,
    StreamingConfig,
    Message,
    MessageBatch,
)
from sentinel.streaming.kafka import KafkaBackend
from sentinel.streaming.pulsar import PulsarBackend
from sentinel.streaming.pipeline import (
    StreamingPipeline,
    PredictionConsumer,
    DriftEventProducer,
    AlertProducer,
)

__all__ = [
    # Base classes
    "StreamingBackend",
    "StreamingConfig",
    "Message",
    "MessageBatch",
    # Backends
    "KafkaBackend",
    "PulsarBackend",
    # Pipeline components
    "StreamingPipeline",
    "PredictionConsumer",
    "DriftEventProducer",
    "AlertProducer",
]
