# Demo data seeder image
FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY pyproject.toml .
RUN pip install --no-cache-dir httpx

# Copy demo module
COPY demo/ ./demo/

# Run seeder
ENTRYPOINT ["python", "-m", "demo.seed_data"]
CMD ["--api-url", "http://api:8000"]
