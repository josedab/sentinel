---
sidebar_position: 1
title: Contributing
description: How to contribute to Sentinel.
---

# Contributing to Sentinel

Thank you for your interest in contributing to Sentinel! This guide will help you get started.

## Ways to Contribute

### 1. Report Bugs

Found a bug? Open a [GitHub Issue](https://github.com/sentinel-ml/sentinel/issues/new?template=bug_report.md) with:

- Clear description of the problem
- Steps to reproduce
- Expected vs actual behavior
- Sentinel version and environment details

### 2. Suggest Features

Have an idea? Open a [GitHub Discussion](https://github.com/sentinel-ml/sentinel/discussions/new?category=ideas) first to discuss before implementing.

### 3. Improve Documentation

Documentation improvements are always welcome:

- Fix typos or unclear wording
- Add examples
- Improve API reference
- Translate content

### 4. Submit Code

Fix bugs, add features, or improve performance. See the development workflow below.

## Development Setup

### Prerequisites

- Python 3.10+
- Node.js 18+ (for documentation site)
- Git
- Docker (optional, for integration tests)

### Clone and Install

```bash
# Clone the repository
git clone https://github.com/sentinel-ml/sentinel.git
cd sentinel

# Create virtual environment
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install in development mode with all extras
pip install -e ".[dev,all]"

# Install pre-commit hooks
pre-commit install
```

### Verify Setup

```bash
# Run tests
make test

# Run linting
make lint

# Run type checking
make typecheck

# Start API server
make run-api
```

## Development Workflow

### 1. Create a Branch

```bash
# Update main
git checkout main
git pull origin main

# Create feature branch
git checkout -b feature/your-feature-name
# Or for bugs: git checkout -b fix/bug-description
```

### 2. Make Changes

Follow these guidelines:

#### Code Style

- **Formatter:** Ruff (100 char line length)
- **Linter:** Ruff with extended rules
- **Type hints:** Required for all public functions
- **Docstrings:** Google style

```python
def detect_drift(
    reference_data: npt.NDArray[Any],
    current_data: npt.NDArray[Any],
    feature_name: str,
) -> DriftResult:
    """Detect drift between reference and current data.

    Args:
        reference_data: Reference distribution samples.
        current_data: Current distribution samples.
        feature_name: Name of the feature being analyzed.

    Returns:
        DriftResult containing drift score and status.

    Raises:
        InsufficientDataError: If either dataset has too few samples.
    """
    ...
```

#### Testing

- Write tests for new functionality
- Maintain or improve code coverage
- Use fixtures from `tests/conftest.py`

```python
# Example test
@pytest.mark.asyncio
async def test_drift_detection(sqlite_storage, sample_model_config):
    """Test drift detection with known drift."""
    # Arrange
    detector = KSTestDetector()
    reference = np.random.normal(0, 1, 1000)
    current = np.random.normal(0.5, 1, 1000)  # Shifted mean

    # Act
    result = detector.detect(reference, current, "test_feature")

    # Assert
    assert result.drift_detected
    assert result.drift_score > 0.1
```

### 3. Run Quality Checks

```bash
# Format code
make format

# Run all checks
make lint
make typecheck
make test

# Or run everything
make check
```

### 4. Commit Changes

Use [Conventional Commits](https://www.conventionalcommits.org/) format:

```bash
# Format: <type>(<scope>): <description>

# Examples:
git commit -m "feat(drift): add Jensen-Shannon divergence detector"
git commit -m "fix(api): handle missing reference data gracefully"
git commit -m "docs(sdk): add async client examples"
git commit -m "test(storage): add PostgreSQL integration tests"
git commit -m "refactor(monitor): extract common validation logic"
```

**Types:** `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `chore`

### 5. Push and Create PR

```bash
# Push branch
git push origin feature/your-feature-name
```

Then create a Pull Request on GitHub with:

- Clear title (follows commit convention)
- Description of changes
- Link to related issue (if applicable)
- Screenshots/examples (if UI changes)

## Pull Request Guidelines

### Before Submitting

- [ ] All tests pass (`make test`)
- [ ] Code is formatted (`make format`)
- [ ] Linting passes (`make lint`)
- [ ] Type checking passes (`make typecheck`)
- [ ] Documentation updated (if needed)
- [ ] Changelog entry added (for user-facing changes)

### PR Description Template

```markdown
## Summary
Brief description of the changes.

## Changes
- Change 1
- Change 2

## Testing
How were these changes tested?

## Related Issues
Fixes #123
```

### Review Process

1. Automated checks run (CI, linting, tests)
2. Maintainer reviews code
3. Address feedback with new commits
4. Maintainer approves and merges

## Project Structure

```
sentinel/
├── sentinel/                # Main package
│   ├── core/               # Data structures, types, config
│   ├── drift/              # Drift detection algorithms
│   ├── monitor/            # Monitoring components
│   ├── storage/            # Storage backends
│   ├── api/                # FastAPI application
│   ├── sdk/                # Python SDK
│   ├── alerts/             # Alerting system
│   └── dashboard/          # Streamlit dashboard
├── tests/
│   ├── unit/               # Unit tests
│   ├── integration/        # Integration tests
│   └── property/           # Property-based tests
├── docs/                   # MkDocs documentation source
├── website/                # Docusaurus website
└── examples/               # Usage examples
```

## Testing

### Test Categories

```bash
# Unit tests only
make test-unit

# Integration tests (requires Docker)
make test-integration

# Property-based tests
pytest tests/property/

# With coverage
make test-cov
```

### Writing Tests

```python
# Use fixtures from conftest.py
def test_example(sample_model_config, reference_numeric_data):
    ...

# Mark async tests
@pytest.mark.asyncio
async def test_async_example():
    ...

# Mark slow tests
@pytest.mark.slow
def test_slow_example():
    ...

# Mark integration tests
@pytest.mark.integration
def test_integration_example():
    ...
```

## Documentation

### Local Development

```bash
# Website (Docusaurus)
cd website
npm install
npm start
# Opens http://localhost:3000

# API docs (MkDocs)
cd docs
mkdocs serve
# Opens http://localhost:8000
```

### Adding Documentation

1. **Concepts:** `website/docs/core-concepts/`
2. **Guides:** `website/docs/guides/`
3. **API Reference:** `website/docs/api-reference/`
4. **SDK Reference:** `website/docs/sdks/`

## Getting Help

- **Questions:** [GitHub Discussions](https://github.com/sentinel-ml/sentinel/discussions)
- **Chat:** [Discord](https://discord.gg/sentinel-ml)
- **Bugs:** [GitHub Issues](https://github.com/sentinel-ml/sentinel/issues)

## Recognition

Contributors are recognized in:

- GitHub contributors list
- Release notes
- README acknowledgments

Thank you for contributing to Sentinel!
