# Role-Based Access Control (RBAC)

Sentinel provides fine-grained access control through Role-Based Access Control (RBAC). This guide covers permissions, roles, and user management.

## Overview

RBAC in Sentinel enables:

- **Granular Permissions** - Control access to specific resources and actions
- **Predefined Roles** - Ready-to-use roles for common use cases
- **Custom Roles** - Create tenant-specific roles
- **Permission Inheritance** - Combine multiple roles per user

```mermaid
flowchart LR
    subgraph Users
        U1[Alice<br/>Admin]
        U2[Bob<br/>Developer]
        U3[Carol<br/>Viewer]
    end

    subgraph Roles
        R1[Admin Role]
        R2[Developer Role]
        R3[Viewer Role]
    end

    subgraph Permissions
        P1[model:create]
        P2[model:read]
        P3[drift:config]
        P4[alert:acknowledge]
        P5[admin:all]
    end

    U1 --> R1
    U2 --> R2
    U3 --> R3

    R1 --> P5
    R2 --> P1 & P2 & P3 & P4
    R3 --> P2
```

## Quick Start

### Check User Permission

```python
from sentinel.multitenancy.rbac import RBACManager, Permission

rbac = RBACManager(storage)

# Check if user can create models
if await rbac.check_permission(user_id, Permission.MODEL_CREATE):
    # Allow model creation
    pass
else:
    # Deny access
    raise PermissionError("Cannot create models")
```

### Require Permission (Decorator Pattern)

```python
from sentinel.multitenancy.rbac import require_permission, Permission

@require_permission(Permission.MODEL_CREATE)
async def create_model(request: Request, model_data: dict):
    # Only executes if user has MODEL_CREATE permission
    return await storage.create_model(model_data)
```

## Permissions

### Permission Categories

Sentinel defines permissions across functional areas:

#### Model Permissions
| Permission | Description |
|------------|-------------|
| `MODEL_CREATE` | Create new models |
| `MODEL_READ` | View model details |
| `MODEL_UPDATE` | Modify model configuration |
| `MODEL_DELETE` | Delete models |

#### Prediction Permissions
| Permission | Description |
|------------|-------------|
| `PREDICTION_CREATE` | Log predictions |
| `PREDICTION_READ` | View prediction data |

#### Drift Permissions
| Permission | Description |
|------------|-------------|
| `DRIFT_READ` | View drift reports |
| `DRIFT_CONFIG` | Configure drift thresholds |

#### Alert Permissions
| Permission | Description |
|------------|-------------|
| `ALERT_READ` | View alerts |
| `ALERT_ACKNOWLEDGE` | Acknowledge/resolve alerts |
| `ALERT_CONFIG` | Configure alert channels and rules |

#### Remediation Permissions
| Permission | Description |
|------------|-------------|
| `REMEDIATION_READ` | View remediation history |
| `REMEDIATION_EXECUTE` | Execute remediation actions |
| `REMEDIATION_CONFIG` | Configure remediation rules |

#### User Management Permissions
| Permission | Description |
|------------|-------------|
| `USER_READ` | View user list |
| `USER_INVITE` | Invite new users |
| `USER_MANAGE` | Modify user roles/status |

#### API Key Permissions
| Permission | Description |
|------------|-------------|
| `APIKEY_CREATE` | Create API keys |
| `APIKEY_READ` | View API keys |
| `APIKEY_DELETE` | Revoke API keys |

#### Tenant Permissions
| Permission | Description |
|------------|-------------|
| `TENANT_READ` | View tenant settings |
| `TENANT_SETTINGS` | Modify tenant settings |
| `TENANT_BILLING` | Access billing information |

#### Administrative
| Permission | Description |
|------------|-------------|
| `ADMIN` | Full administrative access (grants all permissions) |

## Built-in Roles

Sentinel provides four predefined system roles:

### Viewer

Read-only access to monitoring data.

```python
from sentinel.multitenancy.rbac import Role

viewer = Role.viewer()
# Permissions: MODEL_READ, PREDICTION_READ, DRIFT_READ, ALERT_READ
```

**Use Case**: Stakeholders who need to view dashboards but not make changes.

### Operator

Operational access for day-to-day monitoring tasks.

