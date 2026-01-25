# Go SDK Reference

The Sentinel Go SDK provides a native Go client for Kubernetes-native deployments and Go applications.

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
    "time"

    sentinel "github.com/sentinel-ml/sentinel-go"
)

func main() {
    // Create client with options
    client := sentinel.NewClient(
        sentinel.WithBaseURL("http://localhost:8000"),
        sentinel.WithAPIKey("your-api-key"),
        sentinel.WithTimeout(30*time.Second),
    )

    ctx := context.Background()

    // Health check
    health, err := client.HealthCheck(ctx)
    if err != nil {
        log.Fatal(err)
    }
    log.Printf("API Status: %s (v%s)", health.Status, health.Version)
}
```

## Client Configuration

### NewClient Options

```go
// Base URL (default: http://localhost:8000)
sentinel.WithBaseURL("https://sentinel.example.com")

// API Key for authentication
sentinel.WithAPIKey("your-api-key")

// Request timeout (default: 30s)
sentinel.WithTimeout(60 * time.Second)

// Custom HTTP client
sentinel.WithHTTPClient(&http.Client{
    Timeout: 60 * time.Second,
    Transport: customTransport,
})

// Retry configuration (default: 3 retries, 1s delay)
sentinel.WithRetry(5, 2*time.Second)
```

### Example with all options

```go
client := sentinel.NewClient(
    sentinel.WithBaseURL("https://sentinel.example.com"),
    sentinel.WithAPIKey("your-api-key"),
    sentinel.WithTimeout(60*time.Second),
    sentinel.WithRetry(5, 2*time.Second),
)
```

## Model Management

### Register a Model

```go
model, err := client.RegisterModel(ctx, sentinel.RegisterModelInput{
    Name:           "fraud-detector",
    Version:        "1.0.0",
    Description:    "Credit card fraud detection model",
    PredictionType: "classification",
    Features: []sentinel.FeatureInput{
        {Name: "amount", DataType: sentinel.DataTypeNumeric},
        {Name: "merchant_category", DataType: sentinel.DataTypeCategorical},
        {Name: "time_since_last", DataType: sentinel.DataTypeNumeric},
    },
    WarningThreshold:  0.1,
    CriticalThreshold: 0.2,
})
if err != nil {
    log.Fatal(err)
}
```

### Get a Model

```go
model, err := client.GetModel(ctx, "model-id")
if err != nil {
    if sentinel.IsNotFound(err) {
        log.Println("Model not found")
        return
    }
    log.Fatal(err)
}
```

### List Models

```go
result, err := client.ListModels(ctx, &sentinel.ListModelsOptions{
    Page:     1,
    PageSize: 20,
})
if err != nil {
    log.Fatal(err)
}

for _, model := range result.Items {
    log.Printf("Model: %s (ID: %s)", model.Name, model.ID)
}
log.Printf("Total models: %d", result.Total)
```

### Delete a Model

```go
err := client.DeleteModel(ctx, "model-id")
if err != nil {
    log.Fatal(err)
}
```

### Set Reference Data

```go
ref, err := client.SetReferenceData(ctx, model.ID, sentinel.SetReferenceDataInput{
    NSamples: 1000,
    FeatureStatistics: map[string]map[string]interface{}{
        "amount": {
            "type":      "numeric",
            "mean":      100.0,
            "std":       50.0,
            "min":       1.0,
            "max":       10000.0,
            "n_samples": 1000,
        },
        "merchant_category": {
            "type": "categorical",
            "distribution": map[string]float64{
                "retail":      0.4,
                "food":        0.3,
                "travel":      0.2,
                "electronics": 0.1,
            },
            "n_samples": 1000,
        },
    },
})
```

## Logging Predictions

### Single Prediction

```go
predID, err := client.LogPrediction(ctx, sentinel.LogPredictionInput{
    ModelID: model.ID,
    Features: map[string]interface{}{
        "amount":            150.0,
        "merchant_category": "retail",
        "time_since_last":   3600,
    },
    Prediction:      1,
    PredictionProba: []float64{0.15, 0.85},
})
```

### Batch Predictions

```go
predictions := []sentinel.LogPredictionInput{
    {
        ModelID:    model.ID,
        Features:   map[string]interface{}{"amount": 100.0, "category": "A"},
        Prediction: 0,
    },
    {
        ModelID:    model.ID,
        Features:   map[string]interface{}{"amount": 250.0, "category": "B"},
        Prediction: 1,
    },
}

