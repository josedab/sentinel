"""Drift detection endpoints."""

from datetime import datetime, timedelta

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, Field

from sentinel.api.dependencies import SchedulerDep, StorageDep
from sentinel.core.models import DriftReport, DriftResult, PaginatedResponse
from sentinel.core.types import DriftStatus
from sentinel.monitor.data_monitor import DataMonitor

router = APIRouter()


class DriftStatusResponse(BaseModel):
    """Response with current drift status."""

    model_id: str
    status: DriftStatus
    overall_score: float
    last_check: datetime | None
    drifted_features: list[str]
    critical_features: list[str]


class DriftCheckRequest(BaseModel):
    """Request body for triggering a drift check."""

    start_time: datetime | None = Field(default=None, description="Start of period")
    end_time: datetime | None = Field(default=None, description="End of period")


@router.get("/{model_id}/status", response_model=DriftStatusResponse)
async def get_drift_status(
    model_id: str,
    storage: StorageDep,
) -> DriftStatusResponse:
    """Get current drift status for a model.

    Args:
        model_id: Model identifier.
        storage: Storage backend.

    Returns:
        Current drift status.
    """
    # Verify model exists
    model = await storage.get_model(model_id)
    if not model:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Model not found: {model_id}",
        )

    # Get latest drift report
    report = await storage.get_latest_drift_report(model_id)

    if not report:
        return DriftStatusResponse(
            model_id=model_id,
            status=DriftStatus.UNKNOWN,
            overall_score=0.0,
            last_check=None,
            drifted_features=[],
            critical_features=[],
        )

    return DriftStatusResponse(
        model_id=model_id,
        status=report.overall_status,
        overall_score=report.overall_score,
        last_check=report.timestamp,
        drifted_features=report.drifted_features,
        critical_features=report.critical_features,
    )


@router.post("/{model_id}/check", response_model=DriftReport)
async def trigger_drift_check(
    model_id: str,
    request: DriftCheckRequest,
    storage: StorageDep,
) -> DriftReport:
    """Trigger an immediate drift check.

    Args:
        model_id: Model identifier.
        request: Check parameters.
        storage: Storage backend.

    Returns:
        Drift report from the check.
    """
    # Get model
    model = await storage.get_model(model_id)
    if not model:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Model not found: {model_id}",
        )

    # Get reference dataset
    ref_dataset = await storage.get_reference_dataset(model_id)
    if not ref_dataset:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"No reference data set for model: {model_id}",
        )

    # Set up time range
    end_time = request.end_time or datetime.utcnow()
    start_time = request.start_time or (
        end_time - timedelta(minutes=model.drift_check_interval_minutes)
    )

    # Get current predictions
    predictions, total = await storage.get_predictions(
        model_id=model_id,
        start_time=start_time,
        end_time=end_time,
    )

    if not predictions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No predictions found in the specified time range",
        )

    if total < model.min_samples_for_drift:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Insufficient predictions: {total} < {model.min_samples_for_drift}",
        )

    # Create monitor and run check
    monitor = DataMonitor(model, storage)
    monitor._feature_monitor.import_reference_dataset(ref_dataset)

    report = await monitor.check_drift(
        current_predictions=predictions,
        start_time=start_time,
        end_time=end_time,
    )

    return report


@router.get("/{model_id}/history", response_model=PaginatedResponse)
async def get_drift_history(
    model_id: str,
    storage: StorageDep,
    start_time: datetime | None = Query(default=None),
    end_time: datetime | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
) -> PaginatedResponse:
    """Get drift report history for a model.

    Args:
        model_id: Model identifier.
        storage: Storage backend.
        start_time: Start of time range.
        end_time: End of time range.
        page: Page number.
        page_size: Items per page.

    Returns:
        Paginated list of drift reports.
    """
    offset = (page - 1) * page_size
    reports, total = await storage.list_drift_reports(
        model_id=model_id,
        start_time=start_time,
        end_time=end_time,
        limit=page_size,
        offset=offset,
    )

    return PaginatedResponse(
        items=[r.model_dump() for r in reports],
        total=total,
        page=page,
        page_size=page_size,
        has_more=offset + len(reports) < total,
    )


@router.get("/{model_id}/report/{report_id}", response_model=DriftReport)
async def get_drift_report(
    model_id: str,
    report_id: str,
    storage: StorageDep,
) -> DriftReport:
    """Get a specific drift report.

    Args:
        model_id: Model identifier.
        report_id: Report identifier.
        storage: Storage backend.

    Returns:
        Drift report.
    """
    report = await storage.get_drift_report(report_id)

    if not report or report.model_id != model_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Report not found: {report_id}",
        )

    return report


@router.get("/{model_id}/features", response_model=list[DriftResult])
async def get_feature_drift(
    model_id: str,
    storage: StorageDep,
) -> list[DriftResult]:
    """Get latest per-feature drift results.

    Args:
        model_id: Model identifier.
        storage: Storage backend.

    Returns:
        List of feature drift results.
    """
    report = await storage.get_latest_drift_report(model_id)

    if not report:
        return []

    return report.feature_results
