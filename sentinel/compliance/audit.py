"""Audit trail for compliance tracking.

This module provides comprehensive audit logging
for all system operations.
"""

import hashlib
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any
from uuid import uuid4

logger = logging.getLogger(__name__)


class AuditEventType(str, Enum):
    """Types of audit events."""

    # Model events
    MODEL_CREATED = "model.created"
    MODEL_UPDATED = "model.updated"
    MODEL_DELETED = "model.deleted"
    MODEL_DEPLOYED = "model.deployed"
    MODEL_RETIRED = "model.retired"

    # Prediction events
    PREDICTION_MADE = "prediction.made"
    PREDICTION_BATCH = "prediction.batch"

    # Drift events
    DRIFT_DETECTED = "drift.detected"
    DRIFT_THRESHOLD_CHANGED = "drift.threshold_changed"
    REFERENCE_DATA_UPDATED = "reference.updated"

    # Alert events
    ALERT_TRIGGERED = "alert.triggered"
    ALERT_ACKNOWLEDGED = "alert.acknowledged"
    ALERT_RESOLVED = "alert.resolved"

    # Remediation events
    REMEDIATION_TRIGGERED = "remediation.triggered"
    REMEDIATION_COMPLETED = "remediation.completed"
    REMEDIATION_FAILED = "remediation.failed"

    # Access events
    USER_LOGIN = "user.login"
    USER_LOGOUT = "user.logout"
    USER_CREATED = "user.created"
    USER_ROLE_CHANGED = "user.role_changed"
    ACCESS_DENIED = "access.denied"

    # Configuration events
    CONFIG_CHANGED = "config.changed"
    SETTINGS_UPDATED = "settings.updated"

    # Data events
    DATA_EXPORTED = "data.exported"
    DATA_DELETED = "data.deleted"
    DATA_RETENTION = "data.retention"

    # System events
    SYSTEM_STARTUP = "system.startup"
    SYSTEM_SHUTDOWN = "system.shutdown"
    SYSTEM_ERROR = "system.error"


class AuditSeverity(str, Enum):
    """Severity levels for audit events."""

    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass
class AuditEvent:
    """Audit event record.

    Attributes:
        event_id: Unique event identifier.
        event_type: Type of event.
        timestamp: Event timestamp.
        user_id: User who initiated the event.
        tenant_id: Tenant context.
        resource_type: Type of resource affected.
        resource_id: ID of affected resource.
        action: Action performed.
        details: Additional event details.
        ip_address: Client IP address.
        user_agent: Client user agent.
    """

    event_id: str
    event_type: AuditEventType
    timestamp: datetime
    user_id: str | None = None
    tenant_id: str | None = None
    resource_type: str | None = None
    resource_id: str | None = None
    action: str = ""
    details: dict[str, Any] = field(default_factory=dict)
    severity: AuditSeverity = AuditSeverity.INFO
    ip_address: str | None = None
    user_agent: str | None = None
    session_id: str | None = None
    correlation_id: str | None = None
    checksum: str | None = None

    @classmethod
    def create(
        cls,
        event_type: AuditEventType,
        user_id: str | None = None,
        tenant_id: str | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        action: str = "",
        details: dict[str, Any] | None = None,
        severity: AuditSeverity = AuditSeverity.INFO,
        **kwargs: Any,
    ) -> "AuditEvent":
        """Create a new audit event.

        Args:
            event_type: Type of event.
            user_id: User identifier.
            tenant_id: Tenant identifier.
            resource_type: Resource type.
            resource_id: Resource identifier.
            action: Action description.
            details: Event details.
            severity: Event severity.
            **kwargs: Additional fields.

        Returns:
            New audit event.
        """
        event = cls(
            event_id=str(uuid4()),
            event_type=event_type,
            timestamp=datetime.utcnow(),
            user_id=user_id,
            tenant_id=tenant_id,
            resource_type=resource_type,
            resource_id=resource_id,
            action=action,
            details=details or {},
            severity=severity,
            **kwargs,
        )
        event.checksum = event._compute_checksum()
        return event

    def _compute_checksum(self) -> str:
        """Compute checksum for integrity verification."""
        data = {
            "event_id": self.event_id,
            "event_type": self.event_type.value,
            "timestamp": self.timestamp.isoformat(),
            "user_id": self.user_id,
            "tenant_id": self.tenant_id,
            "resource_id": self.resource_id,
            "action": self.action,
        }
        json_str = json.dumps(data, sort_keys=True)
        return hashlib.sha256(json_str.encode()).hexdigest()[:16]

    def verify_integrity(self) -> bool:
        """Verify event integrity using checksum.

        Returns:
            True if checksum matches.
        """
        return self.checksum == self._compute_checksum()

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "event_id": self.event_id,
            "event_type": self.event_type.value,
            "timestamp": self.timestamp.isoformat(),
            "user_id": self.user_id,
            "tenant_id": self.tenant_id,
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "action": self.action,
            "details": self.details,
            "severity": self.severity.value,
            "ip_address": self.ip_address,
            "checksum": self.checksum,
        }


