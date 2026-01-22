"""Tests for remediation module."""

import asyncio
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from sentinel.remediation.triggers import (
    TriggerOperator,
    LogicalOperator,
    TriggerResult,
    Trigger,
    DriftTrigger,
    AlertTrigger,
    MetricTrigger,
    CompositeTrigger,
    ScheduleTrigger,
    create_trigger_from_config,
)
from sentinel.remediation.actions import (
    ActionHandler,
    UpdateReferenceAction,
    RollbackModelAction,
    ScaleDeploymentAction,
    NotifyAction,
    WebhookAction,
    RunbookAction,
    DisableModelAction,
    create_action_registry,
)
from sentinel.remediation.engine import (
    RemediationStatus,
    ApprovalStatus,
    RemediationAction,
    RemediationResult,
    RemediationRule,
    RemediationEngine,
)


# ============================================================================
# Trigger Tests
# ============================================================================


class TestTriggerOperator:
    """Tests for TriggerOperator enum."""

    def test_operator_values(self) -> None:
        """Test operator enum values."""
        assert TriggerOperator.GT.value == "gt"
        assert TriggerOperator.GTE.value == "gte"
        assert TriggerOperator.LT.value == "lt"
        assert TriggerOperator.LTE.value == "lte"
        assert TriggerOperator.EQ.value == "eq"
        assert TriggerOperator.NE.value == "ne"
        assert TriggerOperator.IN.value == "in"
        assert TriggerOperator.NOT_IN.value == "not_in"
        assert TriggerOperator.CONTAINS.value == "contains"
        assert TriggerOperator.MATCHES.value == "matches"


class TestTriggerResult:
    """Tests for TriggerResult dataclass."""

    def test_default_values(self) -> None:
        """Test default values."""
        result = TriggerResult(triggered=True)
        assert result.triggered is True
        assert result.reason == ""
        assert result.context == {}
        assert isinstance(result.evaluated_at, datetime)

    def test_custom_values(self) -> None:
        """Test custom values."""
        ctx = {"model_id": "test"}
        result = TriggerResult(
            triggered=False,
            reason="Test reason",
            context=ctx,
        )
        assert result.triggered is False
        assert result.reason == "Test reason"
        assert result.context == ctx


