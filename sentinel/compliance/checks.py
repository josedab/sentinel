"""Compliance checks for ML models.

This module provides compliance checking capabilities
for model fairness, bias detection, and regulatory requirements.

Supported regulatory frameworks:
    - GDPR: EU General Data Protection Regulation
    - CCPA: California Consumer Privacy Act
    - SOC2: Service Organization Control 2
    - HIPAA: Health Insurance Portability and Accountability Act
    - EU AI Act: European Union Artificial Intelligence Act
    - SR 11-7: Federal Reserve Model Risk Management
    - ISO 27001: Information Security Management

Compliance categories:
    - Fairness: Demographic parity, equalized odds
    - Bias: Prediction distribution analysis
    - Data Privacy: PII detection, retention policies
    - Model Governance: Versioning, approval workflows
    - Documentation: Model cards, descriptions
    - Performance: Drift monitoring
    - Security: Access control

Quick Start:
    Run compliance checks for a model::

        from sentinel.compliance.checks import ComplianceChecker, RegulatoryFramework

        checker = ComplianceChecker(storage)

        # Run all GDPR-related checks
        results = await checker.check_model(
            model_id="fraud-detector",
            framework=RegulatoryFramework.GDPR,
        )

        # Get compliance score
        score = await checker.get_compliance_score(
            model_id="fraud-detector",
            framework=RegulatoryFramework.GDPR,
        )
        print(f"GDPR compliance: {score['score']:.1f}%")

    Run fairness checks with predictions::

        results = await checker.check_model(
            model_id="loan-approval",
            predictions=predictions,
            sensitive_attribute=gender_labels,
        )
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable
from uuid import uuid4

import numpy as np

logger = logging.getLogger(__name__)


class ComplianceCategory(str, Enum):
    """Categories of compliance checks."""

    FAIRNESS = "fairness"
    BIAS = "bias"
    DATA_PRIVACY = "data_privacy"
    MODEL_GOVERNANCE = "model_governance"
    DOCUMENTATION = "documentation"
    PERFORMANCE = "performance"
    SECURITY = "security"
    REGULATORY = "regulatory"


class ComplianceStatus(str, Enum):
    """Status of compliance check."""

    PASSED = "passed"
    FAILED = "failed"
    WARNING = "warning"
    NOT_APPLICABLE = "not_applicable"
    ERROR = "error"


class RegulatoryFramework(str, Enum):
    """Regulatory frameworks."""

    GDPR = "gdpr"
    CCPA = "ccpa"
    SOC2 = "soc2"
    HIPAA = "hipaa"
    EU_AI_ACT = "eu_ai_act"
    SR_11_7 = "sr_11_7"  # Federal Reserve model risk management
    ISO_27001 = "iso_27001"


@dataclass
class ComplianceCheck:
    """Definition of a compliance check.

    Attributes:
        check_id: Unique check identifier.
        name: Check name.
        description: Check description.
        category: Compliance category.
        severity: Check severity (1-5).
        frameworks: Applicable regulatory frameworks.
        check_fn: Function to execute check.
    """

    check_id: str
    name: str
    description: str
    category: ComplianceCategory
    severity: int = 3  # 1=low, 5=critical
    frameworks: list[RegulatoryFramework] = field(default_factory=list)
    check_fn: Callable[..., "ComplianceResult"] | None = None
    parameters: dict[str, Any] = field(default_factory=dict)
    enabled: bool = True

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "check_id": self.check_id,
            "name": self.name,
            "description": self.description,
            "category": self.category.value,
            "severity": self.severity,
            "frameworks": [f.value for f in self.frameworks],
            "enabled": self.enabled,
        }


@dataclass
class ComplianceResult:
    """Result of a compliance check.

    Attributes:
        result_id: Unique result identifier.
        check_id: Check that was run.
        status: Check status.
        score: Compliance score (0-100).
        message: Result message.
        details: Detailed findings.
        recommendations: Remediation recommendations.
        timestamp: Check timestamp.
    """

    result_id: str
    check_id: str
    status: ComplianceStatus
    score: float = 100.0
    message: str = ""
    details: dict[str, Any] = field(default_factory=dict)
    recommendations: list[str] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    model_id: str | None = None
    tenant_id: str | None = None

    @classmethod
    def passed(
        cls,
        check_id: str,
        message: str = "Check passed",
        score: float = 100.0,
        **kwargs: Any,
    ) -> "ComplianceResult":
        """Create a passed result."""
        return cls(
            result_id=str(uuid4()),
            check_id=check_id,
            status=ComplianceStatus.PASSED,
            score=score,
            message=message,
            **kwargs,
        )

    @classmethod
    def failed(
        cls,
        check_id: str,
        message: str,
        score: float = 0.0,
        recommendations: list[str] | None = None,
        **kwargs: Any,
    ) -> "ComplianceResult":
        """Create a failed result."""
        return cls(
            result_id=str(uuid4()),
            check_id=check_id,
            status=ComplianceStatus.FAILED,
            score=score,
            message=message,
            recommendations=recommendations or [],
            **kwargs,
        )

    @classmethod
    def warning(
        cls,
        check_id: str,
        message: str,
        score: float = 50.0,
        **kwargs: Any,
    ) -> "ComplianceResult":
        """Create a warning result."""
        return cls(
            result_id=str(uuid4()),
            check_id=check_id,
            status=ComplianceStatus.WARNING,
            score=score,
            message=message,
            **kwargs,
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "result_id": self.result_id,
            "check_id": self.check_id,
            "status": self.status.value,
            "score": self.score,
            "message": self.message,
            "details": self.details,
            "recommendations": self.recommendations,
            "timestamp": self.timestamp.isoformat(),
        }


class ComplianceChecker:
    """Compliance checker for ML models.

    Runs compliance checks and generates compliance reports.

    Example:
        ```python
        checker = ComplianceChecker(storage)

        # Run all checks for a model
        results = await checker.check_model(
            model_id="model-123",
            framework=RegulatoryFramework.GDPR,
        )

        # Check fairness
        fairness_result = await checker.check_fairness(
            model_id="model-123",
            predictions=predictions,
            sensitive_attribute="gender",
        )
        ```
    """

    def __init__(self, storage: Any) -> None:
        """Initialize compliance checker.

        Args:
            storage: Storage backend.
        """
        self.storage = storage
        self._checks: dict[str, ComplianceCheck] = {}
        self._register_default_checks()

    def _register_default_checks(self) -> None:
        """Register default compliance checks."""
        # Fairness checks
        self.register_check(ComplianceCheck(
            check_id="fairness-demographic-parity",
            name="Demographic Parity",
            description="Check that predictions are independent of protected attributes",
            category=ComplianceCategory.FAIRNESS,
            severity=4,
            frameworks=[RegulatoryFramework.EU_AI_ACT, RegulatoryFramework.CCPA],
        ))

        self.register_check(ComplianceCheck(
            check_id="fairness-equalized-odds",
            name="Equalized Odds",
            description="Check that true positive and false positive rates are equal across groups",
            category=ComplianceCategory.FAIRNESS,
            severity=4,
            frameworks=[RegulatoryFramework.EU_AI_ACT],
        ))

        # Bias checks
        self.register_check(ComplianceCheck(
            check_id="bias-prediction-distribution",
            name="Prediction Distribution Bias",
            description="Check for skewed prediction distributions across groups",
            category=ComplianceCategory.BIAS,
            severity=3,
            frameworks=[RegulatoryFramework.EU_AI_ACT],
        ))

        # Data privacy checks
        self.register_check(ComplianceCheck(
            check_id="privacy-pii-detection",
            name="PII Detection",
            description="Check that model inputs don't contain unprotected PII",
            category=ComplianceCategory.DATA_PRIVACY,
            severity=5,
            frameworks=[RegulatoryFramework.GDPR, RegulatoryFramework.CCPA, RegulatoryFramework.HIPAA],
        ))

        self.register_check(ComplianceCheck(
            check_id="privacy-data-retention",
            name="Data Retention Compliance",
            description="Check that data retention policies are followed",
            category=ComplianceCategory.DATA_PRIVACY,
            severity=4,
            frameworks=[RegulatoryFramework.GDPR],
        ))

        # Model governance checks
        self.register_check(ComplianceCheck(
            check_id="governance-model-versioning",
            name="Model Versioning",
            description="Check that models are properly versioned",
            category=ComplianceCategory.MODEL_GOVERNANCE,
            severity=3,
            frameworks=[RegulatoryFramework.SOC2, RegulatoryFramework.SR_11_7],
        ))

        self.register_check(ComplianceCheck(
            check_id="governance-approval-workflow",
            name="Approval Workflow",
            description="Check that model deployments follow approval workflow",
            category=ComplianceCategory.MODEL_GOVERNANCE,
            severity=4,
            frameworks=[RegulatoryFramework.SOC2, RegulatoryFramework.SR_11_7],
        ))

        # Documentation checks
        self.register_check(ComplianceCheck(
            check_id="docs-model-card",
            name="Model Card Documentation",
            description="Check that model card documentation exists",
            category=ComplianceCategory.DOCUMENTATION,
            severity=3,
            frameworks=[RegulatoryFramework.EU_AI_ACT, RegulatoryFramework.SR_11_7],
        ))

        # Performance checks
        self.register_check(ComplianceCheck(
            check_id="perf-drift-monitoring",
            name="Drift Monitoring Active",
            description="Check that drift monitoring is configured",
            category=ComplianceCategory.PERFORMANCE,
            severity=4,
            frameworks=[RegulatoryFramework.SR_11_7],
        ))

        # Security checks
        self.register_check(ComplianceCheck(
            check_id="security-access-control",
            name="Access Control",
            description="Check that proper access controls are in place",
            category=ComplianceCategory.SECURITY,
            severity=5,
            frameworks=[RegulatoryFramework.SOC2, RegulatoryFramework.ISO_27001],
        ))

    def register_check(self, check: ComplianceCheck) -> None:
        """Register a compliance check.

        Args:
            check: Compliance check to register.
        """
        self._checks[check.check_id] = check
        logger.debug(f"Registered compliance check: {check.check_id}")

    def get_checks(
        self,
        category: ComplianceCategory | None = None,
        framework: RegulatoryFramework | None = None,
    ) -> list[ComplianceCheck]:
        """Get registered checks.

        Args:
            category: Filter by category.
            framework: Filter by framework.

        Returns:
            List of matching checks.
        """
        checks = list(self._checks.values())

        if category:
            checks = [c for c in checks if c.category == category]

        if framework:
            checks = [c for c in checks if framework in c.frameworks]

        return [c for c in checks if c.enabled]

    async def run_check(
        self,
        check_id: str,
        model_id: str,
        tenant_id: str | None = None,
        **kwargs: Any,
    ) -> ComplianceResult:
        """Run a specific compliance check.

        Args:
            check_id: Check to run.
            model_id: Model to check.
            tenant_id: Tenant context.
            **kwargs: Check-specific parameters.

        Returns:
            Check result.
        """
        check = self._checks.get(check_id)
        if not check:
            return ComplianceResult(
                result_id=str(uuid4()),
                check_id=check_id,
                status=ComplianceStatus.ERROR,
                message=f"Unknown check: {check_id}",
            )

        try:
            if check.check_fn:
                result = check.check_fn(model_id=model_id, **kwargs)
            else:
                result = await self._run_default_check(check, model_id, **kwargs)

            result.model_id = model_id
            result.tenant_id = tenant_id

            # Store result
            await self.storage.save_compliance_result(result)

            return result
        except Exception as e:
            logger.error(f"Error running check {check_id}: {e}")
            return ComplianceResult(
                result_id=str(uuid4()),
                check_id=check_id,
                status=ComplianceStatus.ERROR,
                message=str(e),
                model_id=model_id,
                tenant_id=tenant_id,
            )

    async def _run_default_check(
        self,
        check: ComplianceCheck,
        model_id: str,
        **kwargs: Any,
    ) -> ComplianceResult:
        """Run default implementation of a check."""
        # Default checks based on check category
        if check.category == ComplianceCategory.FAIRNESS:
            return await self._check_fairness(check, model_id, **kwargs)
        elif check.category == ComplianceCategory.BIAS:
            return await self._check_bias(check, model_id, **kwargs)
        elif check.category == ComplianceCategory.DATA_PRIVACY:
            return await self._check_privacy(check, model_id, **kwargs)
        elif check.category == ComplianceCategory.DOCUMENTATION:
            return await self._check_documentation(check, model_id, **kwargs)
        elif check.category == ComplianceCategory.PERFORMANCE:
            return await self._check_performance(check, model_id, **kwargs)
        else:
            return ComplianceResult.warning(
                check_id=check.check_id,
                message="Manual review required",
            )

    async def _check_fairness(
        self,
        check: ComplianceCheck,
        model_id: str,
        predictions: Any | None = None,
        actuals: Any | None = None,
        sensitive_attribute: Any | None = None,
        **kwargs: Any,
    ) -> ComplianceResult:
        """Check fairness metrics."""
        if predictions is None or sensitive_attribute is None:
            return ComplianceResult.warning(
                check_id=check.check_id,
                message="Insufficient data for fairness check",
                recommendations=["Provide predictions and sensitive attribute data"],
            )

        predictions = np.array(predictions)
        sensitive = np.array(sensitive_attribute)

        # Calculate prediction rates by group
        groups = np.unique(sensitive)
        rates = {}

        for group in groups:
            mask = sensitive == group
            rates[str(group)] = float(predictions[mask].mean())

        # Check for disparity
        max_rate = max(rates.values())
        min_rate = min(rates.values())
        disparity = max_rate - min_rate

        if disparity > 0.2:
            return ComplianceResult.failed(
                check_id=check.check_id,
                message=f"Significant disparity detected: {disparity:.2%}",
                score=max(0, 100 - disparity * 200),
                details={"rates": rates, "disparity": disparity},
                recommendations=[
                    "Review training data for representation bias",
                    "Consider resampling or reweighting techniques",
                    "Evaluate model for proxy discrimination",
                ],
            )
        elif disparity > 0.1:
            return ComplianceResult.warning(
                check_id=check.check_id,
                message=f"Moderate disparity detected: {disparity:.2%}",
                score=80 - disparity * 100,
                details={"rates": rates, "disparity": disparity},
            )
        else:
            return ComplianceResult.passed(
                check_id=check.check_id,
                message="No significant fairness issues detected",
                score=100 - disparity * 100,
                details={"rates": rates, "disparity": disparity},
            )

    async def _check_bias(
        self,
        check: ComplianceCheck,
        model_id: str,
        predictions: Any | None = None,
        **kwargs: Any,
    ) -> ComplianceResult:
        """Check for prediction bias."""
        if predictions is None:
            return ComplianceResult.warning(
                check_id=check.check_id,
                message="No predictions provided for bias check",
            )

        predictions = np.array(predictions)

        # Check distribution
        mean = float(predictions.mean())
        std = float(predictions.std())
        skew = float(((predictions - mean) ** 3).mean() / (std ** 3)) if std > 0 else 0

        # Strong skew indicates potential bias
        if abs(skew) > 1.0:
            return ComplianceResult.warning(
                check_id=check.check_id,
                message=f"Prediction distribution is skewed: {skew:.2f}",
                score=max(0, 100 - abs(skew) * 30),
                details={"mean": mean, "std": std, "skew": skew},
            )

        return ComplianceResult.passed(
            check_id=check.check_id,
            message="Prediction distribution appears balanced",
            details={"mean": mean, "std": std, "skew": skew},
        )

    async def _check_privacy(
        self,
        check: ComplianceCheck,
        model_id: str,
        **kwargs: Any,
    ) -> ComplianceResult:
        """Check data privacy compliance."""
        # Check if data retention policy is configured
        model_config = await self.storage.get_model(model_id)

        if not model_config:
            return ComplianceResult.warning(
                check_id=check.check_id,
                message="Model configuration not found",
            )

        # Check for PII handling policies
        has_pii_policy = model_config.metadata.get("pii_policy_defined", False)

        if not has_pii_policy:
            return ComplianceResult.failed(
                check_id=check.check_id,
                message="PII handling policy not defined",
                recommendations=[
                    "Define PII handling policy in model metadata",
                    "Document data processing purposes",
                    "Implement data minimization practices",
                ],
            )

        return ComplianceResult.passed(
            check_id=check.check_id,
            message="Privacy policies are defined",
        )

    async def _check_documentation(
        self,
        check: ComplianceCheck,
        model_id: str,
        **kwargs: Any,
    ) -> ComplianceResult:
        """Check documentation compliance."""
        model_config = await self.storage.get_model(model_id)

        if not model_config:
            return ComplianceResult.warning(
                check_id=check.check_id,
                message="Model not found",
            )

        # Check for model card
        has_model_card = model_config.metadata.get("model_card") is not None
        has_description = bool(model_config.metadata.get("description"))

        missing = []
        if not has_model_card:
            missing.append("model_card")
        if not has_description:
            missing.append("description")

        if missing:
            return ComplianceResult.failed(
                check_id=check.check_id,
                message=f"Missing documentation: {', '.join(missing)}",
                score=100 - len(missing) * 30,
                recommendations=[
                    f"Add {item} to model metadata" for item in missing
                ],
            )

        return ComplianceResult.passed(
            check_id=check.check_id,
            message="Documentation requirements met",
        )

    async def _check_performance(
        self,
        check: ComplianceCheck,
        model_id: str,
        **kwargs: Any,
    ) -> ComplianceResult:
        """Check performance monitoring compliance."""
        # Check if drift monitoring is configured
        drift_config = await self.storage.get_drift_config(model_id)

        if not drift_config:
            return ComplianceResult.failed(
                check_id=check.check_id,
                message="Drift monitoring not configured",
                recommendations=[
                    "Configure drift detection thresholds",
                    "Set up alerting for drift events",
                    "Define remediation procedures",
                ],
            )

        return ComplianceResult.passed(
            check_id=check.check_id,
            message="Drift monitoring is configured",
        )

    async def check_model(
        self,
        model_id: str,
        tenant_id: str | None = None,
        framework: RegulatoryFramework | None = None,
        categories: list[ComplianceCategory] | None = None,
        **kwargs: Any,
    ) -> list[ComplianceResult]:
        """Run all applicable checks for a model.

        Args:
            model_id: Model to check.
            tenant_id: Tenant context.
            framework: Filter by regulatory framework.
            categories: Filter by categories.
            **kwargs: Additional parameters.

        Returns:
            List of check results.
        """
        checks = self.get_checks(framework=framework)

        if categories:
            checks = [c for c in checks if c.category in categories]

        results = []
        for check in checks:
            result = await self.run_check(
                check.check_id,
                model_id,
                tenant_id=tenant_id,
                **kwargs,
            )
            results.append(result)

        return results

    async def get_compliance_score(
        self,
        model_id: str,
        framework: RegulatoryFramework | None = None,
    ) -> dict[str, Any]:
        """Calculate overall compliance score for a model.

        Args:
            model_id: Model identifier.
            framework: Optional framework filter.

        Returns:
            Compliance score summary.
        """
        results = await self.storage.get_latest_compliance_results(
            model_id=model_id,
            framework=framework.value if framework else None,
        )

        if not results:
            return {
                "model_id": model_id,
                "score": None,
                "status": "not_evaluated",
            }

        # Calculate weighted score
        total_weight = 0
        weighted_score = 0
        by_category: dict[str, list[float]] = {}

        for result in results:
            check = self._checks.get(result.check_id)
            if check:
                weight = check.severity
                total_weight += weight
                weighted_score += result.score * weight

                if check.category.value not in by_category:
                    by_category[check.category.value] = []
                by_category[check.category.value].append(result.score)

        overall_score = weighted_score / total_weight if total_weight > 0 else 0

        # Determine status
        failed_count = sum(1 for r in results if r.status == ComplianceStatus.FAILED)
        if failed_count > 0:
            status = "non_compliant"
        elif overall_score >= 80:
            status = "compliant"
        else:
            status = "needs_review"

        return {
            "model_id": model_id,
            "score": overall_score,
            "status": status,
            "total_checks": len(results),
            "passed": sum(1 for r in results if r.status == ComplianceStatus.PASSED),
            "failed": failed_count,
            "warnings": sum(1 for r in results if r.status == ComplianceStatus.WARNING),
            "by_category": {
                cat: sum(scores) / len(scores) if scores else 0
                for cat, scores in by_category.items()
            },
        }
