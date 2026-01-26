---
sidebar_position: 11
title: Performance Tracking
description: Track model performance with ground truth collection and matching.
---

# Performance Tracking

Sentinel provides ground truth collection and matching capabilities for tracking real model performance over time.

## Overview

Performance tracking involves:

1. **Logging predictions** during inference
2. **Collecting ground truth** when actual outcomes become available
3. **Matching** ground truth with predictions
4. **Computing metrics** like accuracy, precision, recall

```mermaid
sequenceDiagram
    participant ML as ML Service
    participant S as Sentinel
    participant GT as Ground Truth Source
    participant M as Matcher

    ML->>S: log_prediction(features, prediction)
    S-->>ML: prediction_id

    Note over GT: Outcome observed later...

    GT->>S: log_ground_truth(actual_value, prediction_id)
    S->>M: match(ground_truth)
    M->>M: Find prediction by ID or correlation
    M-->>S: MatchResult

    S->>S: Update performance metrics
```

## Ground Truth Collection

### GroundTruthCollector

Collect ground truth data with automatic buffering:

```python
from sentinel.performance.ground_truth import GroundTruthCollector

# Initialize collector
collector = GroundTruthCollector(
    storage=storage,
    buffer_size=100,
    flush_interval_seconds=5,
)

# Start collector
await collector.start()

# Log ground truth with prediction ID (direct matching)
await collector.log(
    model_id="fraud-detector",
    actual_value=1,  # The actual outcome
    prediction_id="pred-abc123",
)

# Log ground truth with correlation key
await collector.log(
    model_id="fraud-detector",
    actual_value=0,
    correlation_key="transaction-xyz789",
    metadata={"source": "manual_review"},
)

# Batch logging
from sentinel.performance.ground_truth import GroundTruth

ground_truths = [
    GroundTruth.create("model", 1, prediction_id="p1"),
    GroundTruth.create("model", 0, prediction_id="p2"),
    GroundTruth.create("model", 1, correlation_key="corr-123"),
]
await collector.log_batch(ground_truths)

# Manual flush
await collector.flush()

# Stop collector
await collector.stop()
```

### GroundTruth Record

```python
from sentinel.performance.ground_truth import GroundTruth

# Create ground truth record
gt = GroundTruth.create(
    model_id="my-model",
    actual_value=1,
    prediction_id="pred-123",        # For direct matching
    correlation_key="txn-abc",       # For correlation matching
    metadata={"reviewer": "john"},
)

print(f"ID: {gt.ground_truth_id}")
print(f"Timestamp: {gt.timestamp}")
```

## Matching Ground Truth with Predictions

### GroundTruthMatcher

The matcher supports multiple matching strategies:

```python
from sentinel.performance.ground_truth import GroundTruthMatcher

matcher = GroundTruthMatcher(
    storage=storage,
    match_window_minutes=60,  # Time window for time-based matching
    expiry_hours=24,          # When to expire unmatched records
)

# Match single ground truth
match = await matcher.match(ground_truth)

if match:
    print(f"Predicted: {match.predicted_value}")
    print(f"Actual: {match.actual_value}")
    print(f"Correct: {match.is_correct}")
    print(f"Latency: {match.latency_seconds}s")
```

### Matching Strategies

1. **Direct Match** - Match by `prediction_id`
2. **Correlation Key** - Match by custom correlation key
3. **Time Window** - Match closest prediction within time window

```python
# Direct matching (prediction_id provided)
gt_direct = GroundTruth.create(
    model_id="model",
    actual_value=1,
    prediction_id="pred-123",  # Direct link
)

# Correlation matching (custom key)
gt_correlated = GroundTruth.create(
    model_id="model",
    actual_value=1,
    correlation_key="order-456",  # Your business key
)

# Time window matching (automatic)
gt_time = GroundTruth.create(
    model_id="model",
    actual_value=1,
    # No prediction_id or correlation_key - uses time window
)
```

### Batch Processing

Process pending (unmatched) ground truths:

```python
# Process pending ground truths
matches = await matcher.process_pending(
    model_id="fraud-detector",  # Optional filter
    limit=1000,
)

print(f"Matched {len(matches)} ground truths")

for match in matches:
    print(f"  {match.prediction_id} -> {match.is_correct}")
```

### Expire Old Records

Clean up old unmatched records:

```python
# Expire records older than expiry_hours
count = await matcher.expire_old_records(model_id="fraud-detector")
print(f"Expired {count} records")
```

### Statistics

Get matching statistics:

```python
stats = await matcher.get_statistics("fraud-detector")

print(f"Total ground truths: {stats['total_ground_truths']}")
print(f"Matched: {stats['matched']}")
print(f"Pending: {stats['pending']}")
print(f"Expired: {stats['expired']}")
print(f"Match rate: {stats['match_rate']:.2%}")
print(f"Avg latency: {stats['avg_match_latency_seconds']:.2f}s")
```

## MatchResult

Information about a successful match:

```python
from sentinel.performance.ground_truth import MatchResult

match: MatchResult

print(f"Match ID: {match.match_id}")
print(f"Prediction ID: {match.prediction_id}")
print(f"Ground Truth ID: {match.ground_truth_id}")
print(f"Predicted: {match.predicted_value}")
print(f"Actual: {match.actual_value}")
print(f"Correct: {match.is_correct}")
print(f"Latency: {match.latency_seconds}s")
print(f"Confidence: {match.confidence}")
```

## Match Status

```python
from sentinel.performance.ground_truth import MatchStatus

class MatchStatus(str, Enum):
    MATCHED = "matched"      # Successfully matched with prediction
    PENDING = "pending"      # Awaiting matching
    EXPIRED = "expired"      # Expired without match
    ORPHANED = "orphaned"    # Prediction deleted before matching
```

## Complete Example

```python
"""Complete performance tracking example."""

import asyncio
from sentinel.sdk import SentinelClient
from sentinel.performance.ground_truth import (
    GroundTruthCollector,
    GroundTruthMatcher,
    GroundTruth,
)

async def main():
    client = SentinelClient("http://localhost:8000")

    # Register model
    model = client.register_model(
        name="fraud-detector",
        version="1.0.0",
        features=[...],
    )

    # Initialize ground truth components
    collector = GroundTruthCollector(
        storage=storage,
        buffer_size=50,
        flush_interval_seconds=10,
    )
    await collector.start()

    matcher = GroundTruthMatcher(
        storage=storage,
        match_window_minutes=30,
        expiry_hours=48,
    )

    # Simulate predictions
    prediction_ids = []
    for i in range(10):
        result = client.log_prediction(
            model_id=model.id,
            features={"amount": 100 + i * 10, "hour": 14},
            prediction=i % 2,
            metadata={"correlation_key": f"txn-{i}"},
        )
        prediction_ids.append(result["prediction_id"])

    # Later: collect ground truth
    for i, pred_id in enumerate(prediction_ids):
        # Actual outcome (0 = legitimate, 1 = fraud)
        actual = 1 if i > 7 else 0

        await collector.log(
            model_id=model.id,
            actual_value=actual,
            prediction_id=pred_id,
        )

    # Flush and process
    await collector.flush()
    matches = await matcher.process_pending(model_id=model.id)

    # Calculate accuracy
    correct = sum(1 for m in matches if m.is_correct)
    accuracy = correct / len(matches) if matches else 0
    print(f"Accuracy: {accuracy:.2%}")

    # Get statistics
    stats = await matcher.get_statistics(model.id)
    print(f"Match rate: {stats['match_rate']:.2%}")
    print(f"Avg latency: {stats['avg_match_latency_seconds']:.1f}s")

    await collector.stop()

if __name__ == "__main__":
    asyncio.run(main())
```

## Integration with Drift Detection

Combine ground truth tracking with drift detection:

```python
# Track prediction distribution vs ground truth distribution
async def analyze_label_drift(model_id: str):
    # Get recent predictions
    predictions = await storage.get_predictions(model_id, limit=1000)
    predicted_labels = [p.prediction for p in predictions]

    # Get matched ground truths
    matches = await storage.get_matches(model_id, limit=1000)
    actual_labels = [m.actual_value for m in matches]

    # Compare distributions
    from collections import Counter

    pred_dist = Counter(predicted_labels)
    actual_dist = Counter(actual_labels)

    print("Predicted distribution:", dict(pred_dist))
    print("Actual distribution:", dict(actual_dist))

    # Check for label drift
    # ...
```

## Best Practices

### Correlation Keys

Use business identifiers as correlation keys for reliable matching:

```python
# Log prediction with correlation key
client.log_prediction(
    model_id=model_id,
    features=features,
    prediction=prediction,
    metadata={"correlation_key": f"order-{order_id}"},
)

# Later: log ground truth with same key
await collector.log(
    model_id=model_id,
    actual_value=actual_outcome,
    correlation_key=f"order-{order_id}",
)
```

### Batch Processing

Schedule periodic batch processing:

```python
import asyncio

async def batch_processing_job():
    while True:
        # Process pending matches
        matches = await matcher.process_pending(limit=5000)
        print(f"Processed {len(matches)} matches")

        # Expire old records
        expired = await matcher.expire_old_records()
        print(f"Expired {expired} records")

        # Wait 5 minutes
        await asyncio.sleep(300)
```

### Monitoring

Track performance metrics over time:

```python
async def compute_daily_metrics(model_id: str, date: datetime):
    stats = await matcher.get_statistics(model_id)

    return {
        "date": date.isoformat(),
        "model_id": model_id,
        "match_rate": stats["match_rate"],
        "total_predictions": stats["total_ground_truths"],
        "avg_latency": stats["avg_match_latency_seconds"],
    }
```

## Related Documentation

- [Drift Detection](/docs/core-concepts/drift-detection) - Monitor data drift
- [Alerting Setup](/docs/guides/alerting-setup) - Alert on performance degradation
- [Architecture Overview](/docs/core-concepts/architecture-overview) - System design
