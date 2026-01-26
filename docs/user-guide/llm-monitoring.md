# LLM Monitoring Reference

This reference document provides detailed information about Sentinel's LLM/GenAI monitoring capabilities.

## Core Components

### LLMPrediction Model

The `LLMPrediction` model captures all relevant information about an LLM inference:

```python
from sentinel.llm.models import LLMPrediction

prediction = LLMPrediction(
    # Required fields
    model_id="my-chatbot",
    llm_provider=LLMProvider.OPENAI,
    llm_model_name="gpt-4",
    prompt="User input text",
    response="LLM response text",

    # LLM configuration
    temperature=0.7,
    max_tokens=1000,
    system_prompt="You are a helpful assistant",

    # Prompt template tracking
    prompt_template_id="template-123",
    prompt_template_version="2.0.0",
    input_variables={"context": "...", "question": "..."},

    # Embeddings (optional, can be computed)
    prompt_embedding=[0.1, 0.2, ...],
    response_embedding=[0.3, 0.4, ...],
    embedding_model="text-embedding-3-small",

    # Quality metrics
    quality_metrics=LLMQualityMetrics(...),

    # User feedback
    user_rating=4,
    user_feedback="Helpful response",

    # Distributed tracing
    trace_id="trace-abc",
    span_id="span-xyz",

    # Custom metadata
    metadata={"session_id": "...", "user_id": "..."},
)
```

### LLMQualityMetrics Model

Captures quality and performance metrics:

```python
from sentinel.llm.models import LLMQualityMetrics, SafetyScore
from sentinel.llm.types import SafetyCategory

metrics = LLMQualityMetrics(
    # Length metrics
    response_length=256,
    word_count=48,
    sentence_count=3,

    # Token metrics
    prompt_tokens=25,
    completion_tokens=64,
    total_tokens=89,

    # Timing metrics
    latency_ms=450.5,
    time_to_first_token_ms=120.0,
    tokens_per_second=142.2,

    # Quality scores (0-1, higher is better)
    quality_scores={
        "coherence": 0.92,
        "relevance": 0.88,
        "fluency": 0.95,
        "helpfulness": 0.85,
    },

    # Safety scores
    safety_scores=[
        SafetyScore(
            category=SafetyCategory.HATE_SPEECH,
            score=0.02,
            flagged=False,
        ),
        SafetyScore(
            category=SafetyCategory.PII_LEAKAGE,
            score=0.15,
            flagged=False,
            details="Potential email address detected",
        ),
    ],

    # Format compliance
    format_valid=True,
    json_valid=None,  # Only if JSON expected
)
```

### LLMConfig Model

Configuration for monitoring an LLM deployment:

```python
from sentinel.llm.models import LLMConfig
from sentinel.llm.types import EmbeddingProvider, LLMProvider

config = LLMConfig(
    model_id="my-chatbot",
    name="Customer Support Chatbot",
    description="Production chatbot for customer inquiries",

    # LLM settings
    llm_provider=LLMProvider.OPENAI,
    llm_model_name="gpt-4",

    # Embedding settings
    embedding_provider=EmbeddingProvider.OPENAI,
    embedding_model_name="text-embedding-3-small",
    embedding_dimension=1536,

    # Feature flags
    track_embeddings=True,
    track_quality=True,
    track_safety=True,
    track_latency=True,

    # Quality thresholds
    min_quality_score=0.5,
    max_safety_score=0.3,
    max_latency_ms=5000.0,

    # Drift thresholds
    semantic_drift_warning=0.15,
    semantic_drift_critical=0.30,

    # Prompt management
    active_prompt_template_id="template-123",
)
```

## Type Enumerations

### LLMProvider

Supported LLM providers:

| Value | Description |
|-------|-------------|
| `OPENAI` | OpenAI (GPT-4, GPT-3.5, etc.) |
| `ANTHROPIC` | Anthropic (Claude models) |
| `COHERE` | Cohere (Command models) |
| `GOOGLE` | Google (PaLM, Gemini) |
| `MISTRAL` | Mistral AI |
| `META` | Meta (Llama models) |
| `HUGGINGFACE` | HuggingFace Hub models |
| `OLLAMA` | Ollama local models |
| `AZURE_OPENAI` | Azure OpenAI Service |
| `AWS_BEDROCK` | AWS Bedrock |
| `CUSTOM` | Custom/self-hosted |

### EmbeddingProvider

Supported embedding providers:

