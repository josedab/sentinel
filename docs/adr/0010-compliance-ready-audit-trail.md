# ADR-0010: Compliance-Ready Audit Trail

## Status

Accepted

## Date

2024-05-01

## Context

Enterprise customers deploying ML systems face regulatory requirements:

| Regulation | Requirement |
|------------|-------------|
| **GDPR** | Right to explanation for automated decisions |
| **HIPAA** | Audit trail for healthcare data access |
| **SOC 2** | Security event logging and monitoring |
| **EU AI Act** | Transparency and traceability for high-risk AI |
| **SR 11-7** | Model risk management for financial institutions |

These regulations require:
1. **Immutable records**: Events cannot be altered after creation
2. **Tamper detection**: Ability to verify log integrity
3. **Comprehensive coverage**: All significant operations logged
4. **Retention**: Logs kept for regulatory periods (often 7+ years)
5. **Access control**: Only authorized personnel can access logs
6. **Searchability**: Ability to query by time, user, resource, action

### Business Requirements

- Support SOC 2 Type II certification
- Enable GDPR Article 22 compliance (automated decision explanation)
- Provide audit evidence for external auditors
- Detect unauthorized access or tampering

## Decision

We implement a **comprehensive audit trail system** with event sourcing, cryptographic integrity verification, and compliance-focused design.

### Audit Event Model

```python
class AuditEventType(str, Enum):
    # Model lifecycle
    MODEL_REGISTERED = "model.registered"
    MODEL_UPDATED = "model.updated"
    MODEL_DELETED = "model.deleted"
    MODEL_VERSION_CREATED = "model.version_created"
    MODEL_VERSION_ROLLED_BACK = "model.version_rolled_back"
    REFERENCE_UPDATED = "reference.updated"

    # Prediction events
    PREDICTION_LOGGED = "prediction.logged"
    PREDICTION_BATCH_LOGGED = "prediction.batch_logged"
    GROUND_TRUTH_RECEIVED = "ground_truth.received"

    # Drift and monitoring
    DRIFT_DETECTED = "drift.detected"
    DRIFT_REPORT_GENERATED = "drift.report_generated"
    DRIFT_RESOLVED = "drift.resolved"

    # Alerts
    ALERT_TRIGGERED = "alert.triggered"
    ALERT_ACKNOWLEDGED = "alert.acknowledged"
    ALERT_RESOLVED = "alert.resolved"
    ALERT_ESCALATED = "alert.escalated"

    # Remediation
    REMEDIATION_TRIGGERED = "remediation.triggered"
    REMEDIATION_APPROVED = "remediation.approved"
    REMEDIATION_REJECTED = "remediation.rejected"
    REMEDIATION_EXECUTED = "remediation.executed"
    REMEDIATION_FAILED = "remediation.failed"

    # User and access
    USER_LOGIN = "user.login"
    USER_LOGOUT = "user.logout"
    USER_CREATED = "user.created"
    USER_ROLE_CHANGED = "user.role_changed"
    API_KEY_CREATED = "apikey.created"
    API_KEY_REVOKED = "apikey.revoked"
    ACCESS_DENIED = "access.denied"

    # Data management
    DATA_EXPORTED = "data.exported"
    DATA_DELETED = "data.deleted"
    DATA_RETENTION_APPLIED = "data.retention_applied"

    # System events
    CONFIG_CHANGED = "config.changed"
    TENANT_CREATED = "tenant.created"
    TENANT_SUSPENDED = "tenant.suspended"
    SYSTEM_ERROR = "system.error"

class AuditSeverity(str, Enum):
    DEBUG = "debug"
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"

@dataclass
class AuditEvent:
    event_id: str = field(default_factory=lambda: str(uuid4()))
    event_type: AuditEventType
    severity: AuditSeverity
    timestamp: datetime = field(default_factory=datetime.utcnow)

    # Who
    actor: str | None = None  # User ID or "system"
    actor_type: str = "user"  # user, system, api_key

    # What
    resource_type: str | None = None  # model, prediction, alert, etc.
    resource_id: str | None = None
    action: str | None = None  # Specific action taken

    # Context
    tenant_id: str | None = None
    details: dict[str, Any] = field(default_factory=dict)
    ip_address: str | None = None
    user_agent: str | None = None

    # Integrity
    checksum: str | None = None  # SHA-256 of event content
    previous_checksum: str | None = None  # Chain verification
```

### AuditTrail Service

