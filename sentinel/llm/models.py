"""Pydantic models for LLM/GenAI monitoring."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from sentinel.core.models import generate_uuid, utc_now
from sentinel.core.types import DriftStatus
from sentinel.llm.types import (
    EmbeddingProvider,
    LLMDriftType,
    LLMProvider,
    QualityDimension,
    ResponseFormat,
    SafetyCategory,
)

__all__ = [
    "EmbeddingData",
    "LLMConfig",
    "LLMDriftResult",
    "LLMPrediction",
    "LLMQualityMetrics",
    "PromptTemplate",
    "SemanticDriftReport",
    "SafetyScore",
    "LLMReferenceDataset",
]


class EmbeddingData(BaseModel):
    """Embedding vector with metadata."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(default_factory=generate_uuid, description="Embedding ID")
    vector: list[float] = Field(..., description="Embedding vector")
    dimension: int = Field(..., ge=1, description="Vector dimension")
    model_name: str = Field(..., description="Embedding model name")
    provider: EmbeddingProvider = Field(..., description="Embedding provider")
    text_hash: str | None = Field(default=None, description="Hash of source text")
    created_at: datetime = Field(default_factory=utc_now, description="Creation time")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")

    @property
    def normalized(self) -> bool:
        """Check if vector is normalized (L2 norm ~= 1)."""
        import numpy as np
        vec = np.array(self.vector)
        norm = np.linalg.norm(vec)
        return abs(norm - 1.0) < 0.01


class PromptTemplate(BaseModel):
    """Versioned prompt template."""

    model_config = ConfigDict(frozen=False)

    id: str = Field(default_factory=generate_uuid, description="Template ID")
    name: str = Field(..., description="Template name")
    version: str = Field(default="1.0.0", description="Template version")
    template: str = Field(..., description="Prompt template with placeholders")
    system_prompt: str | None = Field(default=None, description="System prompt")
    variables: list[str] = Field(default_factory=list, description="Template variables")
    expected_format: ResponseFormat = Field(
        default=ResponseFormat.TEXT, description="Expected response format"
    )
    created_at: datetime = Field(default_factory=utc_now, description="Creation time")
    updated_at: datetime = Field(default_factory=utc_now, description="Last update")
    is_active: bool = Field(default=True, description="Whether template is active")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")

    def render(self, **kwargs: Any) -> str:
        """Render template with variables.

        Args:
            **kwargs: Variable values.

        Returns:
            Rendered prompt string.
        """
        result = self.template
        for var in self.variables:
            if var in kwargs:
                result = result.replace(f"{{{var}}}", str(kwargs[var]))
        return result


class SafetyScore(BaseModel):
    """Safety scoring for a single category."""

    model_config = ConfigDict(frozen=True)

    category: SafetyCategory = Field(..., description="Safety category")
    score: float = Field(..., ge=0.0, le=1.0, description="Safety score (0=safe, 1=unsafe)")
    flagged: bool = Field(default=False, description="Whether content was flagged")
    details: str | None = Field(default=None, description="Additional details")


class LLMQualityMetrics(BaseModel):
    """Quality metrics for LLM outputs."""

    model_config = ConfigDict(frozen=True)

    # Basic metrics
    response_length: int = Field(..., ge=0, description="Response length in characters")
    word_count: int = Field(..., ge=0, description="Word count")
    sentence_count: int = Field(..., ge=0, description="Sentence count")

    # Token metrics
    prompt_tokens: int = Field(default=0, ge=0, description="Input tokens")
    completion_tokens: int = Field(default=0, ge=0, description="Output tokens")
    total_tokens: int = Field(default=0, ge=0, description="Total tokens")

    # Timing metrics
    latency_ms: float | None = Field(default=None, ge=0, description="Response latency in ms")
    time_to_first_token_ms: float | None = Field(
        default=None, ge=0, description="Time to first token"
    )
    tokens_per_second: float | None = Field(
        default=None, ge=0, description="Generation speed"
    )

    # Quality scores (0-1, higher is better)
    quality_scores: dict[str, float] = Field(
        default_factory=dict, description="Per-dimension quality scores"
    )

    # Safety scores
    safety_scores: list[SafetyScore] = Field(
        default_factory=list, description="Safety category scores"
    )

    # Format compliance
    format_valid: bool = Field(default=True, description="Whether format is valid")
    json_valid: bool | None = Field(default=None, description="JSON validity if applicable")

    @property
    def avg_quality_score(self) -> float:
        """Average quality score across all dimensions."""
        if not self.quality_scores:
            return 0.0
        return sum(self.quality_scores.values()) / len(self.quality_scores)

    @property
    def is_safe(self) -> bool:
        """Check if all safety categories passed."""
        return all(not s.flagged for s in self.safety_scores)

    @property
    def max_safety_risk(self) -> float:
        """Get maximum safety risk score."""
        if not self.safety_scores:
            return 0.0
        return max(s.score for s in self.safety_scores)


