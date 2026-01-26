---
sidebar_position: 6
title: Architecture Overview
description: Understanding Sentinel's system architecture and extension points.
---

# Architecture Overview

This document provides an overview of Sentinel's architecture, key components, and extension points.

## System Components

```mermaid
graph TB
    subgraph "Client Layer"
        A[Python SDK]
        B[REST API Client]
        C[Framework Integrations]
    end

    subgraph "API Layer"
        D[FastAPI Application]
        E[Authentication]
        F[Rate Limiting]
    end

    subgraph "Core Services"
        G[Model Registry]
        H[Prediction Logger]
        I[Reference Manager]
    end

    subgraph "Detection Engine"
        J[Unified Drift Detector]
        K[Semantic Drift Detector]
        L[Statistical Tests]
    end

    subgraph "Response Layer"
        M[Alert Manager]
        N[Remediation Engine]
    end

    subgraph "Storage Layer"
        O[(Primary Storage)]
        P[(Audit Storage)]
    end

    subgraph "Enterprise Layer"
        Q[Tenant Manager]
        R[RBAC]
        S[Audit Trail]
        T[Compliance Checker]
    end

    A --> D
    B --> D
    C --> D

    D --> E
    E --> F
    F --> G
    F --> H
    F --> I

    G --> O
    H --> O
    I --> J
    I --> K

    J --> L
    K --> L

    L --> M
    L --> N

    M --> U[Slack]
    M --> V[Email]
    M --> W[Webhook]

    D --> Q
    Q --> R
    H --> S
    S --> P
    S --> T
```

## Data Flow

### Prediction Logging

```mermaid
sequenceDiagram
    participant ML as ML Service
    participant SDK as Sentinel SDK
    participant API as REST API
    participant Store as Storage
    participant Drift as Drift Detector
    participant Alert as Alert Manager

    ML->>SDK: log_prediction(features, prediction)
    SDK->>API: POST /predictions
    API->>Store: save_prediction()
    API-->>SDK: 200 OK

    Note over API,Drift: Scheduled drift check
    API->>Store: get_reference_data()
    API->>Store: get_recent_predictions()
    API->>Drift: detect(reference, current)

    alt Drift Detected
        Drift-->>API: DriftReport (WARNING/CRITICAL)
        API->>Alert: trigger_alert()
        Alert-->>ML: Notification
    end
```

### Reference Data Setup

```mermaid
sequenceDiagram
    participant Train as Training Pipeline
    participant SDK as Sentinel SDK
    participant API as REST API
    participant Store as Storage

    Train->>SDK: register_model(features)
    SDK->>API: POST /models
    API->>Store: save_model()
    API-->>SDK: ModelConfig

    Train->>Train: Train model on X_train

    Train->>SDK: set_reference_data(X_train)
    SDK->>SDK: Compute statistics
    SDK->>API: POST /models/{id}/reference
    API->>Store: save_reference()
    API-->>SDK: 200 OK
```

## Component Details

### Drift Detection Engine

The drift detection engine is the core of Sentinel's monitoring capability:

```mermaid
flowchart TD
    A[Input Data] --> B{Feature Type}

    B -->|Numeric| C[UnifiedDriftDetector]
    B -->|Categorical| C
    B -->|Text/Embedding| D[SemanticDriftDetector]

    C --> E{Algorithm Selection}
    E -->|Numeric| F[KS Test]
    E -->|Numeric| G[PSI]
    E -->|Numeric| H[JS Divergence]
    E -->|Categorical| I[Chi-Square]

    D --> J[Embedding Analysis]
    J --> K[Centroid Shift]
    J --> L[Dispersion Change]
    J --> M[Cosine Similarity]

    F --> N[DriftResult]
    G --> N
    H --> N
    I --> N
    K --> O[SemanticDriftResult]
    L --> O
    M --> O

    N --> P{Threshold Check}
    O --> P

    P -->|Below Warning| Q[NO_DRIFT]
    P -->|Warning-Critical| R[WARNING]
    P -->|Above Critical| S[CRITICAL]
```

### Alert Manager

