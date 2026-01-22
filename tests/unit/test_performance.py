"""Tests for performance correlation module."""

from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest

from sentinel.performance.ground_truth import (
    GroundTruth,
    GroundTruthCollector,
    GroundTruthMatcher,
    MatchResult,
    MatchStatus,
)
from sentinel.performance.metrics import (
    MetricType,
    PerformanceMetrics,
    PerformanceReport,
    PerformanceCalculator,
)
from sentinel.performance.correlation import (
    CorrelationStrength,
    CorrelationResult,
    FeatureCorrelation,
    CorrelationAnalysis,
    DriftPerformanceCorrelator,
)
from sentinel.performance.business import (
    BusinessMetricType,
    BusinessMetric,
    ImpactReport,
    BusinessImpactCalculator,
)


# ============================================================================
# Ground Truth Tests
# ============================================================================


class TestGroundTruth:
    """Tests for GroundTruth dataclass."""

    def test_create(self) -> None:
        """Test creating ground truth."""
        gt = GroundTruth.create(
            model_id="model-1",
            actual_value=1,
            prediction_id="pred-123",
        )

        assert gt.model_id == "model-1"
        assert gt.actual_value == 1
        assert gt.prediction_id == "pred-123"
        assert gt.ground_truth_id is not None

    def test_create_with_metadata(self) -> None:
        """Test creating with metadata."""
        gt = GroundTruth.create(
            model_id="model-1",
            actual_value="positive",
            correlation_key="order-456",
            metadata={"source": "manual"},
        )

        assert gt.correlation_key == "order-456"
        assert gt.metadata["source"] == "manual"


class TestGroundTruthCollector:
    """Tests for GroundTruthCollector."""

    @pytest.fixture
    def mock_storage(self) -> AsyncMock:
        """Create mock storage."""
        return AsyncMock()

    @pytest.fixture
    def collector(self, mock_storage: AsyncMock) -> GroundTruthCollector:
        """Create collector instance."""
        return GroundTruthCollector(mock_storage, buffer_size=10)

    @pytest.mark.asyncio
    async def test_log_single(
        self,
        collector: GroundTruthCollector,
        mock_storage: AsyncMock,
    ) -> None:
        """Test logging single ground truth."""
        gt = await collector.log(
            model_id="model-1",
            actual_value=1,
            prediction_id="pred-123",
        )

        assert gt.model_id == "model-1"
        assert gt.actual_value == 1
        assert len(collector._buffer) == 1

    @pytest.mark.asyncio
    async def test_auto_flush(
        self,
        collector: GroundTruthCollector,
        mock_storage: AsyncMock,
    ) -> None:
        """Test automatic flush when buffer full."""
        for i in range(10):
            await collector.log(
                model_id="model-1",
                actual_value=i,
            )

        # Buffer should have been flushed
        mock_storage.save_ground_truths.assert_called()

    @pytest.mark.asyncio
    async def test_manual_flush(
        self,
        collector: GroundTruthCollector,
        mock_storage: AsyncMock,
    ) -> None:
        """Test manual flush."""
        await collector.log(model_id="model-1", actual_value=1)
        await collector.flush()

        mock_storage.save_ground_truths.assert_called_once()

    @pytest.mark.asyncio
    async def test_log_batch(
        self,
        collector: GroundTruthCollector,
        mock_storage: AsyncMock,
    ) -> None:
        """Test batch logging."""
        batch = [
            GroundTruth.create("model-1", 1),
            GroundTruth.create("model-1", 0),
        ]

        await collector.log_batch(batch)
        assert len(collector._buffer) == 2


