# Sentinel Go SDK

[![Go Reference](https://pkg.go.dev/badge/github.com/sentinel-ml/sentinel-go.svg)](https://pkg.go.dev/github.com/sentinel-ml/sentinel-go)
[![Go Report Card](https://goreportcard.com/badge/github.com/sentinel-ml/sentinel-go)](https://goreportcard.com/report/github.com/sentinel-ml/sentinel-go)

Official Go SDK for the Sentinel ML Monitoring Platform. Monitor your ML models for data drift, feature drift, and prediction distribution changes.

## Installation

```bash
go get github.com/sentinel-ml/sentinel-go
```

**Requirements:** Go 1.21 or later

## Quick Start

```go
package main

import (
    "context"
    "log"

    sentinel "github.com/sentinel-ml/sentinel-go"
)

func main() {
    // Create client
    client := sentinel.NewClient(
        sentinel.WithBaseURL("http://localhost:8000"),
    )

    ctx := context.Background()

    // Register a model
    model, err := client.RegisterModel(ctx, sentinel.RegisterModelInput{
        Name:           "fraud-detector",
        PredictionType: "classification",
        Features: []sentinel.FeatureInput{
            {Name: "amount", DataType: sentinel.DataTypeNumeric},
            {Name: "category", DataType: sentinel.DataTypeCategorical},
        },
    })
    if err != nil {
        log.Fatal(err)
    }

    // Log a prediction
    _, err = client.LogPrediction(ctx, sentinel.LogPredictionInput{
        ModelID:    model.ID,
        Features:   map[string]interface{}{"amount": 150.0, "category": "retail"},
        Prediction: 1,
    })
    if err != nil {
        log.Fatal(err)
    }

    // Check drift status
    status, err := client.GetDriftStatus(ctx, model.ID)
    if err != nil && !sentinel.IsNotFound(err) {
        log.Fatal(err)
    }
    log.Printf("Drift: %s (score: %.4f)", status.OverallStatus, status.OverallScore)
}
```

## Features

- **Full API Coverage**: Models, predictions, drift detection, alerts
- **Context Support**: Cancellation and timeouts via `context.Context`
- **Automatic Retries**: Built-in retry logic for transient failures
- **Type Safety**: Strongly typed requests and responses
- **Zero Dependencies**: Uses only Go standard library

## Configuration

```go
client := sentinel.NewClient(
    // API endpoint (default: http://localhost:8000)
    sentinel.WithBaseURL("https://sentinel.example.com"),

    // API key authentication
    sentinel.WithAPIKey("your-api-key"),

    // Request timeout (default: 30s)
    sentinel.WithTimeout(60 * time.Second),

    // Retry configuration (default: 3 retries, 1s delay)
    sentinel.WithRetry(5, 2*time.Second),

    // Custom HTTP client
    sentinel.WithHTTPClient(customClient),
)
```

## API Reference

### Models

```go
// Register a model
model, err := client.RegisterModel(ctx, sentinel.RegisterModelInput{...})

// Get model by ID
model, err := client.GetModel(ctx, modelID)

// List all models
result, err := client.ListModels(ctx, &sentinel.ListModelsOptions{Page: 1, PageSize: 20})

// Update model
model, err := client.UpdateModel(ctx, modelID, sentinel.UpdateModelInput{...})

// Delete model
err := client.DeleteModel(ctx, modelID)

// Set reference data
ref, err := client.SetReferenceData(ctx, modelID, sentinel.SetReferenceDataInput{...})
```

### Predictions

```go
// Log single prediction
predID, err := client.LogPrediction(ctx, sentinel.LogPredictionInput{
    ModelID:         modelID,
    Features:        map[string]interface{}{"feature1": 1.5},
    Prediction:      1,
    PredictionProba: []float64{0.2, 0.8},
})

// Log batch predictions
count, err := client.LogPredictionsBatch(ctx, predictions)

// List predictions
result, err := client.ListPredictions(ctx, &sentinel.ListPredictionsOptions{
    ModelID: modelID,
})
```

### Drift Detection

```go
// Get current drift status
status, err := client.GetDriftStatus(ctx, modelID)

// Trigger drift check
report, err := client.TriggerDriftCheck(ctx, modelID, nil)

// Force drift check (ignore cache)
force := true
report, err := client.TriggerDriftCheck(ctx, modelID, &sentinel.TriggerDriftCheckOptions{
    Force: &force,
})

// Get specific drift report
report, err := client.GetDriftReport(ctx, reportID)

// List drift history
history, err := client.ListDriftHistory(ctx, modelID, &sentinel.ListDriftHistoryOptions{
    PageSize: 10,
})
```

### Alerts

```go
// List alerts
alerts, err := client.ListAlerts(ctx, &sentinel.ListAlertsOptions{
    ModelID:      modelID,
    Acknowledged: boolPtr(false),
})

// Get alert by ID
alert, err := client.GetAlert(ctx, alertID)

// Acknowledge alert
err := client.AcknowledgeAlert(ctx, alertID, &sentinel.AcknowledgeAlertInput{
    Message: "Investigating",
})

// Get alerts by model
alerts, err := client.GetAlertsByModel(ctx, modelID)
```

### Health Checks

```go
// Health check
health, err := client.HealthCheck(ctx)

// Readiness check
ready, err := client.ReadinessCheck(ctx)

// Simple ping
err := client.Ping(ctx)
```

## Error Handling

```go
status, err := client.GetDriftStatus(ctx, modelID)
if err != nil {
    // Check for specific error types
    if sentinel.IsNotFound(err) {
        log.Println("No drift data available yet")
        return
    }
    if sentinel.IsConflict(err) {
        log.Println("Resource already exists")
        return
    }

    // Access error details
    if apiErr, ok := err.(*sentinel.APIError); ok {
        log.Printf("API error %d: %s", apiErr.StatusCode, apiErr.Message)
    }

    log.Fatal(err)
}
```

### Error Types

| Type | Description |
|------|-------------|
| `APIError` | HTTP error from the API (4xx, 5xx) |
| `ConnectionError` | Failed to connect to the API |
| `ValidationError` | Client-side validation failure |
| `TimeoutError` | Request timeout |

### Helper Functions

```go
sentinel.IsAPIError(err)    // Check if error is an API error
sentinel.IsNotFound(err)    // Check for 404
sentinel.IsConflict(err)    // Check for 409
```

## Types

### DataType

```go
sentinel.DataTypeNumeric     // "numeric"
sentinel.DataTypeCategorical // "categorical"
sentinel.DataTypeText        // "text"
sentinel.DataTypeUnknown     // "unknown"
```

### DriftStatus

```go
sentinel.DriftStatusOK       // "ok"
sentinel.DriftStatusWarning  // "warning"
sentinel.DriftStatusCritical // "critical"

// Check if drifted
if status.IsDrifted() {
    // Handle drift
}
```

### AlertSeverity

```go
sentinel.AlertSeverityInfo     // "info"
sentinel.AlertSeverityWarning  // "warning"
sentinel.AlertSeverityCritical // "critical"
```

## Examples

See the [examples](./examples) directory:

- [basic](./examples/basic) - Core SDK functionality
- [batch_predictions](./examples/batch_predictions) - Efficient batch logging
- [drift_monitoring](./examples/drift_monitoring) - Continuous drift detection

Run an example:

```bash
cd examples/basic
go run main.go
```

## Testing

```bash
go test ./... -v
```

With coverage:

```bash
go test ./... -v -cover
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Run tests: `go test ./...`
5. Run formatting: `go fmt ./...`
6. Submit a pull request

## License

MIT License - see [LICENSE](../../LICENSE) for details.