```mermaid
flowchart TB
    A[Drift Event] --> B[Alert Manager]

    B --> C{Deduplication Check}
    C -->|Duplicate| D[Skip]
    C -->|New| E[Create Alert]

    E --> F{Severity Routing}

    F -->|INFO| G[Log Only]
    F -->|WARNING| H[Slack]
    F -->|WARNING| I[Email]
    F -->|CRITICAL| J[All Channels]
    F -->|CRITICAL| K[PagerDuty]

    H --> L[Delivery Tracking]
    I --> L
    J --> L
    K --> L

    L --> M[Update Dedup Window]
```

### Remediation Engine

```mermaid
flowchart TB
    A[Trigger Event] --> B[Remediation Engine]

    B --> C[Rule Matching]
    C --> D{Rule Found?}

    D -->|No| E[No Action]
    D -->|Yes| F[Trigger Evaluation]

    F --> G{Triggered?}
    G -->|No| E
    G -->|Yes| H{Cooldown Active?}

    H -->|Yes| I[Skip - Cooldown]
    H -->|No| J{Approval Required?}

    J -->|No| K[Execute Actions]
    J -->|Yes| L[Request Approval]

    L --> M{Approved?}
    M -->|Rejected| N[Cancel]
    M -->|Approved| K
    M -->|Timeout| O{Auto-approve?}
    O -->|Yes| K
    O -->|No| N

    K --> P[Action 1: Update Reference]
    K --> Q[Action 2: Notify]
    K --> R[Action 3: Webhook]

    P --> S[Record Result]
    Q --> S
    R --> S

    S --> T[Start Cooldown]
```

## Storage Architecture

Sentinel uses a pluggable storage interface:

```mermaid
classDiagram
    class Storage {
        <<abstract>>
        +save_model(model)*
        +get_model(id)*
        +save_prediction(pred)*
        +get_predictions(model_id)*
        +save_reference(model_id, data)*
        +get_reference(model_id)*
    }

    class SQLiteStorage {
        -db_path: str
        -connection_pool
        +initialize()
    }

    class PostgresStorage {
        -connection_string: str
        -pool_size: int
        +initialize()
    }

    class MemoryStorage {
        -models: dict
        -predictions: dict
        +clear()
    }

    class S3Storage {
        -bucket: str
        -prefix: str
        +upload()
        +download()
    }

    Storage <|-- SQLiteStorage
    Storage <|-- PostgresStorage
    Storage <|-- MemoryStorage
    Storage <|-- S3Storage
```

## Enterprise Architecture

### Multitenancy

```mermaid
graph TB
    subgraph "Request Flow"
        A[API Request] --> B[Extract Tenant ID]
        B --> C[TenantManager]
    end

    subgraph "Tenant Resolution"
        C --> D{Valid Tenant?}
        D -->|No| E[401 Unauthorized]
        D -->|Yes| F[Load Tenant Context]
    end

    subgraph "Tenant Context"
        F --> G[Tenant Settings]
        F --> H[Quota Limits]
        F --> I[RBAC Permissions]
    end

    subgraph "Resource Access"
        G --> J[Tenant-Scoped Storage]
        H --> K[QuotaManager]
        I --> L[Permission Check]
    end

    J --> M[Models]
    J --> N[Predictions]
    J --> O[Alerts]

    K --> P{Within Quota?}
    P -->|No| Q[429 Too Many Requests]
    P -->|Yes| R[Allow Operation]
```

### Audit & Compliance

```mermaid
flowchart TB
    subgraph "Event Sources"
        A[API Operations]
        B[Model Changes]
        C[Drift Events]
        D[User Actions]
    end

    subgraph "Audit Trail"
        E[AuditTrail]
        F[Event Filter]
        G[Checksum Generator]
        H[Encryption]
        I[Batch Writer]
    end

    subgraph "Storage"
        J[(Audit Database)]
        K[(Archive Storage)]
    end

    subgraph "Compliance"
        L[ComplianceChecker]
        M[GDPR Checks]
        N[SOC2 Checks]
        O[HIPAA Checks]
        P[EU AI Act Checks]
    end

    A --> E
    B --> E
    C --> E
    D --> E

    E --> F
    F --> G
    G --> H
    H --> I

    I --> J
    J -->|Archive| K

    J --> L
    L --> M
    L --> N
    L --> O
    L --> P
```

