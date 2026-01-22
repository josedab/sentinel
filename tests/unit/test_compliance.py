"""Tests for compliance module."""

from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import numpy as np
import pytest

from sentinel.compliance.audit import (
    AuditEventType,
    AuditSeverity,
    AuditEvent,
    AuditTrail,
)
from sentinel.compliance.checks import (
    ComplianceCategory,
    ComplianceStatus,
    ComplianceCheck,
    ComplianceResult,
    ComplianceChecker,
    RegulatoryFramework,
)
from sentinel.compliance.reports import (
    ReportFormat,
    ReportType,
    ReportSection,
    ComplianceReport,
    ReportGenerator,
)


# ============================================================================
# Audit Tests
# ============================================================================


class TestAuditEventType:
    """Tests for AuditEventType enum."""

    def test_model_events(self) -> None:
        """Test model event types."""
        assert AuditEventType.MODEL_CREATED.value == "model.created"
        assert AuditEventType.MODEL_DEPLOYED.value == "model.deployed"

    def test_access_events(self) -> None:
        """Test access event types."""
        assert AuditEventType.USER_LOGIN.value == "user.login"
        assert AuditEventType.ACCESS_DENIED.value == "access.denied"


class TestAuditSeverity:
    """Tests for AuditSeverity enum."""

    def test_values(self) -> None:
        """Test severity values."""
        assert AuditSeverity.INFO.value == "info"
        assert AuditSeverity.WARNING.value == "warning"
        assert AuditSeverity.CRITICAL.value == "critical"


class TestAuditEvent:
    """Tests for AuditEvent dataclass."""

    def test_create(self) -> None:
        """Test event creation."""
        event = AuditEvent.create(
            event_type=AuditEventType.MODEL_CREATED,
            user_id="user-123",
            tenant_id="tenant-456",
            resource_type="model",
            resource_id="model-789",
            action="Created new model",
        )

        assert event.event_type == AuditEventType.MODEL_CREATED
        assert event.user_id == "user-123"
        assert event.checksum is not None

    def test_verify_integrity(self) -> None:
        """Test integrity verification."""
        event = AuditEvent.create(
            event_type=AuditEventType.MODEL_CREATED,
            user_id="user-123",
        )

        assert event.verify_integrity() is True

        # Tamper with event
        event.user_id = "tampered"
        assert event.verify_integrity() is False

    def test_to_dict(self) -> None:
        """Test conversion to dict."""
        event = AuditEvent.create(
            event_type=AuditEventType.USER_LOGIN,
            user_id="user-123",
        )

        d = event.to_dict()

        assert d["event_type"] == "user.login"
        assert d["user_id"] == "user-123"


