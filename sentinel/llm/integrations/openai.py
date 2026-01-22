"""OpenAI API wrapper for automatic monitoring."""

import logging
import time
from functools import wraps
from typing import Any, Callable

from sentinel.llm.models import LLMPrediction, LLMQualityMetrics
from sentinel.llm.types import LLMProvider

logger = logging.getLogger(__name__)


class SentinelOpenAIWrapper:
    """Wrapper for OpenAI client that automatically logs to Sentinel.

    This wrapper intercepts OpenAI API calls and logs them to Sentinel
    for monitoring without requiring changes to existing code.

    Example:
        ```python
        from openai import OpenAI
        from sentinel.llm.integrations import wrap_openai_client

        client = OpenAI()
        wrapped_client = wrap_openai_client(
            client,
            sentinel_client=sentinel_client,
            model_id="my-openai-model",
        )

        # Use wrapped client as normal
        response = wrapped_client.chat.completions.create(
            model="gpt-4",
            messages=[{"role": "user", "content": "Hello!"}],
        )
        ```
    """

    def __init__(
        self,
        openai_client: Any,
        sentinel_client: Any,
        model_id: str,
        track_embeddings: bool = False,
        track_quality: bool = True,
        embedding_provider: Any = None,
    ) -> None:
        """Initialize OpenAI wrapper.

        Args:
            openai_client: OpenAI client instance.
            sentinel_client: Sentinel SDK client.
            model_id: Sentinel model ID.
            track_embeddings: Whether to compute embeddings.
            track_quality: Whether to compute quality metrics.
            embedding_provider: Optional embedding provider.
        """
        self._openai = openai_client
        self._sentinel = sentinel_client
        self._model_id = model_id
        self._track_embeddings = track_embeddings
        self._track_quality = track_quality
        self._embedding_provider = embedding_provider

        # Wrap chat completions
        self.chat = ChatCompletionsWrapper(self)

    def __getattr__(self, name: str) -> Any:
        """Proxy attribute access to underlying OpenAI client."""
        return getattr(self._openai, name)


class ChatCompletionsWrapper:
    """Wrapper for chat completions that logs to Sentinel."""

    def __init__(self, parent: SentinelOpenAIWrapper) -> None:
        self._parent = parent
        self._completions = CompletionsWrapper(parent)

    @property
    def completions(self) -> "CompletionsWrapper":
        return self._completions