## Extension Points

Sentinel provides several interfaces for customization:

### Custom Drift Detector

```python
from sentinel.drift.base import DriftDetector, DriftResult

class MyCustomDetector(DriftDetector):
    """Custom drift detection algorithm."""

    @property
    def name(self) -> str:
        return "my_custom_detector"

    @property
    def supported_types(self) -> list[DataType]:
        return [DataType.NUMERIC]

    def detect(
        self,
        reference: np.ndarray,
        current: np.ndarray,
        feature_name: str,
    ) -> DriftResult:
        # Your custom detection logic
        score = self._compute_score(reference, current)

        return DriftResult(
            feature_name=feature_name,
            drift_score=score,
            status=self._get_status(score),
            method=self.name,
        )
```

### Custom Alert Channel

```python
from sentinel.alerts.base import AlertChannel

class TeamsAlertChannel(AlertChannel):
    """Send alerts to Microsoft Teams."""

    def __init__(self, webhook_url: str):
        self.webhook_url = webhook_url

    async def send(self, alert: Alert) -> bool:
        payload = self._format_teams_message(alert)
        async with httpx.AsyncClient() as client:
            response = await client.post(self.webhook_url, json=payload)
            return response.status_code == 200
```

### Custom Storage Backend

```python
from sentinel.storage.base import Storage

class RedisStorage(Storage):
    """Redis-based storage for high-throughput scenarios."""

    def __init__(self, redis_url: str):
        self.redis = redis.from_url(redis_url)

    async def save_prediction(self, prediction: Prediction) -> Prediction:
        key = f"prediction:{prediction.id}"
        await self.redis.set(key, prediction.model_dump_json())
        return prediction
```

### Custom Remediation Action

```python
from sentinel.remediation.actions import ActionHandler

class RestartServiceAction(ActionHandler):
    """Restart a Kubernetes service."""

    @property
    def action_type(self) -> str:
        return "restart_service"

    async def execute(
        self,
        config: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        service_name = config["service_name"]
        namespace = config.get("namespace", "default")

        # Restart logic
        await self.k8s.restart_deployment(service_name, namespace)

        return {"restarted": service_name, "namespace": namespace}
```

## Async Patterns

Sentinel is built on async/await patterns for high throughput:

```python
# Async client usage
async with AsyncSentinelClient(base_url) as client:
    # Parallel prediction logging
    tasks = [
        client.log_prediction(model_id, features, pred)
        for features, pred in batch
    ]
    await asyncio.gather(*tasks)

# Background monitoring
async def monitor_loop():
    while True:
        await client.trigger_drift_check(model_id)
        await asyncio.sleep(300)  # Check every 5 minutes
```

## Deployment Patterns

### Single Node

For development and small-scale deployments:

```mermaid
graph TB
    A[Uvicorn Server] --> B[FastAPI App]
    B --> C[(SQLite)]
    D[Streamlit Dashboard] --> B
```

### Distributed

For production and high-throughput scenarios:

```mermaid
graph TB
    subgraph "Load Balancer"
        LB[NGINX/ALB]
    end

    subgraph "API Tier"
        A1[API Instance 1]
        A2[API Instance 2]
        A3[API Instance 3]
    end

    subgraph "Storage Tier"
        DB[(PostgreSQL)]
        CACHE[(Redis)]
    end

    subgraph "Workers"
        W1[Drift Worker 1]
        W2[Drift Worker 2]
    end

    LB --> A1
    LB --> A2
    LB --> A3

    A1 --> DB
    A2 --> DB
    A3 --> DB

    A1 --> CACHE
    A2 --> CACHE
    A3 --> CACHE

    A1 --> Q[Message Queue]
    Q --> W1
    Q --> W2
```

## Related Documentation

- [Drift Detection](/docs/core-concepts/drift-detection) - How drift detection works
- [Alerting](/docs/core-concepts/alerting) - Alert configuration
- [Production Deployment](/docs/guides/production-deployment) - Deployment best practices
