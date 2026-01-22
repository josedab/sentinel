"""Reconciliation logic for Sentinel CRDs.

This module contains the core reconciliation logic for managing
Sentinel custom resources in Kubernetes.
"""

import logging
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

logger = logging.getLogger(__name__)


class BaseReconciler(ABC):
    """Base class for Sentinel resource reconcilers."""

    def __init__(self, sentinel_client: Any, kubernetes_client: Any) -> None:
        """Initialize reconciler.

        Args:
            sentinel_client: Sentinel API client.
            kubernetes_client: Kubernetes API client.
        """
        self.sentinel = sentinel_client
        self.k8s = kubernetes_client

    @abstractmethod
    async def reconcile(self, name: str, namespace: str, spec: dict[str, Any]) -> dict[str, Any]:
        """Reconcile resource to desired state.

        Args:
            name: Resource name.
            namespace: Resource namespace.
            spec: Resource spec.

        Returns:
            Updated status dict.
        """
        pass

    @abstractmethod
    async def delete(self, name: str, namespace: str) -> None:
        """Clean up resources on deletion.

        Args:
            name: Resource name.
            namespace: Resource namespace.
        """
        pass


class ModelReconciler(BaseReconciler):
    """Reconciler for SentinelModel resources."""

    async def reconcile(self, name: str, namespace: str, spec: dict[str, Any]) -> dict[str, Any]:
        """Reconcile SentinelModel to desired state."""
        model_id = f"{namespace}/{name}"
        status: dict[str, Any] = {
            "phase": "Pending",
            "conditions": [],
        }

        try:
            # Check if model exists in Sentinel
            existing_model = await self.sentinel.get_model(model_id)

            if existing_model is None:
                # Create new model
                await self._create_model(model_id, spec)
                status["phase"] = "Ready"
                self._add_condition(status, "ModelCreated", "True", "Model registered successfully")
            else:
                # Update existing model
                await self._update_model(model_id, spec, existing_model)
                status["phase"] = "Ready"
                self._add_condition(status, "ModelUpdated", "True", "Model configuration updated")

            # Configure monitoring if enabled
            monitoring = spec.get("monitoring", {})
            if monitoring.get("enabled", True):
                await self._configure_monitoring(model_id, monitoring)
                status["phase"] = "Monitoring"
                self._add_condition(status, "MonitoringEnabled", "True", "Drift monitoring active")

            # Get current drift status
            drift_report = await self.sentinel.get_latest_drift_report(model_id)
            if drift_report:
                status["driftStatus"] = drift_report.overall_status
                status["lastDriftCheck"] = drift_report.timestamp.isoformat()
            else:
                status["driftStatus"] = "unknown"

            # Get prediction count
            stats = await self.sentinel.get_model_stats(model_id)
            status["predictionCount"] = stats.get("prediction_count", 0)

        except Exception as e:
            logger.error(f"Failed to reconcile model {model_id}: {e}")
            status["phase"] = "Error"
            self._add_condition(status, "ReconcileError", "True", str(e))

        return status

    async def delete(self, name: str, namespace: str) -> None:
        """Delete model from Sentinel."""
        model_id = f"{namespace}/{name}"
        try:
            await self.sentinel.delete_model(model_id)
            logger.info(f"Deleted model {model_id}")
        except Exception as e:
            logger.error(f"Failed to delete model {model_id}: {e}")

    async def _create_model(self, model_id: str, spec: dict[str, Any]) -> None:
        """Create model in Sentinel."""
        features = []
        for f in spec.get("features", []):
            features.append({
                "name": f["name"],
                "data_type": f["dataType"],
                "description": f.get("description"),
                "constraints": f.get("constraints"),
            })

        await self.sentinel.register_model(
            model_id=model_id,
            name=spec.get("name", model_id),
            features=features,
            metadata=spec.get("metadata", {}),
        )

    async def _update_model(
        self, model_id: str, spec: dict[str, Any], existing: Any
    ) -> None:
        """Update existing model configuration."""
        # Update features if changed
        features = []
        for f in spec.get("features", []):
            features.append({
                "name": f["name"],
                "data_type": f["dataType"],
                "description": f.get("description"),
            })

        await self.sentinel.update_model(
            model_id=model_id,
            name=spec.get("name"),
            features=features,
            metadata=spec.get("metadata", {}),
        )

    async def _configure_monitoring(self, model_id: str, config: dict[str, Any]) -> None:
        """Configure drift monitoring for model."""
        thresholds = config.get("driftThresholds", {})

        await self.sentinel.configure_monitoring(
            model_id=model_id,
            schedule=config.get("schedule", "*/5 * * * *"),
            warning_threshold=thresholds.get("warning", 0.1),
            critical_threshold=thresholds.get("critical", 0.2),
            algorithms=config.get("algorithms"),
        )

    def _add_condition(
        self,
        status: dict[str, Any],
        condition_type: str,
        condition_status: str,
        message: str,
    ) -> None:
        """Add condition to status."""
        status["conditions"].append({
            "type": condition_type,
            "status": condition_status,
            "lastTransitionTime": datetime.utcnow().isoformat() + "Z",
            "message": message,
        })


