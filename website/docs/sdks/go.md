---
sidebar_position: 2
title: Go SDK
description: Complete reference for the Sentinel Go SDK.
---

# Go SDK

The Go SDK provides a native Go client for Sentinel, ideal for Kubernetes-native deployments.

## Installation

```bash
go get github.com/sentinel-ml/sentinel-go
```

## Quick Start

```go
package main

import (
    "context"
    "log"

    sentinel "github.com/sentinel-ml/sentinel-go"
)

func main() {
    client := sentinel.NewClient(
        sentinel.WithBaseURL("http://localhost:8000"),
    )

    ctx := context.Background()

    // Register model
    model, err := client.RegisterModel(ctx, sentinel.RegisterModelInput{
        Name:           "my-model",
        PredictionType: "classification",
        Features: []sentinel.FeatureInput{
            {Name: "age", DataType: sentinel.DataTypeNumeric},
            {Name: "category", DataType: sentinel.DataTypeCategorical},
        },
    })
    if err != nil {
        log.Fatal(err)
    }

    log.Printf("Registered model: %s", model.ID)
}
```

## Client Configuration

### Basic Client

```go
client := sentinel.NewClient(
    sentinel.WithBaseURL("http://localhost:8000"),
)
```

### With Options

```go
client := sentinel.NewClient(
    sentinel.WithBaseURL("http://localhost:8000"),
    sentinel.WithAPIKey("your-api-key"),
    sentinel.WithTimeout(30*time.Second),
    sentinel.WithRetry(3, 1*time.Second),
)
```

### Available Options

| Option | Description |
|--------|-------------|
| `WithBaseURL(url)` | Set base URL |
| `WithAPIKey(key)` | Set API key |
| `WithTimeout(duration)` | Set request timeout |
| `WithRetry(count, delay)` | Configure retries |
| `WithHTTPClient(client)` | Use custom HTTP client |
| `WithUserAgent(agent)` | Set custom User-Agent |

## Model Operations

### Register Model

```go
model, err := client.RegisterModel(ctx, sentinel.RegisterModelInput{
    Name:           "fraud-detector",
    Version:        "1.0.0",
    PredictionType: "classification",
    Description:    "Credit card fraud detection",
    Features: []sentinel.FeatureInput{
        {Name: "amount", DataType: sentinel.DataTypeNumeric},
        {Name: "merchant_category", DataType: sentinel.DataTypeCategorical},
        {Name: "hour", DataType: sentinel.DataTypeNumeric},
    },
})
```

### Get Model

```go
model, err := client.GetModel(ctx, modelID)
if err != nil {
    if sentinel.IsNotFound(err) {
        log.Println("Model not found")
    }
}
```

### List Models

```go
models, err := client.ListModels(ctx, sentinel.ListModelsInput{
    Limit:  10,
    Offset: 0,
})
```

### Update Model

```go
err := client.UpdateModel(ctx, modelID, sentinel.UpdateModelInput{
    Description:     sentinel.String("Updated description"),
    AlertOnWarning:  sentinel.Bool(true),
    AlertOnCritical: sentinel.Bool(true),
})
```

### Delete Model

```go
err := client.DeleteModel(ctx, modelID)
```

## Reference Data

### Set Reference Data

```go
err := client.SetReferenceData(ctx, modelID, sentinel.SetReferenceDataInput{
    NSamples: 1000,
    FeatureStatistics: map[string]interface{}{
        "amount": map[string]interface{}{
            "mean": 150.0,
            "std":  75.0,
            "min":  0.0,
            "max":  10000.0,
        },
        "merchant_category": map[string]interface{}{
            "categories": []string{"retail", "food", "travel"},
            "counts":     []int{400, 350, 250},
        },
    },
})
```

### Get Reference Data

```go
refData, err := client.GetReferenceData(ctx, modelID)
log.Printf("Reference samples: %d", refData.NSamples)
```

## Predictions

### Log Single Prediction

