"""ML Framework integrations for Sentinel.

This module provides native integrations with popular
ML frameworks for seamless monitoring setup.
"""

from sentinel.integrations.sklearn import (
    SklearnMonitor,
    SklearnModelWrapper,
    monitor_sklearn_model,
)
from sentinel.integrations.pytorch import (
    PyTorchMonitor,
    SentinelCallback,
    monitor_pytorch_model,
)
from sentinel.integrations.tensorflow import (
    TensorFlowMonitor,
    SentinelKerasCallback,
    monitor_tensorflow_model,
)

__all__ = [
    # Scikit-learn
    "SklearnMonitor",
    "SklearnModelWrapper",
    "monitor_sklearn_model",
    # PyTorch
    "PyTorchMonitor",
    "SentinelCallback",
    "monitor_pytorch_model",
    # TensorFlow
    "TensorFlowMonitor",
    "SentinelKerasCallback",
    "monitor_tensorflow_model",
]

# MLflow integration (optional dependency)
try:
    from sentinel.integrations.mlflow import (
        MLflowIntegration,
        MLflowModelMonitor,
        MLflowModelWrapper,
        SentinelMLflowCallback,
        load_monitored_model,
    )

    __all__.extend([
        "MLflowIntegration",
        "MLflowModelMonitor",
        "MLflowModelWrapper",
        "SentinelMLflowCallback",
        "load_monitored_model",
    ])
except ImportError:
    # MLflow not installed
    pass
