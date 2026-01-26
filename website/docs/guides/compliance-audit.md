# Compliance & Audit

Sentinel provides comprehensive compliance and audit capabilities for ML systems. This guide covers audit trail setup, compliance checking, regulatory frameworks, and integrity verification.

## Overview

The compliance system consists of two main components:

- **AuditTrail** - Records and verifies all system events with tamper-evident logging
- **ComplianceChecker** - Validates ML systems against regulatory frameworks

```mermaid
flowchart TB
    subgraph Events["System Events"]
        A1[Model Operations]
        A2[Predictions]
        A3[Drift Detection]
        A4[User Actions]
    end

    subgraph Audit["Audit Trail"]
        B1[Event Capture]
        B2[Checksum Generation]
        B3[Chain Verification]
        B4[Secure Storage]
    end

    subgraph Compliance["Compliance Checker"]
        C1[Framework Selection]
        C2[Check Execution]
        C3[Result Aggregation]
        C4[Report Generation]
    end

    A1 --> B1
    A2 --> B1
    A3 --> B1
    A4 --> B1
    B1 --> B2
    B2 --> B3
    B3 --> B4
    B4 --> C2
    C1 --> C2
    C2 --> C3
    C3 --> C4
```

## Quick Start

### Basic Setup

```python
from sentinel.compliance import AuditTrail, ComplianceChecker
from sentinel.compliance.audit import AuditEventType, AuditSeverity
from sentinel.compliance.checks import RegulatoryFramework

# Initialize audit trail
audit = AuditTrail(storage=storage)

# Initialize compliance checker
compliance = ComplianceChecker(
    storage=storage,
    audit_trail=audit,
)

# Log an event
await audit.log_event(
    event_type=AuditEventType.MODEL_REGISTERED,
    severity=AuditSeverity.INFO,
    actor="user@example.com",
    resource_type="model",
    resource_id="my-model",
    details={"version": "1.0.0"},
)

# Run compliance check
result = await compliance.check_compliance(
    model_id="my-model",
    framework=RegulatoryFramework.GDPR,
)
print(f"Compliance: {result.status} - {result.score}%")
```

## Audit Trail

### Event Types

The audit system captures 29+ event types across categories:

#### Model Events

| Event Type | Description |
|------------|-------------|
| `MODEL_REGISTERED` | New model registered |
| `MODEL_UPDATED` | Model configuration changed |
| `MODEL_DELETED` | Model removed |
| `MODEL_VERSION_CREATED` | New version deployed |
| `MODEL_VERSION_ROLLED_BACK` | Version rollback |
| `REFERENCE_UPDATED` | Reference data updated |

#### Prediction Events

| Event Type | Description |
|------------|-------------|
| `PREDICTION_LOGGED` | Prediction recorded |
| `PREDICTION_BATCH_LOGGED` | Batch predictions recorded |
| `GROUND_TRUTH_RECEIVED` | Actual outcome received |

#### Drift Events

| Event Type | Description |
|------------|-------------|
| `DRIFT_DETECTED` | Drift threshold exceeded |
| `DRIFT_REPORT_GENERATED` | Drift report created |
| `DRIFT_RESOLVED` | Drift returned to normal |

#### Alert Events

| Event Type | Description |
|------------|-------------|
| `ALERT_TRIGGERED` | Alert condition met |
| `ALERT_ACKNOWLEDGED` | Alert acknowledged |
| `ALERT_RESOLVED` | Alert resolved |
| `ALERT_ESCALATED` | Alert escalated |

#### Remediation Events

| Event Type | Description |
|------------|-------------|
| `REMEDIATION_TRIGGERED` | Remediation started |
| `REMEDIATION_APPROVED` | Remediation approved |
| `REMEDIATION_REJECTED` | Remediation rejected |
| `REMEDIATION_EXECUTED` | Remediation completed |
| `REMEDIATION_FAILED` | Remediation failed |

#### User Events

