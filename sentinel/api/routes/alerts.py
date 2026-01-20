"""Alert management endpoints."""

from datetime import datetime

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, Field

from sentinel.api.dependencies import StorageDep
from sentinel.core.models import Alert, PaginatedResponse
from sentinel.core.types import AlertSeverity

router = APIRouter()


class AcknowledgeRequest(BaseModel):
    """Request body for acknowledging an alert."""

    acknowledged_by: str | None = Field(default=None, description="Who acknowledged")


class AlertSummary(BaseModel):
    """Summary of alert statistics."""

    total: int
    unacknowledged: int
    by_severity: dict[str, int]


@router.get("", response_model=PaginatedResponse)
async def list_alerts(
    storage: StorageDep,
    model_id: str | None = Query(default=None, description="Filter by model"),
    acknowledged: bool | None = Query(default=None, description="Filter by status"),
    severity: AlertSeverity | None = Query(default=None, description="Filter by severity"),
    start_time: datetime | None = Query(default=None),
    end_time: datetime | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
) -> PaginatedResponse:
    """List alerts with filtering.

    Args:
        storage: Storage backend.
        model_id: Filter by model ID.
        acknowledged: Filter by acknowledgment status.
        severity: Filter by severity level.
        start_time: Start of time range.
        end_time: End of time range.
        page: Page number.
        page_size: Items per page.

    Returns:
        Paginated list of alerts.
    """
    offset = (page - 1) * page_size
    alerts, total = await storage.list_alerts(
        model_id=model_id,
        acknowledged=acknowledged,
        start_time=start_time,
        end_time=end_time,
        limit=page_size,
        offset=offset,
    )

    # Filter by severity if specified (not supported directly in storage)
    if severity:
        alerts = [a for a in alerts if a.severity == severity]
        # Note: total count won't be accurate for this filter

    return PaginatedResponse(
        items=[a.model_dump() for a in alerts],
        total=total,
        page=page,
        page_size=page_size,
        has_more=offset + len(alerts) < total,
    )


@router.get("/summary", response_model=AlertSummary)
async def get_alert_summary(
    storage: StorageDep,
    model_id: str | None = Query(default=None),
) -> AlertSummary:
    """Get alert statistics summary.

    Args:
        storage: Storage backend.
        model_id: Optional model filter.

    Returns:
        Alert summary statistics.
    """
    # Get all alerts (limited for performance)
    all_alerts, total = await storage.list_alerts(
        model_id=model_id,
        limit=1000,
    )

    unack_alerts, unack_count = await storage.list_alerts(
        model_id=model_id,
        acknowledged=False,
        limit=1,
    )

    # Count by severity
    by_severity = {sev.value: 0 for sev in AlertSeverity}
    for alert in all_alerts:
        by_severity[alert.severity.value] += 1

    return AlertSummary(
        total=total,
        unacknowledged=unack_count,
        by_severity=by_severity,
    )


@router.get("/{alert_id}", response_model=Alert)
async def get_alert(
    alert_id: str,
    storage: StorageDep,
) -> Alert:
    """Get a specific alert.

    Args:
        alert_id: Alert identifier.
        storage: Storage backend.

    Returns:
        Alert details.
    """
    alert = await storage.get_alert(alert_id)
    if not alert:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Alert not found: {alert_id}",
        )
    return alert


@router.post("/{alert_id}/acknowledge", response_model=Alert)
async def acknowledge_alert(
    alert_id: str,
    request: AcknowledgeRequest,
    storage: StorageDep,
) -> Alert:
    """Acknowledge an alert.

    Args:
        alert_id: Alert identifier.
        request: Acknowledgment details.
        storage: Storage backend.

    Returns:
        Updated alert.
    """
    alert = await storage.get_alert(alert_id)
    if not alert:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Alert not found: {alert_id}",
        )

    if alert.acknowledged:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Alert already acknowledged",
        )

    alert.acknowledge(by=request.acknowledged_by)
    return await storage.update_alert(alert)


@router.post("/acknowledge-all", response_model=dict[str, int])
async def acknowledge_all_alerts(
    storage: StorageDep,
    model_id: str | None = Query(default=None),
    acknowledged_by: str | None = Query(default=None),
) -> dict[str, int]:
    """Acknowledge all unacknowledged alerts.

    Args:
        storage: Storage backend.
        model_id: Optional model filter.
        acknowledged_by: Who is acknowledging.

    Returns:
        Count of acknowledged alerts.
    """
    alerts, _ = await storage.list_alerts(
        model_id=model_id,
        acknowledged=False,
        limit=1000,
    )

    count = 0
    for alert in alerts:
        alert.acknowledge(by=acknowledged_by)
        await storage.update_alert(alert)
        count += 1

    return {"acknowledged": count}