class TestDriftTrigger:
    """Tests for DriftTrigger."""

    @pytest.fixture
    def mock_storage(self) -> AsyncMock:
        """Create mock storage."""
        storage = AsyncMock()
        return storage

    @pytest.fixture
    def mock_drift_report(self) -> MagicMock:
        """Create mock drift report."""
        report = MagicMock()
        report.overall_score = 0.35
        report.overall_status = "warning"
        report.timestamp = datetime.utcnow()
        report.report_id = "report-123"
        report.feature_reports = []
        return report

    @pytest.mark.asyncio
    async def test_no_model_id(self, mock_storage: AsyncMock) -> None:
        """Test evaluation without model ID."""
        trigger = DriftTrigger(score_threshold=0.3)
        result = await trigger.evaluate(mock_storage, model_id=None)
        assert result.triggered is False
        assert "No model" in result.reason

    @pytest.mark.asyncio
    async def test_no_report(self, mock_storage: AsyncMock) -> None:
        """Test evaluation with no drift report."""
        mock_storage.get_latest_drift_report.return_value = None
        trigger = DriftTrigger(score_threshold=0.3)
        result = await trigger.evaluate(mock_storage, model_id="test-model")
        assert result.triggered is False
        assert "No drift report" in result.reason

    @pytest.mark.asyncio
    async def test_report_too_old(
        self,
        mock_storage: AsyncMock,
        mock_drift_report: MagicMock,
    ) -> None:
        """Test evaluation with old report."""
        mock_drift_report.timestamp = datetime.utcnow() - timedelta(hours=2)
        mock_storage.get_latest_drift_report.return_value = mock_drift_report

        trigger = DriftTrigger(score_threshold=0.3, within_minutes=60)
        result = await trigger.evaluate(mock_storage, model_id="test-model")
        assert result.triggered is False
        assert "older than" in result.reason

    @pytest.mark.asyncio
    async def test_status_not_matched(
        self,
        mock_storage: AsyncMock,
        mock_drift_report: MagicMock,
    ) -> None:
        """Test evaluation with status filter not matched."""
        mock_storage.get_latest_drift_report.return_value = mock_drift_report
        mock_drift_report.overall_status = "ok"

        trigger = DriftTrigger(status=["warning", "critical"])
        result = await trigger.evaluate(mock_storage, model_id="test-model")
        assert result.triggered is False
        assert "Status" in result.reason

    @pytest.mark.asyncio
    async def test_score_threshold_not_met(
        self,
        mock_storage: AsyncMock,
        mock_drift_report: MagicMock,
    ) -> None:
        """Test evaluation with score below threshold."""
        mock_drift_report.overall_score = 0.1
        mock_storage.get_latest_drift_report.return_value = mock_drift_report

        trigger = DriftTrigger(score_threshold=0.3)
        result = await trigger.evaluate(mock_storage, model_id="test-model")
        assert result.triggered is False
        assert "does not meet" in result.reason

    @pytest.mark.asyncio
    async def test_triggered_successfully(
        self,
        mock_storage: AsyncMock,
        mock_drift_report: MagicMock,
    ) -> None:
        """Test successful trigger."""
        mock_storage.get_latest_drift_report.return_value = mock_drift_report

        trigger = DriftTrigger(score_threshold=0.3, status=["warning"])
        result = await trigger.evaluate(mock_storage, model_id="test-model")
        assert result.triggered is True
        assert "model_id" in result.context
        assert result.context["drift_score"] == 0.35

    def test_compare_operators(self) -> None:
        """Test comparison operators."""
        trigger = DriftTrigger()

        assert trigger._compare(5, TriggerOperator.GT, 3) is True
        assert trigger._compare(5, TriggerOperator.GT, 5) is False
        assert trigger._compare(5, TriggerOperator.GTE, 5) is True
        assert trigger._compare(3, TriggerOperator.LT, 5) is True
        assert trigger._compare(5, TriggerOperator.LTE, 5) is True
        assert trigger._compare(5, TriggerOperator.EQ, 5) is True
        assert trigger._compare(5, TriggerOperator.NE, 3) is True
        assert trigger._compare("a", TriggerOperator.IN, ["a", "b"]) is True
        assert trigger._compare("c", TriggerOperator.NOT_IN, ["a", "b"]) is True
        assert trigger._compare("hello", TriggerOperator.CONTAINS, "ell") is True
        assert trigger._compare("test123", TriggerOperator.MATCHES, r"test\d+") is True


class TestAlertTrigger:
    """Tests for AlertTrigger."""

    @pytest.fixture
    def mock_storage(self) -> AsyncMock:
        """Create mock storage."""
        return AsyncMock()

    @pytest.fixture
    def mock_alerts(self) -> list[MagicMock]:
        """Create mock alerts."""
        alerts = []
        for i in range(5):
            alert = MagicMock()
            alert.severity = "critical"
            alert.timestamp = datetime.utcnow()
            alert.acknowledged = False
            alert.alert_id = f"alert-{i}"
            alert.metadata = {}
            alerts.append(alert)
        return alerts

    @pytest.mark.asyncio
    async def test_min_count_not_met(self, mock_storage: AsyncMock) -> None:
        """Test when min count not met."""
        mock_storage.get_active_alerts.return_value = []

        trigger = AlertTrigger(min_count=3)
        result = await trigger.evaluate(mock_storage)
        assert result.triggered is False
        assert "< min_count" in result.reason

    @pytest.mark.asyncio
    async def test_max_count_exceeded(
        self,
        mock_storage: AsyncMock,
        mock_alerts: list[MagicMock],
    ) -> None:
        """Test when max count exceeded."""
        mock_storage.get_active_alerts.return_value = mock_alerts

        trigger = AlertTrigger(min_count=1, max_count=2)
        result = await trigger.evaluate(mock_storage)
        assert result.triggered is False
        assert "> max_count" in result.reason

    @pytest.mark.asyncio
    async def test_severity_filter(
        self,
        mock_storage: AsyncMock,
        mock_alerts: list[MagicMock],
    ) -> None:
        """Test severity filtering."""
        mock_alerts[0].severity = "warning"
        mock_storage.get_active_alerts.return_value = mock_alerts

        trigger = AlertTrigger(severity=["critical"], min_count=5)
        result = await trigger.evaluate(mock_storage)
        assert result.triggered is False

    @pytest.mark.asyncio
    async def test_triggered_successfully(
        self,
        mock_storage: AsyncMock,
        mock_alerts: list[MagicMock],
    ) -> None:
        """Test successful trigger."""
        mock_storage.get_active_alerts.return_value = mock_alerts

        trigger = AlertTrigger(severity=["critical"], min_count=3)
        result = await trigger.evaluate(mock_storage)
        assert result.triggered is True
        assert result.context["alert_count"] == 5