class TestGroundTruthMatcher:
    """Tests for GroundTruthMatcher."""

    @pytest.fixture
    def mock_storage(self) -> AsyncMock:
        """Create mock storage."""
        return AsyncMock()

    @pytest.fixture
    def matcher(self, mock_storage: AsyncMock) -> GroundTruthMatcher:
        """Create matcher instance."""
        return GroundTruthMatcher(mock_storage)

    @pytest.mark.asyncio
    async def test_direct_match(
        self,
        matcher: GroundTruthMatcher,
        mock_storage: AsyncMock,
    ) -> None:
        """Test direct match by prediction ID."""
        mock_prediction = MagicMock()
        mock_prediction.model_id = "model-1"
        mock_prediction.prediction_id = "pred-123"
        mock_prediction.prediction = 1
        mock_prediction.timestamp = datetime.utcnow() - timedelta(hours=1)
        mock_prediction.metadata = {}

        mock_storage.get_prediction.return_value = mock_prediction

        gt = GroundTruth.create(
            model_id="model-1",
            actual_value=1,
            prediction_id="pred-123",
        )

        result = await matcher.match(gt)

        assert result is not None
        assert result.prediction_id == "pred-123"
        assert result.is_correct is True

    @pytest.mark.asyncio
    async def test_no_match(
        self,
        matcher: GroundTruthMatcher,
        mock_storage: AsyncMock,
    ) -> None:
        """Test when no match found."""
        mock_storage.get_prediction.return_value = None
        mock_storage.get_prediction_by_correlation_key.return_value = None
        mock_storage.get_predictions.return_value = []

        gt = GroundTruth.create(model_id="model-1", actual_value=1)

        result = await matcher.match(gt)
        assert result is None

    def test_check_correctness_exact(
        self,
        matcher: GroundTruthMatcher,
    ) -> None:
        """Test correctness check for exact match."""
        assert matcher._check_correctness(1, 1) is True
        assert matcher._check_correctness("a", "a") is True
        assert matcher._check_correctness(1, 0) is False

    def test_check_correctness_float(
        self,
        matcher: GroundTruthMatcher,
    ) -> None:
        """Test correctness check for floats."""
        assert matcher._check_correctness(0.5, 0.5) is True
        assert matcher._check_correctness(0.5, 0.500000001) is True
        assert matcher._check_correctness(0.5, 0.6) is False


class TestMatchResult:
    """Tests for MatchResult dataclass."""

    def test_creation(self) -> None:
        """Test creating match result."""
        result = MatchResult(
            match_id="match-1",
            prediction_id="pred-1",
            ground_truth_id="gt-1",
            predicted_value=1,
            actual_value=1,
            is_correct=True,
            latency_seconds=3600.0,
        )

        assert result.is_correct is True
        assert result.latency_seconds == 3600.0


# ============================================================================
# Performance Metrics Tests
# ============================================================================


class TestPerformanceMetrics:
    """Tests for PerformanceMetrics dataclass."""

    def test_get_metric(self) -> None:
        """Test getting metric by type."""
        metrics = PerformanceMetrics(
            model_id="model-1",
            metrics={"accuracy": 0.95, "f1_score": 0.92},
        )

        assert metrics.get(MetricType.ACCURACY) == 0.95
        assert metrics.get("f1_score") == 0.92
        assert metrics.get(MetricType.PRECISION) is None

    def test_to_dict(self) -> None:
        """Test conversion to dict."""
        metrics = PerformanceMetrics(
            model_id="model-1",
            metrics={"accuracy": 0.95},
            sample_size=1000,
        )

        d = metrics.to_dict()
        assert d["model_id"] == "model-1"
        assert d["metrics"]["accuracy"] == 0.95
        assert d["sample_size"] == 1000


