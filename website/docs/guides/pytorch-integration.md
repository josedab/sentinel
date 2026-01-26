---
sidebar_position: 2
title: PyTorch Integration
description: Monitor PyTorch deep learning models with Sentinel.
---

# PyTorch Integration

This guide shows how to integrate Sentinel with PyTorch models for deep learning monitoring.

## Basic Setup

```python
import torch
import torch.nn as nn
import numpy as np
from sentinel.sdk import SentinelClient
from sentinel.core.models import Feature
from sentinel.core.types import DataType

# Initialize Sentinel
client = SentinelClient("http://localhost:8000")

# Define your PyTorch model
class FraudClassifier(nn.Module):
    def __init__(self, input_size: int, hidden_size: int = 64):
        super().__init__()
        self.fc1 = nn.Linear(input_size, hidden_size)
        self.fc2 = nn.Linear(hidden_size, hidden_size // 2)
        self.fc3 = nn.Linear(hidden_size // 2, 2)
        self.relu = nn.ReLU()
        self.softmax = nn.Softmax(dim=1)

    def forward(self, x):
        x = self.relu(self.fc1(x))
        x = self.relu(self.fc2(x))
        x = self.softmax(self.fc3(x))
        return x
```

## Register Model

```python
# Define features
feature_names = ["amount", "hour", "day_of_week", "merchant_category_encoded"]

features = [
    Feature(name="amount", data_type=DataType.NUMERIC),
    Feature(name="hour", data_type=DataType.NUMERIC),
    Feature(name="day_of_week", data_type=DataType.NUMERIC),
    Feature(name="merchant_category_encoded", data_type=DataType.NUMERIC),
]

# Register
sentinel_model = client.register_model(
    name="fraud-detector-pytorch",
    version="1.0.0",
    features=features,
    prediction_type="classification",
    description="PyTorch fraud detection neural network",
)
```

## Set Reference Data from Training

```python
# Assuming X_train is your training data
def compute_reference_stats(X_train: np.ndarray, feature_names: list[str]) -> dict:
    """Compute reference statistics from training data."""
    stats = {}
    for i, name in enumerate(feature_names):
        feature_data = X_train[:, i]
        stats[name] = {
            "mean": float(np.mean(feature_data)),
            "std": float(np.std(feature_data)),
            "min": float(np.min(feature_data)),
            "max": float(np.max(feature_data)),
            "median": float(np.median(feature_data)),
        }
    return stats

# Compute and set
reference_stats = compute_reference_stats(X_train, feature_names)
client.set_reference_data(
    model_id=sentinel_model.id,
    feature_statistics=reference_stats,
    n_samples=len(X_train),
)
```

## Create Monitored Predictor

