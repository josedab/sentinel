# Semantic Drift

Semantic drift refers to changes in the meaning, topics, or conceptual content of model outputs over time. Unlike traditional data drift that measures statistical distribution changes, semantic drift captures shifts in the semantic space that may not be apparent from surface-level metrics.

## Why Semantic Drift Matters

Traditional drift detection methods work well for tabular ML models with defined feature distributions. However, LLM outputs present unique challenges:

- **High-dimensional text**: Text outputs can't be directly compared using statistical tests
- **Semantic equivalence**: Different words can express the same meaning
- **Subtle meaning shifts**: Outputs may look similar but convey different information
- **Context dependency**: The same prompt can have legitimately different responses

Semantic drift detection addresses these challenges by operating in embedding space, where semantic similarity can be measured mathematically.

## How It Works

```mermaid
flowchart TD
    subgraph Reference["Reference Period"]
        R1[Response 1] --> E1[Embedding 1]
        R2[Response 2] --> E2[Embedding 2]
        R3[Response ...] --> E3[Embedding ...]
        E1 --> RC[Reference Centroid]
        E2 --> RC
        E3 --> RC
    end

    subgraph Current["Current Period"]
        C1[Response 1] --> CE1[Embedding 1]
        C2[Response 2] --> CE2[Embedding 2]
        C3[Response ...] --> CE3[Embedding ...]
        CE1 --> CC[Current Centroid]
        CE2 --> CC
        CE3 --> CC
    end

    RC --> Compare{Compare}
    CC --> Compare
    Compare --> Score[Drift Score]
    Score --> Status{Status}
    Status -->|< 0.10| OK[No Drift]
    Status -->|0.10 - 0.20| Warn[Warning]
    Status -->|> 0.20| Crit[Critical]
```

### Step 1: Generate Embeddings

Text responses are converted to dense vector representations using an embedding model:

```python
from sentinel.llm.embeddings.openai import OpenAIEmbeddingProvider

provider = OpenAIEmbeddingProvider(
    api_key="your-key",
    model="text-embedding-3-small",
)

# Convert text to embedding vector
embedding = await provider.embed("Your LLM response text here")
# embedding.shape = (1536,)  # Dense vector
```

### Step 2: Compute Statistics

Reference period embeddings are used to establish baseline statistics:

- **Centroid**: Mean vector of all embeddings
- **Spread**: Standard deviation of distances from centroid
- **Distribution**: Full embedding distribution characteristics

### Step 3: Compare Distributions

Current period embeddings are compared against the reference:

```python
from sentinel.llm.detectors.semantic import SemanticDriftDetector

detector = SemanticDriftDetector(
    embedding_provider=provider,
    method="centroid",
    warning_threshold=0.15,
    critical_threshold=0.30,
)

result = await detector.detect(
    reference_embeddings=ref_embeddings,
    current_embeddings=cur_embeddings,
)
```

## Detection Methods

### Centroid Distance

Measures the distance between the centroid (average) of reference and current embedding sets.

```python
import numpy as np

# Compute centroids
ref_centroid = np.mean(reference_embeddings, axis=0)
cur_centroid = np.mean(current_embeddings, axis=0)

# Cosine distance
distance = 1 - np.dot(ref_centroid, cur_centroid) / (
    np.linalg.norm(ref_centroid) * np.linalg.norm(cur_centroid)
)
```

**Best for**: Detecting overall shift in output topics or style

**Pros**:
- Computationally efficient
- Robust to outliers
- Easy to interpret

**Cons**:
- May miss subtle distribution changes
- Assumes unimodal distributions

### Distribution Comparison

Compares the full distribution of embeddings using statistical tests.

```python
detector = SemanticDriftDetector(
    embedding_provider=provider,
    method="distribution",
    warning_threshold=0.15,
    critical_threshold=0.30,
)
```

**Techniques used**:
- Maximum Mean Discrepancy (MMD)
- Wasserstein distance
- Energy distance

**Best for**: Detecting changes in output diversity or multi-modal shifts

### Nearest Neighbor Analysis

Analyzes how current embeddings relate to the reference set.

```python
detector = SemanticDriftDetector(
    embedding_provider=provider,
    method="nearest_neighbor",
    warning_threshold=0.15,
    critical_threshold=0.30,
)
```

**Metrics computed**:
- Average distance to nearest reference neighbor
- Proportion of "outliers" (far from reference)
- Coverage of reference space

**Best for**: Detecting novel outputs or topic emergence

## Drift Score Interpretation

The drift score is normalized to [0, 1] where:

| Score Range | Status | Interpretation |
|-------------|--------|----------------|
| 0.00 - 0.10 | No Drift | Outputs semantically consistent |
| 0.10 - 0.20 | Warning | Noticeable semantic shift |
| 0.20 - 0.40 | Critical | Significant meaning change |
| 0.40+ | Critical | Major semantic divergence |

### Score Details

The `LLMDriftResult` provides detailed information:

