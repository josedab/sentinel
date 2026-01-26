"""Role-Based Access Control (RBAC) for multi-tenant system.

This module provides fine-grained access control
for tenant resources and operations.

Built-in Roles:
    - Viewer: Read-only access to models and monitoring data
    - Operator: Operational access including prediction logging and alerts
    - Developer: Full model management including configuration
    - Admin: Full administrative access to all resources

Permission Categories:
    - Model: create, read, update, delete
    - Prediction: create, read
    - Drift: read, config
    - Alert: read, acknowledge, config
    - Remediation: read, execute, config
    - User: read, invite, manage
    - API Key: create, read, delete
    - Tenant: read, settings, billing

Quick Start:
    Check permissions before operations::

        from sentinel.multitenancy.rbac import RBACManager, Permission

        rbac = RBACManager(storage)

        # Check if user can create models
        if await rbac.check_permission(user_id, Permission.MODEL_CREATE):
            await create_model(...)

        # Require permission (raises AccessDeniedError if denied)
        await rbac.require_permission(user_id, Permission.MODEL_DELETE, model_id)

    Create custom roles::

        role = await rbac.create_role(
            name="Data Scientist",
            permissions=[
                Permission.MODEL_CREATE,
                Permission.MODEL_READ,
                Permission.DRIFT_CONFIG,
                Permission.PREDICTION_CREATE,
            ],
            tenant_id=tenant_id,
            description="Custom role for data science team",
        )

    Manage users::

        # Create user with default viewer role
        user = await rbac.create_user(
            email="user@example.com",
            tenant_id=tenant_id,
        )

        # Upgrade to developer
        await rbac.update_user_roles(
            user_id=user.user_id,
            roles=["role-developer"],
        )
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any
from uuid import uuid4

logger = logging.getLogger(__name__)


class Permission(str, Enum):
    """Available permissions."""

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


class AccessDeniedError(Exception):
    """Raised when access is denied."""

    def __init__(
        self,
        permission: Permission,
        user_id: str,
        resource: str | None = None,
    ) -> None:
        """Initialize error.

        Args:
            permission: Required permission.
            user_id: User who was denied.
            resource: Resource being accessed.
        """
        self.permission = permission
        self.user_id = user_id
        self.resource = resource
        message = f"Access denied: user {user_id} lacks {permission.value}"
        if resource:
            message += f" for {resource}"
        super().__init__(message)


@dataclass
class Role:
    """Role definition.

    Attributes:
        role_id: Unique identifier.
        name: Role name.
        permissions: Granted permissions.
        description: Role description.
    """

    role_id: str
    name: str
    permissions: set[Permission] = field(default_factory=set)
    description: str = ""
    is_system_role: bool = False
    tenant_id: str | None = None  # None for system roles

    def has_permission(self, permission: Permission) -> bool:
        """Check if role has permission.

        Args:
            permission: Permission to check.

        Returns:
            True if role has permission.
        """
        if Permission.ADMIN in self.permissions:
            return True
        return permission in self.permissions

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "role_id": self.role_id,
            "name": self.name,
            "permissions": [p.value for p in self.permissions],
            "description": self.description,
            "is_system_role": self.is_system_role,
        }

    @classmethod
    def viewer(cls) -> "Role":
        """Create viewer role."""
        return cls(
            role_id="role-viewer",
            name="Viewer",
            permissions={
                Permission.MODEL_READ,
                Permission.PREDICTION_READ,
                Permission.DRIFT_READ,
                Permission.ALERT_READ,
            },
            description="Read-only access to models and monitoring data",
            is_system_role=True,
        )

    @classmethod
    def operator(cls) -> "Role":
        """Create operator role."""
        return cls(
            role_id="role-operator",
            name="Operator",
            permissions={
                Permission.MODEL_READ,
                Permission.MODEL_UPDATE,
                Permission.PREDICTION_CREATE,
                Permission.PREDICTION_READ,
                Permission.DRIFT_READ,
                Permission.ALERT_READ,
                Permission.ALERT_ACKNOWLEDGE,
                Permission.REMEDIATION_READ,
                Permission.REMEDIATION_EXECUTE,
            },
            description="Operational access to models and monitoring",
            is_system_role=True,
        )

    @classmethod
    def developer(cls) -> "Role":
        """Create developer role."""
        return cls(
            role_id="role-developer",
            name="Developer",
            permissions={
                Permission.MODEL_CREATE,
                Permission.MODEL_READ,
                Permission.MODEL_UPDATE,
                Permission.MODEL_DELETE,
                Permission.PREDICTION_CREATE,
                Permission.PREDICTION_READ,
                Permission.DRIFT_READ,
                Permission.DRIFT_CONFIG,
                Permission.ALERT_READ,
                Permission.ALERT_ACKNOWLEDGE,
                Permission.ALERT_CONFIG,
                Permission.REMEDIATION_READ,
                Permission.REMEDIATION_CONFIG,
                Permission.APIKEY_CREATE,
                Permission.APIKEY_READ,
            },
            description="Full access to models and configuration",
            is_system_role=True,
        )

    @classmethod
    def admin(cls) -> "Role":
        """Create admin role."""
        return cls(
            role_id="role-admin",
            name="Admin",
            permissions={Permission.ADMIN},
            description="Full administrative access",
            is_system_role=True,
        )


@dataclass
class User:
    """User in the system.

    Attributes:
        user_id: Unique identifier.
        email: User email.
        tenant_id: Associated tenant.
        roles: Assigned roles.
        is_active: Whether user is active.
    """

    user_id: str
    email: str
    tenant_id: str
    roles: list[str] = field(default_factory=list)  # Role IDs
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
    ) -> "User":
        """Create a new user.

        Args:
            email: User email.
            tenant_id: Tenant identifier.
            roles: Initial roles.

        Returns:
            New user instance.
        """
        return cls(
            user_id=str(uuid4()),
            email=email,
            tenant_id=tenant_id,
            roles=roles or ["role-viewer"],
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "user_id": self.user_id,
            "email": self.email,
            "tenant_id": self.tenant_id,
            "roles": self.roles,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat(),
            "last_login": self.last_login.isoformat() if self.last_login else None,
        }


class RBACManager:
    """Manager for Role-Based Access Control.

    Handles permission checking and role management.

    Example:
        ```python
        rbac = RBACManager(storage)

        # Check permission
        if await rbac.check_permission(user_id, Permission.MODEL_CREATE):
            # Create model
            pass

        # Create custom role
        role = await rbac.create_role(
            name="Data Scientist",
            permissions=[Permission.MODEL_CREATE, Permission.DRIFT_CONFIG],
            tenant_id=tenant_id,
        )
        ```
    """

    def __init__(self, storage: Any) -> None:
        """Initialize RBAC manager.

        Args:
            storage: Storage backend.
        """
        self.storage = storage
        self._roles_cache: dict[str, Role] = {}
        self._users_cache: dict[str, User] = {}

        # Load system roles
        self._system_roles = {
            "role-viewer": Role.viewer(),
            "role-operator": Role.operator(),
            "role-developer": Role.developer(),
            "role-admin": Role.admin(),
        }

    async def check_permission(
        self,
        user_id: str,
        permission: Permission,
        resource_id: str | None = None,
    ) -> bool:
        """Check if user has permission.

        Args:
            user_id: User identifier.
            permission: Required permission.
            resource_id: Optional resource identifier.

        Returns:
            True if user has permission.
        """
        user = await self.get_user(user_id)
        if not user or not user.is_active:
            return False

        # Get user's roles
        for role_id in user.roles:
            role = await self.get_role(role_id)
            if role and role.has_permission(permission):
                return True

        return False

    async def require_permission(
        self,
        user_id: str,
        permission: Permission,
        resource_id: str | None = None,
    ) -> None:
        """Require user to have permission.

        Args:
            user_id: User identifier.
            permission: Required permission.
            resource_id: Optional resource identifier.

        Raises:
            AccessDeniedError: If permission not granted.
        """
        if not await self.check_permission(user_id, permission, resource_id):
            raise AccessDeniedError(permission, user_id, resource_id)

    async def get_user(self, user_id: str) -> User | None:
        """Get user by ID.

        Args:
            user_id: User identifier.

        Returns:
            User or None.
        """
        if user_id in self._users_cache:
            return self._users_cache[user_id]

        user = await self.storage.get_user(user_id)
        if user:
            self._users_cache[user_id] = user
        return user

    async def get_user_by_email(
        self,
        email: str,
        tenant_id: str,
    ) -> User | None:
        """Get user by email within tenant.

        Args:
            email: User email.
            tenant_id: Tenant identifier.

        Returns:
            User or None.
        """
        return await self.storage.get_user_by_email(email, tenant_id)

    async def create_user(
        self,
        email: str,
        tenant_id: str,
        roles: list[str] | None = None,
    ) -> User:
        """Create a new user.

        Args:
            email: User email.
            tenant_id: Tenant identifier.
            roles: Initial roles.

        Returns:
            Created user.
        """
        user = User.create(email, tenant_id, roles)
        await self.storage.save_user(user)
        self._users_cache[user.user_id] = user

        logger.info(f"Created user {user.user_id} ({email}) in tenant {tenant_id}")
        return user

    async def update_user_roles(
        self,
        user_id: str,
        roles: list[str],
    ) -> User | None:
        """Update user roles.

        Args:
            user_id: User identifier.
            roles: New role list.

        Returns:
            Updated user or None.
        """
        user = await self.get_user(user_id)
        if not user:
            return None

        user.roles = roles
        await self.storage.save_user(user)
        self._users_cache[user_id] = user

        logger.info(f"Updated roles for user {user_id}")
        return user

    async def deactivate_user(self, user_id: str) -> User | None:
        """Deactivate a user.

        Args:
            user_id: User identifier.

        Returns:
            Updated user or None.
        """
        user = await self.get_user(user_id)
        if not user:
            return None

        user.is_active = False
        await self.storage.save_user(user)
        self._users_cache[user_id] = user

        logger.info(f"Deactivated user {user_id}")
        return user

    async def get_role(self, role_id: str) -> Role | None:
        """Get role by ID.

        Args:
            role_id: Role identifier.

        Returns:
            Role or None.
        """
        # Check system roles first
        if role_id in self._system_roles:
            return self._system_roles[role_id]

        if role_id in self._roles_cache:
            return self._roles_cache[role_id]

        role = await self.storage.get_role(role_id)
        if role:
            self._roles_cache[role_id] = role
        return role

    async def create_role(
        self,
        name: str,
        permissions: list[Permission],
        tenant_id: str,
        description: str = "",
    ) -> Role:
        """Create a custom role.

        Args:
            name: Role name.
            permissions: Granted permissions.
            tenant_id: Owner tenant.
            description: Role description.

        Returns:
            Created role.
        """
        role = Role(
            role_id=str(uuid4()),
            name=name,
            permissions=set(permissions),
            description=description,
            tenant_id=tenant_id,
        )
        await self.storage.save_role(role)
        self._roles_cache[role.role_id] = role

        logger.info(f"Created custom role {role.role_id} ({name})")
        return role

    async def update_role(
        self,
        role_id: str,
        permissions: list[Permission] | None = None,
        description: str | None = None,
    ) -> Role | None:
        """Update a custom role.

        Args:
            role_id: Role identifier.
            permissions: New permissions.
            description: New description.

        Returns:
            Updated role or None.
        """
        role = await self.get_role(role_id)
        if not role or role.is_system_role:
            return None

        if permissions is not None:
            role.permissions = set(permissions)
        if description is not None:
            role.description = description

        await self.storage.save_role(role)
        self._roles_cache[role_id] = role
        return role

    async def delete_role(self, role_id: str) -> bool:
        """Delete a custom role.

        Args:
            role_id: Role identifier.

        Returns:
            True if successful.
        """
        role = await self.get_role(role_id)
        if not role or role.is_system_role:
            return False

        await self.storage.delete_role(role_id)
        self._roles_cache.pop(role_id, None)

        logger.info(f"Deleted role {role_id}")
        return True

    async def list_roles(self, tenant_id: str | None = None) -> list[Role]:
        """List available roles.

        Args:
            tenant_id: Optional tenant filter.

        Returns:
            List of roles.
        """
        roles = list(self._system_roles.values())

        if tenant_id:
            custom_roles = await self.storage.list_roles(tenant_id)
            roles.extend(custom_roles)

        return roles

    async def get_user_permissions(self, user_id: str) -> set[Permission]:
        """Get all permissions for a user.

        Args:
            user_id: User identifier.

        Returns:
            Set of permissions.
        """
        user = await self.get_user(user_id)
        if not user:
            return set()

        permissions: set[Permission] = set()
        for role_id in user.roles:
            role = await self.get_role(role_id)
            if role:
                if Permission.ADMIN in role.permissions:
                    return set(Permission)  # All permissions
                permissions.update(role.permissions)

        return permissions
