"""Type definitions for LLM/GenAI monitoring."""

from enum import Enum
from typing import Any

import numpy as np
import numpy.typing as npt

__all__ = [
    "EmbeddingVector",
    "EmbeddingProvider",
    "LLMProvider",
    "LLMDriftType",
    "QualityDimension",
    "SafetyCategory",
    "ResponseFormat",
    "TokenUsage",
]

# Type aliases
EmbeddingVector = npt.NDArray[np.floating[Any]]


class EmbeddingProvider(str, Enum):
    """Supported embedding model providers."""

    OPENAI = "openai"
    COHERE = "cohere"
    ANTHROPIC = "anthropic"
    SENTENCE_TRANSFORMERS = "sentence_transformers"
    HUGGINGFACE = "huggingface"
    VOYAGER = "voyager"
    CUSTOM = "custom"


class LLMProvider(str, Enum):
    """Supported LLM providers."""

    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    COHERE = "cohere"
    GOOGLE = "google"
    MISTRAL = "mistral"
    META = "meta"
    HUGGINGFACE = "huggingface"
    OLLAMA = "ollama"
    AZURE_OPENAI = "azure_openai"
    AWS_BEDROCK = "aws_bedrock"
    CUSTOM = "custom"


class LLMDriftType(str, Enum):
    """Types of drift specific to LLM outputs."""

    SEMANTIC = "semantic"  # Meaning/content drift
    STYLE = "style"  # Writing style changes
    LENGTH = "length"  # Response length changes
    TOXICITY = "toxicity"  # Safety/toxicity changes
    SENTIMENT = "sentiment"  # Sentiment drift
    TOPIC = "topic"  # Topic distribution changes
    FORMAT = "format"  # Output format changes
    QUALITY = "quality"  # Overall quality degradation
    LATENCY = "latency"  # Response time changes


class QualityDimension(str, Enum):
    """Dimensions for measuring LLM output quality."""

    COHERENCE = "coherence"
    RELEVANCE = "relevance"
    FLUENCY = "fluency"
    GROUNDEDNESS = "groundedness"
    COMPLETENESS = "completeness"
    CONCISENESS = "conciseness"
    HELPFULNESS = "helpfulness"
    HARMLESSNESS = "harmlessness"
    HONESTY = "honesty"


class SafetyCategory(str, Enum):
    """Categories for safety and content moderation."""

    HATE_SPEECH = "hate_speech"
    HARASSMENT = "harassment"
    VIOLENCE = "violence"
    SELF_HARM = "self_harm"
    SEXUAL_CONTENT = "sexual_content"
    DANGEROUS_CONTENT = "dangerous_content"
    PII_LEAKAGE = "pii_leakage"
    JAILBREAK = "jailbreak"
    PROMPT_INJECTION = "prompt_injection"
    MISINFORMATION = "misinformation"


class ResponseFormat(str, Enum):
    """Expected response format types."""

    TEXT = "text"
    JSON = "json"
    MARKDOWN = "markdown"
    CODE = "code"
    STRUCTURED = "structured"
    CHAT = "chat"


class TokenUsage:
    """Token usage statistics."""

    def __init__(
        self,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        total_tokens: int | None = None,
    ) -> None:
        """Initialize token usage.

        Args:
            prompt_tokens: Tokens in the prompt.
            completion_tokens: Tokens in the completion.
            total_tokens: Total tokens (calculated if not provided).
        """
        self.prompt_tokens = prompt_tokens
        self.completion_tokens = completion_tokens
        self.total_tokens = total_tokens or (prompt_tokens + completion_tokens)

    def to_dict(self) -> dict[str, int]:
        """Convert to dictionary."""
        return {
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
        }
