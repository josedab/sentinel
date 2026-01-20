"""Model management endpoints."""

from typing import Any

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field

from sentinel.api.dependencies import StorageDep
from sentinel.core.models import Feature, ModelConfig, PaginatedResponse, ReferenceDataset
from sentinel.core.types import DataType

router = APIRouter()


class ModelCreateRequest(BaseModel):
    """Request body for creating a model."""

    name: str = Field(..., description="Model name")
    version: str = Field(default="1.0.0", description="Model version")
    description: str | None = Field(default=None, description="Description")
    features: list[Feature] = Field(default_factory=list, description="Feature definitions")
    prediction_type: str = Field(default="classification")
    drift_check_interval_minutes: int = Field(default=60)
    min_samples_for_drift: int = Field(default=100)
    warning_threshold: float = Field(default=0.1)
    critical_threshold: float = Field(default=0.2)
    alert_on_warning: bool = Field(default=True)
    alert_on_critical: bool = Field(default=True)
    alert_channels: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ModelUpdateRequest(BaseModel):
    """Request body for updating a model."""

    description: str | None = None
    features: list[Feature] | None = None
    drift_check_interval_minutes: int | None = None
    min_samples_for_drift: int | None = None
    warning_threshold: float | None = None
    critical_threshold: float | None = None
    alert_on_warning: bool | None = None
    alert_on_critical: bool | None = None
    alert_channels: list[str] | None = None
    metadata: dict[str, Any] | None = None


class ReferenceDataRequest(BaseModel):
    """Request body for setting reference data."""

    feature_statistics: dict[str, dict[str, Any]] = Field(
        ..., description="Statistics for each feature"
    )
    prediction_statistics: dict[str, Any] | None = Field(
        default=None, description="Prediction statistics"
    )
    n_samples: int = Field(..., description="Number of samples")


@router.post("", response_model=ModelConfig, status_code=status.HTTP_201_CREATED)
async def create_model(
    request: ModelCreateRequest,
    storage: StorageDep,
) -> ModelConfig:
    """Create a new model configuration.

    Args:
        request: Model creation request.
        storage: Storage backend.

    Returns:
        Created model configuration.
    """
    # Check if model with same name exists
    existing = await storage.get_model_by_name(request.name)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Model with name '{request.name}' already exists",
        )

    model = ModelConfig(
        name=request.name,
        version=request.version,
        description=request.description,
        features=request.features,
        prediction_type=request.prediction_type,
        drift_check_interval_minutes=request.drift_check_interval_minutes,
        min_samples_for_drift=request.min_samples_for_drift,
        warning_threshold=request.warning_threshold,
        critical_threshold=request.critical_threshold,
        alert_on_warning=request.alert_on_warning,
        alert_on_critical=request.alert_on_critical,
        alert_channels=request.alert_channels,
        metadata=request.metadata,
    )

    return await storage.save_model(model)


@router.get("", response_model=PaginatedResponse)
async def list_models(
    storage: StorageDep,
    page: int = 1,
    page_size: int = 50,
) -> PaginatedResponse:
    """List all registered models.

    Args:
        storage: Storage backend.
        page: Page number.
        page_size: Items per page.

    Returns:
        Paginated list of models.
    """
    offset = (page - 1) * page_size
    models, total = await storage.list_models(limit=page_size, offset=offset)

    return PaginatedResponse(
        items=[m.model_dump() for m in models],
        total=total,
        page=page,
        page_size=page_size,
        has_more=offset + len(models) < total,
    )


@router.get("/{model_id}", response_model=ModelConfig)
async def get_model(
    model_id: str,
    storage: StorageDep,
) -> ModelConfig:
    """Get a model by ID.

    Args:
        model_id: Model identifier.
        storage: Storage backend.

    Returns:
        Model configuration.
    """
    model = await storage.get_model(model_id)
    if not model:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Model not found: {model_id}",
        )
    return model


@router.patch("/{model_id}", response_model=ModelConfig)
async def update_model(
    model_id: str,
    request: ModelUpdateRequest,
    storage: StorageDep,
) -> ModelConfig:
    """Update a model configuration.

    Args:
        model_id: Model identifier.
        request: Update request.
        storage: Storage backend.

    Returns:
        Updated model configuration.
    """
    model = await storage.get_model(model_id)
    if not model:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Model not found: {model_id}",
        )

    # Apply updates
    update_data = request.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        if value is not None:
            setattr(model, key, value)

    return await storage.update_model(model)


@router.delete("/{model_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_model(
    model_id: str,
    storage: StorageDep,
) -> None:
    """Delete a model and all associated data.

    Args:
        model_id: Model identifier.
        storage: Storage backend.
    """
    deleted = await storage.delete_model(model_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Model not found: {model_id}",
        )


@router.post("/{model_id}/reference", response_model=ReferenceDataset)
async def set_reference_data(
    model_id: str,
    request: ReferenceDataRequest,
    storage: StorageDep,
) -> ReferenceDataset:
    """Set reference data for drift comparison.

    Args:
        model_id: Model identifier.
        request: Reference data request.
        storage: Storage backend.

    Returns:
        Created reference dataset.
    """
    model = await storage.get_model(model_id)
    if not model:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Model not found: {model_id}",
        )

    dataset = ReferenceDataset(
        model_id=model_id,
        n_samples=request.n_samples,
        feature_statistics=request.feature_statistics,
        prediction_statistics=request.prediction_statistics,
    )

    return await storage.save_reference_dataset(dataset)


@router.get("/{model_id}/reference", response_model=ReferenceDataset)
async def get_reference_data(
    model_id: str,
    storage: StorageDep,
) -> ReferenceDataset:
    """Get the latest reference dataset for a model.

    Args:
        model_id: Model identifier.
        storage: Storage backend.

    Returns:
        Latest reference dataset.
    """
    dataset = await storage.get_reference_dataset(model_id)
    if not dataset:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No reference data found for model: {model_id}",
        )
    return dataset
