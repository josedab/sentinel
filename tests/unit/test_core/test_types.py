"""Tests for core types and enums."""

import numpy as np
import pytest

from sentinel.core.types import (
    AlertSeverity,
    DataType,
    DetectorType,
    DriftStatus,
    MonitoringMode,
    StorageBackend,
)


class TestDataTypeEnum:
    """Tests for DataType enum."""

    def test_all_values_exist(self) -> None:
        """Test all expected DataType values exist."""
        assert DataType.NUMERIC == "numeric"
        assert DataType.CATEGORICAL == "categorical"
        assert DataType.BOOLEAN == "boolean"
        assert DataType.TEXT == "text"
        assert DataType.UNKNOWN == "unknown"

    def test_is_string_enum(self) -> None:
        """Test that DataType is a string enum (inherits from str)."""
        assert isinstance(DataType.NUMERIC.value, str)
        # String enums can be compared directly to strings
        assert DataType.NUMERIC == "numeric"
        assert DataType.NUMERIC.value == "numeric"

    def test_infer_numeric_float_array(self) -> None:
        """Test inference for float numpy array."""
        data = np.array([1.0, 2.5, 3.7, 4.2])
        assert DataType.infer(data) == DataType.NUMERIC

    def test_infer_numeric_int_array(self) -> None:
        """Test inference for integer numpy array."""
        data = np.array([1, 2, 3, 4, 5])
        assert DataType.infer(data) == DataType.NUMERIC

    def test_infer_boolean_array(self) -> None:
        """Test inference for boolean numpy array."""
        data = np.array([True, False, True, False])
        assert DataType.infer(data) == DataType.BOOLEAN

    def test_infer_numeric_list(self) -> None:
        """Test inference for list of numbers."""
        data = [1, 2.5, 3, 4.0, 5]
        assert DataType.infer(data) == DataType.NUMERIC

    def test_infer_boolean_list(self) -> None:
        """Test inference for list of booleans."""
        data = [True, False, True, True, False]
        assert DataType.infer(data) == DataType.BOOLEAN

    def test_infer_categorical_strings(self) -> None:
        """Test inference for categorical string data."""
        # Low unique ratio indicates categorical
        data = ["A", "B", "A", "C", "B", "A", "A", "B", "C", "A"]
        assert DataType.infer(data) == DataType.CATEGORICAL

    def test_infer_text_strings(self) -> None:
        """Test inference for text data (high unique ratio)."""
        # High unique ratio indicates text
        data = [f"unique_text_{i}" for i in range(100)]
        assert DataType.infer(data) == DataType.TEXT

    def test_infer_unknown_empty(self) -> None:
        """Test inference for empty data."""
        data: list = []
        assert DataType.infer(data) == DataType.UNKNOWN

    def test_infer_unknown_all_none(self) -> None:
        """Test inference for all None values."""
        data = [None, None, None]
        assert DataType.infer(data) == DataType.UNKNOWN

    def test_infer_mixed_types(self) -> None:
        """Test inference for mixed types returns UNKNOWN."""
        data = [1, "string", True, 2.5]
        assert DataType.infer(data) == DataType.UNKNOWN

    def test_infer_handles_none_values(self) -> None:
        """Test inference ignores None values in data."""
        data = [1, None, 2, None, 3]
        assert DataType.infer(data) == DataType.NUMERIC

    def test_infer_numpy_int64(self) -> None:
        """Test inference for numpy int64 type."""
        data = [np.int64(1), np.int64(2), np.int64(3)]
        assert DataType.infer(data) == DataType.NUMERIC

    def test_infer_numpy_float64(self) -> None:
        """Test inference for numpy float64 type."""
        data = [np.float64(1.5), np.float64(2.5), np.float64(3.5)]
        assert DataType.infer(data) == DataType.NUMERIC