```python
class MonitoredPredictor:
    """PyTorch model wrapper with Sentinel monitoring."""

    def __init__(
        self,
        model: nn.Module,
        sentinel_client: SentinelClient,
        sentinel_model_id: str,
        feature_names: list[str],
        device: str = "cpu",
    ):
        self.model = model.to(device)
        self.model.eval()
        self.client = sentinel_client
        self.model_id = sentinel_model_id
        self.feature_names = feature_names
        self.device = device

    @torch.no_grad()
    def predict(self, features: dict) -> dict:
        """Make prediction and log to Sentinel."""
        # Convert to tensor
        X = torch.tensor(
            [[features[name] for name in self.feature_names]],
            dtype=torch.float32,
            device=self.device,
        )

        # Get prediction
        output = self.model(X)
        probabilities = output.cpu().numpy()[0].tolist()
        prediction = int(torch.argmax(output, dim=1).item())

        # Log to Sentinel
        self.client.log_prediction(
            model_id=self.model_id,
            features=features,
            prediction=prediction,
            prediction_proba=probabilities,
        )

        return {
            "prediction": prediction,
            "probability": probabilities[1],
            "label": "fraud" if prediction == 1 else "legitimate",
        }

    @torch.no_grad()
    def predict_batch(self, features_list: list[dict]) -> list[dict]:
        """Batch prediction with logging."""
        # Convert to tensor
        X = torch.tensor(
            [[f[name] for name in self.feature_names] for f in features_list],
            dtype=torch.float32,
            device=self.device,
        )

        # Get predictions
        outputs = self.model(X)
        probabilities = outputs.cpu().numpy().tolist()
        predictions = torch.argmax(outputs, dim=1).cpu().numpy().tolist()

        # Prepare for Sentinel
        sentinel_predictions = [
            {
                "features": features,
                "prediction": pred,
                "prediction_proba": proba,
            }
            for features, pred, proba in zip(features_list, predictions, probabilities)
        ]

        # Batch log
        self.client.log_predictions_batch(
            model_id=self.model_id,
            predictions=sentinel_predictions,
        )

        return [
            {"prediction": p, "probability": prob[1]}
            for p, prob in zip(predictions, probabilities)
        ]

# Usage
model = FraudClassifier(input_size=4)
model.load_state_dict(torch.load("model.pth"))

predictor = MonitoredPredictor(
    model=model,
    sentinel_client=client,
    sentinel_model_id=sentinel_model.id,
    feature_names=feature_names,
)

result = predictor.predict({
    "amount": 150.0,
    "hour": 14,
    "day_of_week": 3,
    "merchant_category_encoded": 5,
})
```

## Integration with PyTorch Lightning

```python
import pytorch_lightning as pl
from sentinel.sdk import SentinelClient

class SentinelCallback(pl.Callback):
    """Log predictions during validation/test."""

    def __init__(self, client: SentinelClient, model_id: str, feature_names: list[str]):
        self.client = client
        self.model_id = model_id
        self.feature_names = feature_names

    def on_test_batch_end(self, trainer, pl_module, outputs, batch, batch_idx):
        X, y = batch
        predictions = outputs["predictions"]
        probabilities = outputs["probabilities"]

        # Convert batch to Sentinel format
        batch_predictions = []
        for i in range(len(predictions)):
            features = {
                name: float(X[i, j])
                for j, name in enumerate(self.feature_names)
            }
            batch_predictions.append({
                "features": features,
                "prediction": int(predictions[i]),
                "prediction_proba": probabilities[i].tolist(),
            })

        self.client.log_predictions_batch(
            model_id=self.model_id,
            predictions=batch_predictions,
        )

# Use with Lightning
trainer = pl.Trainer(
    callbacks=[
        SentinelCallback(client, sentinel_model.id, feature_names)
    ]
)
```

## GPU Optimization

For high-throughput inference:

```python
class GPUMonitoredPredictor:
    """Optimized predictor for GPU inference."""

    def __init__(self, model: nn.Module, client: SentinelClient, model_id: str, feature_names: list[str]):
        self.model = model.cuda()
        self.model.eval()
        self.client = client
        self.model_id = model_id
        self.feature_names = feature_names
        self.batch_buffer = []
        self.buffer_size = 100

    @torch.no_grad()
    def predict(self, features: dict) -> dict:
        # Add to buffer
        self.batch_buffer.append(features)

        # Quick single prediction
        X = torch.tensor(
            [[features[name] for name in self.feature_names]],
            dtype=torch.float32,
            device="cuda",
        )
        output = self.model(X)
        prediction = int(torch.argmax(output).item())
        proba = output[0].cpu().tolist()

        # Flush buffer when full
        if len(self.batch_buffer) >= self.buffer_size:
            self._flush_buffer()

        return {"prediction": prediction, "probability": proba[1]}

    def _flush_buffer(self):
        if not self.batch_buffer:
            return

        # Batch log to Sentinel (async-friendly)
        predictions = []
        for features in self.batch_buffer:
            X = torch.tensor(
                [[features[name] for name in self.feature_names]],
                dtype=torch.float32,
                device="cuda",
            )
            output = self.model(X)
            predictions.append({
                "features": features,
                "prediction": int(torch.argmax(output).item()),
                "prediction_proba": output[0].cpu().tolist(),
            })

        self.client.log_predictions_batch(self.model_id, predictions)
        self.batch_buffer = []

    def close(self):
        """Flush remaining predictions."""
        self._flush_buffer()
```

