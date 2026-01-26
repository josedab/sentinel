# Architecture

This page describes Sentinel's architecture, including system components, data flow, and deployment options.

## High-Level Overview

```mermaid
graph TB
    subgraph "ML Pipeline"
        A[Training Pipeline] --> B[Model Serving]
        B --> C[Predictions]
    end

    subgraph "Sentinel"
        D[Python SDK] --> E[REST API]
        E --> F[Storage Layer]
        E --> G[Drift Detectors]
        G --> H[Alert Manager]
        H --> I[Alert Channels]
        F --> J[Dashboard]
    end

    C --> D
    A -->|Reference Data| E

    I --> K[Slack]
    I --> L[Email]
    I --> M[PagerDuty]
    I --> N[Webhook]
```

## Core Components

### 1. REST API (FastAPI)

The API is the central entry point for all interactions with Sentinel.

```mermaid
graph LR
    subgraph "API Layer"
        A["/models"] --> B[Model Management]
        C["/predictions"] --> D[Prediction Logging]
        E["/drift"] --> F[Drift Detection]
        G["/alerts"] --> H[Alert Configuration]
    end

    B --> I[(Storage)]
    D --> I
    F --> J[Drift Engine]
    H --> K[Alert Manager]
```

**Key Endpoints:**

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/models` | POST | Register a new model |
| `/models/{id}` | GET | Get model configuration |
| `/models/{id}/reference` | POST | Set reference distribution |
| `/predictions` | POST | Log a prediction |
| `/drift/{model_id}` | GET | Check for drift |
| `/alerts` | POST | Configure alerting |

### 2. Drift Detection Engine

The drift detection engine analyzes data distributions and identifies changes.

```mermaid
flowchart TD
    A[Incoming Data] --> B{Data Type?}
    B -->|Numeric| C[UnifiedDriftDetector]
    B -->|Categorical| C

    C --> D{Select Algorithm}
    D -->|Numeric| E[KS Test]
    D -->|Numeric| F[PSI]
    D -->|Numeric| G[JS Divergence]
    D -->|Categorical| H[Chi-Square]
    D -->|Categorical| F

    E --> I[DriftResult]
    F --> I
    G --> I
    H --> I

    I --> J{Threshold Check}
    J -->|< Warning| K[No Drift]
    J -->|Warning - Critical| L[Warning]
    J -->|>= Critical| M[Critical]
```

**Detection Flow:**

1. Data arrives via API or SDK
2. `UnifiedDriftDetector` selects appropriate algorithm based on data type
3. Algorithm computes drift score and p-value
4. Score compared against warning/critical thresholds
5. Result returned with status and metadata

### 3. Storage Layer

Sentinel uses an abstract storage interface for flexibility.

```mermaid
classDiagram
    class Storage {
        <<interface>>
        +save_model(model)
        +get_model(id)
        +save_prediction(prediction)
        +get_predictions(model_id, limit)
        +save_reference(model_id, data)
        +get_reference(model_id)
    }

    class SQLiteStorage {
        +db_path: str
        +initialize()
    }

    class MemoryStorage {
        +models: dict
        +predictions: dict
    }

    Storage <|-- SQLiteStorage
    Storage <|-- MemoryStorage
```

**Storage Options:**

| Storage | Use Case | Persistence | Performance |
|---------|----------|-------------|-------------|
| `MemoryStorage` | Testing, development | No | Fast |
| `SQLiteStorage` | Production, single-node | Yes | Good |

### 4. Alert Manager

The alert manager handles routing, deduplication, and delivery of alerts.

```mermaid
sequenceDiagram
    participant D as Drift Detector
    participant A as Alert Manager
    participant C as Alert Channels
    participant U as User

    D->>A: Drift detected (CRITICAL)
    A->>A: Check deduplication

    alt Not Duplicate
        A->>A: Create Alert
        A->>C: Send to Slack
        A->>C: Send to Email
        A->>C: Send to PagerDuty
        C->>U: Notification received
        A->>A: Mark as sent (dedup window)
    else Duplicate
        A->>A: Skip (within dedup window)
    end
