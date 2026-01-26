---
sidebar_position: 10
title: Kafka Streaming Integration
description: Stream predictions and drift events through Apache Kafka.
---

# Kafka Streaming Integration

Sentinel provides native Apache Kafka integration for real-time streaming of predictions, drift events, and alerts.

## Installation

```bash
pip install sentinel-ml[kafka]
# or
pip install sentinel-ml aiokafka
```

## Quick Start

```python
from sentinel.streaming.kafka import KafkaBackend
from sentinel.streaming.base import StreamingConfig, Message

# Configure Kafka connection
config = StreamingConfig(
    bootstrap_servers=["localhost:9092"],
    client_id="sentinel-producer",
    consumer_group_id="sentinel-consumers",
)

# Use as context manager
async with KafkaBackend(config) as backend:
    # Produce a prediction
    await backend.produce(Message(
        topic="sentinel.predictions",
        key="model-123",
        value={
            "model_id": "model-123",
            "features": {"age": 35, "income": 65000},
            "prediction": 1,
        },
    ))
```

## Configuration

### StreamingConfig Options

```python
from sentinel.streaming.base import StreamingConfig, SerializationFormat

config = StreamingConfig(
    # Connection
    bootstrap_servers=["kafka1:9092", "kafka2:9092"],
    client_id="sentinel",

    # Authentication
    security_protocol="SASL_SSL",
    sasl_mechanism="PLAIN",
    sasl_username="user",
    sasl_password="password",
    ssl_certfile="/path/to/cert.pem",
    ssl_keyfile="/path/to/key.pem",
    ssl_cafile="/path/to/ca.pem",

    # Producer settings
    producer_batch_size=16384,
    producer_linger_ms=5,
    producer_compression="snappy",  # none, gzip, snappy, lz4, zstd
    producer_acks="all",
    producer_retries=3,

    # Consumer settings
    consumer_group_id="sentinel-consumers",
    consumer_auto_offset_reset="latest",  # earliest, latest
    consumer_enable_auto_commit=True,
    consumer_max_poll_records=500,
    consumer_session_timeout_ms=30000,

    # Serialization
    serialization_format=SerializationFormat.JSON,

    # Topic defaults
    default_num_partitions=6,
    default_replication_factor=3,
)
```

## KafkaBackend

The `KafkaBackend` class provides the core Kafka functionality.

### Producing Messages

```python
from sentinel.streaming.kafka import KafkaBackend
from sentinel.streaming.base import Message, MessageBatch

async with KafkaBackend(config) as backend:
    # Single message
    await backend.produce(Message(
        topic="sentinel.predictions",
        key="model-123",
        value={"features": {...}, "prediction": 0.8},
        headers={"source": "api"},
    ))

    # Batch of messages
    batch = MessageBatch()
    for prediction in predictions:
        batch.add(Message(
            topic="sentinel.predictions",
            key=prediction["model_id"],
            value=prediction,
        ))

    await backend.produce_batch(batch)
```

### Consuming Messages

```python
# Stream processing
async with KafkaBackend(config) as backend:
    async for message in backend.stream(["sentinel.predictions"]):
        print(f"Received: {message.value}")
        # Process message...

# Handler-based consumption
async def handle_prediction(message: Message):
    print(f"Processing: {message.key}")
    # Your logic here

async with KafkaBackend(config) as backend:
    await backend.consume(
        topics=["sentinel.predictions"],
        handler=handle_prediction,
    )
```

### Topic Management

```python
async with KafkaBackend(config) as backend:
    # Create topic
    await backend.create_topic(
        topic="sentinel.predictions",
        num_partitions=6,
        replication_factor=3,
        config={"retention.ms": "604800000"},  # 7 days
    )

    # Check if topic exists
    exists = await backend.topic_exists("sentinel.predictions")

    # Delete topic
    await backend.delete_topic("sentinel.old-topic")

    # Get topic metadata
    metadata = await backend.get_topic_metadata("sentinel.predictions")

    # Get consumer lag
    lag = await backend.get_consumer_lag(["sentinel.predictions"])
```

## StreamingPipeline

The `StreamingPipeline` provides a high-level interface for common Sentinel operations.

```python
from sentinel.streaming.kafka import KafkaBackend
from sentinel.streaming.pipeline import StreamingPipeline, PipelineConfig

# Configure pipeline
pipeline_config = PipelineConfig(
    predictions_topic="sentinel.predictions",
    drift_events_topic="sentinel.drift-events",
    alerts_topic="sentinel.alerts",
    dead_letter_topic="sentinel.dlq",
    batch_size=100,
    batch_timeout_ms=1000,
    max_concurrent_handlers=10,
)

# Create pipeline
backend = KafkaBackend(config)
pipeline = StreamingPipeline(backend, pipeline_config, sentinel_client=client)

# Add custom handlers
def process_prediction(prediction):
    print(f"Processing: {prediction.model_id}")

pipeline.add_handler("prediction", process_prediction)

# Start pipeline
await pipeline.start()

# Publish events
await pipeline.publish_prediction(prediction)
await pipeline.publish_drift_event(drift_report)
await pipeline.publish_alert(alert)

# Stop pipeline
await pipeline.stop()
```

## Specialized Producers and Consumers

### PredictionConsumer

High-throughput consumer optimized for prediction processing:

```python
from sentinel.streaming.pipeline import PredictionConsumer

async def process_batch(predictions: list[Prediction]):
    print(f"Processing batch of {len(predictions)} predictions")
    # Batch processing logic

consumer = PredictionConsumer(
    backend=backend,
    topic="sentinel.predictions",
    handler=process_batch,
    batch_size=100,
    batch_timeout_ms=1000,
    concurrency=4,
)

await consumer.start()
```

### DriftEventProducer

Buffered producer for drift events:

```python
from sentinel.streaming.pipeline import DriftEventProducer

producer = DriftEventProducer(
    backend=backend,
    topic="sentinel.drift-events",
    buffer_size=100,
    flush_interval_ms=1000,
)

await producer.start()

# Publish drift reports (buffered)
await producer.publish(drift_report)

# Manual flush
await producer.flush()

await producer.stop()
```

### AlertProducer

Immediate delivery for alerts:

```python
from sentinel.streaming.pipeline import AlertProducer

alert_producer = AlertProducer(
    backend=backend,
    topic="sentinel.alerts",
)

# Alerts are sent immediately (no buffering)
await alert_producer.publish(alert)
```

## Transactional Producer

For exactly-once semantics:

```python
from sentinel.streaming.kafka import KafkaTransactionalProducer

async with KafkaTransactionalProducer(config, transactional_id="sentinel-tx") as producer:
    # All messages in batch sent atomically
    await producer.send_batch_transactional(batch)
```

## Serialization Formats

```python
from sentinel.streaming.base import SerializationFormat

# JSON (default)
config = StreamingConfig(
    serialization_format=SerializationFormat.JSON,
)

# MessagePack (more efficient)
config = StreamingConfig(
    serialization_format=SerializationFormat.MSGPACK,
)

# Custom serializer
from sentinel.streaming.base import Serializer

class AvroSerializer(Serializer):
    def serialize(self, data: Any) -> bytes:
        # Avro serialization
        pass

    def deserialize(self, data: bytes) -> Any:
        # Avro deserialization
        pass
```

## Complete Example

```python
"""Complete Kafka streaming example."""

import asyncio
from sentinel.sdk import SentinelClient
from sentinel.streaming.kafka import KafkaBackend
from sentinel.streaming.base import StreamingConfig, Message
from sentinel.streaming.pipeline import StreamingPipeline, PipelineConfig

async def main():
    # Setup Sentinel client
    sentinel = SentinelClient("http://localhost:8000")

    # Configure Kafka
    kafka_config = StreamingConfig(
        bootstrap_servers=["localhost:9092"],
        consumer_group_id="sentinel-demo",
    )

    pipeline_config = PipelineConfig(
        predictions_topic="sentinel.predictions",
        drift_events_topic="sentinel.drift-events",
        alerts_topic="sentinel.alerts",
    )

    # Create pipeline
    backend = KafkaBackend(kafka_config)
    pipeline = StreamingPipeline(backend, pipeline_config, sentinel_client=sentinel)

    # Add drift event handler
    async def on_drift(report):
        if report.overall_status == "critical":
            print(f"CRITICAL drift detected for {report.model_id}")

    pipeline.add_handler("drift", on_drift)

    # Start pipeline
    await pipeline.start()

    try:
        # Simulate production predictions
        for i in range(100):
            await pipeline.publish_prediction({
                "model_id": "fraud-detector",
                "features": {"amount": 100 + i, "hour": 14},
                "prediction": i % 2,
            })
            await asyncio.sleep(0.1)

    finally:
        await pipeline.stop()

if __name__ == "__main__":
    asyncio.run(main())
```

## Environment Variables

```bash
# Connection
SENTINEL_KAFKA_BOOTSTRAP_SERVERS=kafka1:9092,kafka2:9092
SENTINEL_KAFKA_CLIENT_ID=sentinel

# Authentication
SENTINEL_KAFKA_SECURITY_PROTOCOL=SASL_SSL
SENTINEL_KAFKA_SASL_MECHANISM=PLAIN
SENTINEL_KAFKA_SASL_USERNAME=user
SENTINEL_KAFKA_SASL_PASSWORD=password

# Topics
SENTINEL_KAFKA_PREDICTIONS_TOPIC=sentinel.predictions
SENTINEL_KAFKA_DRIFT_TOPIC=sentinel.drift-events
SENTINEL_KAFKA_ALERTS_TOPIC=sentinel.alerts
```

## Best Practices

### Topic Design

- Use separate topics for predictions, drift events, and alerts
- Partition by `model_id` for ordered processing per model
- Set appropriate retention based on your needs

### Performance

- Use batching for high-throughput prediction logging
- Enable compression (snappy or lz4) for bandwidth reduction
- Tune `linger_ms` and `batch_size` for latency vs throughput

### Reliability

- Use `acks=all` for critical data
- Enable idempotent producer for exactly-once semantics
- Implement dead letter queues for failed messages

### Monitoring

```python
# Get consumer lag
lag = await backend.get_consumer_lag(["sentinel.predictions"])
for partition, offset_lag in lag.items():
    print(f"{partition}: {offset_lag} messages behind")
```

## Related Documentation

- [Production Deployment](/docs/guides/production-deployment) - Deployment best practices
- [Alerting Setup](/docs/guides/alerting-setup) - Alert configuration
- [Architecture Overview](/docs/core-concepts/architecture-overview) - System design
