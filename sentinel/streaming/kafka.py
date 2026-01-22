"""Apache Kafka streaming backend.

This module provides Kafka integration for real-time streaming
of predictions, drift events, and alerts.
"""

import asyncio
import logging
from datetime import datetime
from typing import Any, Callable

from sentinel.streaming.base import (
    Message,
    MessageBatch,
    SerializationFormat,
    StreamingBackend,
    StreamingConfig,
    get_serializer,
)

logger = logging.getLogger(__name__)


class KafkaBackend(StreamingBackend):
    """Apache Kafka streaming backend.

    Uses aiokafka for async Kafka operations.

    Example:
        ```python
        config = StreamingConfig(
            bootstrap_servers=["localhost:9092"],
            consumer_group_id="sentinel-consumers",
        )

        async with KafkaBackend(config) as backend:
            # Produce messages
            await backend.produce(Message(
                topic="predictions",
                key="model-1",
                value={"features": {...}, "prediction": 0.8},
            ))

            # Consume messages
            async for message in backend.stream(["predictions"]):
                process(message)
        ```
    """

    def __init__(self, config: StreamingConfig) -> None:
        """Initialize Kafka backend.

        Args:
            config: Streaming configuration.
        """
        super().__init__(config)
        self._serializer = get_serializer(config.serialization_format)
        self._admin_client: Any = None

    async def connect(self) -> None:
        """Connect to Kafka cluster."""
        try:
            from aiokafka import AIOKafkaProducer, AIOKafkaConsumer
            from aiokafka.admin import AIOKafkaAdminClient

            # Build connection kwargs
            common_kwargs = self._build_common_kwargs()

            # Create producer
            self._producer = AIOKafkaProducer(
                **common_kwargs,
                compression_type=self.config.producer_compression,
                acks=self.config.producer_acks,
                max_batch_size=self.config.producer_batch_size,
                linger_ms=self.config.producer_linger_ms,
            )
            await self._producer.start()

            # Create consumer
            self._consumer = AIOKafkaConsumer(
                **common_kwargs,
                group_id=self.config.consumer_group_id,
                auto_offset_reset=self.config.consumer_auto_offset_reset,
                enable_auto_commit=self.config.consumer_enable_auto_commit,
                max_poll_records=self.config.consumer_max_poll_records,
                session_timeout_ms=self.config.consumer_session_timeout_ms,
            )
            await self._consumer.start()

            # Create admin client
            self._admin_client = AIOKafkaAdminClient(
                **common_kwargs,
            )
            await self._admin_client.start()

            logger.info(f"Connected to Kafka: {self.config.bootstrap_servers}")

        except ImportError:
            raise ImportError(
                "aiokafka is required for Kafka backend. "
                "Install with: pip install aiokafka"
            )
        except Exception as e:
            logger.error(f"Failed to connect to Kafka: {e}")
            raise

    async def disconnect(self) -> None:
        """Disconnect from Kafka cluster."""
        if self._producer:
            await self._producer.stop()
        if self._consumer:
            await self._consumer.stop()
        if self._admin_client:
            await self._admin_client.close()

        logger.info("Disconnected from Kafka")

    def _build_common_kwargs(self) -> dict[str, Any]:
        """Build common connection kwargs."""
        kwargs: dict[str, Any] = {
            "bootstrap_servers": ",".join(self.config.bootstrap_servers),
            "client_id": self.config.client_id,
            "security_protocol": self.config.security_protocol,
        }

        # SASL authentication
        if self.config.sasl_mechanism:
            kwargs["sasl_mechanism"] = self.config.sasl_mechanism
            kwargs["sasl_plain_username"] = self.config.sasl_username
            kwargs["sasl_plain_password"] = self.config.sasl_password

        # SSL configuration
        if self.config.ssl_certfile:
            kwargs["ssl_context"] = self._build_ssl_context()

        return kwargs

    def _build_ssl_context(self) -> Any:
        """Build SSL context for secure connections."""
        import ssl

        context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)

        if self.config.ssl_cafile:
            context.load_verify_locations(self.config.ssl_cafile)
        if self.config.ssl_certfile and self.config.ssl_keyfile:
            context.load_cert_chain(
                self.config.ssl_certfile,
                self.config.ssl_keyfile,
            )

        return context

    async def create_topic(
        self,
        topic: str,
        num_partitions: int | None = None,
        replication_factor: int | None = None,
        config: dict[str, str] | None = None,
    ) -> None:
        """Create a Kafka topic."""
        from aiokafka.admin import NewTopic

        num_partitions = num_partitions or self.config.default_num_partitions
        replication_factor = replication_factor or self.config.default_replication_factor

        new_topic = NewTopic(
            name=topic,
            num_partitions=num_partitions,
            replication_factor=replication_factor,
            topic_configs=config or {},
        )

        try:
            await self._admin_client.create_topics([new_topic])
            logger.info(f"Created topic: {topic}")
        except Exception as e:
            if "TopicAlreadyExistsError" in str(type(e).__name__):
                logger.debug(f"Topic already exists: {topic}")
            else:
                raise

    async def delete_topic(self, topic: str) -> None:
        """Delete a Kafka topic."""
        await self._admin_client.delete_topics([topic])
        logger.info(f"Deleted topic: {topic}")

    async def topic_exists(self, topic: str) -> bool:
        """Check if topic exists."""
        topics = await self._admin_client.list_topics()
        return topic in topics

    async def produce(self, message: Message) -> None:
        """Produce a single message to Kafka."""
        key = message.key.encode("utf-8") if message.key else None
        value = self._serializer.serialize(message.value)
        headers = [(k, v.encode("utf-8")) for k, v in message.headers.items()]

        await self._producer.send_and_wait(
            topic=message.topic,
            key=key,
            value=value,
            headers=headers,
            partition=message.partition,
            timestamp_ms=int(message.timestamp.timestamp() * 1000) if message.timestamp else None,
        )

    async def produce_batch(self, batch: MessageBatch) -> None:
        """Produce a batch of messages to Kafka."""
        if not batch.messages:
            return

        # Send all messages without waiting
        futures = []
        for message in batch.messages:
            key = message.key.encode("utf-8") if message.key else None
            value = self._serializer.serialize(message.value)
            headers = [(k, v.encode("utf-8")) for k, v in message.headers.items()]

            future = await self._producer.send(
                topic=message.topic,
                key=key,
                value=value,
                headers=headers,
                partition=message.partition,
            )
            futures.append(future)

        # Wait for all to complete
        await asyncio.gather(*futures)

    def subscribe(self, topics: list[str]) -> None:
        """Subscribe consumer to topics."""
        self._consumer.subscribe(topics)

    async def poll(self, timeout_ms: int = 1000) -> list[Message]:
        """Poll for messages from Kafka."""
        messages = []

        data = await self._consumer.getmany(timeout_ms=timeout_ms)
        for tp, records in data.items():
            for record in records:
                messages.append(Message(
                    topic=record.topic,
                    key=record.key.decode("utf-8") if record.key else None,
                    value=self._serializer.deserialize(record.value),
                    headers={k: v.decode("utf-8") for k, v in record.headers},
                    timestamp=datetime.fromtimestamp(record.timestamp / 1000),
                    partition=record.partition,
                    offset=record.offset,
                ))

        return messages

    async def commit(self) -> None:
        """Commit consumed offsets."""
        await self._consumer.commit()

    async def consume(
        self,
        topics: list[str],
        handler: Callable[[Message], Any],
        batch_size: int = 1,
    ) -> None:
        """Consume messages with handler function."""
        self.subscribe(topics)
        self._running = True

        try:
            while self._running:
                messages = await self.poll()

                for message in messages:
                    try:
                        result = handler(message)
                        if asyncio.iscoroutine(result):
                            await result
                    except Exception as e:
                        logger.error(f"Error handling message: {e}")

                if messages and not self.config.consumer_enable_auto_commit:
                    await self.commit()

        except asyncio.CancelledError:
            pass
        finally:
            if not self.config.consumer_enable_auto_commit:
                await self.commit()

    async def get_topic_metadata(self, topic: str) -> dict[str, Any]:
        """Get metadata for a topic."""
        metadata = await self._admin_client.describe_topics([topic])
        return metadata.get(topic, {})

    async def get_consumer_lag(self, topics: list[str]) -> dict[str, int]:
        """Get consumer lag for topics."""
        lag = {}

        for topic in topics:
            partitions = await self._consumer.partitions_for_topic(topic)
            if partitions:
                for partition in partitions:
                    tp = (topic, partition)
                    end_offset = await self._consumer.end_offsets([tp])
                    position = await self._consumer.position(tp)
                    lag[f"{topic}-{partition}"] = end_offset[tp] - position

        return lag


