"""Tests for multitenancy module."""

from datetime import datetime, timedelta
from unittest.mock import AsyncMock, MagicMock

import pytest

from sentinel.multitenancy.tenant import (
    Tenant,
    TenantStatus,
    TenantTier,
    TenantSettings,
    TenantManager,
)
from sentinel.multitenancy.rbac import (
    Permission,
    Role,
    User,
    RBACManager,
    AccessDeniedError,
)
from sentinel.multitenancy.quotas import (
    ResourceType,
    ResourceQuota,
    QuotaManager,
    QuotaExceededError,
    QuotaUsageRecord,
)
from sentinel.multitenancy.metering import (
    UsageMetric,
    UsageRecord,
    AggregatedUsage,
    AggregationPeriod,
    UsageSummary,
    MeteringService,
)


# ============================================================================
# Tenant Tests
# ============================================================================


class TestTenantStatus:
    """Tests for TenantStatus enum."""

    def test_values(self) -> None:
        """Test enum values."""
        assert TenantStatus.ACTIVE.value == "active"
        assert TenantStatus.SUSPENDED.value == "suspended"
        assert TenantStatus.TRIAL.value == "trial"
        assert TenantStatus.PENDING.value == "pending"
        assert TenantStatus.DELETED.value == "deleted"


class TestTenantTier:
    """Tests for TenantTier enum."""

    def test_values(self) -> None:
        """Test enum values."""
        assert TenantTier.FREE.value == "free"
        assert TenantTier.STARTER.value == "starter"
        assert TenantTier.PROFESSIONAL.value == "professional"
        assert TenantTier.ENTERPRISE.value == "enterprise"


class TestTenantSettings:
    """Tests for TenantSettings dataclass."""

    def test_default_settings(self) -> None:
        """Test default settings."""
        settings = TenantSettings()

        assert settings.max_models == 5
        assert settings.max_predictions_per_day == 10000
        assert settings.retention_days == 30

    def test_for_tier_free(self) -> None:
        """Test settings for free tier."""
        settings = TenantSettings.for_tier(TenantTier.FREE)

        assert settings.max_models == 2
        assert settings.max_predictions_per_day == 1000
        assert settings.retention_days == 7

    def test_for_tier_enterprise(self) -> None:
        """Test settings for enterprise tier."""
        settings = TenantSettings.for_tier(TenantTier.ENTERPRISE)

        assert settings.max_models == 1000
        assert settings.max_predictions_per_day == 10000000
        assert "sso" in settings.features_enabled
        assert "audit_logs" in settings.features_enabled


class TestTenant:
    """Tests for Tenant dataclass."""

    def test_create(self) -> None:
        """Test tenant creation."""
        tenant = Tenant.create(
            name="Test Corp",
            tier=TenantTier.STARTER,
            contact_email="admin@test.com",
        )

        assert tenant.name == "Test Corp"
        assert tenant.tier == TenantTier.STARTER
        assert tenant.status == TenantStatus.ACTIVE
        assert tenant.contact_email == "admin@test.com"
        assert tenant.tenant_id is not None

    def test_to_dict(self) -> None:
        """Test conversion to dict."""
        tenant = Tenant.create(name="Test")
        d = tenant.to_dict()

        assert d["name"] == "Test"
        assert "tenant_id" in d
        assert "settings" in d


