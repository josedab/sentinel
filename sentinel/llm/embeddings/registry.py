"""Registry for embedding providers."""

import logging
from typing import Any

from sentinel.llm.embeddings.base import EmbeddingProvider
from sentinel.llm.types import EmbeddingProvider as EmbeddingProviderEnum

logger = logging.getLogger(__name__)

# Global registry instance
_registry: dict[str, EmbeddingProvider] = {}


class EmbeddingRegistry:
    """Registry for managing embedding providers.

    Provides a central place to register, retrieve, and manage
    embedding providers across the application.
    """

    @staticmethod
    def register(name: str, provider: EmbeddingProvider) -> None:
        """Register an embedding provider.

        Args:
            name: Provider name.
            provider: EmbeddingProvider instance.
        """
        _registry[name] = provider
        logger.info(f"Registered embedding provider: {name}")

    @staticmethod
    def get(name: str) -> EmbeddingProvider | None:
        """Get a registered provider by name.

        Args:
            name: Provider name.

        Returns:
            Provider instance or None if not found.
        """
        return _registry.get(name)

    @staticmethod
    def unregister(name: str) -> None:
        """Unregister a provider.

        Args:
            name: Provider name.
        """
        if name in _registry:
            del _registry[name]
            logger.info(f"Unregistered embedding provider: {name}")

    @staticmethod
    def list_providers() -> list[str]:
        """List all registered provider names.

        Returns:
            List of provider names.
        """
        return list(_registry.keys())

    @staticmethod
    def clear() -> None:
        """Clear all registered providers."""
        _registry.clear()


def get_embedding_provider(
    provider_type: EmbeddingProviderEnum | str,
    model_name: str | None = None,
    **kwargs: Any,
) -> EmbeddingProvider:
    """Factory function to get or create an embedding provider.

    Args:
        provider_type: Type of embedding provider.
        model_name: Optional model name to override default.
        **kwargs: Additional provider-specific arguments.

    Returns:
        EmbeddingProvider instance.

    Raises:
        ValueError: If provider type is not supported.
    """
    if isinstance(provider_type, str):
        provider_type = EmbeddingProviderEnum(provider_type)

    # Check if already registered with this config
    cache_key = f"{provider_type.value}:{model_name or 'default'}"
    if cache_key in _registry:
        return _registry[cache_key]

    # Create new provider
    if provider_type == EmbeddingProviderEnum.SENTENCE_TRANSFORMERS:
        from sentinel.llm.embeddings.sentence_transformers import SentenceTransformerProvider
        provider = SentenceTransformerProvider(
            model_name=model_name or "all-MiniLM-L6-v2",
            **kwargs,
        )

    elif provider_type == EmbeddingProviderEnum.OPENAI:
        from sentinel.llm.embeddings.openai import OpenAIEmbeddingProvider
        provider = OpenAIEmbeddingProvider(
            model_name=model_name or "text-embedding-3-small",
            **kwargs,
        )

    elif provider_type == EmbeddingProviderEnum.COHERE:
        # Placeholder for Cohere provider
        raise NotImplementedError("Cohere embedding provider not yet implemented")

    elif provider_type == EmbeddingProviderEnum.HUGGINGFACE:
        # HuggingFace can use sentence-transformers under the hood
        from sentinel.llm.embeddings.sentence_transformers import SentenceTransformerProvider
        provider = SentenceTransformerProvider(
            model_name=model_name or "sentence-transformers/all-MiniLM-L6-v2",
            **kwargs,
        )

    elif provider_type == EmbeddingProviderEnum.CUSTOM:
        raise ValueError(
            "Custom provider requires manual registration via EmbeddingRegistry.register()"
        )

    else:
        raise ValueError(f"Unsupported embedding provider: {provider_type}")

    # Cache the provider
    _registry[cache_key] = provider
    return provider
