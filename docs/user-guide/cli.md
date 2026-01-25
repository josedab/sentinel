# Command Line Interface

Sentinel provides a powerful CLI tool for managing models, monitoring drift, and handling alerts from the terminal.

## Installation

Install the CLI with optional dependencies:

```bash
pip install sentinel-ml[cli]
```

## Configuration

### Initialize Configuration

The `init` command creates a configuration file at `~/.sentinel/config.yaml`:

```bash
# Interactive setup
sentinel init

# Non-interactive with options
sentinel init --api-url https://sentinel.example.com --api-key your-key --no-interactive
```

### View Configuration

```bash
# Show all configuration
sentinel config show

# Get a specific value
sentinel config get api_url
```

### Update Configuration

```bash
# Set a configuration value
sentinel config set api_url https://new-url.example.com
sentinel config set timeout 60
```

## Diagnostics

The `doctor` command checks connectivity and system health:

```bash
sentinel doctor
```

Output:
```
Checking Sentinel connectivity...
✓ API URL: http://localhost:8000
✓ API Health: healthy (v1.0.0)
✓ API Ready: true

Configuration:
  Config file: /home/user/.sentinel/config.yaml
  API URL: http://localhost:8000
  Timeout: 30.0s

All checks passed!
```

## Model Management

### List Models

```bash
# List all models
sentinel models list

# With pagination
sentinel models list --page 1 --page-size 20
```

Example output:
```
┏━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━┓
┃ ID        ┃ Name             ┃ Version ┃ Type           ┃ Features ┃ Created             ┃
┡━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━┩
│ abc123... │ fraud-detector   │ 1.0.0   │ classification │        5 │ 2024-01-15 10:30:00 │
│ def456... │ churn-predictor  │ 2.1.0   │ classification │        8 │ 2024-01-14 15:45:00 │
│ ghi789... │ price-forecaster │ 1.0.0   │ regression     │       12 │ 2024-01-12 09:00:00 │
└───────────┴──────────────────┴─────────┴────────────────┴──────────┴─────────────────────┘
```

### Get Model Details

```bash
sentinel models get <model-id>
```

Example output:
```
╭──────────────────── Model: fraud-detector ────────────────────╮
│ ID: abc123-def456-ghi789                                      │
│ Name: fraud-detector                                          │
│ Version: 1.0.0                                                │
│ Type: classification                                          │
│ Description: Credit card fraud detection model                │
│ Created: 2024-01-15 10:30:00                                  │
│ Updated: 2024-01-15 12:00:00                                  │
│                                                               │
│ Warning Threshold: 0.1                                        │
│ Critical Threshold: 0.2                                       │
╰───────────────────────────────────────────────────────────────╯

                         Features
┏━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━┳━━━━━━━━━━━━┳━━━━━━━━━━━━━━━┓
┃ Name                ┃ Type       ┃ Importance ┃ Description   ┃
┡━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━╇━━━━━━━━━━━━╇━━━━━━━━━━━━━━━┩
│ transaction_amount  │ numeric    │       0.35 │ Amount in USD │
│ merchant_category   │ categorical│       0.25 │ MCC code      │
│ time_since_last     │ numeric    │       0.20 │ Seconds       │
└─────────────────────┴────────────┴────────────┴───────────────┘
```

### Register a Model

```bash
sentinel models register \
  --name "new-model" \
  --version "1.0.0" \
  --type "classification" \
  --features '{"amount": "numeric", "category": "categorical"}'
```

### Delete a Model

```bash
sentinel models delete <model-id>

# With confirmation skip
sentinel models delete <model-id> --yes
```

## Drift Monitoring

### Check Drift Status

```bash
sentinel drift status <model-id>
```

Example output:
```
╭─────────────── Drift Status ───────────────╮
│ Status: WARNING                            │
│ Score: 0.1523                              │
│ Last Check: 2024-01-15 14:30:00            │
╰────────────────────────────────────────────╯

                 Feature Drift
┏━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━┓
┃ Feature            ┃ Score  ┃ Status   ┃ Detector ┃
┡━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━┩
│ transaction_amount │ 0.1821 │ WARNING  │ ks_test  │
│ merchant_category  │ 0.0912 │ OK       │ chi_sq   │
│ time_since_last    │ 0.0534 │ OK       │ ks_test  │
└────────────────────┴────────┴──────────┴──────────┘
```

