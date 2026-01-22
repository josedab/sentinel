"""LangChain integration for automatic LLM monitoring."""

import logging
import time
from datetime import datetime
from typing import Any
from uuid import uuid4

from sentinel.llm.models import LLMPrediction, LLMQualityMetrics, SafetyScore
from sentinel.llm.types import LLMProvider, SafetyCategory

logger = logging.getLogger(__name__)


class SentinelLangChainCallback:
    """LangChain callback handler for Sentinel monitoring.

    This callback automatically captures LLM interactions when using
    LangChain and logs them to Sentinel for monitoring.

    Example:
        ```python
        from langchain_openai import ChatOpenAI
        from sentinel.llm.integrations import create_langchain_callback

        callback = create_langchain_callback(
            client=sentinel_client,
            model_id="my-chatbot-model",
        )

        llm = ChatOpenAI(
            model="gpt-4",
            callbacks=[callback],
        )

        response = llm.invoke("Hello, how are you?")
        ```
    """

    def __init__(
        self,
        client: Any,
        model_id: str,
        track_embeddings: bool = True,
        track_quality: bool = True,
        track_safety: bool = True,
        embedding_provider: Any = None,
        safety_detector: Any = None,
    ) -> None:
        """Initialize LangChain callback.

        Args:
            client: Sentinel SDK client (sync or async).
            model_id: Sentinel model ID to log predictions to.
            track_embeddings: Whether to compute and store embeddings.
            track_quality: Whether to compute quality metrics.
            track_safety: Whether to run safety analysis.
            embedding_provider: Optional embedding provider for semantic tracking.
            safety_detector: Optional safety detector for content analysis.
        """
        self.client = client
        self.model_id = model_id
        self.track_embeddings = track_embeddings
        self.track_quality = track_quality
        self.track_safety = track_safety
        self.embedding_provider = embedding_provider
        self.safety_detector = safety_detector

        # Active runs tracking
        self._runs: dict[str, dict[str, Any]] = {}

    def on_llm_start(
        self,
        serialized: dict[str, Any],
        prompts: list[str],
        *,
        run_id: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Called when LLM starts generating."""
        run_id = run_id or str(uuid4())

        self._runs[run_id] = {
            "start_time": time.time(),
            "prompts": prompts,
            "serialized": serialized,
            "model_name": serialized.get("name", "unknown"),
            "kwargs": kwargs,
        }

    def on_llm_end(
        self,
        response: Any,
        *,
        run_id: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Called when LLM finishes generating."""
        if run_id is None or run_id not in self._runs:
            logger.warning(f"Unknown run_id: {run_id}")
            return

        run_data = self._runs.pop(run_id)
        end_time = time.time()
        latency_ms = (end_time - run_data["start_time"]) * 1000

        # Process each generation
        for i, generation_list in enumerate(response.generations):
            for generation in generation_list:
                prompt = run_data["prompts"][i] if i < len(run_data["prompts"]) else ""
                response_text = generation.text

                # Build prediction
                prediction = self._build_prediction(
                    prompt=prompt,
                    response=response_text,
                    model_name=run_data["model_name"],
                    latency_ms=latency_ms,
                    generation_info=generation.generation_info,
                    run_id=run_id,
                )

                # Log to Sentinel
                try:
                    self._log_prediction(prediction)
                except Exception as e:
                    logger.error(f"Failed to log prediction: {e}")

    def on_llm_error(
        self,
        error: Exception,
        *,
        run_id: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Called when LLM encounters an error."""
        if run_id and run_id in self._runs:
            del self._runs[run_id]

        logger.warning(f"LLM error in run {run_id}: {error}")

    def on_chat_model_start(
        self,
        serialized: dict[str, Any],
        messages: list[list[Any]],
        *,
        run_id: str | None = None,
        **kwargs: Any,
    ) -> None:
        """Called when chat model starts."""
        run_id = run_id or str(uuid4())

        # Convert messages to prompts
        prompts = []
        system_prompts = []

        for message_list in messages:
            prompt_parts = []
            for message in message_list:
                content = getattr(message, "content", str(message))
                msg_type = getattr(message, "type", "unknown")

                if msg_type == "system":
                    system_prompts.append(content)
                else:
                    prompt_parts.append(content)

            prompts.append("\n".join(prompt_parts))

        self._runs[run_id] = {
            "start_time": time.time(),
            "prompts": prompts,
            "system_prompts": system_prompts,
            "serialized": serialized,
            "model_name": serialized.get("name", serialized.get("id", ["unknown"])[-1]),
            "kwargs": kwargs,
            "is_chat": True,
        }

    def _build_prediction(
        self,
        prompt: str,
        response: str,
        model_name: str,
        latency_ms: float,
        generation_info: dict[str, Any] | None,
        run_id: str,
    ) -> LLMPrediction:
        """Build LLMPrediction from generation data."""
        # Extract token counts if available
        prompt_tokens = 0
        completion_tokens = 0
        total_tokens = 0

        if generation_info:
            token_usage = generation_info.get("token_usage", {})
            prompt_tokens = token_usage.get("prompt_tokens", 0)
            completion_tokens = token_usage.get("completion_tokens", 0)
            total_tokens = token_usage.get("total_tokens", 0)

        # Compute quality metrics if enabled
        quality_metrics = None
        if self.track_quality:
            quality_metrics = self._compute_quality_metrics(
                response=response,
                latency_ms=latency_ms,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
            )

        # Determine LLM provider from model name
        llm_provider = self._infer_provider(model_name)

        # Get embeddings if enabled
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

        return LLMPrediction(
            model_id=self.model_id,
            llm_provider=llm_provider,
            llm_model_name=model_name,
            prompt=prompt,
            response=response,
            prompt_embedding=list(prompt_embedding) if prompt_embedding is not None else None,
            response_embedding=list(response_embedding) if response_embedding is not None else None,
            embedding_model=embedding_model,
            quality_metrics=quality_metrics,
            finish_reason=generation_info.get("finish_reason") if generation_info else None,
            trace_id=run_id,
            metadata={
                "source": "langchain",
            },
        )

    def _compute_quality_metrics(
        self,
        response: str,
        latency_ms: float,
        prompt_tokens: int,
        completion_tokens: int,
    ) -> LLMQualityMetrics:
        """Compute quality metrics for response."""
        import re

        words = re.findall(r"\b\w+\b", response)
        sentences = re.split(r"[.!?]+", response)
        sentences = [s for s in sentences if s.strip()]

        # Safety scores if enabled
        safety_scores: list[SafetyScore] = []
        if self.track_safety and self.safety_detector:
            import asyncio
            try:
                loop = asyncio.get_event_loop()
                safety_scores = loop.run_until_complete(
                    self.safety_detector.analyze_text(response)
                )
            except Exception as e:
                logger.warning(f"Failed to compute safety scores: {e}")

        return LLMQualityMetrics(
            response_length=len(response),
            word_count=len(words),
            sentence_count=len(sentences),
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=prompt_tokens + completion_tokens,
            latency_ms=latency_ms,
            safety_scores=safety_scores,
        )

    def _infer_provider(self, model_name: str) -> LLMProvider:
        """Infer LLM provider from model name."""
        model_lower = model_name.lower()

        if "gpt" in model_lower or "openai" in model_lower:
            return LLMProvider.OPENAI
        if "claude" in model_lower or "anthropic" in model_lower:
            return LLMProvider.ANTHROPIC
        if "gemini" in model_lower or "google" in model_lower:
            return LLMProvider.GOOGLE
        if "mistral" in model_lower:
            return LLMProvider.MISTRAL
        if "llama" in model_lower:
            return LLMProvider.META
        if "cohere" in model_lower:
            return LLMProvider.COHERE

        return LLMProvider.CUSTOM

    def _log_prediction(self, prediction: LLMPrediction) -> None:
        """Log prediction to Sentinel."""
        # Convert to dict for API
        pred_dict = {
            "model_id": prediction.model_id,
            "features": {
                "prompt": prediction.prompt,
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
                "finish_reason": prediction.finish_reason,
                "trace_id": prediction.trace_id,
            },
        }

        self.client.log_prediction(**pred_dict)


def create_langchain_callback(
    client: Any,
    model_id: str,
    **kwargs: Any,
) -> Any:
    """Create a LangChain-compatible callback handler.

    This function creates a callback that's compatible with LangChain's
    callback system.

    Args:
        client: Sentinel SDK client.
        model_id: Model ID to log predictions to.
        **kwargs: Additional arguments for SentinelLangChainCallback.

    Returns:
        Callback handler compatible with LangChain.
    """
    try:
        from langchain_core.callbacks import BaseCallbackHandler

        class LangChainCallbackHandler(BaseCallbackHandler, SentinelLangChainCallback):
            """Combined LangChain callback handler."""

            def __init__(self, client: Any, model_id: str, **kw: Any) -> None:
                BaseCallbackHandler.__init__(self)
                SentinelLangChainCallback.__init__(self, client, model_id, **kw)

        return LangChainCallbackHandler(client, model_id, **kwargs)

    except ImportError:
        logger.warning(
            "langchain-core not installed, returning basic callback. "
            "Install with: pip install langchain-core"
        )
        return SentinelLangChainCallback(client, model_id, **kwargs)