| Event Type | Description |
|------------|-------------|
| `USER_LOGIN` | User authenticated |
| `USER_LOGOUT` | User logged out |
| `USER_CREATED` | New user created |
| `USER_ROLE_CHANGED` | User role modified |
| `API_KEY_CREATED` | API key generated |
| `API_KEY_REVOKED` | API key revoked |

#### System Events

| Event Type | Description |
|------------|-------------|
| `CONFIG_CHANGED` | Configuration modified |
| `TENANT_CREATED` | New tenant created |
| `TENANT_SUSPENDED` | Tenant suspended |
| `DATA_EXPORTED` | Data exported |
| `DATA_DELETED` | Data deleted |

### Logging Events

```python
from sentinel.compliance.audit import AuditEventType, AuditSeverity

# Log with full details
await audit.log_event(
    event_type=AuditEventType.MODEL_REGISTERED,
    severity=AuditSeverity.INFO,
    actor="admin@example.com",
    resource_type="model",
    resource_id="fraud-detector",
    details={
        "model_name": "Fraud Detection Model",
        "version": "2.0.0",
        "features": ["amount", "merchant", "location"],
    },
    tenant_id="tenant-123",  # For multi-tenant
    ip_address="192.168.1.100",
    user_agent="Sentinel-SDK/1.0",
)
```

### Severity Levels

| Severity | Use Case |
|----------|----------|
| `DEBUG` | Detailed diagnostic information |
| `INFO` | Normal operations |
| `WARNING` | Potential issues |
| `ERROR` | Operation failures |
| `CRITICAL` | System-wide issues |

### Integrity Verification

Each audit event includes a cryptographic checksum for tamper detection:

```python
# Events are automatically checksummed
event = await audit.get_event(event_id)
print(f"Checksum: {event.checksum}")

# Verify event integrity
is_valid = await audit.verify_event(event_id)
print(f"Integrity valid: {is_valid}")

# Verify chain integrity (all events)
chain_valid = await audit.verify_chain(
    start_time=datetime(2024, 1, 1),
    end_time=datetime.utcnow(),
)
print(f"Chain integrity: {chain_valid}")
```

### Querying Audit Logs

```python
# Query by time range
events = await audit.query_events(
    start_time=datetime(2024, 1, 1),
    end_time=datetime.utcnow(),
    limit=100,
)

# Query by event type
events = await audit.query_events(
    event_types=[
        AuditEventType.DRIFT_DETECTED,
        AuditEventType.REMEDIATION_TRIGGERED,
    ],
)

# Query by resource
events = await audit.query_events(
    resource_type="model",
    resource_id="my-model",
)

# Query by actor
events = await audit.query_events(
    actor="admin@example.com",
)

# Query by severity
events = await audit.query_events(
    min_severity=AuditSeverity.WARNING,
)

# Combined filters
events = await audit.query_events(
    event_types=[AuditEventType.MODEL_UPDATED],
    resource_type="model",
    actor="admin@example.com",
    start_time=datetime(2024, 1, 1),
    min_severity=AuditSeverity.INFO,
    limit=50,
    offset=0,
)
```

## Compliance Checking

### Regulatory Frameworks

Sentinel supports multiple regulatory frameworks:

| Framework | Description | Key Focus Areas |
|-----------|-------------|-----------------|
| `GDPR` | EU General Data Protection Regulation | Data privacy, consent, right to explanation |
| `SOC2` | Service Organization Control 2 | Security, availability, processing integrity |
| `HIPAA` | Health Insurance Portability Act | Healthcare data protection |
| `EU_AI_ACT` | EU AI Act | High-risk AI systems, transparency |
| `CCPA` | California Consumer Privacy Act | Consumer data rights |
| `ISO_27001` | Information Security Management | Security controls |
| `NIST_AI_RMF` | NIST AI Risk Management Framework | AI risk management |
| `FDA_SaMD` | FDA Software as Medical Device | Medical device AI |

### Running Compliance Checks

