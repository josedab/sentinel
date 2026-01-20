# ADR-0005: FastAPI for REST API

## Status

Accepted

## Date

2024-01-15

## Context

Sentinel requires a REST API for:
- Model registration and management
- Prediction logging (high-volume endpoint)
- Drift status queries
- Alert management
- Health checks and metrics

Requirements for the API framework:
- High performance for prediction logging
- Automatic OpenAPI documentation
- Type-safe request/response handling
- Async support for non-blocking I/O
- Easy to test and maintain

## Decision

We use **FastAPI** as our REST API framework.

### API Structure

```
sentinel/api/
├── app.py              # FastAPI application factory
├── dependencies.py     # Dependency injection
└── routes/
    ├── health.py       # Health and readiness
    ├── models.py       # Model CRUD
    ├── predictions.py  # Prediction logging
    ├── drift.py        # Drift detection
    └── alerts.py       # Alert management
```

### Application Factory Pattern

```python
def create_app(config: SentinelConfig | None = None) -> FastAPI:
    app = FastAPI(
        title="Sentinel ML Monitoring API",
        version="0.1.0",
        lifespan=lifespan,
    )

    # Register routers
    app.include_router(health_router)
    app.include_router(models_router, prefix="/models", tags=["models"])
    # ...

    return app
```

### Dependency Injection

FastAPI's dependency injection is used for:
- Storage backend access
- Configuration
- Authentication (optional API key)

```python
async def get_storage() -> Storage:
    return _storage_instance

@router.get("/models/{model_id}")
async def get_model(
    model_id: str,
    storage: Storage = Depends(get_storage),
) -> ModelConfig:
    # ...
```

### Key FastAPI Features Used

1. **Automatic validation**: Request bodies validated via Pydantic
2. **OpenAPI docs**: Auto-generated at `/docs` and `/redoc`
3. **Lifespan events**: Database initialization and cleanup
4. **Middleware**: CORS, request logging
5. **Async handlers**: Non-blocking I/O for all endpoints

## Consequences

### Positive

- **Performance**: One of the fastest Python web frameworks
- **Developer experience**: Excellent IDE support and type hints
- **Documentation**: Automatic OpenAPI with Swagger UI
- **Pydantic integration**: Native support for our data models
- **Testing**: Easy to test with TestClient

### Negative

- **Dependency**: Adds FastAPI, Starlette, uvicorn to requirements
- **Learning curve**: Developers unfamiliar with async Python
- **Debugging**: Async stack traces can be harder to read

## API Design Decisions

### Versioning

API versioning strategy:
- Version in URL path when breaking changes occur: `/v1/models`
- Currently unversioned (pre-1.0)
- Headers indicate version for clients

### Error Responses

Consistent error format:

```json
{
  "detail": "Model not found",
  "error_code": "MODEL_NOT_FOUND",
  "model_id": "abc123"
}
```

### Pagination

List endpoints use cursor-based pagination:

```json
{
  "items": [...],
  "total": 150,
  "page": 1,
  "page_size": 50
}
```

## Alternatives Considered

### Flask

**Rejected** because:
- Synchronous by default
- No built-in validation
- Manual OpenAPI generation

### Django REST Framework

**Rejected** because:
- Heavy for our use case
- Tied to Django ORM
- Slower than FastAPI

### Starlette (without FastAPI)

**Considered** because:
- Lighter weight
- FastAPI is built on Starlette

**Rejected** because:
- Loses automatic validation
- No OpenAPI generation
- FastAPI adds minimal overhead

### gRPC

**Considered for internal services** because:
- Better performance for internal calls
- Strong typing with Protocol Buffers
- Bi-directional streaming

**Rejected for public API** because:
- REST more accessible for integrations
- Better tooling for debugging
- May add gRPC as optional in future

## References

- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [FastAPI Performance](https://www.techempower.com/benchmarks/)
- [OpenAPI Specification](https://swagger.io/specification/)