class TestPerformanceCalculator:
    """Tests for PerformanceCalculator."""

    @pytest.fixture
    def mock_storage(self) -> AsyncMock:
        """Create mock storage."""
        return AsyncMock()

    @pytest.fixture
    def calculator(self, mock_storage: AsyncMock) -> PerformanceCalculator:
        """Create calculator instance."""
        return PerformanceCalculator(mock_storage)

    @pytest.fixture
    def mock_matches(self) -> list[MagicMock]:
        """Create mock matches."""
        matches = []
        # Create 80% correct classifications
        for i in range(100):
            match = MagicMock()
            match.predicted_value = 1 if i < 80 else 0
            match.actual_value = 1 if i < 80 else 1
            match.is_correct = match.predicted_value == match.actual_value
            matches.append(match)
        return matches

    @pytest.mark.asyncio
    async def test_calculate_no_matches(
        self,
        calculator: PerformanceCalculator,
        mock_storage: AsyncMock,
    ) -> None:
        """Test calculation with no matches."""
        mock_storage.get_matches.return_value = []

        metrics = await calculator.calculate(model_id="model-1")

        assert metrics.sample_size == 0
        assert metrics.metrics == {}

    @pytest.mark.asyncio
    async def test_calculate_classification(
        self,
        calculator: PerformanceCalculator,
        mock_storage: AsyncMock,
        mock_matches: list[MagicMock],
    ) -> None:
        """Test classification metrics calculation."""
        mock_storage.get_matches.return_value = mock_matches

        metrics = await calculator.calculate(
            model_id="model-1",
            metrics=[MetricType.ACCURACY],
        )

        assert metrics.sample_size == 100
        assert "accuracy" in metrics.metrics

    def test_detect_task_type_classification(
        self,
        calculator: PerformanceCalculator,
    ) -> None:
        """Test task type detection for classification."""
        actual = [0, 1, 0, 1, 1, 0]
        assert calculator._detect_task_type(actual) == "classification"

    def test_detect_task_type_regression(
        self,
        calculator: PerformanceCalculator,
    ) -> None:
        """Test task type detection for regression."""
        actual = [1.5, 2.3, 3.7, 4.1, 5.2, 6.8, 7.3, 8.9, 9.2, 10.1, 11.4]
        assert calculator._detect_task_type(actual) == "regression"

    def test_calculate_classification_metrics(
        self,
        calculator: PerformanceCalculator,
    ) -> None:
        """Test classification metrics calculation."""
        predicted = [1, 1, 0, 0, 1, 0]
        actual = [1, 0, 0, 1, 1, 0]

        metrics = calculator._calculate_classification_metrics(predicted, actual)

        assert "accuracy" in metrics
        assert metrics["accuracy"] == pytest.approx(4/6)

    def test_calculate_regression_metrics(
        self,
        calculator: PerformanceCalculator,
    ) -> None:
        """Test regression metrics calculation."""
        predicted = [1.0, 2.0, 3.0, 4.0]
        actual = [1.1, 2.1, 2.9, 4.2]

        metrics = calculator._calculate_regression_metrics(predicted, actual)

        assert "mae" in metrics
        assert "mse" in metrics
        assert "rmse" in metrics
        assert "r2" in metrics
        assert metrics["mae"] > 0


# ============================================================================
# Correlation Tests
# ============================================================================


class TestCorrelationResult:
    """Tests for CorrelationResult."""

    def test_from_coefficient_strong(self) -> None:
        """Test strong correlation classification."""
        result = CorrelationResult.from_coefficient(0.8)
        assert result.strength == CorrelationStrength.STRONG

    def test_from_coefficient_moderate(self) -> None:
        """Test moderate correlation classification."""
        result = CorrelationResult.from_coefficient(0.5)
        assert result.strength == CorrelationStrength.MODERATE

    def test_from_coefficient_weak(self) -> None:
        """Test weak correlation classification."""
        result = CorrelationResult.from_coefficient(0.25)
        assert result.strength == CorrelationStrength.WEAK

    def test_from_coefficient_none(self) -> None:
        """Test no correlation classification."""
        result = CorrelationResult.from_coefficient(0.1)
        assert result.strength == CorrelationStrength.NONE

    def test_negative_correlation(self) -> None:
        """Test negative correlation."""
        result = CorrelationResult.from_coefficient(-0.75)
        assert result.strength == CorrelationStrength.STRONG
        assert result.correlation_coefficient < 0


