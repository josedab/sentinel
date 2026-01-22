"""Tests for explainability module."""

from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest

from sentinel.explainability.shap_explainer import (
    ExplainerType,
    FeatureContribution,
    SHAPExplanation,
    SHAPExplainer,
)
from sentinel.explainability.drift_attribution import (
    DriftContributionType,
    FeatureDriftContribution,
    DriftAttribution,
    DriftAttributor,
)
from sentinel.explainability.root_cause import (
    RootCauseCategory,
    ConfidenceLevel,
    RootCause,
    RootCauseReport,
    RootCauseAnalyzer,
)


# ============================================================================
# SHAP Explainer Tests
# ============================================================================


class TestFeatureContribution:
    """Tests for FeatureContribution dataclass."""

    def test_creation(self) -> None:
        """Test creating feature contribution."""
        contrib = FeatureContribution(
            feature_name="age",
            feature_value=25,
            shap_value=0.3,
            baseline_value=0.5,
        )

        assert contrib.feature_name == "age"
        assert contrib.feature_value == 25
        assert contrib.shap_value == 0.3


class TestSHAPExplanation:
    """Tests for SHAPExplanation dataclass."""

    @pytest.fixture
    def sample_explanation(self) -> SHAPExplanation:
        """Create sample explanation."""
        return SHAPExplanation(
            prediction_id="pred-123",
            model_id="model-1",
            predicted_value=0.85,
            base_value=0.5,
            contributions=[
                FeatureContribution("age", 25, 0.2),
                FeatureContribution("income", 50000, 0.15),
                FeatureContribution("score", 700, -0.05),
            ],
        )

    def test_top_contributors(self, sample_explanation: SHAPExplanation) -> None:
        """Test getting top contributors."""
        top = sample_explanation.top_contributors

        assert top[0].feature_name == "age"
        assert top[1].feature_name == "income"

    def test_get_contribution(self, sample_explanation: SHAPExplanation) -> None:
        """Test getting specific contribution."""
        contrib = sample_explanation.get_contribution("income")

        assert contrib is not None
        assert contrib.feature_value == 50000

        missing = sample_explanation.get_contribution("unknown")
        assert missing is None

    def test_to_dict(self, sample_explanation: SHAPExplanation) -> None:
        """Test conversion to dict."""
        d = sample_explanation.to_dict()

        assert d["prediction_id"] == "pred-123"
        assert d["base_value"] == 0.5
        assert len(d["contributions"]) == 3


class TestSHAPExplainer:
    """Tests for SHAPExplainer."""

    @pytest.fixture
    def mock_model(self) -> MagicMock:
        """Create mock model."""
        model = MagicMock()
        model.coef_ = [0.1, 0.2, 0.3]
        return model

    @pytest.fixture
    def explainer(self, mock_model: MagicMock) -> SHAPExplainer:
        """Create explainer instance."""
        return SHAPExplainer(
            model=mock_model,
            feature_names=["f1", "f2", "f3"],
        )

    @pytest.mark.asyncio
    async def test_explain_fallback(self, explainer: SHAPExplainer) -> None:
        """Test fallback explanation without SHAP."""
        # Force fallback mode
        explainer._explainer = "fallback"

        explanation = await explainer.explain(
            prediction_id="pred-123",
            model_id="model-1",
            features={"f1": 1.0, "f2": 2.0, "f3": 3.0},
            predicted_value=0.85,
        )

        assert explanation.prediction_id == "pred-123"
        assert len(explanation.contributions) == 3
        assert explanation.metadata.get("fallback") is True

    def test_fallback_explain_with_coef(self, explainer: SHAPExplainer) -> None:
        """Test fallback with model coefficients."""
        explanation = explainer._fallback_explain(
            prediction_id="pred-1",
            model_id="model-1",
            features={"f1": 10.0, "f2": 5.0, "f3": 2.0},
            predicted_value=0.5,
        )

        assert len(explanation.contributions) == 3
        # Check SHAP values are coef * value
        contrib_f1 = next(c for c in explanation.contributions if c.feature_name == "f1")
        assert contrib_f1.shap_value == 1.0  # 0.1 * 10


# ============================================================================
# Drift Attribution Tests
# ============================================================================


class TestFeatureDriftContribution:
    """Tests for FeatureDriftContribution dataclass."""

    def test_creation(self) -> None:
        """Test creating feature drift contribution."""
        contrib = FeatureDriftContribution(
            feature_name="age",
            drift_score=0.35,
            contribution_percent=25.0,
            contribution_type=DriftContributionType.DISTRIBUTION_SHIFT,
        )

        assert contrib.feature_name == "age"
        assert contrib.contribution_percent == 25.0

    def test_to_dict(self) -> None:
        """Test conversion to dict."""
        contrib = FeatureDriftContribution(
            feature_name="age",
            drift_score=0.35,
            contribution_percent=25.0,
            contribution_type=DriftContributionType.NULL_INCREASE,
            change_summary="Null rate increased",
        )

        d = contrib.to_dict()

        assert d["feature"] == "age"
        assert d["contribution_type"] == "null_increase"