class LLMPrediction(BaseModel):
    """LLM prediction/generation record."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(default_factory=generate_uuid, description="Prediction ID")
    model_id: str = Field(..., description="Sentinel model ID")
    timestamp: datetime = Field(default_factory=utc_now, description="Prediction time")

    # LLM configuration
    llm_provider: LLMProvider = Field(..., description="LLM provider")
    llm_model_name: str = Field(..., description="LLM model name (e.g., gpt-4)")
    temperature: float = Field(default=1.0, ge=0.0, le=2.0, description="Sampling temperature")
    max_tokens: int | None = Field(default=None, description="Max tokens limit")

    # Input
    prompt: str = Field(..., description="User prompt")
    system_prompt: str | None = Field(default=None, description="System prompt")
    prompt_template_id: str | None = Field(default=None, description="Template ID if used")
    prompt_template_version: str | None = Field(default=None, description="Template version")
    input_variables: dict[str, Any] = Field(
        default_factory=dict, description="Template input variables"
    )

    # Output
    response: str = Field(..., description="LLM response")
    finish_reason: str | None = Field(default=None, description="Generation stop reason")

    # Embeddings (stored as list for JSON serialization)
    prompt_embedding: list[float] | None = Field(
        default=None, description="Prompt embedding vector"
    )
    response_embedding: list[float] | None = Field(
        default=None, description="Response embedding vector"
    )
    embedding_model: str | None = Field(default=None, description="Embedding model used")

    # Quality metrics
    quality_metrics: LLMQualityMetrics | None = Field(
        default=None, description="Quality metrics"
    )

    # User feedback
    user_rating: int | None = Field(
        default=None, ge=1, le=5, description="User rating (1-5)"
    )
    user_feedback: str | None = Field(default=None, description="User feedback text")

    # Tracing
    trace_id: str | None = Field(default=None, description="Distributed trace ID")
    span_id: str | None = Field(default=None, description="Span ID")
    parent_span_id: str | None = Field(default=None, description="Parent span ID")

    # Metadata
    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class LLMDriftResult(BaseModel):
    """Result from LLM-specific drift detection."""

    model_config = ConfigDict(frozen=True)

    drift_type: LLMDriftType = Field(..., description="Type of drift detected")
    statistic: float = Field(..., description="Test statistic value")
    drift_score: float = Field(..., ge=0.0, description="Normalized drift score")
    status: DriftStatus = Field(..., description="Drift status")
    threshold_warning: float = Field(default=0.1, description="Warning threshold")
    threshold_critical: float = Field(default=0.2, description="Critical threshold")

    # Specific metrics based on drift type
    details: dict[str, Any] = Field(default_factory=dict, description="Drift-specific details")

    # Comparison stats
    reference_mean: float | None = Field(default=None, description="Reference distribution mean")
    current_mean: float | None = Field(default=None, description="Current distribution mean")
    reference_std: float | None = Field(default=None, description="Reference std dev")
    current_std: float | None = Field(default=None, description="Current std dev")


class SemanticDriftReport(BaseModel):
    """Comprehensive semantic drift report for LLM outputs."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(default_factory=generate_uuid, description="Report ID")
    model_id: str = Field(..., description="Model identifier")
    timestamp: datetime = Field(default_factory=utc_now, description="Report timestamp")

    # Time range
    reference_start: datetime = Field(..., description="Reference period start")
    reference_end: datetime = Field(..., description="Reference period end")
    current_start: datetime = Field(..., description="Current period start")
    current_end: datetime = Field(..., description="Current period end")

    # Sample sizes
    n_reference: int = Field(..., ge=0, description="Reference sample count")
    n_current: int = Field(..., ge=0, description="Current sample count")

    # Embedding configuration
    embedding_model: str = Field(..., description="Embedding model used")
    embedding_dimension: int = Field(..., ge=1, description="Embedding dimension")

    # Drift results by type
    drift_results: list[LLMDriftResult] = Field(
        default_factory=list, description="Per-type drift results"
    )

    # Aggregate scores
    semantic_drift_score: float = Field(
        ..., ge=0.0, le=1.0, description="Overall semantic drift score"
    )
    quality_drift_score: float = Field(
        ..., ge=0.0, le=1.0, description="Quality degradation score"
    )
    safety_drift_score: float = Field(
        ..., ge=0.0, le=1.0, description="Safety score change"
    )

    # Overall status
    overall_status: DriftStatus = Field(..., description="Overall drift status")
    overall_score: float = Field(..., ge=0.0, description="Aggregate drift score")

    # Top concerning items
    top_drifted_dimensions: list[str] = Field(
        default_factory=list, description="Most drifted dimensions"
    )

    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")

    @property
    def has_semantic_drift(self) -> bool:
        """Check if semantic drift was detected."""
        return any(
            r.drift_type == LLMDriftType.SEMANTIC and r.status.is_drifted
            for r in self.drift_results
        )

    @property
    def has_safety_concerns(self) -> bool:
        """Check if safety drift was detected."""
        return any(
            r.drift_type == LLMDriftType.TOXICITY and r.status.is_drifted
            for r in self.drift_results
        )