```python
from sentinel.compliance.checks import RegulatoryFramework

# Check single framework
result = await compliance.check_compliance(
    model_id="my-model",
    framework=RegulatoryFramework.GDPR,
)

print(f"Status: {result.status}")  # passed, failed, warning
print(f"Score: {result.score}%")
print(f"Checks passed: {result.passed_checks}/{result.total_checks}")

# Check multiple frameworks
frameworks = [
    RegulatoryFramework.GDPR,
    RegulatoryFramework.SOC2,
    RegulatoryFramework.EU_AI_ACT,
]

results = await compliance.check_multiple_frameworks(
    model_id="my-model",
    frameworks=frameworks,
)

for framework, result in results.items():
    print(f"{framework.value}: {result.status} ({result.score}%)")
```

### Compliance Categories

Checks are organized into categories:

```python
from sentinel.compliance.checks import ComplianceCategory

# Categories available
ComplianceCategory.FAIRNESS      # Bias and fairness checks
ComplianceCategory.PRIVACY       # Data privacy compliance
ComplianceCategory.TRANSPARENCY  # Explainability requirements
ComplianceCategory.SECURITY      # Security controls
ComplianceCategory.GOVERNANCE    # Model governance
ComplianceCategory.DATA_QUALITY  # Data quality standards
ComplianceCategory.DOCUMENTATION # Documentation requirements
ComplianceCategory.MONITORING    # Monitoring and alerting
```

### Compliance Check Results

```python
result = await compliance.check_compliance(
    model_id="my-model",
    framework=RegulatoryFramework.GDPR,
)

# Overall status
print(f"Status: {result.status}")  # passed, failed, warning

# Detailed results by category
for category, checks in result.checks_by_category.items():
    print(f"\n{category}:")
    for check in checks:
        print(f"  {check.name}: {check.status}")
        if check.status == "failed":
            print(f"    Issue: {check.message}")
            print(f"    Recommendation: {check.recommendation}")

# Failed checks only
for check in result.failed_checks:
    print(f"FAILED: {check.name}")
    print(f"  Category: {check.category}")
    print(f"  Severity: {check.severity}")
    print(f"  Message: {check.message}")
    print(f"  Recommendation: {check.recommendation}")
```

### Built-in Compliance Checks

#### Fairness Checks

| Check | Description | Frameworks |
|-------|-------------|------------|
| `bias_detection` | Statistical bias in predictions | GDPR, EU_AI_ACT |
| `demographic_parity` | Equal positive rates across groups | GDPR, EU_AI_ACT |
| `equalized_odds` | Equal error rates across groups | EU_AI_ACT |
| `disparate_impact` | Impact ratio analysis | GDPR |

#### Privacy Checks

| Check | Description | Frameworks |
|-------|-------------|------------|
| `pii_detection` | PII in feature data | GDPR, HIPAA, CCPA |
| `data_minimization` | Minimal data collection | GDPR |
| `consent_tracking` | Consent records exist | GDPR, CCPA |
| `data_retention` | Retention policy compliance | GDPR, HIPAA |

#### Transparency Checks

| Check | Description | Frameworks |
|-------|-------------|------------|
| `explainability` | Model explanations available | GDPR, EU_AI_ACT |
| `documentation` | Model documentation exists | All |
| `version_tracking` | Version history maintained | SOC2, ISO_27001 |
| `decision_logging` | Predictions are logged | EU_AI_ACT |

#### Security Checks

| Check | Description | Frameworks |
|-------|-------------|------------|
| `access_control` | RBAC implemented | SOC2, ISO_27001 |
| `audit_logging` | Audit trail enabled | SOC2, HIPAA |
| `encryption` | Data encrypted at rest/transit | All |
| `vulnerability_scan` | No known vulnerabilities | SOC2 |

#### Governance Checks

