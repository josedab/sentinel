"""Shared fixtures for benchmarks."""

import numpy as np
import pytest


@pytest.fixture
def small_data():
    """Small dataset (100 samples) for quick benchmarks."""
    np.random.seed(42)
    return np.random.randn(100)


@pytest.fixture
def medium_data():
    """Medium dataset (10,000 samples) for typical workloads."""
    np.random.seed(42)
    return np.random.randn(10_000)


@pytest.fixture
def large_data():
    """Large dataset (100,000 samples) for stress testing."""
    np.random.seed(42)
    return np.random.randn(100_000)


@pytest.fixture
def xlarge_data():
    """Extra large dataset (1,000,000 samples) for maximum stress."""
    np.random.seed(42)
    return np.random.randn(1_000_000)


@pytest.fixture
def categorical_small():
    """Small categorical dataset."""
    np.random.seed(42)
    categories = ["A", "B", "C", "D", "E"]
    return np.random.choice(categories, size=100)


@pytest.fixture
def categorical_medium():
    """Medium categorical dataset."""
    np.random.seed(42)
    categories = ["A", "B", "C", "D", "E"]
    return np.random.choice(categories, size=10_000)


@pytest.fixture
def categorical_large():
    """Large categorical dataset with many categories."""
    np.random.seed(42)
    categories = [f"cat_{i}" for i in range(50)]
    return np.random.choice(categories, size=100_000)


@pytest.fixture
def drifted_data(medium_data):
    """Medium dataset with synthetic drift (shifted mean)."""
    return medium_data + 2.0  # Shift by 2 standard deviations