```python
class AuditTrail:
    def __init__(
        self,
        storage: Storage,
        config: AuditConfig | None = None,
    ):
        self.storage = storage
        self.config = config or AuditConfig()
        self._last_checksum: str | None = None

    async def log_event(
        self,
        event_type: AuditEventType,
        severity: AuditSeverity = AuditSeverity.INFO,
        actor: str | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        details: dict[str, Any] | None = None,
        **kwargs,
    ) -> AuditEvent:
        """Log an audit event with integrity verification."""
        event = AuditEvent(
            event_type=event_type,
            severity=severity,
            actor=actor,
            resource_type=resource_type,
            resource_id=resource_id,
            details=details or {},
            previous_checksum=self._last_checksum,
            **kwargs,
        )

        # Compute checksum for tamper detection
        event.checksum = self._compute_checksum(event)
        self._last_checksum = event.checksum

        await self.storage.save_audit_event(event)
        return event

    def _compute_checksum(self, event: AuditEvent) -> str:
        """Compute SHA-256 checksum of event content."""
        content = {
            "event_id": event.event_id,
            "event_type": event.event_type.value,
            "timestamp": event.timestamp.isoformat(),
            "actor": event.actor,
            "resource_type": event.resource_type,
            "resource_id": event.resource_id,
            "details": event.details,
            "previous_checksum": event.previous_checksum,
        }
        serialized = json.dumps(content, sort_keys=True)
        return hashlib.sha256(serialized.encode()).hexdigest()
```

### Integrity Verification

```python
class AuditTrail:
    async def verify_event(self, event_id: str) -> bool:
        """Verify a single event's integrity."""
        event = await self.storage.get_audit_event(event_id)
        if event is None:
            return False

        expected = self._compute_checksum(event)
        return event.checksum == expected

    async def verify_chain(
        self,
        start_time: datetime,
        end_time: datetime,
    ) -> ChainVerificationResult:
        """Verify integrity of event chain."""
        events = await self.storage.query_audit_events(
            start_time=start_time,
            end_time=end_time,
            order_by="timestamp",
        )

        broken_links = []
        previous_checksum = None

        for event in events:
            # Verify event content
            if self._compute_checksum(event) != event.checksum:
                broken_links.append({
                    "event_id": event.event_id,
                    "reason": "checksum_mismatch",
                })

            # Verify chain
            if event.previous_checksum != previous_checksum:
                broken_links.append({
                    "event_id": event.event_id,
                    "reason": "chain_broken",
                })

            previous_checksum = event.checksum

        return ChainVerificationResult(
            valid=len(broken_links) == 0,
            events_checked=len(events),
            broken_links=broken_links,
        )
```

### Querying Audit Logs

```python
async def query_events(
    self,
    event_types: list[AuditEventType] | None = None,
    severity_min: AuditSeverity | None = None,
    actor: str | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    start_time: datetime | None = None,
    end_time: datetime | None = None,
    tenant_id: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[AuditEvent]:
    """Query audit events with filters."""
    return await self.storage.query_audit_events(
        event_types=event_types,
        severity_min=severity_min,
        actor=actor,
        resource_type=resource_type,
        resource_id=resource_id,
        start_time=start_time,
        end_time=end_time,
        tenant_id=tenant_id,
        limit=limit,
        offset=offset,
    )
```

### Configuration

```python
@dataclass
class AuditConfig:
    enabled: bool = True

    # What to log
    log_predictions: bool = False  # High volume, optional
    log_batch_predictions: bool = True
    include_details: bool = True
    max_detail_size: int = 10_000  # Bytes

    # Integrity
    hash_algorithm: str = "sha256"
    chain_verification: bool = True

    # Retention
    retention_days: int = 365 * 7  # 7 years default
    archive_enabled: bool = False
    archive_after_days: int = 90
    archive_storage: Storage | None = None

    # Encryption
    encryption_enabled: bool = False
    encryption_key_id: str | None = None
    encrypted_fields: list[str] = field(default_factory=lambda: [
        "actor", "ip_address", "details.user_email"
    ])

    # Performance
    batch_size: int = 100
    flush_interval_seconds: int = 5
    async_writes: bool = True
```

### Compliance Checker

```python
class ComplianceChecker:
    """Check compliance status against regulatory frameworks."""

    async def check_compliance(
        self,
        model_id: str,
        framework: RegulatoryFramework,
    ) -> ComplianceResult:
        checks = self._get_checks_for_framework(framework)
        results = []

        for check in checks:
            result = await check.execute(model_id)
            results.append(result)

        return ComplianceResult(
            framework=framework,
            status=self._aggregate_status(results),
            score=self._compute_score(results),
            checks=results,
            timestamp=datetime.utcnow(),
        )

class RegulatoryFramework(str, Enum):
    GDPR = "gdpr"
    HIPAA = "hipaa"
    SOC2 = "soc2"
    EU_AI_ACT = "eu_ai_act"
    CCPA = "ccpa"
    ISO_27001 = "iso_27001"
```