```

**Alert Channels:**

```mermaid
graph TB
    A[Alert Manager] --> B{Severity Routing}

    B -->|WARNING + CRITICAL| C[Slack]
    B -->|CRITICAL only| D[Email]
    B -->|CRITICAL only| E[PagerDuty]
    B -->|All| F[Webhook]
```

### 5. Python SDK

The SDK provides a convenient interface for ML pipelines.

```mermaid
graph LR
    subgraph "SDK Components"
        A[SentinelClient] --> B[Sync Operations]
        C[AsyncSentinelClient] --> D[Async Operations]
        E[@monitor_prediction] --> F[Decorator Pattern]
    end

    B --> G[REST API]
    D --> G
    F --> G
```

**SDK Usage Patterns:**

=== "Sync Client"
    ```python
    from sentinel.sdk.client import SentinelClient

    client = SentinelClient("http://localhost:8000")
    client.log_prediction(model_id, features, prediction)
    ```

=== "Async Client"
    ```python
    from sentinel.sdk.async_client import AsyncSentinelClient

    async with AsyncSentinelClient("http://localhost:8000") as client:
        await client.log_prediction(model_id, features, prediction)
    ```

=== "Decorator"
    ```python
    from sentinel.sdk.decorators import monitor_prediction

    @monitor_prediction(model_id="my-model")
    def predict(features):
        return model.predict(features)
    ```

## Data Flow

### Prediction Logging Flow

```mermaid
sequenceDiagram
    participant ML as ML Service
    participant SDK as Sentinel SDK
    participant API as REST API
    participant S as Storage
    participant D as Drift Detector

    ML->>SDK: log_prediction(features, pred)
    SDK->>API: POST /predictions
    API->>S: save_prediction()
    API-->>SDK: 200 OK

    Note over API,D: Async drift check (if configured)
    API->>S: get_predictions(limit=1000)
    API->>S: get_reference()
    API->>D: detect(reference, current)
    D-->>API: DriftResult
```

### Drift Detection Flow

```mermaid
sequenceDiagram
    participant U as User/Scheduler
    participant API as REST API
    participant S as Storage
    participant D as Drift Detector
    participant A as Alert Manager

    U->>API: GET /drift/{model_id}
    API->>S: get_reference(model_id)
    API->>S: get_predictions(model_id)
    API->>D: detect(reference, current)

    alt Drift Detected
        D-->>API: CRITICAL/WARNING
        API->>A: send_alert()
        A-->>U: Notification
    else No Drift
        D-->>API: NO_DRIFT
    end

    API-->>U: DriftReport
```

## Deployment Architecture

### Single Node Deployment

```mermaid
graph TB
    subgraph "Single Host"
        A[Uvicorn] --> B[FastAPI App]
        B --> C[SQLite]
        B --> D[Streamlit Dashboard]
    end

    E[ML Services] --> A
    F[Users] --> D
```

### Docker Compose Deployment

```mermaid
graph TB
    subgraph "Docker Network"
        A[sentinel-api] --> B[(SQLite Volume)]
        C[sentinel-dashboard] --> A
    end

    D[External Traffic] --> A
    D --> C
```

### Kubernetes Deployment

```mermaid
graph TB
    subgraph "Kubernetes Cluster"
        subgraph "Sentinel Namespace"
            A[API Deployment] --> B[Service]
            C[Dashboard Deployment] --> D[Service]
            A --> E[(PersistentVolume)]
        end

        F[Ingress] --> B
        F --> D
    end

    G[External] --> F
