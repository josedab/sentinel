"""OpenAI embedding provider."""

import logging
import os
from typing import Any

import numpy as np

from sentinel.llm.embeddings.base import EmbeddingProvider
from sentinel.llm.types import EmbeddingVector

logger = logging.getLogger(__name__)


class OpenAIEmbeddingProvider(EmbeddingProvider):
    """Embedding provider using OpenAI's API.

    Requires an OpenAI API key set via OPENAI_API_KEY environment variable
    or passed directly to the constructor.

    Supported models:
    - text-embedding-3-small: 1536 dimensions, cost-effective
    - text-embedding-3-large: 3072 dimensions, higher quality
    - text-embedding-ada-002: 1536 dimensions, legacy model
    """

    name: str = "openai"

    MODEL_DIMENSIONS = {
        "text-embedding-3-small": 1536,
        "text-embedding-3-large": 3072,
        "text-embedding-ada-002": 1536,
    }

    def __init__(
        self,
        model_name: str = "text-embedding-3-small",
        api_key: str | None = None,
        organization: str | None = None,
        max_retries: int = 3,
        timeout: float = 30.0,
    ) -> None:
        """Initialize OpenAI embedding provider.

        Args:
            model_name: OpenAI embedding model name.
            api_key: OpenAI API key. Uses OPENAI_API_KEY env var if not provided.
            organization: Optional organization ID.
            max_retries: Maximum number of retries for failed requests.
            timeout: Request timeout in seconds.
        """
        self.model_name = model_name
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY")
        self.organization = organization
        self.max_retries = max_retries
        self.timeout = timeout

        if not self.api_key:
            raise ValueError(
                "OpenAI API key is required. Set OPENAI_API_KEY environment variable "
                "or pass api_key parameter."
            )

        self.dimension = self.MODEL_DIMENSIONS.get(model_name, 1536)
        self._client: Any = None

    def _get_client(self) -> Any:
        """Get or create OpenAI client."""
        if self._client is None:
            try:
                from openai import AsyncOpenAI
                self._client = AsyncOpenAI(
                    api_key=self.api_key,
                    organization=self.organization,
                    max_retries=self.max_retries,
                    timeout=self.timeout,
                )
            except ImportError:
                raise ImportError(
                    "openai package is required for OpenAI embeddings. "
                    "Install with: pip install openai"
                )
        return self._client

    async def embed(self, text: str) -> EmbeddingVector:
        """Generate embedding for a single text.

        Args:
            text: Input text to embed.

        Returns:
            Embedding vector.
        """
        client = self._get_client()

        response = await client.embeddings.create(
            model=self.model_name,
            input=text,
        )

        embedding = response.data[0].embedding
        return np.array(embedding, dtype=np.float32)

    async def embed_batch(self, texts: list[str]) -> list[EmbeddingVector]:
        """Generate embeddings for multiple texts.

        Args:
            texts: List of input texts.

        Returns:
            List of embedding vectors.
        """
        if not texts:
            return []

        client = self._get_client()

        # OpenAI API accepts batches up to 2048 texts
        batch_size = 2048
        all_embeddings = []

        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]

            response = await client.embeddings.create(
                model=self.model_name,
                input=batch,
            )

            # Sort by index to maintain order
            sorted_data = sorted(response.data, key=lambda x: x.index)
            embeddings = [
                np.array(item.embedding, dtype=np.float32)
                for item in sorted_data
            ]
            all_embeddings.extend(embeddings)

        return all_embeddings

    def get_config(self) -> dict[str, Any]:
        """Get provider configuration."""
        return {
            "name": self.name,
            "model_name": self.model_name,
            "dimension": self.dimension,
            "organization": self.organization,
        }
