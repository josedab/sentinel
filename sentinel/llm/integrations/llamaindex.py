"""LlamaIndex integration for automatic LLM monitoring."""

import logging
import time
from datetime import datetime
from typing import Any
from uuid import uuid4

from sentinel.llm.models import LLMPrediction, LLMQualityMetrics
from sentinel.llm.types import LLMProvider

logger = logging.getLogger(__name__)


class SentinelLlamaIndexCallback:
    """LlamaIndex callback handler for Sentinel monitoring.

    This callback automatically captures LLM interactions when using
    LlamaIndex and logs them to Sentinel for monitoring.

    Example:
        ```python
        from llama_index.core import Settings
        from sentinel.llm.integrations import create_llamaindex_callback

        callback = create_llamaindex_callback(
            client=sentinel_client,
            model_id="my-rag-model",
        )

        Settings.callback_manager.add_handler(callback)
        ```
    """

    def __init__(
        self,
        client: Any,
        model_id: str,
        track_embeddings: bool = True,
        track_quality: bool = True,
        track_retrieval: bool = True,
        embedding_provider: Any = None,
    ) -> None:
        """Initialize LlamaIndex callback.

        Args:
            client: Sentinel SDK client.
            model_id: Sentinel model ID.
            track_embeddings: Whether to compute embeddings.
            track_quality: Whether to compute quality metrics.
            track_retrieval: Whether to track retrieval events.
            embedding_provider: Optional embedding provider.
        """
        self.client = client
        self.model_id = model_id
        self.track_embeddings = track_embeddings
        self.track_quality = track_quality
        self.track_retrieval = track_retrieval
        self.embedding_provider = embedding_provider

        # Active events tracking
        self._events: dict[str, dict[str, Any]] = {}
        self._query_context: dict[str, dict[str, Any]] = {}

    def on_event_start(
        self,
        event_type: str,
        payload: dict[str, Any] | None = None,
        event_id: str | None = None,
        parent_id: str | None = None,
        **kwargs: Any,
    ) -> str:
        """Called when an event starts."""
        event_id = event_id or str(uuid4())

        self._events[event_id] = {
            "event_type": event_type,
            "start_time": time.time(),
            "payload": payload or {},
            "parent_id": parent_id,
        }

        # Track query context for retrieval
        if event_type == "query" and payload:
            query_str = payload.get("query_str", "")
            self._query_context[event_id] = {
                "query": query_str,
                "retrieved_nodes": [],
            }

        return event_id

    def on_event_end(
        self,
        event_type: str,
        payload: dict[str, Any] | None = None,
        event_id: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Called when an event ends."""
        if event_id is None or event_id not in self._events:
            return

        event_data = self._events.pop(event_id)
        end_time = time.time()
        latency_ms = (end_time - event_data["start_time"]) * 1000

        payload = payload or {}

        # Handle different event types
        if event_type == "llm":
            self._handle_llm_event(event_data, payload, latency_ms, event_id)
        elif event_type == "retrieve":
            self._handle_retrieve_event(event_data, payload, event_id)

        # Clean up query context
        if event_id in self._query_context:
            del self._query_context[event_id]

    def _handle_llm_event(
        self,
        event_data: dict[str, Any],
        payload: dict[str, Any],
        latency_ms: float,
        event_id: str,
    ) -> None:
        """Handle LLM completion event."""
        # Extract prompt and response
        messages = payload.get("messages", [])
        response = payload.get("response", "")

        # Build prompt from messages
        prompt_parts = []
        system_prompt = None

        for msg in messages:
            role = getattr(msg, "role", "user")
            content = getattr(msg, "content", str(msg))

            if role == "system":
                system_prompt = content
            else:
                prompt_parts.append(content)

        prompt = "\n".join(prompt_parts)

        # Extract response text
        if hasattr(response, "message"):
            response_text = getattr(response.message, "content", str(response))
        else:
            response_text = str(response)

        # Get model info
        serialized = payload.get("serialized", {})
        model_name = serialized.get("model", "unknown")

        # Token usage
        additional_kwargs = getattr(response, "raw", {})
        token_usage = additional_kwargs.get("usage", {})

        # Build and log prediction
        prediction = self._build_prediction(
            prompt=prompt,
            response=response_text,
            system_prompt=system_prompt,
            model_name=model_name,
            latency_ms=latency_ms,
            token_usage=token_usage,
            event_id=event_id,
            parent_id=event_data.get("parent_id"),
        )

        try:
            self._log_prediction(prediction)
        except Exception as e:
            logger.error(f"Failed to log LlamaIndex prediction: {e}")

    def _handle_retrieve_event(
        self,
        event_data: dict[str, Any],
        payload: dict[str, Any],
        event_id: str,
    ) -> None:
        """Handle retrieval event."""
        if not self.track_retrieval:
            return

        nodes = payload.get("nodes", [])
        parent_id = event_data.get("parent_id")

        # Store retrieved nodes for the parent query
        if parent_id and parent_id in self._query_context:
            self._query_context[parent_id]["retrieved_nodes"] = [
                {
                    "node_id": getattr(n, "node_id", str(i)),
                    "score": getattr(n, "score", 0.0),
                    "text_preview": getattr(n, "text", "")[:200],
                }
                for i, n in enumerate(nodes)
            ]

    def _build_prediction(
        self,
        prompt: str,
        response: str,
        system_prompt: str | None,
        model_name: str,
        latency_ms: float,
        token_usage: dict[str, Any],
        event_id: str,
        parent_id: str | None,
    ) -> LLMPrediction:
        """Build LLMPrediction from event data."""
        import re

        # Extract tokens
        prompt_tokens = token_usage.get("prompt_tokens", 0)
        completion_tokens = token_usage.get("completion_tokens", 0)

        # Quality metrics
        quality_metrics = None
        if self.track_quality:
            words = re.findall(r"\b\w+\b", response)
            sentences = re.split(r"[.!?]+", response)

            quality_metrics = LLMQualityMetrics(
                response_length=len(response),
                word_count=len(words),
                sentence_count=len([s for s in sentences if s.strip()]),
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=prompt_tokens + completion_tokens,
                latency_ms=latency_ms,
            )

        # Embeddings
        prompt_embedding = None
        response_embedding = None
        embedding_model = None

        if self.track_embeddings and self.embedding_provider:
            try:
                prompt_embedding = self.embedding_provider.embed_sync(prompt)
                response_embedding = self.embedding_provider.embed_sync(response)
                embedding_model = self.embedding_provider.name
            except Exception as e:
                logger.warning(f"Failed to compute embeddings: {e}")

        # Get retrieval context if available
        retrieval_context = None
        if parent_id and parent_id in self._query_context:
            retrieval_context = self._query_context[parent_id].get("retrieved_nodes")

        return LLMPrediction(
            model_id=self.model_id,
            llm_provider=self._infer_provider(model_name),
            llm_model_name=model_name,
            prompt=prompt,
            system_prompt=system_prompt,
            response=response,
            prompt_embedding=list(prompt_embedding) if prompt_embedding is not None else None,
            response_embedding=list(response_embedding) if response_embedding is not None else None,
            embedding_model=embedding_model,
            quality_metrics=quality_metrics,
            trace_id=event_id,
            parent_span_id=parent_id,
            metadata={
                "source": "llamaindex",
                "retrieved_nodes": retrieval_context,
            },
        )

    def _infer_provider(self, model_name: str) -> LLMProvider:
        """Infer LLM provider from model name."""
        model_lower = model_name.lower()

        if "gpt" in model_lower:
            return LLMProvider.OPENAI
        if "claude" in model_lower:
            return LLMProvider.ANTHROPIC
        if "gemini" in model_lower:
            return LLMProvider.GOOGLE
        if "mistral" in model_lower:
            return LLMProvider.MISTRAL
        if "llama" in model_lower:
            return LLMProvider.META

        return LLMProvider.CUSTOM

    def _log_prediction(self, prediction: LLMPrediction) -> None:
        """Log prediction to Sentinel."""
        pred_dict = {
            "model_id": prediction.model_id,
            "features": {
                "prompt": prediction.prompt,
                "system_prompt": prediction.system_prompt,
                "llm_provider": prediction.llm_provider.value,
                "llm_model_name": prediction.llm_model_name,
            },
            "prediction": prediction.response,
            "timestamp": prediction.timestamp.isoformat(),
            "metadata": {
                **prediction.metadata,
                "prompt_embedding": prediction.prompt_embedding,
                "response_embedding": prediction.response_embedding,
                "embedding_model": prediction.embedding_model,
                "quality_metrics": prediction.quality_metrics.model_dump() if prediction.quality_metrics else None,
                "trace_id": prediction.trace_id,
                "parent_span_id": prediction.parent_span_id,
            },
        }

        self.client.log_prediction(**pred_dict)


def create_llamaindex_callback(
    client: Any,
    model_id: str,
    **kwargs: Any,
) -> Any:
    """Create a LlamaIndex-compatible callback handler.

    Args:
        client: Sentinel SDK client.
        model_id: Model ID to log predictions to.
        **kwargs: Additional arguments.

    Returns:
        Callback handler compatible with LlamaIndex.
    """
    try:
        from llama_index.core.callbacks import CallbackManager
        from llama_index.core.callbacks.base_handler import BaseCallbackHandler

        class LlamaIndexCallbackHandler(BaseCallbackHandler, SentinelLlamaIndexCallback):
            """Combined LlamaIndex callback handler."""

            def __init__(self, client: Any, model_id: str, **kw: Any) -> None:
                BaseCallbackHandler.__init__(self, event_starts_to_ignore=[], event_ends_to_ignore=[])
                SentinelLlamaIndexCallback.__init__(self, client, model_id, **kw)

            def start_trace(self, trace_id: str | None = None) -> None:
                """Start a trace."""
                pass

            def end_trace(
                self,
                trace_id: str | None = None,
                trace_map: dict[str, list[str]] | None = None,
            ) -> None:
                """End a trace."""
                pass

        return LlamaIndexCallbackHandler(client, model_id, **kwargs)

    except ImportError:
        logger.warning(
            "llama-index not installed, returning basic callback. "
            "Install with: pip install llama-index"
        )
        return SentinelLlamaIndexCallback(client, model_id, **kwargs)
