"""Benchmarks for drift detection algorithms.

Run with: pytest benchmarks/ --benchmark-only
"""

import numpy as np
import pytest

from sentinel.drift.ks_test import KSTestDetector
from sentinel.drift.psi import PSIDetector
from sentinel.drift.js_divergence import JSDivergenceDetector
from sentinel.drift.chi_square import ChiSquareDetector


class TestKSDetectorBenchmarks:
    """Benchmarks for Kolmogorov-Smirnov test detector."""

    def test_ks_small(self, benchmark, small_data):
        """Benchmark KS test with small dataset."""
        reference = small_data
        current = np.random.randn(100)
        detector = KSTestDetector()
        benchmark(detector.detect, reference, current, "feature")

    def test_ks_medium(self, benchmark, medium_data):
        """Benchmark KS test with medium dataset."""
        reference = medium_data
        current = np.random.randn(10_000)
        detector = KSTestDetector()
        benchmark(detector.detect, reference, current, "feature")

    def test_ks_large(self, benchmark, large_data):
        """Benchmark KS test with large dataset."""
        reference = large_data
        current = np.random.randn(100_000)
        detector = KSTestDetector()
        benchmark(detector.detect, reference, current, "feature")

    def test_ks_xlarge(self, benchmark, xlarge_data):
        """Benchmark KS test with extra large dataset."""
        reference = xlarge_data
        current = np.random.randn(1_000_000)
        detector = KSTestDetector()
        benchmark(detector.detect, reference, current, "feature")


class TestPSIDetectorBenchmarks:
    """Benchmarks for Population Stability Index detector."""

    @pytest.mark.parametrize("n_bins", [5, 10, 20, 50])
    def test_psi_varying_bins(self, benchmark, medium_data, n_bins):
        """Benchmark PSI with varying number of bins."""
        reference = medium_data
        current = np.random.randn(10_000)
        detector = PSIDetector(n_bins=n_bins)
        benchmark(detector.detect, reference, current, "feature")

    def test_psi_small(self, benchmark, small_data):
        """Benchmark PSI with small dataset."""
        reference = small_data
        current = np.random.randn(100)
        detector = PSIDetector()
        benchmark(detector.detect, reference, current, "feature")

    def test_psi_medium(self, benchmark, medium_data):
        """Benchmark PSI with medium dataset."""
        reference = medium_data
        current = np.random.randn(10_000)
        detector = PSIDetector()
        benchmark(detector.detect, reference, current, "feature")

    def test_psi_large(self, benchmark, large_data):
        """Benchmark PSI with large dataset."""
        reference = large_data
        current = np.random.randn(100_000)
        detector = PSIDetector()
        benchmark(detector.detect, reference, current, "feature")

    def test_psi_categorical_medium(self, benchmark, categorical_medium):
        """Benchmark PSI with categorical data."""
        reference = categorical_medium
        current = np.random.choice(["A", "B", "C", "D", "E"], size=10_000)
        detector = PSIDetector()
        benchmark(detector.detect, reference, current, "feature")


class TestJSDivergenceBenchmarks:
    """Benchmarks for Jensen-Shannon divergence detector."""

    def test_jsd_small(self, benchmark, small_data):
        """Benchmark JS divergence with small dataset."""
        reference = small_data
        current = np.random.randn(100)
        detector = JSDivergenceDetector()
        benchmark(detector.detect, reference, current, "feature")

    def test_jsd_medium(self, benchmark, medium_data):
        """Benchmark JS divergence with medium dataset."""
        reference = medium_data
        current = np.random.randn(10_000)
        detector = JSDivergenceDetector()
        benchmark(detector.detect, reference, current, "feature")

    def test_jsd_large(self, benchmark, large_data):
        """Benchmark JS divergence with large dataset."""
        reference = large_data
        current = np.random.randn(100_000)
        detector = JSDivergenceDetector()
        benchmark(detector.detect, reference, current, "feature")


class TestChiSquareBenchmarks:
    """Benchmarks for Chi-square test detector."""

    def test_chi2_small(self, benchmark, categorical_small):
        """Benchmark Chi-square with small categorical dataset."""
        reference = categorical_small
        current = np.random.choice(["A", "B", "C", "D", "E"], size=100)
        detector = ChiSquareDetector()
        benchmark(detector.detect, reference, current, "feature")

    def test_chi2_medium(self, benchmark, categorical_medium):
        """Benchmark Chi-square with medium categorical dataset."""
        reference = categorical_medium
        current = np.random.choice(["A", "B", "C", "D", "E"], size=10_000)
        detector = ChiSquareDetector()
        benchmark(detector.detect, reference, current, "feature")

    def test_chi2_large(self, benchmark, categorical_large):
        """Benchmark Chi-square with large categorical dataset."""
        reference = categorical_large
        categories = [f"cat_{i}" for i in range(50)]
        current = np.random.choice(categories, size=100_000)
        detector = ChiSquareDetector()
        benchmark(detector.detect, reference, current, "feature")


class TestDriftDetectionScenarios:
    """Benchmarks for real-world drift detection scenarios."""

    def test_no_drift_scenario(self, benchmark, medium_data):
        """Benchmark detection when there's no drift."""
        # Same distribution
        reference = medium_data
        current = medium_data.copy()
        detector = PSIDetector()
        benchmark(detector.detect, reference, current, "feature")

    def test_drift_scenario(self, benchmark, medium_data, drifted_data):
        """Benchmark detection when there's significant drift."""
        detector = PSIDetector()
        benchmark(detector.detect, medium_data, drifted_data, "feature")

    def test_multiple_features(self, benchmark, medium_data):
        """Benchmark detecting drift across multiple features."""
        detector = PSIDetector()

        def detect_multiple():
            results = []
            for i in range(10):
                ref = medium_data + i * 0.1
                cur = np.random.randn(10_000)
                results.append(detector.detect(ref, cur, f"feature_{i}"))
            return results

        benchmark(detect_multiple)

    def test_asymmetric_sample_sizes(self, benchmark, large_data, small_data):
        """Benchmark with asymmetric reference/current sizes."""
        detector = KSTestDetector()
        benchmark(detector.detect, large_data, small_data, "feature")
