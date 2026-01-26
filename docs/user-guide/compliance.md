# Compliance Reference

This reference document provides detailed information about Sentinel's compliance and audit capabilities.

## Core Components

### AuditEventType Enum

```python
from sentinel.compliance.audit import AuditEventType

class AuditEventType(str, Enum):
    # Model events
    MODEL_REGISTERED = "model_registered"
    MODEL_UPDATED = "model_updated"
    MODEL_DELETED = "model_deleted"
    MODEL_VERSION_CREATED = "model_version_created"
    MODEL_VERSION_ROLLED_BACK = "model_version_rolled_back"
    REFERENCE_UPDATED = "reference_updated"

    # Prediction events
    PREDICTION_LOGGED = "prediction_logged"
    PREDICTION_BATCH_LOGGED = "prediction_batch_logged"
    GROUND_TRUTH_RECEIVED = "ground_truth_received"

    # Drift events
    DRIFT_DETECTED = "drift_detected"
    DRIFT_REPORT_GENERATED = "drift_report_generated"
    DRIFT_RESOLVED = "drift_resolved"

    # Alert events
    ALERT_TRIGGERED = "alert_triggered"
    ALERT_ACKNOWLEDGED = "alert_acknowledged"
    ALERT_RESOLVED = "alert_resolved"
    ALERT_ESCALATED = "alert_escalated"

    # Remediation events
    REMEDIATION_TRIGGERED = "remediation_triggered"
    REMEDIATION_APPROVED = "remediation_approved"
    REMEDIATION_REJECTED = "remediation_rejected"
    REMEDIATION_EXECUTED = "remediation_executed"
    REMEDIATION_FAILED = "remediation_failed"

    # User events
    USER_LOGIN = "user_login"
    USER_LOGOUT = "user_logout"
    USER_CREATED = "user_created"
    USER_ROLE_CHANGED = "user_role_changed"
    API_KEY_CREATED = "api_key_created"
    API_KEY_REVOKED = "api_key_revoked"

    # System events
    CONFIG_CHANGED = "config_changed"
    TENANT_CREATED = "tenant_created"
    TENANT_SUSPENDED = "tenant_suspended"
    DATA_EXPORTED = "data_exported"
    DATA_DELETED = "data_deleted"
```

### AuditSeverity Enum

```python
from sentinel.compliance.audit import AuditSeverity

class AuditSeverity(str, Enum):
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"
```

### AuditEvent Class

```python
from sentinel.compliance.audit import AuditEvent

@dataclass
class AuditEvent:
    event_id: str                          # Unique event ID
    event_type: AuditEventType             # Type of event
    severity: AuditSeverity                # Severity level
    timestamp: datetime                    # Event time
    actor: str                             # User/system that caused event
    resource_type: str                     # Type of resource affected
    resource_id: str                       # ID of resource affected
    details: dict[str, Any] = {}           # Event details
    tenant_id: str | None = None           # Tenant ID (if multi-tenant)
    ip_address: str | None = None          # Client IP address
    user_agent: str | None = None          # Client user agent
    checksum: str | None = None            # Integrity checksum
    previous_checksum: str | None = None   # Previous event checksum

    def calculate_checksum(self, algorithm: str = "sha256") -> str:
        """Calculate integrity checksum for event."""
        pass

    def verify_checksum(self) -> bool:
        """Verify event integrity."""
        pass

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary representation."""
        pass
```

## AuditTrail API

### Initialization

```python
from sentinel.compliance import AuditTrail

audit = AuditTrail(
    storage=storage,
    config=audit_config,  # Optional AuditConfig
)
```

### Log Event

```python
async def log_event(
    event_type: AuditEventType,
    severity: AuditSeverity,
    actor: str,
    resource_type: str,
    resource_id: str,
    details: dict[str, Any] = None,
    tenant_id: str | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> AuditEvent:
    """Log an audit event.

    Args:
        event_type: Type of event.
        severity: Event severity level.
        actor: User or system identifier.
        resource_type: Type of affected resource.
        resource_id: ID of affected resource.
        details: Additional event details.
        tenant_id: Tenant identifier.
        ip_address: Client IP address.
        user_agent: Client user agent.

    Returns:
        Created AuditEvent.
    """
```

### Query Events

