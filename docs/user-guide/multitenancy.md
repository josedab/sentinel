# Multitenancy Reference

This reference document provides detailed information about Sentinel's multitenancy capabilities.

## Core Components

### TenantStatus Enum

```python
from sentinel.multitenancy.tenant import TenantStatus

class TenantStatus(str, Enum):
    ACTIVE = "active"       # Fully operational
    SUSPENDED = "suspended" # Temporarily disabled
    TRIAL = "trial"         # In trial period
    PENDING = "pending"     # Awaiting activation
    DELETED = "deleted"     # Soft-deleted
```

### TenantTier Enum

```python
from sentinel.multitenancy.tenant import TenantTier

class TenantTier(str, Enum):
    FREE = "free"
    STARTER = "starter"
    PROFESSIONAL = "professional"
    ENTERPRISE = "enterprise"
```

### TenantSettings Class

```python
from sentinel.multitenancy.tenant import TenantSettings

@dataclass
class TenantSettings:
    max_models: int = 5
    max_predictions_per_day: int = 10000
    max_api_calls_per_hour: int = 1000
    retention_days: int = 30
    features_enabled: list[str] = field(
        default_factory=lambda: ["drift_detection", "alerts"]
    )
    custom_settings: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def for_tier(cls, tier: TenantTier) -> "TenantSettings":
        """Get default settings for a subscription tier."""
        pass
```

### Tenant Class

```python
from sentinel.multitenancy.tenant import Tenant

@dataclass
class Tenant:
    tenant_id: str
    name: str
    status: TenantStatus = TenantStatus.PENDING
    tier: TenantTier = TenantTier.FREE
    settings: TenantSettings = field(default_factory=TenantSettings)
    domain: str | None = None
    contact_email: str | None = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    trial_ends_at: datetime | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def create(
        cls,
        name: str,
        tier: TenantTier = TenantTier.FREE,
        contact_email: str | None = None,
        domain: str | None = None,
    ) -> "Tenant":
        """Create a new tenant with generated ID and tier settings."""
        pass

    def to_dict(self) -> dict[str, Any]:
        """Convert tenant to dictionary representation."""
        pass
```

## TenantManager API

### Initialization

```python
from sentinel.multitenancy import TenantManager

manager = TenantManager(storage)
```

### Create Tenant

```python
async def create_tenant(
    name: str,
    tier: TenantTier = TenantTier.FREE,
    contact_email: str | None = None,
    domain: str | None = None,
    trial_days: int | None = None,
) -> Tenant:
    """Create a new tenant.

    Args:
        name: Tenant display name.
        tier: Subscription tier.
        contact_email: Contact email address.
        domain: Custom domain (optional).
        trial_days: Trial period in days (optional).

    Returns:
        Created Tenant instance.
    """
```

### Get Tenant

```python
async def get_tenant(tenant_id: str) -> Tenant | None:
    """Get tenant by ID.

    Args:
        tenant_id: Tenant identifier.

    Returns:
        Tenant or None if not found.
    """

async def get_tenant_by_domain(domain: str) -> Tenant | None:
    """Get tenant by custom domain.

    Args:
        domain: Custom domain.

    Returns:
        Tenant or None if not found.
    """
```

### Update Tenant

```python
async def update_tenant(
    tenant_id: str,
    updates: dict[str, Any],
) -> Tenant | None:
    """Update tenant properties.

    Args:
        tenant_id: Tenant identifier.
        updates: Dictionary of properties to update.

    Returns:
        Updated Tenant or None.
    """

async def update_settings(
    tenant_id: str,
    settings: dict[str, Any],
) -> Tenant | None:
    """Update tenant settings.

    Args:
        tenant_id: Tenant identifier.
        settings: Dictionary of settings to update.

    Returns:
        Updated Tenant or None.
    """
```

### Tier Management

```python
async def upgrade_tier(
    tenant_id: str,
    new_tier: TenantTier,
) -> Tenant | None:
    """Upgrade tenant to a new tier.

    Updates tier and applies new tier's default settings.
    Clears trial status if upgrading from trial.

    Args:
        tenant_id: Tenant identifier.
        new_tier: New subscription tier.

    Returns:
        Updated Tenant or None.
    """
```

### Status Management

```python
async def suspend_tenant(
    tenant_id: str,
    reason: str = "",
) -> Tenant | None:
    """Suspend a tenant.

    Sets status to SUSPENDED and records reason.

    Args:
        tenant_id: Tenant identifier.
        reason: Suspension reason.

    Returns:
        Updated Tenant or None.
    """

async def reactivate_tenant(tenant_id: str) -> Tenant | None:
    """Reactivate a suspended tenant.

    Args:
        tenant_id: Tenant identifier.

    Returns:
        Updated Tenant or None.
    """

async def delete_tenant(
    tenant_id: str,
    soft_delete: bool = True,
) -> bool:
    """Delete a tenant.

    Args:
        tenant_id: Tenant identifier.
        soft_delete: If True, mark as deleted; if False, permanently remove.

    Returns:
        True if successful.
    """
```

### Querying

