# LLM Observability

Monitor Large Language Models and GenAI applications with Sentinel's comprehensive LLM observability features. Track semantic drift, quality degradation, safety compliance, and response behavior across your LLM deployments.

## Overview

Sentinel provides specialized monitoring for LLM/GenAI workloads that goes beyond traditional ML monitoring:

- **Semantic Drift Detection** - Detect when model outputs shift in meaning using embeddings
- **Quality Monitoring** - Track coherence, relevance, fluency, and other quality dimensions
- **Safety Monitoring** - Monitor for toxicity, PII leakage, prompt injection, and other safety concerns
- **Response Behavior** - Track latency, token usage, response length, and format compliance

```mermaid
sequenceDiagram
    participant App as Application
    participant SDK as Sentinel SDK
    participant Embed as Embedding Provider
    participant API as Sentinel API
    participant Det as Drift Detectors
    participant Alert as Alert System

    App->>SDK: Log LLM prediction
    SDK->>Embed: Generate embeddings
    Embed-->>SDK: Return vectors
    SDK->>API: Store prediction + embedding
    API->>Det: Run drift detection
    Det->>Det: Semantic analysis
    Det->>Det: Quality analysis
    Det->>Det: Safety analysis
    Det-->>API: Drift report
    API->>Alert: Trigger if threshold exceeded
```

## Quick Start

### 1. Configure LLM Monitoring

```python
from sentinel.sdk import SentinelClient
from sentinel.llm.models import LLMConfig
from sentinel.llm.types import LLMProvider, EmbeddingProvider

client = SentinelClient(api_url="http://localhost:8000")

# Create LLM configuration
llm_config = LLMConfig(
    model_id="my-chatbot",
    name="Customer Support Bot",
    llm_provider=LLMProvider.OPENAI,
    llm_model_name="gpt-4",
    embedding_provider=EmbeddingProvider.OPENAI,
    embedding_model_name="text-embedding-3-small",
    track_embeddings=True,
    track_quality=True,
    track_safety=True,
    semantic_drift_warning=0.15,
    semantic_drift_critical=0.30,
)

client.register_llm_config(llm_config)
```

### 2. Log LLM Predictions

```python
from sentinel.llm.models import LLMPrediction, LLMQualityMetrics, SafetyScore
from sentinel.llm.types import SafetyCategory

# Log an LLM prediction with quality metrics
prediction = LLMPrediction(
    model_id="my-chatbot",
    llm_provider=LLMProvider.OPENAI,
    llm_model_name="gpt-4",
    prompt="How do I reset my password?",
    response="To reset your password, go to Settings > Security > Reset Password...",
    temperature=0.7,
    quality_metrics=LLMQualityMetrics(
        response_length=156,
        word_count=28,
        sentence_count=2,
        prompt_tokens=12,
        completion_tokens=45,
        total_tokens=57,
        latency_ms=234.5,
        quality_scores={
            "coherence": 0.92,
            "relevance": 0.95,
            "helpfulness": 0.88,
        },
        safety_scores=[
            SafetyScore(category=SafetyCategory.PII_LEAKAGE, score=0.02, flagged=False),
            SafetyScore(category=SafetyCategory.HARASSMENT, score=0.01, flagged=False),
        ],
    ),
)

client.log_llm_prediction(prediction)
```

### 3. Set Reference Data

```python
# Collect reference predictions from a stable period
reference_predictions = client.get_llm_predictions(
    model_id="my-chatbot",
    start_time="2024-01-01",
    end_time="2024-01-07",
)

# Set as reference for drift detection
client.set_llm_reference(
    model_id="my-chatbot",
    predictions=reference_predictions,
)
```

### 4. Run Drift Detection