class TestDriftPerformanceCorrelator:
    """Tests for DriftPerformanceCorrelator."""

    @pytest.fixture
    def mock_storage(self) -> AsyncMock:
        """Create mock storage."""
        return AsyncMock()

    @pytest.fixture
    def correlator(self, mock_storage: AsyncMock) -> DriftPerformanceCorrelator:
        """Create correlator instance."""
        return DriftPerformanceCorrelator(mock_storage)

    def test_align_series(self, correlator: DriftPerformanceCorrelator) -> None:
        """Test time series alignment."""
        now = datetime.utcnow()
        series_a = [
            (now, 1.0),
            (now + timedelta(hours=1), 2.0),
            (now + timedelta(hours=2), 3.0),
        ]
        series_b = [
            (now + timedelta(hours=1), 10.0),
            (now + timedelta(hours=2), 20.0),
            (now + timedelta(hours=3), 30.0),
        ]

        aligned_a, aligned_b = correlator._align_series(series_a, series_b)

        assert len(aligned_a) == 2  # Common timestamps
        assert len(aligned_b) == 2
        assert aligned_a == [2.0, 3.0]
        assert aligned_b == [10.0, 20.0]

    def test_calculate_correlation(
        self,
        correlator: DriftPerformanceCorrelator,
    ) -> None:
        """Test correlation calculation."""
        values_a = [1, 2, 3, 4, 5]
        values_b = [2, 4, 6, 8, 10]

        result = correlator._calculate_correlation(values_a, values_b)

        assert result.correlation_coefficient == pytest.approx(1.0)
        assert result.strength == CorrelationStrength.STRONG

    def test_calculate_correlation_negative(
        self,
        correlator: DriftPerformanceCorrelator,
    ) -> None:
        """Test negative correlation."""
        values_a = [1, 2, 3, 4, 5]
        values_b = [10, 8, 6, 4, 2]

        result = correlator._calculate_correlation(values_a, values_b)

        assert result.correlation_coefficient == pytest.approx(-1.0)

    def test_calculate_correlation_insufficient_data(
        self,
        correlator: DriftPerformanceCorrelator,
    ) -> None:
        """Test correlation with insufficient data."""
        values_a = [1, 2]
        values_b = [3, 4]

        result = correlator._calculate_correlation(values_a, values_b)

        assert result.strength == CorrelationStrength.NONE

    def test_get_time_bucket(
        self,
        correlator: DriftPerformanceCorrelator,
    ) -> None:
        """Test time bucketing."""
        timestamp = datetime(2024, 1, 15, 14, 30, 45)
        bucket = correlator._get_time_bucket(timestamp, granularity_hours=2)

        assert bucket.hour == 14
        assert bucket.minute == 0
        assert bucket.second == 0


class TestCorrelationAnalysis:
    """Tests for CorrelationAnalysis dataclass."""

    def test_to_dict(self) -> None:
        """Test conversion to dict."""
        analysis = CorrelationAnalysis(
            model_id="model-1",
            overall_correlation=CorrelationResult(
                correlation_coefficient=-0.7,
                strength=CorrelationStrength.STRONG,
            ),
            insights=["Strong negative correlation detected."],
        )

        d = analysis.to_dict()

        assert d["model_id"] == "model-1"
        assert d["overall_correlation"]["coefficient"] == -0.7
        assert len(d["insights"]) == 1


# ============================================================================
# Business Impact Tests
# ============================================================================


class TestBusinessMetric:
    """Tests for BusinessMetric."""

    def test_calculate_value(self) -> None:
        """Test business value calculation."""
        metric = BusinessMetric(
            name="fraud",
            metric_type=BusinessMetricType.FRAUD_LOSS,
            value_per_tp=500.0,
            cost_per_fp=10.0,
            cost_per_fn=1000.0,
        )

        value = metric.calculate_value(
            tp=80,
            fp=5,
            fn=10,
            tn=100,
        )

        expected = 80 * 500 - 5 * 10 - 10 * 1000
        assert value == expected


