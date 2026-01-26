# ADR-0012: Strict Type Checking with MyPy and Modern Python

## Status

Accepted

## Date

2024-01-20

## Context

Sentinel is a monitoring platform where correctness is critical:
- Incorrect drift calculations lead to missed or false alerts
- Type errors in production can cause monitoring blind spots
- Complex async code paths are prone to subtle bugs
- Multiple contributors need to understand and maintain the code

Python's dynamic typing enables rapid development but can hide bugs until runtime. Static type checking catches errors earlier but requires discipline and tooling investment.

### Requirements

- Catch type errors before production
- Document function contracts through types
- Enable IDE auto-completion and refactoring
- Maintain codebase consistency across contributors
- Support modern Python features

## Decision

We adopt **strict type checking with MyPy** and **modern Python 3.10+ syntax** throughout the codebase.

### MyPy Configuration

```toml
# pyproject.toml
[tool.mypy]
python_version = "3.10"
strict = true
warn_return_any = true
warn_unused_ignores = true
disallow_untyped_defs = true
disallow_incomplete_defs = true
check_untyped_defs = true
disallow_untyped_decorators = true
no_implicit_optional = true
warn_redundant_casts = true
warn_unused_configs = true
show_error_codes = true

# Per-module overrides for third-party libraries
[[tool.mypy.overrides]]
module = [
    "aiosqlite.*",
    "scipy.*",
    "sklearn.*",
]
ignore_missing_imports = true
```

### Type Annotation Standards

#### Modern Union Syntax

```python
# Good - Python 3.10+ syntax
def get_model(self, model_id: str) -> ModelConfig | None:
    ...

def process(self, data: list[dict[str, Any]]) -> list[Result]:
    ...

# Bad - Legacy typing module
from typing import Optional, List, Dict
def get_model(self, model_id: str) -> Optional[ModelConfig]:
    ...
```

#### Lowercase Generic Types

```python
# Good - Built-in generics (Python 3.9+)
features: list[str]
mapping: dict[str, float]
items: set[int]
data: tuple[str, int, float]

# Bad - typing module generics
from typing import List, Dict, Set, Tuple
features: List[str]
mapping: Dict[str, float]
```

#### Type Aliases for Clarity

```python
# sentinel/core/types.py
from typing import Any
import numpy as np
import numpy.typing as npt

# Semantic type aliases
FeatureValue = float | int | str | bool | None
FeatureArray = list[FeatureValue] | npt.NDArray[Any]
NumericArray = npt.NDArray[np.floating[Any]]
PredictionDict = dict[str, Any]
```

#### Complete Function Signatures

```python
# Good - All parameters and return type annotated
async def detect_drift(
    self,
    reference: NumericArray,
    current: NumericArray,
    feature_name: str,
    method: DetectionMethod = DetectionMethod.KS_TEST,
) -> DriftResult:
    ...

# Bad - Missing annotations
async def detect_drift(self, reference, current, feature_name, method=None):
    ...
```

### Ruff Linting Configuration

```toml
# pyproject.toml
[tool.ruff]
target-version = "py310"
line-length = 100

[tool.ruff.lint]
select = [
    "E",      # pycodestyle errors
    "F",      # Pyflakes
    "W",      # pycodestyle warnings
    "I",      # isort (import sorting)
    "N",      # pep8-naming
    "UP",     # pyupgrade (modern syntax)
    "B",      # flake8-bugbear
    "C4",     # flake8-comprehensions
    "SIM",    # flake8-simplify
    "ANN",    # flake8-annotations
    "S",      # flake8-bandit (security)
    "TCH",    # flake8-type-checking
    "PTH",    # flake8-use-pathlib
    "RUF",    # Ruff-specific rules
    "PERF",   # Performance linting
]

ignore = [
    "ANN101",  # Missing type annotation for self
    "ANN102",  # Missing type annotation for cls
    "S101",    # Use of assert (OK in tests)
]

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["S101", "ANN"]
```

### Key Lint Rules Enabled

| Rule Set | Purpose | Examples |
|----------|---------|----------|
| **ANN** | Annotation completeness | Missing return type, untyped parameters |
| **S** | Security | SQL injection, hardcoded passwords, unsafe YAML |
| **PERF** | Performance | Unnecessary list comprehensions, inefficient loops |
| **UP** | Modern syntax | dict() -> {}, typing.List -> list |
| **PTH** | Pathlib | os.path.join -> Path / |
| **B** | Bug prevention | Mutable default arguments, except bare |
| **SIM** | Simplification | Unnecessary else after return |

### Patterns for Complex Types

#### Protocols for Structural Typing

