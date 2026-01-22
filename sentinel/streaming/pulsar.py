"""Apache Pulsar streaming backend.

This module provides Pulsar integration for real-time streaming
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


class PulsarConfig(StreamingConfig):
    """Extended configuration for Pulsar."""

    # Pulsar-specific settings
    service_url: str = "pulsar://localhost:6650"
    admin_url: str = "http://localhost:8080"

    # Authentication
    authentication_token: str | None = None
    tls_trust_certs_file: str | None = None
    tls_allow_insecure: bool = False

    # Producer settings
    producer_send_timeout_ms: int = 30000
    producer_max_pending_messages: int = 1000
    producer_batching_enabled: bool = True
    producer_batching_max_publish_delay_ms: int = 10

    # Consumer settings
    consumer_subscription_name: str = "sentinel-subscription"
    consumer_subscription_type: str = "Shared"  # Exclusive, Shared, Failover, Key_Shared
    consumer_receiver_queue_size: int = 1000
    consumer_ack_timeout_ms: int = 60000

    # Schema
    use_schema_registry: bool = False
    schema_registry_url: str | None = None


class PulsarBackend(StreamingBackend):
    """Apache Pulsar streaming backend.

    Uses pulsar-client for async Pulsar operations.

    Example:
        ```python
        config = PulsarConfig(
            service_url="pulsar://localhost:6650",
            consumer_subscription_name="sentinel-sub",
        )

        async with PulsarBackend(config) as backend:
            # Produce messages
            await backend.produce(Message(
                topic="persistent://public/default/predictions",
                key="model-1",
                value={"features": {...}, "prediction": 0.8},
            ))

            # Consume messages
            async for message in backend.stream(["predictions"]):
                process(message)
        ```
    """

    def __init__(self, config: PulsarConfig) -> None:
        """Initialize Pulsar backend.

        Args:
            config: Pulsar configuration.
        """
        super().__init__(config)
        self._pulsar_config = config
        self._client: Any = None
        self._producers: dict[str, Any] = {}
        self._serializer = get_serializer(config.serialization_format)

    async def connect(self) -> None:
        """Connect to Pulsar cluster."""
        try:
            import pulsar

            # Build client configuration
            client_config: dict[str, Any] = {
                "service_url": self._pulsar_config.service_url,
            }

            # Authentication
            if self._pulsar_config.authentication_token:
                client_config["authentication"] = pulsar.AuthenticationToken(
                    self._pulsar_config.authentication_token
                )

            # TLS configuration
            if self._pulsar_config.tls_trust_certs_file:
                client_config["tls_trust_certs_file_path"] = (
                    self._pulsar_config.tls_trust_certs_file
                )
                client_config["tls_allow_insecure_connection"] = (
                    self._pulsar_config.tls_allow_insecure
                )

            self._client = pulsar.Client(**client_config)

            logger.info(f"Connected to Pulsar: {self._pulsar_config.service_url}")

        except ImportError:
            raise ImportError(
                "pulsar-client is required for Pulsar backend. "
                "Install with: pip install pulsar-client"
            )
        except Exception as e:
            logger.error(f"Failed to connect to Pulsar: {e}")
            raise

    async def disconnect(self) -> None:
        """Disconnect from Pulsar cluster."""
        # Close all producers
        for producer in self._producers.values():
            producer.close()
        self._producers.clear()

        # Close consumer
        if self._consumer:
            self._consumer.close()

        # Close client
        if self._client:
            self._client.close()

        logger.info("Disconnected from Pulsar")

    def _get_producer(self, topic: str) -> Any:
        """Get or create producer for topic."""
        if topic not in self._producers:
            import pulsar

            producer_config: dict[str, Any] = {
                "send_timeout_millis": self._pulsar_config.producer_send_timeout_ms,
                "max_pending_messages": self._pulsar_config.producer_max_pending_messages,
                "batching_enabled": self._pulsar_config.producer_batching_enabled,
                "batching_max_publish_delay_ms": (
                    self._pulsar_config.producer_batching_max_publish_delay_ms
                ),
                "compression_type": pulsar.CompressionType.SNAPPY,
            }

            self._producers[topic] = self._client.create_producer(
                topic,
                **producer_config,
            )

        return self._producers[topic]

    def _get_consumer(self, topics: list[str]) -> Any:
        """Create consumer for topics."""
        import pulsar

        subscription_type_map = {
            "Exclusive": pulsar.ConsumerType.Exclusive,
            "Shared": pulsar.ConsumerType.Shared,
            "Failover": pulsar.ConsumerType.Failover,
            "Key_Shared": pulsar.ConsumerType.KeyShared,
        }

        consumer_config: dict[str, Any] = {
            "consumer_type": subscription_type_map.get(
                self._pulsar_config.consumer_subscription_type,
                pulsar.ConsumerType.Shared,
            ),
            "receiver_queue_size": self._pulsar_config.consumer_receiver_queue_size,
            "unacked_messages_timeout_ms": self._pulsar_config.consumer_ack_timeout_ms,
        }

        return self._client.subscribe(
            topics,
            self._pulsar_config.consumer_subscription_name,
            **consumer_config,
        )

    async def create_topic(
        self,
        topic: str,
        num_partitions: int | None = None,
        replication_factor: int | None = None,
        config: dict[str, str] | None = None,
    ) -> None:
        """Create a Pulsar topic."""
        import aiohttp

        num_partitions = num_partitions or self._pulsar_config.default_num_partitions

        # Use admin API to create partitioned topic
        admin_url = self._pulsar_config.admin_url
        # Parse topic name
        parts = topic.replace("persistent://", "").replace("non-persistent://", "")
        tenant, namespace, topic_name = parts.split("/")

        url = f"{admin_url}/admin/v2/persistent/{tenant}/{namespace}/{topic_name}/partitions"

        async with aiohttp.ClientSession() as session:
            async with session.put(url, json=num_partitions) as resp:
                if resp.status not in (204, 409):  # 409 = already exists
                    text = await resp.text()
                    raise Exception(f"Failed to create topic: {text}")

        logger.info(f"Created topic: {topic} with {num_partitions} partitions")

    async def delete_topic(self, topic: str) -> None:
        """Delete a Pulsar topic."""
        import aiohttp

        admin_url = self._pulsar_config.admin_url
        parts = topic.replace("persistent://", "").replace("non-persistent://", "")
        tenant, namespace, topic_name = parts.split("/")

        url = f"{admin_url}/admin/v2/persistent/{tenant}/{namespace}/{topic_name}"

        async with aiohttp.ClientSession() as session:
            async with session.delete(url) as resp:
                if resp.status != 204:
                    text = await resp.text()
                    raise Exception(f"Failed to delete topic: {text}")

        logger.info(f"Deleted topic: {topic}")

    async def topic_exists(self, topic: str) -> bool:
        """Check if topic exists."""
        import aiohttp

        admin_url = self._pulsar_config.admin_url
        parts = topic.replace("persistent://", "").replace("non-persistent://", "")
        tenant, namespace, topic_name = parts.split("/")

        url = f"{admin_url}/admin/v2/persistent/{tenant}/{namespace}/{topic_name}/stats"

        async with aiohttp.ClientSession() as session:
            async with session.get(url) as resp:
                return resp.status == 200

    async def produce(self, message: Message) -> None:
        """Produce a single message to Pulsar."""
        producer = self._get_producer(message.topic)
        value = self._serializer.serialize(message.value)

        # Build properties from headers
        properties = {k: v for k, v in message.headers.items()}

        # Send asynchronously
        await asyncio.get_event_loop().run_in_executor(
            None,
            lambda: producer.send(
                value,
                partition_key=message.key,
                properties=properties,
                event_timestamp=int(message.timestamp.timestamp() * 1000)
                if message.timestamp
                else None,
            ),
        )

    async def produce_batch(self, batch: MessageBatch) -> None:
        """Produce a batch of messages to Pulsar."""
        if not batch.messages:
            return

        # Pulsar handles batching internally when batching_enabled=True
        # So we just send all messages
        for message in batch.messages:
            await self.produce(message)

    def subscribe(self, topics: list[str]) -> None:
        """Subscribe to topics."""
        self._consumer = self._get_consumer(topics)

    async def poll(self, timeout_ms: int = 1000) -> list[Message]:
        """Poll for messages from Pulsar."""
        messages = []

        if not self._consumer:
            return messages

        try:
            # Receive message with timeout
            msg = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self._consumer.receive(timeout_millis=timeout_ms),
            )

            if msg:
                messages.append(Message(
                    topic=msg.topic_name(),
                    key=msg.partition_key(),
                    value=self._serializer.deserialize(msg.data()),
                    headers=msg.properties(),
                    timestamp=datetime.fromtimestamp(msg.event_timestamp() / 1000)
                    if msg.event_timestamp()
                    else None,
                ))

                # Acknowledge message
                self._consumer.acknowledge(msg)

        except Exception as e:
            if "timeout" not in str(e).lower():
                logger.error(f"Error receiving message: {e}")

        return messages

    async def commit(self) -> None:
        """Commit is handled by acknowledgment in Pulsar."""
        pass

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

        except asyncio.CancelledError:
            pass

    async def get_topic_stats(self, topic: str) -> dict[str, Any]:
        """Get statistics for a topic."""
        import aiohttp

        admin_url = self._pulsar_config.admin_url
        parts = topic.replace("persistent://", "").replace("non-persistent://", "")
        tenant, namespace, topic_name = parts.split("/")

        url = f"{admin_url}/admin/v2/persistent/{tenant}/{namespace}/{topic_name}/stats"

        async with aiohttp.ClientSession() as session:
            async with session.get(url) as resp:
                if resp.status == 200:
                    return await resp.json()
                return {}

    async def get_subscription_stats(
        self, topic: str, subscription: str
    ) -> dict[str, Any]:
        """Get statistics for a subscription."""
        stats = await self.get_topic_stats(topic)
        return stats.get("subscriptions", {}).get(subscription, {})


class PulsarFunctionDeployer:
    """Deploy Pulsar Functions for stream processing."""

    def __init__(self, admin_url: str, auth_token: str | None = None) -> None:
        """Initialize function deployer.

        Args:
            admin_url: Pulsar admin URL.
            auth_token: Optional authentication token.
        """
        self.admin_url = admin_url
        self.auth_token = auth_token

    async def deploy_function(
        self,
        tenant: str,
        namespace: str,
        name: str,
        py_file: str,
        class_name: str,
        inputs: list[str],
        output: str,
        config: dict[str, Any] | None = None,
    ) -> None:
        """Deploy a Pulsar Function.

        Args:
            tenant: Tenant name.
            namespace: Namespace name.
            name: Function name.
            py_file: Path to Python file.
            class_name: Python class name.
            inputs: Input topics.
            output: Output topic.
            config: Additional function configuration.
        """
        import aiohttp

        url = f"{self.admin_url}/admin/v3/functions/{tenant}/{namespace}/{name}"

        function_config = {
            "py": py_file,
            "className": class_name,
            "inputs": inputs,
            "output": output,
            **(config or {}),
        }

        headers = {}
        if self.auth_token:
            headers["Authorization"] = f"Bearer {self.auth_token}"

        async with aiohttp.ClientSession() as session:
            async with session.post(url, json=function_config, headers=headers) as resp:
                if resp.status not in (200, 204):
                    text = await resp.text()
                    raise Exception(f"Failed to deploy function: {text}")

        logger.info(f"Deployed Pulsar Function: {tenant}/{namespace}/{name}")

    async def delete_function(
        self, tenant: str, namespace: str, name: str
    ) -> None:
        """Delete a Pulsar Function."""
        import aiohttp

        url = f"{self.admin_url}/admin/v3/functions/{tenant}/{namespace}/{name}"

        headers = {}
        if self.auth_token:
            headers["Authorization"] = f"Bearer {self.auth_token}"

        async with aiohttp.ClientSession() as session:
            async with session.delete(url, headers=headers) as resp:
                if resp.status != 204:
                    text = await resp.text()
                    raise Exception(f"Failed to delete function: {text}")

        logger.info(f"Deleted Pulsar Function: {tenant}/{namespace}/{name}")
