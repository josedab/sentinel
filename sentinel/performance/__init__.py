"""Model performance correlation module for Sentinel.

This module provides ground truth tracking, performance metrics,
and correlation analysis between drift and model degradation.

Features:
- Ground truth collection and matching
- Real-time accuracy metrics
- Business impact quantification
- Drift-performance correlation analysis
"""

from sentinel.performance.ground_truth import (
    GroundTruth,
    GroundTruthCollector,
    GroundTruthMatcher,
    MatchResult,
)
from sentinel.performance.metrics import (
    PerformanceMetrics,
    PerformanceCalculator,
    MetricType,
    PerformanceReport,
)
from sentinel.performance.correlation import (
    DriftPerformanceCorrelator,
    CorrelationResult,
    CorrelationAnalysis,
)
from sentinel.performance.business import (
    BusinessMetric,
    BusinessImpactCalculator,
    ImpactReport,
)

__all__ = [
    # Ground Truth
    "GroundTruth",
    "GroundTruthCollector",
    "GroundTruthMatcher",
    "MatchResult",
    # Metrics
    "PerformanceMetrics",
    "PerformanceCalculator",
    "MetricType",
    "PerformanceReport",
    # Correlation
    "DriftPerformanceCorrelator",
    "CorrelationResult",
    "CorrelationAnalysis",
    # Business
    "BusinessMetric",
    "BusinessImpactCalculator",
    "ImpactReport",
]