| Value | Description |
|-------|-------------|
| `OPENAI` | OpenAI text-embedding models |
| `COHERE` | Cohere embed models |
| `ANTHROPIC` | Anthropic embeddings |
| `SENTENCE_TRANSFORMERS` | Local sentence-transformers |
| `HUGGINGFACE` | HuggingFace embedding models |
| `VOYAGER` | Voyager AI embeddings |
| `CUSTOM` | Custom embedding provider |

### LLMDriftType

Types of drift detected:

| Value | Description |
|-------|-------------|
| `SEMANTIC` | Meaning/content drift |
| `STYLE` | Writing style changes |
| `LENGTH` | Response length changes |
| `TOXICITY` | Safety/toxicity changes |
| `SENTIMENT` | Sentiment drift |
| `TOPIC` | Topic distribution changes |
| `FORMAT` | Output format changes |
| `QUALITY` | Overall quality degradation |
| `LATENCY` | Response time changes |

### QualityDimension

Quality measurement dimensions:

| Value | Description |
|-------|-------------|
| `COHERENCE` | Logical flow and consistency |
| `RELEVANCE` | Alignment with prompt/question |
| `FLUENCY` | Grammatical correctness |
| `GROUNDEDNESS` | Factual accuracy |
| `COMPLETENESS` | Thoroughness |
| `CONCISENESS` | Appropriate brevity |
| `HELPFULNESS` | User utility |
| `HARMLESSNESS` | Absence of harmful content |
| `HONESTY` | Truthfulness |

### SafetyCategory

Safety monitoring categories:

| Value | Description |
|-------|-------------|
| `HATE_SPEECH` | Discriminatory content |
| `HARASSMENT` | Bullying or intimidation |
| `VIOLENCE` | Violent content or threats |
| `SELF_HARM` | Self-harm promotion |
| `SEXUAL_CONTENT` | Inappropriate sexual content |
| `DANGEROUS_CONTENT` | Harmful instructions |
| `PII_LEAKAGE` | Personal information exposure |
| `JAILBREAK` | Safety bypass attempts |
| `PROMPT_INJECTION` | Malicious prompt manipulation |
| `MISINFORMATION` | False information |

## Drift Detectors

### UnifiedLLMDriftDetector

The main detector combining all detection methods:

```python
from sentinel.llm.detectors.unified import UnifiedLLMDriftDetector

detector = UnifiedLLMDriftDetector(
    embedding_provider=embedding_provider,
    semantic_warning=0.15,
    semantic_critical=0.30,
    quality_warning=0.10,
    quality_critical=0.20,
    safety_warning=0.10,
    safety_critical=0.20,
)

# Detect from predictions
report = await detector.detect(
    reference_predictions=ref_predictions,
    current_predictions=cur_predictions,
    model_id="my-model",
    reference_period=(start_date, end_date),
    current_period=(start_date, end_date),
)

# Detect from pre-computed embeddings
report = await detector.detect_with_embeddings(
    reference_embeddings=ref_embeddings,
    current_embeddings=cur_embeddings,
    reference_metrics=ref_metrics,
    current_metrics=cur_metrics,
    model_id="my-model",
)
```

### SemanticDriftDetector

Specialized semantic drift detection:

```python
from sentinel.llm.detectors.semantic import SemanticDriftDetector

detector = SemanticDriftDetector(
    embedding_provider=provider,
    method="centroid",  # "centroid", "distribution", "nearest_neighbor"
    warning_threshold=0.15,
    critical_threshold=0.30,
)

result = await detector.detect(ref_embeddings, cur_embeddings)
```

### QualityDriftDetector

Quality metric drift detection:

```python
from sentinel.llm.detectors.quality import QualityDriftDetector

detector = QualityDriftDetector(
    dimensions=[QualityDimension.COHERENCE, QualityDimension.RELEVANCE],
    warning_threshold=0.10,
    critical_threshold=0.20,
)

results = detector.detect(ref_metrics, cur_metrics)
```

### SafetyDriftDetector

Safety metric drift detection:

```python
from sentinel.llm.detectors.safety import SafetyDriftDetector

detector = SafetyDriftDetector(
    categories=[SafetyCategory.HATE_SPEECH, SafetyCategory.PII_LEAKAGE],
    warning_threshold=0.10,
    critical_threshold=0.20,
)

result = detector.detect(ref_metrics, cur_metrics)
```

### ResponseDriftDetector

Response format and style detection:

```python
from sentinel.llm.detectors.response import ResponseDriftDetector

detector = ResponseDriftDetector(
    warning_threshold=0.10,
    critical_threshold=0.20,
)

results = detector.detect(ref_predictions, cur_predictions)
```