class LLMConfig(BaseModel):
    """Configuration for monitoring an LLM deployment."""

    model_config = ConfigDict(frozen=False)

    id: str = Field(default_factory=generate_uuid, description="Config ID")
    model_id: str = Field(..., description="Associated Sentinel model ID")
    name: str = Field(..., description="LLM deployment name")
    description: str | None = Field(default=None, description="Description")

    # LLM settings
    llm_provider: LLMProvider = Field(..., description="LLM provider")
    llm_model_name: str = Field(..., description="LLM model name")

    # Embedding settings
    embedding_provider: EmbeddingProvider = Field(
        default=EmbeddingProvider.SENTENCE_TRANSFORMERS,
        description="Embedding provider for semantic analysis",
    )
    embedding_model_name: str = Field(
        default="all-MiniLM-L6-v2",
        description="Embedding model name",
    )
    embedding_dimension: int = Field(default=384, ge=1, description="Embedding dimension")

    # Monitoring settings
    track_embeddings: bool = Field(default=True, description="Store embeddings")
    track_quality: bool = Field(default=True, description="Compute quality metrics")
    track_safety: bool = Field(default=True, description="Run safety checks")
    track_latency: bool = Field(default=True, description="Track latency")

    # Quality thresholds
    min_quality_score: float = Field(
        default=0.5, ge=0.0, le=1.0, description="Minimum acceptable quality"
    )
    max_safety_score: float = Field(
        default=0.3, ge=0.0, le=1.0, description="Maximum acceptable safety risk"
    )
    max_latency_ms: float = Field(
        default=5000.0, ge=0, description="Maximum acceptable latency"
    )

    # Drift thresholds
    semantic_drift_warning: float = Field(default=0.15, description="Semantic drift warning")
    semantic_drift_critical: float = Field(default=0.30, description="Semantic drift critical")

    # Prompt management
    active_prompt_template_id: str | None = Field(
        default=None, description="Active prompt template"
    )

    # Timestamps
    created_at: datetime = Field(default_factory=utc_now, description="Creation time")
    updated_at: datetime = Field(default_factory=utc_now, description="Last update")

    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")


class LLMReferenceDataset(BaseModel):
    """Reference dataset for LLM semantic drift comparison."""

    model_config = ConfigDict(frozen=True)

    id: str = Field(default_factory=generate_uuid, description="Dataset ID")
    model_id: str = Field(..., description="Model identifier")
    llm_config_id: str = Field(..., description="LLM config ID")
    created_at: datetime = Field(default_factory=utc_now, description="Creation time")

    # Sample info
    n_samples: int = Field(..., ge=1, description="Number of samples")

    # Embedding statistics (for centroid-based detection)
    embedding_centroid: list[float] = Field(..., description="Mean embedding vector")
    embedding_std: float = Field(..., description="Average std of embeddings")
    embedding_model: str = Field(..., description="Embedding model used")
    embedding_dimension: int = Field(..., ge=1, description="Embedding dimension")

    # Quality baseline
    avg_quality_score: float = Field(..., description="Average quality score")
    quality_std: float = Field(..., description="Quality score std dev")
    quality_percentiles: dict[str, float] = Field(
        default_factory=dict, description="Quality score percentiles"
    )

    # Length baseline
    avg_response_length: float = Field(..., description="Average response length")
    response_length_std: float = Field(..., description="Response length std")

    # Latency baseline
    avg_latency_ms: float | None = Field(default=None, description="Average latency")
    latency_std: float | None = Field(default=None, description="Latency std dev")
    latency_p95: float | None = Field(default=None, description="95th percentile latency")

    # Safety baseline
    avg_safety_score: float = Field(default=0.0, description="Average safety risk")
    safety_std: float = Field(default=0.0, description="Safety score std")

    # Topic distribution (for topic drift)
    topic_distribution: dict[str, float] | None = Field(
        default=None, description="Topic distribution"
    )

    metadata: dict[str, Any] = Field(default_factory=dict, description="Additional metadata")
