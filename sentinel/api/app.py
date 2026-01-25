"""FastAPI application for Sentinel."""

import logging
from contextlib import asynccontextmanager
from collections.abc import AsyncGenerator

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from sentinel import __version__
from sentinel.api.dependencies import cleanup, get_storage
from sentinel.api.routes import alerts, drift, health, models, predictions
from sentinel.core.config import get_config

logger = logging.getLogger(__name__)

# Global metrics collector
_metrics_collector = None


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan handler.

    Handles startup and shutdown tasks.
    """
    global _metrics_collector

    logger.info(f"Starting Sentinel API v{__version__}")
    config = get_config()

    # Initialize storage on startup
    storage = None
    async for s in get_storage():
        storage = s
        logger.info("Storage initialized")
        break

    # Start metrics collector if enabled
    if config.metrics.enabled and storage is not None:
        try:
            from sentinel.metrics.collectors import MetricsCollector

            _metrics_collector = MetricsCollector(
                storage=storage,
                collect_interval=config.metrics.collect_interval_seconds,
            )
            await _metrics_collector.start()
            logger.info("Metrics collector started")
        except ImportError:
            logger.warning(
                "prometheus_client not installed, metrics collection disabled"
            )

    yield

    # Cleanup on shutdown
    logger.info("Shutting down Sentinel API")

    if _metrics_collector and _metrics_collector.is_running:
        await _metrics_collector.stop()
        _metrics_collector = None

    await cleanup()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application.

    Returns:
        Configured FastAPI application.
    """
    config = get_config()

    app = FastAPI(
        title="Sentinel ML Monitoring API",
        description="Real-time ML monitoring platform for detecting data drift, "
        "feature drift, and prediction distribution changes.",
        version=__version__,
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
    )

    # Add CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.api.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Add metrics middleware if prometheus_client is available
    if config.metrics.enabled:
        try:
            from sentinel.api.middleware.request_metrics import RequestMetricsMiddleware

            app.add_middleware(RequestMetricsMiddleware)
        except ImportError:
            logger.warning(
                "prometheus_client not installed, request metrics middleware disabled"
            )

    # Include routers
    app.include_router(health.router, tags=["Health"])
    app.include_router(models.router, prefix="/models", tags=["Models"])
    app.include_router(predictions.router, prefix="/predictions", tags=["Predictions"])
    app.include_router(drift.router, prefix="/drift", tags=["Drift"])
    app.include_router(alerts.router, prefix="/alerts", tags=["Alerts"])

    # Include metrics router if enabled
    if config.metrics.enabled:
        try:
            from sentinel.api.routes import metrics

            app.include_router(metrics.router, tags=["Metrics"])
        except ImportError:
            logger.warning("prometheus_client not installed, /metrics endpoint disabled")

    return app


# Create default app instance
app = create_app()


def main() -> None:
    """Run the API server."""
    config = get_config()

    logging.basicConfig(
        level=getattr(logging, config.log_level),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    uvicorn.run(
        "sentinel.api.app:app",
        host=config.api.host,
        port=config.api.port,
        reload=config.api.reload,
        workers=config.api.workers,
    )


if __name__ == "__main__":
    main()