class TestDriftAttribution:
    """Tests for DriftAttribution dataclass."""

    @pytest.fixture
    def sample_attribution(self) -> DriftAttribution:
        """Create sample attribution."""
        return DriftAttribution(
            model_id="model-1",
            overall_drift_score=0.4,
            feature_contributions=[
                FeatureDriftContribution("f1", 0.25, 50.0),
                FeatureDriftContribution("f2", 0.15, 30.0),
                FeatureDriftContribution("f3", 0.1, 20.0),
            ],
        )

    def test_top_contributors(self, sample_attribution: DriftAttribution) -> None:
        """Test getting top contributors."""
        top = sample_attribution.top_contributors

        assert top[0].feature_name == "f1"
        assert top[0].contribution_percent == 50.0

    def test_to_dict(self, sample_attribution: DriftAttribution) -> None:
        """Test conversion to dict."""
        d = sample_attribution.to_dict()

        assert d["model_id"] == "model-1"
        assert d["overall_drift_score"] == 0.4
        assert len(d["feature_contributions"]) == 3


class TestDriftAttributor:
    """Tests for DriftAttributor."""

    @pytest.fixture
    def mock_storage(self) -> AsyncMock:
        """Create mock storage."""
        return AsyncMock()

    @pytest.fixture
    def attributor(self, mock_storage: AsyncMock) -> DriftAttributor:
        """Create attributor instance."""
        return DriftAttributor(mock_storage)

    @pytest.fixture
    def mock_drift_report(self) -> MagicMock:
        """Create mock drift report."""
        report = MagicMock()
        report.overall_score = 0.4

        fr1 = MagicMock()
        fr1.feature_name = "f1"
        fr1.drift_score = 0.25

        fr2 = MagicMock()
        fr2.feature_name = "f2"
        fr2.drift_score = 0.15

        report.feature_reports = [fr1, fr2]
        return report

    @pytest.mark.asyncio
    async def test_analyze_no_report(
        self,
        attributor: DriftAttributor,
        mock_storage: AsyncMock,
    ) -> None:
        """Test analysis with no drift report."""
        mock_storage.get_latest_drift_report.return_value = None

        attribution = await attributor.analyze(model_id="model-1")

        assert attribution.overall_drift_score == 0.0

    @pytest.mark.asyncio
    async def test_analyze_with_report(
        self,
        attributor: DriftAttributor,
        mock_storage: AsyncMock,
        mock_drift_report: MagicMock,
    ) -> None:
        """Test analysis with drift report."""
        mock_storage.get_latest_drift_report.return_value = mock_drift_report

        attribution = await attributor.analyze(model_id="model-1")

        assert attribution.overall_drift_score == 0.4
        assert len(attribution.feature_contributions) == 2

    def test_classify_drift_type_null(self, attributor: DriftAttributor) -> None:
        """Test drift type classification for null increase."""
        ref_stats = {"null_rate": 0.01}
        cur_stats = {"null_rate": 0.1}

        drift_type = attributor._classify_drift_type(ref_stats, cur_stats)

        assert drift_type == DriftContributionType.NULL_INCREASE

    def test_classify_drift_type_range(self, attributor: DriftAttributor) -> None:
        """Test drift type classification for range expansion."""
        ref_stats = {"min": 0, "max": 10, "null_rate": 0}
        cur_stats = {"min": 0, "max": 20, "null_rate": 0}

        drift_type = attributor._classify_drift_type(ref_stats, cur_stats)

        assert drift_type == DriftContributionType.RANGE_EXPANSION


# ============================================================================
# Root Cause Tests
# ============================================================================


class TestRootCause:
    """Tests for RootCause dataclass."""

    def test_creation(self) -> None:
        """Test creating root cause."""
        cause = RootCause(
            cause_id="cause-1",
            category=RootCauseCategory.DATA_QUALITY,
            description="Null values increased",
            confidence=ConfidenceLevel.HIGH,
            evidence=["Null rate: 5% -> 15%"],
        )

        assert cause.category == RootCauseCategory.DATA_QUALITY
        assert cause.confidence == ConfidenceLevel.HIGH

    def test_to_dict(self) -> None:
        """Test conversion to dict."""
        cause = RootCause(
            cause_id="cause-1",
            category=RootCauseCategory.CONCEPT_DRIFT,
            description="Target relationship changed",
            confidence=ConfidenceLevel.MEDIUM,
        )

        d = cause.to_dict()

        assert d["category"] == "concept_drift"
        assert d["confidence"] == "medium"