```python
result = await detector.detect(ref_emb, cur_emb)

print(f"Drift Score: {result.drift_score:.3f}")
print(f"Status: {result.status}")
print(f"Details: {result.details}")

# Details may include:
# - centroid_distance: Raw distance between centroids
# - reference_spread: Spread of reference embeddings
# - current_spread: Spread of current embeddings
# - outlier_ratio: Proportion of current samples far from reference
```

## Types of Semantic Drift

### Topic Drift

The model starts discussing different subjects:

```
Reference: "How to reset password" -> Password reset instructions
Current: "How to reset password" -> General security advice (drifted topic)
```

**Detection**: High centroid distance, topic distribution changes

### Style Drift

The communication style changes while topics remain similar:

```
Reference: Formal, technical responses
Current: Casual, simplified responses (drifted style)
```

**Detection**: Moderate centroid distance, style embedding clusters shift

### Quality Drift

Responses become less informative or accurate:

```
Reference: Detailed, accurate answers
Current: Vague, generic responses (quality degradation)
```

**Detection**: Increased distance from high-quality reference cluster

### Persona Drift

The model's personality or tone shifts:

```
Reference: Helpful, professional assistant
Current: Terse, unhelpful responses (persona change)
```

**Detection**: Sentiment and style embedding changes

## Best Practices

### Embedding Model Selection

Choose embedding models based on your use case:

| Use Case | Recommended Model | Why |
|----------|------------------|-----|
| General text | `text-embedding-3-small` | Good balance of quality and cost |
| High precision | `text-embedding-3-large` | Better semantic capture |
| Local/private | `all-MiniLM-L6-v2` | No API calls, fast |
| Multilingual | `multilingual-e5-large` | Cross-language support |
| Domain-specific | Fine-tuned models | Better domain alignment |

### Reference Data Guidelines

1. **Sample size**: Use at least 100-500 samples for stable statistics
2. **Diversity**: Include representative examples of all expected topics
3. **Quality**: Only include high-quality responses in reference
4. **Time period**: Choose a stable period when model performed well

```python
# Good: Diverse, quality-filtered reference
reference = client.get_predictions(
    model_id="chatbot",
    start_time="2024-01-01",
    end_time="2024-01-14",
    quality_min=0.8,  # Only high-quality responses
    sample_diverse=True,  # Ensure topic diversity
)

# Bad: Small, potentially biased sample
reference = client.get_predictions(
    model_id="chatbot",
    limit=20,  # Too few samples
)
```

### Threshold Configuration

Tailor thresholds to your application:

```python
# Strict (customer-facing chatbot)
semantic_warning = 0.10
semantic_critical = 0.15

# Moderate (internal tools)
semantic_warning = 0.15
semantic_critical = 0.25

# Lenient (creative applications)
semantic_warning = 0.25
semantic_critical = 0.40
```

### Monitoring Frequency

| Scenario | Frequency | Reason |
|----------|-----------|--------|
| High-stakes (medical, financial) | Hourly | Early detection critical |
| Customer-facing | Every 4-6 hours | Balance detection and cost |
| Internal tools | Daily | Lower risk tolerance |
| Development/testing | On-demand | Manual verification |

## Combining with Other Drift Types

Semantic drift should be monitored alongside other drift types for comprehensive coverage:

```python
from sentinel.llm.detectors.unified import UnifiedLLMDriftDetector

# Unified detector combines all drift types
detector = UnifiedLLMDriftDetector(
    embedding_provider=embedding_provider,
    semantic_warning=0.15,
    semantic_critical=0.30,
    quality_warning=0.10,
    quality_critical=0.20,
    safety_warning=0.10,
    safety_critical=0.20,
)

report = await detector.detect(
    reference_predictions=ref_pred,
    current_predictions=cur_pred,
    model_id="my-model",
)

# Comprehensive view
print(f"Semantic: {report.semantic_drift_score}")
print(f"Quality: {report.quality_drift_score}")
print(f"Safety: {report.safety_drift_score}")
print(f"Overall: {report.overall_score}")
```

## Troubleshooting

### High False Positives

**Symptoms**: Drift alerts when outputs are acceptable

**Solutions**:
1. Increase sample sizes for more stable statistics
2. Raise warning/critical thresholds
3. Use longer reference periods
4. Filter low-quality samples from reference

### Missed Drift

**Symptoms**: Real drift not detected

**Solutions**:
1. Lower thresholds
2. Use higher-quality embedding model
3. Add topic-specific embeddings
4. Combine with quality metrics

### Unstable Scores

**Symptoms**: Drift scores vary widely between runs

**Solutions**:
1. Increase sample sizes
2. Use deterministic embedding models
3. Average scores over multiple runs
4. Implement sliding window analysis

## Related Documentation

- [LLM Observability Guide](/docs/guides/llm-observability) - Complete LLM monitoring guide
- [Drift Detection](/docs/core-concepts/drift-detection) - General drift detection concepts
- [Quality Dimensions](/docs/core-concepts/models-and-features) - Quality metric definitions