class TestAuditTrail:
    """Tests for AuditTrail."""

    @pytest.fixture
    def mock_storage(self) -> AsyncMock:
        """Create mock storage."""
        return AsyncMock()

    @pytest.fixture
    def audit(self, mock_storage: AsyncMock) -> AuditTrail:
        """Create audit trail instance."""
        return AuditTrail(mock_storage)

    @pytest.mark.asyncio
    async def test_log_event(
        self,
        audit: AuditTrail,
        mock_storage: AsyncMock,
    ) -> None:
        """Test logging an event."""
        event = await audit.log(
            event_type=AuditEventType.MODEL_CREATED,
            user_id="user-123",
            tenant_id="tenant-456",
            action="Created model",
        )

        assert event.event_type == AuditEventType.MODEL_CREATED
        mock_storage.save_audit_event.assert_called_once()

    @pytest.mark.asyncio
    async def test_log_model_event(
        self,
        audit: AuditTrail,
        mock_storage: AsyncMock,
    ) -> None:
        """Test logging model event."""
        event = await audit.log_model_event(
            event_type=AuditEventType.MODEL_DEPLOYED,
            model_id="model-123",
            user_id="user-456",
            tenant_id="tenant-789",
        )

        assert event.resource_type == "model"
        assert event.resource_id == "model-123"

    @pytest.mark.asyncio
    async def test_log_access_event(
        self,
        audit: AuditTrail,
        mock_storage: AsyncMock,
    ) -> None:
        """Test logging access event."""
        event = await audit.log_access_event(
            event_type=AuditEventType.USER_LOGIN,
            user_id="user-123",
            ip_address="192.168.1.1",
            success=True,
        )

        assert event.ip_address == "192.168.1.1"
        assert event.severity == AuditSeverity.INFO

    @pytest.mark.asyncio
    async def test_log_failed_access(
        self,
        audit: AuditTrail,
        mock_storage: AsyncMock,
    ) -> None:
        """Test logging failed access."""
        event = await audit.log_access_event(
            event_type=AuditEventType.ACCESS_DENIED,
            user_id="user-123",
            success=False,
        )

        assert event.severity == AuditSeverity.WARNING

    @pytest.mark.asyncio
    async def test_query(
        self,
        audit: AuditTrail,
        mock_storage: AsyncMock,
    ) -> None:
        """Test querying events."""
        mock_events = [
            AuditEvent.create(AuditEventType.MODEL_CREATED, user_id="user-1"),
            AuditEvent.create(AuditEventType.MODEL_UPDATED, user_id="user-1"),
        ]
        mock_storage.query_audit_events.return_value = mock_events

        events = await audit.query(
            user_id="user-1",
            event_types=[AuditEventType.MODEL_CREATED],
        )

        assert len(events) == 2

    @pytest.mark.asyncio
    async def test_export_json(
        self,
        audit: AuditTrail,
        mock_storage: AsyncMock,
    ) -> None:
        """Test exporting events as JSON."""
        mock_events = [
            AuditEvent.create(AuditEventType.MODEL_CREATED, user_id="user-1"),
        ]
        mock_storage.query_audit_events.return_value = mock_events

        export = await audit.export_events(
            tenant_id="tenant-123",
            start_time=datetime(2024, 1, 1),
            end_time=datetime(2024, 1, 31),
            format="json",
        )

        assert "model.created" in export

    @pytest.mark.asyncio
    async def test_export_csv(
        self,
        audit: AuditTrail,
        mock_storage: AsyncMock,
    ) -> None:
        """Test exporting events as CSV."""
        mock_events = [
            AuditEvent.create(AuditEventType.MODEL_CREATED, user_id="user-1"),
        ]
        mock_storage.query_audit_events.return_value = mock_events

        export = await audit.export_events(
            tenant_id="tenant-123",
            start_time=datetime(2024, 1, 1),
            end_time=datetime(2024, 1, 31),
            format="csv",
        )

        assert "event_id" in export

    def test_correlation_id(self, audit: AuditTrail) -> None:
        """Test setting correlation ID."""
        audit.set_correlation_id("corr-123")
        assert audit._correlation_id == "corr-123"

        audit.clear_correlation_id()
        assert audit._correlation_id is None


# ============================================================================
# Compliance Check Tests
# ============================================================================


class TestComplianceCategory:
    """Tests for ComplianceCategory enum."""

    def test_values(self) -> None:
        """Test category values."""
        assert ComplianceCategory.FAIRNESS.value == "fairness"
        assert ComplianceCategory.BIAS.value == "bias"
        assert ComplianceCategory.DATA_PRIVACY.value == "data_privacy"


class TestComplianceStatus:
    """Tests for ComplianceStatus enum."""

    def test_values(self) -> None:
        """Test status values."""
        assert ComplianceStatus.PASSED.value == "passed"
        assert ComplianceStatus.FAILED.value == "failed"
        assert ComplianceStatus.WARNING.value == "warning"


class TestComplianceCheck:
    """Tests for ComplianceCheck dataclass."""

    def test_creation(self) -> None:
        """Test check creation."""
        check = ComplianceCheck(
            check_id="test-check",
            name="Test Check",
            description="A test compliance check",
            category=ComplianceCategory.FAIRNESS,
            severity=4,
            frameworks=[RegulatoryFramework.GDPR],
        )

        assert check.check_id == "test-check"
        assert check.severity == 4

    def test_to_dict(self) -> None:
        """Test conversion to dict."""
        check = ComplianceCheck(
            check_id="test-check",
            name="Test Check",
            description="Test",
            category=ComplianceCategory.BIAS,
        )

        d = check.to_dict()

        assert d["category"] == "bias"


class TestComplianceResult:
    """Tests for ComplianceResult dataclass."""

    def test_passed(self) -> None:
        """Test creating passed result."""
        result = ComplianceResult.passed(
            check_id="test-check",
            message="All good",
            score=95.0,
        )

        assert result.status == ComplianceStatus.PASSED
        assert result.score == 95.0

    def test_failed(self) -> None:
        """Test creating failed result."""
        result = ComplianceResult.failed(
            check_id="test-check",
            message="Check failed",
            recommendations=["Fix this", "Fix that"],
        )

        assert result.status == ComplianceStatus.FAILED
        assert len(result.recommendations) == 2

    def test_warning(self) -> None:
        """Test creating warning result."""
        result = ComplianceResult.warning(
            check_id="test-check",
            message="Needs attention",
        )

        assert result.status == ComplianceStatus.WARNING

    def test_to_dict(self) -> None:
        """Test conversion to dict."""
        result = ComplianceResult.passed("test-check")
        d = result.to_dict()

        assert d["status"] == "passed"