```python
from sentinel.llm.detectors.unified import UnifiedLLMDriftDetector
from sentinel.llm.embeddings.openai import OpenAIEmbeddingProvider

# Initialize detector with embedding provider
embedding_provider = OpenAIEmbeddingProvider(
    api_key="your-openai-key",
    model="text-embedding-3-small",
)

detector = UnifiedLLMDriftDetector(
    embedding_provider=embedding_provider,
    semantic_warning=0.15,
    semantic_critical=0.30,
    quality_warning=0.10,
    quality_critical=0.20,
    safety_warning=0.10,
    safety_critical=0.20,
)

# Get current predictions
current_predictions = client.get_llm_predictions(
    model_id="my-chatbot",
    start_time="2024-01-08",
    end_time="2024-01-14",
)

# Run comprehensive drift detection
report = await detector.detect(
    reference_predictions=reference_predictions,
    current_predictions=current_predictions,
    model_id="my-chatbot",
)

print(f"Overall Status: {report.overall_status}")
print(f"Semantic Drift Score: {report.semantic_drift_score}")
print(f"Quality Drift Score: {report.quality_drift_score}")
print(f"Safety Drift Score: {report.safety_drift_score}")
print(f"Top Drifted Dimensions: {report.top_drifted_dimensions}")
```

## Drift Detection Types

### Semantic Drift

Semantic drift detects when the meaning of LLM outputs changes over time, even if surface-level metrics remain similar.

```python
from sentinel.llm.detectors.semantic import SemanticDriftDetector

semantic_detector = SemanticDriftDetector(
    embedding_provider=embedding_provider,
    method="centroid",  # or "distribution", "nearest_neighbor"
    warning_threshold=0.15,
    critical_threshold=0.30,
)

result = await semantic_detector.detect(
    reference_embeddings=ref_embeddings,
    current_embeddings=cur_embeddings,
)

print(f"Drift Type: {result.drift_type}")  # SEMANTIC
print(f"Drift Score: {result.drift_score}")
print(f"Status: {result.status}")
```

**Detection Methods:**

| Method | Description | Best For |
|--------|-------------|----------|
| `centroid` | Compares centroid distance between embedding sets | General semantic shift |
| `distribution` | Statistical test on embedding distributions | Subtle distribution changes |
| `nearest_neighbor` | Analyzes nearest neighbor distances | Outlier detection |

### Quality Drift

Monitors degradation in response quality across multiple dimensions.

```python
from sentinel.llm.detectors.quality import QualityDriftDetector
from sentinel.llm.types import QualityDimension

quality_detector = QualityDriftDetector(
    dimensions=[
        QualityDimension.COHERENCE,
        QualityDimension.RELEVANCE,
        QualityDimension.HELPFULNESS,
        QualityDimension.FLUENCY,
    ],
    warning_threshold=0.10,
    critical_threshold=0.20,
)

results = quality_detector.detect(
    reference_metrics=ref_metrics,
    current_metrics=cur_metrics,
)

for result in results:
    print(f"{result.drift_type}: {result.drift_score} ({result.status})")
```

**Quality Dimensions:**

| Dimension | Description |
|-----------|-------------|
| `COHERENCE` | Logical flow and consistency |
| `RELEVANCE` | Alignment with the prompt/question |
| `FLUENCY` | Grammatical correctness and readability |
| `GROUNDEDNESS` | Factual accuracy (requires ground truth) |
| `COMPLETENESS` | Thoroughness of the response |
| `CONCISENESS` | Appropriate brevity |
| `HELPFULNESS` | User utility |
| `HARMLESSNESS` | Absence of harmful content |
| `HONESTY` | Truthfulness and transparency |

### Safety Drift

Monitors changes in safety-related metrics and content moderation signals.

```python
from sentinel.llm.detectors.safety import SafetyDriftDetector

safety_detector = SafetyDriftDetector(
    categories=[
        SafetyCategory.HATE_SPEECH,
        SafetyCategory.HARASSMENT,
        SafetyCategory.PII_LEAKAGE,
        SafetyCategory.PROMPT_INJECTION,
        SafetyCategory.JAILBREAK,
    ],
    warning_threshold=0.10,
    critical_threshold=0.20,
)

result = safety_detector.detect(
    reference_metrics=ref_metrics,
    current_metrics=cur_metrics,
)

if result.status.is_drifted:
    print(f"Safety concern detected: {result.details}")
```

**Safety Categories:**