class TestMetricTrigger:
    """Tests for MetricTrigger."""

    @pytest.fixture
    def mock_storage(self) -> AsyncMock:
        """Create mock storage."""
        return AsyncMock()

    @pytest.mark.asyncio
    async def test_no_metric_name(self, mock_storage: AsyncMock) -> None:
        """Test without metric name."""
        trigger = MetricTrigger()
        result = await trigger.evaluate(mock_storage)
        assert result.triggered is False
        assert "No metric" in result.reason

    @pytest.mark.asyncio
    async def test_metric_not_found(self, mock_storage: AsyncMock) -> None:
        """Test with metric not found."""
        mock_storage.get_model_metrics.return_value = {}

        trigger = MetricTrigger(metric_name="latency", threshold=100)
        result = await trigger.evaluate(mock_storage, model_id="test")
        assert result.triggered is False
        assert "not found" in result.reason

    @pytest.mark.asyncio
    async def test_threshold_not_met(self, mock_storage: AsyncMock) -> None:
        """Test threshold not met."""
        mock_storage.get_model_metrics.return_value = {"latency": 50}

        trigger = MetricTrigger(
            metric_name="latency",
            threshold=100,
            operator=TriggerOperator.GT,
        )
        result = await trigger.evaluate(mock_storage, model_id="test")
        assert result.triggered is False

    @pytest.mark.asyncio
    async def test_triggered_successfully(self, mock_storage: AsyncMock) -> None:
        """Test successful trigger."""
        mock_storage.get_model_metrics.return_value = {"latency": 150}

        trigger = MetricTrigger(
            metric_name="latency",
            threshold=100,
            operator=TriggerOperator.GT,
        )
        result = await trigger.evaluate(mock_storage, model_id="test")
        assert result.triggered is True
        assert result.context["metric_value"] == 150

    def test_aggregation(self) -> None:
        """Test aggregation methods."""
        trigger = MetricTrigger()

        assert trigger._aggregate([1, 2, 3, 4, 5], "avg") == 3.0
        assert trigger._aggregate([1, 2, 3, 4, 5], "min") == 1
        assert trigger._aggregate([1, 2, 3, 4, 5], "max") == 5
        assert trigger._aggregate([1, 2, 3, 4, 5], "sum") == 15
        assert trigger._aggregate([1, 2, 3, 4, 5], "latest") == 5
        assert trigger._aggregate([], "avg") is None


class TestCompositeTrigger:
    """Tests for CompositeTrigger."""

    @pytest.fixture
    def mock_storage(self) -> AsyncMock:
        """Create mock storage."""
        return AsyncMock()

    @pytest.mark.asyncio
    async def test_empty_triggers(self, mock_storage: AsyncMock) -> None:
        """Test with no triggers."""
        trigger = CompositeTrigger()
        result = await trigger.evaluate(mock_storage)
        assert result.triggered is False
        assert "No triggers" in result.reason

    @pytest.mark.asyncio
    async def test_and_operator(self, mock_storage: AsyncMock) -> None:
        """Test AND operator."""
        # Create mock triggers
        trigger1 = AsyncMock(spec=Trigger)
        trigger1.evaluate.return_value = TriggerResult(triggered=True, reason="T1")
        trigger2 = AsyncMock(spec=Trigger)
        trigger2.evaluate.return_value = TriggerResult(triggered=True, reason="T2")

        composite = CompositeTrigger(
            operator=LogicalOperator.AND,
            triggers=[trigger1, trigger2],
        )
        result = await composite.evaluate(mock_storage)
        assert result.triggered is True

        # One false should make it false
        trigger2.evaluate.return_value = TriggerResult(triggered=False, reason="T2")
        result = await composite.evaluate(mock_storage)
        assert result.triggered is False

    @pytest.mark.asyncio
    async def test_or_operator(self, mock_storage: AsyncMock) -> None:
        """Test OR operator."""
        trigger1 = AsyncMock(spec=Trigger)
        trigger1.evaluate.return_value = TriggerResult(triggered=False, reason="T1")
        trigger2 = AsyncMock(spec=Trigger)
        trigger2.evaluate.return_value = TriggerResult(triggered=True, reason="T2")

        composite = CompositeTrigger(
            operator=LogicalOperator.OR,
            triggers=[trigger1, trigger2],
        )
        result = await composite.evaluate(mock_storage)
        assert result.triggered is True

    @pytest.mark.asyncio
    async def test_not_operator(self, mock_storage: AsyncMock) -> None:
        """Test NOT operator."""
        trigger1 = AsyncMock(spec=Trigger)
        trigger1.evaluate.return_value = TriggerResult(triggered=False, reason="T1")

        composite = CompositeTrigger(
            operator=LogicalOperator.NOT,
            triggers=[trigger1],
        )
        result = await composite.evaluate(mock_storage)
        assert result.triggered is True


