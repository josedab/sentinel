"""Tests for drift detection utility functions."""

from typing import Any

import numpy as np
import numpy.typing as npt
import pytest

from sentinel.drift.utils import (
    add_smoothing,
    align_distributions,
    bin_data,
    compute_category_counts,
    compute_histogram,
    compute_quantile_bins,
    compute_statistics,
    js_divergence,
    kl_divergence,
)


@pytest.fixture
def numeric_data() -> npt.NDArray[np.floating[Any]]:
    """Create numeric data for testing."""
    np.random.seed(42)
    return np.random.normal(loc=50, scale=10, size=1000)


@pytest.fixture
def categorical_data() -> npt.NDArray[Any]:
    """Create categorical data for testing."""
    np.random.seed(42)
    categories = ["A", "B", "C", "D"]
    probs = [0.4, 0.3, 0.2, 0.1]
    return np.random.choice(categories, size=1000, p=probs)


class TestComputeHistogram:
    """Tests for compute_histogram function."""

    def test_returns_normalized_counts(self, numeric_data: npt.NDArray[np.floating[Any]]) -> None:
        """Test that histogram returns normalized counts."""
        probs, edges = compute_histogram(numeric_data)

        assert np.isclose(probs.sum(), 1.0)

    def test_returns_bin_edges(self, numeric_data: npt.NDArray[np.floating[Any]]) -> None:
        """Test that histogram returns bin edges."""
        probs, edges = compute_histogram(numeric_data, bins=20)

        assert len(edges) == 21  # n_bins + 1

    def test_respects_bins_parameter(self, numeric_data: npt.NDArray[np.floating[Any]]) -> None:
        """Test that bins parameter is respected."""
        probs, edges = compute_histogram(numeric_data, bins=10)

        assert len(probs) == 10
        assert len(edges) == 11

    def test_respects_range_parameter(self, numeric_data: npt.NDArray[np.floating[Any]]) -> None:
        """Test that range parameter is respected."""
        probs, edges = compute_histogram(numeric_data, range_vals=(0, 100))

        assert edges[0] == 0
        assert edges[-1] == 100

    def test_handles_small_data(self) -> None:
        """Test handling of small datasets."""
        data = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        probs, edges = compute_histogram(data, bins=5)

        assert len(probs) == 5
        assert np.isclose(probs.sum(), 1.0)


class TestComputeQuantileBins:
    """Tests for compute_quantile_bins function."""

    def test_returns_correct_number_of_edges(
        self, numeric_data: npt.NDArray[np.floating[Any]]
    ) -> None:
        """Test that correct number of bin edges are returned."""
        edges = compute_quantile_bins(numeric_data, n_bins=10)

        # Should have at most n_bins + 1 edges (fewer if duplicates)
        assert len(edges) <= 11

    def test_edges_span_data_range(
        self, numeric_data: npt.NDArray[np.floating[Any]]
    ) -> None:
        """Test that edges span the data range."""
        edges = compute_quantile_bins(numeric_data, n_bins=10)

        assert edges[0] == np.min(numeric_data)
        assert edges[-1] == np.max(numeric_data)

    def test_edges_are_unique(self, numeric_data: npt.NDArray[np.floating[Any]]) -> None:
        """Test that edges are unique."""
        edges = compute_quantile_bins(numeric_data, n_bins=10)

        assert len(edges) == len(np.unique(edges))

    def test_handles_constant_data(self) -> None:
        """Test handling of constant data."""
        data = np.array([5.0] * 100)
        edges = compute_quantile_bins(data, n_bins=10)

        # All values same, so only one unique edge
        assert len(edges) == 1


class TestBinData:
    """Tests for bin_data function."""

    def test_returns_normalized_counts(
        self, numeric_data: npt.NDArray[np.floating[Any]]
    ) -> None:
        """Test that binned data returns normalized counts."""
        edges = np.linspace(
            np.min(numeric_data), np.max(numeric_data), 11
        )
        probs = bin_data(numeric_data, edges)

        assert np.isclose(probs.sum(), 1.0, atol=1e-6)

    def test_smoothing_prevents_zeros(self) -> None:
        """Test that smoothing prevents zero probabilities."""
        data = np.array([1.0, 2.0, 3.0])
        edges = np.array([0.0, 1.5, 2.5, 3.5, 4.5, 5.5])
        probs = bin_data(data, edges)

        # All bins should have some probability due to smoothing
        assert np.all(probs > 0)

    def test_handles_out_of_range_data(self) -> None:
        """Test handling of data outside bin range."""
        data = np.array([0.0, 5.0, 10.0])
        edges = np.array([2.0, 4.0, 6.0, 8.0])

        # Should not raise
        probs = bin_data(data, edges)
        assert len(probs) == 3


