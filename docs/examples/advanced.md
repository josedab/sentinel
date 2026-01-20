# Advanced Examples

Advanced usage patterns and integrations.

## Async Monitoring

```python
"""Example: Async prediction logging for high-throughput systems."""

import asyncio
from sentinel.sdk import AsyncSentinelClient

async def main():
    async with AsyncSentinelClient("http://localhost:8000") as client:
        # Register model
        model = await client.register_model(
            name="high-throughput-model",
            features=[...],
        )

        # Concurrent prediction logging
        tasks = []
        for i in range(100):
            task = client.log_prediction(
                model_id=model.id,
                features={"value": float(i)},
                prediction=i % 2,
            )
            tasks.append(task)

        # Wait for all
        results = await asyncio.gather(*tasks, return_exceptions=True)
        success = sum(1 for r in results if not isinstance(r, Exception))
        print(f"Logged {success}/100 predictions")

asyncio.run(main())
```

## Custom Drift Detector

```python
"""Example: Implementing a custom drift detector."""

import numpy as np
from scipy.stats import wasserstein_distance

from sentinel.drift.base import DriftDetector
from sentinel.core.models import DriftResult
from sentinel.core.types import DriftStatus


class WassersteinDetector(DriftDetector):
    """Wasserstein (Earth Mover's) distance detector."""

    name = "wasserstein"

    def __init__(
        self,
        warning_threshold: float = 0.1,
        critical_threshold: float = 0.2,
        normalization: str = "std",  # "std", "range", or "none"
    ):
        self.warning_threshold = warning_threshold
        self.critical_threshold = critical_threshold
        self.normalization = normalization

    def detect(
        self,
        reference: np.ndarray,
        current: np.ndarray,
        feature_name: str,
    ) -> DriftResult:
        # Calculate Wasserstein distance
        distance = wasserstein_distance(reference, current)

        # Normalize based on reference distribution
        if self.normalization == "std":
            normalizer = np.std(reference)
        elif self.normalization == "range":
            normalizer = np.ptp(reference)  # max - min
        else:
            normalizer = 1.0

        score = distance / normalizer if normalizer > 0 else distance
        score = min(score, 1.0)  # Cap at 1.0

        status = DriftStatus.from_score(
            score,
            self.warning_threshold,
            self.critical_threshold,
        )

        return DriftResult(
            feature_name=feature_name,
            detector_type=self.name,
            statistic=distance,
            p_value=None,
            drift_score=score,
            status=status,
            threshold_warning=self.warning_threshold,
            threshold_critical=self.critical_threshold,
            metadata={"normalization": self.normalization},
        )


# Usage
detector = WassersteinDetector(normalization="std")
result = detector.detect(
    reference=np.random.normal(0, 1, 1000),
    current=np.random.normal(0.5, 1, 1000),
    feature_name="shifted_feature",
)
print(f"Wasserstein Score: {result.drift_score:.4f}")
```

## Integration with MLflow

```python
"""Example: Integrate Sentinel with MLflow tracking."""

import mlflow
from sentinel.sdk import SentinelClient

client = SentinelClient("http://localhost:8000")

def log_drift_to_mlflow(model_id: str, run_name: str):
    """Log drift metrics to MLflow."""

    # Get drift report
    report = client.trigger_drift_check(model_id)

    # Log to MLflow
    with mlflow.start_run(run_name=run_name):
        # Log overall metrics
        mlflow.log_metric("drift_overall_score", report.overall_score)
        mlflow.log_param("drift_status", report.overall_status.value)
        mlflow.log_metric("n_drifted_features", len(report.drifted_features))

        # Log per-feature metrics
        for result in report.feature_results:
            mlflow.log_metric(
                f"drift_score_{result.feature_name}",
                result.drift_score
            )

        # Log feature list
        if report.drifted_features:
            mlflow.log_param(
                "drifted_features",
                ",".join(report.drifted_features[:10])
            )

        # Tag with status
        mlflow.set_tag("drift_status", report.overall_status.value)


# Schedule this periodically
log_drift_to_mlflow("model-id", "drift-check-2024-01-15")
```

## Custom Alert Channel

