"""Tests for core Pydantic models."""

from datetime import datetime, timedelta
from typing import Any
from unittest.mock import patch

import pytest

from sentinel.core.models import (
    Alert,
    DriftReport,
    DriftResult,
    Feature,
    HealthStatus,
    ModelConfig,
    PaginatedResponse,
    Prediction,
    ReferenceDataset,
    generate_uuid,
    utc_now,
)
from sentinel.core.types import AlertSeverity, DataType, DriftStatus


class TestUtilityFunctions:
    """Tests for utility functions."""

    def test_generate_uuid_returns_string(self) -> None:
        """Test that generate_uuid returns a string."""
        uuid = generate_uuid()
        assert isinstance(uuid, str)
        assert len(uuid) == 36  # Standard UUID length

    def test_generate_uuid_is_unique(self) -> None:
        """Test that generate_uuid generates unique values."""
        uuids = [generate_uuid() for _ in range(100)]
        assert len(set(uuids)) == 100

    def test_utc_now_returns_datetime(self) -> None:
        """Test that utc_now returns a datetime."""
        now = utc_now()
        assert isinstance(now, datetime)

    def test_utc_now_is_recent(self) -> None:
        """Test that utc_now returns current time."""
        before = datetime.utcnow()
        now = utc_now()
        after = datetime.utcnow()
        assert before <= now <= after


class TestFeatureModel:
    """Tests for Feature model."""

    def test_feature_creation_minimal(self) -> None:
        """Test creating a Feature with minimal fields."""
        feature = Feature(name="age")
        assert feature.name == "age"
        assert feature.data_type == DataType.UNKNOWN
        assert feature.description is None
        assert feature.importance is None

    def test_feature_creation_full(self) -> None:
        """Test creating a Feature with all fields."""
        feature = Feature(
            name="income",
            data_type=DataType.NUMERIC,
            description="Annual income",
            importance=0.85,
        )
        assert feature.name == "income"
        assert feature.data_type == DataType.NUMERIC
        assert feature.description == "Annual income"
        assert feature.importance == 0.85

    def test_feature_importance_validation_valid(self) -> None:
        """Test that valid importance values are accepted."""
        feature_min = Feature(name="f1", importance=0.0)
        feature_max = Feature(name="f2", importance=1.0)
        feature_mid = Feature(name="f3", importance=0.5)
        assert feature_min.importance == 0.0
        assert feature_max.importance == 1.0
        assert feature_mid.importance == 0.5

    def test_feature_importance_validation_invalid(self) -> None:
        """Test that invalid importance values are rejected."""
        with pytest.raises(ValueError):
            Feature(name="invalid", importance=-0.1)
        with pytest.raises(ValueError):
            Feature(name="invalid", importance=1.1)

    def test_feature_is_frozen(self) -> None:
        """Test that Feature instances are immutable."""
        feature = Feature(name="age")
        with pytest.raises(Exception):  # FrozenInstanceError
            feature.name = "new_name"

    def test_feature_all_data_types(self) -> None:
        """Test Feature with all data types."""
        for dtype in DataType:
            feature = Feature(name=f"feature_{dtype.value}", data_type=dtype)
            assert feature.data_type == dtype


class TestPredictionModel:
    """Tests for Prediction model."""

    def test_prediction_creation_minimal(self) -> None:
        """Test creating a Prediction with minimal fields."""
        prediction = Prediction(
            model_id="model-123",
            features={"age": 30},
            prediction=1,
        )
        assert prediction.model_id == "model-123"
        assert prediction.features == {"age": 30}
        assert prediction.prediction == 1
        assert prediction.id is not None
        assert prediction.timestamp is not None

    def test_prediction_creation_full(self) -> None:
        """Test creating a Prediction with all fields."""
        timestamp = datetime(2024, 1, 15, 10, 30)
        prediction = Prediction(
            id="pred-123",
            model_id="model-456",
            timestamp=timestamp,
            features={"age": 25, "income": 50000},
            prediction="approved",
            prediction_proba=[0.3, 0.7],
            actual="approved",
            metadata={"source": "api"},
        )
        assert prediction.id == "pred-123"
        assert prediction.model_id == "model-456"
        assert prediction.timestamp == timestamp
        assert prediction.features == {"age": 25, "income": 50000}
        assert prediction.prediction == "approved"
        assert prediction.prediction_proba == [0.3, 0.7]
        assert prediction.actual == "approved"
        assert prediction.metadata == {"source": "api"}

    def test_prediction_auto_generates_id(self) -> None:
        """Test that Prediction auto-generates unique IDs."""
        pred1 = Prediction(model_id="m1", features={}, prediction=0)
        pred2 = Prediction(model_id="m1", features={}, prediction=0)
        assert pred1.id != pred2.id

    def test_prediction_auto_generates_timestamp(self) -> None:
        """Test that Prediction auto-generates timestamp."""
        before = datetime.utcnow()
        prediction = Prediction(model_id="m1", features={}, prediction=0)
        after = datetime.utcnow()
        assert before <= prediction.timestamp <= after

    def test_prediction_is_frozen(self) -> None:
        """Test that Prediction instances are immutable."""
        prediction = Prediction(model_id="m1", features={}, prediction=0)
        with pytest.raises(Exception):
            prediction.prediction = 1


