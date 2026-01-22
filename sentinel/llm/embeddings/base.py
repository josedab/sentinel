"""Abstract base class for embedding providers."""

from abc import ABC, abstractmethod
from typing import Any

import numpy as np
import numpy.typing as npt

from sentinel.llm.types import EmbeddingVector


class EmbeddingProvider(ABC):
    """Abstract base class for embedding model providers.

    Embedding providers generate vector representations of text that can be used
    for semantic similarity comparison and drift detection.
    """

    name: str = "base"
    dimension: int = 0

    @abstractmethod
    async def embed(self, text: str) -> EmbeddingVector:
        """Generate embedding for a single text.

        Args:
            text: Input text to embed.

        Returns:
            Embedding vector as numpy array.
        """
        pass

    @abstractmethod
    async def embed_batch(self, texts: list[str]) -> list[EmbeddingVector]:
        """Generate embeddings for multiple texts.

        Args:
            texts: List of input texts.

        Returns:
            List of embedding vectors.
        """
        pass

    def embed_sync(self, text: str) -> EmbeddingVector:
        """Synchronous version of embed.

        Args:
            text: Input text to embed.

        Returns:
            Embedding vector.
        """
        import asyncio
        return asyncio.get_event_loop().run_until_complete(self.embed(text))

    def embed_batch_sync(self, texts: list[str]) -> list[EmbeddingVector]:
        """Synchronous version of embed_batch.

        Args:
            texts: List of input texts.

        Returns:
            List of embedding vectors.
        """
        import asyncio
        return asyncio.get_event_loop().run_until_complete(self.embed_batch(texts))

    @staticmethod
    def cosine_similarity(vec1: EmbeddingVector, vec2: EmbeddingVector) -> float:
        """Compute cosine similarity between two vectors.

        Args:
            vec1: First embedding vector.
            vec2: Second embedding vector.

        Returns:
            Cosine similarity (-1 to 1).
        """
        norm1 = np.linalg.norm(vec1)
        norm2 = np.linalg.norm(vec2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        return float(np.dot(vec1, vec2) / (norm1 * norm2))

    @staticmethod
    def euclidean_distance(vec1: EmbeddingVector, vec2: EmbeddingVector) -> float:
        """Compute Euclidean distance between two vectors.

        Args:
            vec1: First embedding vector.
            vec2: Second embedding vector.

        Returns:
            Euclidean distance.
        """
        return float(np.linalg.norm(vec1 - vec2))

    @staticmethod
    def normalize(vec: EmbeddingVector) -> EmbeddingVector:
        """Normalize a vector to unit length.

        Args:
            vec: Input vector.

        Returns:
            Normalized vector.
        """
        norm = np.linalg.norm(vec)
        if norm == 0:
            return vec
        return vec / norm

    @staticmethod
    def centroid(vectors: list[EmbeddingVector]) -> EmbeddingVector:
        """Compute centroid of multiple vectors.

        Args:
            vectors: List of embedding vectors.

        Returns:
            Centroid vector.
        """
        if not vectors:
            raise ValueError("Cannot compute centroid of empty list")
        return np.mean(vectors, axis=0)

    @staticmethod
    def average_pairwise_similarity(vectors: list[EmbeddingVector]) -> float:
        """Compute average pairwise cosine similarity.

        Args:
            vectors: List of embedding vectors.

        Returns:
            Average pairwise similarity.
        """
        if len(vectors) < 2:
            return 1.0

        similarities = []
        for i in range(len(vectors)):
            for j in range(i + 1, len(vectors)):
                sim = EmbeddingProvider.cosine_similarity(vectors[i], vectors[j])
                similarities.append(sim)

        return float(np.mean(similarities))

    def get_config(self) -> dict[str, Any]:
        """Get provider configuration.

        Returns:
            Configuration dictionary.
        """
        return {
            "name": self.name,
            "dimension": self.dimension,
        }