```python
"""Example: Custom PagerDuty integration."""

import httpx
from sentinel.alerts.base import AlertChannel
from sentinel.core.models import Alert


class PagerDutyChannel(AlertChannel):
    """PagerDuty alert channel."""

    name = "pagerduty"

    def __init__(
        self,
        routing_key: str,
        severity_mapping: dict | None = None,
    ):
        self.routing_key = routing_key
        self.severity_mapping = severity_mapping or {
            "info": "info",
            "warning": "warning",
            "critical": "critical",
        }

    async def send(self, alert: Alert) -> bool:
        payload = {
            "routing_key": self.routing_key,
            "event_action": "trigger",
            "dedup_key": f"sentinel-{alert.model_id}-{alert.id[:8]}",
            "payload": {
                "summary": alert.title,
                "severity": self.severity_mapping.get(
                    alert.severity.value, "warning"
                ),
                "source": f"sentinel:{alert.model_id}",
                "custom_details": {
                    "message": alert.message,
                    "model_id": alert.model_id,
                    "alert_id": alert.id,
                    **alert.metadata,
                },
            },
        }

        async with httpx.AsyncClient() as client:
            response = await client.post(
                "https://events.pagerduty.com/v2/enqueue",
                json=payload,
                timeout=10.0,
            )
            return response.status_code == 202

    async def test_connection(self) -> bool:
        # PagerDuty doesn't have a simple ping endpoint
        return True

    def get_config(self) -> dict:
        return {
            "name": self.name,
            "routing_key": "***",  # Hide sensitive data
        }


# Usage
pagerduty = PagerDutyChannel(routing_key="your-routing-key")
alert_manager.register_channel("pagerduty", pagerduty)
```

## Multi-Model Comparison

```python
"""Example: Compare drift across model versions."""

from sentinel.sdk import SentinelClient
from datetime import datetime, timedelta

client = SentinelClient("http://localhost:8000")

def compare_model_versions(model_name: str):
    """Compare drift across different versions of a model."""

    # Get all versions
    models, _ = client.list_models()
    versions = [m for m in models if m.name == model_name]
    versions.sort(key=lambda m: m.version)

    print(f"\nDrift Comparison: {model_name}")
    print("=" * 60)

    for model in versions:
        try:
            status = client.get_drift_status(model.id)
            report = client.trigger_drift_check(model.id)

            print(f"\nVersion {model.version}:")
            print(f"  Overall Score: {status['overall_score']:.4f}")
            print(f"  Status: {status['status']}")
            print(f"  Drifted Features: {len(report.drifted_features)}")

            if report.drifted_features:
                for feat in report.drifted_features[:3]:
                    result = next(
                        r for r in report.feature_results
                        if r.feature_name == feat
                    )
                    print(f"    - {feat}: {result.drift_score:.4f}")

        except Exception as e:
            print(f"\nVersion {model.version}: Error - {e}")


compare_model_versions("fraud-detector")
```

## Streaming Predictions with Kafka

```python
"""Example: Stream predictions from Kafka to Sentinel."""

import json
from kafka import KafkaConsumer
from sentinel.sdk import SentinelClient

client = SentinelClient("http://localhost:8000")

def stream_predictions():
    consumer = KafkaConsumer(
        "model-predictions",
        bootstrap_servers=["localhost:9092"],
        value_deserializer=lambda m: json.loads(m.decode("utf-8")),
        group_id="sentinel-consumer",
    )

    batch = []
    BATCH_SIZE = 100

    for message in consumer:
        prediction = message.value

        batch.append({
            "model_id": prediction["model_id"],
            "features": prediction["features"],
            "prediction": prediction["output"],
            "prediction_proba": prediction.get("probabilities"),
            "timestamp": prediction.get("timestamp"),
        })

        if len(batch) >= BATCH_SIZE:
            try:
                client.log_predictions_batch(batch)
                print(f"Logged batch of {len(batch)} predictions")
            except Exception as e:
                print(f"Error logging batch: {e}")
            finally:
                batch = []

    # Log remaining
    if batch:
        client.log_predictions_batch(batch)


stream_predictions()
```

## Automated Retraining Trigger

```python
"""Example: Trigger retraining when drift exceeds threshold."""

import subprocess
from sentinel.sdk import SentinelClient
from sentinel.core.types import DriftStatus

client = SentinelClient("http://localhost:8000")

def check_and_retrain(model_id: str, retrain_script: str):
    """Check drift and trigger retraining if needed."""

    report = client.trigger_drift_check(model_id)

    if report.overall_status == DriftStatus.CRITICAL:
        print(f"Critical drift detected! Score: {report.overall_score:.4f}")
        print(f"Drifted features: {report.drifted_features}")

        # Trigger retraining
        print("Triggering model retraining...")
        result = subprocess.run(
            ["python", retrain_script, "--model-id", model_id],
            capture_output=True,
            text=True,
        )

        if result.returncode == 0:
            print("Retraining completed successfully")
        else:
            print(f"Retraining failed: {result.stderr}")

    elif report.overall_status == DriftStatus.WARNING:
        print(f"Warning: Moderate drift detected. Score: {report.overall_score:.4f}")
        # Log for monitoring but don't retrain
    else:
        print(f"No significant drift. Score: {report.overall_score:.4f}")


# Run periodically (e.g., in a cron job)
check_and_retrain("model-id", "scripts/retrain_model.py")
```