class TestDriftResultModel:
    """Tests for DriftResult model."""

    def test_drift_result_creation_minimal(self) -> None:
        """Test creating a DriftResult with minimal fields."""
        result = DriftResult(
            feature_name="age",
            detector_type="psi",
            statistic=0.05,
            drift_score=0.05,
            status=DriftStatus.NO_DRIFT,
        )
        assert result.feature_name == "age"
        assert result.detector_type == "psi"
        assert result.statistic == 0.05
        assert result.drift_score == 0.05
        assert result.status == DriftStatus.NO_DRIFT
        assert result.p_value is None

    def test_drift_result_creation_full(self) -> None:
        """Test creating a DriftResult with all fields."""
        result = DriftResult(
            feature_name="income",
            detector_type="ks_test",
            statistic=0.15,
            p_value=0.03,
            drift_score=0.15,
            status=DriftStatus.WARNING,
            threshold_warning=0.1,
            threshold_critical=0.2,
            metadata={"test": "value"},
        )
        assert result.feature_name == "income"
        assert result.p_value == 0.03
        assert result.threshold_warning == 0.1
        assert result.threshold_critical == 0.2
        assert result.metadata == {"test": "value"}

    def test_drift_result_score_validation(self) -> None:
        """Test that drift score must be non-negative."""
        with pytest.raises(ValueError):
            DriftResult(
                feature_name="f",
                detector_type="psi",
                statistic=0.1,
                drift_score=-0.1,  # Invalid
                status=DriftStatus.NO_DRIFT,
            )

    def test_drift_result_all_statuses(self) -> None:
        """Test DriftResult with all status values."""
        for status in DriftStatus:
            result = DriftResult(
                feature_name="f",
                detector_type="psi",
                statistic=0.1,
                drift_score=0.1,
                status=status,
            )
            assert result.status == status