```python
from typing import Protocol, runtime_checkable

@runtime_checkable
class Detector(Protocol):
    """Protocol for drift detectors."""

    name: str
    supported_types: list[DataType]

    def detect(
        self,
        reference: NumericArray,
        current: NumericArray,
        feature_name: str,
    ) -> DriftResult:
        ...

# Any class implementing these methods/attributes satisfies the protocol
class CustomDetector:
    name = "custom"
    supported_types = [DataType.NUMERIC]

    def detect(self, reference, current, feature_name):
        # Implementation
        ...

# Type checker accepts this
detector: Detector = CustomDetector()
```

#### TypedDict for Structured Dicts

```python
from typing import TypedDict, NotRequired

class DriftConfig(TypedDict):
    warning_threshold: float
    critical_threshold: float
    method: NotRequired[str]  # Optional key
    window_size: NotRequired[int]

def configure_drift(config: DriftConfig) -> None:
    threshold = config["warning_threshold"]  # Type-safe access
```

#### Generic Classes

```python
from typing import Generic, TypeVar

T = TypeVar("T")

class Repository(Generic[T]):
    async def get(self, id: str) -> T | None:
        ...

    async def save(self, item: T) -> T:
        ...

class ModelRepository(Repository[ModelConfig]):
    async def get(self, id: str) -> ModelConfig | None:
        return await self.storage.get_model(id)
```

#### Callable Types

```python
from collections.abc import Callable, Awaitable

# Sync callback
NotificationHandler = Callable[[Alert], None]

# Async callback
AsyncNotificationHandler = Callable[[Alert], Awaitable[None]]

class AlertManager:
    def __init__(
        self,
        notification_handler: AsyncNotificationHandler | None = None,
    ):
        self._notify = notification_handler
```

### Testing Type Annotations

```python
# tests/test_types.py
from typing import reveal_type

def test_detector_returns_drift_result():
    detector = KSTestDetector()
    result = detector.detect(ref, cur, "feature")

    # MyPy verifies this at check time
    reveal_type(result)  # Revealed type is "DriftResult"

    # Runtime assertion
    assert isinstance(result, DriftResult)
```

### CI/CD Integration

```yaml
# .github/workflows/ci.yml
jobs:
  type-check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.10"
      - run: pip install mypy
      - run: mypy sentinel/

  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/ruff-action@v1
```

## Consequences

### Positive

- **Early bug detection**: Type errors caught at development time
- **Self-documenting**: Types serve as documentation
- **IDE support**: Better autocomplete, refactoring, navigation
- **Refactoring safety**: Type checker validates changes
- **Onboarding**: New contributors understand interfaces quickly
- **API stability**: Type signatures make contracts explicit

### Negative

- **Development overhead**: Writing type annotations takes time
- **Learning curve**: Advanced typing features are complex
- **Third-party gaps**: Some libraries lack type stubs
- **False positives**: Occasional need for `# type: ignore`
- **CI time**: Type checking adds to CI duration

### Mitigations

- **Gradual adoption**: Started with core modules, expanded over time
- **Type stubs**: Use typeshed and create stubs for missing libraries
- **Ignore judiciously**: Document why `# type: ignore` is needed
- **Pre-commit hooks**: Catch issues before CI

## Alternatives Considered

### No Static Type Checking

**Rejected** because:
- Bugs discovered late in production
- Refactoring is risky without type safety
- Poor IDE support for navigation

### Pyright Instead of MyPy

**Considered** because:
- Faster than MyPy
- Better VS Code integration
- More aggressive inference

**MyPy chosen** because:
- More mature ecosystem
- Better documentation
- Wider community adoption
- Can switch later if needed

### Runtime Type Checking (Pydantic Only)

**Rejected as sole solution** because:
- Only checks at runtime, not development time
- Doesn't cover internal functions
- No IDE integration for non-Pydantic code

**Combined approach**: Pydantic for external data, MyPy for internal code.

### TypeScript/Compiled Language

**Rejected** because:
- Python ecosystem for ML/data science
- Team expertise in Python
- Existing library compatibility

## Migration Guide

For contributors adding types to untyped code:

1. **Start with function signatures**
   ```python
   # Before
   def process(data):
       ...

   # After
   def process(data: list[dict[str, Any]]) -> ProcessResult:
       ...
   ```

2. **Add type aliases for complex types**
   ```python
   FeatureMap = dict[str, list[float]]

   def analyze(features: FeatureMap) -> AnalysisResult:
       ...
   ```

3. **Use `reveal_type()` to debug**
   ```python
   x = some_function()
   reveal_type(x)  # MyPy shows inferred type
   ```

4. **Handle optional with explicit checks**
   ```python
   def process(data: Data | None) -> Result:
       if data is None:
           return empty_result()
       # MyPy knows data is Data here
       return data.process()
   ```

## References

- [MyPy Documentation](https://mypy.readthedocs.io/)
- [Python Typing Documentation](https://docs.python.org/3/library/typing.html)
- [PEP 484 - Type Hints](https://peps.python.org/pep-0484/)
- [PEP 604 - Union Syntax](https://peps.python.org/pep-0604/)
- [Ruff Documentation](https://docs.astral.sh/ruff/)
