# Sentinel ML Monitoring Platform - Command Runner
# https://github.com/casey/just

# Default recipe to display help
default:
    @just --list

# =============================================================================
# Installation
# =============================================================================

# Install package in editable mode
install:
    pip install -e .

# Install package with all development dependencies
install-dev:
    pip install -e ".[all]"
    pre-commit install

# Install only documentation dependencies
install-docs:
    pip install -e ".[docs]"

# =============================================================================
# Code Quality
# =============================================================================

# Run all linting checks
lint:
    ruff check sentinel tests
    ruff format --check sentinel tests
    mypy sentinel

# Format code with ruff
format:
    ruff check --fix sentinel tests
    ruff format sentinel tests

# Run security checks
security:
    bandit -r sentinel/ -c pyproject.toml
    pip-audit

# =============================================================================
# Testing
# =============================================================================

# Run all tests
test:
    pytest tests/ -v

# Run tests with coverage report
test-cov:
    pytest tests/ --cov=sentinel --cov-report=html --cov-report=term-missing -v
    @echo "Coverage report generated in htmlcov/index.html"

# Run only unit tests
test-unit:
    pytest tests/unit/ -v

# Run only integration tests
test-integration:
    pytest tests/integration/ -v

# Run property-based tests
test-property:
    pytest tests/property/ -v --hypothesis-show-statistics

# Run tests matching a pattern
test-match pattern:
    pytest tests/ -v -k "{{pattern}}"

# Run benchmarks
bench:
    pytest benchmarks/ --benchmark-only

# Run mutation testing
mutation:
    mutmut run --paths-to-mutate=sentinel/drift/
    mutmut results

# =============================================================================
# Documentation
# =============================================================================

# Build documentation
docs:
    mkdocs build

# Serve documentation locally with live reload
docs-serve:
    mkdocs serve

# Deploy documentation to GitHub Pages
docs-deploy:
    mkdocs gh-deploy --force

# =============================================================================
# Running Services
# =============================================================================

# Run the API server
run-api:
    python -m sentinel.api.app

# Run the dashboard
run-dashboard:
    streamlit run sentinel/dashboard/app.py

# Run API server with auto-reload (development)
run-api-dev:
    uvicorn sentinel.api.app:app --reload --host 0.0.0.0 --port 8000

# =============================================================================
# Docker
# =============================================================================

# Build Docker images
docker-build:
    docker build -t sentinel:latest --target production .
    docker build -t sentinel:dashboard --target dashboard .

# Run API in Docker
docker-run:
    docker run -p 8000:8000 -v sentinel-data:/app/data sentinel:latest

# Run all services with docker-compose
docker-up:
    docker-compose up -d

# Stop all docker-compose services
docker-down:
    docker-compose down

# View docker-compose logs
docker-logs:
    docker-compose logs -f

# =============================================================================
# Development Utilities
# =============================================================================

# Clean build artifacts
clean:
    rm -rf build/ dist/ *.egg-info/
    rm -rf .pytest_cache/ .mypy_cache/ .ruff_cache/
    rm -rf htmlcov/ .coverage coverage.xml
    find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
    find . -type f -name "*.pyc" -delete 2>/dev/null || true

# Deep clean including data files
clean-all: clean
    rm -rf data/ *.db *.sqlite

# Update all dependencies
update-deps:
    pip install --upgrade pip
    pip install -e ".[all]" --upgrade

# Run pre-commit on all files
pre-commit:
    pre-commit run --all-files

# Generate requirements.txt from pyproject.toml
freeze:
    pip freeze > requirements.txt

# Check for outdated dependencies
outdated:
    pip list --outdated

# =============================================================================
# Release
# =============================================================================

# Build distribution packages
build:
    python -m build
    twine check dist/*

# Publish to PyPI (requires credentials)
publish: build
    twine upload dist/*

# Publish to Test PyPI
publish-test: build
    twine upload --repository testpypi dist/*