class TestDriftReportModel:
    """Tests for DriftReport model."""

    @pytest.fixture
    def sample_feature_results(self) -> list[DriftResult]:
        """Create sample feature results."""
        return [
            DriftResult(
                feature_name="age",
                detector_type="psi",
                statistic=0.05,
                drift_score=0.05,
                status=DriftStatus.NO_DRIFT,
            ),
            DriftResult(
                feature_name="income",
                detector_type="psi",
                statistic=0.15,
                drift_score=0.15,
                status=DriftStatus.WARNING,
            ),
            DriftResult(
                feature_name="score",
                detector_type="psi",
                statistic=0.25,
                drift_score=0.25,
                status=DriftStatus.CRITICAL,
            ),
        ]

    def test_drift_report_creation_minimal(self) -> None:
        """Test creating a DriftReport with minimal fields."""
        now = datetime.utcnow()
        report = DriftReport(
            model_id="model-123",
            reference_start=now - timedelta(days=7),
            reference_end=now - timedelta(days=1),
            current_start=now - timedelta(hours=1),
            current_end=now,
            n_reference=1000,
            n_current=100,
            overall_status=DriftStatus.NO_DRIFT,
            overall_score=0.05,
        )
        assert report.model_id == "model-123"
        assert report.n_reference == 1000
        assert report.n_current == 100
        assert report.overall_status == DriftStatus.NO_DRIFT
        assert report.feature_results == []

    def test_drift_report_creation_full(
        self, sample_feature_results: list[DriftResult]
    ) -> None:
        """Test creating a DriftReport with all fields."""
        now = datetime.utcnow()
        pred_result = DriftResult(
            feature_name="prediction",
            detector_type="psi",
            statistic=0.1,
            drift_score=0.1,
            status=DriftStatus.WARNING,
        )

        report = DriftReport(
            id="report-456",
            model_id="model-123",
            timestamp=now,
            reference_start=now - timedelta(days=7),
            reference_end=now - timedelta(days=1),
            current_start=now - timedelta(hours=1),
            current_end=now,
            n_reference=1000,
            n_current=100,
            feature_results=sample_feature_results,
            prediction_result=pred_result,
            overall_status=DriftStatus.CRITICAL,
            overall_score=0.25,
            metadata={"run_by": "scheduler"},
        )
        assert report.id == "report-456"
        assert len(report.feature_results) == 3
        assert report.prediction_result is not None

    def test_drift_report_drifted_features_property(
        self, sample_feature_results: list[DriftResult]
    ) -> None:
        """Test the drifted_features property."""
        now = datetime.utcnow()
        report = DriftReport(
            model_id="model-123",
            reference_start=now,
            reference_end=now,
            current_start=now,
            current_end=now,
            n_reference=1000,
            n_current=100,
            feature_results=sample_feature_results,
            overall_status=DriftStatus.CRITICAL,
            overall_score=0.25,
        )
        drifted = report.drifted_features
        assert "income" in drifted
        assert "score" in drifted
        assert "age" not in drifted

    def test_drift_report_critical_features_property(
        self, sample_feature_results: list[DriftResult]
    ) -> None:
        """Test the critical_features property."""
        now = datetime.utcnow()
        report = DriftReport(
            model_id="model-123",
            reference_start=now,
            reference_end=now,
            current_start=now,
            current_end=now,
            n_reference=1000,
            n_current=100,
            feature_results=sample_feature_results,
            overall_status=DriftStatus.CRITICAL,
            overall_score=0.25,
        )
        critical = report.critical_features
        assert "score" in critical
        assert "income" not in critical
        assert "age" not in critical

    def test_drift_report_sample_count_validation(self) -> None:
        """Test that sample counts must be non-negative."""
        now = datetime.utcnow()
        with pytest.raises(ValueError):
            DriftReport(
                model_id="m1",
                reference_start=now,
                reference_end=now,
                current_start=now,
                current_end=now,
                n_reference=-1,  # Invalid
                n_current=100,
                overall_status=DriftStatus.NO_DRIFT,
                overall_score=0.0,
            )


class TestAlertModel:
    """Tests for Alert model."""

    def test_alert_creation_minimal(self) -> None:
        """Test creating an Alert with minimal fields."""
        alert = Alert(
            model_id="model-123",
            severity=AlertSeverity.WARNING,
            title="Drift Detected",
            message="Significant drift detected in feature age",
        )
        assert alert.model_id == "model-123"
        assert alert.severity == AlertSeverity.WARNING
        assert alert.title == "Drift Detected"
        assert alert.acknowledged is False
        assert alert.id is not None

    def test_alert_creation_full(self) -> None:
        """Test creating an Alert with all fields."""
        timestamp = datetime(2024, 1, 15, 10, 30)
        alert = Alert(
            id="alert-789",
            model_id="model-123",
            timestamp=timestamp,
            severity=AlertSeverity.CRITICAL,
            title="Critical Drift",
            message="Immediate attention required",
            drift_report_id="report-456",
            acknowledged=True,
            acknowledged_at=timestamp,
            acknowledged_by="admin",
            metadata={"channel": "slack"},
        )
        assert alert.id == "alert-789"
        assert alert.drift_report_id == "report-456"
        assert alert.acknowledged is True
        assert alert.acknowledged_by == "admin"

    def test_alert_acknowledge_method(self) -> None:
        """Test the acknowledge method."""
        alert = Alert(
            model_id="model-123",
            severity=AlertSeverity.INFO,
            title="Test",
            message="Test message",
        )
        assert alert.acknowledged is False
        assert alert.acknowledged_at is None
        assert alert.acknowledged_by is None

        alert.acknowledge(by="test_user")

        assert alert.acknowledged is True
        assert alert.acknowledged_at is not None
        assert alert.acknowledged_by == "test_user"

    def test_alert_acknowledge_without_user(self) -> None:
        """Test acknowledging without specifying user."""
        alert = Alert(
            model_id="model-123",
            severity=AlertSeverity.INFO,
            title="Test",
            message="Test message",
        )

        alert.acknowledge()

        assert alert.acknowledged is True
        assert alert.acknowledged_by is None

    def test_alert_is_mutable(self) -> None:
        """Test that Alert instances are mutable (not frozen)."""
        alert = Alert(
            model_id="model-123",
            severity=AlertSeverity.INFO,
            title="Test",
            message="Test message",
        )
        # Should not raise
        alert.acknowledged = True

    def test_alert_all_severities(self) -> None:
        """Test Alert with all severity levels."""
        for severity in AlertSeverity:
            alert = Alert(
                model_id="m1",
                severity=severity,
                title="Test",
                message="Test",
            )
            assert alert.severity == severity


