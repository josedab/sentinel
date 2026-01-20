# Installation

## Requirements

- Python 3.9 or higher
- pip package manager

## Installation Options

### Basic Installation

Install the core package:

```bash
pip install sentinel-ml
```

### With Dashboard Support

Include Streamlit dashboard:

```bash
pip install sentinel-ml[dashboard]
```

### With Alerting Support

Include email and Slack integrations:

```bash
pip install sentinel-ml[alerts]
```

### Full Installation

Install everything including development tools:

```bash
pip install sentinel-ml[all]
```

## Development Installation

For contributing to Sentinel:

```bash
# Clone the repository
git clone https://github.com/sentinel-ml/sentinel.git
cd sentinel

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install with development dependencies
pip install -e ".[all]"

# Install pre-commit hooks
pre-commit install
```

## Verifying Installation

```bash
# Check version
python -c "import sentinel; print(sentinel.__version__)"

# Start the API server
sentinel-api

# In another terminal, check health
curl http://localhost:8000/health
```

## Next Steps

- [Quick Start Guide](quickstart.md) - Get up and running
- [Configuration](configuration.md) - Configure Sentinel for your environment