## TorchServe Integration

For models served with TorchServe:

```python
# handler.py for TorchServe
import torch
from ts.torch_handler.base_handler import BaseHandler
from sentinel.sdk import SentinelClient

class SentinelHandler(BaseHandler):
    def __init__(self):
        super().__init__()
        self.sentinel = None
        self.model_id = None

    def initialize(self, context):
        super().initialize(context)

        # Initialize Sentinel
        self.sentinel = SentinelClient(
            base_url=context.system_properties.get("SENTINEL_URL", "http://localhost:8000")
        )
        self.model_id = context.system_properties.get("SENTINEL_MODEL_ID")

    def postprocess(self, data):
        # Log predictions
        for item in data:
            self.sentinel.log_prediction(
                model_id=self.model_id,
                features=item["input_features"],
                prediction=item["prediction"],
                prediction_proba=item["probabilities"],
            )

        return data
```

## Monitoring Embedding Drift

For models with embedding layers:

```python
class EmbeddingMonitor:
    """Monitor embedding space for drift."""

    def __init__(self, model: nn.Module, sentinel_client: SentinelClient, model_id: str):
        self.model = model
        self.client = sentinel_client
        self.model_id = model_id

    @torch.no_grad()
    def get_embeddings(self, X: torch.Tensor) -> np.ndarray:
        """Extract embeddings from intermediate layer."""
        # Hook to capture intermediate output
        embeddings = []

        def hook(module, input, output):
            embeddings.append(output.cpu().numpy())

        handle = self.model.embedding_layer.register_forward_hook(hook)
        _ = self.model(X)
        handle.remove()

        return embeddings[0]

    def log_embedding_stats(self, X: torch.Tensor):
        """Log embedding statistics for drift monitoring."""
        embeddings = self.get_embeddings(X)

        # Compute statistics per embedding dimension
        stats = {}
        for i in range(embeddings.shape[1]):
            stats[f"embedding_dim_{i}"] = {
                "mean": float(np.mean(embeddings[:, i])),
                "std": float(np.std(embeddings[:, i])),
            }

        # Log as custom metrics
        self.client.log_metrics(
            model_id=self.model_id,
            metrics=stats,
        )
```

## Complete Example

```python
"""Complete PyTorch + Sentinel integration."""

import torch
import torch.nn as nn
import numpy as np
from sentinel.sdk import SentinelClient
from sentinel.core.models import Feature
from sentinel.core.types import DataType


class FraudNet(nn.Module):
    def __init__(self, input_size: int):
        super().__init__()
        self.layers = nn.Sequential(
            nn.Linear(input_size, 64),
            nn.ReLU(),
            nn.Dropout(0.3),
            nn.Linear(64, 32),
            nn.ReLU(),
            nn.Linear(32, 2),
            nn.Softmax(dim=1),
        )

    def forward(self, x):
        return self.layers(x)


def main():
    # Setup
    client = SentinelClient("http://localhost:8000")
    feature_names = ["amount", "hour", "day_of_week", "category"]

    # Register model
    model = client.register_model(
        name="fraud-pytorch",
        version="1.0.0",
        features=[Feature(name=n, data_type=DataType.NUMERIC) for n in feature_names],
    )

    # Load trained model
    net = FraudNet(input_size=4)
    net.load_state_dict(torch.load("fraud_model.pth"))
    net.eval()

    # Set reference from training data
    X_train = np.load("X_train.npy")
    client.set_reference_data(
        model_id=model.id,
        feature_statistics={
            name: {"mean": float(X_train[:, i].mean()), "std": float(X_train[:, i].std())}
            for i, name in enumerate(feature_names)
        },
        n_samples=len(X_train),
    )

    # Monitored prediction function
    @torch.no_grad()
    def predict(features: dict) -> dict:
        X = torch.tensor(
            [[features[n] for n in feature_names]],
            dtype=torch.float32,
        )
        output = net(X)
        pred = int(torch.argmax(output).item())
        proba = output[0].tolist()

        client.log_prediction(
            model_id=model.id,
            features=features,
            prediction=pred,
            prediction_proba=proba,
        )

        return {"prediction": pred, "probability": proba[1]}

    # Test
    result = predict({"amount": 100.0, "hour": 10, "day_of_week": 2, "category": 3})
    print(f"Prediction: {result}")

    # Check drift
    status = client.get_drift_status(model.id)
    print(f"Drift status: {status['status']}")


if __name__ == "__main__":
    main()
```

