"""Health check endpoints."""

from datetime import datetime

from fastapi import APIRouter, Depends

from sentinel import __version__
from sentinel.api.dependencies import StorageDep, get_storage
from sentinel.core.models import HealthStatus

router = APIRouter()


@router.get("/health", response_model=HealthStatus)
async def health_check() -> HealthStatus:
    """Basic health check endpoint.

    Returns:
        Health status with version info.
    """
    return HealthStatus(
        status="healthy",
        version=__version__,
        timestamp=datetime.utcnow(),
    )


@router.get("/ready", response_model=HealthStatus)
async def readiness_check(
    storage: StorageDep,
) -> HealthStatus:
    """Readiness check with component status.

    Verifies that all components are ready to serve requests.

    Args:
        storage: Storage backend.

    Returns:
        Health status with component details.
    """
    components = {}

    # Check storage
    try:
        # Simple query to verify storage is working
        await storage.list_models(limit=1)
        components["storage"] = "healthy"
    except Exception as e:
        components["storage"] = f"unhealthy: {e}"

    all_healthy = all(v == "healthy" for v in components.values())

    return HealthStatus(
        status="healthy" if all_healthy else "degraded",
        version=__version__,
        timestamp=datetime.utcnow(),
        components=components,
    )