```python
async def list_tenants(
    status: TenantStatus | None = None,
    tier: TenantTier | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[Tenant]:
    """List tenants with optional filters.

    Args:
        status: Filter by status.
        tier: Filter by tier.
        limit: Maximum results.
        offset: Results offset.

    Returns:
        List of Tenant instances.
    """
```

### Feature Checks

```python
async def check_feature_enabled(
    tenant_id: str,
    feature: str,
) -> bool:
    """Check if a feature is enabled for tenant.

    Args:
        tenant_id: Tenant identifier.
        feature: Feature name.

    Returns:
        True if feature is enabled.
    """

async def is_active(tenant_id: str) -> bool:
    """Check if tenant is active.

    Considers trial expiration for trial status.

    Args:
        tenant_id: Tenant identifier.

    Returns:
        True if tenant is active or in valid trial.
    """
```

## RBAC Components

### Permission Enum

```python
from sentinel.multitenancy.rbac import Permission

class Permission(str, Enum):
    # Model permissions
    MODEL_CREATE = "model:create"
    MODEL_READ = "model:read"
    MODEL_UPDATE = "model:update"
    MODEL_DELETE = "model:delete"

    # Prediction permissions
    PREDICTION_CREATE = "prediction:create"
    PREDICTION_READ = "prediction:read"

    # Drift permissions
    DRIFT_READ = "drift:read"
    DRIFT_CONFIG = "drift:config"

    # Alert permissions
    ALERT_READ = "alert:read"
    ALERT_ACKNOWLEDGE = "alert:acknowledge"
    ALERT_CONFIG = "alert:config"

    # Remediation permissions
    REMEDIATION_READ = "remediation:read"
    REMEDIATION_EXECUTE = "remediation:execute"
    REMEDIATION_CONFIG = "remediation:config"

    # User management
    USER_READ = "user:read"
    USER_INVITE = "user:invite"
    USER_MANAGE = "user:manage"

    # API key management
    APIKEY_CREATE = "apikey:create"
    APIKEY_READ = "apikey:read"
    APIKEY_DELETE = "apikey:delete"

    # Tenant management
    TENANT_READ = "tenant:read"
    TENANT_SETTINGS = "tenant:settings"
    TENANT_BILLING = "tenant:billing"

    # Admin
    ADMIN = "admin:all"
```

### Role Class

```python
from sentinel.multitenancy.rbac import Role

@dataclass
class Role:
    role_id: str
    name: str
    permissions: set[Permission] = field(default_factory=set)
    description: str = ""
    is_system_role: bool = False
    tenant_id: str | None = None

    def has_permission(self, permission: Permission) -> bool:
        """Check if role has permission (includes ADMIN check)."""

    @classmethod
    def viewer(cls) -> "Role": ...
    @classmethod
    def operator(cls) -> "Role": ...
    @classmethod
    def developer(cls) -> "Role": ...
    @classmethod
    def admin(cls) -> "Role": ...
```

### User Class

```python
from sentinel.multitenancy.rbac import User

@dataclass
class User:
    user_id: str
    email: str
    tenant_id: str
    roles: list[str] = field(default_factory=list)
    is_active: bool = True
    created_at: datetime = field(default_factory=datetime.utcnow)
    last_login: datetime | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def create(
        cls,
        email: str,
        tenant_id: str,
        roles: list[str] | None = None,
    ) -> "User": ...
```

### AccessDeniedError

```python
from sentinel.multitenancy.rbac import AccessDeniedError

class AccessDeniedError(Exception):
    def __init__(
        self,
        permission: Permission,
        user_id: str,
        resource: str | None = None,
    ) -> None:
        self.permission = permission
        self.user_id = user_id
        self.resource = resource
```

## RBACManager API

### Permission Checking

```python
async def check_permission(
    user_id: str,
    permission: Permission,
    resource_id: str | None = None,
) -> bool:
    """Check if user has permission."""

async def require_permission(
    user_id: str,
    permission: Permission,
    resource_id: str | None = None,
) -> None:
    """Require user to have permission. Raises AccessDeniedError."""

async def get_user_permissions(user_id: str) -> set[Permission]:
    """Get all permissions for a user."""
```

### User Management

```python
async def get_user(user_id: str) -> User | None: ...
async def get_user_by_email(email: str, tenant_id: str) -> User | None: ...
async def create_user(email: str, tenant_id: str, roles: list[str] | None = None) -> User: ...
async def update_user_roles(user_id: str, roles: list[str]) -> User | None: ...
async def deactivate_user(user_id: str) -> User | None: ...
```

### Role Management

```python
async def get_role(role_id: str) -> Role | None: ...
async def create_role(name: str, permissions: list[Permission], tenant_id: str, description: str = "") -> Role: ...
async def update_role(role_id: str, permissions: list[Permission] | None = None, description: str | None = None) -> Role | None: ...
async def delete_role(role_id: str) -> bool: ...
async def list_roles(tenant_id: str | None = None) -> list[Role]: ...
```

## See Also

- [Multitenancy Guide](../guides/multitenancy.md)
- [RBAC Guide](../guides/rbac.md)
- [Quotas & Metering](quotas.md)
