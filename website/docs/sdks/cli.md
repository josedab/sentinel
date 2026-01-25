---
sidebar_position: 3
title: CLI
description: Command-line interface for Sentinel operations.
---

# CLI Reference

The Sentinel CLI provides commands for managing models, checking drift, and handling alerts.

## Installation

```bash
pip install sentinel-ml[cli]
```

## Configuration

### Initialize

```bash
sentinel init
```

Interactive setup prompts for:
- API URL (default: http://localhost:8000)
- API key (optional)

### From Options

```bash
sentinel init --api-url http://localhost:8000 --api-key your-key
```

### Configuration File

Config stored at `~/.sentinel/config.yaml`:

```yaml
api_url: http://localhost:8000
api_key: your-api-key
default_output: table
```

### Environment Variables

```bash
export SENTINEL_API_URL=http://localhost:8000
export SENTINEL_API_KEY=your-key
```

## Health Check

```bash
# Check connectivity
sentinel doctor
```

Output:
```
Sentinel Health Check
=====================
API URL: http://localhost:8000
✓ API is reachable
✓ Authentication successful
✓ Database connected
✓ Metrics endpoint available

All checks passed!
```

## Models

### List Models

```bash
sentinel models list
```

Options:
```bash
sentinel models list --limit 20
sentinel models list --output json
sentinel models list --output table  # default
```

### Get Model Details

```bash
sentinel models get <model-id>
sentinel models get abc123
```

### Register Model

```bash
sentinel models register \
  --name "my-model" \
  --version "1.0.0" \
  --features "age:numeric,income:numeric,category:categorical"
```

### Delete Model

```bash
sentinel models delete <model-id>
sentinel models delete abc123 --force  # skip confirmation
```

## Drift

### Check Status

```bash
sentinel drift status <model-id>
```

Output:
```
Model: fraud-detector (abc123)
Status: warning
Overall Score: 0.1523

Feature Drift:
  amount           0.1842  warning
  merchant_category 0.0521  no_drift
  hour             0.0312  no_drift

Last Check: 2024-01-15 10:30:00
```

### Trigger Check

```bash
sentinel drift check <model-id>
```

### View History

```bash
sentinel drift history <model-id>
sentinel drift history <model-id> --limit 20
```

Output:
```
Timestamp            Status    Score
2024-01-15 10:30:00  warning   0.1523
2024-01-15 10:00:00  no_drift  0.0823
2024-01-15 09:30:00  no_drift  0.0712
```

## Alerts

### List Alerts

```bash
# All alerts
sentinel alerts list

# Unacknowledged only
sentinel alerts list --unacknowledged

# Filter by severity
sentinel alerts list --severity critical

# Filter by model
sentinel alerts list --model-id abc123
```

### Acknowledge Alert

```bash
sentinel alerts ack <alert-id>
sentinel alerts ack alert-123 --note "Investigated - seasonal drift"
```

### Alert Summary

```bash
sentinel alerts summary
```

Output:
```
Alert Summary
=============
Total:          15
Unacknowledged: 3

By Severity:
  critical: 2
  warning:  8
  info:     5

Recent (24h):   5
```

### Test Alerts

```bash
sentinel alerts test --model-id abc123
sentinel alerts test --model-id abc123 --severity warning
```

## Configuration Commands

### Show Configuration

```bash
sentinel config show
```

### Get Value

```bash
sentinel config get api_url
sentinel config get api_key
```

### Set Value

```bash
sentinel config set api_url http://new-url:8000
sentinel config set default_output json
```

## Global Options

Available on all commands:

```bash
--api-url URL       Override API URL
--api-key KEY       Override API key
--output FORMAT     Output format (table, json, yaml)
--verbose           Enable verbose output
--help              Show help
```

## Output Formats

### Table (Default)

```bash
sentinel models list --output table
```

```
ID        Name            Version  Status    Score
abc123    fraud-detector  1.0.0    warning   0.1523
def456    churn-model     2.1.0    no_drift  0.0421
```

### JSON

```bash
sentinel models list --output json
```

```json
[
  {
    "id": "abc123",
    "name": "fraud-detector",
    "version": "1.0.0",
    "status": "warning",
    "score": 0.1523
  }
]
```

### YAML

```bash
sentinel models list --output yaml
```

```yaml
- id: abc123
  name: fraud-detector
  version: 1.0.0
  status: warning
  score: 0.1523
```

## Scripting

### Exit Codes

| Code | Meaning |
|------|---------|
| 0 | Success |
| 1 | General error |
| 2 | Connection error |
| 3 | Authentication error |
| 4 | Not found |

### Example Script

```bash
#!/bin/bash

# Check drift and alert if critical
status=$(sentinel drift status abc123 --output json | jq -r '.status')

if [ "$status" == "critical" ]; then
    echo "Critical drift detected!"
    # Send notification
    curl -X POST https://slack.webhook/... -d '{"text":"Critical drift!"}'
    exit 1
fi
```

### Piping

```bash
# Get all critical alerts as JSON
sentinel alerts list --severity critical --output json | jq '.[] | .model_id'

# Count unacknowledged alerts
sentinel alerts list --unacknowledged --output json | jq 'length'
```

## Tab Completion

### Bash

```bash
# Add to ~/.bashrc
eval "$(_SENTINEL_COMPLETE=bash_source sentinel)"
```

### Zsh

```bash
# Add to ~/.zshrc
eval "$(_SENTINEL_COMPLETE=zsh_source sentinel)"
```

### Fish

```bash
# Add to ~/.config/fish/completions/sentinel.fish
_SENTINEL_COMPLETE=fish_source sentinel | source
```

## Common Workflows

### Daily Check

```bash
#!/bin/bash
# daily-check.sh

echo "Sentinel Daily Report"
echo "===================="
date

echo ""
echo "Models with Drift:"
sentinel models list --output json | \
  jq -r '.[] | select(.status != "no_drift") | "\(.name): \(.status)"'

echo ""
echo "Unacknowledged Alerts:"
sentinel alerts list --unacknowledged --output json | \
  jq -r '.[] | "[\(.severity)] \(.title)"'

echo ""
echo "Summary:"
sentinel alerts summary
```

### CI/CD Integration

```bash
# In your pipeline
- name: Check Drift
  run: |
    status=$(sentinel drift status $MODEL_ID --output json | jq -r '.status')
    if [ "$status" == "critical" ]; then
      echo "::error::Critical drift detected"
      exit 1
    fi
```

### Monitoring Script

```bash
#!/bin/bash
# monitor.sh - Run periodically via cron

MODELS=$(sentinel models list --output json | jq -r '.[].id')

for model in $MODELS; do
    sentinel drift check $model
done

# Check for new critical alerts
critical=$(sentinel alerts list --severity critical --unacknowledged --output json | jq 'length')

if [ "$critical" -gt 0 ]; then
    sentinel alerts list --severity critical --unacknowledged
fi
```

## Troubleshooting

### Connection Issues

```bash
# Verify connectivity
sentinel doctor

# Check with verbose output
sentinel --verbose models list
```

### Authentication Issues

```bash
# Verify API key
sentinel config get api_key

# Test with explicit key
sentinel --api-key your-key models list
```

### Common Errors

**"Connection refused"**
```bash
# Check API is running
curl http://localhost:8000/health
```

**"Unauthorized"**
```bash
# Set API key
sentinel config set api_key your-correct-key
```

**"Model not found"**
```bash
# List available models
sentinel models list
```

## Next Steps

- [Python SDK](/docs/sdks/python) - Programmatic access
- [API Reference](/docs/api-reference/overview) - REST API docs
- [Alerting Setup](/docs/guides/alerting-setup) - Configure alerts