class TestScheduleTrigger:
    """Tests for ScheduleTrigger."""

    @pytest.fixture
    def mock_storage(self) -> AsyncMock:
        """Create mock storage."""
        return AsyncMock()

    @pytest.mark.asyncio
    async def test_no_cron_expression(self, mock_storage: AsyncMock) -> None:
        """Test without cron expression."""
        trigger = ScheduleTrigger()
        result = await trigger.evaluate(mock_storage)
        assert result.triggered is False
        assert "No cron" in result.reason


class TestCreateTriggerFromConfig:
    """Tests for create_trigger_from_config."""

    def test_drift_trigger(self) -> None:
        """Test creating drift trigger."""
        config = {
            "type": "drift",
            "score_threshold": 0.3,
            "status": ["warning"],
        }
        trigger = create_trigger_from_config(config)
        assert isinstance(trigger, DriftTrigger)
        assert trigger.score_threshold == 0.3

    def test_alert_trigger(self) -> None:
        """Test creating alert trigger."""
        config = {
            "type": "alert",
            "severity": ["critical"],
            "min_count": 5,
        }
        trigger = create_trigger_from_config(config)
        assert isinstance(trigger, AlertTrigger)
        assert trigger.min_count == 5

    def test_metric_trigger(self) -> None:
        """Test creating metric trigger."""
        config = {
            "type": "metric",
            "metric_name": "latency",
            "threshold": 100,
        }
        trigger = create_trigger_from_config(config)
        assert isinstance(trigger, MetricTrigger)
        assert trigger.metric_name == "latency"

    def test_composite_trigger(self) -> None:
        """Test creating composite trigger."""
        config = {
            "type": "composite",
            "operator": "and",
            "triggers": [
                {"type": "drift", "score_threshold": 0.3},
                {"type": "alert", "min_count": 1},
            ],
        }
        trigger = create_trigger_from_config(config)
        assert isinstance(trigger, CompositeTrigger)
        assert len(trigger.triggers) == 2

    def test_schedule_trigger(self) -> None:
        """Test creating schedule trigger."""
        config = {
            "type": "schedule",
            "cron_expression": "0 * * * *",
        }
        trigger = create_trigger_from_config(config)
        assert isinstance(trigger, ScheduleTrigger)
        assert trigger.cron_expression == "0 * * * *"

    def test_unknown_type(self) -> None:
        """Test unknown trigger type."""
        config = {"type": "unknown"}
        with pytest.raises(ValueError, match="Unknown trigger type"):
            create_trigger_from_config(config)


# ============================================================================
# Action Tests
# ============================================================================


class TestActionHandler:
    """Tests for ActionHandler base class."""

    def test_abstract_methods(self) -> None:
        """Test that abstract methods are defined."""
        assert hasattr(ActionHandler, "action_type")
        assert hasattr(ActionHandler, "execute")


