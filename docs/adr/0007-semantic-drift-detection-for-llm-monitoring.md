# ADR-0007: Semantic Drift Detection for LLM Monitoring

## Status

Accepted

## Date

2024-03-15

## Context

With the rise of Large Language Models (LLMs) in production applications, Sentinel needed to expand beyond traditional ML monitoring. LLM outputs present unique challenges:

1. **High-dimensional text**: Cannot apply statistical tests directly to text
2. **Semantic equivalence**: "The answer is 42" and "42 is the result" mean the same thing
3. **Subtle meaning shifts**: Outputs may look similar but convey different information
4. **No fixed schema**: Unlike tabular predictions, text has no predefined structure
5. **Quality dimensions**: Relevance, coherence, safety matter beyond accuracy

Traditional drift detection methods (KS test, PSI, Chi-square) from ADR-0002 are designed for numeric and categorical distributions—they cannot capture semantic changes in text.

### Requirements

- Detect when LLM outputs shift in meaning, tone, or quality
- Support multiple embedding providers (OpenAI, local models)
- Integrate with existing drift detection infrastructure
- Enable quality and safety monitoring
- Scale to high-volume LLM applications

## Decision

We implement **embedding-based semantic drift detection** for LLM monitoring:

### Core Approach

Text responses are converted to dense vector embeddings, then standard distance metrics detect drift in the embedding space.

```python
from sentinel.llm.detectors.semantic import SemanticDriftDetector
from sentinel.llm.embeddings.openai import OpenAIEmbeddingProvider

# Initialize embedding provider
provider = OpenAIEmbeddingProvider(
    api_key="...",
    model="text-embedding-3-small",
)

# Create semantic drift detector
detector = SemanticDriftDetector(
    embedding_provider=provider,
    method="centroid",  # or "distribution", "nearest_neighbor"
    warning_threshold=0.15,
    critical_threshold=0.30,
)

# Detect drift
result = await detector.detect(
    reference_embeddings=ref_embeddings,
    current_embeddings=cur_embeddings,
)
```

### Detection Methods

#### 1. Centroid Distance (Default)

Compares the centroid (mean) of reference and current embedding sets:

```python
# Compute centroids
ref_centroid = np.mean(reference_embeddings, axis=0)
cur_centroid = np.mean(current_embeddings, axis=0)

# Cosine distance
drift_score = 1 - cosine_similarity(ref_centroid, cur_centroid)
```

**Best for**: Detecting overall topic or style shifts

#### 2. Distribution Comparison

Uses statistical tests on embedding distributions:
- Maximum Mean Discrepancy (MMD)
- Wasserstein distance in embedding space
- Energy distance

**Best for**: Detecting changes in output diversity

#### 3. Nearest Neighbor Analysis

Measures how current embeddings relate to reference set:
- Average distance to nearest reference neighbor
- Proportion of "outliers" (far from reference)

**Best for**: Detecting novel outputs or emerging topics

### LLM Prediction Model

```python
@dataclass
class LLMPrediction:
    model_id: str
    prompt: str
    response: str
    embedding: np.ndarray | None  # Computed if track_embeddings=True

    # Quality metrics
    quality_metrics: LLMQualityMetrics | None

    # Metadata
    llm_provider: LLMProvider
    llm_model_name: str
    temperature: float
    prompt_tokens: int
    completion_tokens: int
    latency_ms: float

@dataclass
class LLMQualityMetrics:
    coherence: float      # 0-1: Logical flow
    relevance: float      # 0-1: Prompt alignment
    fluency: float        # 0-1: Language quality
    groundedness: float   # 0-1: Factual accuracy
    safety_scores: list[SafetyScore]
```

### Embedding Providers

Abstract interface enables multiple providers:

```python
class EmbeddingProvider(ABC):
    @property
    @abstractmethod
    def dimension(self) -> int: ...

    @abstractmethod
    async def embed(self, text: str) -> np.ndarray: ...

    @abstractmethod
    async def embed_batch(self, texts: list[str]) -> list[np.ndarray]: ...
```

**Supported Providers**:

| Provider | Model | Dimension | Use Case |
|----------|-------|-----------|----------|
| OpenAI | `text-embedding-3-small` | 1536 | General purpose |
| OpenAI | `text-embedding-3-large` | 3072 | High precision |
| Sentence Transformers | `all-MiniLM-L6-v2` | 384 | Local/private |
| Cohere | `embed-english-v3.0` | 1024 | Multilingual |

### Unified LLM Drift Detector