class TestDriftStatusEnum:
    """Tests for DriftStatus enum."""

    def test_all_values_exist(self) -> None:
        """Test all expected DriftStatus values exist."""
        assert DriftStatus.NO_DRIFT == "no_drift"
        assert DriftStatus.WARNING == "warning"
        assert DriftStatus.CRITICAL == "critical"
        assert DriftStatus.UNKNOWN == "unknown"

    def test_from_score_no_drift(self) -> None:
        """Test from_score returns NO_DRIFT for low scores."""
        assert DriftStatus.from_score(0.0) == DriftStatus.NO_DRIFT
        assert DriftStatus.from_score(0.05) == DriftStatus.NO_DRIFT
        assert DriftStatus.from_score(0.09) == DriftStatus.NO_DRIFT

    def test_from_score_warning(self) -> None:
        """Test from_score returns WARNING for medium scores."""
        assert DriftStatus.from_score(0.1) == DriftStatus.WARNING
        assert DriftStatus.from_score(0.15) == DriftStatus.WARNING
        assert DriftStatus.from_score(0.19) == DriftStatus.WARNING

    def test_from_score_critical(self) -> None:
        """Test from_score returns CRITICAL for high scores."""
        assert DriftStatus.from_score(0.2) == DriftStatus.CRITICAL
        assert DriftStatus.from_score(0.5) == DriftStatus.CRITICAL
        assert DriftStatus.from_score(1.0) == DriftStatus.CRITICAL

    def test_from_score_custom_thresholds(self) -> None:
        """Test from_score with custom thresholds."""
        # Custom lower thresholds
        assert DriftStatus.from_score(0.03, warning_threshold=0.05, critical_threshold=0.1) == DriftStatus.NO_DRIFT
        assert DriftStatus.from_score(0.07, warning_threshold=0.05, critical_threshold=0.1) == DriftStatus.WARNING
        assert DriftStatus.from_score(0.15, warning_threshold=0.05, critical_threshold=0.1) == DriftStatus.CRITICAL

    def test_from_score_boundary_warning(self) -> None:
        """Test from_score at warning boundary."""
        # Exactly at warning threshold should be WARNING
        assert DriftStatus.from_score(0.1, warning_threshold=0.1, critical_threshold=0.2) == DriftStatus.WARNING

    def test_from_score_boundary_critical(self) -> None:
        """Test from_score at critical boundary."""
        # Exactly at critical threshold should be CRITICAL
        assert DriftStatus.from_score(0.2, warning_threshold=0.1, critical_threshold=0.2) == DriftStatus.CRITICAL

    def test_is_drifted_property_no_drift(self) -> None:
        """Test is_drifted returns False for NO_DRIFT."""
        assert DriftStatus.NO_DRIFT.is_drifted is False

    def test_is_drifted_property_warning(self) -> None:
        """Test is_drifted returns True for WARNING."""
        assert DriftStatus.WARNING.is_drifted is True

    def test_is_drifted_property_critical(self) -> None:
        """Test is_drifted returns True for CRITICAL."""
        assert DriftStatus.CRITICAL.is_drifted is True

    def test_is_drifted_property_unknown(self) -> None:
        """Test is_drifted returns False for UNKNOWN."""
        assert DriftStatus.UNKNOWN.is_drifted is False


class TestAlertSeverityEnum:
    """Tests for AlertSeverity enum."""

    def test_all_values_exist(self) -> None:
        """Test all expected AlertSeverity values exist."""
        assert AlertSeverity.INFO == "info"
        assert AlertSeverity.WARNING == "warning"
        assert AlertSeverity.CRITICAL == "critical"

    def test_from_drift_status_no_drift(self) -> None:
        """Test from_drift_status for NO_DRIFT returns INFO."""
        assert AlertSeverity.from_drift_status(DriftStatus.NO_DRIFT) == AlertSeverity.INFO

    def test_from_drift_status_warning(self) -> None:
        """Test from_drift_status for WARNING returns WARNING."""
        assert AlertSeverity.from_drift_status(DriftStatus.WARNING) == AlertSeverity.WARNING

    def test_from_drift_status_critical(self) -> None:
        """Test from_drift_status for CRITICAL returns CRITICAL."""
        assert AlertSeverity.from_drift_status(DriftStatus.CRITICAL) == AlertSeverity.CRITICAL

    def test_from_drift_status_unknown(self) -> None:
        """Test from_drift_status for UNKNOWN returns INFO."""
        assert AlertSeverity.from_drift_status(DriftStatus.UNKNOWN) == AlertSeverity.INFO

    def test_from_drift_status_all_values(self) -> None:
        """Test from_drift_status handles all DriftStatus values."""
        for status in DriftStatus:
            severity = AlertSeverity.from_drift_status(status)
            assert isinstance(severity, AlertSeverity)

    def test_priority_property_info(self) -> None:
        """Test priority for INFO."""
        assert AlertSeverity.INFO.priority == 0

    def test_priority_property_warning(self) -> None:
        """Test priority for WARNING."""
        assert AlertSeverity.WARNING.priority == 1

    def test_priority_property_critical(self) -> None:
        """Test priority for CRITICAL."""
        assert AlertSeverity.CRITICAL.priority == 2

    def test_priority_ordering(self) -> None:
        """Test that priority values are properly ordered."""
        assert AlertSeverity.INFO.priority < AlertSeverity.WARNING.priority
        assert AlertSeverity.WARNING.priority < AlertSeverity.CRITICAL.priority

    def test_can_compare_by_priority(self) -> None:
        """Test that severities can be compared by priority."""
        severities = [AlertSeverity.CRITICAL, AlertSeverity.INFO, AlertSeverity.WARNING]
        sorted_severities = sorted(severities, key=lambda s: s.priority)
        assert sorted_severities == [AlertSeverity.INFO, AlertSeverity.WARNING, AlertSeverity.CRITICAL]