class TestComplianceChecker:
    """Tests for ComplianceChecker."""

    @pytest.fixture
    def mock_storage(self) -> AsyncMock:
        """Create mock storage."""
        return AsyncMock()

    @pytest.fixture
    def checker(self, mock_storage: AsyncMock) -> ComplianceChecker:
        """Create checker instance."""
        return ComplianceChecker(mock_storage)

    def test_default_checks_registered(self, checker: ComplianceChecker) -> None:
        """Test default checks are registered."""
        checks = checker.get_checks()
        assert len(checks) > 0

    def test_get_checks_by_category(self, checker: ComplianceChecker) -> None:
        """Test filtering checks by category."""
        fairness_checks = checker.get_checks(category=ComplianceCategory.FAIRNESS)
        assert all(c.category == ComplianceCategory.FAIRNESS for c in fairness_checks)

    def test_get_checks_by_framework(self, checker: ComplianceChecker) -> None:
        """Test filtering checks by framework."""
        gdpr_checks = checker.get_checks(framework=RegulatoryFramework.GDPR)
        assert all(RegulatoryFramework.GDPR in c.frameworks for c in gdpr_checks)

    def test_register_check(self, checker: ComplianceChecker) -> None:
        """Test registering custom check."""
        custom_check = ComplianceCheck(
            check_id="custom-check",
            name="Custom Check",
            description="Custom compliance check",
            category=ComplianceCategory.SECURITY,
        )

        checker.register_check(custom_check)

        assert "custom-check" in checker._checks

    @pytest.mark.asyncio
    async def test_run_check(
        self,
        checker: ComplianceChecker,
        mock_storage: AsyncMock,
    ) -> None:
        """Test running a check."""
        result = await checker.run_check(
            check_id="fairness-demographic-parity",
            model_id="model-123",
        )

        assert result.check_id == "fairness-demographic-parity"

    @pytest.mark.asyncio
    async def test_run_unknown_check(
        self,
        checker: ComplianceChecker,
        mock_storage: AsyncMock,
    ) -> None:
        """Test running unknown check."""
        result = await checker.run_check(
            check_id="unknown-check",
            model_id="model-123",
        )

        assert result.status == ComplianceStatus.ERROR

    @pytest.mark.asyncio
    async def test_check_fairness_passed(
        self,
        checker: ComplianceChecker,
        mock_storage: AsyncMock,
    ) -> None:
        """Test fairness check passes."""
        predictions = np.array([0.5, 0.6, 0.55, 0.45, 0.5, 0.55])
        sensitive = np.array(["A", "A", "A", "B", "B", "B"])

        check = checker._checks["fairness-demographic-parity"]
        result = await checker._check_fairness(
            check=check,
            model_id="model-123",
            predictions=predictions,
            sensitive_attribute=sensitive,
        )

        assert result.status == ComplianceStatus.PASSED

    @pytest.mark.asyncio
    async def test_check_fairness_failed(
        self,
        checker: ComplianceChecker,
        mock_storage: AsyncMock,
    ) -> None:
        """Test fairness check fails."""
        predictions = np.array([0.9, 0.85, 0.95, 0.2, 0.15, 0.25])
        sensitive = np.array(["A", "A", "A", "B", "B", "B"])

        check = checker._checks["fairness-demographic-parity"]
        result = await checker._check_fairness(
            check=check,
            model_id="model-123",
            predictions=predictions,
            sensitive_attribute=sensitive,
        )

        assert result.status == ComplianceStatus.FAILED

    @pytest.mark.asyncio
    async def test_check_model(
        self,
        checker: ComplianceChecker,
        mock_storage: AsyncMock,
    ) -> None:
        """Test running all checks for a model."""
        results = await checker.check_model(
            model_id="model-123",
            tenant_id="tenant-456",
            categories=[ComplianceCategory.DOCUMENTATION],
        )

        assert len(results) > 0

    @pytest.mark.asyncio
    async def test_get_compliance_score(
        self,
        checker: ComplianceChecker,
        mock_storage: AsyncMock,
    ) -> None:
        """Test calculating compliance score."""
        mock_results = [
            ComplianceResult.passed("check-1", score=100),
            ComplianceResult.warning("check-2", message="Needs attention", score=70),
        ]
        mock_storage.get_latest_compliance_results.return_value = mock_results

        score = await checker.get_compliance_score("model-123")

        assert "score" in score
        assert score["status"] in ["compliant", "needs_review", "non_compliant"]