count, err := client.LogPredictionsBatch(ctx, predictions)
if err != nil {
    log.Fatal(err)
}
log.Printf("Logged %d predictions", count)
```

### List Predictions

```go
result, err := client.ListPredictions(ctx, &sentinel.ListPredictionsOptions{
    ModelID:  model.ID,
    PageSize: 100,
})
```

## Drift Detection

### Get Drift Status

```go
status, err := client.GetDriftStatus(ctx, model.ID)
if err != nil {
    if sentinel.IsNotFound(err) {
        log.Println("No drift data available yet")
        return
    }
    log.Fatal(err)
}

log.Printf("Overall Status: %s", status.OverallStatus)
log.Printf("Overall Score: %.4f", status.OverallScore)

for _, result := range status.FeatureResults {
    log.Printf("  %s: score=%.4f status=%s",
        result.FeatureName, result.DriftScore, result.Status)
}
```

### Trigger Drift Check

```go
// Normal check
report, err := client.TriggerDriftCheck(ctx, model.ID, nil)

// Force check (ignore cache)
force := true
report, err := client.TriggerDriftCheck(ctx, model.ID, &sentinel.TriggerDriftCheckOptions{
    Force: &force,
})
```

### Get Drift Report

```go
report, err := client.GetDriftReport(ctx, "report-id")
```

### List Drift History

```go
history, err := client.ListDriftHistory(ctx, model.ID, &sentinel.ListDriftHistoryOptions{
    Page:     1,
    PageSize: 10,
})

for _, report := range history.Items {
    log.Printf("Report %s: %s (%.4f)", report.ID, report.OverallStatus, report.OverallScore)
}
```

## Alert Management

### List Alerts

```go
alerts, err := client.ListAlerts(ctx, &sentinel.ListAlertsOptions{
    ModelID:      model.ID,
    Acknowledged: boolPtr(false),
    Severity:     "critical",
})

for _, alert := range alerts.Items {
    log.Printf("[%s] %s: %s", alert.Severity, alert.Title, alert.Message)
}
```

### Acknowledge Alert

```go
err := client.AcknowledgeAlert(ctx, "alert-id", &sentinel.AcknowledgeAlertInput{
    Message: "Investigating the issue",
})
```

## Health Checks

```go
// Health check
health, err := client.HealthCheck(ctx)
log.Printf("Status: %s, Version: %s", health.Status, health.Version)

// Readiness check
readiness, err := client.ReadinessCheck(ctx)
log.Printf("Ready: %v", readiness.Ready)

// Simple ping
err := client.Ping(ctx)
```

## Error Handling

### Error Types

```go
// Check for specific error types
if apiErr, ok := err.(*sentinel.APIError); ok {
    log.Printf("API Error: %d - %s", apiErr.StatusCode, apiErr.Message)

    if apiErr.IsNotFound() {
        // Handle 404
    }
    if apiErr.IsConflict() {
        // Handle 409
    }
    if apiErr.IsUnauthorized() {
        // Handle 401
    }
    if apiErr.IsServerError() {
        // Handle 5xx
    }
}

// Connection errors
if connErr, ok := err.(*sentinel.ConnectionError); ok {
    log.Printf("Connection failed to %s: %v", connErr.URL, connErr.Cause)
}

// Validation errors
if valErr, ok := err.(*sentinel.ValidationError); ok {
    log.Printf("Validation error for %s: %s", valErr.Field, valErr.Message)
}
```

### Helper Functions

```go
// Check error type helpers
if sentinel.IsAPIError(err) {
    // Handle API error
}