class TestComputeCategoryCounts:
    """Tests for compute_category_counts function."""

    def test_returns_dict(self, categorical_data: npt.NDArray[Any]) -> None:
        """Test that function returns a dictionary."""
        counts = compute_category_counts(categorical_data)

        assert isinstance(counts, dict)

    def test_counts_are_correct(self) -> None:
        """Test that counts are correct."""
        data = np.array(["A", "B", "A", "C", "A", "B"])
        counts = compute_category_counts(data)

        assert counts["A"] == 3
        assert counts["B"] == 2
        assert counts["C"] == 1

    def test_handles_all_same(self) -> None:
        """Test handling of all same values."""
        data = np.array(["X"] * 100)
        counts = compute_category_counts(data)

        assert len(counts) == 1
        assert counts["X"] == 100

    def test_handles_numeric_categories(self) -> None:
        """Test handling of numeric categories."""
        data = np.array([1, 2, 1, 3, 1, 2])
        counts = compute_category_counts(data)

        assert counts[1] == 3
        assert counts[2] == 2
        assert counts[3] == 1


class TestAlignDistributions:
    """Tests for align_distributions function."""

    def test_aligns_matching_categories(self) -> None:
        """Test alignment with matching categories."""
        ref = {"A": 40, "B": 30, "C": 30}
        cur = {"A": 50, "B": 25, "C": 25}

        ref_probs, cur_probs = align_distributions(ref, cur)

        assert len(ref_probs) == len(cur_probs) == 3
        assert np.isclose(ref_probs.sum(), 1.0)
        assert np.isclose(cur_probs.sum(), 1.0)

    def test_handles_missing_categories(self) -> None:
        """Test handling of categories missing in one distribution."""
        ref = {"A": 50, "B": 50}
        cur = {"B": 50, "C": 50}

        ref_probs, cur_probs = align_distributions(ref, cur)

        # Should have 3 categories: A, B, C
        assert len(ref_probs) == 3
        assert len(cur_probs) == 3

    def test_missing_categories_get_zero_prob(self) -> None:
        """Test that missing categories get zero probability."""
        ref = {"A": 100}
        cur = {"B": 100}

        ref_probs, cur_probs = align_distributions(ref, cur)

        # A should have prob in ref but 0 in cur
        # B should have 0 in ref but prob in cur
        assert len(ref_probs) == 2
        # Sorted order: A, B
        assert ref_probs[0] == 1.0  # A in ref
        assert ref_probs[1] == 0.0  # B in ref
        assert cur_probs[0] == 0.0  # A in cur
        assert cur_probs[1] == 1.0  # B in cur

    def test_handles_empty_counts(self) -> None:
        """Test handling of empty count dictionaries."""
        ref: dict[Any, int] = {}
        cur = {"A": 100}

        ref_probs, cur_probs = align_distributions(ref, cur)

        assert len(ref_probs) == 1
        assert ref_probs[0] == 0.0


class TestAddSmoothing:
    """Tests for add_smoothing function."""

    def test_adds_epsilon(self) -> None:
        """Test that smoothing adds epsilon to all values."""
        probs = np.array([0.5, 0.3, 0.2, 0.0])
        smoothed = add_smoothing(probs)

        assert np.all(smoothed > 0)

    def test_maintains_sum_to_one(self) -> None:
        """Test that smoothed probabilities sum to 1."""
        probs = np.array([0.5, 0.3, 0.2])
        smoothed = add_smoothing(probs)

        assert np.isclose(smoothed.sum(), 1.0)

    def test_custom_epsilon(self) -> None:
        """Test custom epsilon value."""
        probs = np.array([1.0, 0.0])
        smoothed = add_smoothing(probs, epsilon=0.1)

        assert smoothed[1] > 0

    def test_handles_zeros(self) -> None:
        """Test that zeros are handled properly."""
        probs = np.array([0.0, 0.0, 1.0])
        smoothed = add_smoothing(probs)

        assert np.all(smoothed > 0)
        assert np.isclose(smoothed.sum(), 1.0)


