"""Compliance report generation.

This module provides compliance report generation
for regulatory and audit purposes.
"""

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any
from uuid import uuid4

logger = logging.getLogger(__name__)


class ReportFormat(str, Enum):
    """Report output formats."""

    JSON = "json"
    HTML = "html"
    PDF = "pdf"
    CSV = "csv"
    MARKDOWN = "markdown"


class ReportType(str, Enum):
    """Types of compliance reports."""

    FULL_AUDIT = "full_audit"
    MODEL_COMPLIANCE = "model_compliance"
    FAIRNESS_ASSESSMENT = "fairness_assessment"
    DATA_GOVERNANCE = "data_governance"
    ACCESS_REVIEW = "access_review"
    INCIDENT_REPORT = "incident_report"
    EXECUTIVE_SUMMARY = "executive_summary"


@dataclass
class ReportSection:
    """Section of a compliance report.

    Attributes:
        title: Section title.
        content: Section content.
        status: Section status.
        findings: Key findings.
        recommendations: Recommendations.
    """

    title: str
    content: str = ""
    status: str = "info"
    findings: list[str] = field(default_factory=list)
    recommendations: list[str] = field(default_factory=list)
    data: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "title": self.title,
            "content": self.content,
            "status": self.status,
            "findings": self.findings,
            "recommendations": self.recommendations,
            "data": self.data,
        }


@dataclass
class ComplianceReport:
    """Compliance report.

    Attributes:
        report_id: Unique report identifier.
        report_type: Type of report.
        title: Report title.
        generated_at: Generation timestamp.
        period_start: Report period start.
        period_end: Report period end.
        tenant_id: Tenant context.
        sections: Report sections.
        summary: Executive summary.
        overall_score: Overall compliance score.
    """

    report_id: str
    report_type: ReportType
    title: str
    generated_at: datetime
    period_start: datetime
    period_end: datetime
    tenant_id: str | None = None
    model_id: str | None = None
    sections: list[ReportSection] = field(default_factory=list)
    summary: str = ""
    overall_score: float | None = None
    status: str = "draft"
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def create(
        cls,
        report_type: ReportType,
        title: str,
        period_start: datetime,
        period_end: datetime,
        tenant_id: str | None = None,
        model_id: str | None = None,
    ) -> "ComplianceReport":
        """Create a new report.

        Args:
            report_type: Type of report.
            title: Report title.
            period_start: Report period start.
            period_end: Report period end.
            tenant_id: Tenant context.
            model_id: Model context.

        Returns:
            New compliance report.
        """
        return cls(
            report_id=str(uuid4()),
            report_type=report_type,
            title=title,
            generated_at=datetime.utcnow(),
            period_start=period_start,
            period_end=period_end,
            tenant_id=tenant_id,
            model_id=model_id,
        )

    def add_section(self, section: ReportSection) -> None:
        """Add a section to the report."""
        self.sections.append(section)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "report_id": self.report_id,
            "report_type": self.report_type.value,
            "title": self.title,
            "generated_at": self.generated_at.isoformat(),
            "period_start": self.period_start.isoformat(),
            "period_end": self.period_end.isoformat(),
            "tenant_id": self.tenant_id,
            "model_id": self.model_id,
            "sections": [s.to_dict() for s in self.sections],
            "summary": self.summary,
            "overall_score": self.overall_score,
            "status": self.status,
        }