### Trigger Drift Check

```bash
# Normal drift check
sentinel drift check <model-id>

# Force check (ignore cache)
sentinel drift check <model-id> --force
```

### View Drift History

```bash
sentinel drift history <model-id>

# With pagination
sentinel drift history <model-id> --page 1 --page-size 10
```

Example output:
```
                         Drift History
┏━━━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━┳━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━┓
┃ ID        ┃ Status   ┃ Score  ┃ Samples ┃ Drifted Features┃ Time                ┃
┡━━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━╇━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━┩
│ rep-123.. │ WARNING  │ 0.1523 │     500 │               1 │ 2024-01-15 14:30:00 │
│ rep-122.. │ OK       │ 0.0834 │     450 │               0 │ 2024-01-15 14:00:00 │
│ rep-121.. │ OK       │ 0.0721 │     400 │               0 │ 2024-01-15 13:30:00 │
└───────────┴──────────┴────────┴─────────┴─────────────────┴─────────────────────┘
```

## Alert Management

### List Alerts

```bash
# List all alerts
sentinel alerts list

# Unacknowledged only
sentinel alerts list --unacknowledged

# Filter by severity
sentinel alerts list --severity critical

# Filter by model
sentinel alerts list --model-id <model-id>
```

Example output:
```
                              Alerts
┏━━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━┓
┃ ID        ┃ Model     ┃ Severity ┃ Title                  ┃ Acknowledged   ┃ Time                ┃
┡━━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━┩
│ alrt-1... │ abc123... │ WARNING  │ Drift detected         │ No             │ 2024-01-15 14:30:00 │
│ alrt-2... │ def456... │ CRITICAL │ Critical drift level   │ No             │ 2024-01-15 13:00:00 │
│ alrt-3... │ abc123... │ INFO     │ Reference data updated │ Yes            │ 2024-01-14 10:00:00 │
└───────────┴───────────┴──────────┴────────────────────────┴────────────────┴─────────────────────┘
```

### Acknowledge Alerts

```bash
# Acknowledge a single alert
sentinel alerts ack <alert-id>

# With message
sentinel alerts ack <alert-id> --message "Investigating the issue"
```

### Alert Summary

```bash
sentinel alerts summary
```

Example output:
```
Alert Summary:
  Total: 15
  Unacknowledged: 5

  By Severity:
    Critical: 2 (1 unacknowledged)
    Warning: 8 (3 unacknowledged)
    Info: 5 (1 unacknowledged)
```

## Output Formats

The CLI supports multiple output formats:

```bash
# Table format (default)
sentinel models list

# JSON format
sentinel models list --output json

# YAML format
sentinel models list --output yaml
```

## Environment Variables

Configure the CLI via environment variables:

```bash
export SENTINEL_API_URL=https://sentinel.example.com
export SENTINEL_API_KEY=your-api-key
export SENTINEL_TIMEOUT=60
```

## Scripting Examples

### Check drift and alert if critical

```bash
#!/bin/bash

MODEL_ID="abc123-def456"

# Get drift status as JSON
STATUS=$(sentinel drift status $MODEL_ID --output json)

# Extract overall status
DRIFT_STATUS=$(echo $STATUS | jq -r '.overall_status')

if [ "$DRIFT_STATUS" == "critical" ]; then
    echo "Critical drift detected!"
    # Send alert to your monitoring system
    curl -X POST https://alerts.example.com/webhook \
        -d '{"model": "'$MODEL_ID'", "status": "critical"}'
fi
```

### Batch acknowledge alerts

```bash
#!/bin/bash

# Get all unacknowledged warning alerts
sentinel alerts list --unacknowledged --severity warning --output json | \
    jq -r '.[].id' | \
    while read ALERT_ID; do
        sentinel alerts ack $ALERT_ID --message "Auto-acknowledged by script"
    done
```

### Monitor multiple models

```bash
#!/bin/bash

MODELS=$(sentinel models list --output json | jq -r '.[].id')

for MODEL_ID in $MODELS; do
    echo "Checking model: $MODEL_ID"
    sentinel drift check $MODEL_ID
done
```