class TestModelConfigModel:
    """Tests for ModelConfig model."""

    def test_model_config_creation_minimal(self) -> None:
        """Test creating a ModelConfig with minimal fields."""
        config = ModelConfig(name="test-model")
        assert config.name == "test-model"
        assert config.version == "1.0.0"
        assert config.features == []
        assert config.prediction_type == "classification"
        assert config.id is not None

    def test_model_config_creation_full(self) -> None:
        """Test creating a ModelConfig with all fields."""
        features = [
            Feature(name="age", data_type=DataType.NUMERIC),
            Feature(name="category", data_type=DataType.CATEGORICAL),
        ]
        config = ModelConfig(
            id="model-123",
            name="fraud-detector",
            version="2.0.0",
            description="Fraud detection model",
            features=features,
            prediction_type="classification",
            drift_check_interval_minutes=30,
            min_samples_for_drift=500,
            warning_threshold=0.05,
            critical_threshold=0.15,
            alert_on_warning=True,
            alert_on_critical=True,
            alert_channels=["slack", "email"],
            metadata={"team": "ml-ops"},
        )
        assert config.id == "model-123"
        assert config.name == "fraud-detector"
        assert len(config.features) == 2
        assert config.drift_check_interval_minutes == 30
        assert config.alert_channels == ["slack", "email"]

    def test_model_config_threshold_validation(self) -> None:
        """Test threshold validations."""
        # Valid thresholds
        config = ModelConfig(
            name="m1",
            warning_threshold=0.0,
            critical_threshold=1.0,
        )
        assert config.warning_threshold == 0.0
        assert config.critical_threshold == 1.0

        # Invalid thresholds
        with pytest.raises(ValueError):
            ModelConfig(name="m1", warning_threshold=-0.1)
        with pytest.raises(ValueError):
            ModelConfig(name="m1", critical_threshold=1.1)

    def test_model_config_interval_validation(self) -> None:
        """Test interval validations."""
        with pytest.raises(ValueError):
            ModelConfig(name="m1", drift_check_interval_minutes=0)  # Must be >= 1

    def test_model_config_min_samples_validation(self) -> None:
        """Test min_samples validation."""
        with pytest.raises(ValueError):
            ModelConfig(name="m1", min_samples_for_drift=5)  # Must be >= 10

    def test_model_config_is_mutable(self) -> None:
        """Test that ModelConfig instances are mutable."""
        config = ModelConfig(name="test")
        config.version = "2.0.0"  # Should not raise
        assert config.version == "2.0.0"


class TestReferenceDatasetModel:
    """Tests for ReferenceDataset model."""

    def test_reference_dataset_creation_minimal(self) -> None:
        """Test creating a ReferenceDataset with minimal fields."""
        dataset = ReferenceDataset(
            model_id="model-123",
            n_samples=1000,
            feature_statistics={"age": {"mean": 35, "std": 10}},
        )
        assert dataset.model_id == "model-123"
        assert dataset.n_samples == 1000
        assert dataset.feature_statistics == {"age": {"mean": 35, "std": 10}}
        assert dataset.prediction_statistics is None

    def test_reference_dataset_creation_full(self) -> None:
        """Test creating a ReferenceDataset with all fields."""
        timestamp = datetime(2024, 1, 15)
        dataset = ReferenceDataset(
            id="ref-456",
            model_id="model-123",
            created_at=timestamp,
            n_samples=5000,
            feature_statistics={
                "age": {"mean": 35, "std": 10, "min": 18, "max": 80},
                "income": {"mean": 50000, "std": 20000},
            },
            prediction_statistics={"mean": 0.45, "std": 0.25},
            metadata={"source": "training_data"},
        )
        assert dataset.id == "ref-456"
        assert dataset.created_at == timestamp
        assert "income" in dataset.feature_statistics
        assert dataset.prediction_statistics is not None

    def test_reference_dataset_n_samples_validation(self) -> None:
        """Test that n_samples must be positive."""
        with pytest.raises(ValueError):
            ReferenceDataset(
                model_id="m1",
                n_samples=0,  # Must be >= 1
                feature_statistics={},
            )

    def test_reference_dataset_is_frozen(self) -> None:
        """Test that ReferenceDataset instances are immutable."""
        dataset = ReferenceDataset(
            model_id="m1",
            n_samples=100,
            feature_statistics={},
        )
        with pytest.raises(Exception):
            dataset.n_samples = 200