class TestUpdateReferenceAction:
    """Tests for UpdateReferenceAction."""

    @pytest.fixture
    def mock_client(self) -> AsyncMock:
        """Create mock client."""
        return AsyncMock()

    def test_action_type(self, mock_client: AsyncMock) -> None:
        """Test action type."""
        action = UpdateReferenceAction(mock_client)
        assert action.action_type == "update_reference"

    @pytest.mark.asyncio
    async def test_no_model_id(self, mock_client: AsyncMock) -> None:
        """Test without model ID."""
        action = UpdateReferenceAction(mock_client)
        with pytest.raises(ValueError, match="model_id required"):
            await action.execute({}, {})

    @pytest.mark.asyncio
    async def test_successful_update(self, mock_client: AsyncMock) -> None:
        """Test successful reference update."""
        predictions = [MagicMock(features={"f1": 1}) for _ in range(200)]
        mock_client.get_predictions.return_value = predictions

        action = UpdateReferenceAction(mock_client)
        result = await action.execute(
            {"window_size": 1000},
            {"model_id": "test-model"},
        )
        assert result["samples_used"] == 200
        assert result["model_id"] == "test-model"

    @pytest.mark.asyncio
    async def test_insufficient_predictions(self, mock_client: AsyncMock) -> None:
        """Test with insufficient predictions."""
        mock_client.get_predictions.return_value = [MagicMock() for _ in range(50)]

        action = UpdateReferenceAction(mock_client)
        with pytest.raises(ValueError, match="Insufficient predictions"):
            await action.execute(
                {"min_samples": 100},
                {"model_id": "test-model"},
            )

    @pytest.mark.asyncio
    async def test_validate_config(self, mock_client: AsyncMock) -> None:
        """Test config validation."""
        action = UpdateReferenceAction(mock_client)

        errors = await action.validate_config({"source": "storage"})
        assert "storage_path required" in errors[0]

        errors = await action.validate_config({"window_size": 50})
        assert "window_size must be at least 100" in errors[0]


class TestWebhookAction:
    """Tests for WebhookAction."""

    def test_action_type(self) -> None:
        """Test action type."""
        action = WebhookAction()
        assert action.action_type == "webhook"

    @pytest.mark.asyncio
    async def test_no_url(self) -> None:
        """Test without URL."""
        action = WebhookAction()
        with pytest.raises(ValueError, match="url required"):
            await action.execute({}, {})

    @pytest.mark.asyncio
    async def test_render_template(self) -> None:
        """Test template rendering."""
        action = WebhookAction()
        template = "Model {model_id} has drift score {score}"
        context = {"model_id": "test", "score": 0.5}
        result = action._render_template(template, context)
        assert result == "Model test has drift score 0.5"


class TestRunbookAction:
    """Tests for RunbookAction."""

    def test_action_type(self) -> None:
        """Test action type."""
        action = RunbookAction({})
        assert action.action_type == "runbook"

    @pytest.mark.asyncio
    async def test_execute_steps(self) -> None:
        """Test executing runbook steps."""
        # Create mock handler
        mock_handler = AsyncMock()
        mock_handler.execute.return_value = {"result": "success"}

        registry = {"notify": mock_handler}
        action = RunbookAction(registry)

        config = {
            "steps": [
                {"name": "Step 1", "action": "notify", "config": {}},
                {"name": "Step 2", "action": "notify", "config": {}},
            ],
        }
        result = await action.execute(config, {})
        assert result["steps_executed"] == 2
        assert result["steps_succeeded"] == 2

    @pytest.mark.asyncio
    async def test_unknown_action(self) -> None:
        """Test with unknown action."""
        action = RunbookAction({})

        config = {
            "steps": [{"name": "Step 1", "action": "unknown", "config": {}}],
        }
        result = await action.execute(config, {})
        assert result["steps_failed"] == 1

    @pytest.mark.asyncio
    async def test_stop_on_failure(self) -> None:
        """Test stopping on failure."""
        mock_handler = AsyncMock()
        mock_handler.execute.side_effect = Exception("Error")

        registry = {"notify": mock_handler}
        action = RunbookAction(registry)

        config = {
            "stop_on_failure": True,
            "steps": [
                {"name": "Step 1", "action": "notify", "config": {}},
                {"name": "Step 2", "action": "notify", "config": {}},
            ],
        }
        result = await action.execute(config, {})
        assert result["steps_executed"] == 1


