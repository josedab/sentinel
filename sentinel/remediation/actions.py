"""Action handlers for remediation actions.

This module provides handlers for various remediation actions
that can be executed in response to drift or alerts.
"""

import asyncio
import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

logger = logging.getLogger(__name__)


class ActionHandler(ABC):
    """Abstract base class for action handlers."""

    @property
    @abstractmethod
    def action_type(self) -> str:
        """Return the action type this handler handles."""
        pass

    @abstractmethod
    async def execute(
        self,
        config: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """Execute the action.

        Args:
            config: Action configuration.
            context: Execution context.

        Returns:
            Result dictionary.
        """
        pass

    async def validate_config(self, config: dict[str, Any]) -> list[str]:
        """Validate action configuration.

        Args:
            config: Configuration to validate.

        Returns:
            List of validation errors (empty if valid).
        """
        return []


class UpdateReferenceAction(ActionHandler):
    """Action to update model reference data.

    Updates the reference distribution used for drift detection
    using recent prediction data.
    """

    def __init__(self, sentinel_client: Any) -> None:
        """Initialize action handler.

        Args:
            sentinel_client: Sentinel API client.
        """
        self.client = sentinel_client

    @property
    def action_type(self) -> str:
        return "update_reference"

    async def execute(
        self,
        config: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """Update model reference data."""
        model_id = context.get("model_id")
        if not model_id:
            raise ValueError("model_id required in context")

        # Get configuration
        window_size = config.get("window_size", 10000)
        source = config.get("source", "recent_predictions")
        exclude_period_minutes = config.get("exclude_period_minutes", 60)

        logger.info(f"Updating reference for model {model_id}")

        if source == "recent_predictions":
            # Get recent predictions
            end_time = datetime.utcnow() - timedelta(minutes=exclude_period_minutes)
            predictions = await self.client.get_predictions(
                model_id=model_id,
                limit=window_size,
                end_time=end_time,
            )

            if len(predictions) < config.get("min_samples", 100):
                raise ValueError(
                    f"Insufficient predictions: {len(predictions)} < {config.get('min_samples', 100)}"
                )

            # Extract features and update reference
            feature_data = [p.features for p in predictions]
            await self.client.set_reference_data(model_id, feature_data)

            return {
                "samples_used": len(predictions),
                "model_id": model_id,
                "updated_at": datetime.utcnow().isoformat(),
            }

        elif source == "storage":
            # Load from specified storage location
            storage_path = config.get("storage_path")
            if not storage_path:
                raise ValueError("storage_path required for storage source")

            await self.client.load_reference_from_storage(model_id, storage_path)

            return {
                "source": storage_path,
                "model_id": model_id,
                "updated_at": datetime.utcnow().isoformat(),
            }

        else:
            raise ValueError(f"Unknown source: {source}")

    async def validate_config(self, config: dict[str, Any]) -> list[str]:
        """Validate configuration."""
        errors = []

        if config.get("source") == "storage" and not config.get("storage_path"):
            errors.append("storage_path required when source is 'storage'")

        if config.get("window_size", 10000) < 100:
            errors.append("window_size must be at least 100")

        return errors


class RollbackModelAction(ActionHandler):
    """Action to rollback a model deployment.

    Supports rolling back to a previous model version or deployment.
    """

    def __init__(self, deployment_client: Any) -> None:
        """Initialize action handler.

        Args:
            deployment_client: Deployment management client.
        """
        self.client = deployment_client

    @property
    def action_type(self) -> str:
        return "rollback_model"

    async def execute(
        self,
        config: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """Rollback model deployment."""
        model_id = context.get("model_id")
        if not model_id:
            raise ValueError("model_id required in context")

        # Get rollback target
        target_version = config.get("target_version")
        rollback_steps = config.get("rollback_steps", 1)

        logger.info(f"Rolling back model {model_id}")

        if target_version:
            # Rollback to specific version
            result = await self.client.deploy_version(model_id, target_version)
            return {
                "model_id": model_id,
                "rolled_back_to": target_version,
                "deployment_id": result.get("deployment_id"),
            }
        else:
            # Rollback N steps
            result = await self.client.rollback(model_id, steps=rollback_steps)
            return {
                "model_id": model_id,
                "rolled_back_steps": rollback_steps,
                "new_version": result.get("version"),
                "deployment_id": result.get("deployment_id"),
            }


class ScaleDeploymentAction(ActionHandler):
    """Action to scale a deployment.

    Supports scaling Kubernetes deployments or other infrastructure.
    """

    def __init__(self, k8s_client: Any | None = None) -> None:
        """Initialize action handler.

        Args:
            k8s_client: Kubernetes client (optional).
        """
        self.k8s_client = k8s_client

    @property
    def action_type(self) -> str:
        return "scale_deployment"

    async def execute(
        self,
        config: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """Scale deployment."""
        deployment_name = config.get("deployment_name")
        namespace = config.get("namespace", "default")
        replicas = config.get("replicas")
        scale_by = config.get("scale_by")  # +N or -N

        if not deployment_name:
            raise ValueError("deployment_name required")

        logger.info(f"Scaling deployment {namespace}/{deployment_name}")

        if self.k8s_client:
            # Kubernetes scaling
            return await self._scale_kubernetes(
                deployment_name, namespace, replicas, scale_by
            )
        else:
            # Generic webhook-based scaling
            webhook_url = config.get("webhook_url")
            if webhook_url:
                return await self._scale_webhook(webhook_url, config)

            raise ValueError("No scaling method configured")

    async def _scale_kubernetes(
        self,
        deployment_name: str,
        namespace: str,
        replicas: int | None,
        scale_by: int | None,
    ) -> dict[str, Any]:
        """Scale Kubernetes deployment."""
        from kubernetes import client

        apps_v1 = client.AppsV1Api(self.k8s_client)

        # Get current deployment
        deployment = await asyncio.get_event_loop().run_in_executor(
            None,
            lambda: apps_v1.read_namespaced_deployment(deployment_name, namespace),
        )

        current_replicas = deployment.spec.replicas or 1

        # Calculate new replica count
        if replicas is not None:
            new_replicas = replicas
        elif scale_by is not None:
            new_replicas = max(0, current_replicas + scale_by)
        else:
            raise ValueError("Either replicas or scale_by required")

        # Update deployment
        deployment.spec.replicas = new_replicas
        await asyncio.get_event_loop().run_in_executor(
            None,
            lambda: apps_v1.patch_namespaced_deployment(
                deployment_name, namespace, deployment
            ),
        )

        return {
            "deployment": deployment_name,
            "namespace": namespace,
            "previous_replicas": current_replicas,
            "new_replicas": new_replicas,
        }

    async def _scale_webhook(
        self,
        webhook_url: str,
        config: dict[str, Any],
    ) -> dict[str, Any]:
        """Scale via webhook."""
        import aiohttp

        payload = {
            "deployment_name": config.get("deployment_name"),
            "namespace": config.get("namespace", "default"),
            "replicas": config.get("replicas"),
            "scale_by": config.get("scale_by"),
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(webhook_url, json=payload) as resp:
                if resp.status >= 400:
                    raise Exception(f"Webhook returned {resp.status}")
                return await resp.json()


class NotifyAction(ActionHandler):
    """Action to send notifications.

    Supports various notification channels like Slack, email, PagerDuty.
    """

    def __init__(self, alert_manager: Any) -> None:
        """Initialize action handler.

        Args:
            alert_manager: Alert manager instance.
        """
        self.alert_manager = alert_manager

    @property
    def action_type(self) -> str:
        return "notify"

    async def execute(
        self,
        config: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """Send notification."""
        channels = config.get("channels", [])
        title = config.get("title", "Remediation Notification")
        message = config.get("message", "")
        severity = config.get("severity", "info")

        # Template substitution
        message = self._render_template(message, context)
        title = self._render_template(title, context)

        results = []
        for channel in channels:
            try:
                await self.alert_manager.send_notification(
                    channel=channel,
                    title=title,
                    message=message,
                    severity=severity,
                    metadata=context,
                )
                results.append({"channel": channel, "success": True})
            except Exception as e:
                results.append({"channel": channel, "success": False, "error": str(e)})

        return {
            "notifications_sent": len([r for r in results if r["success"]]),
            "results": results,
        }

    def _render_template(self, template: str, context: dict[str, Any]) -> str:
        """Render template with context variables."""
        try:
            return template.format(**context)
        except KeyError:
            return template


class WebhookAction(ActionHandler):
    """Action to call external webhooks.

    Supports POST/PUT requests with configurable payloads.
    """

    @property
    def action_type(self) -> str:
        return "webhook"

    async def execute(
        self,
        config: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """Call webhook."""
        import aiohttp

        url = config.get("url")
        method = config.get("method", "POST").upper()
        headers = config.get("headers", {})
        body_template = config.get("body_template")
        timeout = config.get("timeout_seconds", 30)

        if not url:
            raise ValueError("url required")

        # Build request body
        if body_template:
            import json
            body = json.loads(
                self._render_template(json.dumps(body_template), context)
            )
        else:
            body = context

        logger.info(f"Calling webhook: {method} {url}")

        async with aiohttp.ClientSession() as session:
            async with session.request(
                method,
                url,
                json=body,
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=timeout),
            ) as resp:
                response_body = await resp.text()

                if resp.status >= 400:
                    raise Exception(
                        f"Webhook returned {resp.status}: {response_body}"
                    )

                return {
                    "status_code": resp.status,
                    "response": response_body[:1000],  # Truncate
                }

    def _render_template(self, template: str, context: dict[str, Any]) -> str:
        """Render template with context variables."""
        for key, value in context.items():
            template = template.replace(f"{{{key}}}", str(value))
        return template


class RunbookAction(ActionHandler):
    """Action to execute runbooks.

    Runbooks are predefined sequences of actions.
    """

    def __init__(self, action_registry: dict[str, ActionHandler]) -> None:
        """Initialize action handler.

        Args:
            action_registry: Registry of available action handlers.
        """
        self.action_registry = action_registry

    @property
    def action_type(self) -> str:
        return "runbook"

    async def execute(
        self,
        config: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """Execute runbook."""
        steps = config.get("steps", [])
        stop_on_failure = config.get("stop_on_failure", True)

        results = []
        for i, step in enumerate(steps):
            action_type = step.get("action")
            step_config = step.get("config", {})
            step_name = step.get("name", f"Step {i + 1}")

            handler = self.action_registry.get(action_type)
            if not handler:
                results.append({
                    "step": step_name,
                    "success": False,
                    "error": f"Unknown action: {action_type}",
                })
                if stop_on_failure:
                    break
                continue

            try:
                # Update context with previous results
                step_context = {**context, "previous_results": results}

                result = await handler.execute(step_config, step_context)
                results.append({
                    "step": step_name,
                    "success": True,
                    "result": result,
                })

            except Exception as e:
                results.append({
                    "step": step_name,
                    "success": False,
                    "error": str(e),
                })
                if stop_on_failure:
                    break

        success_count = len([r for r in results if r["success"]])

        return {
            "steps_executed": len(results),
            "steps_succeeded": success_count,
            "steps_failed": len(results) - success_count,
            "results": results,
        }


class DisableModelAction(ActionHandler):
    """Action to disable a model from serving traffic."""

    def __init__(self, sentinel_client: Any) -> None:
        """Initialize action handler.

        Args:
            sentinel_client: Sentinel API client.
        """
        self.client = sentinel_client

    @property
    def action_type(self) -> str:
        return "disable_model"

    async def execute(
        self,
        config: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """Disable model."""
        model_id = context.get("model_id")
        if not model_id:
            raise ValueError("model_id required in context")

        duration_minutes = config.get("duration_minutes")
        reason = config.get("reason", "Automatic disable due to drift")

        logger.info(f"Disabling model {model_id}")

        await self.client.disable_model(
            model_id=model_id,
            reason=reason,
            duration_minutes=duration_minutes,
        )

        return {
            "model_id": model_id,
            "disabled_at": datetime.utcnow().isoformat(),
            "duration_minutes": duration_minutes,
            "reason": reason,
        }


def create_action_registry(
    sentinel_client: Any = None,
    alert_manager: Any = None,
    k8s_client: Any = None,
    deployment_client: Any = None,
) -> dict[str, ActionHandler]:
    """Create a registry of action handlers.

    Args:
        sentinel_client: Sentinel API client.
        alert_manager: Alert manager instance.
        k8s_client: Kubernetes client.
        deployment_client: Deployment management client.

    Returns:
        Dictionary mapping action types to handlers.
    """
    registry: dict[str, ActionHandler] = {}

    if sentinel_client:
        registry["update_reference"] = UpdateReferenceAction(sentinel_client)
        registry["disable_model"] = DisableModelAction(sentinel_client)

    if alert_manager:
        registry["notify"] = NotifyAction(alert_manager)

    if k8s_client:
        registry["scale_deployment"] = ScaleDeploymentAction(k8s_client)

    if deployment_client:
        registry["rollback_model"] = RollbackModelAction(deployment_client)

    # Webhook action doesn't need external dependencies
    registry["webhook"] = WebhookAction()

    # Runbook action uses the registry itself
    registry["runbook"] = RunbookAction(registry)

    return registry