```go
predID, err := client.LogPrediction(ctx, sentinel.LogPredictionInput{
    ModelID: modelID,
    Features: map[string]interface{}{
        "amount":            150.0,
        "merchant_category": "retail",
        "hour":              14,
    },
    Prediction:     1,
    PredictionProba: []float64{0.3, 0.7},
    Metadata: map[string]interface{}{
        "request_id": "abc123",
    },
})
```

### Log Batch Predictions

```go
err := client.LogPredictionsBatch(ctx, modelID, []sentinel.PredictionInput{
    {
        Features:   map[string]interface{}{"amount": 100.0, "merchant_category": "food"},
        Prediction: 0,
    },
    {
        Features:   map[string]interface{}{"amount": 5000.0, "merchant_category": "retail"},
        Prediction: 1,
    },
})
```

### Get Predictions

```go
predictions, err := client.GetPredictions(ctx, modelID, sentinel.GetPredictionsInput{
    Limit:  100,
    Offset: 0,
})
```

## Drift Detection

### Get Drift Status

```go
status, err := client.GetDriftStatus(ctx, modelID)
if err != nil {
    if sentinel.IsNotFound(err) {
        log.Println("No drift data available")
    }
    log.Fatal(err)
}

log.Printf("Status: %s", status.OverallStatus)
log.Printf("Score: %.4f", status.OverallScore)
```

### Trigger Drift Check

```go
report, err := client.TriggerDriftCheck(ctx, modelID)
if err != nil {
    log.Fatal(err)
}

log.Printf("Overall: %s (%.4f)", report.OverallStatus, report.OverallScore)
for _, feature := range report.FeatureResults {
    log.Printf("  %s: %.4f (%s)", feature.FeatureName, feature.DriftScore, feature.Status)
}
```

### Get Drift History

```go
history, err := client.GetDriftHistory(ctx, modelID, sentinel.GetDriftHistoryInput{
    Limit: 10,
})

for _, report := range history {
    log.Printf("%s: %s", report.Timestamp, report.OverallStatus)
}
```

## Alerts

### List Alerts

```go
alerts, err := client.ListAlerts(ctx, sentinel.ListAlertsInput{
    ModelID:      sentinel.String(modelID),
    Severity:     sentinel.String("critical"),
    Acknowledged: sentinel.Bool(false),
})

for _, alert := range alerts {
    log.Printf("[%s] %s", alert.Severity, alert.Title)
}
```

### Acknowledge Alert

```go
err := client.AcknowledgeAlert(ctx, alertID, sentinel.AcknowledgeAlertInput{
    AcknowledgedBy: "user@example.com",
    Note:           "Investigated - expected seasonal drift",
})
```

### Get Alert Summary

```go
summary, err := client.GetAlertSummary(ctx)
log.Printf("Total: %d, Unacknowledged: %d", summary.Total, summary.Unacknowledged)
```

## Error Handling

```go
import sentinel "github.com/sentinel-ml/sentinel-go"

// Check error types
model, err := client.GetModel(ctx, modelID)
if err != nil {
    if sentinel.IsNotFound(err) {
        // Model doesn't exist
        log.Println("Model not found")
    } else if sentinel.IsConflict(err) {
        // Resource conflict
        log.Println("Conflict")
    } else if sentinel.IsUnauthorized(err) {
        // Invalid API key
        log.Println("Unauthorized")
    } else if sentinel.IsConnectionError(err) {
        // Network error
        log.Println("Connection failed")
    } else {
        // Other error
        log.Printf("Error: %v", err)
    }
}

// Get error details
if apiErr, ok := err.(*sentinel.APIError); ok {
    log.Printf("Status: %d, Message: %s", apiErr.StatusCode, apiErr.Message)
}
```

## Context Support

All methods accept `context.Context` for cancellation and timeouts:

```go
// With timeout
ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
defer cancel()

status, err := client.GetDriftStatus(ctx, modelID)

// With cancellation
ctx, cancel := context.WithCancel(context.Background())
go func() {
    time.Sleep(5 * time.Second)
    cancel()
}()

// This will be cancelled after 5 seconds
report, err := client.TriggerDriftCheck(ctx, modelID)
if errors.Is(err, context.Canceled) {
    log.Println("Request was cancelled")
}
```

## Types

### Data Types