class TestBusinessImpactCalculator:
    """Tests for BusinessImpactCalculator."""

    @pytest.fixture
    def mock_storage(self) -> AsyncMock:
        """Create mock storage."""
        return AsyncMock()

    @pytest.fixture
    def calculator(self, mock_storage: AsyncMock) -> BusinessImpactCalculator:
        """Create calculator instance."""
        calc = BusinessImpactCalculator(mock_storage)
        calc.register_metric(BusinessMetric(
            name="revenue",
            metric_type=BusinessMetricType.REVENUE,
            value_per_tp=100.0,
            cost_per_fp=5.0,
            cost_per_fn=50.0,
        ))
        return calc

    @pytest.fixture
    def mock_matches(self) -> list[MagicMock]:
        """Create mock matches for confusion matrix."""
        matches = []
        # TP: 70, FP: 10, FN: 15, TN: 5
        for _ in range(70):
            match = MagicMock()
            match.predicted_value = True
            match.actual_value = True
            matches.append(match)
        for _ in range(10):
            match = MagicMock()
            match.predicted_value = True
            match.actual_value = False
            matches.append(match)
        for _ in range(15):
            match = MagicMock()
            match.predicted_value = False
            match.actual_value = True
            matches.append(match)
        for _ in range(5):
            match = MagicMock()
            match.predicted_value = False
            match.actual_value = False
            matches.append(match)
        return matches

    @pytest.mark.asyncio
    async def test_calculate_impact_no_matches(
        self,
        calculator: BusinessImpactCalculator,
        mock_storage: AsyncMock,
    ) -> None:
        """Test impact calculation with no matches."""
        mock_storage.get_matches.return_value = []

        report = await calculator.calculate_impact(model_id="model-1")

        assert report.total_value == 0.0
        assert report.breakdown.get("predictions_count", 0) == 0

    @pytest.mark.asyncio
    async def test_calculate_impact(
        self,
        calculator: BusinessImpactCalculator,
        mock_storage: AsyncMock,
        mock_matches: list[MagicMock],
    ) -> None:
        """Test impact calculation."""
        mock_storage.get_matches.return_value = mock_matches

        report = await calculator.calculate_impact(model_id="model-1")

        assert report.total_value > 0
        assert "revenue" in report.metrics

    def test_calculate_confusion_matrix(
        self,
        calculator: BusinessImpactCalculator,
        mock_matches: list[MagicMock],
    ) -> None:
        """Test confusion matrix calculation."""
        confusion = calculator._calculate_confusion_matrix(mock_matches)

        assert confusion["tp"] == 70
        assert confusion["fp"] == 10
        assert confusion["fn"] == 15
        assert confusion["tn"] == 5

    def test_register_metric(
        self,
        mock_storage: AsyncMock,
    ) -> None:
        """Test metric registration."""
        calc = BusinessImpactCalculator(mock_storage)

        assert len(calc._metrics) == 0

        calc.register_metric(BusinessMetric(
            name="test",
            metric_type=BusinessMetricType.CUSTOM,
        ))

        assert "test" in calc._metrics

    def test_generate_recommendations(
        self,
        calculator: BusinessImpactCalculator,
    ) -> None:
        """Test recommendation generation."""
        confusion = {"tp": 70, "fp": 30, "fn": 10, "tn": 90}

        recommendations = calculator._generate_recommendations(
            confusion=confusion,
            opportunity_cost=1000,
            efficiency=0.65,
        )

        assert len(recommendations) > 0


class TestImpactReport:
    """Tests for ImpactReport dataclass."""

    def test_to_dict(self) -> None:
        """Test conversion to dict."""
        now = datetime.utcnow()
        report = ImpactReport(
            model_id="model-1",
            period_start=now - timedelta(days=30),
            period_end=now,
            total_value=10000.0,
            opportunity_cost=500.0,
            potential_value=12000.0,
            efficiency_ratio=0.83,
            metrics={"revenue": 10000.0},
        )

        d = report.to_dict()

        assert d["model_id"] == "model-1"
        assert d["total_value"] == 10000.0
        assert d["efficiency_ratio"] == 0.83