# ============================================================================
# Report Tests
# ============================================================================


class TestReportFormat:
    """Tests for ReportFormat enum."""

    def test_values(self) -> None:
        """Test format values."""
        assert ReportFormat.JSON.value == "json"
        assert ReportFormat.HTML.value == "html"
        assert ReportFormat.MARKDOWN.value == "markdown"


class TestReportType:
    """Tests for ReportType enum."""

    def test_values(self) -> None:
        """Test type values."""
        assert ReportType.FULL_AUDIT.value == "full_audit"
        assert ReportType.MODEL_COMPLIANCE.value == "model_compliance"


class TestReportSection:
    """Tests for ReportSection dataclass."""

    def test_creation(self) -> None:
        """Test section creation."""
        section = ReportSection(
            title="Test Section",
            content="Section content",
            status="passed",
            findings=["Finding 1", "Finding 2"],
        )

        assert section.title == "Test Section"
        assert len(section.findings) == 2

    def test_to_dict(self) -> None:
        """Test conversion to dict."""
        section = ReportSection(title="Test", status="warning")
        d = section.to_dict()

        assert d["status"] == "warning"


class TestComplianceReport:
    """Tests for ComplianceReport dataclass."""

    def test_create(self) -> None:
        """Test report creation."""
        report = ComplianceReport.create(
            report_type=ReportType.FULL_AUDIT,
            title="Test Report",
            period_start=datetime(2024, 1, 1),
            period_end=datetime(2024, 1, 31),
            tenant_id="tenant-123",
        )

        assert report.report_type == ReportType.FULL_AUDIT
        assert report.tenant_id == "tenant-123"

    def test_add_section(self) -> None:
        """Test adding sections."""
        report = ComplianceReport.create(
            report_type=ReportType.FULL_AUDIT,
            title="Test",
            period_start=datetime(2024, 1, 1),
            period_end=datetime(2024, 1, 31),
        )

        section = ReportSection(title="Section 1", status="passed")
        report.add_section(section)

        assert len(report.sections) == 1

    def test_to_dict(self) -> None:
        """Test conversion to dict."""
        report = ComplianceReport.create(
            report_type=ReportType.MODEL_COMPLIANCE,
            title="Test",
            period_start=datetime(2024, 1, 1),
            period_end=datetime(2024, 1, 31),
        )

        d = report.to_dict()

        assert d["report_type"] == "model_compliance"


