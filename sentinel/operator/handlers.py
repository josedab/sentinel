"""Kopf handlers for Sentinel Kubernetes operator.

This module contains the kopf event handlers that respond to
Kubernetes resource events and delegate to reconcilers.
"""

import asyncio
import logging
import os
from typing import Any

import kopf

from sentinel.operator.reconcilers import (
    AlertChannelReconciler,
    ModelReconciler,
    MonitorReconciler,
    RemediationReconciler,
)

logger = logging.getLogger(__name__)

# Global clients (initialized on startup)
_sentinel_client: Any = None
_k8s_client: Any = None
_reconcilers: dict[str, Any] = {}


@kopf.on.startup()
async def startup(settings: kopf.OperatorSettings, **_: Any) -> None:
    """Initialize operator on startup."""
    global _sentinel_client, _k8s_client, _reconcilers

    # Configure operator settings
    settings.posting.level = logging.WARNING
    settings.watching.server_timeout = 600
    settings.batching.idle_timeout = 1.0

    # Initialize Sentinel client
    sentinel_url = os.environ.get("SENTINEL_API_URL", "http://sentinel-api:8000")
    api_key = os.environ.get("SENTINEL_API_KEY", "")

    from sentinel.sdk import SentinelClient
    _sentinel_client = SentinelClient(base_url=sentinel_url, api_key=api_key)

    # Initialize Kubernetes client
    try:
        from kubernetes import client, config
        try:
            config.load_incluster_config()
        except config.ConfigException:
            config.load_kube_config()

        _k8s_client = client.CustomObjectsApi()
    except Exception as e:
        logger.warning(f"Failed to initialize K8s client: {e}")
        _k8s_client = None

    # Initialize reconcilers
    _reconcilers = {
        "model": ModelReconciler(_sentinel_client, _k8s_client),
        "monitor": MonitorReconciler(_sentinel_client, _k8s_client),
        "alertchannel": AlertChannelReconciler(_sentinel_client, _k8s_client),
        "remediation": RemediationReconciler(_sentinel_client, _k8s_client),
    }

    logger.info("Sentinel operator started")


@kopf.on.cleanup()
async def cleanup(**_: Any) -> None:
    """Clean up on shutdown."""
    global _sentinel_client
    if _sentinel_client:
        await _sentinel_client.close()
    logger.info("Sentinel operator stopped")


# --- SentinelModel Handlers ---

@kopf.on.create("sentinel.io", "v1alpha1", "sentinelmodels")
@kopf.on.update("sentinel.io", "v1alpha1", "sentinelmodels")
@kopf.on.resume("sentinel.io", "v1alpha1", "sentinelmodels")
async def reconcile_model(
    name: str,
    namespace: str,
    spec: dict[str, Any],
    status: dict[str, Any],
    patch: kopf.Patch,
    **_: Any,
) -> dict[str, Any]:
    """Reconcile SentinelModel resource."""
    logger.info(f"Reconciling SentinelModel {namespace}/{name}")

    reconciler = _reconcilers.get("model")
    if not reconciler:
        raise kopf.TemporaryError("Reconciler not initialized", delay=30)

    new_status = await reconciler.reconcile(name, namespace, spec)

    # Update status
    patch.status["phase"] = new_status.get("phase", "Unknown")
    patch.status["conditions"] = new_status.get("conditions", [])
    patch.status["driftStatus"] = new_status.get("driftStatus", "unknown")
    patch.status["predictionCount"] = new_status.get("predictionCount", 0)
    if "lastDriftCheck" in new_status:
        patch.status["lastDriftCheck"] = new_status["lastDriftCheck"]

    return {"reconciled": True}


@kopf.on.delete("sentinel.io", "v1alpha1", "sentinelmodels")
async def delete_model(
    name: str,
    namespace: str,
    **_: Any,
) -> None:
    """Handle SentinelModel deletion."""
    logger.info(f"Deleting SentinelModel {namespace}/{name}")

    reconciler = _reconcilers.get("model")
    if reconciler:
        await reconciler.delete(name, namespace)