```python
async def query_events(
    event_types: list[AuditEventType] | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    actor: str | None = None,
    tenant_id: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    min_severity: AuditSeverity | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[AuditEvent]:
    """Query audit events with filters.

    Args:
        event_types: Filter by event types.
        resource_type: Filter by resource type.
        resource_id: Filter by resource ID.
        actor: Filter by actor.
        tenant_id: Filter by tenant.
        start_time: Start of time range.
        end_time: End of time range.
        min_severity: Minimum severity level.
        limit: Maximum results.
        offset: Pagination offset.

    Returns:
        List of matching AuditEvent instances.
    """
```

### Get Event

```python
async def get_event(event_id: str) -> AuditEvent | None:
    """Get a specific audit event.

    Args:
        event_id: Event identifier.

    Returns:
        AuditEvent or None if not found.
    """
```

### Verify Integrity

```python
async def verify_event(event_id: str) -> bool:
    """Verify integrity of a single event.

    Args:
        event_id: Event identifier.

    Returns:
        True if event integrity is valid.
    """

async def verify_chain(
    start_time: datetime,
    end_time: datetime,
    tenant_id: str | None = None,
) -> bool:
    """Verify integrity of event chain.

    Validates that events form an unbroken chain
    with valid checksums linking each event.

    Args:
        start_time: Start of verification window.
        end_time: End of verification window.
        tenant_id: Optional tenant filter.

    Returns:
        True if chain integrity is valid.
    """
```

### Export Events

```python
async def export_events(
    start_time: datetime,
    end_time: datetime,
    format: str = "json",  # json, csv, parquet
    compression: str | None = None,  # gzip, lz4
) -> bytes:
    """Export audit events.

    Args:
        start_time: Start of export window.
        end_time: End of export window.
        format: Output format.
        compression: Compression algorithm.

    Returns:
        Exported data as bytes.
    """
```

## Compliance Components

### ComplianceCategory Enum

```python
from sentinel.compliance.checks import ComplianceCategory

class ComplianceCategory(str, Enum):
    FAIRNESS = "fairness"
    PRIVACY = "privacy"
    TRANSPARENCY = "transparency"
    SECURITY = "security"
    GOVERNANCE = "governance"
    DATA_QUALITY = "data_quality"
    DOCUMENTATION = "documentation"
    MONITORING = "monitoring"
```

### ComplianceStatus Enum

```python
from sentinel.compliance.checks import ComplianceStatus

class ComplianceStatus(str, Enum):
    PASSED = "passed"
    FAILED = "failed"
    WARNING = "warning"
    SKIPPED = "skipped"
    ERROR = "error"
```

### RegulatoryFramework Enum

```python
from sentinel.compliance.checks import RegulatoryFramework

class RegulatoryFramework(str, Enum):
    GDPR = "gdpr"
    SOC2 = "soc2"
    HIPAA = "hipaa"
    EU_AI_ACT = "eu_ai_act"
    CCPA = "ccpa"
    ISO_27001 = "iso_27001"
    NIST_AI_RMF = "nist_ai_rmf"
    FDA_SAMD = "fda_samd"
```

### ComplianceCheck Base Class

```python
from sentinel.compliance.checks import ComplianceCheck

class ComplianceCheck(ABC):
    name: str                              # Check identifier
    category: ComplianceCategory           # Check category
    description: str                       # Check description
    frameworks: list[RegulatoryFramework]  # Applicable frameworks
    severity: str = "medium"               # Check severity

    @abstractmethod
    async def execute(
        self,
        model_id: str,
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """Execute the compliance check.

        Args:
            model_id: Model to check.
            context: Additional context.

        Returns:
            Check result with status, message, recommendation.
        """
        pass
```

### ComplianceResult Class

```python
from sentinel.compliance.checks import ComplianceResult

@dataclass
class ComplianceResult:
    model_id: str                                    # Model checked
    framework: RegulatoryFramework                   # Framework checked
    status: ComplianceStatus                         # Overall status
    score: float                                     # Compliance score (0-100)
    total_checks: int                                # Total checks run
    passed_checks: int                               # Checks passed
    failed_checks: list[dict[str, Any]]             # Failed check details
    warning_checks: list[dict[str, Any]]            # Warning check details
    checks_by_category: dict[str, list[dict]]       # Checks grouped by category
    checked_at: datetime                             # Check timestamp
    evidence: dict[str, Any] = {}                   # Supporting evidence
    recommendations: list[str] = []                 # Improvement recommendations

    @property
    def is_compliant(self) -> bool:
        """Check if model is compliant."""
        return self.status == ComplianceStatus.PASSED
```