class AuditTrail:
    """Audit trail manager.

    Provides comprehensive audit logging with tamper detection,
    retention management, and query capabilities.

    Example:
        ```python
        audit = AuditTrail(storage)

        # Log an event
        await audit.log(
            AuditEventType.MODEL_CREATED,
            user_id="user-123",
            resource_type="model",
            resource_id="model-456",
            action="Created new classification model",
        )

        # Query events
        events = await audit.query(
            tenant_id="tenant-123",
            event_types=[AuditEventType.MODEL_CREATED],
            start_time=datetime(2024, 1, 1),
        )
        ```
    """

    def __init__(
        self,
        storage: Any,
        retention_days: int = 365,
        enable_integrity_check: bool = True,
    ) -> None:
        """Initialize audit trail.

        Args:
            storage: Storage backend.
            retention_days: How long to retain events.
            enable_integrity_check: Whether to verify event integrity.
        """
        self.storage = storage
        self.retention_days = retention_days
        self.enable_integrity_check = enable_integrity_check
        self._correlation_id: str | None = None

    def set_correlation_id(self, correlation_id: str) -> None:
        """Set correlation ID for related events.

        Args:
            correlation_id: Correlation identifier.
        """
        self._correlation_id = correlation_id

    def clear_correlation_id(self) -> None:
        """Clear the correlation ID."""
        self._correlation_id = None

    async def log(
        self,
        event_type: AuditEventType,
        user_id: str | None = None,
        tenant_id: str | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        action: str = "",
        details: dict[str, Any] | None = None,
        severity: AuditSeverity = AuditSeverity.INFO,
        ip_address: str | None = None,
        user_agent: str | None = None,
        session_id: str | None = None,
    ) -> AuditEvent:
        """Log an audit event.

        Args:
            event_type: Type of event.
            user_id: User identifier.
            tenant_id: Tenant identifier.
            resource_type: Resource type.
            resource_id: Resource identifier.
            action: Action description.
            details: Event details.
            severity: Event severity.
            ip_address: Client IP.
            user_agent: Client user agent.
            session_id: Session identifier.

        Returns:
            Created audit event.
        """
        event = AuditEvent.create(
            event_type=event_type,
            user_id=user_id,
            tenant_id=tenant_id,
            resource_type=resource_type,
            resource_id=resource_id,
            action=action,
            details=details,
            severity=severity,
            ip_address=ip_address,
            user_agent=user_agent,
            session_id=session_id,
            correlation_id=self._correlation_id,
        )

        await self.storage.save_audit_event(event)

        logger.debug(f"Audit: {event_type.value} - {action}")
        return event

    async def log_model_event(
        self,
        event_type: AuditEventType,
        model_id: str,
        user_id: str,
        tenant_id: str,
        details: dict[str, Any] | None = None,
    ) -> AuditEvent:
        """Log a model-related event.

        Args:
            event_type: Type of model event.
            model_id: Model identifier.
            user_id: User identifier.
            tenant_id: Tenant identifier.
            details: Additional details.

        Returns:
            Created audit event.
        """
        return await self.log(
            event_type=event_type,
            user_id=user_id,
            tenant_id=tenant_id,
            resource_type="model",
            resource_id=model_id,
            action=f"{event_type.value} for model {model_id}",
            details=details,
        )

    async def log_access_event(
        self,
        event_type: AuditEventType,
        user_id: str,
        tenant_id: str | None = None,
        ip_address: str | None = None,
        success: bool = True,
        details: dict[str, Any] | None = None,
    ) -> AuditEvent:
        """Log an access-related event.

        Args:
            event_type: Type of access event.
            user_id: User identifier.
            tenant_id: Tenant identifier.
            ip_address: Client IP.
            success: Whether access was successful.
            details: Additional details.

        Returns:
            Created audit event.
        """
        severity = AuditSeverity.INFO if success else AuditSeverity.WARNING

        return await self.log(
            event_type=event_type,
            user_id=user_id,
            tenant_id=tenant_id,
            resource_type="user",
            resource_id=user_id,
            action=f"{event_type.value} {'succeeded' if success else 'failed'}",
            details={"success": success, **(details or {})},
            severity=severity,
            ip_address=ip_address,
        )

    async def query(
        self,
        tenant_id: str | None = None,
        user_id: str | None = None,
        event_types: list[AuditEventType] | None = None,
        resource_type: str | None = None,
        resource_id: str | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        severity: AuditSeverity | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[AuditEvent]:
        """Query audit events.

        Args:
            tenant_id: Filter by tenant.
            user_id: Filter by user.
            event_types: Filter by event types.
            resource_type: Filter by resource type.
            resource_id: Filter by resource ID.
            start_time: Start of time range.
            end_time: End of time range.
            severity: Filter by severity.
            limit: Maximum results.
            offset: Results offset.

        Returns:
            List of matching events.
        """
        events = await self.storage.query_audit_events(
            tenant_id=tenant_id,
            user_id=user_id,
            event_types=[e.value for e in event_types] if event_types else None,
            resource_type=resource_type,
            resource_id=resource_id,
            start_time=start_time,
            end_time=end_time,
            severity=severity.value if severity else None,
            limit=limit,
            offset=offset,
        )

        # Verify integrity if enabled
        if self.enable_integrity_check:
            for event in events:
                if not event.verify_integrity():
                    logger.warning(
                        f"Integrity check failed for event {event.event_id}"
                    )

        return events

    async def get_event(self, event_id: str) -> AuditEvent | None:
        """Get a specific audit event.

        Args:
            event_id: Event identifier.

        Returns:
            Audit event or None.
        """
        event = await self.storage.get_audit_event(event_id)

        if event and self.enable_integrity_check:
            if not event.verify_integrity():
                logger.warning(f"Integrity check failed for event {event_id}")

        return event

    async def get_user_activity(
        self,
        user_id: str,
        days: int = 30,
    ) -> list[AuditEvent]:
        """Get recent activity for a user.

        Args:
            user_id: User identifier.
            days: Number of days to look back.

        Returns:
            List of events.
        """
        start_time = datetime.utcnow() - timedelta(days=days)
        return await self.query(user_id=user_id, start_time=start_time)

    async def get_resource_history(
        self,
        resource_type: str,
        resource_id: str,
    ) -> list[AuditEvent]:
        """Get audit history for a resource.

        Args:
            resource_type: Type of resource.
            resource_id: Resource identifier.

        Returns:
            List of events.
        """
        return await self.query(
            resource_type=resource_type,
            resource_id=resource_id,
            limit=1000,
        )

    async def cleanup_old_events(self) -> int:
        """Remove events older than retention period.

        Returns:
            Number of events removed.
        """
        cutoff = datetime.utcnow() - timedelta(days=self.retention_days)
        count = await self.storage.delete_audit_events_before(cutoff)

        logger.info(f"Cleaned up {count} audit events older than {cutoff}")
        return count

    async def export_events(
        self,
        tenant_id: str,
        start_time: datetime,
        end_time: datetime,
        format: str = "json",
    ) -> str:
        """Export audit events.

        Args:
            tenant_id: Tenant identifier.
            start_time: Start of range.
            end_time: End of range.
            format: Export format (json, csv).

        Returns:
            Exported data as string.
        """
        events = await self.query(
            tenant_id=tenant_id,
            start_time=start_time,
            end_time=end_time,
            limit=100000,
        )

        if format == "json":
            return json.dumps([e.to_dict() for e in events], indent=2)
        elif format == "csv":
            lines = ["event_id,event_type,timestamp,user_id,resource_type,resource_id,action"]
            for e in events:
                lines.append(
                    f"{e.event_id},{e.event_type.value},{e.timestamp.isoformat()},"
                    f"{e.user_id},{e.resource_type},{e.resource_id},{e.action}"
                )
            return "\n".join(lines)
        else:
            raise ValueError(f"Unsupported format: {format}")

    async def get_statistics(
        self,
        tenant_id: str | None = None,
        days: int = 30,
    ) -> dict[str, Any]:
        """Get audit statistics.

        Args:
            tenant_id: Optional tenant filter.
            days: Number of days to analyze.

        Returns:
            Statistics dictionary.
        """
        start_time = datetime.utcnow() - timedelta(days=days)
        events = await self.query(
            tenant_id=tenant_id,
            start_time=start_time,
            limit=100000,
        )

        # Count by type
        by_type: dict[str, int] = {}
        by_severity: dict[str, int] = {}
        by_user: dict[str, int] = {}

        for event in events:
            by_type[event.event_type.value] = by_type.get(event.event_type.value, 0) + 1
            by_severity[event.severity.value] = by_severity.get(event.severity.value, 0) + 1
            if event.user_id:
                by_user[event.user_id] = by_user.get(event.user_id, 0) + 1

        return {
            "total_events": len(events),
            "period_days": days,
            "events_by_type": by_type,
            "events_by_severity": by_severity,
            "events_by_user": dict(sorted(by_user.items(), key=lambda x: -x[1])[:10]),
        }