class TestTenantManager:
    """Tests for TenantManager."""

    @pytest.fixture
    def mock_storage(self) -> AsyncMock:
        """Create mock storage."""
        return AsyncMock()

    @pytest.fixture
    def manager(self, mock_storage: AsyncMock) -> TenantManager:
        """Create manager instance."""
        return TenantManager(mock_storage)

    @pytest.mark.asyncio
    async def test_create_tenant(
        self,
        manager: TenantManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test creating a tenant."""
        tenant = await manager.create_tenant(
            name="New Tenant",
            tier=TenantTier.PROFESSIONAL,
            contact_email="admin@new.com",
        )

        assert tenant.name == "New Tenant"
        assert tenant.tier == TenantTier.PROFESSIONAL
        mock_storage.save_tenant.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_tenant(
        self,
        manager: TenantManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test getting a tenant."""
        mock_tenant = Tenant.create(name="Test")
        mock_storage.get_tenant.return_value = mock_tenant

        tenant = await manager.get_tenant("tenant-123")

        assert tenant is not None
        assert tenant.name == "Test"

    @pytest.mark.asyncio
    async def test_get_tenant_cached(
        self,
        manager: TenantManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test tenant caching."""
        mock_tenant = Tenant.create(name="Test")
        mock_storage.get_tenant.return_value = mock_tenant

        # First call
        await manager.get_tenant("tenant-123")
        # Second call should use cache
        await manager.get_tenant("tenant-123")

        # Storage should only be called once
        assert mock_storage.get_tenant.call_count == 1

    @pytest.mark.asyncio
    async def test_update_tenant(
        self,
        manager: TenantManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test updating a tenant."""
        mock_tenant = Tenant.create(name="Test")
        mock_storage.get_tenant.return_value = mock_tenant

        updated = await manager.update_tenant(
            "tenant-123",
            {"name": "Updated Name"},
        )

        assert updated is not None
        assert updated.name == "Updated Name"

    @pytest.mark.asyncio
    async def test_upgrade_tier(
        self,
        manager: TenantManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test tier upgrade."""
        mock_tenant = Tenant.create(name="Test", tier=TenantTier.FREE)
        mock_storage.get_tenant.return_value = mock_tenant

        upgraded = await manager.upgrade_tier(
            "tenant-123",
            TenantTier.PROFESSIONAL,
        )

        assert upgraded is not None
        assert upgraded.tier == TenantTier.PROFESSIONAL

    @pytest.mark.asyncio
    async def test_suspend_tenant(
        self,
        manager: TenantManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test suspending a tenant."""
        mock_tenant = Tenant.create(name="Test")
        mock_storage.get_tenant.return_value = mock_tenant

        suspended = await manager.suspend_tenant(
            "tenant-123",
            reason="Payment failed",
        )

        assert suspended is not None
        assert suspended.status == TenantStatus.SUSPENDED
        assert suspended.metadata["suspension_reason"] == "Payment failed"

    @pytest.mark.asyncio
    async def test_reactivate_tenant(
        self,
        manager: TenantManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test reactivating a suspended tenant."""
        mock_tenant = Tenant.create(name="Test")
        mock_tenant.status = TenantStatus.SUSPENDED
        mock_storage.get_tenant.return_value = mock_tenant

        reactivated = await manager.reactivate_tenant("tenant-123")

        assert reactivated is not None
        assert reactivated.status == TenantStatus.ACTIVE

    @pytest.mark.asyncio
    async def test_is_active(
        self,
        manager: TenantManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test checking if tenant is active."""
        mock_tenant = Tenant.create(name="Test")
        mock_storage.get_tenant.return_value = mock_tenant

        is_active = await manager.is_active("tenant-123")

        assert is_active is True

    @pytest.mark.asyncio
    async def test_is_active_trial_expired(
        self,
        manager: TenantManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test that expired trial is not active."""
        mock_tenant = Tenant.create(name="Test")
        mock_tenant.status = TenantStatus.TRIAL
        mock_tenant.trial_ends_at = datetime.utcnow() - timedelta(days=1)
        mock_storage.get_tenant.return_value = mock_tenant

        is_active = await manager.is_active("tenant-123")

        assert is_active is False

    @pytest.mark.asyncio
    async def test_check_feature_enabled(
        self,
        manager: TenantManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test checking feature enablement."""
        mock_tenant = Tenant.create(name="Test")
        mock_tenant.settings.features_enabled = ["drift_detection", "alerts"]
        mock_storage.get_tenant.return_value = mock_tenant

        assert await manager.check_feature_enabled("tenant-123", "drift_detection") is True
        assert await manager.check_feature_enabled("tenant-123", "sso") is False


# ============================================================================
# RBAC Tests
# ============================================================================


class TestPermission:
    """Tests for Permission enum."""

    def test_model_permissions(self) -> None:
        """Test model permissions."""
        assert Permission.MODEL_CREATE.value == "model:create"
        assert Permission.MODEL_READ.value == "model:read"
        assert Permission.MODEL_UPDATE.value == "model:update"
        assert Permission.MODEL_DELETE.value == "model:delete"

    def test_admin_permission(self) -> None:
        """Test admin permission."""
        assert Permission.ADMIN.value == "admin:all"


class TestRole:
    """Tests for Role dataclass."""

    def test_viewer_role(self) -> None:
        """Test viewer role creation."""
        role = Role.viewer()

        assert role.name == "Viewer"
        assert role.is_system_role is True
        assert role.has_permission(Permission.MODEL_READ) is True
        assert role.has_permission(Permission.MODEL_CREATE) is False

    def test_admin_role(self) -> None:
        """Test admin role has all permissions."""
        role = Role.admin()

        assert role.has_permission(Permission.MODEL_CREATE) is True
        assert role.has_permission(Permission.USER_MANAGE) is True
        assert role.has_permission(Permission.ADMIN) is True

    def test_developer_role(self) -> None:
        """Test developer role."""
        role = Role.developer()

        assert role.has_permission(Permission.MODEL_CREATE) is True
        assert role.has_permission(Permission.DRIFT_CONFIG) is True
        assert role.has_permission(Permission.USER_MANAGE) is False

    def test_to_dict(self) -> None:
        """Test conversion to dict."""
        role = Role.viewer()
        d = role.to_dict()

        assert d["name"] == "Viewer"
        assert d["is_system_role"] is True
        assert "permissions" in d


class TestUser:
    """Tests for User dataclass."""

    def test_create(self) -> None:
        """Test user creation."""
        user = User.create(
            email="test@example.com",
            tenant_id="tenant-123",
            roles=["role-developer"],
        )

        assert user.email == "test@example.com"
        assert user.tenant_id == "tenant-123"
        assert "role-developer" in user.roles
        assert user.is_active is True

    def test_create_default_role(self) -> None:
        """Test default viewer role."""
        user = User.create(
            email="test@example.com",
            tenant_id="tenant-123",
        )

        assert "role-viewer" in user.roles

    def test_to_dict(self) -> None:
        """Test conversion to dict."""
        user = User.create(email="test@example.com", tenant_id="tenant-123")
        d = user.to_dict()

        assert d["email"] == "test@example.com"
        assert d["tenant_id"] == "tenant-123"


class TestAccessDeniedError:
    """Tests for AccessDeniedError."""

    def test_error_message(self) -> None:
        """Test error message."""
        error = AccessDeniedError(
            permission=Permission.MODEL_CREATE,
            user_id="user-123",
            resource="model-456",
        )

        assert "user-123" in str(error)
        assert "model:create" in str(error)
        assert "model-456" in str(error)


class TestRBACManager:
    """Tests for RBACManager."""

    @pytest.fixture
    def mock_storage(self) -> AsyncMock:
        """Create mock storage."""
        return AsyncMock()

    @pytest.fixture
    def manager(self, mock_storage: AsyncMock) -> RBACManager:
        """Create manager instance."""
        return RBACManager(mock_storage)

    @pytest.mark.asyncio
    async def test_check_permission_granted(
        self,
        manager: RBACManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test permission granted."""
        user = User.create(
            email="test@example.com",
            tenant_id="tenant-123",
            roles=["role-developer"],
        )
        mock_storage.get_user.return_value = user

        has_permission = await manager.check_permission(
            user.user_id,
            Permission.MODEL_CREATE,
        )

        assert has_permission is True

    @pytest.mark.asyncio
    async def test_check_permission_denied(
        self,
        manager: RBACManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test permission denied."""
        user = User.create(
            email="test@example.com",
            tenant_id="tenant-123",
            roles=["role-viewer"],
        )
        mock_storage.get_user.return_value = user

        has_permission = await manager.check_permission(
            user.user_id,
            Permission.MODEL_CREATE,
        )

        assert has_permission is False

    @pytest.mark.asyncio
    async def test_require_permission_raises(
        self,
        manager: RBACManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test require permission raises error."""
        user = User.create(
            email="test@example.com",
            tenant_id="tenant-123",
            roles=["role-viewer"],
        )
        mock_storage.get_user.return_value = user

        with pytest.raises(AccessDeniedError):
            await manager.require_permission(
                user.user_id,
                Permission.MODEL_CREATE,
            )

    @pytest.mark.asyncio
    async def test_create_user(
        self,
        manager: RBACManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test creating a user."""
        user = await manager.create_user(
            email="new@example.com",
            tenant_id="tenant-123",
            roles=["role-developer"],
        )

        assert user.email == "new@example.com"
        mock_storage.save_user.assert_called_once()

    @pytest.mark.asyncio
    async def test_update_user_roles(
        self,
        manager: RBACManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test updating user roles."""
        user = User.create(
            email="test@example.com",
            tenant_id="tenant-123",
            roles=["role-viewer"],
        )
        mock_storage.get_user.return_value = user

        updated = await manager.update_user_roles(
            user.user_id,
            ["role-developer", "role-admin"],
        )

        assert updated is not None
        assert "role-developer" in updated.roles
        assert "role-admin" in updated.roles

    @pytest.mark.asyncio
    async def test_deactivate_user(
        self,
        manager: RBACManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test deactivating a user."""
        user = User.create(
            email="test@example.com",
            tenant_id="tenant-123",
        )
        mock_storage.get_user.return_value = user

        deactivated = await manager.deactivate_user(user.user_id)

        assert deactivated is not None
        assert deactivated.is_active is False

    @pytest.mark.asyncio
    async def test_deactivated_user_has_no_permissions(
        self,
        manager: RBACManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test deactivated user has no permissions."""
        user = User.create(
            email="test@example.com",
            tenant_id="tenant-123",
            roles=["role-admin"],
        )
        user.is_active = False
        mock_storage.get_user.return_value = user

        has_permission = await manager.check_permission(
            user.user_id,
            Permission.ADMIN,
        )

        assert has_permission is False

    @pytest.mark.asyncio
    async def test_create_custom_role(
        self,
        manager: RBACManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test creating a custom role."""
        role = await manager.create_role(
            name="Data Scientist",
            permissions=[Permission.MODEL_CREATE, Permission.DRIFT_READ],
            tenant_id="tenant-123",
            description="Custom role for data scientists",
        )

        assert role.name == "Data Scientist"
        assert role.is_system_role is False
        mock_storage.save_role.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_user_permissions(
        self,
        manager: RBACManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test getting all user permissions."""
        user = User.create(
            email="test@example.com",
            tenant_id="tenant-123",
            roles=["role-viewer"],
        )
        mock_storage.get_user.return_value = user

        permissions = await manager.get_user_permissions(user.user_id)

        assert Permission.MODEL_READ in permissions
        assert Permission.MODEL_CREATE not in permissions

    @pytest.mark.asyncio
    async def test_admin_gets_all_permissions(
        self,
        manager: RBACManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test admin user gets all permissions."""
        user = User.create(
            email="admin@example.com",
            tenant_id="tenant-123",
            roles=["role-admin"],
        )
        mock_storage.get_user.return_value = user

        permissions = await manager.get_user_permissions(user.user_id)

        assert permissions == set(Permission)


# ============================================================================
# Quota Tests
# ============================================================================


class TestResourceType:
    """Tests for ResourceType enum."""

    def test_values(self) -> None:
        """Test enum values."""
        assert ResourceType.MODELS.value == "models"
        assert ResourceType.PREDICTIONS_PER_DAY.value == "predictions_per_day"
        assert ResourceType.API_CALLS_PER_HOUR.value == "api_calls_per_hour"


class TestResourceQuota:
    """Tests for ResourceQuota dataclass."""

    def test_creation(self) -> None:
        """Test quota creation."""
        quota = ResourceQuota(
            resource_type=ResourceType.MODELS,
            limit=10,
            current_usage=5,
        )

        assert quota.remaining == 5
        assert quota.usage_percent == 50.0
        assert quota.is_exceeded is False

    def test_is_exceeded(self) -> None:
        """Test exceeded check."""
        quota = ResourceQuota(
            resource_type=ResourceType.MODELS,
            limit=10,
            current_usage=10,
        )

        assert quota.is_exceeded is True

    def test_needs_reset(self) -> None:
        """Test reset check."""
        quota = ResourceQuota(
            resource_type=ResourceType.PREDICTIONS_PER_DAY,
            limit=1000,
            reset_period=timedelta(hours=1),
            last_reset=datetime.utcnow() - timedelta(hours=2),
        )

        assert quota.needs_reset() is True

    def test_reset(self) -> None:
        """Test quota reset."""
        quota = ResourceQuota(
            resource_type=ResourceType.MODELS,
            limit=10,
            current_usage=5,
        )

        quota.reset()

        assert quota.current_usage == 0

    def test_to_dict(self) -> None:
        """Test conversion to dict."""
        quota = ResourceQuota(
            resource_type=ResourceType.MODELS,
            limit=10,
            current_usage=5,
        )

        d = quota.to_dict()

        assert d["resource_type"] == "models"
        assert d["limit"] == 10
        assert d["remaining"] == 5


class TestQuotaExceededError:
    """Tests for QuotaExceededError."""

    def test_error_message(self) -> None:
        """Test error message."""
        error = QuotaExceededError(
            resource_type=ResourceType.MODELS,
            tenant_id="tenant-123",
            current=10,
            limit=10,
        )

        assert "models" in str(error)
        assert "10/10" in str(error)
        assert "tenant-123" in str(error)


class TestQuotaManager:
    """Tests for QuotaManager."""

    @pytest.fixture
    def mock_storage(self) -> AsyncMock:
        """Create mock storage."""
        return AsyncMock()

    @pytest.fixture
    def manager(self, mock_storage: AsyncMock) -> QuotaManager:
        """Create manager instance."""
        return QuotaManager(mock_storage)

    @pytest.mark.asyncio
    async def test_initialize_quotas(
        self,
        manager: QuotaManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test initializing quotas."""
        limits = {
            ResourceType.MODELS: 10,
            ResourceType.PREDICTIONS_PER_DAY: 1000,
        }

        quotas = await manager.initialize_quotas("tenant-123", limits)

        assert ResourceType.MODELS in quotas
        assert quotas[ResourceType.MODELS].limit == 10

    @pytest.mark.asyncio
    async def test_check_quota_available(
        self,
        manager: QuotaManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test checking available quota."""
        quota = ResourceQuota(
            resource_type=ResourceType.MODELS,
            limit=10,
            current_usage=5,
        )
        mock_storage.get_quota.return_value = quota

        available = await manager.check_quota("tenant-123", ResourceType.MODELS)

        assert available is True

    @pytest.mark.asyncio
    async def test_check_quota_exceeded(
        self,
        manager: QuotaManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test checking exceeded quota."""
        quota = ResourceQuota(
            resource_type=ResourceType.MODELS,
            limit=10,
            current_usage=10,
        )
        mock_storage.get_quota.return_value = quota

        available = await manager.check_quota("tenant-123", ResourceType.MODELS)

        assert available is False

    @pytest.mark.asyncio
    async def test_require_quota_raises(
        self,
        manager: QuotaManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test require quota raises error."""
        quota = ResourceQuota(
            resource_type=ResourceType.MODELS,
            limit=10,
            current_usage=10,
        )
        mock_storage.get_quota.return_value = quota

        with pytest.raises(QuotaExceededError):
            await manager.require_quota("tenant-123", ResourceType.MODELS)

    @pytest.mark.asyncio
    async def test_increment_usage(
        self,
        manager: QuotaManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test incrementing usage."""
        quota = ResourceQuota(
            resource_type=ResourceType.MODELS,
            limit=10,
            current_usage=5,
        )
        mock_storage.get_quota.return_value = quota

        updated = await manager.increment_usage("tenant-123", ResourceType.MODELS)

        assert updated is not None
        assert updated.current_usage == 6

    @pytest.mark.asyncio
    async def test_decrement_usage(
        self,
        manager: QuotaManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test decrementing usage."""
        quota = ResourceQuota(
            resource_type=ResourceType.MODELS,
            limit=10,
            current_usage=5,
        )
        mock_storage.get_quota.return_value = quota

        updated = await manager.decrement_usage("tenant-123", ResourceType.MODELS)

        assert updated is not None
        assert updated.current_usage == 4

    @pytest.mark.asyncio
    async def test_decrement_usage_not_below_zero(
        self,
        manager: QuotaManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test decrement doesn't go below zero."""
        quota = ResourceQuota(
            resource_type=ResourceType.MODELS,
            limit=10,
            current_usage=0,
        )
        mock_storage.get_quota.return_value = quota

        updated = await manager.decrement_usage("tenant-123", ResourceType.MODELS)

        assert updated is not None
        assert updated.current_usage == 0

    @pytest.mark.asyncio
    async def test_update_limit(
        self,
        manager: QuotaManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test updating quota limit."""
        quota = ResourceQuota(
            resource_type=ResourceType.MODELS,
            limit=10,
            current_usage=5,
        )
        mock_storage.get_quota.return_value = quota

        updated = await manager.update_limit("tenant-123", ResourceType.MODELS, 20)

        assert updated is not None
        assert updated.limit == 20

    @pytest.mark.asyncio
    async def test_auto_reset(
        self,
        manager: QuotaManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test automatic quota reset."""
        quota = ResourceQuota(
            resource_type=ResourceType.PREDICTIONS_PER_DAY,
            limit=1000,
            current_usage=500,
            reset_period=timedelta(hours=1),
            last_reset=datetime.utcnow() - timedelta(hours=2),
        )
        mock_storage.get_quota.return_value = quota

        retrieved = await manager.get_quota("tenant-123", ResourceType.PREDICTIONS_PER_DAY)

        assert retrieved is not None
        assert retrieved.current_usage == 0

    @pytest.mark.asyncio
    async def test_get_near_limit_quotas(
        self,
        manager: QuotaManager,
        mock_storage: AsyncMock,
    ) -> None:
        """Test getting quotas near limit."""
        quotas = [
            ResourceQuota(ResourceType.MODELS, limit=10, current_usage=9),
            ResourceQuota(ResourceType.USERS, limit=10, current_usage=2),
        ]
        mock_storage.get_all_quotas.return_value = quotas

        near_limit = await manager.get_near_limit_quotas("tenant-123", threshold_percent=80)

        assert len(near_limit) == 1
        assert near_limit[0].resource_type == ResourceType.MODELS


# ============================================================================
# Metering Tests
# ============================================================================


class TestUsageMetric:
    """Tests for UsageMetric enum."""

    def test_values(self) -> None:
        """Test enum values."""
        assert UsageMetric.PREDICTIONS.value == "predictions"
        assert UsageMetric.DRIFT_CHECKS.value == "drift_checks"
        assert UsageMetric.API_CALLS.value == "api_calls"


class TestUsageRecord:
    """Tests for UsageRecord dataclass."""

    def test_create(self) -> None:
        """Test record creation."""
        record = UsageRecord.create(
            tenant_id="tenant-123",
            metric=UsageMetric.PREDICTIONS,
            value=100,
            model_id="model-1",
        )

        assert record.tenant_id == "tenant-123"
        assert record.metric == UsageMetric.PREDICTIONS
        assert record.value == 100
        assert record.record_id is not None

    def test_to_dict(self) -> None:
        """Test conversion to dict."""
        record = UsageRecord.create(
            tenant_id="tenant-123",
            metric=UsageMetric.API_CALLS,
            value=50,
        )

        d = record.to_dict()

        assert d["tenant_id"] == "tenant-123"
        assert d["metric"] == "api_calls"
        assert d["value"] == 50


class TestAggregatedUsage:
    """Tests for AggregatedUsage dataclass."""

    def test_creation(self) -> None:
        """Test aggregation creation."""
        agg = AggregatedUsage(
            tenant_id="tenant-123",
            metric=UsageMetric.PREDICTIONS,
            period=AggregationPeriod.DAILY,
            period_start=datetime(2024, 1, 1),
            period_end=datetime(2024, 1, 2),
            total=1000,
            count=10,
            average=100,
            peak=200,
        )

        assert agg.total == 1000
        assert agg.average == 100

    def test_to_dict(self) -> None:
        """Test conversion to dict."""
        agg = AggregatedUsage(
            tenant_id="tenant-123",
            metric=UsageMetric.PREDICTIONS,
            period=AggregationPeriod.DAILY,
            period_start=datetime(2024, 1, 1),
            period_end=datetime(2024, 1, 2),
        )

        d = agg.to_dict()

        assert d["period"] == "daily"
        assert d["metric"] == "predictions"


class TestUsageSummary:
    """Tests for UsageSummary dataclass."""

    def test_creation(self) -> None:
        """Test summary creation."""
        summary = UsageSummary(
            tenant_id="tenant-123",
            period_start=datetime(2024, 1, 1),
            period_end=datetime(2024, 1, 31),
            total_cost=99.99,
        )

        assert summary.total_cost == 99.99

    def test_to_dict(self) -> None:
        """Test conversion to dict."""
        summary = UsageSummary(
            tenant_id="tenant-123",
            period_start=datetime(2024, 1, 1),
            period_end=datetime(2024, 1, 31),
        )

        d = summary.to_dict()

        assert d["tenant_id"] == "tenant-123"


class TestMeteringService:
    """Tests for MeteringService."""

    @pytest.fixture
    def mock_storage(self) -> AsyncMock:
        """Create mock storage."""
        return AsyncMock()

    @pytest.fixture
    def service(self, mock_storage: AsyncMock) -> MeteringService:
        """Create service instance."""
        return MeteringService(mock_storage)

    @pytest.fixture
    def service_with_pricing(self, mock_storage: AsyncMock) -> MeteringService:
        """Create service with pricing."""
        pricing = {
            UsageMetric.PREDICTIONS: 0.001,
            UsageMetric.API_CALLS: 0.0001,
        }
        return MeteringService(mock_storage, pricing)

    @pytest.mark.asyncio
    async def test_record_usage(
        self,
        service: MeteringService,
        mock_storage: AsyncMock,
    ) -> None:
        """Test recording usage."""
        record = await service.record_usage(
            tenant_id="tenant-123",
            metric=UsageMetric.PREDICTIONS,
            value=100,
            flush=True,
        )

        assert record.tenant_id == "tenant-123"
        assert record.value == 100
        mock_storage.save_usage_records.assert_called_once()

    @pytest.mark.asyncio
    async def test_record_usage_buffering(
        self,
        service: MeteringService,
        mock_storage: AsyncMock,
    ) -> None:
        """Test usage buffering."""
        # Record without flush
        await service.record_usage(
            tenant_id="tenant-123",
            metric=UsageMetric.PREDICTIONS,
            value=100,
        )

        # Should not save yet
        mock_storage.save_usage_records.assert_not_called()

        # Flush manually
        await service.flush()

        mock_storage.save_usage_records.assert_called_once()

    @pytest.mark.asyncio
    async def test_get_usage(
        self,
        service: MeteringService,
        mock_storage: AsyncMock,
    ) -> None:
        """Test getting usage records."""
        records = [
            UsageRecord.create("tenant-123", UsageMetric.PREDICTIONS, 100),
            UsageRecord.create("tenant-123", UsageMetric.PREDICTIONS, 200),
        ]
        mock_storage.get_usage_records.return_value = records

        result = await service.get_usage("tenant-123")

        assert len(result) == 2

    @pytest.mark.asyncio
    async def test_get_aggregated_usage(
        self,
        service: MeteringService,
        mock_storage: AsyncMock,
    ) -> None:
        """Test getting aggregated usage."""
        records = [
            UsageRecord.create("tenant-123", UsageMetric.PREDICTIONS, 100),
            UsageRecord.create("tenant-123", UsageMetric.PREDICTIONS, 200),
        ]
        mock_storage.get_usage_records.return_value = records

        aggregations = await service.get_aggregated_usage(
            tenant_id="tenant-123",
            metric=UsageMetric.PREDICTIONS,
            period=AggregationPeriod.DAILY,
            start_time=datetime(2024, 1, 1),
            end_time=datetime(2024, 1, 2),
        )

        assert len(aggregations) >= 1

    @pytest.mark.asyncio
    async def test_get_usage_summary(
        self,
        service: MeteringService,
        mock_storage: AsyncMock,
    ) -> None:
        """Test getting usage summary."""
        records = [
            UsageRecord.create("tenant-123", UsageMetric.PREDICTIONS, 100),
            UsageRecord.create("tenant-123", UsageMetric.API_CALLS, 50),
        ]
        mock_storage.get_usage_records.return_value = records

        summary = await service.get_usage_summary(
            tenant_id="tenant-123",
            start_time=datetime(2024, 1, 1),
            end_time=datetime(2024, 1, 31),
        )

        assert summary.tenant_id == "tenant-123"
        assert len(summary.metrics) == 2

    @pytest.mark.asyncio
    async def test_get_metric_total(
        self,
        service: MeteringService,
        mock_storage: AsyncMock,
    ) -> None:
        """Test getting metric total."""
        records = [
            UsageRecord.create("tenant-123", UsageMetric.PREDICTIONS, 100),
            UsageRecord.create("tenant-123", UsageMetric.PREDICTIONS, 200),
        ]
        mock_storage.get_usage_records.return_value = records

        total = await service.get_metric_total(
            tenant_id="tenant-123",
            metric=UsageMetric.PREDICTIONS,
            start_time=datetime(2024, 1, 1),
        )

        assert total == 300

    @pytest.mark.asyncio
    async def test_estimate_cost(
        self,
        service_with_pricing: MeteringService,
        mock_storage: AsyncMock,
    ) -> None:
        """Test cost estimation."""
        records = [
            UsageRecord.create("tenant-123", UsageMetric.PREDICTIONS, 1000),
            UsageRecord.create("tenant-123", UsageMetric.API_CALLS, 5000),
        ]
        mock_storage.get_usage_records.return_value = records

        cost = await service_with_pricing.estimate_cost(
            tenant_id="tenant-123",
            start_time=datetime(2024, 1, 1),
        )

        assert "breakdown" in cost
        assert cost["total_cost"] == 1.5  # 1000 * 0.001 + 5000 * 0.0001

    @pytest.mark.asyncio
    async def test_get_usage_by_model(
        self,
        service: MeteringService,
        mock_storage: AsyncMock,
    ) -> None:
        """Test getting usage by model."""
        records = [
            UsageRecord.create("tenant-123", UsageMetric.PREDICTIONS, 100, model_id="model-1"),
            UsageRecord.create("tenant-123", UsageMetric.PREDICTIONS, 200, model_id="model-2"),
        ]
        mock_storage.get_usage_records.return_value = records

        by_model = await service.get_usage_by_model(
            tenant_id="tenant-123",
            start_time=datetime(2024, 1, 1),
        )

        assert "model-1" in by_model
        assert by_model["model-1"][UsageMetric.PREDICTIONS] == 100

    @pytest.mark.asyncio
    async def test_compare_periods(
        self,
        service: MeteringService,
        mock_storage: AsyncMock,
    ) -> None:
        """Test period comparison."""
        # First call returns period 1 records
        mock_storage.get_usage_records.side_effect = [
            [UsageRecord.create("tenant-123", UsageMetric.PREDICTIONS, 100)],
            [UsageRecord.create("tenant-123", UsageMetric.PREDICTIONS, 150)],
        ]

        comparison = await service.compare_periods(
            tenant_id="tenant-123",
            period1_start=datetime(2024, 1, 1),
            period1_end=datetime(2024, 1, 31),
            period2_start=datetime(2024, 2, 1),
            period2_end=datetime(2024, 2, 28),
        )

        assert "comparison" in comparison
        assert comparison["comparison"]["predictions"]["period1"] == 100
        assert comparison["comparison"]["predictions"]["period2"] == 150
        assert comparison["comparison"]["predictions"]["change"] == 50