# --- SentinelMonitor Handlers ---

@kopf.on.create("sentinel.io", "v1alpha1", "sentinelmonitors")
@kopf.on.update("sentinel.io", "v1alpha1", "sentinelmonitors")
@kopf.on.resume("sentinel.io", "v1alpha1", "sentinelmonitors")
async def reconcile_monitor(
    name: str,
    namespace: str,
    spec: dict[str, Any],
    status: dict[str, Any],
    patch: kopf.Patch,
    **_: Any,
) -> dict[str, Any]:
    """Reconcile SentinelMonitor resource."""
    logger.info(f"Reconciling SentinelMonitor {namespace}/{name}")

    reconciler = _reconcilers.get("monitor")
    if not reconciler:
        raise kopf.TemporaryError("Reconciler not initialized", delay=30)

    new_status = await reconciler.reconcile(name, namespace, spec)

    # Update status
    patch.status["phase"] = new_status.get("phase", "Unknown")
    patch.status["conditions"] = new_status.get("conditions", [])
    patch.status["targetModels"] = new_status.get("targetModels", 0)
    if "nextRun" in new_status:
        patch.status["nextRun"] = new_status["nextRun"]
    if "lastRun" in new_status:
        patch.status["lastRun"] = new_status["lastRun"]

    return {"reconciled": True}


@kopf.on.delete("sentinel.io", "v1alpha1", "sentinelmonitors")
async def delete_monitor(
    name: str,
    namespace: str,
    **_: Any,
) -> None:
    """Handle SentinelMonitor deletion."""
    logger.info(f"Deleting SentinelMonitor {namespace}/{name}")

    reconciler = _reconcilers.get("monitor")
    if reconciler:
        await reconciler.delete(name, namespace)


# --- SentinelAlertChannel Handlers ---

@kopf.on.create("sentinel.io", "v1alpha1", "sentinelalertchannels")
@kopf.on.update("sentinel.io", "v1alpha1", "sentinelalertchannels")
@kopf.on.resume("sentinel.io", "v1alpha1", "sentinelalertchannels")
async def reconcile_alertchannel(
    name: str,
    namespace: str,
    spec: dict[str, Any],
    status: dict[str, Any],
    patch: kopf.Patch,
    **_: Any,
) -> dict[str, Any]:
    """Reconcile SentinelAlertChannel resource."""
    logger.info(f"Reconciling SentinelAlertChannel {namespace}/{name}")

    reconciler = _reconcilers.get("alertchannel")
    if not reconciler:
        raise kopf.TemporaryError("Reconciler not initialized", delay=30)

    new_status = await reconciler.reconcile(name, namespace, spec)

    # Update status
    patch.status["phase"] = new_status.get("phase", "Unknown")
    patch.status["conditions"] = new_status.get("conditions", [])
    patch.status["alertsSent"] = new_status.get("alertsSent", 0)
    patch.status["alertsFailed"] = new_status.get("alertsFailed", 0)
    if "lastAlert" in new_status:
        patch.status["lastAlert"] = new_status["lastAlert"]

    return {"reconciled": True}


@kopf.on.delete("sentinel.io", "v1alpha1", "sentinelalertchannels")
async def delete_alertchannel(
    name: str,
    namespace: str,
    **_: Any,
) -> None:
    """Handle SentinelAlertChannel deletion."""
    logger.info(f"Deleting SentinelAlertChannel {namespace}/{name}")

    reconciler = _reconcilers.get("alertchannel")
    if reconciler:
        await reconciler.delete(name, namespace)


# --- SentinelRemediation Handlers ---