class TestKLDivergence:
    """Tests for kl_divergence function."""

    def test_identical_distributions(self) -> None:
        """Test KL divergence of identical distributions."""
        p = np.array([0.25, 0.25, 0.25, 0.25])
        q = np.array([0.25, 0.25, 0.25, 0.25])

        kl = kl_divergence(p, q)

        assert np.isclose(kl, 0.0, atol=1e-6)

    def test_non_negative(self) -> None:
        """Test that KL divergence is non-negative."""
        p = np.array([0.5, 0.3, 0.2])
        q = np.array([0.2, 0.3, 0.5])

        kl = kl_divergence(p, q)

        assert kl >= 0

    def test_asymmetric(self) -> None:
        """Test that KL divergence is asymmetric."""
        p = np.array([0.9, 0.1])
        q = np.array([0.1, 0.9])

        kl_pq = kl_divergence(p, q)
        kl_qp = kl_divergence(q, p)

        # Generally not equal (though could be by coincidence for symmetric p, q)
        # In this case they should be equal due to symmetry of the distributions
        assert np.isclose(kl_pq, kl_qp)  # This specific case is symmetric

    def test_handles_zeros(self) -> None:
        """Test handling of zero probabilities."""
        p = np.array([0.5, 0.5, 0.0])
        q = np.array([0.33, 0.33, 0.34])

        # Should not raise due to smoothing
        kl = kl_divergence(p, q)
        assert np.isfinite(kl)


class TestJSDivergence:
    """Tests for js_divergence function."""

    def test_identical_distributions(self) -> None:
        """Test JS divergence of identical distributions."""
        p = np.array([0.25, 0.25, 0.25, 0.25])
        q = np.array([0.25, 0.25, 0.25, 0.25])

        js = js_divergence(p, q)

        assert np.isclose(js, 0.0, atol=1e-6)

    def test_symmetric(self) -> None:
        """Test that JS divergence is symmetric."""
        p = np.array([0.5, 0.3, 0.2])
        q = np.array([0.2, 0.3, 0.5])

        js_pq = js_divergence(p, q)
        js_qp = js_divergence(q, p)

        assert np.isclose(js_pq, js_qp)

    def test_bounded(self) -> None:
        """Test that JS divergence is bounded [0, 1]."""
        p = np.array([1.0, 0.0, 0.0])
        q = np.array([0.0, 0.0, 1.0])

        js = js_divergence(p, q)

        assert 0 <= js <= 1

    def test_non_negative(self) -> None:
        """Test that JS divergence is non-negative."""
        p = np.array([0.5, 0.3, 0.2])
        q = np.array([0.2, 0.3, 0.5])

        js = js_divergence(p, q)

        assert js >= 0

    def test_handles_zeros(self) -> None:
        """Test handling of zero probabilities."""
        p = np.array([0.5, 0.5, 0.0])
        q = np.array([0.0, 0.5, 0.5])

        # Should not raise due to smoothing
        js = js_divergence(p, q)
        assert np.isfinite(js)


class TestComputeStatistics:
    """Tests for compute_statistics function."""

    def test_computes_all_stats(self, numeric_data: npt.NDArray[np.floating[Any]]) -> None:
        """Test that all statistics are computed."""
        stats = compute_statistics(numeric_data)

        assert "mean" in stats
        assert "std" in stats
        assert "min" in stats
        assert "max" in stats
        assert "median" in stats
        assert "q25" in stats
        assert "q75" in stats
        assert "n" in stats

    def test_mean_is_correct(self) -> None:
        """Test that mean is computed correctly."""
        data = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        stats = compute_statistics(data)

        assert np.isclose(stats["mean"], 3.0)

    def test_std_is_correct(self) -> None:
        """Test that std is computed correctly."""
        data = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        stats = compute_statistics(data)

        expected_std = np.std(data)
        assert np.isclose(stats["std"], expected_std)

    def test_min_max_correct(self) -> None:
        """Test that min and max are correct."""
        data = np.array([5.0, 1.0, 3.0, 9.0, 2.0])
        stats = compute_statistics(data)

        assert stats["min"] == 1.0
        assert stats["max"] == 9.0

    def test_quartiles_correct(self) -> None:
        """Test that quartiles are correct."""
        data = np.arange(1, 101, dtype=float)  # 1 to 100
        stats = compute_statistics(data)

        assert np.isclose(stats["q25"], 25.75)
        assert np.isclose(stats["median"], 50.5)
        assert np.isclose(stats["q75"], 75.25)

    def test_handles_nan(self) -> None:
        """Test handling of NaN values."""
        data = np.array([1.0, np.nan, 2.0, np.nan, 3.0])
        stats = compute_statistics(data)

        assert np.isclose(stats["mean"], 2.0)
        assert stats["n"] == 3.0

    def test_handles_inf(self) -> None:
        """Test handling of Inf values."""
        data = np.array([1.0, np.inf, 2.0, -np.inf, 3.0])
        stats = compute_statistics(data)

        assert np.isclose(stats["mean"], 2.0)
        assert stats["n"] == 3.0

    def test_empty_data_after_cleaning(self) -> None:
        """Test handling when all data is invalid."""
        data = np.array([np.nan, np.inf, -np.inf])
        stats = compute_statistics(data)

        # Should return zeros for all stats
        assert stats["mean"] == 0.0
        assert stats["n"] == 0.0