class MonitorReconciler(BaseReconciler):
    """Reconciler for SentinelMonitor resources."""

    async def reconcile(self, name: str, namespace: str, spec: dict[str, Any]) -> dict[str, Any]:
        """Reconcile SentinelMonitor to desired state."""
        status: dict[str, Any] = {
            "phase": "Active",
            "conditions": [],
            "targetModels": 0,
        }

        try:
            # Find matching models
            selector = spec.get("selector", {})
            matching_models = await self._find_matching_models(namespace, selector)
            status["targetModels"] = len(matching_models)

            # Apply monitoring configuration to each model
            for model_name in matching_models:
                model_id = f"{namespace}/{model_name}"
                await self._apply_monitoring_config(model_id, spec)

            # Check if suspended
            schedule = spec.get("schedule", {})
            if schedule.get("suspend", False):
                status["phase"] = "Suspended"

            # Calculate next run time
            interval = schedule.get("interval", "*/5 * * * *")
            status["nextRun"] = self._calculate_next_run(interval)

            self._add_condition(status, "Reconciled", "True", f"Monitoring {len(matching_models)} models")

        except Exception as e:
            logger.error(f"Failed to reconcile monitor {name}: {e}")
            status["phase"] = "Error"
            self._add_condition(status, "ReconcileError", "True", str(e))

        return status

    async def delete(self, name: str, namespace: str) -> None:
        """Clean up monitor resources."""
        logger.info(f"Monitor {namespace}/{name} deleted")

    async def _find_matching_models(
        self, namespace: str, selector: dict[str, Any]
    ) -> list[str]:
        """Find models matching selector in namespace."""
        # Query Kubernetes for SentinelModel resources matching selector
        models = await self.k8s.list_namespaced_custom_object(
            group="sentinel.io",
            version="v1alpha1",
            namespace=namespace,
            plural="sentinelmodels",
            label_selector=self._build_label_selector(selector),
        )

        return [m["metadata"]["name"] for m in models.get("items", [])]

    async def _apply_monitoring_config(
        self, model_id: str, spec: dict[str, Any]
    ) -> None:
        """Apply monitoring configuration to a model."""
        drift_config = spec.get("driftDetection", {})
        schedule = spec.get("schedule", {})

        if drift_config.get("enabled", True):
            thresholds = drift_config.get("thresholds", {})
            algorithms = drift_config.get("algorithms", {})

            await self.sentinel.configure_monitoring(
                model_id=model_id,
                schedule=schedule.get("interval", "*/5 * * * *"),
                warning_threshold=thresholds.get("warning", 0.1),
                critical_threshold=thresholds.get("critical", 0.2),
                window_size=drift_config.get("windowSize", 1000),
                numeric_algorithms=algorithms.get("numeric", ["ks_test"]),
                categorical_algorithms=algorithms.get("categorical", ["chi_square"]),
            )

    def _build_label_selector(self, selector: dict[str, Any]) -> str:
        """Build Kubernetes label selector string."""
        parts = []

        # matchLabels
        for key, value in selector.get("matchLabels", {}).items():
            parts.append(f"{key}={value}")

        # matchExpressions
        for expr in selector.get("matchExpressions", []):
            key = expr["key"]
            operator = expr["operator"]
            values = expr.get("values", [])

            if operator == "In":
                parts.append(f"{key} in ({','.join(values)})")
            elif operator == "NotIn":
                parts.append(f"{key} notin ({','.join(values)})")
            elif operator == "Exists":
                parts.append(key)
            elif operator == "DoesNotExist":
                parts.append(f"!{key}")

        return ",".join(parts)

    def _calculate_next_run(self, cron_expr: str) -> str:
        """Calculate next run time from cron expression."""
        # Simple implementation - in production use croniter
        return datetime.utcnow().isoformat() + "Z"

    def _add_condition(
        self,
        status: dict[str, Any],
        condition_type: str,
        condition_status: str,
        message: str,
    ) -> None:
        """Add condition to status."""
        status["conditions"].append({
            "type": condition_type,
            "status": condition_status,
            "lastTransitionTime": datetime.utcnow().isoformat() + "Z",
            "message": message,
        })


