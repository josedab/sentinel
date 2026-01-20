"""Tests for the Streamlit dashboard application."""

from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest

from sentinel.core.models import (
    Alert,
    DriftReport,
    DriftResult,
    Feature,
    ModelConfig,
    ReferenceDataset,
)
from sentinel.core.types import AlertSeverity, DataType, DriftStatus


@pytest.fixture
def mock_client() -> MagicMock:
    """Create a mock SentinelClient."""
    client = MagicMock()
    client.health_check.return_value = {"status": "healthy"}
    return client


@pytest.fixture
def sample_model() -> ModelConfig:
    """Create a sample model configuration."""
    return ModelConfig(
        id="model-123",
        name="test-model",
        version="1.0.0",
        features=[
            Feature(name="age", data_type=DataType.NUMERIC),
            Feature(name="income", data_type=DataType.NUMERIC),
        ],
    )


@pytest.fixture
def sample_drift_report(sample_model: ModelConfig) -> DriftReport:
    """Create a sample drift report."""
    now = datetime.utcnow()
    return DriftReport(
        id="report-456",
        model_id=sample_model.id,
        timestamp=now,
        reference_start=now,
        reference_end=now,
        current_start=now,
        current_end=now,
        n_reference=1000,
        n_current=100,
        feature_results=[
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
        ],
        overall_status=DriftStatus.WARNING,
        overall_score=0.15,
    )


@pytest.fixture
def sample_reference_dataset(sample_model: ModelConfig) -> ReferenceDataset:
    """Create a sample reference dataset."""
    return ReferenceDataset(
        model_id=sample_model.id,
        n_samples=1000,
        feature_statistics={
            "age": {"mean": 35, "std": 10},
            "income": {"mean": 50000, "std": 15000},
        },
    )


@pytest.fixture
def sample_alert(sample_model: ModelConfig) -> Alert:
    """Create a sample alert."""
    return Alert(
        id="alert-789",
        model_id=sample_model.id,
        severity=AlertSeverity.WARNING,
        title="Drift Detected",
        message="Significant drift detected in income feature",
        acknowledged=False,
    )


class MockSessionState:
    """Mock session_state that supports both dict-like and attribute access."""

    def __init__(self, data: dict | None = None) -> None:
        # Use object.__setattr__ to bypass our custom __setattr__
        object.__setattr__(self, "_data", data if data is not None else {})

    def __contains__(self, key: str) -> bool:
        return key in self._data

    def __getattr__(self, key: str) -> MagicMock:
        if key == "_data":
            return object.__getattribute__(self, "_data")
        return self._data.get(key, MagicMock())

    def __setattr__(self, key: str, value: MagicMock) -> None:
        if key == "_data":
            object.__setattr__(self, key, value)
        else:
            self._data[key] = value


class TestGetClient:
    """Tests for get_client function."""

    def test_get_client_creates_client(self) -> None:
        """Test that get_client creates a SentinelClient."""
        with patch("sentinel.dashboard.app.st") as mock_st:
            # Mock session_state to simulate no existing client
            mock_st.session_state = MockSessionState({})

            with patch("sentinel.dashboard.app.get_config") as mock_config:
                mock_config.return_value = MagicMock()
                mock_config.return_value.dashboard.api_url = "http://localhost:8000"

                with patch("sentinel.dashboard.app.SentinelClient") as mock_client_class:
                    mock_client_class.return_value = MagicMock()

                    from sentinel.dashboard.app import get_client

                    client = get_client()

                    mock_client_class.assert_called_once_with(
                        base_url="http://localhost:8000"
                    )

    def test_get_client_reuses_existing(self) -> None:
        """Test that get_client reuses existing client from session state."""
        with patch("sentinel.dashboard.app.st") as mock_st:
            existing_client = MagicMock()
            mock_st.session_state = MockSessionState({"client": existing_client})

            with patch("sentinel.dashboard.app.get_config") as mock_config:
                mock_config.return_value = MagicMock()
                mock_config.return_value.dashboard.api_url = "http://localhost:8000"

                from sentinel.dashboard.app import get_client

                client = get_client()

                assert client == existing_client

    def test_get_client_uses_env_var(self) -> None:
        """Test that get_client uses environment variable."""
        with patch("sentinel.dashboard.app.st") as mock_st:
            mock_st.session_state = MockSessionState({})

            with patch("sentinel.dashboard.app.os.getenv") as mock_getenv:
                mock_getenv.return_value = "http://custom:9000"

                with patch("sentinel.dashboard.app.get_config") as mock_config:
                    mock_config.return_value = MagicMock()
                    mock_config.return_value.dashboard.api_url = "http://default:8000"

                    with patch("sentinel.dashboard.app.SentinelClient") as mock_client_class:
                        mock_client_class.return_value = MagicMock()

                        from sentinel.dashboard.app import get_client

                        client = get_client()

                        mock_client_class.assert_called_once_with(
                            base_url="http://custom:9000"
                        )


