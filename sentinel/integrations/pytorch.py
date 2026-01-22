"""PyTorch integration for Sentinel.

This module provides seamless integration with PyTorch
models for automated monitoring.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable
from uuid import uuid4

import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class TrainingMetrics:
    """Training metrics for a step/epoch.

    Attributes:
        epoch: Current epoch.
        step: Current step.
        loss: Loss value.
        metrics: Additional metrics.
    """

    epoch: int
    step: int
    loss: float
    metrics: dict[str, float] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)


@dataclass
class InferenceRecord:
    """Record of model inference.

    Attributes:
        inference_id: Unique identifier.
        model_id: Model identifier.
        inputs: Input tensor info.
        outputs: Output tensor info.
        timestamp: Inference timestamp.
    """

    inference_id: str
    model_id: str
    inputs: dict[str, Any]
    outputs: dict[str, Any]
    timestamp: datetime = field(default_factory=datetime.utcnow)
    latency_ms: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


class PyTorchMonitor:
    """Monitor for PyTorch models.

    Tracks training metrics, inference predictions, and model
    performance for Sentinel monitoring.

    Example:
        ```python
        from sentinel.integrations.pytorch import PyTorchMonitor

        monitor = PyTorchMonitor(
            model_id="my-pytorch-model",
            sentinel_client=client,
        )

        # Track training
        for epoch in range(epochs):
            for batch in dataloader:
                loss = train_step(batch)
                monitor.log_training(epoch, step, loss)

        # Track inference
        with monitor.track_inference():
            output = model(input_tensor)
        ```
    """

    def __init__(
        self,
        model_id: str,
        sentinel_client: Any = None,
        feature_names: list[str] | None = None,
        track_gradients: bool = False,
        sample_rate: float = 1.0,
        batch_size: int = 100,
    ) -> None:
        """Initialize PyTorch monitor.

        Args:
            model_id: Model identifier in Sentinel.
            sentinel_client: Sentinel SDK client.
            feature_names: Names for input features.
            track_gradients: Whether to track gradient statistics.
            sample_rate: Fraction of inferences to track.
            batch_size: Batch size for sending to Sentinel.
        """
        self.model_id = model_id
        self.client = sentinel_client
        self.feature_names = feature_names
        self.track_gradients = track_gradients
        self.sample_rate = sample_rate
        self.batch_size = batch_size

        self._training_metrics: list[TrainingMetrics] = []
        self._inference_buffer: list[InferenceRecord] = []
        self._inference_count = 0
        self._hooks: list[Any] = []

    def log_training(
        self,
        epoch: int,
        step: int,
        loss: float,
        metrics: dict[str, float] | None = None,
    ) -> TrainingMetrics:
        """Log training metrics.

        Args:
            epoch: Current epoch.
            step: Current step within epoch.
            loss: Loss value.
            metrics: Additional metrics (accuracy, etc.).

        Returns:
            TrainingMetrics record.
        """
        record = TrainingMetrics(
            epoch=epoch,
            step=step,
            loss=loss,
            metrics=metrics or {},
        )
        self._training_metrics.append(record)

        if self.client and len(self._training_metrics) >= self.batch_size:
            self._flush_training_metrics()

        return record

    def log_inference(
        self,
        inputs: Any,
        outputs: Any,
        latency_ms: float | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> InferenceRecord | None:
        """Log an inference.

        Args:
            inputs: Input tensor or data.
            outputs: Output tensor or data.
            latency_ms: Inference latency.
            metadata: Additional metadata.

        Returns:
            InferenceRecord if tracked, None if sampled out.
        """
        self._inference_count += 1

        # Apply sampling
        if self.sample_rate < 1.0:
            if np.random.random() > self.sample_rate:
                return None

        record = InferenceRecord(
            inference_id=str(uuid4()),
            model_id=self.model_id,
            inputs=self._extract_tensor_info(inputs),
            outputs=self._extract_tensor_info(outputs),
            latency_ms=latency_ms,
            metadata=metadata or {},
        )

        self._inference_buffer.append(record)

        if len(self._inference_buffer) >= self.batch_size:
            self._flush_inference_buffer()

        return record

    def _extract_tensor_info(self, tensor: Any) -> dict[str, Any]:
        """Extract information from tensor.

        Args:
            tensor: PyTorch tensor or numpy array.

        Returns:
            Dictionary with tensor info.
        """
        try:
            # Try to import torch
            import torch

            if isinstance(tensor, torch.Tensor):
                tensor_np = tensor.detach().cpu().numpy()
            else:
                tensor_np = np.array(tensor)
        except ImportError:
            tensor_np = np.array(tensor)

        # For small tensors, include values
        if tensor_np.size <= 100:
            values = tensor_np.tolist()
        else:
            values = None

        return {
            "shape": list(tensor_np.shape),
            "dtype": str(tensor_np.dtype),
            "mean": float(tensor_np.mean()) if tensor_np.size > 0 else None,
            "std": float(tensor_np.std()) if tensor_np.size > 0 else None,
            "min": float(tensor_np.min()) if tensor_np.size > 0 else None,
            "max": float(tensor_np.max()) if tensor_np.size > 0 else None,
            "values": values,
        }

    def _flush_training_metrics(self) -> None:
        """Send training metrics to Sentinel."""
        if not self._training_metrics:
            return

        if self.client:
            try:
                metrics = [
                    {
                        "epoch": m.epoch,
                        "step": m.step,
                        "loss": m.loss,
                        "metrics": m.metrics,
                        "timestamp": m.timestamp.isoformat(),
                    }
                    for m in self._training_metrics
                ]
                self.client.log_training_metrics(self.model_id, metrics)
            except Exception as e:
                logger.error(f"Failed to send training metrics: {e}")

        self._training_metrics = []

    def _flush_inference_buffer(self) -> None:
        """Send inference records to Sentinel."""
        if not self._inference_buffer:
            return

        if self.client:
            try:
                records = [
                    {
                        "model_id": r.model_id,
                        "inputs": r.inputs,
                        "outputs": r.outputs,
                        "latency_ms": r.latency_ms,
                        "timestamp": r.timestamp.isoformat(),
                    }
                    for r in self._inference_buffer
                ]
                self.client.log_inferences(records)
            except Exception as e:
                logger.error(f"Failed to send inference records: {e}")

        self._inference_buffer = []

    def flush(self) -> None:
        """Flush all buffers."""
        self._flush_training_metrics()
        self._flush_inference_buffer()

    def track_inference(self) -> "InferenceContext":
        """Context manager for tracking inference.

        Returns:
            InferenceContext manager.

        Example:
            ```python
            with monitor.track_inference() as ctx:
                output = model(input)
            ctx.record  # Access the inference record
            ```
        """
        return InferenceContext(self)

    def register_hooks(self, model: Any) -> None:
        """Register forward hooks on model for automatic tracking.

        Args:
            model: PyTorch model.
        """
        try:
            import torch

            def forward_hook(
                module: Any,
                inputs: tuple[Any, ...],
                outputs: Any,
            ) -> None:
                self.log_inference(inputs[0] if inputs else None, outputs)

            hook = model.register_forward_hook(forward_hook)
            self._hooks.append(hook)

            logger.info(f"Registered forward hook on {type(model).__name__}")
        except ImportError:
            logger.warning("PyTorch not installed, cannot register hooks")

    def remove_hooks(self) -> None:
        """Remove registered hooks."""
        for hook in self._hooks:
            hook.remove()
        self._hooks = []

    def log_gradients(self, model: Any) -> dict[str, dict[str, float]]:
        """Log gradient statistics.

        Args:
            model: PyTorch model.

        Returns:
            Dictionary of gradient statistics per layer.
        """
        if not self.track_gradients:
            return {}

        try:
            import torch

            grad_stats = {}
            for name, param in model.named_parameters():
                if param.grad is not None:
                    grad = param.grad.detach().cpu().numpy()
                    grad_stats[name] = {
                        "mean": float(grad.mean()),
                        "std": float(grad.std()),
                        "norm": float(np.linalg.norm(grad)),
                    }

            if self.client:
                try:
                    self.client.log_gradient_stats(self.model_id, grad_stats)
                except Exception as e:
                    logger.error(f"Failed to log gradients: {e}")

            return grad_stats
        except ImportError:
            return {}

    def get_stats(self) -> dict[str, Any]:
        """Get monitoring statistics.

        Returns:
            Statistics dictionary.
        """
        return {
            "model_id": self.model_id,
            "total_inferences": self._inference_count,
            "training_metrics_buffered": len(self._training_metrics),
            "inference_buffer_size": len(self._inference_buffer),
            "sample_rate": self.sample_rate,
        }


class InferenceContext:
    """Context manager for tracking inference timing."""

    def __init__(self, monitor: PyTorchMonitor) -> None:
        """Initialize context.

        Args:
            monitor: PyTorch monitor.
        """
        self.monitor = monitor
        self.start_time: float | None = None
        self.record: InferenceRecord | None = None
        self._inputs: Any = None
        self._outputs: Any = None

    def __enter__(self) -> "InferenceContext":
        """Enter context, start timing."""
        import time

        self.start_time = time.perf_counter()
        return self

    def __exit__(
        self,
        exc_type: Any,
        exc_val: Any,
        exc_tb: Any,
    ) -> None:
        """Exit context, record inference."""
        import time

        if self.start_time is not None:
            latency_ms = (time.perf_counter() - self.start_time) * 1000

            if self._inputs is not None and self._outputs is not None:
                self.record = self.monitor.log_inference(
                    self._inputs,
                    self._outputs,
                    latency_ms=latency_ms,
                )

    def capture(self, inputs: Any, outputs: Any) -> None:
        """Capture inputs and outputs.

        Args:
            inputs: Model inputs.
            outputs: Model outputs.
        """
        self._inputs = inputs
        self._outputs = outputs


class SentinelCallback:
    """Callback for PyTorch Lightning training.

    Integrates with PyTorch Lightning's callback system
    for automatic training monitoring.

    Example:
        ```python
        from sentinel.integrations.pytorch import SentinelCallback

        callback = SentinelCallback(
            model_id="my-lightning-model",
            sentinel_client=client,
        )

        trainer = Trainer(callbacks=[callback])
        trainer.fit(model, dataloader)
        ```
    """

    def __init__(
        self,
        model_id: str,
        sentinel_client: Any = None,
        log_every_n_steps: int = 50,
        log_gradients: bool = False,
    ) -> None:
        """Initialize callback.

        Args:
            model_id: Model identifier.
            sentinel_client: Sentinel client.
            log_every_n_steps: Frequency of logging.
            log_gradients: Whether to log gradients.
        """
        self.monitor = PyTorchMonitor(
            model_id=model_id,
            sentinel_client=sentinel_client,
            track_gradients=log_gradients,
        )
        self.log_every_n_steps = log_every_n_steps
        self._step = 0

    def on_train_batch_end(
        self,
        trainer: Any,
        pl_module: Any,
        outputs: Any,
        batch: Any,
        batch_idx: int,
    ) -> None:
        """Called when training batch ends.

        Args:
            trainer: PyTorch Lightning trainer.
            pl_module: Lightning module.
            outputs: Batch outputs.
            batch: Current batch.
            batch_idx: Batch index.
        """
        self._step += 1

        if self._step % self.log_every_n_steps == 0:
            loss = outputs.get("loss", 0.0) if isinstance(outputs, dict) else float(outputs)

            # Extract additional metrics from trainer
            metrics = {}
            if hasattr(trainer, "callback_metrics"):
                for key, value in trainer.callback_metrics.items():
                    if key != "loss":
                        try:
                            metrics[key] = float(value)
                        except (TypeError, ValueError):
                            pass

            self.monitor.log_training(
                epoch=trainer.current_epoch,
                step=self._step,
                loss=float(loss),
                metrics=metrics,
            )

            if self.monitor.track_gradients:
                self.monitor.log_gradients(pl_module)

    def on_train_epoch_end(self, trainer: Any, pl_module: Any) -> None:
        """Called when training epoch ends.

        Args:
            trainer: PyTorch Lightning trainer.
            pl_module: Lightning module.
        """
        self.monitor.flush()

    def on_train_end(self, trainer: Any, pl_module: Any) -> None:
        """Called when training ends.

        Args:
            trainer: PyTorch Lightning trainer.
            pl_module: Lightning module.
        """
        self.monitor.flush()


def monitor_pytorch_model(
    model_id: str,
    sentinel_client: Any = None,
    sample_rate: float = 1.0,
) -> Callable[[Any], Any]:
    """Decorator to add monitoring to PyTorch model.

    Args:
        model_id: Model identifier.
        sentinel_client: Sentinel client.
        sample_rate: Sampling rate.

    Returns:
        Decorator function.

    Example:
        ```python
        @monitor_pytorch_model("my-model", client)
        class MyModel(nn.Module):
            def forward(self, x):
                return self.layers(x)
        ```
    """
    def decorator(model_class: type) -> type:
        monitor = PyTorchMonitor(
            model_id=model_id,
            sentinel_client=sentinel_client,
            sample_rate=sample_rate,
        )

        original_forward = model_class.forward

        def monitored_forward(self: Any, *args: Any, **kwargs: Any) -> Any:
            output = original_forward(self, *args, **kwargs)
            monitor.log_inference(args[0] if args else None, output)
            return output

        model_class.forward = monitored_forward
        model_class._sentinel_monitor = monitor

        return model_class

    return decorator
