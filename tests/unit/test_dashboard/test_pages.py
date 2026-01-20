"""Tests for dashboard page rendering functions."""

from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest


class MockResponse:
    """Mock HTTP response for testing."""

    def __init__(
        self,
        json_data: dict | list | None = None,
        status_code: int = 200,
        raise_error: bool = False,
    ) -> None:
        self._json_data = json_data
        self.status_code = status_code
        self._raise_error = raise_error

    def json(self) -> dict | list | None:
        return self._json_data

    def raise_for_status(self) -> None:
        if self._raise_error:
            raise Exception("HTTP Error")


@pytest.fixture
def mock_api_client() -> MagicMock:
    """Create a mock API client."""
    return MagicMock()


class TestOverviewPageImports:
    """Tests for overview page module structure."""

    def test_render_overview_page_exists(self) -> None:
        """Test that render_overview_page function exists."""
        from sentinel.dashboard.pages.overview import render_overview_page

        assert callable(render_overview_page)

    def test_handles_api_error(self, mock_api_client: MagicMock) -> None:
        """Test handling API errors gracefully."""
        with patch("sentinel.dashboard.pages.overview.st") as mock_st:
            mock_api_client.get.return_value = MockResponse(raise_error=True)

            from sentinel.dashboard.pages.overview import render_overview_page

            render_overview_page(mock_api_client)

            mock_st.error.assert_called()

    def test_handles_no_models(self, mock_api_client: MagicMock) -> None:
        """Test rendering when no models are registered."""
        with patch("sentinel.dashboard.pages.overview.st") as mock_st:
            mock_api_client.get.return_value = MockResponse(
                json_data={"items": [], "total": 0}
            )

            from sentinel.dashboard.pages.overview import render_overview_page

            render_overview_page(mock_api_client)

            mock_st.info.assert_called()


class TestAlertsPageImports:
    """Tests for alerts page module structure."""

    def test_render_alerts_page_exists(self) -> None:
        """Test that render_alerts_page function exists."""
        from sentinel.dashboard.pages.alerts import render_alerts_page

        assert callable(render_alerts_page)


class TestDriftPageImports:
    """Tests for drift page module structure."""

    def test_render_drift_page_exists(self) -> None:
        """Test that render_drift_page function exists."""
        from sentinel.dashboard.pages.drift import render_drift_page

        assert callable(render_drift_page)

    def test_handles_api_error(self, mock_api_client: MagicMock) -> None:
        """Test handling API errors gracefully."""
        with patch("sentinel.dashboard.pages.drift.st") as mock_st:
            mock_api_client.get.return_value = MockResponse(raise_error=True)

            from sentinel.dashboard.pages.drift import render_drift_page

            render_drift_page(mock_api_client)

            # Should call header and handle error
            mock_st.header.assert_called_with("Drift Analysis")


class TestFeaturesPageImports:
    """Tests for features page module structure."""

    def test_render_features_page_exists(self) -> None:
        """Test that render_features_page function exists."""
        from sentinel.dashboard.pages.features import render_features_page

        assert callable(render_features_page)

    def test_handles_api_error(self, mock_api_client: MagicMock) -> None:
        """Test handling API errors gracefully."""
        with patch("sentinel.dashboard.pages.features.st") as mock_st:
            mock_api_client.get.return_value = MockResponse(raise_error=True)

            from sentinel.dashboard.pages.features import render_features_page

            render_features_page(mock_api_client)

            # Should call header and handle error
            mock_st.header.assert_called_with("Feature Explorer")


class TestPageModuleStructure:
    """Tests for page module structure."""

    def test_overview_module_has_expected_functions(self) -> None:
        """Test that overview module has expected exports."""
        from sentinel.dashboard.pages import overview

        assert hasattr(overview, "render_overview_page")

    def test_alerts_module_has_expected_functions(self) -> None:
        """Test that alerts module has expected exports."""
        from sentinel.dashboard.pages import alerts

        assert hasattr(alerts, "render_alerts_page")

    def test_drift_module_has_expected_functions(self) -> None:
        """Test that drift module has expected exports."""
        from sentinel.dashboard.pages import drift

        assert hasattr(drift, "render_drift_page")

    def test_features_module_has_expected_functions(self) -> None:
        """Test that features module has expected exports."""
        from sentinel.dashboard.pages import features

        assert hasattr(features, "render_features_page")
