"""Prediction logging endpoints."""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Query, status
from pydantic import BaseModel, Field

from sentinel.api.dependencies import StorageDep
from sentinel.core.models import PaginatedResponse, Prediction

router = APIRouter()


class PredictionRequest(BaseModel):
    """Request body for logging a single prediction."""

    model_id: str = Field(..., description="Model identifier")
    features: dict[str, Any] = Field(..., description="Input feature values")
    prediction: Any = Field(..., description="Model prediction output")
    prediction_proba: list[float] | None = Field(
        default=None, description="Prediction probabilities"
    )
    actual: Any | None = Field(default=None, description="Ground truth value")
    metadata: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime | None = Field(default=None, description="Prediction timestamp")


class BatchPredictionRequest(BaseModel):
    """Request body for logging multiple predictions."""

    predictions: list[PredictionRequest] = Field(
        ..., description="List of predictions"
    )


class PredictionResponse(BaseModel):
    """Response for prediction operations."""

    id: str
    model_id: str
    timestamp: datetime


class BatchPredictionResponse(BaseModel):
    """Response for batch prediction operations."""

    count: int
    predictions: list[PredictionResponse]


@router.post("", response_model=PredictionResponse, status_code=status.HTTP_201_CREATED)
async def log_prediction(
    request: PredictionRequest,
    storage: StorageDep,
) -> PredictionResponse:
    """Log a single prediction.

    Args:
        request: Prediction data.
        storage: Storage backend.

    Returns:
        Created prediction info.
    """
    # Verify model exists
    model = await storage.get_model(request.model_id)
    if not model:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Model not found: {request.model_id}",
        )

    prediction = Prediction(
        model_id=request.model_id,
        timestamp=request.timestamp or datetime.utcnow(),
        features=request.features,
        prediction=request.prediction,
        prediction_proba=request.prediction_proba,
        actual=request.actual,
        metadata=request.metadata,
    )

    saved = await storage.save_prediction(prediction)

    return PredictionResponse(
        id=saved.id,
        model_id=saved.model_id,
        timestamp=saved.timestamp,
    )


@router.post("/batch", response_model=BatchPredictionResponse)
async def log_predictions_batch(
    request: BatchPredictionRequest,
    storage: StorageDep,
) -> BatchPredictionResponse:
    """Log multiple predictions in a batch.

    Args:
        request: Batch of predictions.
        storage: Storage backend.

    Returns:
        Batch response with created predictions.
    """
    if not request.predictions:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No predictions provided",
        )

    # Verify all models exist
    model_ids = {p.model_id for p in request.predictions}
    for model_id in model_ids:
        model = await storage.get_model(model_id)
        if not model:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Model not found: {model_id}",
            )

    predictions = [
        Prediction(
            model_id=p.model_id,
            timestamp=p.timestamp or datetime.utcnow(),
            features=p.features,
            prediction=p.prediction,
            prediction_proba=p.prediction_proba,
            actual=p.actual,
            metadata=p.metadata,
        )
        for p in request.predictions
    ]

    saved = await storage.save_predictions_batch(predictions)

    return BatchPredictionResponse(
        count=len(saved),
        predictions=[
            PredictionResponse(id=p.id, model_id=p.model_id, timestamp=p.timestamp)
            for p in saved
        ],
    )


@router.get("", response_model=PaginatedResponse)
async def get_predictions(
    storage: StorageDep,
    model_id: str = Query(..., description="Model ID"),
    start_time: datetime | None = Query(default=None, description="Start time filter"),
    end_time: datetime | None = Query(default=None, description="End time filter"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=1000),
) -> PaginatedResponse:
    """Get predictions for a model.

    Args:
        storage: Storage backend.
        model_id: Model identifier.
        start_time: Start of time range.
        end_time: End of time range.
        page: Page number.
        page_size: Items per page.

    Returns:
        Paginated list of predictions.
    """
    offset = (page - 1) * page_size
    predictions, total = await storage.get_predictions(
        model_id=model_id,
        start_time=start_time,
        end_time=end_time,
        limit=page_size,
        offset=offset,
    )

    return PaginatedResponse(
        items=[p.model_dump() for p in predictions],
        total=total,
        page=page,
        page_size=page_size,
        has_more=offset + len(predictions) < total,
    )


@router.get("/count")
async def get_prediction_count(
    storage: StorageDep,
    model_id: str = Query(..., description="Model ID"),
    start_time: datetime | None = Query(default=None),
    end_time: datetime | None = Query(default=None),
) -> dict[str, int]:
    """Get prediction count for a model.

    Args:
        storage: Storage backend.
        model_id: Model identifier.
        start_time: Start of time range.
        end_time: End of time range.

    Returns:
        Count of predictions.
    """
    count = await storage.get_prediction_count(
        model_id=model_id,
        start_time=start_time,
        end_time=end_time,
    )
    return {"count": count}
