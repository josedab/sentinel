.PHONY: install install-dev lint format test test-cov test-unit test-integration clean docs docs-serve help

# Default target
help:
	@echo "Sentinel ML Monitoring Platform"
	@echo ""
	@echo "Available targets:"
	@echo "  install          Install package in editable mode"
	@echo "  install-dev      Install package with all dev dependencies"
	@echo "  lint             Run linting checks (ruff, mypy)"
	@echo "  format           Format code with ruff"
	@echo "  test             Run all tests"
	@echo "  test-cov         Run tests with coverage report"
	@echo "  test-unit        Run unit tests only"
	@echo "  test-integration Run integration tests only"
	@echo "  clean            Remove build artifacts"
	@echo "  docs             Build documentation"
	@echo "  docs-serve       Serve documentation locally"

# Installation
install:
	pip install -e .

install-dev:
	pip install -e ".[all]"
	pre-commit install

# Linting and formatting
lint:
	ruff check sentinel tests
	ruff format --check sentinel tests
	mypy sentinel

format:
	ruff check --fix sentinel tests
	ruff format sentinel tests

# Testing
test:
	pytest tests/ -v

test-cov:
	pytest tests/ --cov=sentinel --cov-report=html --cov-report=term-missing -v
	@echo "Coverage report generated in htmlcov/index.html"

test-unit:
	pytest tests/unit/ -v

test-integration:
	pytest tests/integration/ -v

# Documentation
docs:
	mkdocs build

docs-serve:
	mkdocs serve

# Cleaning
clean:
	rm -rf build/
	rm -rf dist/
	rm -rf *.egg-info/
	rm -rf .pytest_cache/
	rm -rf .mypy_cache/
	rm -rf .ruff_cache/
	rm -rf htmlcov/
	rm -rf .coverage
	rm -rf coverage.xml
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true

# Development utilities
run-api:
	python -m sentinel.api.app

run-dashboard:
	streamlit run sentinel/dashboard/app.py