## PyTorchMonitor Class

For comprehensive monitoring, use the `PyTorchMonitor` class:

```python
from sentinel.integrations.pytorch import PyTorchMonitor

# Create monitor
monitor = PyTorchMonitor(
    model_id="fraud-detector-pytorch",
    sentinel_client=client,
    feature_names=["amount", "hour", "day_of_week", "category"],
    track_gradients=True,  # Enable gradient tracking
    sample_rate=0.1,       # Log 10% of inferences
    batch_size=100,        # Buffer size before sending
)

# Use during training
for epoch in range(num_epochs):
    for batch_idx, (data, target) in enumerate(train_loader):
        optimizer.zero_grad()
        output = model(data)
        loss = criterion(output, target)
        loss.backward()
        optimizer.step()

        # Log training metrics
        monitor.log_training(
            epoch=epoch,
            step=batch_idx,
            loss=loss.item(),
            metrics={"accuracy": accuracy},
        )

        # Log gradient statistics (if track_gradients=True)
        grad_stats = monitor.log_gradients(model)

# Flush remaining data
monitor.flush()

# Get statistics
stats = monitor.get_stats()
print(f"Total inferences: {stats['total_inferences']}")
```

### Configuration Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `model_id` | str | required | Model identifier in Sentinel |
| `sentinel_client` | SentinelClient | None | Sentinel SDK client |
| `feature_names` | list[str] | None | Names for input features |
| `track_gradients` | bool | False | Track gradient statistics |
| `sample_rate` | float | 1.0 | Fraction of inferences to track |
| `batch_size` | int | 100 | Batch size for sending to Sentinel |

## InferenceContext

Use the context manager for precise inference timing:

```python
from sentinel.integrations.pytorch import PyTorchMonitor

monitor = PyTorchMonitor(
    model_id="my-model",
    sentinel_client=client,
)

# Track inference with automatic timing
with monitor.track_inference() as ctx:
    # Prepare input
    input_tensor = torch.tensor([[1.0, 2.0, 3.0]])

    # Run inference
    output = model(input_tensor)

    # Capture inputs/outputs for logging
    ctx.capture(input_tensor, output)

# Access the inference record
if ctx.record:
    print(f"Latency: {ctx.record.latency_ms:.2f}ms")
    print(f"Input shape: {ctx.record.inputs['shape']}")
    print(f"Output shape: {ctx.record.outputs['shape']}")
```

## Automatic Hook-Based Monitoring

Register forward hooks for automatic inference tracking:

```python
# Register hooks on the model
monitor.register_hooks(model)

# Now all forward passes are automatically tracked
for batch in dataloader:
    output = model(batch)  # Automatically logged via hooks

# Remove hooks when done
monitor.remove_hooks()
```

This is useful for monitoring models in complex pipelines where you can't easily wrap the forward call.

## Gradient Monitoring

Track gradient statistics during training:

```python
monitor = PyTorchMonitor(
    model_id="my-model",
    sentinel_client=client,
    track_gradients=True,
)

for epoch in range(epochs):
    for batch in dataloader:
        loss = train_step(model, batch)
        loss.backward()

        # Log gradient stats after backward pass
        grad_stats = monitor.log_gradients(model)

        # grad_stats contains per-layer statistics:
        # {
        #     "layer1.weight": {"mean": 0.001, "std": 0.05, "norm": 2.3},
        #     "layer1.bias": {"mean": 0.0002, "std": 0.01, "norm": 0.5},
        #     ...
        # }

        optimizer.step()
```