```python
operator = Role.operator()
# Permissions: MODEL_READ, MODEL_UPDATE, PREDICTION_CREATE, PREDICTION_READ,
#              DRIFT_READ, ALERT_READ, ALERT_ACKNOWLEDGE,
#              REMEDIATION_READ, REMEDIATION_EXECUTE
```

**Use Case**: MLOps engineers, on-call responders.

### Developer

Full access to models and configuration.

```python
developer = Role.developer()
# Permissions: MODEL_CREATE, MODEL_READ, MODEL_UPDATE, MODEL_DELETE,
#              PREDICTION_CREATE, PREDICTION_READ, DRIFT_READ, DRIFT_CONFIG,
#              ALERT_READ, ALERT_ACKNOWLEDGE, ALERT_CONFIG,
#              REMEDIATION_READ, REMEDIATION_CONFIG,
#              APIKEY_CREATE, APIKEY_READ
```

**Use Case**: Data scientists, ML engineers.

### Admin

Full administrative access.

```python
admin = Role.admin()
# Permissions: ADMIN (grants all permissions)
```

**Use Case**: Tenant administrators.

## Custom Roles

Create roles tailored to your organization:

### Create Custom Role

```python
# Create a Data Scientist role
data_scientist = await rbac.create_role(
    name="Data Scientist",
    permissions=[
        Permission.MODEL_CREATE,
        Permission.MODEL_READ,
        Permission.MODEL_UPDATE,
        Permission.PREDICTION_CREATE,
        Permission.PREDICTION_READ,
        Permission.DRIFT_READ,
        Permission.DRIFT_CONFIG,
    ],
    tenant_id=tenant.tenant_id,
    description="Full model access without alert configuration",
)
```

### Update Custom Role

```python
# Add permissions to existing role
await rbac.update_role(
    role_id=data_scientist.role_id,
    permissions=[
        Permission.MODEL_CREATE,
        Permission.MODEL_READ,
        Permission.MODEL_UPDATE,
        Permission.PREDICTION_CREATE,
        Permission.PREDICTION_READ,
        Permission.DRIFT_READ,
        Permission.DRIFT_CONFIG,
        Permission.ALERT_READ,  # Added
    ],
)
```

### Delete Custom Role

```python
# Delete custom role (system roles cannot be deleted)
success = await rbac.delete_role(role_id)
```

### List Available Roles

```python
# List all roles including system and custom
roles = await rbac.list_roles(tenant_id=tenant.tenant_id)

for role in roles:
    print(f"{role.name}: {len(role.permissions)} permissions")
    print(f"  System role: {role.is_system_role}")
```

## User Management

### Create User

```python
from sentinel.multitenancy.rbac import User

# Create user with default viewer role
user = await rbac.create_user(
    email="alice@company.com",
    tenant_id=tenant.tenant_id,
    roles=["role-viewer"],
)

print(f"User ID: {user.user_id}")
```

### Assign Roles

```python
# Assign multiple roles to user
await rbac.update_user_roles(
    user_id=user.user_id,
    roles=["role-developer", data_scientist.role_id],  # Mix system and custom
)
```

### Get User Permissions

```python
# Get all effective permissions for user
permissions = await rbac.get_user_permissions(user.user_id)

print(f"User has {len(permissions)} permissions:")
for perm in sorted(permissions, key=lambda p: p.value):
    print(f"  - {perm.value}")
```

### Deactivate User

```python
# Disable user access
await rbac.deactivate_user(user.user_id)
```

## Permission Checking

### Basic Check

```python
# Returns bool
can_create = await rbac.check_permission(
    user_id=user.user_id,
    permission=Permission.MODEL_CREATE,
)
```

### Require Permission (Raises Exception)

```python
from sentinel.multitenancy.rbac import AccessDeniedError

try:
    await rbac.require_permission(
        user_id=user.user_id,
        permission=Permission.MODEL_DELETE,
    )
    # Proceed with deletion
except AccessDeniedError as e:
    print(f"Access denied: {e.permission.value}")
    print(f"User: {e.user_id}")
```

### Resource-Level Permissions

```python
# Check permission for specific resource
await rbac.require_permission(
    user_id=user.user_id,
    permission=Permission.MODEL_UPDATE,
    resource_id=model_id,  # For audit logging
)
```

## API Integration

### Middleware Configuration