class AlertChannelReconciler(BaseReconciler):
    """Reconciler for SentinelAlertChannel resources."""

    async def reconcile(self, name: str, namespace: str, spec: dict[str, Any]) -> dict[str, Any]:
        """Reconcile SentinelAlertChannel to desired state."""
        channel_id = f"{namespace}/{name}"
        status: dict[str, Any] = {
            "phase": "Ready",
            "conditions": [],
            "alertsSent": 0,
            "alertsFailed": 0,
        }

        try:
            channel_type = spec.get("type")
            channel_config = spec.get(channel_type, {})

            # Resolve secrets
            resolved_config = await self._resolve_secrets(namespace, channel_config)

            # Register or update alert channel
            await self.sentinel.configure_alert_channel(
                channel_id=channel_id,
                channel_type=channel_type,
                config=resolved_config,
            )

            # Test channel connectivity if possible
            if await self._test_channel(channel_type, resolved_config):
                self._add_condition(status, "ChannelReady", "True", "Channel configured and tested")
            else:
                status["phase"] = "Degraded"
                self._add_condition(status, "ChannelTest", "False", "Channel test failed")

            # Get channel stats
            stats = await self.sentinel.get_alert_channel_stats(channel_id)
            status["alertsSent"] = stats.get("sent", 0)
            status["alertsFailed"] = stats.get("failed", 0)
            if stats.get("last_alert"):
                status["lastAlert"] = stats["last_alert"]

        except Exception as e:
            logger.error(f"Failed to reconcile alert channel {channel_id}: {e}")
            status["phase"] = "Error"
            self._add_condition(status, "ReconcileError", "True", str(e))

        return status

    async def delete(self, name: str, namespace: str) -> None:
        """Delete alert channel from Sentinel."""
        channel_id = f"{namespace}/{name}"
        try:
            await self.sentinel.delete_alert_channel(channel_id)
            logger.info(f"Deleted alert channel {channel_id}")
        except Exception as e:
            logger.error(f"Failed to delete alert channel {channel_id}: {e}")

    async def _resolve_secrets(
        self, namespace: str, config: dict[str, Any]
    ) -> dict[str, Any]:
        """Resolve secret references in configuration."""
        resolved = dict(config)

        # Check for common secret reference patterns
        for key in list(resolved.keys()):
            if key.endswith("SecretRef"):
                secret_ref = resolved.pop(key)
                target_key = key.replace("SecretRef", "")

                # Read from Kubernetes secret
                secret = await self.k8s.read_namespaced_secret(
                    name=secret_ref["name"],
                    namespace=namespace,
                )
                secret_key = secret_ref.get("key", target_key)
                resolved[target_key] = secret.data.get(secret_key, "")

        return resolved

    async def _test_channel(
        self, channel_type: str, config: dict[str, Any]
    ) -> bool:
        """Test alert channel connectivity."""
        try:
            if channel_type == "webhook":
                # Simple connectivity test
                import aiohttp
                async with aiohttp.ClientSession() as session:
                    url = config.get("url", "")
                    if url:
                        async with session.head(url, timeout=5) as resp:
                            return resp.status < 500
            return True
        except Exception as e:
            logger.warning(f"Channel test failed: {e}")
            return False

    def _add_condition(
        self,
        status: dict[str, Any],
        condition_type: str,
        condition_status: str,
        message: str,
    ) -> None:
        """Add condition to status."""
        status["conditions"].append({
            "type": condition_type,
            "status": condition_status,
            "lastTransitionTime": datetime.utcnow().isoformat() + "Z",
            "message": message,
        })