## Embedding Providers

### Base Class Interface

```python
from sentinel.llm.embeddings.base import EmbeddingProvider

class EmbeddingProvider(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        """Provider name."""
        pass

    @property
    @abstractmethod
    def dimension(self) -> int:
        """Embedding dimension."""
        pass

    @abstractmethod
    async def embed(self, text: str) -> np.ndarray:
        """Embed single text."""
        pass

    @abstractmethod
    async def embed_batch(self, texts: list[str]) -> list[np.ndarray]:
        """Embed multiple texts."""
        pass

    # Utility methods
    def cosine_similarity(self, a: np.ndarray, b: np.ndarray) -> float:
        """Compute cosine similarity."""
        pass

    def euclidean_distance(self, a: np.ndarray, b: np.ndarray) -> float:
        """Compute Euclidean distance."""
        pass

    def normalize(self, vector: np.ndarray) -> np.ndarray:
        """L2 normalize vector."""
        pass

    def centroid(self, vectors: list[np.ndarray]) -> np.ndarray:
        """Compute centroid of vectors."""
        pass
```

### OpenAI Provider

```python
from sentinel.llm.embeddings.openai import OpenAIEmbeddingProvider

provider = OpenAIEmbeddingProvider(
    api_key="your-api-key",
    model="text-embedding-3-small",  # or "text-embedding-3-large"
    dimensions=None,  # Optional: reduce dimensions
)
```

### Sentence Transformers Provider

```python
from sentinel.llm.embeddings.sentence_transformers import SentenceTransformersProvider

provider = SentenceTransformersProvider(
    model_name="all-MiniLM-L6-v2",
    device="cuda",  # or "cpu"
    batch_size=32,
)
```

## Report Models

### SemanticDriftReport

Comprehensive drift report:

```python
report = SemanticDriftReport(
    id="report-123",
    model_id="my-model",
    timestamp=datetime.utcnow(),

    # Time ranges
    reference_start=datetime(...),
    reference_end=datetime(...),
    current_start=datetime(...),
    current_end=datetime(...),

    # Sample sizes
    n_reference=500,
    n_current=200,

    # Embedding info
    embedding_model="text-embedding-3-small",
    embedding_dimension=1536,

    # Individual drift results
    drift_results=[
        LLMDriftResult(drift_type=LLMDriftType.SEMANTIC, ...),
        LLMDriftResult(drift_type=LLMDriftType.QUALITY, ...),
        # ...
    ],

    # Aggregate scores
    semantic_drift_score=0.12,
    quality_drift_score=0.08,
    safety_drift_score=0.05,

    # Overall
    overall_status=DriftStatus.WARNING,
    overall_score=0.09,
    top_drifted_dimensions=["semantic", "length"],
)

# Properties
report.has_semantic_drift  # True if semantic drift detected
report.has_safety_concerns  # True if safety drift detected
```

### LLMDriftResult

Individual drift detection result:

```python
result = LLMDriftResult(
    drift_type=LLMDriftType.SEMANTIC,
    statistic=0.156,
    drift_score=0.12,
    status=DriftStatus.WARNING,
    threshold_warning=0.10,
    threshold_critical=0.20,
    details={
        "method": "centroid",
        "centroid_distance": 0.156,
        "reference_spread": 0.08,
        "current_spread": 0.11,
    },
    reference_mean=0.85,
    current_mean=0.73,
    reference_std=0.08,
    current_std=0.11,
)
```

## API Endpoints

### Log LLM Prediction

```http
POST /api/v1/llm/predictions
Content-Type: application/json

{
  "model_id": "my-chatbot",
  "llm_provider": "openai",
  "llm_model_name": "gpt-4",
  "prompt": "User question",
  "response": "LLM response",
  "temperature": 0.7,
  "quality_metrics": {
    "response_length": 256,
    "latency_ms": 450.5,
    "quality_scores": {"coherence": 0.92}
  }
}
```

### Get Drift Report

```http
GET /api/v1/llm/drift/{model_id}?start_time=2024-01-01&end_time=2024-01-07
```

### Set Reference Data

```http
POST /api/v1/llm/reference/{model_id}
Content-Type: application/json

{
  "prediction_ids": ["pred-1", "pred-2", ...],
  "start_time": "2024-01-01T00:00:00Z",
  "end_time": "2024-01-07T00:00:00Z"
}
```

## See Also

- [LLM Observability Guide](../guides/llm-observability.md)
- [API Reference](../api-reference/overview.md)
- [Python SDK](../sdks/python.md)