class TestRootCauseReport:
    """Tests for RootCauseReport dataclass."""

    def test_creation(self) -> None:
        """Test creating root cause report."""
        report = RootCauseReport(
            model_id="model-1",
            primary_cause=RootCause(
                cause_id="c1",
                category=RootCauseCategory.COVARIATE_SHIFT,
                description="Feature distributions shifted",
            ),
            analysis_summary="Drift detected due to covariate shift",
        )

        assert report.model_id == "model-1"
        assert report.primary_cause is not None

    def test_to_dict(self) -> None:
        """Test conversion to dict."""
        report = RootCauseReport(
            model_id="model-1",
            analysis_summary="No issues found",
        )

        d = report.to_dict()

        assert d["model_id"] == "model-1"
        assert d["primary_cause"] is None


class TestRootCauseAnalyzer:
    """Tests for RootCauseAnalyzer."""

    @pytest.fixture
    def mock_storage(self) -> AsyncMock:
        """Create mock storage."""
        return AsyncMock()

    @pytest.fixture
    def analyzer(self, mock_storage: AsyncMock) -> RootCauseAnalyzer:
        """Create analyzer instance."""
        return RootCauseAnalyzer(mock_storage)

    @pytest.mark.asyncio
    async def test_analyze_no_data(
        self,
        analyzer: RootCauseAnalyzer,
        mock_storage: AsyncMock,
    ) -> None:
        """Test analysis with no data."""
        mock_storage.get_drift_reports.return_value = []

        report = await analyzer.analyze(model_id="model-1")

        assert report.primary_cause is not None
        assert report.primary_cause.category == RootCauseCategory.UNKNOWN

    @pytest.mark.asyncio
    async def test_analyze_with_drift(
        self,
        analyzer: RootCauseAnalyzer,
        mock_storage: AsyncMock,
    ) -> None:
        """Test analysis with drift."""
        # Create mock reports with high drift
        reports = []
        for i in range(5):
            report = MagicMock()
            report.overall_score = 0.35
            report.timestamp = datetime.utcnow() - timedelta(hours=i)
            fr = MagicMock()
            fr.feature_name = "f1"
            fr.drift_score = 0.3
            report.feature_reports = [fr]
            reports.append(report)

        mock_storage.get_drift_reports.return_value = reports

        report = await analyzer.analyze(model_id="model-1")

        assert report.primary_cause is not None
        # Should detect covariate shift
        categories = [report.primary_cause.category] + [
            c.category for c in report.secondary_causes
        ]
        assert RootCauseCategory.COVARIATE_SHIFT in categories

    @pytest.mark.asyncio
    async def test_analyze_temporal_pattern(
        self,
        analyzer: RootCauseAnalyzer,
        mock_storage: AsyncMock,
    ) -> None:
        """Test temporal pattern detection."""
        # Create reports with hourly pattern
        reports = []
        for hour in range(24):
            report = MagicMock()
            # Higher drift at certain hours
            report.overall_score = 0.4 if hour in [9, 10, 11] else 0.1
            report.timestamp = datetime.utcnow().replace(hour=hour)
            report.feature_reports = []
            reports.append(report)

        mock_storage.get_drift_reports.return_value = reports

        evidence = await analyzer._analyze_temporal_patterns("model-1", 24)

        assert evidence["has_pattern"] is True
        assert evidence["pattern_type"] == "hourly"

    def test_generate_summary_with_cause(
        self,
        analyzer: RootCauseAnalyzer,
    ) -> None:
        """Test summary generation with cause."""
        primary = RootCause(
            cause_id="c1",
            category=RootCauseCategory.DATA_QUALITY,
            description="Data quality issues found",
            confidence=ConfidenceLevel.HIGH,
        )

        summary = analyzer._generate_summary(primary, [], "model-1")

        assert "model-1" in summary
        assert "data_quality" in summary
        assert "high confidence" in summary

    def test_generate_summary_no_cause(
        self,
        analyzer: RootCauseAnalyzer,
    ) -> None:
        """Test summary generation without cause."""
        summary = analyzer._generate_summary(None, [], "model-1")

        assert "no definitive causes" in summary


class TestRootCauseCategory:
    """Tests for RootCauseCategory enum."""

    def test_values(self) -> None:
        """Test enum values."""
        assert RootCauseCategory.DATA_QUALITY.value == "data_quality"
        assert RootCauseCategory.CONCEPT_DRIFT.value == "concept_drift"
        assert RootCauseCategory.COVARIATE_SHIFT.value == "covariate_shift"
        assert RootCauseCategory.INFRASTRUCTURE.value == "infrastructure"


class TestConfidenceLevel:
    """Tests for ConfidenceLevel enum."""

    def test_values(self) -> None:
        """Test enum values."""
        assert ConfidenceLevel.HIGH.value == "high"
        assert ConfidenceLevel.MEDIUM.value == "medium"
        assert ConfidenceLevel.LOW.value == "low"