class TestRenderOverview:
    """Tests for render_overview function."""

    def test_render_overview_with_models(
        self, mock_client: MagicMock, sample_model: ModelConfig
    ) -> None:
        """Test rendering overview with models."""
        with patch("sentinel.dashboard.app.st") as mock_st:
            mock_client.list_models.return_value = ([sample_model], 1)
            mock_client.get_drift_status.return_value = {
                "status": "no_drift",
                "overall_score": 0.05,
            }

            from sentinel.dashboard.app import render_overview

            render_overview(mock_client)

            mock_st.header.assert_called_once_with("Model Overview")
            mock_client.list_models.assert_called_once()

    def test_render_overview_no_models(self, mock_client: MagicMock) -> None:
        """Test rendering overview with no models."""
        with patch("sentinel.dashboard.app.st") as mock_st:
            mock_client.list_models.return_value = ([], 0)

            from sentinel.dashboard.app import render_overview

            render_overview(mock_client)

            mock_st.info.assert_called()

    def test_render_overview_handles_error(self, mock_client: MagicMock) -> None:
        """Test rendering overview handles API errors."""
        with patch("sentinel.dashboard.app.st") as mock_st:
            mock_client.list_models.side_effect = Exception("API Error")

            from sentinel.dashboard.app import render_overview

            render_overview(mock_client)

            mock_st.error.assert_called()


class TestRenderDriftAnalysis:
    """Tests for render_drift_analysis function."""

    def test_render_drift_analysis_with_reports(
        self, mock_client: MagicMock, sample_model: ModelConfig, sample_drift_report: DriftReport
    ) -> None:
        """Test rendering drift analysis with reports."""
        with patch("sentinel.dashboard.app.st") as mock_st:
            # Mock columns to return 3 mock objects for unpacking
            mock_cols = [MagicMock() for _ in range(3)]
            mock_st.columns.return_value = mock_cols

            mock_st.selectbox.return_value = sample_model.name
            mock_client.list_models.return_value = ([sample_model], 1)
            mock_client.get_drift_history.return_value = ([sample_drift_report], 1)

            from sentinel.dashboard.app import render_drift_analysis

            render_drift_analysis(mock_client)

            mock_st.header.assert_called_once_with("Drift Analysis")

    def test_render_drift_analysis_no_models(self, mock_client: MagicMock) -> None:
        """Test rendering drift analysis with no models."""
        with patch("sentinel.dashboard.app.st") as mock_st:
            mock_client.list_models.return_value = ([], 0)

            from sentinel.dashboard.app import render_drift_analysis

            render_drift_analysis(mock_client)

            mock_st.info.assert_called()

    def test_render_drift_analysis_no_reports(
        self, mock_client: MagicMock, sample_model: ModelConfig
    ) -> None:
        """Test rendering drift analysis with no reports."""
        with patch("sentinel.dashboard.app.st") as mock_st:
            mock_st.selectbox.return_value = sample_model.name
            mock_client.list_models.return_value = ([sample_model], 1)
            mock_client.get_drift_history.return_value = ([], 0)

            from sentinel.dashboard.app import render_drift_analysis

            render_drift_analysis(mock_client)

            mock_st.info.assert_called()


class TestRenderFeatureExplorer:
    """Tests for render_feature_explorer function."""

    def test_render_feature_explorer_with_features(
        self, mock_client: MagicMock, sample_model: ModelConfig, sample_reference_dataset: ReferenceDataset
    ) -> None:
        """Test rendering feature explorer with features."""
        with patch("sentinel.dashboard.app.st") as mock_st:
            mock_st.selectbox.return_value = sample_model.name
            mock_client.list_models.return_value = ([sample_model], 1)
            mock_client.get_model.return_value = sample_model
            mock_client.get_reference_data.return_value = sample_reference_dataset

            from sentinel.dashboard.app import render_feature_explorer

            render_feature_explorer(mock_client)

            mock_st.header.assert_called_once_with("Feature Explorer")
            mock_client.get_model.assert_called_once_with(sample_model.id)

    def test_render_feature_explorer_no_models(self, mock_client: MagicMock) -> None:
        """Test rendering feature explorer with no models."""
        with patch("sentinel.dashboard.app.st") as mock_st:
            mock_client.list_models.return_value = ([], 0)

            from sentinel.dashboard.app import render_feature_explorer

            render_feature_explorer(mock_client)

            mock_st.info.assert_called()

    def test_render_feature_explorer_no_features(
        self, mock_client: MagicMock, sample_model: ModelConfig
    ) -> None:
        """Test rendering feature explorer with no features."""
        with patch("sentinel.dashboard.app.st") as mock_st:
            sample_model.features = []
            mock_st.selectbox.return_value = sample_model.name
            mock_client.list_models.return_value = ([sample_model], 1)
            mock_client.get_model.return_value = sample_model
            mock_client.get_reference_data.side_effect = Exception("No reference data")

            from sentinel.dashboard.app import render_feature_explorer

            render_feature_explorer(mock_client)