## Log Inference Manually

For fine-grained control:

```python
import time

# Manual inference logging
start = time.perf_counter()
output = model(input_tensor)
latency_ms = (time.perf_counter() - start) * 1000

record = monitor.log_inference(
    inputs=input_tensor,
    outputs=output,
    latency_ms=latency_ms,
    metadata={
        "batch_id": "batch-123",
        "request_source": "api",
    },
)

if record:  # None if sampled out
    print(f"Logged inference: {record.inference_id}")
```

## SentinelCallback for PyTorch Lightning

The `SentinelCallback` integrates with PyTorch Lightning's training loop:

```python
from sentinel.integrations.pytorch import SentinelCallback

# Create callback with all options
callback = SentinelCallback(
    model_id="lightning-model",
    sentinel_client=client,
    log_every_n_steps=50,   # Log every 50 training steps
    log_gradients=True,     # Also log gradient statistics
)

# Use with Lightning Trainer
trainer = pl.Trainer(
    max_epochs=10,
    callbacks=[callback],
)

trainer.fit(model, train_dataloader)
```

### Callback Events

The callback handles these events:
- `on_train_batch_end` - Logs training metrics (loss, custom metrics)
- `on_train_epoch_end` - Flushes buffered data
- `on_train_end` - Final flush

## monitor_pytorch_model Decorator

Automatically add monitoring to a model class:

```python
from sentinel.integrations.pytorch import monitor_pytorch_model

@monitor_pytorch_model(
    model_id="fraud-net",
    sentinel_client=client,
    sample_rate=0.5,
)
class FraudNet(nn.Module):
    def __init__(self):
        super().__init__()
        self.layers = nn.Sequential(
            nn.Linear(4, 64),
            nn.ReLU(),
            nn.Linear(64, 2),
        )

    def forward(self, x):
        return self.layers(x)

# Every forward call is automatically monitored
model = FraudNet()
output = model(input_tensor)  # Automatically tracked

# Access the monitor if needed
model._sentinel_monitor.get_stats()
```

## Data Classes

### TrainingMetrics

Returned when logging training metrics:

```python
from sentinel.integrations.pytorch import TrainingMetrics

record: TrainingMetrics = monitor.log_training(epoch=1, step=100, loss=0.5)
print(f"Epoch: {record.epoch}")
print(f"Step: {record.step}")
print(f"Loss: {record.loss}")
print(f"Metrics: {record.metrics}")
print(f"Timestamp: {record.timestamp}")
```

### InferenceRecord

Returned when logging inferences:

```python
from sentinel.integrations.pytorch import InferenceRecord

record: InferenceRecord = monitor.log_inference(inputs, outputs)
if record:
    print(f"ID: {record.inference_id}")
    print(f"Inputs: {record.inputs}")  # Contains shape, dtype, mean, std, min, max
    print(f"Outputs: {record.outputs}")
    print(f"Latency: {record.latency_ms}ms")
```

## High-Volume Inference

For high-throughput production systems:

```python
# Use low sample rate
monitor = PyTorchMonitor(
    model_id="high-volume-model",
    sentinel_client=client,
    sample_rate=0.01,  # Log only 1% of inferences
    batch_size=500,    # Larger batches for efficiency
)

# Or use async client for non-blocking logging
from sentinel.sdk import AsyncSentinelClient

async_client = AsyncSentinelClient("http://localhost:8000")
monitor = PyTorchMonitor(
    model_id="async-model",
    sentinel_client=async_client,
    sample_rate=0.1,
)
```

## Next Steps

- [MLflow Integration](/docs/guides/mlflow-integration) - Model registry integration
- [Prometheus/Grafana](/docs/guides/prometheus-grafana) - Metrics dashboards
- [Production Deployment](/docs/guides/production-deployment) - Best practices
