# Streaming Reference

This reference document provides detailed information about Sentinel's streaming capabilities.

## Core Components

### SerializationFormat Enum

```python
from sentinel.streaming.base import SerializationFormat

class SerializationFormat(str, Enum):
    JSON = "json"        # JSON serialization (default)
    AVRO = "avro"        # Apache Avro
    PROTOBUF = "protobuf" # Protocol Buffers
    MSGPACK = "msgpack"   # MessagePack
```

### StreamingConfig Class

```python
from sentinel.streaming.base import StreamingConfig

@dataclass
class StreamingConfig:
    # Connection settings
    bootstrap_servers: list[str] = ["localhost:9092"]
    client_id: str = "sentinel"

    # Authentication
    security_protocol: str = "PLAINTEXT"  # PLAINTEXT, SSL, SASL_PLAINTEXT, SASL_SSL
    sasl_mechanism: str | None = None     # PLAIN, SCRAM-SHA-256, SCRAM-SHA-512
    sasl_username: str | None = None
    sasl_password: str | None = None
    ssl_certfile: str | None = None
    ssl_keyfile: str | None = None
    ssl_cafile: str | None = None

    # Producer settings
    producer_batch_size: int = 16384
    producer_linger_ms: int = 5
    producer_compression: str = "snappy"
    producer_acks: str = "all"
    producer_retries: int = 3

    # Consumer settings
    consumer_group_id: str = "sentinel-consumers"
    consumer_auto_offset_reset: str = "latest"
    consumer_enable_auto_commit: bool = True
    consumer_max_poll_records: int = 500
    consumer_session_timeout_ms: int = 30000

    # Serialization
    serialization_format: SerializationFormat = SerializationFormat.JSON

    # Topic configuration
    default_num_partitions: int = 6
    default_replication_factor: int = 3
```

### Message Class

```python
from sentinel.streaming.base import Message

@dataclass
class Message:
    topic: str                              # Target topic
    key: str | None = None                  # Message key (for partitioning)
    value: Any = None                       # Message payload
    headers: dict[str, str] = {}            # Message headers
    timestamp: datetime | None = None        # Message timestamp
    partition: int | None = None            # Target partition (optional)
    offset: int | None = None               # Offset (set by consumer)

    def to_dict(self) -> dict[str, Any]
```

### MessageBatch Class

```python
from sentinel.streaming.base import MessageBatch

@dataclass
class MessageBatch:
    messages: list[Message] = []
    topic: str | None = None

    def add(self, message: Message) -> None
    def __len__(self) -> int
    def __iter__(self) -> Iterator[Message]
```

## StreamingBackend Abstract Class

```python
from sentinel.streaming.base import StreamingBackend

class StreamingBackend(ABC):
    """Abstract base for streaming backends."""

    def __init__(self, config: StreamingConfig) -> None

    # Connection management
    @abstractmethod
    async def connect(self) -> None
    @abstractmethod
    async def disconnect(self) -> None

    # Topic management
    @abstractmethod
    async def create_topic(
        self,
        topic: str,
        num_partitions: int | None = None,
        replication_factor: int | None = None,
        config: dict[str, str] | None = None,
    ) -> None

    @abstractmethod
    async def delete_topic(self, topic: str) -> None

    @abstractmethod
    async def topic_exists(self, topic: str) -> bool

    # Producing
    @abstractmethod
    async def produce(self, message: Message) -> None

    @abstractmethod
    async def produce_batch(self, batch: MessageBatch) -> None

    # Consuming
    @abstractmethod
    async def consume(
        self,
        topics: list[str],
        handler: Callable[[Message], Any],
        batch_size: int = 1,
    ) -> None

    @abstractmethod
    def subscribe(self, topics: list[str]) -> None

    @abstractmethod
    async def poll(self, timeout_ms: int = 1000) -> list[Message]

    @abstractmethod
    async def commit(self) -> None

    # High-level streaming
    async def stream(self, topics: list[str]) -> AsyncIterator[Message]
    def stop(self) -> None

    # Context manager
    async def __aenter__(self) -> StreamingBackend
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None
```

## KafkaBackend

```python
from sentinel.streaming.kafka import KafkaBackend

class KafkaBackend(StreamingBackend):
    """Apache Kafka streaming backend using aiokafka."""

    async def get_topic_metadata(self, topic: str) -> dict[str, Any]
    async def get_consumer_lag(self, topics: list[str]) -> dict[str, int]
```

### KafkaTransactionalProducer