class TestHealthStatusModel:
    """Tests for HealthStatus model."""

    def test_health_status_creation_minimal(self) -> None:
        """Test creating a HealthStatus with minimal fields."""
        health = HealthStatus(version="1.0.0")
        assert health.status == "healthy"
        assert health.version == "1.0.0"
        assert health.components == {}
        assert health.timestamp is not None

    def test_health_status_creation_full(self) -> None:
        """Test creating a HealthStatus with all fields."""
        timestamp = datetime(2024, 1, 15, 10, 30)
        health = HealthStatus(
            status="degraded",
            version="2.0.0",
            timestamp=timestamp,
            components={
                "database": "healthy",
                "cache": "unhealthy",
            },
        )
        assert health.status == "degraded"
        assert health.version == "2.0.0"
        assert health.timestamp == timestamp
        assert health.components["cache"] == "unhealthy"


class TestPaginatedResponseModel:
    """Tests for PaginatedResponse model."""

    def test_paginated_response_creation(self) -> None:
        """Test creating a PaginatedResponse."""
        response = PaginatedResponse(
            items=[{"id": 1}, {"id": 2}],
            total=100,
            page=1,
            page_size=50,
            has_more=True,
        )
        assert len(response.items) == 2
        assert response.total == 100
        assert response.page == 1
        assert response.page_size == 50
        assert response.has_more is True

    def test_paginated_response_defaults(self) -> None:
        """Test PaginatedResponse default values."""
        response = PaginatedResponse(
            items=[],
            total=0,
            has_more=False,
        )
        assert response.page == 1
        assert response.page_size == 50

    def test_paginated_response_page_validation(self) -> None:
        """Test page number validation."""
        with pytest.raises(ValueError):
            PaginatedResponse(
                items=[],
                total=0,
                page=0,  # Must be >= 1
                has_more=False,
            )

    def test_paginated_response_page_size_validation(self) -> None:
        """Test page size validation."""
        with pytest.raises(ValueError):
            PaginatedResponse(
                items=[],
                total=0,
                page_size=0,  # Must be >= 1
                has_more=False,
            )
        with pytest.raises(ValueError):
            PaginatedResponse(
                items=[],
                total=0,
                page_size=1001,  # Must be <= 1000
                has_more=False,
            )

    def test_paginated_response_total_validation(self) -> None:
        """Test total validation."""
        with pytest.raises(ValueError):
            PaginatedResponse(
                items=[],
                total=-1,  # Must be >= 0
                has_more=False,
            )


class TestModelSerialization:
    """Tests for model serialization."""

    def test_feature_model_dump(self) -> None:
        """Test Feature serialization."""
        feature = Feature(name="age", data_type=DataType.NUMERIC, importance=0.8)
        data = feature.model_dump()
        assert data["name"] == "age"
        assert data["data_type"] == DataType.NUMERIC
        assert data["importance"] == 0.8

    def test_prediction_model_dump(self) -> None:
        """Test Prediction serialization."""
        prediction = Prediction(
            model_id="m1",
            features={"age": 30},
            prediction=1,
        )
        data = prediction.model_dump()
        assert data["model_id"] == "m1"
        assert data["features"] == {"age": 30}
        assert "id" in data
        assert "timestamp" in data

    def test_alert_model_dump(self) -> None:
        """Test Alert serialization."""
        alert = Alert(
            model_id="m1",
            severity=AlertSeverity.WARNING,
            title="Test",
            message="Test message",
        )
        data = alert.model_dump()
        assert data["severity"] == AlertSeverity.WARNING
        assert data["acknowledged"] is False