```python
from fastapi import FastAPI, Depends
from sentinel.multitenancy.rbac import RBACMiddleware, get_current_user

app = FastAPI()

app.add_middleware(
    RBACMiddleware,
    rbac_manager=rbac,
)

@app.get("/api/v1/models")
async def list_models(user: User = Depends(get_current_user)):
    # User is authenticated and injected
    return await storage.list_models(tenant_id=user.tenant_id)
```

### Route-Level Protection

```python
from sentinel.multitenancy.rbac import require_permission

@app.post("/api/v1/models")
@require_permission(Permission.MODEL_CREATE)
async def create_model(
    model_data: ModelCreate,
    user: User = Depends(get_current_user),
):
    return await storage.create_model(
        tenant_id=user.tenant_id,
        data=model_data,
    )
```

### API Key Authentication

```python
from sentinel.multitenancy.rbac import APIKeyAuth

# Validate API key and get associated user/permissions
auth = APIKeyAuth(rbac_manager=rbac)

@app.get("/api/v1/predictions")
async def list_predictions(api_key: str = Depends(auth)):
    # api_key has been validated
    # User permissions are enforced
    pass
```

## API Endpoints

### List Users

```http
GET /api/v1/users
Authorization: Bearer <token>
X-Tenant-ID: <tenant-id>
```

### Create User

```http
POST /api/v1/users
Content-Type: application/json
Authorization: Bearer <token>

{
  "email": "newuser@company.com",
  "roles": ["role-developer"]
}
```

### Update User Roles

```http
PATCH /api/v1/users/{user_id}/roles
Content-Type: application/json
Authorization: Bearer <token>

{
  "roles": ["role-admin"]
}
```

### List Roles

```http
GET /api/v1/roles
Authorization: Bearer <token>
X-Tenant-ID: <tenant-id>
```

### Create Custom Role

```http
POST /api/v1/roles
Content-Type: application/json
Authorization: Bearer <token>

{
  "name": "Custom Role",
  "description": "A custom role for specific needs",
  "permissions": ["model:create", "model:read", "drift:read"]
}
```

## Best Practices

### 1. Principle of Least Privilege

Assign the minimum permissions needed:

```python
# Good - specific role for specific job
await rbac.update_user_roles(user_id, ["role-viewer"])

# Bad - over-permissioned
await rbac.update_user_roles(user_id, ["role-admin"])
```

### 2. Use Role Combinations

Combine roles for flexibility:

```python
# Read-only with alert acknowledgment
await rbac.update_user_roles(user_id, [
    "role-viewer",
    "custom-role-alert-responder",  # Only ALERT_ACKNOWLEDGE
])
```

### 3. Audit Permission Changes

```python
from sentinel.compliance.audit import AuditTrail, AuditEventType

audit = AuditTrail(storage)

async def update_user_roles_with_audit(admin_id, user_id, new_roles):
    old_user = await rbac.get_user(user_id)
    old_roles = old_user.roles

    await rbac.update_user_roles(user_id, new_roles)

    await audit.log(
        event_type=AuditEventType.USER_ROLE_CHANGED,
        user_id=admin_id,
        resource_type="user",
        resource_id=user_id,
        details={
            "old_roles": old_roles,
            "new_roles": new_roles,
        },
    )
```

### 4. Create Descriptive Custom Roles

```python
# Good - clear name and description
await rbac.create_role(
    name="Production Operator",
    permissions=[...],
    description="Can view and respond to alerts in production environment",
)

# Bad - vague
await rbac.create_role(
    name="Role1",
    permissions=[...],
)
```

### 5. Regular Permission Reviews

```python
# Periodic audit of user permissions
async def audit_permissions():
    users = await rbac.list_users(tenant_id)

    for user in users:
        permissions = await rbac.get_user_permissions(user.user_id)

        # Check for admin permissions
        if Permission.ADMIN in permissions:
            logger.info(f"Admin user: {user.email}")

        # Check for unused accounts
        if user.last_login is None or (datetime.utcnow() - user.last_login).days > 90:
            logger.warning(f"Inactive user with permissions: {user.email}")
```

## Related Documentation

- [Multitenancy Guide](/docs/guides/multitenancy) - Multi-tenant setup
- [Compliance & Audit](/docs/guides/compliance-audit) - Audit logging
- [API Reference](/docs/api-reference/overview) - REST API documentation