@kopf.on.create("sentinel.io", "v1alpha1", "sentinelremediations")
@kopf.on.update("sentinel.io", "v1alpha1", "sentinelremediations")
@kopf.on.resume("sentinel.io", "v1alpha1", "sentinelremediations")
async def reconcile_remediation(
    name: str,
    namespace: str,
    spec: dict[str, Any],
    status: dict[str, Any],
    patch: kopf.Patch,
    **_: Any,
) -> dict[str, Any]:
    """Reconcile SentinelRemediation resource."""
    logger.info(f"Reconciling SentinelRemediation {namespace}/{name}")

    reconciler = _reconcilers.get("remediation")
    if not reconciler:
        raise kopf.TemporaryError("Reconciler not initialized", delay=30)

    new_status = await reconciler.reconcile(name, namespace, spec)

    # Update status
    patch.status["phase"] = new_status.get("phase", "Unknown")
    patch.status["conditions"] = new_status.get("conditions", [])
    patch.status["executionCount"] = new_status.get("executionCount", 0)
    patch.status["successCount"] = new_status.get("successCount", 0)
    patch.status["failureCount"] = new_status.get("failureCount", 0)
    if "lastTriggered" in new_status:
        patch.status["lastTriggered"] = new_status["lastTriggered"]
    if "lastExecuted" in new_status:
        patch.status["lastExecuted"] = new_status["lastExecuted"]
    if "lastResult" in new_status:
        patch.status["lastResult"] = new_status["lastResult"]

    return {"reconciled": True}


@kopf.on.delete("sentinel.io", "v1alpha1", "sentinelremediations")
async def delete_remediation(
    name: str,
    namespace: str,
    **_: Any,
) -> None:
    """Handle SentinelRemediation deletion."""
    logger.info(f"Deleting SentinelRemediation {namespace}/{name}")

    reconciler = _reconcilers.get("remediation")
    if reconciler:
        await reconciler.delete(name, namespace)


# --- Periodic Timer for Drift Checks ---

@kopf.timer("sentinel.io", "v1alpha1", "sentinelmodels", interval=300, idle=60)
async def periodic_drift_check(
    name: str,
    namespace: str,
    spec: dict[str, Any],
    status: dict[str, Any],
    patch: kopf.Patch,
    **_: Any,
) -> None:
    """Periodic drift check for models."""
    model_id = f"{namespace}/{name}"

    # Skip if monitoring is disabled
    monitoring = spec.get("monitoring", {})
    if not monitoring.get("enabled", True):
        return

    try:
        # Trigger drift check
        report = await _sentinel_client.run_drift_check(model_id)

        if report:
            patch.status["driftStatus"] = report.overall_status
            patch.status["lastDriftCheck"] = report.timestamp.isoformat()

            # Update phase based on drift status
            if report.overall_status == "critical":
                patch.status["phase"] = "Degraded"
            elif report.overall_status == "warning":
                patch.status["phase"] = "Monitoring"
            else:
                patch.status["phase"] = "Monitoring"

            logger.info(f"Drift check for {model_id}: {report.overall_status}")

    except Exception as e:
        logger.error(f"Drift check failed for {model_id}: {e}")


# --- Webhook for Alert Forwarding ---

@kopf.on.field("sentinel.io", "v1alpha1", "sentinelmodels", field="status.driftStatus")
async def on_drift_status_change(
    name: str,
    namespace: str,
    old: str | None,
    new: str | None,
    spec: dict[str, Any],
    **_: Any,
) -> None:
    """Handle drift status changes for alerting."""
    if old == new:
        return

    model_id = f"{namespace}/{name}"
    logger.info(f"Drift status changed for {model_id}: {old} -> {new}")

    # Check alert configuration
    alerts = spec.get("alerts", {})
    if not alerts.get("enabled", True):
        return

    # Send alerts based on severity
    if new in ("warning", "critical"):
        channels = alerts.get("channels", [])
        for channel in channels:
            try:
                channel_name = channel.get("name")
                await _sentinel_client.send_alert(
                    model_id=model_id,
                    severity=new,
                    channel=f"{namespace}/{channel_name}",
                    message=f"Drift detected: {new} for model {model_id}",
                )
            except Exception as e:
                logger.error(f"Failed to send alert to {channel_name}: {e}")
