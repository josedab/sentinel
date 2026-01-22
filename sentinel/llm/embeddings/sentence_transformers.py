"""Sentence Transformers embedding provider."""

import logging
from typing import Any

import numpy as np

from sentinel.llm.embeddings.base import EmbeddingProvider
from sentinel.llm.types import EmbeddingVector

logger = logging.getLogger(__name__)


class SentenceTransformerProvider(EmbeddingProvider):
    """Embedding provider using Sentence Transformers.

    This is the default local embedding provider, requiring no API keys.
    Uses the sentence-transformers library which supports many pre-trained models.

    Popular models:
    - all-MiniLM-L6-v2: Fast, 384 dimensions (default)
    - all-mpnet-base-v2: Better quality, 768 dimensions
    - paraphrase-multilingual-MiniLM-L12-v2: Multilingual support
    """

    name: str = "sentence_transformers"

    # Model dimension lookup for common models
    MODEL_DIMENSIONS = {
        "all-MiniLM-L6-v2": 384,
        "all-MiniLM-L12-v2": 384,
        "all-mpnet-base-v2": 768,
        "paraphrase-MiniLM-L6-v2": 384,
        "paraphrase-multilingual-MiniLM-L12-v2": 384,
        "multi-qa-MiniLM-L6-cos-v1": 384,
        "msmarco-MiniLM-L-6-v3": 384,
    }

    def __init__(
        self,
        model_name: str = "all-MiniLM-L6-v2",
        device: str | None = None,
        normalize_embeddings: bool = True,
    ) -> None:
        """Initialize Sentence Transformer provider.

        Args:
            model_name: Name of the sentence-transformers model.
            device: Device to use ('cpu', 'cuda', etc.). Auto-detected if None.
            normalize_embeddings: Whether to normalize embeddings to unit length.
        """
        self.model_name = model_name
        self.device = device
        self.normalize_embeddings = normalize_embeddings
        self._model: Any = None

        # Set dimension based on known models or default
        self.dimension = self.MODEL_DIMENSIONS.get(model_name, 384)

    def _load_model(self) -> None:
        """Lazy load the sentence transformer model."""
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
                self._model = SentenceTransformer(
                    self.model_name,
                    device=self.device,
                )
                # Update dimension from loaded model
                self.dimension = self._model.get_sentence_embedding_dimension()
                logger.info(
                    f"Loaded SentenceTransformer model: {self.model_name} "
                    f"(dim={self.dimension})"
                )
            except ImportError:
                raise ImportError(
                    "sentence-transformers is required for local embeddings. "
                    "Install with: pip install sentence-transformers"
                )

    async def embed(self, text: str) -> EmbeddingVector:
        """Generate embedding for a single text.

        Args:
            text: Input text to embed.

        Returns:
            Embedding vector.
        """
        self._load_model()

        # Sentence transformers encode is CPU-bound, run in thread pool
        import asyncio
        loop = asyncio.get_event_loop()

        def _encode() -> EmbeddingVector:
            embedding = self._model.encode(
                text,
                normalize_embeddings=self.normalize_embeddings,
                convert_to_numpy=True,
            )
            return np.array(embedding, dtype=np.float32)

        return await loop.run_in_executor(None, _encode)

    async def embed_batch(self, texts: list[str]) -> list[EmbeddingVector]:
        """Generate embeddings for multiple texts.

        Args:
            texts: List of input texts.

        Returns:
            List of embedding vectors.
        """
        if not texts:
            return []

        self._load_model()

        import asyncio
        loop = asyncio.get_event_loop()

        def _encode_batch() -> list[EmbeddingVector]:
            embeddings = self._model.encode(
                texts,
                normalize_embeddings=self.normalize_embeddings,
                convert_to_numpy=True,
                show_progress_bar=False,
            )
            return [np.array(e, dtype=np.float32) for e in embeddings]

        return await loop.run_in_executor(None, _encode_batch)

    def get_config(self) -> dict[str, Any]:
        """Get provider configuration."""
        return {
            "name": self.name,
            "model_name": self.model_name,
            "dimension": self.dimension,
            "device": self.device,
            "normalize_embeddings": self.normalize_embeddings,
        }