| Check | Description | Frameworks |
|-------|-------------|------------|
| `model_approval` | Approval workflow exists | SOC2, EU_AI_ACT |
| `change_management` | Change process documented | SOC2, ISO_27001 |
| `incident_response` | Incident procedures exist | SOC2, ISO_27001 |
| `risk_assessment` | Risk documented | EU_AI_ACT, NIST_AI_RMF |

### Custom Compliance Checks

Create custom checks for your requirements:

```python
from sentinel.compliance.checks import ComplianceCheck, ComplianceCategory

class CustomLatencyCheck(ComplianceCheck):
    """Check that model inference latency meets SLA."""

    name = "inference_latency"
    category = ComplianceCategory.MONITORING
    description = "Verify inference latency is within SLA"

    async def execute(
        self,
        model_id: str,
        context: dict,
    ) -> dict:
        # Get latency metrics
        metrics = await self.get_model_metrics(model_id)
        p99_latency = metrics.get("latency_p99_ms", 0)

        max_latency = context.get("max_latency_ms", 100)

        if p99_latency <= max_latency:
            return {
                "status": "passed",
                "message": f"P99 latency {p99_latency}ms within SLA",
            }
        else:
            return {
                "status": "failed",
                "message": f"P99 latency {p99_latency}ms exceeds {max_latency}ms SLA",
                "recommendation": "Optimize model or scale infrastructure",
            }

# Register custom check
compliance.register_check(CustomLatencyCheck())

# Use in compliance run
result = await compliance.check_compliance(
    model_id="my-model",
    framework=RegulatoryFramework.SOC2,
    additional_checks=["inference_latency"],
    context={"max_latency_ms": 50},
)
```

## Compliance Reports

### Generate Report

```python
# Generate compliance report
report = await compliance.generate_report(
    model_id="my-model",
    frameworks=[
        RegulatoryFramework.GDPR,
        RegulatoryFramework.SOC2,
    ],
    include_recommendations=True,
    include_evidence=True,
)

# Export to different formats
pdf_bytes = report.to_pdf()
json_data = report.to_json()
html_content = report.to_html()

# Save report
with open("compliance_report.pdf", "wb") as f:
    f.write(pdf_bytes)
```

### Report Contents

Reports include:

- **Executive Summary** - Overall compliance status and score
- **Framework Results** - Per-framework compliance status
- **Check Details** - Individual check results with evidence
- **Failed Items** - Detailed failure analysis
- **Recommendations** - Prioritized remediation steps
- **Evidence** - Supporting documentation and logs
- **Audit Trail** - Relevant audit events

### Scheduled Reports

```python
from sentinel.compliance import ComplianceScheduler

scheduler = ComplianceScheduler(
    compliance_checker=compliance,
    storage=storage,
)

# Schedule weekly compliance check
await scheduler.schedule_check(
    model_id="my-model",
    frameworks=[RegulatoryFramework.GDPR],
    cron="0 0 * * 0",  # Weekly on Sunday
    notify_channels=["email-compliance"],
)

# Schedule monthly report
await scheduler.schedule_report(
    model_ids=["model-1", "model-2"],
    frameworks=[RegulatoryFramework.SOC2],
    cron="0 0 1 * *",  # Monthly on 1st
    recipients=["compliance@example.com"],
    format="pdf",
)
```

## Integration with Monitoring

### Automatic Audit Logging

When integrated with monitoring, events are automatically logged:

```python
from sentinel import SentinelClient
from sentinel.compliance import AuditTrail

# Create audit-enabled client
audit = AuditTrail(storage=storage)
client = SentinelClient(
    base_url="http://localhost:8000",
    audit_trail=audit,
)

# All operations automatically logged
await client.register_model(model_config)  # Logs MODEL_REGISTERED
await client.log_prediction(prediction)     # Logs PREDICTION_LOGGED
await client.update_reference(...)          # Logs REFERENCE_UPDATED
```

### Drift and Compliance

Monitor drift impact on compliance:

```python
# Check if drift affects compliance
async def on_drift_detected(drift_report):
    # Re-run compliance check
    result = await compliance.check_compliance(
        model_id=drift_report.model_id,
        framework=RegulatoryFramework.EU_AI_ACT,
    )

    if result.status == "failed":
        # Drift caused compliance failure
        await alert_compliance_team(
            model_id=drift_report.model_id,
            drift_score=drift_report.overall_score,
            compliance_status=result.status,
            failed_checks=result.failed_checks,
        )
```

## API Endpoints

### Audit Events

```http
# List audit events
GET /api/v1/audit/events?start_time=2024-01-01&limit=100
Authorization: Bearer <token>

# Get specific event
GET /api/v1/audit/events/{event_id}
Authorization: Bearer <token>

# Verify event integrity
POST /api/v1/audit/events/{event_id}/verify
Authorization: Bearer <token>

# Verify chain integrity
POST /api/v1/audit/verify-chain
Content-Type: application/json
Authorization: Bearer <token>

{
  "start_time": "2024-01-01T00:00:00Z",
  "end_time": "2024-01-31T23:59:59Z"
}
```

### Compliance Checks

```http
# Run compliance check
POST /api/v1/compliance/check
Content-Type: application/json
Authorization: Bearer <token>

{
  "model_id": "my-model",
  "framework": "gdpr",
  "include_evidence": true
}

# Get compliance status
GET /api/v1/compliance/status/{model_id}
Authorization: Bearer <token>

# Generate report
POST /api/v1/compliance/report
Content-Type: application/json
Authorization: Bearer <token>

{
  "model_id": "my-model",
  "frameworks": ["gdpr", "soc2"],
  "format": "pdf"
}

# List available frameworks
GET /api/v1/compliance/frameworks
Authorization: Bearer <token>
```

## Best Practices

### 1. Enable Comprehensive Logging

Log all significant events:

```python
# Configure to log all event types
audit = AuditTrail(
    storage=storage,
    log_predictions=True,      # Log individual predictions
    log_batch_predictions=True, # Log batch operations
    include_details=True,       # Include full details
)
```

### 2. Regular Integrity Verification

```python
# Schedule daily integrity check
async def daily_integrity_check():
    yesterday = datetime.utcnow() - timedelta(days=1)

    is_valid = await audit.verify_chain(
        start_time=yesterday,
        end_time=datetime.utcnow(),
    )

    if not is_valid:
        await alert_security_team(
            message="Audit trail integrity verification failed",
            severity="critical",
        )
```

### 3. Retention Policies

```python
# Configure retention based on compliance requirements
audit = AuditTrail(
    storage=storage,
    retention_days=365 * 7,  # 7 years for financial
    archive_storage=s3_archive,  # Archive old events
)
```

### 4. Compliance-Driven Development

```python
# Check compliance before deployment
async def pre_deployment_check(model_id: str) -> bool:
    required_frameworks = [
        RegulatoryFramework.GDPR,
        RegulatoryFramework.SOC2,
    ]

    for framework in required_frameworks:
        result = await compliance.check_compliance(
            model_id=model_id,
            framework=framework,
        )

        if result.status == "failed":
            print(f"Compliance check failed for {framework}")
            for check in result.failed_checks:
                print(f"  - {check.name}: {check.message}")
            return False

    return True
```

### 5. Continuous Compliance Monitoring

```python
# Set up continuous compliance monitoring
from sentinel.compliance import ComplianceMonitor

monitor = ComplianceMonitor(
    compliance_checker=compliance,
    check_interval=3600,  # Check hourly
    frameworks=[RegulatoryFramework.GDPR],
    alert_on_degradation=True,
)

await monitor.start()
```

## Related Documentation

- [Audit Trail Configuration](/docs/configuration/audit-trail) - Detailed configuration options
- [RBAC Guide](/docs/guides/rbac) - Access control for compliance
- [Multitenancy](/docs/guides/multitenancy) - Tenant isolation for compliance
- [Alerting Setup](/docs/guides/alerting-setup) - Compliance alerts