## ComplianceChecker API

### Initialization

```python
from sentinel.compliance import ComplianceChecker

checker = ComplianceChecker(
    storage=storage,
    audit_trail=audit,  # Optional
)
```

### Check Compliance

```python
async def check_compliance(
    model_id: str,
    framework: RegulatoryFramework,
    context: dict[str, Any] = None,
    include_evidence: bool = True,
) -> ComplianceResult:
    """Run compliance check for a model.

    Args:
        model_id: Model identifier.
        framework: Regulatory framework.
        context: Additional context for checks.
        include_evidence: Include supporting evidence.

    Returns:
        ComplianceResult with check details.
    """
```

### Check Multiple Frameworks

```python
async def check_multiple_frameworks(
    model_id: str,
    frameworks: list[RegulatoryFramework],
    context: dict[str, Any] = None,
) -> dict[RegulatoryFramework, ComplianceResult]:
    """Run compliance checks for multiple frameworks.

    Args:
        model_id: Model identifier.
        frameworks: List of frameworks to check.
        context: Additional context.

    Returns:
        Dictionary of framework to result.
    """
```

### Get Compliance Status

```python
async def get_compliance_status(
    model_id: str,
    framework: RegulatoryFramework | None = None,
) -> dict[str, Any]:
    """Get current compliance status.

    Args:
        model_id: Model identifier.
        framework: Optional specific framework.

    Returns:
        Current compliance status summary.
    """
```

### Register Custom Check

```python
def register_check(
    check: ComplianceCheck,
    frameworks: list[RegulatoryFramework] | None = None,
) -> None:
    """Register a custom compliance check.

    Args:
        check: ComplianceCheck instance.
        frameworks: Frameworks this check applies to.
    """
```

### Generate Report

```python
async def generate_report(
    model_id: str,
    frameworks: list[RegulatoryFramework],
    include_recommendations: bool = True,
    include_evidence: bool = True,
) -> ComplianceReport:
    """Generate compliance report.

    Args:
        model_id: Model identifier.
        frameworks: Frameworks to include.
        include_recommendations: Include remediation steps.
        include_evidence: Include supporting evidence.

    Returns:
        ComplianceReport instance.
    """
```

### ComplianceReport Class

```python
@dataclass
class ComplianceReport:
    model_id: str
    generated_at: datetime
    results: dict[RegulatoryFramework, ComplianceResult]
    overall_score: float
    overall_status: ComplianceStatus
    executive_summary: str
    recommendations: list[str]

    def to_pdf(self) -> bytes:
        """Export report as PDF."""

    def to_json(self) -> str:
        """Export report as JSON."""

    def to_html(self) -> str:
        """Export report as HTML."""
```

## Built-in Compliance Checks

### Fairness Checks

```python
# Bias Detection Check
class BiasDetectionCheck(ComplianceCheck):
    name = "bias_detection"
    category = ComplianceCategory.FAIRNESS
    frameworks = [RegulatoryFramework.GDPR, RegulatoryFramework.EU_AI_ACT]

    # Config options:
    # - protected_attributes: list[str]
    # - threshold: float = 0.8  # Disparate impact ratio

# Demographic Parity Check
class DemographicParityCheck(ComplianceCheck):
    name = "demographic_parity"
    category = ComplianceCategory.FAIRNESS
    frameworks = [RegulatoryFramework.GDPR, RegulatoryFramework.EU_AI_ACT]

    # Config options:
    # - group_attribute: str
    # - max_difference: float = 0.1
```

### Privacy Checks

```python
# PII Detection Check
class PIIDetectionCheck(ComplianceCheck):
    name = "pii_detection"
    category = ComplianceCategory.PRIVACY
    frameworks = [RegulatoryFramework.GDPR, RegulatoryFramework.HIPAA, RegulatoryFramework.CCPA]

    # Config options:
    # - scan_features: bool = True
    # - scan_predictions: bool = False
    # - pii_types: list[str] = ["email", "ssn", "phone", "name"]

# Data Retention Check
class DataRetentionCheck(ComplianceCheck):
    name = "data_retention"
    category = ComplianceCategory.PRIVACY
    frameworks = [RegulatoryFramework.GDPR, RegulatoryFramework.HIPAA]

    # Config options:
    # - max_retention_days: int
    # - require_policy: bool = True
```

