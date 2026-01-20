# ADR-0004: Pydantic V2 Adoption

## Status

Accepted

## Date

2024-01-15

## Context

Sentinel requires robust data validation and serialization for:
- API request/response models
- Configuration management
- Internal data structures (predictions, drift reports, etc.)
- SDK data transfer objects

Pydantic is the de facto standard for Python data validation. In July 2023, Pydantic V2 was released with significant improvements:
- 5-50x faster validation (Rust core)
- Stricter type checking
- Better JSON Schema support
- Improved error messages

However, V2 introduced breaking changes from V1.

## Decision

We adopt **Pydantic V2** exclusively with no V1 compatibility layer.

### Model Patterns

All data models use Pydantic V2 syntax:

```python
from pydantic import BaseModel, Field, ConfigDict

class Feature(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    data_type: DataType = Field(default=DataType.NUMERIC)
    importance: float = Field(default=0.0, ge=0.0, le=1.0)
```

### Key V2 Features Used

1. **`model_config` via `ConfigDict`**: Class-level configuration
2. **`model_dump()` / `model_validate()`**: Replace V1's `dict()` / `parse_obj()`
3. **Frozen models**: Immutable data structures where appropriate
4. **`field_validator`**: Function-based validators
5. **`model_validator`**: Cross-field validation

### Serialization

```python
# Serialize to dict
data = model.model_dump()

# Serialize to JSON
json_str = model.model_dump_json()

# Deserialize from dict
model = ModelClass.model_validate(data)

# Deserialize from JSON
model = ModelClass.model_validate_json(json_str)
```

### Integration with FastAPI

FastAPI natively supports Pydantic V2, enabling:
- Automatic request validation
- OpenAPI schema generation
- Response serialization

## Consequences

### Positive

- **Performance**: Dramatically faster validation (critical for high-volume predictions)
- **Type safety**: Better integration with type checkers (MyPy)
- **Future-proof**: Active development on V2, V1 in maintenance mode
- **Better errors**: More descriptive validation error messages

### Negative

- **V1 incompatibility**: Projects depending on Sentinel must use Pydantic V2
- **Learning curve**: Developers familiar with V1 need to learn new APIs
- **Ecosystem**: Some libraries may still require V1

## Migration Notes

For users migrating from Pydantic V1:

| V1 Syntax | V2 Syntax |
|-----------|-----------|
| `class Config:` | `model_config = ConfigDict(...)` |
| `.dict()` | `.model_dump()` |
| `.json()` | `.model_dump_json()` |
| `.parse_obj()` | `.model_validate()` |
| `@validator` | `@field_validator` |
| `@root_validator` | `@model_validator` |
| `Field(regex=...)` | `Field(pattern=...)` |

## Alternatives Considered

### Pydantic V1 with Migration Plan

**Rejected** because:
- V1 is in maintenance mode
- Would require breaking changes later
- V2's performance is compelling for our use case

### attrs + cattrs

**Rejected** because:
- Less ecosystem support
- No automatic JSON Schema generation
- Pydantic is FastAPI's native validation

### dataclasses + manual validation

**Rejected** because:
- Significant implementation effort
- No serialization support
- No automatic validation

### msgspec

**Considered for performance-critical paths** because:
- Even faster than Pydantic V2
- Lower memory usage
- Less feature-rich for validation

*Note: May use selectively for high-performance scenarios.*

## References

- [Pydantic V2 Migration Guide](https://docs.pydantic.dev/latest/migration/)
- [Pydantic V2 Release Notes](https://docs.pydantic.dev/latest/changelog/)
- [Pydantic Performance Benchmarks](https://docs.pydantic.dev/latest/concepts/performance/)