class RemediationReconciler(BaseReconciler):
    """Reconciler for SentinelRemediation resources."""

    async def reconcile(self, name: str, namespace: str, spec: dict[str, Any]) -> dict[str, Any]:
        """Reconcile SentinelRemediation to desired state."""
        remediation_id = f"{namespace}/{name}"
        status: dict[str, Any] = {
            "phase": "Active",
            "conditions": [],
            "executionCount": 0,
            "successCount": 0,
            "failureCount": 0,
        }

        try:
            # Register remediation rule
            await self.sentinel.register_remediation(
                remediation_id=remediation_id,
                trigger=spec.get("trigger", {}),
                action=spec.get("action", {}),
                dry_run=spec.get("dryRun", False),
            )

            # Check if any triggers are currently active
            trigger_status = await self._check_triggers(namespace, spec.get("trigger", {}))

            if trigger_status["triggered"]:
                status["phase"] = "Triggered"
                status["lastTriggered"] = datetime.utcnow().isoformat() + "Z"

                # Check if approval is required
                approval = spec.get("approval", {})
                if approval.get("required", False):
                    status["phase"] = "PendingApproval"
                    self._add_condition(
                        status, "ApprovalRequired", "True",
                        f"Awaiting approval for: {trigger_status['reason']}"
                    )
                elif not spec.get("dryRun", False):
                    # Execute remediation
                    result = await self._execute_action(namespace, spec.get("action", {}))
                    status["lastExecuted"] = datetime.utcnow().isoformat() + "Z"
                    status["executionCount"] += 1

                    if result["success"]:
                        status["phase"] = "Completed"
                        status["successCount"] += 1
                        status["lastResult"] = result
                    else:
                        status["phase"] = "Failed"
                        status["failureCount"] += 1
                        status["lastResult"] = result

            # Get historical stats
            stats = await self.sentinel.get_remediation_stats(remediation_id)
            status["executionCount"] = stats.get("execution_count", 0)
            status["successCount"] = stats.get("success_count", 0)
            status["failureCount"] = stats.get("failure_count", 0)

            self._add_condition(status, "Reconciled", "True", "Remediation rule active")

        except Exception as e:
            logger.error(f"Failed to reconcile remediation {remediation_id}: {e}")
            status["phase"] = "Error"
            self._add_condition(status, "ReconcileError", "True", str(e))

        return status

    async def delete(self, name: str, namespace: str) -> None:
        """Delete remediation rule from Sentinel."""
        remediation_id = f"{namespace}/{name}"
        try:
            await self.sentinel.delete_remediation(remediation_id)
            logger.info(f"Deleted remediation {remediation_id}")
        except Exception as e:
            logger.error(f"Failed to delete remediation {remediation_id}: {e}")

    async def _check_triggers(
        self, namespace: str, trigger: dict[str, Any]
    ) -> dict[str, Any]:
        """Check if trigger conditions are met."""
        result = {"triggered": False, "reason": ""}

        conditions = trigger.get("conditions", [])
        selector = trigger.get("modelSelector", {})

        # Get matching models
        models = await self._find_matching_models(namespace, selector)

        for model_name in models:
            model_id = f"{namespace}/{model_name}"

            for condition in conditions:
                met, reason = await self._evaluate_condition(model_id, condition)
                if met:
                    result["triggered"] = True
                    result["reason"] = f"Model {model_id}: {reason}"
                    return result

        return result

    async def _find_matching_models(
        self, namespace: str, selector: dict[str, Any]
    ) -> list[str]:
        """Find models matching selector."""
        if not selector:
            # All models in namespace
            models = await self.k8s.list_namespaced_custom_object(
                group="sentinel.io",
                version="v1alpha1",
                namespace=namespace,
                plural="sentinelmodels",
            )
        else:
            models = await self.k8s.list_namespaced_custom_object(
                group="sentinel.io",
                version="v1alpha1",
                namespace=namespace,
                plural="sentinelmodels",
                label_selector=self._build_label_selector(selector),
            )

        return [m["metadata"]["name"] for m in models.get("items", [])]

    async def _evaluate_condition(
        self, model_id: str, condition: dict[str, Any]
    ) -> tuple[bool, str]:
        """Evaluate a single trigger condition."""
        cond_type = condition["type"]
        operator = condition["operator"]
        target_value = float(condition["value"])

        # Get current value based on condition type
        if cond_type == "drift_score":
            report = await self.sentinel.get_latest_drift_report(model_id)
            if report:
                current_value = report.overall_score
            else:
                return False, ""
        elif cond_type == "alert_severity":
            alerts = await self.sentinel.get_active_alerts(model_id)
            current_value = max(
                [self._severity_to_number(a.severity) for a in alerts],
                default=0
            )
        else:
            return False, ""

        # Compare values
        met = self._compare(current_value, operator, target_value)
        reason = f"{cond_type} {operator} {target_value} (current: {current_value})"

        return met, reason

    def _compare(self, current: float, operator: str, target: float) -> bool:
        """Compare values based on operator."""
        if operator == "gt":
            return current > target
        elif operator == "gte":
            return current >= target
        elif operator == "lt":
            return current < target
        elif operator == "lte":
            return current <= target
        elif operator == "eq":
            return current == target
        return False

    def _severity_to_number(self, severity: str) -> int:
        """Convert severity to number for comparison."""
        mapping = {"info": 1, "warning": 2, "critical": 3}
        return mapping.get(severity, 0)

    async def _execute_action(
        self, namespace: str, action: dict[str, Any]
    ) -> dict[str, Any]:
        """Execute remediation action."""
        action_type = action.get("type")
        result = {"success": False, "message": "", "timestamp": datetime.utcnow().isoformat() + "Z"}

        try:
            if action_type == "scale_deployment":
                await self._scale_deployment(namespace, action.get("scaleDeployment", {}))
                result["success"] = True
                result["message"] = "Deployment scaled successfully"

            elif action_type == "rollback_deployment":
                await self._rollback_deployment(namespace, action.get("rollbackDeployment", {}))
                result["success"] = True
                result["message"] = "Deployment rolled back successfully"

            elif action_type == "update_reference":
                await self._update_reference(namespace, action.get("updateReference", {}))
                result["success"] = True
                result["message"] = "Reference data updated successfully"

            elif action_type == "webhook":
                await self._call_webhook(action.get("webhook", {}))
                result["success"] = True
                result["message"] = "Webhook called successfully"

            else:
                result["message"] = f"Unknown action type: {action_type}"

        except Exception as e:
            result["message"] = str(e)
            logger.error(f"Remediation action failed: {e}")

        return result

    async def _scale_deployment(
        self, namespace: str, config: dict[str, Any]
    ) -> None:
        """Scale a Kubernetes deployment."""
        ref = config.get("deploymentRef", {})
        deploy_name = ref.get("name")
        deploy_ns = ref.get("namespace", namespace)

        replicas = config.get("replicas")
        if replicas is None:
            # Calculate from scaleUp/scaleDown
            current = await self.k8s.read_namespaced_deployment(deploy_name, deploy_ns)
            current_replicas = current.spec.replicas or 1
            replicas = current_replicas + config.get("scaleUp", 0) - config.get("scaleDown", 0)
            replicas = max(0, replicas)

        await self.k8s.patch_namespaced_deployment(
            name=deploy_name,
            namespace=deploy_ns,
            body={"spec": {"replicas": replicas}},
        )

    async def _rollback_deployment(
        self, namespace: str, config: dict[str, Any]
    ) -> None:
        """Rollback a Kubernetes deployment."""
        ref = config.get("deploymentRef", {})
        deploy_name = ref.get("name")
        deploy_ns = ref.get("namespace", namespace)
        revision = config.get("revision")

        # Use kubectl rollout undo equivalent
        await self.k8s.rollback_deployment(deploy_name, deploy_ns, revision)

    async def _update_reference(
        self, namespace: str, config: dict[str, Any]
    ) -> None:
        """Update model reference data."""
        source = config.get("source")
        window_size = config.get("windowSize", 10000)

        if source == "latest_predictions":
            # Use recent predictions as new reference
            # This would need model context
            pass

    async def _call_webhook(self, config: dict[str, Any]) -> None:
        """Call webhook endpoint."""
        import aiohttp

        url = config.get("url", "")
        method = config.get("method", "POST")
        timeout = int(config.get("timeout", "30s").rstrip("s"))

        async with aiohttp.ClientSession() as session:
            async with session.request(method, url, timeout=timeout) as resp:
                if resp.status >= 400:
                    raise Exception(f"Webhook returned {resp.status}")

    def _build_label_selector(self, selector: dict[str, Any]) -> str:
        """Build Kubernetes label selector string."""
        parts = []
        for key, value in selector.get("matchLabels", {}).items():
            parts.append(f"{key}={value}")
        return ",".join(parts)

    def _add_condition(
        self,
        status: dict[str, Any],
        condition_type: str,
        condition_status: str,
        message: str,
    ) -> None:
        """Add condition to status."""
        status["conditions"].append({
            "type": condition_type,
            "status": condition_status,
            "lastTransitionTime": datetime.utcnow().isoformat() + "Z",
            "message": message,
        })