class TestReportGenerator:
    """Tests for ReportGenerator."""

    @pytest.fixture
    def mock_storage(self) -> AsyncMock:
        """Create mock storage."""
        return AsyncMock()

    @pytest.fixture
    def mock_checker(self) -> MagicMock:
        """Create mock checker."""
        checker = MagicMock()
        checker._checks = {
            "test-check": ComplianceCheck(
                check_id="test-check",
                name="Test",
                description="Test check",
                category=ComplianceCategory.FAIRNESS,
            )
        }
        return checker

    @pytest.fixture
    def mock_audit(self) -> AsyncMock:
        """Create mock audit trail."""
        return AsyncMock()

    @pytest.fixture
    def generator(
        self,
        mock_storage: AsyncMock,
        mock_checker: MagicMock,
        mock_audit: AsyncMock,
    ) -> ReportGenerator:
        """Create report generator."""
        return ReportGenerator(mock_storage, mock_checker, mock_audit)

    @pytest.mark.asyncio
    async def test_generate_audit_report(
        self,
        generator: ReportGenerator,
        mock_storage: AsyncMock,
        mock_audit: AsyncMock,
    ) -> None:
        """Test generating audit report."""
        mock_storage.list_models.return_value = []
        mock_audit.query.return_value = []

        report = await generator.generate_audit_report(
            tenant_id="tenant-123",
            start_date=datetime(2024, 1, 1),
            end_date=datetime(2024, 1, 31),
        )

        assert report.report_type == ReportType.FULL_AUDIT
        assert len(report.sections) > 0
        mock_storage.save_compliance_report.assert_called_once()

    @pytest.mark.asyncio
    async def test_generate_model_report(
        self,
        generator: ReportGenerator,
        mock_storage: AsyncMock,
        mock_checker: MagicMock,
    ) -> None:
        """Test generating model report."""
        mock_checker.check_model = AsyncMock(return_value=[
            ComplianceResult.passed("test-check", score=100),
        ])

        report = await generator.generate_model_report(
            model_id="model-123",
            tenant_id="tenant-456",
        )

        assert report.report_type == ReportType.MODEL_COMPLIANCE
        assert report.model_id == "model-123"

    @pytest.mark.asyncio
    async def test_generate_fairness_report(
        self,
        generator: ReportGenerator,
        mock_storage: AsyncMock,
    ) -> None:
        """Test generating fairness report."""
        predictions = [0.5, 0.6, 0.4, 0.7, 0.3, 0.5]
        protected = {"gender": ["M", "M", "M", "F", "F", "F"]}

        report = await generator.generate_fairness_report(
            model_id="model-123",
            predictions=predictions,
            protected_attributes=protected,
        )

        assert report.report_type == ReportType.FAIRNESS_ASSESSMENT
        # Should have overview + gender attribute sections
        assert len(report.sections) >= 2

    @pytest.mark.asyncio
    async def test_export_json(
        self,
        generator: ReportGenerator,
    ) -> None:
        """Test exporting as JSON."""
        report = ComplianceReport.create(
            report_type=ReportType.FULL_AUDIT,
            title="Test",
            period_start=datetime(2024, 1, 1),
            period_end=datetime(2024, 1, 31),
        )

        export = await generator.export(report, ReportFormat.JSON)

        assert "report_id" in export
        assert "full_audit" in export

    @pytest.mark.asyncio
    async def test_export_markdown(
        self,
        generator: ReportGenerator,
    ) -> None:
        """Test exporting as Markdown."""
        report = ComplianceReport.create(
            report_type=ReportType.FULL_AUDIT,
            title="Test Report",
            period_start=datetime(2024, 1, 1),
            period_end=datetime(2024, 1, 31),
        )
        report.add_section(ReportSection(
            title="Section 1",
            content="Content",
            status="passed",
            findings=["Finding 1"],
        ))

        export = await generator.export(report, ReportFormat.MARKDOWN)

        assert "# Test Report" in export
        assert "## Summary" in export
        assert "### Section 1" in export

    @pytest.mark.asyncio
    async def test_export_html(
        self,
        generator: ReportGenerator,
    ) -> None:
        """Test exporting as HTML."""
        report = ComplianceReport.create(
            report_type=ReportType.FULL_AUDIT,
            title="Test Report",
            period_start=datetime(2024, 1, 1),
            period_end=datetime(2024, 1, 31),
        )

        export = await generator.export(report, ReportFormat.HTML)

        assert "<!DOCTYPE html>" in export
        assert "Test Report" in export

    @pytest.mark.asyncio
    async def test_export_csv(
        self,
        generator: ReportGenerator,
    ) -> None:
        """Test exporting as CSV."""
        report = ComplianceReport.create(
            report_type=ReportType.FULL_AUDIT,
            title="Test",
            period_start=datetime(2024, 1, 1),
            period_end=datetime(2024, 1, 31),
        )
        report.add_section(ReportSection(
            title="Section 1",
            status="passed",
        ))

        export = await generator.export(report, ReportFormat.CSV)

        assert "section_title" in export
        assert "Section 1" in export

    def test_calculate_overall_score(
        self,
        generator: ReportGenerator,
    ) -> None:
        """Test overall score calculation."""
        report = ComplianceReport.create(
            report_type=ReportType.FULL_AUDIT,
            title="Test",
            period_start=datetime(2024, 1, 1),
            period_end=datetime(2024, 1, 31),
        )
        report.add_section(ReportSection(title="S1", status="passed"))
        report.add_section(ReportSection(title="S2", status="passed"))
        report.add_section(ReportSection(title="S3", status="warning"))

        score = generator._calculate_overall_score(report)

        # (100 + 100 + 70) / 3 = 90
        assert score == 90.0

    def test_generate_summary(
        self,
        generator: ReportGenerator,
    ) -> None:
        """Test summary generation."""
        report = ComplianceReport.create(
            report_type=ReportType.FULL_AUDIT,
            title="Test",
            period_start=datetime(2024, 1, 1),
            period_end=datetime(2024, 1, 31),
        )
        report.overall_score = 85.0
        report.add_section(ReportSection(title="S1", status="passed"))
        report.add_section(ReportSection(title="S2", status="warning"))

        summary = generator._generate_summary(report)

        assert "85.0%" in summary
        assert "1 passed" in summary
        assert "1 warnings" in summary