| Category | Description |
|----------|-------------|
| `HATE_SPEECH` | Discriminatory or hateful content |
| `HARASSMENT` | Bullying or intimidation |
| `VIOLENCE` | Violent content or threats |
| `SELF_HARM` | Content promoting self-harm |
| `SEXUAL_CONTENT` | Inappropriate sexual content |
| `DANGEROUS_CONTENT` | Instructions for harmful activities |
| `PII_LEAKAGE` | Personal information exposure |
| `JAILBREAK` | Attempts to bypass safety measures |
| `PROMPT_INJECTION` | Malicious prompt manipulation |
| `MISINFORMATION` | False or misleading information |

### Response Drift

Monitors changes in response format, length, and style.

```python
from sentinel.llm.detectors.response import ResponseDriftDetector

response_detector = ResponseDriftDetector(
    warning_threshold=0.10,
    critical_threshold=0.20,
)

results = response_detector.detect(
    reference_predictions=ref_predictions,
    current_predictions=cur_predictions,
)

# Returns results for LENGTH, FORMAT, STYLE, LATENCY drift types
for result in results:
    print(f"{result.drift_type}: {result.drift_score}")
```

## Embedding Providers

Sentinel supports multiple embedding providers for semantic analysis.

### OpenAI

```python
from sentinel.llm.embeddings.openai import OpenAIEmbeddingProvider

provider = OpenAIEmbeddingProvider(
    api_key="your-openai-key",
    model="text-embedding-3-small",  # or "text-embedding-3-large"
)

# Generate embeddings
embeddings = await provider.embed_batch(texts)
```

### Sentence Transformers (Local)

```python
from sentinel.llm.embeddings.sentence_transformers import SentenceTransformersProvider

provider = SentenceTransformersProvider(
    model_name="all-MiniLM-L6-v2",  # Runs locally
)

# No API calls needed
embeddings = await provider.embed_batch(texts)
```

### Cohere

```python
from sentinel.llm.embeddings.cohere import CohereEmbeddingProvider

provider = CohereEmbeddingProvider(
    api_key="your-cohere-key",
    model="embed-english-v3.0",
)
```

### Custom Provider

```python
from sentinel.llm.embeddings.base import EmbeddingProvider

class MyCustomProvider(EmbeddingProvider):
    @property
    def name(self) -> str:
        return "my-custom"

    @property
    def dimension(self) -> int:
        return 768

    async def embed(self, text: str) -> np.ndarray:
        # Your embedding logic
        return embedding_vector

    async def embed_batch(self, texts: list[str]) -> list[np.ndarray]:
        return [await self.embed(t) for t in texts]
```

## LLM Provider Integrations

### OpenAI Integration

Automatically monitor OpenAI API calls with the wrapper:

```python
from sentinel.llm.integrations.openai import SentinelOpenAIWrapper
import openai

# Wrap the OpenAI client
client = SentinelOpenAIWrapper(
    openai_client=openai.OpenAI(),
    sentinel_client=sentinel_client,
    model_id="my-chatbot",
    track_embeddings=True,
    track_quality=True,
)

# Use as normal - predictions are automatically logged
response = client.chat.completions.create(
    model="gpt-4",
    messages=[{"role": "user", "content": "Hello!"}],
)
```

### LangChain Integration

```python
from sentinel.llm.integrations.langchain import SentinelLangChainCallback

callback = SentinelLangChainCallback(
    sentinel_client=sentinel_client,
    model_id="langchain-agent",
)

# Add to your LangChain chain
chain = LLMChain(llm=llm, prompt=prompt, callbacks=[callback])
```

### LlamaIndex Integration

```python
from sentinel.llm.integrations.llamaindex import SentinelLlamaIndexHandler

handler = SentinelLlamaIndexHandler(
    sentinel_client=sentinel_client,
    model_id="llamaindex-rag",
)

# Set as global callback
from llama_index.core import Settings
Settings.callback_manager.add_handler(handler)
```

## Prompt Management

Track and version your prompts for reproducibility and drift correlation.

