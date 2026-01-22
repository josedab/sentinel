"""Base classes for streaming backends.

This module provides abstract base classes and common types
for streaming integrations.
"""

import asyncio
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, AsyncIterator, Callable

logger = logging.getLogger(__name__)


class SerializationFormat(str, Enum):
    """Message serialization formats."""

    JSON = "json"
    AVRO = "avro"
    PROTOBUF = "protobuf"
    MSGPACK = "msgpack"


@dataclass
class StreamingConfig:
    """Configuration for streaming backend."""

    # Connection settings
    bootstrap_servers: list[str] = field(default_factory=lambda: ["localhost:9092"])
    client_id: str = "sentinel"

    # Authentication
    security_protocol: str = "PLAINTEXT"
    sasl_mechanism: str | None = None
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


@dataclass
class Message:
    """A single message for streaming."""

    topic: str
    key: str | None = None
    value: Any = None
    headers: dict[str, str] = field(default_factory=dict)
    timestamp: datetime | None = None
    partition: int | None = None
    offset: int | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert message to dictionary."""
        return {
            "topic": self.topic,
            "key": self.key,
            "value": self.value,
            "headers": self.headers,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "partition": self.partition,
            "offset": self.offset,
        }


@dataclass
class MessageBatch:
    """A batch of messages for efficient processing."""

    messages: list[Message] = field(default_factory=list)
    topic: str | None = None

    def add(self, message: Message) -> None:
        """Add message to batch."""
        self.messages.append(message)
        if self.topic is None:
            self.topic = message.topic

    def __len__(self) -> int:
        return len(self.messages)

    def __iter__(self) -> Any:
        return iter(self.messages)


class StreamingBackend(ABC):
    """Abstract base class for streaming backends."""

    def __init__(self, config: StreamingConfig) -> None:
        """Initialize backend with configuration.

        Args:
            config: Streaming configuration.
        """
        self.config = config
        self._producer: Any = None
        self._consumer: Any = None
        self._running = False

    @abstractmethod
    async def connect(self) -> None:
        """Establish connection to the streaming platform."""
        pass

    @abstractmethod
    async def disconnect(self) -> None:
        """Close connection to the streaming platform."""
        pass

    @abstractmethod
    async def create_topic(
        self,
        topic: str,
        num_partitions: int | None = None,
        replication_factor: int | None = None,
        config: dict[str, str] | None = None,
    ) -> None:
        """Create a topic.

        Args:
            topic: Topic name.
            num_partitions: Number of partitions.
            replication_factor: Replication factor.
            config: Additional topic configuration.
        """
        pass

    @abstractmethod
    async def delete_topic(self, topic: str) -> None:
        """Delete a topic.

        Args:
            topic: Topic name.
        """
        pass

    @abstractmethod
    async def topic_exists(self, topic: str) -> bool:
        """Check if topic exists.

        Args:
            topic: Topic name.

        Returns:
            True if topic exists.
        """
        pass

    @abstractmethod
    async def produce(self, message: Message) -> None:
        """Produce a single message.

        Args:
            message: Message to produce.
        """
        pass

    @abstractmethod
    async def produce_batch(self, batch: MessageBatch) -> None:
        """Produce a batch of messages.

        Args:
            batch: Batch of messages to produce.
        """
        pass

    @abstractmethod
    async def consume(
        self,
        topics: list[str],
        handler: Callable[[Message], Any],
        batch_size: int = 1,
    ) -> None:
        """Start consuming messages from topics.

        Args:
            topics: List of topics to consume from.
            handler: Async function to handle each message.
            batch_size: Number of messages to process in each batch.
        """
        pass

    @abstractmethod
    def subscribe(self, topics: list[str]) -> None:
        """Subscribe to topics.

        Args:
            topics: List of topics to subscribe to.
        """
        pass

    @abstractmethod
    async def poll(self, timeout_ms: int = 1000) -> list[Message]:
        """Poll for messages.

        Args:
            timeout_ms: Maximum time to wait for messages.

        Returns:
            List of received messages.
        """
        pass

    @abstractmethod
    async def commit(self) -> None:
        """Commit consumed offsets."""
        pass

    async def stream(self, topics: list[str]) -> AsyncIterator[Message]:
        """Stream messages as an async iterator.

        Args:
            topics: List of topics to consume from.

        Yields:
            Messages as they arrive.
        """
        self.subscribe(topics)
        self._running = True

        try:
            while self._running:
                messages = await self.poll()
                for message in messages:
                    yield message
        finally:
            await self.commit()

    def stop(self) -> None:
        """Stop streaming."""
        self._running = False

    async def __aenter__(self) -> "StreamingBackend":
        await self.connect()
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        await self.disconnect()


class Serializer(ABC):
    """Abstract serializer for messages."""

    @abstractmethod
    def serialize(self, data: Any) -> bytes:
        """Serialize data to bytes."""
        pass

    @abstractmethod
    def deserialize(self, data: bytes) -> Any:
        """Deserialize bytes to data."""
        pass


class JSONSerializer(Serializer):
    """JSON serializer implementation."""

    def serialize(self, data: Any) -> bytes:
        """Serialize data to JSON bytes."""
        import json
        return json.dumps(data, default=str).encode("utf-8")

    def deserialize(self, data: bytes) -> Any:
        """Deserialize JSON bytes to data."""
        import json
        return json.loads(data.decode("utf-8"))


class MsgPackSerializer(Serializer):
    """MessagePack serializer implementation."""

    def serialize(self, data: Any) -> bytes:
        """Serialize data to msgpack bytes."""
        import msgpack
        return msgpack.packb(data, default=str)

    def deserialize(self, data: bytes) -> Any:
        """Deserialize msgpack bytes to data."""
        import msgpack
        return msgpack.unpackb(data, raw=False)


def get_serializer(format: SerializationFormat) -> Serializer:
    """Get serializer for format.

    Args:
        format: Serialization format.

    Returns:
        Serializer instance.
    """
    if format == SerializationFormat.JSON:
        return JSONSerializer()
    elif format == SerializationFormat.MSGPACK:
        return MsgPackSerializer()
    else:
        raise ValueError(f"Unsupported serialization format: {format}")