if sentinel.IsNotFound(err) {
    // Handle not found
}

if sentinel.IsConflict(err) {
    // Handle conflict
}
```

## Types

### DataType

```go
const (
    DataTypeNumeric     DataType = "numeric"
    DataTypeCategorical DataType = "categorical"
    DataTypeText        DataType = "text"
    DataTypeUnknown     DataType = "unknown"
)
```

### DriftStatus

```go
const (
    DriftStatusOK       DriftStatus = "ok"
    DriftStatusWarning  DriftStatus = "warning"
    DriftStatusCritical DriftStatus = "critical"
)

// Check if drifted
status := sentinel.DriftStatusWarning
if status.IsDrifted() {
    log.Println("Drift detected!")
}
```

### AlertSeverity

```go
const (
    AlertSeverityInfo     AlertSeverity = "info"
    AlertSeverityWarning  AlertSeverity = "warning"
    AlertSeverityCritical AlertSeverity = "critical"
)
```

## Context Support

All methods accept `context.Context` for cancellation and timeouts:

```go
// With timeout
ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
defer cancel()

model, err := client.GetModel(ctx, "model-id")

// With cancellation
ctx, cancel := context.WithCancel(context.Background())
go func() {
    // Cancel on signal
    <-sigChan
    cancel()
}()

// Long-running operation
result, err := client.ListPredictions(ctx, nil)
```

## Complete Example

```go
package main

import (
    "context"
    "fmt"
    "log"
    "time"

    sentinel "github.com/sentinel-ml/sentinel-go"
)

func main() {
    client := sentinel.NewClient(
        sentinel.WithBaseURL("http://localhost:8000"),
    )

    ctx := context.Background()

    // Register model
    model, err := client.RegisterModel(ctx, sentinel.RegisterModelInput{
        Name:           "demo-model",
        PredictionType: "classification",
        Features: []sentinel.FeatureInput{
            {Name: "amount", DataType: sentinel.DataTypeNumeric},
            {Name: "category", DataType: sentinel.DataTypeCategorical},
        },
        WarningThreshold:  0.1,
        CriticalThreshold: 0.2,
    })
    if err != nil {
        log.Fatalf("Failed to register model: %v", err)
    }
    defer client.DeleteModel(ctx, model.ID)

    fmt.Printf("Registered model: %s\n", model.ID)

    // Set reference data
    _, err = client.SetReferenceData(ctx, model.ID, sentinel.SetReferenceDataInput{
        NSamples: 1000,
        FeatureStatistics: map[string]map[string]interface{}{
            "amount": {"type": "numeric", "mean": 100.0, "std": 20.0},
            "category": {"type": "categorical", "distribution": map[string]float64{"A": 0.5, "B": 0.5}},
        },
    })
    if err != nil {
        log.Fatalf("Failed to set reference data: %v", err)
    }

    // Log predictions
    for i := 0; i < 100; i++ {
        _, err := client.LogPrediction(ctx, sentinel.LogPredictionInput{
            ModelID:    model.ID,
            Features:   map[string]interface{}{"amount": float64(100 + i), "category": "A"},
            Prediction: i % 2,
        })
        if err != nil {
            log.Printf("Failed to log prediction: %v", err)
        }
    }

    // Check drift
    report, err := client.TriggerDriftCheck(ctx, model.ID, nil)
    if err != nil {
        log.Fatalf("Failed to check drift: %v", err)
    }

    fmt.Printf("\nDrift Report:\n")
    fmt.Printf("  Status: %s\n", report.OverallStatus)
    fmt.Printf("  Score: %.4f\n", report.OverallScore)
    fmt.Printf("  Samples: %d\n", report.NCurrent)

    for _, result := range report.FeatureResults {
        icon := "✓"
        if result.Status.IsDrifted() {
            icon = "⚠"
        }
        if result.Status == sentinel.DriftStatusCritical {
            icon = "✗"
        }
        fmt.Printf("  %s %s: %.4f (%s)\n",
            icon, result.FeatureName, result.DriftScore, result.Status)
    }
}
```
