"""Benchmarks for storage operations.

Run with: pytest benchmarks/ --benchmark-only
"""

import asyncio
from datetime import datetime
from uuid import uuid4

import numpy as np
import pytest

from sentinel.core.models import Feature, ModelConfig, Prediction
from sentinel.core.types import DataType
from sentinel.storage.memory import MemoryStorage
from sentinel.storage.sqlite import SQLiteStorage


def run_async(coro):
    """Helper to run async code in sync benchmark."""
    return asyncio.get_event_loop().run_until_complete(coro)


@pytest.fixture
def sample_model():
    """Create a sample model configuration."""
    return ModelConfig(
        id=str(uuid4()),
        name="benchmark-model",
        version="1.0.0",
        features=[
            Feature(name="feature_1", data_type=DataType.NUMERIC),
            Feature(name="feature_2", data_type=DataType.NUMERIC),
            Feature(name="feature_3", data_type=DataType.CATEGORICAL),
        ],
        prediction_type="classification",
    )


@pytest.fixture
def sample_predictions(sample_model):
    """Generate sample predictions for benchmarking."""
    predictions = []
    for _ in range(1000):
        predictions.append(
            Prediction(
                id=str(uuid4()),
                model_id=sample_model.id,
                features={
                    "feature_1": float(np.random.randn()),
                    "feature_2": float(np.random.randn()),
                    "feature_3": np.random.choice(["A", "B", "C"]),
                },
                prediction=np.random.choice([0, 1]),
                prediction_proba=[0.3, 0.7],
                timestamp=datetime.now(),
            )
        )
    return predictions


class TestMemoryStorageBenchmarks:
    """Benchmarks for in-memory storage."""

    def test_save_model(self, benchmark, sample_model):
        """Benchmark model save operation."""
        storage = MemoryStorage()

        def save():
            model = ModelConfig(
                id=str(uuid4()),
                name="test",
                version="1.0.0",
                features=[],
                prediction_type="classification",
            )
            run_async(storage.save_model(model))

        benchmark(save)

    def test_save_prediction(self, benchmark, sample_model):
        """Benchmark single prediction save."""
        storage = MemoryStorage()
        run_async(storage.save_model(sample_model))

        def save():
            prediction = Prediction(
                id=str(uuid4()),
                model_id=sample_model.id,
                features={"feature_1": 1.0},
                prediction=1,
                timestamp=datetime.now(),
            )
            run_async(storage.save_prediction(prediction))

        benchmark(save)

    def test_save_predictions_batch(self, benchmark, sample_model, sample_predictions):
        """Benchmark batch prediction save."""
        storage = MemoryStorage()
        run_async(storage.save_model(sample_model))

        def save_batch():
            for pred in sample_predictions[:100]:
                run_async(storage.save_prediction(pred))

        benchmark(save_batch)

    def test_get_predictions(self, benchmark, sample_model, sample_predictions):
        """Benchmark prediction retrieval."""
        storage = MemoryStorage()
        run_async(storage.save_model(sample_model))
        for pred in sample_predictions:
            run_async(storage.save_prediction(pred))

        def get():
            return run_async(storage.get_predictions(sample_model.id, limit=100))

        benchmark(get)


class TestSQLiteStorageBenchmarks:
    """Benchmarks for SQLite storage."""

    @pytest.fixture
    def sqlite_storage(self, tmp_path):
        """Create a temporary SQLite storage."""
        db_path = tmp_path / "benchmark.db"
        storage = SQLiteStorage(str(db_path))
        run_async(storage.initialize())
        return storage

    def test_save_model(self, benchmark, sqlite_storage):
        """Benchmark model save to SQLite."""

        def save():
            model = ModelConfig(
                id=str(uuid4()),
                name="test",
                version="1.0.0",
                features=[],
                prediction_type="classification",
            )
            run_async(sqlite_storage.save_model(model))

        benchmark(save)

    def test_save_prediction(self, benchmark, sqlite_storage, sample_model):
        """Benchmark single prediction save to SQLite."""
        run_async(sqlite_storage.save_model(sample_model))

        def save():
            prediction = Prediction(
                id=str(uuid4()),
                model_id=sample_model.id,
                features={"feature_1": 1.0},
                prediction=1,
                timestamp=datetime.now(),
            )
            run_async(sqlite_storage.save_prediction(prediction))

        benchmark(save)

    def test_get_predictions_with_index(
        self, benchmark, sqlite_storage, sample_model, sample_predictions
    ):
        """Benchmark indexed prediction retrieval from SQLite."""
        run_async(sqlite_storage.save_model(sample_model))
        for pred in sample_predictions:
            run_async(sqlite_storage.save_prediction(pred))

        def get():
            return run_async(sqlite_storage.get_predictions(sample_model.id, limit=100))

        benchmark(get)