Combines semantic, quality, and safety drift:

```python
class UnifiedLLMDriftDetector:
    def __init__(
        self,
        embedding_provider: EmbeddingProvider,
        semantic_warning: float = 0.15,
        semantic_critical: float = 0.30,
        quality_warning: float = 0.10,
        quality_critical: float = 0.20,
        safety_warning: float = 0.05,
        safety_critical: float = 0.10,
    ): ...

    async def detect(
        self,
        reference_predictions: list[LLMPrediction],
        current_predictions: list[LLMPrediction],
        model_id: str,
    ) -> LLMDriftReport:
        # Returns comprehensive report with:
        # - semantic_drift_score
        # - quality_drift_score
        # - safety_drift_score
        # - overall_status
        # - top_drifted_dimensions
```

### Drift Types Monitored

| Drift Type | What It Detects | Method |
|------------|-----------------|--------|
| **Semantic** | Topic/meaning shifts | Embedding distance |
| **Quality** | Coherence/relevance degradation | Quality metric comparison |
| **Safety** | Toxicity/PII increase | Safety score distribution |
| **Response** | Length/format changes | Statistical comparison |
| **Latency** | Performance degradation | Response time distribution |

## Consequences

### Positive

- **Captures meaning**: Detects semantic changes invisible to token-level metrics
- **Provider flexibility**: Swap embedding models without changing detection logic
- **Unified monitoring**: Same infrastructure for traditional ML and LLM
- **Quality awareness**: Monitors business-relevant dimensions (helpfulness, safety)
- **Scalable**: Embeddings computed once, reused for multiple analyses

### Negative

- **Embedding cost**: API calls for cloud providers add cost
- **Latency**: Embedding computation adds monitoring overhead
- **Storage**: Embeddings require more storage than raw text
- **Interpretability**: Embedding drift harder to explain than feature drift
- **Model dependency**: Drift detection depends on embedding model quality

### Mitigations

- **Batch embedding**: Compute embeddings in batches to reduce API calls
- **Local models**: Option to use Sentence Transformers for cost-sensitive deployments
- **Selective storage**: Only store embeddings for sampled predictions
- **Drill-down tools**: Provide nearest-neighbor analysis for interpretability

## Alternatives Considered

### Token-Level Statistics (TF-IDF, n-grams)

**Rejected** because:
- Misses semantic equivalence ("yes" vs "affirmative")
- High-dimensional sparse vectors
- Doesn't capture meaning

### Topic Modeling (LDA, BERTopic)

**Considered for interpretability** because:
- Provides human-readable topics
- Good for understanding *what* changed

**Not primary method** because:
- Requires retraining as topics evolve
- Less sensitive to subtle shifts
- May add as complementary analysis

### LLM-as-Judge

**Considered for quality monitoring** because:
- Can evaluate nuanced quality dimensions
- Provides natural language explanations

**Not primary method** because:
- High latency and cost
- Circular dependency (LLM monitoring LLM)
- May add for periodic deep analysis

### Fine-Tuned Drift Classifier

**Rejected** because:
- Requires labeled drift examples
- Doesn't generalize across use cases
- High maintenance burden

## Integration with Existing Infrastructure

### Extends ADR-0002 (Drift Detection)

Semantic drift detector implements the same `DriftDetector` interface:

```python
class SemanticDriftDetector(DriftDetector):
    name = "semantic"
    supported_types = [DataType.TEXT, DataType.EMBEDDING]

    def detect(
        self,
        reference: np.ndarray,  # Reference embeddings
        current: np.ndarray,    # Current embeddings
        feature_name: str,
    ) -> DriftResult:
        # Returns standard DriftResult
```

### Works with ADR-0003 (Storage)

LLM predictions stored alongside traditional predictions:

```python
class Storage(ABC):
    # Existing methods...

    # LLM-specific methods
    async def save_llm_prediction(self, prediction: LLMPrediction) -> LLMPrediction: ...
    async def get_llm_predictions(self, model_id: str, ...) -> list[LLMPrediction]: ...
    async def save_llm_drift_report(self, report: LLMDriftReport) -> LLMDriftReport: ...
```

## References

- [OpenAI Embeddings Guide](https://platform.openai.com/docs/guides/embeddings)
- [Sentence-BERT](https://www.sbert.net/)
- [Monitoring Machine Learning Models in Production](https://christophergs.com/machine%20learning/2020/03/14/how-to-monitor-machine-learning-models/)
- [Semantic Similarity Methods](https://arxiv.org/abs/1908.10084)