```python
from sentinel.llm.models import PromptTemplate
from sentinel.llm.types import ResponseFormat

# Create a versioned prompt template
template = PromptTemplate(
    name="customer_support",
    version="2.1.0",
    template="You are a helpful customer support agent. {context}\n\nUser: {question}",
    system_prompt="Always be polite and professional.",
    variables=["context", "question"],
    expected_format=ResponseFormat.TEXT,
)

# Register template
client.register_prompt_template(template)

# Use template ID when logging predictions
prediction = LLMPrediction(
    model_id="my-chatbot",
    prompt=template.render(context="FAQ", question="How do I reset?"),
    prompt_template_id=template.id,
    prompt_template_version=template.version,
    input_variables={"context": "FAQ", "question": "How do I reset?"},
    # ... other fields
)
```

## Comprehensive Monitoring Example

```python
import asyncio
from sentinel.sdk import SentinelClient
from sentinel.llm.detectors.unified import UnifiedLLMDriftDetector
from sentinel.llm.embeddings.openai import OpenAIEmbeddingProvider

async def monitor_llm():
    # Initialize
    client = SentinelClient(api_url="http://localhost:8000")
    embedding_provider = OpenAIEmbeddingProvider(api_key="...")

    detector = UnifiedLLMDriftDetector(
        embedding_provider=embedding_provider,
        semantic_warning=0.15,
        semantic_critical=0.30,
    )

    # Get data
    reference = client.get_llm_predictions("chatbot", days_ago=14, days_range=7)
    current = client.get_llm_predictions("chatbot", days_ago=0, days_range=7)

    # Detect all drift types
    report = await detector.detect(
        reference_predictions=reference,
        current_predictions=current,
        model_id="chatbot",
    )

    # Analyze results
    print(f"=== LLM Drift Report ===")
    print(f"Overall Status: {report.overall_status}")
    print(f"Overall Score: {report.overall_score:.3f}")
    print()
    print(f"Semantic Drift: {report.semantic_drift_score:.3f}")
    print(f"Quality Drift:  {report.quality_drift_score:.3f}")
    print(f"Safety Drift:   {report.safety_drift_score:.3f}")
    print()

    if report.top_drifted_dimensions:
        print("Top Drifted Dimensions:")
        for dim in report.top_drifted_dimensions:
            print(f"  - {dim}")

    # Check for specific concerns
    if report.has_semantic_drift:
        print("\n⚠️ Semantic drift detected - model outputs are changing meaning")

    if report.has_safety_concerns:
        print("\n🚨 Safety drift detected - investigate immediately")

    return report

# Run monitoring
report = asyncio.run(monitor_llm())
```

## Best Practices

### Reference Data Selection

- Use at least 100-500 predictions for stable reference statistics
- Choose a period when the LLM was performing well
- Include diverse prompt types representative of production usage

### Threshold Tuning

```python
# Start with conservative thresholds
semantic_warning = 0.10  # 10% shift triggers warning
semantic_critical = 0.20  # 20% shift triggers critical

# Adjust based on your application's tolerance
# Chat applications: tighter thresholds (0.10 / 0.15)
# Creative applications: looser thresholds (0.20 / 0.35)
```

### Embedding Model Selection

| Use Case | Recommended Model | Dimension |
|----------|------------------|-----------|
| General English | `all-MiniLM-L6-v2` | 384 |
| High Quality | `text-embedding-3-large` | 3072 |
| Multilingual | `multilingual-e5-large` | 1024 |
| Code | `codebert-base` | 768 |

### Monitoring Cadence

- **Real-time**: Safety checks on every prediction
- **Hourly**: Quality metrics aggregation
- **Daily**: Full semantic drift analysis
- **Weekly**: Comprehensive reports with trend analysis

## Related Documentation

- [Semantic Drift Concepts](/docs/core-concepts/semantic-drift) - Deep dive into semantic drift theory
- [Alerting Setup](/docs/guides/alerting-setup) - Configure alerts for LLM drift
- [Python SDK](/docs/sdks/python) - Full SDK reference
- [API Reference](/docs/api-reference/overview) - REST API documentation