```

## Data Models

### Core Entities

```mermaid
erDiagram
    MODEL {
        string id PK
        string name
        string version
        json features
        string prediction_type
    }

    FEATURE {
        string name
        enum data_type
        json constraints
    }

    PREDICTION {
        string id PK
        string model_id FK
        json features
        any prediction
        array prediction_proba
        timestamp timestamp
    }

    REFERENCE {
        string model_id FK
        json data
        timestamp created_at
    }

    DRIFT_REPORT {
        string id PK
        string model_id FK
        enum status
        json feature_results
        timestamp timestamp
    }

    MODEL ||--o{ FEATURE : has
    MODEL ||--o{ PREDICTION : receives
    MODEL ||--o| REFERENCE : has
    MODEL ||--o{ DRIFT_REPORT : generates
```

## Performance Considerations

### Throughput

| Component | Throughput | Latency (p99) |
|-----------|------------|---------------|
| Prediction logging | ~10k/sec | < 10ms |
| Drift check | ~100/sec | < 100ms |
| Alert sending | ~50/sec | < 500ms |

### Scaling Strategies

1. **Horizontal API scaling** - Multiple API instances behind load balancer
2. **Async processing** - Background drift checks with message queue
3. **Read replicas** - For dashboard queries
4. **Caching** - Redis for reference data caching

## Security Architecture

```mermaid
graph TB
    subgraph "Security Layers"
        A[API Gateway] --> B[Rate Limiting]
        B --> C[Authentication]
        C --> D[Authorization]
        D --> E[Sentinel API]
    end

    F[Client] --> A

    subgraph "Data Protection"
        E --> G[Encrypted Storage]
        E --> H[Audit Logging]
    end
```

**Security Features:**

- API key authentication
- Rate limiting per client
- Input validation (Pydantic)
- SQL injection prevention (parameterized queries)
- Audit logging for compliance

## Integration Points

```mermaid
graph LR
    subgraph "Data Sources"
        A[Training Pipeline]
        B[Inference Service]
        C[Batch Jobs]
    end

    subgraph "Sentinel"
        D[REST API]
        E[SDK]
    end

    subgraph "Outputs"
        F[Slack]
        G[Email]
        H[PagerDuty]
        I[Grafana]
        J[Custom Webhook]
    end

    A --> E
    B --> E
    C --> D

    D --> F
    D --> G
    D --> H
    D --> I
    D --> J
```

## Enterprise Architecture

### LLM Monitoring Pipeline

```mermaid
sequenceDiagram
    participant LLM as LLM Service
    participant SDK as Sentinel SDK
    participant EMB as Embedding Provider
    participant API as REST API
    participant S as Storage
    participant D as Semantic Drift Detector
    participant A as Alert Manager

    LLM->>SDK: log_llm_prediction(prompt, response)
    SDK->>EMB: get_embeddings(prompt, response)
    EMB-->>SDK: Vector embeddings

    SDK->>API: POST /predictions (with embeddings)
    API->>S: save_prediction()
    API-->>SDK: 200 OK

    Note over API,D: Periodic semantic drift check
    API->>S: get_reference_embeddings()
    API->>S: get_recent_embeddings()
    API->>D: detect_semantic_drift(ref, current)

    D->>D: Compute centroid shift
    D->>D: Compute embedding dispersion
    D->>D: Compute cosine similarity distribution

    alt Semantic Drift Detected
        D-->>API: CRITICAL (style/content drift)
        API->>A: send_alert()
    end

    API-->>LLM: SemanticDriftReport
```

### Multitenancy Isolation Model

```mermaid
graph TB
    subgraph "API Gateway"
        A[Request] --> B{Tenant ID?}
        B --> C[TenantManager]
    end

    subgraph "Tenant Context"
        C --> D[Tenant A Context]
        C --> E[Tenant B Context]
        C --> F[Tenant C Context]
    end

    subgraph "Resource Isolation"
        D --> G[Models A]
        D --> H[Storage A]
        D --> I[Quotas A]

        E --> J[Models B]
        E --> K[Storage B]
        E --> L[Quotas B]

        F --> M[Models C]
        F --> N[Storage C]
        F --> O[Quotas C]
    end

    subgraph "RBAC Layer"
        P[Permission Check] --> Q{Role?}
        Q -->|Admin| R[Full Access]
        Q -->|Operator| S[Write Access]
        Q -->|Viewer| T[Read Access]
        Q -->|Model Owner| U[Model Access]
    end

    D --> P
    E --> P
    F --> P
```

### Automated Remediation Workflow

```mermaid
sequenceDiagram
    participant D as Drift Detector
    participant E as Remediation Engine
    participant T as Trigger Evaluator
    participant A as Action Handler
    participant N as Notification
    participant U as Approver

    D->>E: DriftReport (CRITICAL)

    E->>T: Evaluate triggers
    T->>T: Check DriftTrigger (score > 0.3)
    T->>T: Check AlertTrigger (count > 3)
    T-->>E: Triggered: update_reference rule

    alt Approval Required
        E->>N: Request approval
        N->>U: Slack notification
        U->>E: Approve

        E->>A: Execute actions
        A->>A: 1. Update reference data
        A->>A: 2. Send notification
        A-->>E: ActionResult (success)
    else Auto-approved (timeout)
        E->>A: Execute actions
    else No Approval Needed
        E->>A: Execute actions immediately
    end

    E->>N: Send completion notification
    E->>E: Start cooldown timer
```

### Compliance & Audit Architecture

```mermaid
flowchart TB
    subgraph "Event Sources"
        A[Model Operations] --> E
        B[Prediction Logging] --> E
        C[Drift Detection] --> E
        D[User Actions] --> E
    end

    E[AuditTrail] --> F{Event Filter}

    F -->|Enabled Type| G[Event Processing]
    F -->|Disabled Type| H[Skip]

    G --> I[Add Checksum]
    I --> J[Encrypt Sensitive Fields]
    J --> K[Batch Buffer]

    K -->|Buffer Full| L[Storage Writer]
    K -->|Flush Interval| L

    L --> M[(Primary Storage)]
    L --> N[(Backup Storage)]

    subgraph "Compliance Checking"
        O[ComplianceChecker] --> P{Framework}
        P -->|GDPR| Q[Privacy Checks]
        P -->|SOC2| R[Security Checks]
        P -->|HIPAA| S[Healthcare Checks]
        P -->|EU AI Act| T[AI Governance Checks]
    end

    M --> O
```

### Complete Data Flow with Enterprise Features

```mermaid
flowchart LR
    subgraph "Data Sources"
        A[ML Pipeline]
        B[LLM Service]
        C[Batch Jobs]
    end

    subgraph "SDK Layer"
        D[SentinelClient]
        E[AsyncSentinelClient]
        F[Framework Integrations]
    end

    subgraph "API Layer"
        G[REST API]
        H[Authentication]
        I[Rate Limiting]
    end

    subgraph "Core Engine"
        J[Storage]
        K[Drift Detectors]
        L[Semantic Detectors]
        M[Alert Manager]
    end

    subgraph "Enterprise Features"
        N[Remediation Engine]
        O[Audit Trail]
        P[Tenant Manager]
        Q[RBAC]
        R[Compliance Checker]
    end

    subgraph "Outputs"
        S[Slack]
        T[Email]
        U[PagerDuty]
        V[Webhook]
        W[Grafana]
    end

    A --> D
    B --> E
    C --> F

    D --> G
    E --> G
    F --> G

    G --> H
    H --> I
    I --> J
    I --> K
    I --> L

    K --> M
    L --> M
    K --> N
    L --> N

    M --> S
    M --> T
    M --> U
    M --> V

    J --> O
    G --> O
    O --> R

    G --> P
    P --> Q
```

## Extension Points

Sentinel provides several extension points for customization:

### Storage Backend

```python
from sentinel.storage.base import Storage

class CustomStorage(Storage):
    async def save_model(self, model: ModelConfig) -> ModelConfig:
        # Custom implementation
        pass

    async def get_model(self, model_id: str) -> ModelConfig | None:
        # Custom implementation
        pass
```

### Drift Detector

```python
from sentinel.drift.base import DriftDetector

class CustomDriftDetector(DriftDetector):
    @property
    def name(self) -> str:
        return "custom_detector"

    def detect(
        self,
        reference: np.ndarray,
        current: np.ndarray,
        feature_name: str,
    ) -> DriftResult:
        # Custom detection logic
        pass
```

### Alert Channel

```python
from sentinel.alerts.base import AlertChannel

class CustomAlertChannel(AlertChannel):
    async def send(self, alert: Alert) -> bool:
        # Custom sending logic
        pass
```

### Remediation Action Handler

```python
from sentinel.remediation.actions import ActionHandler

class CustomActionHandler(ActionHandler):
    @property
    def action_type(self) -> str:
        return "custom_action"

    async def execute(
        self,
        config: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        # Custom action implementation
        pass
```

## Next Steps

- [Getting Started](getting-started/installation.md) - Set up Sentinel
- [API Reference](api-reference/rest-api.md) - Detailed API documentation
- [Configuration](getting-started/configuration.md) - Configuration options
