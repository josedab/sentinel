"""Pytest fixtures for Sentinel tests."""

import asyncio
from datetime import datetime, timedelta
from typing import AsyncGenerator, Generator

import numpy as np
import pytest
import pytest_asyncio

from sentinel.core.config import SentinelConfig, reset_config, set_config
from sentinel.core.models import Feature, ModelConfig, Prediction
from sentinel.core.types import DataType
from sentinel.storage.memory import MemoryStorage
from sentinel.storage.sqlite import SQLiteStorage


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create event loop for async tests."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def config() -> Generator[SentinelConfig, None, None]:
    """Provide test configuration."""
    cfg = SentinelConfig(
        log_level="DEBUG",
        debug=True,
    )
    set_config(cfg)
    yield cfg
    reset_config()


@pytest_asyncio.fixture
async def memory_storage() -> AsyncGenerator[MemoryStorage, None]:
    """Provide in-memory storage for tests."""
    storage = MemoryStorage()
    await storage.initialize()
    yield storage
    await storage.close()


@pytest_asyncio.fixture
async def sqlite_storage(tmp_path: str) -> AsyncGenerator[SQLiteStorage, None]:
    """Provide SQLite storage for tests."""
    import tempfile
    import os

    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "test.db")
        storage = SQLiteStorage(db_path=db_path)
        await storage.initialize()
        yield storage
        await storage.close()


@pytest.fixture
def sample_features() -> list[Feature]:
    """Provide sample feature definitions."""
    return [
        Feature(name="age", data_type=DataType.NUMERIC, importance=0.8),
        Feature(name="income", data_type=DataType.NUMERIC, importance=0.9),
        Feature(name="category", data_type=DataType.CATEGORICAL, importance=0.5),
    ]


@pytest.fixture
def sample_model_config(sample_features: list[Feature]) -> ModelConfig:
    """Provide sample model configuration."""
    return ModelConfig(
        name="test-model",
        version="1.0.0",
        description="Test model for unit tests",
        features=sample_features,
        prediction_type="classification",
        min_samples_for_drift=10,
    )


@pytest.fixture
def reference_numeric_data() -> np.ndarray:
    """Provide reference numeric distribution (normal)."""
    np.random.seed(42)
    return np.random.normal(loc=0, scale=1, size=1000)


@pytest.fixture
def current_numeric_data_no_drift() -> np.ndarray:
    """Provide current numeric data with no drift."""
    np.random.seed(43)
    return np.random.normal(loc=0, scale=1, size=1000)


@pytest.fixture
def current_numeric_data_with_drift() -> np.ndarray:
    """Provide current numeric data with significant drift."""
    np.random.seed(44)
    # Shifted mean and different variance
    return np.random.normal(loc=2, scale=1.5, size=1000)


@pytest.fixture
def reference_categorical_data() -> np.ndarray:
    """Provide reference categorical distribution."""
    np.random.seed(42)
    categories = ["A", "B", "C", "D"]
    probs = [0.4, 0.3, 0.2, 0.1]
    return np.random.choice(categories, size=10000, p=probs)


@pytest.fixture
def current_categorical_data_no_drift() -> np.ndarray:
    """Provide current categorical data with no drift (same seed = same data)."""
    np.random.seed(42)  # Same seed produces identical distribution
    categories = ["A", "B", "C", "D"]
    probs = [0.4, 0.3, 0.2, 0.1]
    return np.random.choice(categories, size=10000, p=probs)


@pytest.fixture
def current_categorical_data_with_drift() -> np.ndarray:
    """Provide current categorical data with significant drift."""
    np.random.seed(44)
    categories = ["A", "B", "C", "D"]
    # Different distribution
    probs = [0.1, 0.1, 0.3, 0.5]
    return np.random.choice(categories, size=5000, p=probs)


@pytest.fixture
def sample_predictions(sample_model_config: ModelConfig) -> list[Prediction]:
    """Provide sample predictions for testing."""
    predictions = []
    base_time = datetime.utcnow() - timedelta(hours=1)

    np.random.seed(42)

    for i in range(100):
        pred = Prediction(
            model_id=sample_model_config.id,
            timestamp=base_time + timedelta(minutes=i),
            features={
                "age": float(np.random.randint(18, 80)),
                "income": float(np.random.randint(20000, 200000)),
                "category": np.random.choice(["A", "B", "C"]),
            },
            prediction=int(np.random.randint(0, 2)),
            prediction_proba=[0.3, 0.7] if np.random.random() > 0.5 else [0.7, 0.3],
        )
        predictions.append(pred)

    return predictions
