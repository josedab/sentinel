"""FastAPI dependencies for Sentinel API."""

from typing import Annotated, AsyncGenerator

from fastapi import Depends, Header, HTTPException, status

from sentinel.core.config import SentinelConfig, get_config
from sentinel.monitor.scheduler import MonitoringScheduler
from sentinel.storage.base import Storage
from sentinel.storage.sqlite import SQLiteStorage

# Global instances
_storage: Storage | None = None
_scheduler: MonitoringScheduler | None = None


async def get_storage() -> AsyncGenerator[Storage, None]:
    """Get the storage backend instance.

    Yields:
        Storage backend.
    """
    global _storage
    if _storage is None:
        config = get_config()
        _storage = SQLiteStorage(
            db_path=config.storage.sqlite_path,
            wal_mode=config.storage.sqlite_wal_mode,
        )
        await _storage.initialize()
    yield _storage


async def get_scheduler(
    storage: Annotated[Storage, Depends(get_storage)],
) -> MonitoringScheduler:
    """Get the monitoring scheduler instance.

    Args:
        storage: Storage backend.

    Returns:
        MonitoringScheduler instance.
    """
    global _scheduler
    if _scheduler is None:
        _scheduler = MonitoringScheduler(storage)
    return _scheduler


def get_sentinel_config() -> SentinelConfig:
    """Get the Sentinel configuration.

    Returns:
        SentinelConfig instance.
    """
    return get_config()


async def verify_api_key(
    x_api_key: Annotated[str | None, Header()] = None,
    config: Annotated[SentinelConfig, Depends(get_sentinel_config)] = None,  # type: ignore[arg-type]
) -> None:
    """Verify API key if configured.

    Args:
        x_api_key: API key from header.
        config: Sentinel configuration.

    Raises:
        HTTPException: If API key is invalid.
    """
    if config and config.api.api_key:
        if x_api_key != config.api.api_key:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid API key",
            )


# Type aliases for dependency injection
StorageDep = Annotated[Storage, Depends(get_storage)]
SchedulerDep = Annotated[MonitoringScheduler, Depends(get_scheduler)]
ConfigDep = Annotated[SentinelConfig, Depends(get_sentinel_config)]


async def cleanup() -> None:
    """Cleanup global resources."""
    global _storage, _scheduler

    if _scheduler and _scheduler.is_running:
        await _scheduler.stop()
        _scheduler = None

    if _storage:
        await _storage.close()
        _storage = None