```go
const (
    DataTypeNumeric     DataType = "numeric"
    DataTypeCategorical DataType = "categorical"
    DataTypeBoolean     DataType = "boolean"
)
```

### Drift Status

```go
const (
    DriftStatusNoDrift  DriftStatus = "no_drift"
    DriftStatusWarning  DriftStatus = "warning"
    DriftStatusCritical DriftStatus = "critical"
    DriftStatusUnknown  DriftStatus = "unknown"
)
```

### Alert Severity

```go
const (
    AlertSeverityInfo     AlertSeverity = "info"
    AlertSeverityWarning  AlertSeverity = "warning"
    AlertSeverityCritical AlertSeverity = "critical"
)
```

## Complete Example

```go
package main

import (
    "context"
    "log"
    "time"

    sentinel "github.com/sentinel-ml/sentinel-go"
)

func main() {
    // Initialize client
    client := sentinel.NewClient(
        sentinel.WithBaseURL("http://localhost:8000"),
        sentinel.WithAPIKey("your-api-key"),
        sentinel.WithTimeout(30*time.Second),
    )

    ctx := context.Background()

    // Register model
    model, err := client.RegisterModel(ctx, sentinel.RegisterModelInput{
        Name:           "go-fraud-detector",
        Version:        "1.0.0",
        PredictionType: "classification",
        Features: []sentinel.FeatureInput{
            {Name: "amount", DataType: sentinel.DataTypeNumeric},
            {Name: "category", DataType: sentinel.DataTypeCategorical},
        },
    })
    if err != nil {
        log.Fatal(err)
    }
    log.Printf("Registered model: %s", model.ID)

    // Set reference data
    err = client.SetReferenceData(ctx, model.ID, sentinel.SetReferenceDataInput{
        NSamples: 1000,
        FeatureStatistics: map[string]interface{}{
            "amount":   map[string]interface{}{"mean": 100.0, "std": 50.0},
            "category": map[string]interface{}{"categories": []string{"A", "B"}, "counts": []int{600, 400}},
        },
    })
    if err != nil {
        log.Fatal(err)
    }

    // Log predictions
    for i := 0; i < 200; i++ {
        _, err := client.LogPrediction(ctx, sentinel.LogPredictionInput{
            ModelID:    model.ID,
            Features:   map[string]interface{}{"amount": float64(50 + i), "category": "A"},
            Prediction: i % 2,
        })
        if err != nil {
            log.Printf("Error logging prediction: %v", err)
        }
    }
    log.Println("Logged 200 predictions")

    // Check drift
    status, err := client.GetDriftStatus(ctx, model.ID)
    if err != nil && !sentinel.IsNotFound(err) {
        log.Fatal(err)
    }
    log.Printf("Drift status: %s (score: %.4f)", status.OverallStatus, status.OverallScore)

    // Trigger detailed check
    report, err := client.TriggerDriftCheck(ctx, model.ID)
    if err != nil {
        log.Fatal(err)
    }

    log.Println("Feature drift:")
    for _, f := range report.FeatureResults {
        log.Printf("  %s: %.4f (%s)", f.FeatureName, f.DriftScore, f.Status)
    }
}
```

## Best Practices

### 1. Reuse Client

```go
// Good: Create once, reuse
var client *sentinel.Client

func init() {
    client = sentinel.NewClient(sentinel.WithBaseURL("..."))
}

func handleRequest() {
    client.LogPrediction(ctx, input)
}
```

### 2. Use Context Timeouts

```go
ctx, cancel := context.WithTimeout(ctx, 5*time.Second)
defer cancel()

status, err := client.GetDriftStatus(ctx, modelID)
```

### 3. Handle Errors Properly

```go
status, err := client.GetDriftStatus(ctx, modelID)
if sentinel.IsNotFound(err) {
    // Expected - no drift data yet
    return DriftStatusUnknown
}
if err != nil {
    return fmt.Errorf("drift check failed: %w", err)
}
```

## Next Steps

- [CLI](/docs/sdks/cli) - Command-line interface
- [API Reference](/docs/api-reference/overview) - REST API docs
- [Production Deployment](/docs/guides/production-deployment) - Best practices