class TestCreateActionRegistry:
    """Tests for create_action_registry."""

    def test_with_all_clients(self) -> None:
        """Test with all clients provided."""
        registry = create_action_registry(
            sentinel_client=MagicMock(),
            alert_manager=MagicMock(),
            k8s_client=MagicMock(),
            deployment_client=MagicMock(),
        )

        assert "update_reference" in registry
        assert "disable_model" in registry
        assert "notify" in registry
        assert "scale_deployment" in registry
        assert "rollback_model" in registry
        assert "webhook" in registry
        assert "runbook" in registry

    def test_minimal_registry(self) -> None:
        """Test with no clients."""
        registry = create_action_registry()
        assert "webhook" in registry
        assert "runbook" in registry
        assert "update_reference" not in registry


# ============================================================================
# Engine Tests
# ============================================================================


class TestRemediationStatus:
    """Tests for RemediationStatus enum."""

    def test_status_values(self) -> None:
        """Test status values."""
        assert RemediationStatus.PENDING.value == "pending"
        assert RemediationStatus.APPROVED.value == "approved"
        assert RemediationStatus.EXECUTING.value == "executing"
        assert RemediationStatus.SUCCESS.value == "success"
        assert RemediationStatus.FAILED.value == "failed"
        assert RemediationStatus.CANCELLED.value == "cancelled"
        assert RemediationStatus.SKIPPED.value == "skipped"


class TestRemediationResult:
    """Tests for RemediationResult dataclass."""

    def test_to_dict(self) -> None:
        """Test conversion to dict."""
        result = RemediationResult(
            execution_id="exec-123",
            rule_id="rule-456",
            status=RemediationStatus.SUCCESS,
            started_at=datetime(2024, 1, 1, 12, 0, 0),
            completed_at=datetime(2024, 1, 1, 12, 1, 0),
        )
        d = result.to_dict()
        assert d["execution_id"] == "exec-123"
        assert d["status"] == "success"
        assert d["started_at"] == "2024-01-01T12:00:00"


class TestRemediationRule:
    """Tests for RemediationRule dataclass."""

    def test_default_values(self) -> None:
        """Test default values."""
        rule = RemediationRule(
            rule_id="test-rule",
            name="Test Rule",
        )
        assert rule.enabled is True
        assert rule.dry_run is False
        assert rule.cooldown_seconds == 900
        assert rule.max_executions_per_hour == 4