### Compliance Categories

| Category | What It Checks |
|----------|----------------|
| **Fairness** | Bias metrics, demographic parity |
| **Privacy** | PII detection, data minimization |
| **Transparency** | Explainability, documentation |
| **Security** | Access controls, encryption |
| **Governance** | Approval workflows, change management |
| **Data Quality** | Validation, completeness |
| **Monitoring** | Drift detection, alerting |

## Consequences

### Positive

- **Regulatory compliance**: Meets GDPR, HIPAA, SOC2 requirements
- **Tamper detection**: Cryptographic checksums detect modifications
- **Complete history**: Every significant action is recorded
- **Auditor-friendly**: Structured data for compliance reports
- **Forensics**: Can reconstruct sequence of events

### Negative

- **Storage growth**: Audit logs consume significant storage
- **Performance**: Logging adds overhead to operations
- **Complexity**: Chain verification adds implementation complexity
- **PII handling**: Audit logs may contain sensitive data

### Mitigations

- **Tiered retention**: Archive old events to cold storage
- **Async writes**: Non-blocking audit logging
- **Sampling**: Optional sampling for high-volume events (predictions)
- **Encryption**: Encrypt sensitive fields at rest
- **Redaction**: Tools to redact PII when required

## Storage Considerations

### Retention Tiers

```python
retention_tiers = [
    {"days": 30, "storage": "hot", "compression": False},
    {"days": 90, "storage": "warm", "compression": True},
    {"days": 365, "storage": "cold", "compression": True},
    {"days": 2555, "storage": "archive", "compression": True},  # 7 years
]
```

### Archive Strategy

```python
async def archive_old_events(self) -> int:
    """Move old events to archive storage."""
    cutoff = datetime.utcnow() - timedelta(
        days=self.config.archive_after_days
    )

    events = await self.storage.query_audit_events(
        end_time=cutoff,
        limit=10000,
    )

    if events and self.config.archive_storage:
        await self.config.archive_storage.save_audit_events_batch(events)
        await self.storage.delete_audit_events([e.event_id for e in events])

    return len(events)
```

## Alternatives Considered

### Append-Only Log Files

**Considered** because:
- Simple implementation
- Natural immutability

**Rejected** because:
- Hard to query
- No built-in integrity verification
- Difficult to scale

### Blockchain-Based Audit

**Considered** because:
- Strong tamper evidence
- Distributed verification

**Rejected** because:
- Significant complexity
- Performance overhead
- Overkill for single-organization use

### Third-Party Audit Service (Splunk, Datadog)

**Considered** because:
- Mature tooling
- Compliance certifications

**Not exclusive** because:
- Vendor lock-in
- Data sovereignty concerns
- Cost at scale

**Decision**: Support export to third-party services as optional integration.

### Database Triggers Only

**Rejected** because:
- Doesn't capture application context
- Hard to include actor/user information
- Missing semantic event types

## Integration Points

### Automatic Logging

```python
# In API routes
@router.post("/models")
async def create_model(
    model: ModelCreate,
    user: User = Depends(get_current_user),
    audit: AuditTrail = Depends(get_audit_trail),
):
    created = await storage.create_model(model)

    await audit.log_event(
        event_type=AuditEventType.MODEL_REGISTERED,
        actor=user.user_id,
        resource_type="model",
        resource_id=created.model_id,
        details={"name": model.name, "features": len(model.features)},
    )

    return created
```

### Middleware Integration

```python
class AuditMiddleware:
    async def __call__(self, request: Request, call_next):
        response = await call_next(request)

        # Log access denied
        if response.status_code == 403:
            await self.audit.log_event(
                event_type=AuditEventType.ACCESS_DENIED,
                severity=AuditSeverity.WARNING,
                actor=get_user_id(request),
                details={
                    "path": request.url.path,
                    "method": request.method,
                },
                ip_address=request.client.host,
            )

        return response
```

## References

- [GDPR Article 22](https://gdpr-info.eu/art-22-gdpr/)
- [SOC 2 Compliance](https://www.aicpa.org/interestareas/frc/assuranceadvisoryservices/sorhome)
- [HIPAA Audit Controls](https://www.hhs.gov/hipaa/for-professionals/security/guidance/index.html)
- [EU AI Act](https://artificialintelligenceact.eu/)
- [Event Sourcing Pattern](https://martinfowler.com/eaaDev/EventSourcing.html)