```python
from sentinel.streaming.kafka import KafkaTransactionalProducer

class KafkaTransactionalProducer:
    """Kafka producer with exactly-once semantics."""

    def __init__(
        self,
        config: StreamingConfig,
        transactional_id: str,
    ) -> None

    async def connect(self) -> None
    async def disconnect(self) -> None
    async def send_batch_transactional(self, batch: MessageBatch) -> None

    # Context manager support
    async def __aenter__(self) -> KafkaTransactionalProducer
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None
```

## Pipeline Components

### PipelineConfig Class

```python
from sentinel.streaming.pipeline import PipelineConfig

@dataclass
class PipelineConfig:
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
```

### StreamingPipeline Class

```python
from sentinel.streaming.pipeline import StreamingPipeline

class StreamingPipeline:
    """Main streaming pipeline for Sentinel."""

    def __init__(
        self,
        backend: StreamingBackend,
        config: PipelineConfig,
        sentinel_client: Any | None = None,
    ) -> None

    async def start(self) -> None
    async def stop(self) -> None

    def add_handler(
        self,
        event_type: str,  # "prediction", "drift", "alert"
        handler: Callable[[Any], Any],
    ) -> None

    async def publish_prediction(self, prediction: Prediction) -> None
    async def publish_drift_event(self, report: DriftReport) -> None
    async def publish_alert(self, alert: Alert) -> None
```

### PredictionConsumer Class

```python
from sentinel.streaming.pipeline import PredictionConsumer

class PredictionConsumer:
    """High-throughput prediction consumer with batching."""

    def __init__(
        self,
        backend: StreamingBackend,
        topic: str,
        handler: Callable[[list[Prediction]], Any],
        batch_size: int = 100,
        batch_timeout_ms: int = 1000,
        concurrency: int = 4,
    ) -> None

    async def start(self) -> None
    async def stop(self) -> None
```

### DriftEventProducer Class

```python
from sentinel.streaming.pipeline import DriftEventProducer

class DriftEventProducer:
    """Buffered producer for drift events."""

    def __init__(
        self,
        backend: StreamingBackend,
        topic: str,
        buffer_size: int = 100,
        flush_interval_ms: int = 1000,
    ) -> None

    async def start(self) -> None
    async def stop(self) -> None
    async def publish(self, report: DriftReport) -> None
    async def flush(self) -> None
```

### AlertProducer Class

```python
from sentinel.streaming.pipeline import AlertProducer

class AlertProducer:
    """Immediate-delivery producer for alerts."""

    def __init__(
        self,
        backend: StreamingBackend,
        topic: str,
    ) -> None

    async def publish(self, alert: Alert) -> None
```

## Serializer Interface

```python
from sentinel.streaming.base import Serializer

class Serializer(ABC):
    @abstractmethod
    def serialize(self, data: Any) -> bytes

    @abstractmethod
    def deserialize(self, data: bytes) -> Any
```

### Built-in Serializers

```python
from sentinel.streaming.base import JSONSerializer, MsgPackSerializer

class JSONSerializer(Serializer):
    """JSON serialization with UTF-8 encoding."""
    pass

class MsgPackSerializer(Serializer):
    """MessagePack binary serialization."""
    pass
```

### Get Serializer Helper

```python
from sentinel.streaming.base import get_serializer

serializer = get_serializer(SerializationFormat.JSON)
```

## Message Format Specifications

### Prediction Message

```json
{
  "model_id": "string",
  "features": {"feature_name": "value"},
  "prediction": "any",
  "prediction_proba": [0.2, 0.8],
  "timestamp": "2024-01-15T10:30:00Z",
  "metadata": {}
}
```

### Drift Event Message

```json
{
  "model_id": "string",
  "timestamp": "2024-01-15T10:30:00Z",
  "overall_status": "critical|warning|ok",
  "overall_score": 0.45,
  "feature_reports": [
    {
      "feature_name": "age",
      "drift_score": 0.32,
      "drift_detected": true,
      "method": "ks_test"
    }
  ]
}
```

### Alert Message

```json
{
  "alert_id": "uuid",
  "model_id": "string",
  "severity": "critical|warning|info",
  "title": "string",
  "message": "string",
  "timestamp": "2024-01-15T10:30:00Z",
  "metadata": {},
  "acknowledged": false
}
```

## See Also

- [Kafka Streaming Guide](../guides/streaming-kafka.md)
- [Alerting Setup](../guides/alerting-setup.md)
- [Production Deployment](../guides/production-deployment.md)