class KafkaTransactionalProducer:
    """Kafka producer with transactional support.

    Provides exactly-once semantics for producing messages.
    """

    def __init__(self, config: StreamingConfig, transactional_id: str) -> None:
        """Initialize transactional producer.

        Args:
            config: Streaming configuration.
            transactional_id: Unique transactional ID.
        """
        self.config = config
        self.transactional_id = transactional_id
        self._producer: Any = None
        self._serializer = get_serializer(config.serialization_format)

    async def connect(self) -> None:
        """Connect and initialize transactions."""
        from aiokafka import AIOKafkaProducer

        self._producer = AIOKafkaProducer(
            bootstrap_servers=",".join(self.config.bootstrap_servers),
            client_id=self.config.client_id,
            transactional_id=self.transactional_id,
            acks="all",
            enable_idempotence=True,
        )

        await self._producer.start()

    async def disconnect(self) -> None:
        """Close producer connection."""
        if self._producer:
            await self._producer.stop()

    async def send_batch_transactional(self, batch: MessageBatch) -> None:
        """Send a batch of messages transactionally."""
        async with self._producer.transaction():
            for message in batch.messages:
                key = message.key.encode("utf-8") if message.key else None
                value = self._serializer.serialize(message.value)

                await self._producer.send(
                    topic=message.topic,
                    key=key,
                    value=value,
                )

    async def __aenter__(self) -> "KafkaTransactionalProducer":
        await self.connect()
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        await self.disconnect()