### Transparency Checks

```python
# Explainability Check
class ExplainabilityCheck(ComplianceCheck):
    name = "explainability"
    category = ComplianceCategory.TRANSPARENCY
    frameworks = [RegulatoryFramework.GDPR, RegulatoryFramework.EU_AI_ACT]

    # Config options:
    # - require_feature_importance: bool = True
    # - require_local_explanations: bool = False

# Documentation Check
class DocumentationCheck(ComplianceCheck):
    name = "documentation"
    category = ComplianceCategory.DOCUMENTATION
    frameworks = [RegulatoryFramework.EU_AI_ACT, RegulatoryFramework.SOC2]

    # Config options:
    # - required_fields: list[str]
    # - min_description_length: int = 100
```

### Security Checks

```python
# Access Control Check
class AccessControlCheck(ComplianceCheck):
    name = "access_control"
    category = ComplianceCategory.SECURITY
    frameworks = [RegulatoryFramework.SOC2, RegulatoryFramework.ISO_27001]

    # Config options:
    # - require_rbac: bool = True
    # - require_mfa: bool = False

# Audit Logging Check
class AuditLoggingCheck(ComplianceCheck):
    name = "audit_logging"
    category = ComplianceCategory.SECURITY
    frameworks = [RegulatoryFramework.SOC2, RegulatoryFramework.HIPAA]

    # Config options:
    # - require_all_events: bool = False
    # - min_retention_days: int = 365
```

### Governance Checks

```python
# Model Approval Check
class ModelApprovalCheck(ComplianceCheck):
    name = "model_approval"
    category = ComplianceCategory.GOVERNANCE
    frameworks = [RegulatoryFramework.SOC2, RegulatoryFramework.EU_AI_ACT]

    # Config options:
    # - require_approval_workflow: bool = True
    # - min_approvers: int = 1

# Risk Assessment Check
class RiskAssessmentCheck(ComplianceCheck):
    name = "risk_assessment"
    category = ComplianceCategory.GOVERNANCE
    frameworks = [RegulatoryFramework.EU_AI_ACT, RegulatoryFramework.NIST_AI_RMF]

    # Config options:
    # - require_risk_documentation: bool = True
    # - risk_categories: list[str]
```

## Framework-Specific Checks

### GDPR Checks

| Check | Category | Required |
|-------|----------|----------|
| `pii_detection` | Privacy | Yes |
| `data_minimization` | Privacy | Yes |
| `consent_tracking` | Privacy | Yes |
| `data_retention` | Privacy | Yes |
| `right_to_explanation` | Transparency | Yes |
| `bias_detection` | Fairness | Yes |

### SOC2 Checks

| Check | Category | Required |
|-------|----------|----------|
| `access_control` | Security | Yes |
| `audit_logging` | Security | Yes |
| `change_management` | Governance | Yes |
| `incident_response` | Governance | Yes |
| `encryption` | Security | Yes |
| `version_tracking` | Governance | Yes |

### HIPAA Checks

| Check | Category | Required |
|-------|----------|----------|
| `pii_detection` | Privacy | Yes |
| `data_encryption` | Security | Yes |
| `access_control` | Security | Yes |
| `audit_logging` | Security | Yes |
| `data_retention` | Privacy | Yes |
| `breach_notification` | Governance | Yes |

### EU AI Act Checks

| Check | Category | Required |
|-------|----------|----------|
| `risk_assessment` | Governance | Yes |
| `bias_detection` | Fairness | Yes |
| `explainability` | Transparency | Yes |
| `documentation` | Documentation | Yes |
| `human_oversight` | Governance | Yes |
| `decision_logging` | Transparency | Yes |

## See Also

- [Compliance & Audit Guide](../guides/compliance-audit.md)
- [Audit Trail Configuration](../configuration/audit-trail.md)
- [RBAC Reference](rbac.md)
- [Multitenancy Reference](multitenancy.md)
