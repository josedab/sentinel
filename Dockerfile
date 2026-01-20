# Sentinel ML Monitoring Platform
# Multi-stage Dockerfile for optimized production image

# =============================================================================
# Build stage
# =============================================================================
FROM python:3.11-slim as builder

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY pyproject.toml README.md ./
RUN pip install --no-cache-dir build && \
    pip wheel --no-cache-dir --wheel-dir=/app/wheels -e .

# =============================================================================
# Production stage - API
# =============================================================================
FROM python:3.11-slim as production

LABEL maintainer="Sentinel Team"
LABEL description="Sentinel ML Monitoring Platform"
LABEL version="0.1.0"

WORKDIR /app

# Install runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy wheels and install
COPY --from=builder /app/wheels /wheels
RUN pip install --no-cache-dir /wheels/* && rm -rf /wheels

# Copy application code
COPY sentinel/ ./sentinel/

# Create non-root user
RUN useradd --create-home --shell /bin/bash sentinel && \
    mkdir -p /app/data && \
    chown -R sentinel:sentinel /app

USER sentinel

# Environment variables
ENV SENTINEL_API_HOST=0.0.0.0
ENV SENTINEL_API_PORT=8000
ENV SENTINEL_STORAGE_SQLITE_PATH=/app/data/sentinel.db
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

EXPOSE 8000

CMD ["python", "-m", "sentinel.api.app"]

# =============================================================================
# Dashboard stage
# =============================================================================
FROM production as dashboard

# Dashboard uses different port
ENV STREAMLIT_SERVER_PORT=8501
ENV STREAMLIT_SERVER_ADDRESS=0.0.0.0
ENV STREAMLIT_SERVER_HEADLESS=true

EXPOSE 8501

HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8501/_stcore/health || exit 1

CMD ["python", "-m", "streamlit", "run", "sentinel/dashboard/app.py"]

# =============================================================================
# Development stage
# =============================================================================
FROM python:3.11-slim as development

WORKDIR /app

# Install development dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    git \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy project files
COPY pyproject.toml README.md ./
COPY sentinel/ ./sentinel/
COPY tests/ ./tests/
COPY examples/ ./examples/

# Install all dependencies including dev
RUN pip install --no-cache-dir -e ".[all]"

# Create non-root user
RUN useradd --create-home --shell /bin/bash sentinel && \
    chown -R sentinel:sentinel /app

USER sentinel

ENV PYTHONUNBUFFERED=1

CMD ["bash"]