class TestRenderAlerts:
    """Tests for render_alerts function."""

    def test_render_alerts_with_alerts(
        self, mock_client: MagicMock, sample_model: ModelConfig, sample_alert: Alert
    ) -> None:
        """Test rendering alerts with alerts."""
        with patch("sentinel.dashboard.app.st") as mock_st:
            # Mock columns to return tuple that can be unpacked
            mock_col1, mock_col2 = MagicMock(), MagicMock()
            mock_st.columns.return_value = [mock_col1, mock_col2]

            mock_st.checkbox.return_value = False
            mock_st.selectbox.return_value = "All Models"
            mock_client.list_models.return_value = ([sample_model], 1)
            mock_client.list_alerts.return_value = ([sample_alert], 1)

            from sentinel.dashboard.app import render_alerts

            render_alerts(mock_client)

            mock_st.header.assert_called_once_with("Alerts")
            mock_client.list_alerts.assert_called()

    def test_render_alerts_no_alerts(
        self, mock_client: MagicMock, sample_model: ModelConfig
    ) -> None:
        """Test rendering alerts with no alerts."""
        with patch("sentinel.dashboard.app.st") as mock_st:
            mock_col1, mock_col2 = MagicMock(), MagicMock()
            mock_st.columns.return_value = [mock_col1, mock_col2]

            mock_st.checkbox.return_value = False
            mock_st.selectbox.return_value = "All Models"
            mock_client.list_models.return_value = ([sample_model], 1)
            mock_client.list_alerts.return_value = ([], 0)

            from sentinel.dashboard.app import render_alerts

            render_alerts(mock_client)

            mock_st.success.assert_called()

    def test_render_alerts_filter_by_model(
        self, mock_client: MagicMock, sample_model: ModelConfig, sample_alert: Alert
    ) -> None:
        """Test rendering alerts filtered by model."""
        with patch("sentinel.dashboard.app.st") as mock_st:
            mock_col1, mock_col2 = MagicMock(), MagicMock()
            mock_st.columns.return_value = [mock_col1, mock_col2]

            mock_st.checkbox.return_value = False
            mock_st.selectbox.return_value = sample_model.name
            mock_client.list_models.return_value = ([sample_model], 1)
            mock_client.list_alerts.return_value = ([sample_alert], 1)

            from sentinel.dashboard.app import render_alerts

            render_alerts(mock_client)

            call_kwargs = mock_client.list_alerts.call_args[1]
            assert call_kwargs["model_id"] == sample_model.id

    def test_render_alerts_handles_error(self, mock_client: MagicMock) -> None:
        """Test rendering alerts handles errors."""
        with patch("sentinel.dashboard.app.st") as mock_st:
            mock_col1, mock_col2 = MagicMock(), MagicMock()
            mock_st.columns.return_value = [mock_col1, mock_col2]

            mock_st.checkbox.return_value = False
            mock_st.selectbox.return_value = "All Models"
            mock_client.list_models.side_effect = Exception("API Error")

            from sentinel.dashboard.app import render_alerts

            render_alerts(mock_client)


class TestMainPage:
    """Tests for main_page function."""

    def test_main_page_healthy_api(self, mock_client: MagicMock) -> None:
        """Test main page with healthy API."""
        with patch("sentinel.dashboard.app.st") as mock_st:
            with patch("sentinel.dashboard.app.get_client") as mock_get_client:
                mock_get_client.return_value = mock_client
                mock_st.sidebar.selectbox.return_value = "Overview"
                mock_client.list_models.return_value = ([], 0)

                from sentinel.dashboard.app import main_page

                main_page()

                mock_st.set_page_config.assert_called_once()
                mock_st.title.assert_called_once()

    def test_main_page_unhealthy_api(self, mock_client: MagicMock) -> None:
        """Test main page with unhealthy API."""
        with patch("sentinel.dashboard.app.st") as mock_st:
            with patch("sentinel.dashboard.app.get_client") as mock_get_client:
                mock_get_client.return_value = mock_client
                mock_client.health_check.side_effect = Exception("Connection refused")

                from sentinel.dashboard.app import main_page

                main_page()

                mock_st.error.assert_called()


class TestMain:
    """Tests for main function."""

    def test_main_calls_main_page(self) -> None:
        """Test that main calls main_page."""
        with patch("sentinel.dashboard.app.main_page") as mock_main_page:
            from sentinel.dashboard.app import main

            main()

            mock_main_page.assert_called_once()