class CompletionsWrapper:
    """Wrapper for completions.create that logs to Sentinel."""

    def __init__(self, parent: SentinelOpenAIWrapper) -> None:
        self._parent = parent

    def create(self, **kwargs: Any) -> Any:
        """Create chat completion and log to Sentinel."""
        start_time = time.time()

        # Call underlying OpenAI API
        response = self._parent._openai.chat.completions.create(**kwargs)

        end_time = time.time()
        latency_ms = (end_time - start_time) * 1000

        # Log to Sentinel
        try:
            self._log_completion(kwargs, response, latency_ms)
        except Exception as e:
            logger.error(f"Failed to log to Sentinel: {e}")

        return response

    async def acreate(self, **kwargs: Any) -> Any:
        """Async create chat completion and log to Sentinel."""
        start_time = time.time()

        # Call underlying OpenAI API
        response = await self._parent._openai.chat.completions.create(**kwargs)

        end_time = time.time()
        latency_ms = (end_time - start_time) * 1000

        # Log to Sentinel
        try:
            await self._alog_completion(kwargs, response, latency_ms)
        except Exception as e:
            logger.error(f"Failed to log to Sentinel: {e}")

        return response

    def _log_completion(
        self,
        request: dict[str, Any],
        response: Any,
        latency_ms: float,
    ) -> None:
        """Log completion to Sentinel (sync)."""
        prediction = self._build_prediction(request, response, latency_ms)

        pred_dict = {
            "model_id": prediction.model_id,
            "features": {
                "prompt": prediction.prompt,
                "system_prompt": prediction.system_prompt,
                "llm_model_name": prediction.llm_model_name,
            },
            "prediction": prediction.response,
            "timestamp": prediction.timestamp.isoformat(),
            "metadata": {
                "source": "openai",
                "quality_metrics": prediction.quality_metrics.model_dump() if prediction.quality_metrics else None,
                "finish_reason": prediction.finish_reason,
                "prompt_embedding": prediction.prompt_embedding,
                "response_embedding": prediction.response_embedding,
            },
        }

        self._parent._sentinel.log_prediction(**pred_dict)

    async def _alog_completion(
        self,
        request: dict[str, Any],
        response: Any,
        latency_ms: float,
    ) -> None:
        """Log completion to Sentinel (async)."""
        prediction = self._build_prediction(request, response, latency_ms)

        pred_dict = {
            "model_id": prediction.model_id,
            "features": {
                "prompt": prediction.prompt,
                "system_prompt": prediction.system_prompt,
                "llm_model_name": prediction.llm_model_name,
            },
            "prediction": prediction.response,
            "timestamp": prediction.timestamp.isoformat(),
            "metadata": {
                "source": "openai",
                "quality_metrics": prediction.quality_metrics.model_dump() if prediction.quality_metrics else None,
                "finish_reason": prediction.finish_reason,
            },
        }

        # Use async client if available
        if hasattr(self._parent._sentinel, "log_prediction_async"):
            await self._parent._sentinel.log_prediction_async(**pred_dict)
        else:
            self._parent._sentinel.log_prediction(**pred_dict)

    def _build_prediction(
        self,
        request: dict[str, Any],
        response: Any,
        latency_ms: float,
    ) -> LLMPrediction:
        """Build LLMPrediction from request and response."""
        import re

        # Extract messages
        messages = request.get("messages", [])
        model_name = request.get("model", "unknown")

        # Build prompt and system prompt
        prompt_parts = []
        system_prompt = None

        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")

            if role == "system":
                system_prompt = content
            else:
                prompt_parts.append(content)

        prompt = "\n".join(prompt_parts)

        # Extract response
        choice = response.choices[0]
        response_text = choice.message.content or ""
        finish_reason = choice.finish_reason

        # Token usage
        usage = response.usage
        prompt_tokens = usage.prompt_tokens if usage else 0
        completion_tokens = usage.completion_tokens if usage else 0

        # Quality metrics
        quality_metrics = None
        if self._parent._track_quality:
            words = re.findall(r"\b\w+\b", response_text)
            sentences = re.split(r"[.!?]+", response_text)

            quality_metrics = LLMQualityMetrics(
                response_length=len(response_text),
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

        if self._parent._track_embeddings and self._parent._embedding_provider:
            try:
                prompt_embedding = self._parent._embedding_provider.embed_sync(prompt)
                response_embedding = self._parent._embedding_provider.embed_sync(response_text)
            except Exception as e:
                logger.warning(f"Failed to compute embeddings: {e}")

        return LLMPrediction(
            model_id=self._parent._model_id,
            llm_provider=LLMProvider.OPENAI,
            llm_model_name=model_name,
            prompt=prompt,
            system_prompt=system_prompt,
            response=response_text,
            prompt_embedding=list(prompt_embedding) if prompt_embedding is not None else None,
            response_embedding=list(response_embedding) if response_embedding is not None else None,
            quality_metrics=quality_metrics,
            finish_reason=finish_reason,
            temperature=request.get("temperature", 1.0),
            max_tokens=request.get("max_tokens"),
        )


def wrap_openai_client(
    openai_client: Any,
    sentinel_client: Any,
    model_id: str,
    **kwargs: Any,
) -> SentinelOpenAIWrapper:
    """Wrap an OpenAI client for automatic Sentinel logging.

    Args:
        openai_client: OpenAI client instance.
        sentinel_client: Sentinel SDK client.
        model_id: Sentinel model ID to log to.
        **kwargs: Additional configuration options.

    Returns:
        Wrapped OpenAI client.
    """
    return SentinelOpenAIWrapper(
        openai_client=openai_client,
        sentinel_client=sentinel_client,
        model_id=model_id,
        **kwargs,
    )


def monitor_openai(
    sentinel_client: Any,
    model_id: str,
    **kwargs: Any,
) -> Callable:
    """Decorator to monitor OpenAI API calls.

    Example:
        ```python
        @monitor_openai(sentinel_client, "my-model")
        def get_completion(prompt: str) -> str:
            response = openai.chat.completions.create(
                model="gpt-4",
                messages=[{"role": "user", "content": prompt}],
            )
            return response.choices[0].message.content
        ```
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args: Any, **kw: Any) -> Any:
            start_time = time.time()
            result = func(*args, **kw)
            latency_ms = (time.time() - start_time) * 1000

            # Try to log if result looks like an OpenAI response
            if hasattr(result, "choices"):
                try:
                    # Extract basic info for logging
                    response_text = result.choices[0].message.content or ""

                    sentinel_client.log_prediction(
                        model_id=model_id,
                        features={"source": "openai_decorator"},
                        prediction=response_text,
                        metadata={
                            "latency_ms": latency_ms,
                            "finish_reason": result.choices[0].finish_reason,
                        },
                    )
                except Exception as e:
                    logger.warning(f"Failed to log OpenAI call: {e}")

            return result

        return wrapper

    return decorator
