.PHONY: install install-dev lint format test test-cov test-unit test-integration clean docs docs-serve help demo demo-up demo-down demo-monitoring go-test go-test-cov go-test-integration integration-test integration-test-all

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
	@echo "  go-test          Run Go SDK tests"
	@echo "  go-test-cov      Run Go SDK tests with coverage"
	@echo "  go-test-integration  Run Go SDK integration tests"
	@echo "  integration-test Run Python integration tests"
	@echo "  integration-test-all  Run all integration tests"
	@echo "  clean            Remove build artifacts"
	@echo "  docs             Build documentation"
	@echo "  docs-serve       Serve documentation locally"
	@echo "  demo             Start demo environment with sample data"
	@echo "  demo-up          Start demo environment"
	@echo "  demo-down        Stop demo environment"
	@echo "  demo-monitoring  Start demo with Prometheus + Grafana"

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

# Demo environment
demo: demo-up
	@echo "Demo environment started!"
	@echo "  API: http://localhost:8000"
	@echo "  Dashboard: http://localhost:8501"

demo-up:
	docker-compose --profile demo up -d
	@echo "Waiting for services to be ready..."
	@sleep 5

demo-down:
	docker-compose --profile demo --profile monitoring down

demo-monitoring:
	docker-compose --profile demo --profile monitoring up -d
	@echo "Demo environment with monitoring started!"
	@echo "  API: http://localhost:8000"
	@echo "  Dashboard: http://localhost:8501"
	@echo "  Prometheus: http://localhost:9090"
	@echo "  Grafana: http://localhost:3000 (admin/admin)"

# Go SDK testing
go-test:
	cd sdk/go && go test ./... -v

go-test-cov:
	cd sdk/go && go test ./... -v -cover

go-test-integration:
	cd sdk/go && go test -tags=integration ./... -v

# Integration tests
integration-test:
	pytest tests/integration/ -v

integration-test-all: integration-test go-test-integration
	@echo "All integration tests completed"
