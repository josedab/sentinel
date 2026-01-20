# Contributing to Sentinel

Thank you for your interest in contributing to Sentinel! This document provides guidelines and instructions for contributing.

## Table of Contents

- [Code of Conduct](#code-of-conduct)
- [Getting Started](#getting-started)
- [Development Setup](#development-setup)
- [Code Style](#code-style)
- [Testing](#testing)
- [Submitting Changes](#submitting-changes)
- [Commit Messages](#commit-messages)
- [Pull Request Process](#pull-request-process)

## Code of Conduct

By participating in this project, you agree to maintain a respectful and inclusive environment for everyone.

## Getting Started

1. Fork the repository on GitHub
2. Clone your fork locally:
   ```bash
   git clone https://github.com/YOUR_USERNAME/sentinel.git
   cd sentinel
   ```
3. Add the upstream repository:
   ```bash
   git remote add upstream https://github.com/sentinel-ml/sentinel.git
   ```

## Development Setup

### Prerequisites

- Python 3.9 or higher
- pip or uv for package management

### Installation

1. Create a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

2. Install the package with all development dependencies:
   ```bash
   pip install -e ".[all]"
   ```

3. Install pre-commit hooks:
   ```bash
   pre-commit install
   ```

4. Verify your setup:
   ```bash
   make lint
   make test
   ```

## Code Style

We use the following tools to maintain code quality:

### Ruff

Ruff is used for both linting and formatting. Configuration is in `pyproject.toml`.

```bash
# Check linting
ruff check sentinel tests

# Fix auto-fixable issues
ruff check --fix sentinel tests

# Format code
ruff format sentinel tests
```

### MyPy

We use MyPy with strict mode enabled for type checking.

```bash
mypy sentinel
```

### Docstrings

Use Google-style docstrings for all public functions, classes, and methods:

```python
def calculate_psi(
    reference: np.ndarray,
    current: np.ndarray,
    n_bins: int = 10,
) -> float:
    """Calculate Population Stability Index between two distributions.

    Args:
        reference: Reference distribution values.
        current: Current distribution values.
        n_bins: Number of bins for discretization.

    Returns:
        PSI score. Values > 0.2 typically indicate significant drift.

    Raises:
        ValueError: If arrays are empty or have incompatible shapes.

    Example:
        >>> ref = np.array([1, 2, 3, 4, 5])
        >>> cur = np.array([1, 2, 3, 4, 6])
        >>> psi = calculate_psi(ref, cur)
    """
```

### Type Hints

All code should be fully typed. Use modern Python typing syntax:

```python
# Good
def process(items: list[str]) -> dict[str, int]:
    ...

# Avoid (older syntax)
from typing import List, Dict
def process(items: List[str]) -> Dict[str, int]:
    ...
```

## Testing

### Running Tests

```bash
# Run all tests
make test

# Run with coverage
make test-cov

# Run only unit tests
make test-unit

# Run only integration tests
make test-integration

# Run specific test file
pytest tests/unit/test_drift/test_psi.py -v
```

### Writing Tests

- Place unit tests in `tests/unit/`
- Place integration tests in `tests/integration/`
- Use pytest fixtures from `tests/conftest.py`
- Aim for >90% coverage for new code

Example test structure:

```python
import pytest
from sentinel.drift import PSIDetector


class TestPSIDetector:
    """Tests for PSI drift detector."""

    def test_no_drift_with_identical_distributions(
        self,
        reference_numeric_data: np.ndarray,
    ) -> None:
        """PSI should be ~0 for identical distributions."""
        detector = PSIDetector()
        result = detector.detect(
            reference=reference_numeric_data,
            current=reference_numeric_data,
            feature_name="test_feature",
        )
        assert result.score < 0.01
        assert not result.is_drifted

    @pytest.mark.asyncio
    async def test_async_detection(self, ...) -> None:
        """Test async detection method."""
        ...
```

## Submitting Changes

### Before Submitting

1. Ensure all tests pass:
   ```bash
   make test
   ```

2. Ensure code passes linting:
   ```bash
   make lint
   ```

3. Run pre-commit hooks:
   ```bash
   pre-commit run --all-files
   ```

### Commit Messages

We follow the [Conventional Commits](https://www.conventionalcommits.org/) specification:

```
<type>(<scope>): <description>

[optional body]

[optional footer(s)]
```

Types:
- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation changes
- `style`: Code style changes (formatting, no logic change)
- `refactor`: Code refactoring
- `perf`: Performance improvements
- `test`: Adding or modifying tests
- `chore`: Maintenance tasks

Examples:
```
feat(drift): add Wasserstein distance detector

fix(api): handle empty prediction batch gracefully

docs(readme): add configuration examples

test(alerts): add Slack channel unit tests
```

## Pull Request Process

1. **Create a branch** from `main`:
   ```bash
   git checkout -b feat/my-feature
   ```

2. **Make your changes** following the code style guidelines

3. **Write tests** for new functionality

4. **Update documentation** if needed

5. **Push your branch** and create a Pull Request

6. **Fill out the PR template** completely

7. **Address review feedback** promptly

### PR Requirements

- All CI checks must pass
- Code coverage should not decrease
- At least one maintainer approval required
- PR title should follow commit message conventions

## Questions?

If you have questions, feel free to:
- Open a GitHub Discussion
- Comment on a related issue
- Reach out to maintainers

Thank you for contributing to Sentinel!