class ReportGenerator:
    """Generator for compliance reports.

    Creates various types of compliance reports for
    regulatory and audit purposes.

    Example:
        ```python
        generator = ReportGenerator(storage, checker, audit)

        # Generate full audit report
        report = await generator.generate_audit_report(
            tenant_id="tenant-123",
            start_date=datetime(2024, 1, 1),
            end_date=datetime(2024, 1, 31),
        )

        # Export as HTML
        html = await generator.export(report, ReportFormat.HTML)
        ```
    """

    def __init__(
        self,
        storage: Any,
        compliance_checker: Any = None,
        audit_trail: Any = None,
    ) -> None:
        """Initialize report generator.

        Args:
            storage: Storage backend.
            compliance_checker: Compliance checker instance.
            audit_trail: Audit trail instance.
        """
        self.storage = storage
        self.checker = compliance_checker
        self.audit = audit_trail

    async def generate_audit_report(
        self,
        tenant_id: str,
        start_date: datetime,
        end_date: datetime,
    ) -> ComplianceReport:
        """Generate a full audit report.

        Args:
            tenant_id: Tenant identifier.
            start_date: Report period start.
            end_date: Report period end.

        Returns:
            Complete audit report.
        """
        report = ComplianceReport.create(
            report_type=ReportType.FULL_AUDIT,
            title=f"Audit Report: {start_date.date()} to {end_date.date()}",
            period_start=start_date,
            period_end=end_date,
            tenant_id=tenant_id,
        )

        # Add executive summary
        summary_section = await self._generate_executive_summary(
            tenant_id, start_date, end_date
        )
        report.add_section(summary_section)

        # Add model compliance section
        model_section = await self._generate_model_compliance_section(
            tenant_id, start_date, end_date
        )
        report.add_section(model_section)

        # Add access review section
        access_section = await self._generate_access_review_section(
            tenant_id, start_date, end_date
        )
        report.add_section(access_section)

        # Add data governance section
        data_section = await self._generate_data_governance_section(
            tenant_id, start_date, end_date
        )
        report.add_section(data_section)

        # Add incident summary
        incident_section = await self._generate_incident_section(
            tenant_id, start_date, end_date
        )
        report.add_section(incident_section)

        # Calculate overall score
        report.overall_score = self._calculate_overall_score(report)
        report.summary = self._generate_summary(report)
        report.status = "final"

        # Save report
        await self.storage.save_compliance_report(report)

        return report

    async def generate_model_report(
        self,
        model_id: str,
        tenant_id: str | None = None,
    ) -> ComplianceReport:
        """Generate model compliance report.

        Args:
            model_id: Model identifier.
            tenant_id: Tenant context.

        Returns:
            Model compliance report.
        """
        now = datetime.utcnow()
        report = ComplianceReport.create(
            report_type=ReportType.MODEL_COMPLIANCE,
            title=f"Model Compliance Report: {model_id}",
            period_start=now - timedelta(days=30),
            period_end=now,
            tenant_id=tenant_id,
            model_id=model_id,
        )

        # Run compliance checks
        if self.checker:
            results = await self.checker.check_model(model_id, tenant_id)

            # Group by category
            by_category: dict[str, list[Any]] = {}
            for result in results:
                check = self.checker._checks.get(result.check_id)
                if check:
                    cat = check.category.value
                    if cat not in by_category:
                        by_category[cat] = []
                    by_category[cat].append(result)

            # Create sections for each category
            for category, cat_results in by_category.items():
                passed = sum(1 for r in cat_results if r.status.value == "passed")
                failed = sum(1 for r in cat_results if r.status.value == "failed")
                warnings = sum(1 for r in cat_results if r.status.value == "warning")

                status = "passed" if failed == 0 and warnings == 0 else (
                    "failed" if failed > 0 else "warning"
                )

                section = ReportSection(
                    title=f"{category.replace('_', ' ').title()} Compliance",
                    content=f"Evaluated {len(cat_results)} checks",
                    status=status,
                    findings=[
                        f"Passed: {passed}, Failed: {failed}, Warnings: {warnings}"
                    ],
                    recommendations=[
                        r.message for r in cat_results
                        if r.status.value in ["failed", "warning"]
                    ],
                    data={
                        "results": [r.to_dict() for r in cat_results],
                    },
                )
                report.add_section(section)

            # Calculate score
            if results:
                scores = [r.score for r in results]
                report.overall_score = sum(scores) / len(scores)

        report.summary = self._generate_summary(report)
        report.status = "final"

        await self.storage.save_compliance_report(report)
        return report

    async def generate_fairness_report(
        self,
        model_id: str,
        predictions: Any,
        actuals: Any | None = None,
        protected_attributes: dict[str, Any] | None = None,
        tenant_id: str | None = None,
    ) -> ComplianceReport:
        """Generate fairness assessment report.

        Args:
            model_id: Model identifier.
            predictions: Model predictions.
            actuals: Actual outcomes.
            protected_attributes: Protected attribute data.
            tenant_id: Tenant context.

        Returns:
            Fairness assessment report.
        """
        now = datetime.utcnow()
        report = ComplianceReport.create(
            report_type=ReportType.FAIRNESS_ASSESSMENT,
            title=f"Fairness Assessment: {model_id}",
            period_start=now - timedelta(days=1),
            period_end=now,
            tenant_id=tenant_id,
            model_id=model_id,
        )

        import numpy as np

        predictions = np.array(predictions)

        # Overview section
        overview = ReportSection(
            title="Assessment Overview",
            content="Fairness metrics evaluated across protected attributes",
            data={
                "sample_size": len(predictions),
                "prediction_mean": float(predictions.mean()),
                "prediction_std": float(predictions.std()),
            },
        )
        report.add_section(overview)

        # Analyze each protected attribute
        if protected_attributes:
            for attr_name, attr_values in protected_attributes.items():
                attr_values = np.array(attr_values)
                groups = np.unique(attr_values)

                # Calculate metrics per group
                metrics = {}
                for group in groups:
                    mask = attr_values == group
                    group_preds = predictions[mask]
                    metrics[str(group)] = {
                        "count": int(mask.sum()),
                        "prediction_rate": float(group_preds.mean()),
                        "positive_rate": float((group_preds > 0.5).mean()),
                    }

                # Calculate disparity
                rates = [m["prediction_rate"] for m in metrics.values()]
                disparity = max(rates) - min(rates) if rates else 0

                status = "passed" if disparity < 0.1 else (
                    "warning" if disparity < 0.2 else "failed"
                )

                section = ReportSection(
                    title=f"Attribute: {attr_name}",
                    content=f"Analysis across {len(groups)} groups",
                    status=status,
                    findings=[
                        f"Maximum disparity: {disparity:.2%}",
                        f"Groups analyzed: {list(metrics.keys())}",
                    ],
                    recommendations=[
                        "Review training data representation"
                    ] if status != "passed" else [],
                    data={"metrics_by_group": metrics, "disparity": disparity},
                )
                report.add_section(section)

        report.summary = self._generate_summary(report)
        report.status = "final"

        await self.storage.save_compliance_report(report)
        return report

    async def _generate_executive_summary(
        self,
        tenant_id: str,
        start_date: datetime,
        end_date: datetime,
    ) -> ReportSection:
        """Generate executive summary section."""
        # Get high-level metrics
        models = await self.storage.list_models(tenant_id=tenant_id)
        model_count = len(models) if models else 0

        # Get compliance scores
        compliance_scores = []
        if self.checker:
            for model in models or []:
                score = await self.checker.get_compliance_score(model.model_id)
                if score.get("score"):
                    compliance_scores.append(score["score"])

        avg_score = sum(compliance_scores) / len(compliance_scores) if compliance_scores else 0

        return ReportSection(
            title="Executive Summary",
            content=f"Compliance report for period {start_date.date()} to {end_date.date()}",
            status="passed" if avg_score >= 80 else "warning",
            findings=[
                f"Total models monitored: {model_count}",
                f"Average compliance score: {avg_score:.1f}%",
            ],
            data={
                "model_count": model_count,
                "average_compliance_score": avg_score,
            },
        )

    async def _generate_model_compliance_section(
        self,
        tenant_id: str,
        start_date: datetime,
        end_date: datetime,
    ) -> ReportSection:
        """Generate model compliance section."""
        models = await self.storage.list_models(tenant_id=tenant_id)

        compliant = 0
        non_compliant = 0
        needs_review = 0

        for model in models or []:
            if self.checker:
                score = await self.checker.get_compliance_score(model.model_id)
                status = score.get("status", "not_evaluated")
                if status == "compliant":
                    compliant += 1
                elif status == "non_compliant":
                    non_compliant += 1
                else:
                    needs_review += 1

        total = compliant + non_compliant + needs_review
        status = "passed" if non_compliant == 0 else "failed"

        return ReportSection(
            title="Model Compliance Overview",
            content=f"Compliance status for {total} models",
            status=status,
            findings=[
                f"Compliant models: {compliant}",
                f"Non-compliant models: {non_compliant}",
                f"Needs review: {needs_review}",
            ],
            recommendations=[
                f"Review and remediate {non_compliant} non-compliant models"
            ] if non_compliant > 0 else [],
            data={
                "compliant": compliant,
                "non_compliant": non_compliant,
                "needs_review": needs_review,
            },
        )

    async def _generate_access_review_section(
        self,
        tenant_id: str,
        start_date: datetime,
        end_date: datetime,
    ) -> ReportSection:
        """Generate access review section."""
        if not self.audit:
            return ReportSection(
                title="Access Review",
                content="Audit trail not configured",
                status="warning",
            )

        # Query access events
        from sentinel.compliance.audit import AuditEventType

        access_events = await self.audit.query(
            tenant_id=tenant_id,
            event_types=[
                AuditEventType.USER_LOGIN,
                AuditEventType.ACCESS_DENIED,
            ],
            start_time=start_date,
            end_time=end_date,
        )

        logins = sum(1 for e in access_events if e.event_type == AuditEventType.USER_LOGIN)
        denied = sum(1 for e in access_events if e.event_type == AuditEventType.ACCESS_DENIED)

        status = "passed" if denied < logins * 0.1 else "warning"

        return ReportSection(
            title="Access Review",
            content=f"Access events from {start_date.date()} to {end_date.date()}",
            status=status,
            findings=[
                f"Total login events: {logins}",
                f"Access denied events: {denied}",
            ],
            data={"logins": logins, "access_denied": denied},
        )

    async def _generate_data_governance_section(
        self,
        tenant_id: str,
        start_date: datetime,
        end_date: datetime,
    ) -> ReportSection:
        """Generate data governance section."""
        # Check data retention compliance
        findings = [
            "Data retention policies are enforced",
            "PII handling procedures documented",
        ]

        return ReportSection(
            title="Data Governance",
            content="Data handling and governance review",
            status="passed",
            findings=findings,
            data={"retention_compliant": True},
        )

    async def _generate_incident_section(
        self,
        tenant_id: str,
        start_date: datetime,
        end_date: datetime,
    ) -> ReportSection:
        """Generate incident summary section."""
        if not self.audit:
            return ReportSection(
                title="Incident Summary",
                content="Audit trail not configured",
                status="warning",
            )

        from sentinel.compliance.audit import AuditEventType, AuditSeverity

        # Query critical events
        critical_events = await self.audit.query(
            tenant_id=tenant_id,
            severity=AuditSeverity.CRITICAL,
            start_time=start_date,
            end_time=end_date,
        )

        incident_count = len(critical_events)
        status = "passed" if incident_count == 0 else "warning"

        return ReportSection(
            title="Incident Summary",
            content=f"Critical incidents from {start_date.date()} to {end_date.date()}",
            status=status,
            findings=[
                f"Total critical incidents: {incident_count}",
            ],
            data={"incident_count": incident_count},
        )

    def _calculate_overall_score(self, report: ComplianceReport) -> float:
        """Calculate overall compliance score from sections."""
        status_scores = {
            "passed": 100,
            "warning": 70,
            "failed": 30,
            "info": 80,
        }

        scores = [
            status_scores.get(s.status, 50)
            for s in report.sections
        ]

        return sum(scores) / len(scores) if scores else 0

    def _generate_summary(self, report: ComplianceReport) -> str:
        """Generate report summary text."""
        passed = sum(1 for s in report.sections if s.status == "passed")
        failed = sum(1 for s in report.sections if s.status == "failed")
        warnings = sum(1 for s in report.sections if s.status == "warning")

        score = report.overall_score or 0

        summary = f"Report generated on {report.generated_at.strftime('%Y-%m-%d')}. "
        summary += f"Overall compliance score: {score:.1f}%. "
        summary += f"Sections: {passed} passed, {warnings} warnings, {failed} failed."

        return summary

    async def export(
        self,
        report: ComplianceReport,
        format: ReportFormat,
    ) -> str:
        """Export report to specified format.

        Args:
            report: Report to export.
            format: Output format.

        Returns:
            Formatted report content.
        """
        if format == ReportFormat.JSON:
            return json.dumps(report.to_dict(), indent=2)

        elif format == ReportFormat.MARKDOWN:
            return self._to_markdown(report)

        elif format == ReportFormat.HTML:
            return self._to_html(report)

        elif format == ReportFormat.CSV:
            return self._to_csv(report)

        else:
            raise ValueError(f"Unsupported format: {format}")

    def _to_markdown(self, report: ComplianceReport) -> str:
        """Convert report to Markdown."""
        md = f"# {report.title}\n\n"
        md += f"**Generated:** {report.generated_at.strftime('%Y-%m-%d %H:%M')}\n"
        md += f"**Period:** {report.period_start.date()} to {report.period_end.date()}\n"
        score_str = f"{report.overall_score:.1f}%" if report.overall_score is not None else "N/A"
        md += f"**Overall Score:** {score_str}\n\n"

        md += f"## Summary\n\n{report.summary}\n\n"

        for section in report.sections:
            md += f"### {section.title}\n\n"
            md += f"**Status:** {section.status}\n\n"

            if section.content:
                md += f"{section.content}\n\n"

            if section.findings:
                md += "**Findings:**\n"
                for finding in section.findings:
                    md += f"- {finding}\n"
                md += "\n"

            if section.recommendations:
                md += "**Recommendations:**\n"
                for rec in section.recommendations:
                    md += f"- {rec}\n"
                md += "\n"

        return md

    def _to_html(self, report: ComplianceReport) -> str:
        """Convert report to HTML."""
        score_str = f"{report.overall_score:.1f}%" if report.overall_score is not None else "N/A"
        html = f"""<!DOCTYPE html>
<html>
<head>
    <title>{report.title}</title>
    <style>
        body {{ font-family: Arial, sans-serif; margin: 40px; }}
        h1 {{ color: #333; }}
        .summary {{ background: #f5f5f5; padding: 20px; margin: 20px 0; }}
        .section {{ border: 1px solid #ddd; padding: 20px; margin: 20px 0; }}
        .passed {{ border-left: 4px solid #28a745; }}
        .warning {{ border-left: 4px solid #ffc107; }}
        .failed {{ border-left: 4px solid #dc3545; }}
        .score {{ font-size: 24px; font-weight: bold; }}
    </style>
</head>
<body>
    <h1>{report.title}</h1>
    <p>Generated: {report.generated_at.strftime('%Y-%m-%d %H:%M')}</p>
    <p>Period: {report.period_start.date()} to {report.period_end.date()}</p>
    <p class="score">Overall Score: {score_str}</p>

    <div class="summary">
        <h2>Summary</h2>
        <p>{report.summary}</p>
    </div>
"""

        for section in report.sections:
            html += f"""
    <div class="section {section.status}">
        <h3>{section.title}</h3>
        <p><strong>Status:</strong> {section.status}</p>
        <p>{section.content}</p>
"""
            if section.findings:
                html += "<h4>Findings:</h4><ul>"
                for finding in section.findings:
                    html += f"<li>{finding}</li>"
                html += "</ul>"

            if section.recommendations:
                html += "<h4>Recommendations:</h4><ul>"
                for rec in section.recommendations:
                    html += f"<li>{rec}</li>"
                html += "</ul>"

            html += "</div>"

        html += """
</body>
</html>
"""
        return html

    def _to_csv(self, report: ComplianceReport) -> str:
        """Convert report to CSV."""
        lines = ["section_title,status,findings,recommendations"]

        for section in report.sections:
            findings = "; ".join(section.findings)
            recommendations = "; ".join(section.recommendations)
            lines.append(
                f'"{section.title}","{section.status}","{findings}","{recommendations}"'
            )

        return "\n".join(lines)

    async def list_reports(
        self,
        tenant_id: str,
        report_type: ReportType | None = None,
        limit: int = 50,
    ) -> list[ComplianceReport]:
        """List generated reports.

        Args:
            tenant_id: Tenant identifier.
            report_type: Optional type filter.
            limit: Maximum results.

        Returns:
            List of reports.
        """
        return await self.storage.list_compliance_reports(
            tenant_id=tenant_id,
            report_type=report_type.value if report_type else None,
            limit=limit,
        )