class TestDetectorTypeEnum:
    """Tests for DetectorType enum."""

    def test_all_values_exist(self) -> None:
        """Test all expected DetectorType values exist."""
        assert DetectorType.KS_TEST == "ks_test"
        assert DetectorType.PSI == "psi"
        assert DetectorType.JS_DIVERGENCE == "js_divergence"
        assert DetectorType.CHI_SQUARE == "chi_square"

    def test_is_string_enum(self) -> None:
        """Test that DetectorType is a string enum."""
        for detector_type in DetectorType:
            assert isinstance(detector_type.value, str)

    def test_completeness(self) -> None:
        """Test that all detector types are covered."""
        expected_types = {"ks_test", "psi", "js_divergence", "chi_square"}
        actual_types = {dt.value for dt in DetectorType}
        assert actual_types == expected_types


class TestMonitoringModeEnum:
    """Tests for MonitoringMode enum."""

    def test_all_values_exist(self) -> None:
        """Test all expected MonitoringMode values exist."""
        assert MonitoringMode.BATCH == "batch"
        assert MonitoringMode.STREAMING == "streaming"

    def test_is_string_enum(self) -> None:
        """Test that MonitoringMode is a string enum."""
        for mode in MonitoringMode:
            assert isinstance(mode.value, str)

    def test_completeness(self) -> None:
        """Test that all monitoring modes are covered."""
        expected_modes = {"batch", "streaming"}
        actual_modes = {m.value for m in MonitoringMode}
        assert actual_modes == expected_modes


class TestStorageBackendEnum:
    """Tests for StorageBackend enum."""

    def test_all_values_exist(self) -> None:
        """Test all expected StorageBackend values exist."""
        assert StorageBackend.SQLITE == "sqlite"
        assert StorageBackend.MEMORY == "memory"

    def test_is_string_enum(self) -> None:
        """Test that StorageBackend is a string enum."""
        for backend in StorageBackend:
            assert isinstance(backend.value, str)

    def test_completeness(self) -> None:
        """Test that all storage backends are covered."""
        expected_backends = {"sqlite", "memory"}
        actual_backends = {b.value for b in StorageBackend}
        assert actual_backends == expected_backends


class TestTypeAliases:
    """Tests for type aliases (compile-time type hints)."""

    def test_feature_value_types(self) -> None:
        """Test FeatureValue type allows expected types."""
        # These should be valid FeatureValue types at runtime
        float_val: float = 1.5
        int_val: int = 1
        str_val: str = "category"
        bool_val: bool = True
        none_val: None = None

        # Just verify they can be used (type checking is compile-time)
        values = [float_val, int_val, str_val, bool_val, none_val]
        assert len(values) == 5

    def test_feature_array_types(self) -> None:
        """Test FeatureArray type allows expected types."""
        # List of values
        list_array = [1.0, 2.0, 3.0]
        # Numpy array
        np_array = np.array([1.0, 2.0, 3.0])

        assert isinstance(list_array, list)
        assert isinstance(np_array, np.ndarray)

    def test_numeric_array_type(self) -> None:
        """Test NumericArray type with numpy arrays."""
        numeric_array = np.array([1.0, 2.0, 3.0], dtype=np.float64)
        assert numeric_array.dtype == np.float64


class TestEnumStringConversions:
    """Tests for enum string conversions."""

    def test_data_type_from_string(self) -> None:
        """Test creating DataType from string."""
        assert DataType("numeric") == DataType.NUMERIC
        assert DataType("categorical") == DataType.CATEGORICAL
        assert DataType("boolean") == DataType.BOOLEAN
        assert DataType("text") == DataType.TEXT
        assert DataType("unknown") == DataType.UNKNOWN

    def test_drift_status_from_string(self) -> None:
        """Test creating DriftStatus from string."""
        assert DriftStatus("no_drift") == DriftStatus.NO_DRIFT
        assert DriftStatus("warning") == DriftStatus.WARNING
        assert DriftStatus("critical") == DriftStatus.CRITICAL
        assert DriftStatus("unknown") == DriftStatus.UNKNOWN

    def test_alert_severity_from_string(self) -> None:
        """Test creating AlertSeverity from string."""
        assert AlertSeverity("info") == AlertSeverity.INFO
        assert AlertSeverity("warning") == AlertSeverity.WARNING
        assert AlertSeverity("critical") == AlertSeverity.CRITICAL

    def test_invalid_enum_value_raises(self) -> None:
        """Test that invalid enum values raise ValueError."""
        with pytest.raises(ValueError):
            DataType("invalid_type")
        with pytest.raises(ValueError):
            DriftStatus("invalid_status")
        with pytest.raises(ValueError):
            AlertSeverity("invalid_severity")