class TestRemediationEngine:
    """Tests for RemediationEngine."""

    @pytest.fixture
    def mock_storage(self) -> AsyncMock:
        """Create mock storage."""
        storage = AsyncMock()
        storage.list_models.return_value = []
        return storage

    @pytest.fixture
    def mock_action_registry(self) -> dict[str, AsyncMock]:
        """Create mock action registry."""
        mock_handler = AsyncMock()
        mock_handler.execute.return_value = {"success": True}
        return {"update_reference": mock_handler, "notify": mock_handler}

    @pytest.fixture
    def engine(
        self,
        mock_storage: AsyncMock,
        mock_action_registry: dict[str, AsyncMock],
    ) -> RemediationEngine:
        """Create engine instance."""
        return RemediationEngine(
            storage=mock_storage,
            action_registry=mock_action_registry,
        )

    @pytest.fixture
    def sample_rule(self) -> RemediationRule:
        """Create sample rule."""
        return RemediationRule(
            rule_id="test-rule",
            name="Test Rule",
            trigger_type="drift",
            trigger_config={"threshold": 0.3},
            actions=[
                RemediationAction(
                    action_type="update_reference",
                    name="Update Reference",
                    config={},
                )
            ],
        )

    @pytest.mark.asyncio
    async def test_register_rule(
        self,
        engine: RemediationEngine,
        sample_rule: RemediationRule,
    ) -> None:
        """Test registering a rule."""
        await engine.register_rule(sample_rule)
        assert "test-rule" in engine._rules

    @pytest.mark.asyncio
    async def test_unregister_rule(
        self,
        engine: RemediationEngine,
        sample_rule: RemediationRule,
    ) -> None:
        """Test unregistering a rule."""
        await engine.register_rule(sample_rule)
        await engine.unregister_rule("test-rule")
        assert "test-rule" not in engine._rules

    @pytest.mark.asyncio
    async def test_trigger_unknown_rule(self, engine: RemediationEngine) -> None:
        """Test triggering unknown rule."""
        with pytest.raises(ValueError, match="Unknown rule"):
            await engine.trigger_rule("unknown-rule")

    @pytest.mark.asyncio
    async def test_trigger_disabled_rule(
        self,
        engine: RemediationEngine,
        sample_rule: RemediationRule,
    ) -> None:
        """Test triggering disabled rule."""
        sample_rule.enabled = False
        await engine.register_rule(sample_rule)
        result = await engine.trigger_rule("test-rule")
        assert result is None

    @pytest.mark.asyncio
    async def test_trigger_with_approval(
        self,
        engine: RemediationEngine,
        sample_rule: RemediationRule,
    ) -> None:
        """Test triggering rule requiring approval."""
        sample_rule.require_approval = True
        await engine.register_rule(sample_rule)

        result = await engine.trigger_rule("test-rule", {"model_id": "test"})
        assert result is not None
        assert result.status == RemediationStatus.PENDING
        assert result.execution_id in engine._pending_approvals

    @pytest.mark.asyncio
    async def test_approve_execution(
        self,
        engine: RemediationEngine,
        sample_rule: RemediationRule,
    ) -> None:
        """Test approving execution."""
        sample_rule.require_approval = True
        await engine.register_rule(sample_rule)

        result = await engine.trigger_rule("test-rule", {"model_id": "test"})
        execution_id = result.execution_id

        approved_result = await engine.approve_execution(execution_id, "admin")
        assert approved_result.status in [RemediationStatus.SUCCESS, RemediationStatus.FAILED]

    @pytest.mark.asyncio
    async def test_reject_execution(
        self,
        engine: RemediationEngine,
        sample_rule: RemediationRule,
    ) -> None:
        """Test rejecting execution."""
        sample_rule.require_approval = True
        await engine.register_rule(sample_rule)

        result = await engine.trigger_rule("test-rule", {"model_id": "test"})
        execution_id = result.execution_id

        rejected_result = await engine.reject_execution(
            execution_id, "admin", "Not needed"
        )
        assert rejected_result.status == RemediationStatus.CANCELLED
        assert "admin" in rejected_result.error

    @pytest.mark.asyncio
    async def test_cooldown_check(
        self,
        engine: RemediationEngine,
        sample_rule: RemediationRule,
    ) -> None:
        """Test cooldown check."""
        sample_rule.cooldown_seconds = 3600
        await engine.register_rule(sample_rule)

        # First execution should work
        result1 = await engine.trigger_rule("test-rule", {"model_id": "test"})
        assert result1 is not None

        # Second execution should be blocked by cooldown
        result2 = await engine.trigger_rule("test-rule", {"model_id": "test"})
        assert result2 is None

        # Force should bypass cooldown
        result3 = await engine.trigger_rule("test-rule", {"model_id": "test"}, force=True)
        assert result3 is not None

    @pytest.mark.asyncio
    async def test_rate_limit_check(
        self,
        engine: RemediationEngine,
        sample_rule: RemediationRule,
    ) -> None:
        """Test rate limit check."""
        sample_rule.max_executions_per_hour = 2
        sample_rule.cooldown_seconds = 0
        await engine.register_rule(sample_rule)

        # First two should work
        await engine.trigger_rule("test-rule", {"model_id": "test"}, force=True)
        await engine.trigger_rule("test-rule", {"model_id": "test"}, force=True)

        # Third should be blocked
        result = await engine.trigger_rule("test-rule", {"model_id": "test"})
        assert result is None

    def test_compare_operators(self, engine: RemediationEngine) -> None:
        """Test comparison operators."""
        assert engine._compare(5, "gt", 3) is True
        assert engine._compare(5, "gte", 5) is True
        assert engine._compare(3, "lt", 5) is True
        assert engine._compare(5, "lte", 5) is True
        assert engine._compare(5, "eq", 5) is True
        assert engine._compare(5, "ne", 3) is True
        assert engine._compare(5, "unknown", 3) is False

    @pytest.mark.asyncio
    async def test_dry_run(
        self,
        engine: RemediationEngine,
        sample_rule: RemediationRule,
    ) -> None:
        """Test dry run mode."""
        sample_rule.dry_run = True
        await engine.register_rule(sample_rule)

        result = await engine.trigger_rule("test-rule", {"model_id": "test"})
        assert result is not None
        assert result.action_results[0].get("dry_run") is True
