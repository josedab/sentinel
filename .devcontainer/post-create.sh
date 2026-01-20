#!/bin/bash
set -e

echo "Setting up Sentinel ML Monitoring development environment..."

# Install package with all extras
echo "Installing package with all dependencies..."
pip install -e '.[all]'

# Install pre-commit hooks
echo "Installing pre-commit hooks..."
pre-commit install

# Create data directory if it doesn't exist
mkdir -p /workspaces/sentinel/data

# Initialize database
echo "Initializing database..."
python -c "from sentinel.storage.sqlite import SQLiteStorage; import asyncio; asyncio.run(SQLiteStorage('/workspaces/sentinel/data/sentinel.db').initialize())" 2>/dev/null || true

# Install git-cliff for changelog generation (if npm is available)
if command -v npm &> /dev/null; then
    echo "Installing git-cliff..."
    npm install -g git-cliff 2>/dev/null || echo "git-cliff installation skipped"
fi

echo ""
echo "Development environment setup complete!"
echo ""
echo "Quick start commands:"
echo "  make run-api        - Start the API server"
echo "  make run-dashboard  - Start the Streamlit dashboard"
echo "  make test           - Run tests"
echo "  make lint           - Run linting"
echo "  make docs-serve     - Serve documentation locally"
echo ""
