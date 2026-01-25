// +build integration

package sentinel

import (
	"context"
	"os"
	"testing"
	"time"
)

// Integration tests require a running Sentinel API server.
// Run with: go test -tags=integration -v ./...
//
// Set SENTINEL_TEST_URL to the API URL (default: http://localhost:8000)

func getTestURL() string {
	url := os.Getenv("SENTINEL_TEST_URL")
	if url == "" {
		return "http://localhost:8000"
	}
	return url
}

func TestIntegration_HealthCheck(t *testing.T) {
	client := NewClient(WithBaseURL(getTestURL()))
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()

	health, err := client.HealthCheck(ctx)
	if err != nil {
		t.Fatalf("HealthCheck failed: %v", err)
	}

	if health.Status != "healthy" {
		t.Errorf("Expected status 'healthy', got '%s'", health.Status)
	}

	if health.Version == "" {
		t.Error("Expected version to be set")
	}
}

func TestIntegration_ReadinessCheck(t *testing.T) {
	client := NewClient(WithBaseURL(getTestURL()))
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()

	ready, err := client.ReadinessCheck(ctx)
	if err != nil {
		t.Fatalf("ReadinessCheck failed: %v", err)
	}

	if ready.Ready != true {
		t.Error("Expected Ready to be true")
	}
}

func TestIntegration_Ping(t *testing.T) {
	client := NewClient(WithBaseURL(getTestURL()))
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()

	err := client.Ping(ctx)
	if err != nil {
		t.Fatalf("Ping failed: %v", err)
	}
}

func TestIntegration_ModelLifecycle(t *testing.T) {
	client := NewClient(WithBaseURL(getTestURL()))
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()

	// Create model
	modelName := "integration-test-model-" + time.Now().Format("20060102150405")
	model, err := client.RegisterModel(ctx, RegisterModelInput{
		Name:           modelName,
		Version:        "1.0.0",
		PredictionType: "classification",
		Features: []FeatureInput{
			{Name: "age", DataType: DataTypeNumeric},
			{Name: "income", DataType: DataTypeNumeric},
			{Name: "category", DataType: DataTypeCategorical},
		},
	})
	if err != nil {
		t.Fatalf("RegisterModel failed: %v", err)
	}

	if model.ID == "" {
		t.Error("Expected model ID to be set")
	}
	if model.Name != modelName {
		t.Errorf("Expected model name '%s', got '%s'", modelName, model.Name)
	}

	// Get model
	fetchedModel, err := client.GetModel(ctx, model.ID)
	if err != nil {
		t.Fatalf("GetModel failed: %v", err)
	}

	if fetchedModel.ID != model.ID {
		t.Errorf("Expected model ID '%s', got '%s'", model.ID, fetchedModel.ID)
	}

	// List models
	list, err := client.ListModels(ctx, nil)
	if err != nil {
		t.Fatalf("ListModels failed: %v", err)
	}

	if list.Total < 1 {
		t.Error("Expected at least 1 model in list")
	}

	// Update model
	newDescription := "Updated description"
	updatedModel, err := client.UpdateModel(ctx, model.ID, UpdateModelInput{
		Description: &newDescription,
	})
	if err != nil {
		t.Fatalf("UpdateModel failed: %v", err)
	}

	if updatedModel.Description != newDescription {
		t.Errorf("Expected description '%s', got '%s'", newDescription, updatedModel.Description)
	}

	// Delete model
	err = client.DeleteModel(ctx, model.ID)
	if err != nil {
		t.Fatalf("DeleteModel failed: %v", err)
	}

	// Verify deleted
	_, err = client.GetModel(ctx, model.ID)
	if !IsNotFound(err) {
		t.Errorf("Expected NotFound error after deletion, got: %v", err)
	}
}

func TestIntegration_PredictionWorkflow(t *testing.T) {
	client := NewClient(WithBaseURL(getTestURL()))
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()

	// Create model
	modelName := "prediction-test-model-" + time.Now().Format("20060102150405")
	model, err := client.RegisterModel(ctx, RegisterModelInput{
		Name:           modelName,
		PredictionType: "classification",
		Features: []FeatureInput{
			{Name: "x", DataType: DataTypeNumeric},
			{Name: "y", DataType: DataTypeNumeric},
		},
	})
	if err != nil {
		t.Fatalf("RegisterModel failed: %v", err)
	}
	defer client.DeleteModel(ctx, model.ID)

	// Log single prediction
	predID, err := client.LogPrediction(ctx, LogPredictionInput{
		ModelID:         model.ID,
		Features:        map[string]interface{}{"x": 1.0, "y": 2.0},
		Prediction:      1,
		PredictionProba: []float64{0.3, 0.7},
	})
	if err != nil {
		t.Fatalf("LogPrediction failed: %v", err)
	}

	if predID == "" {
		t.Error("Expected prediction ID to be set")
	}

	// Log batch predictions
	predictions := []LogPredictionInput{
		{ModelID: model.ID, Features: map[string]interface{}{"x": 2.0, "y": 3.0}, Prediction: 0},
		{ModelID: model.ID, Features: map[string]interface{}{"x": 3.0, "y": 4.0}, Prediction: 1},
		{ModelID: model.ID, Features: map[string]interface{}{"x": 4.0, "y": 5.0}, Prediction: 0},
	}

	count, err := client.LogPredictionsBatch(ctx, predictions)
	if err != nil {
		t.Fatalf("LogPredictionsBatch failed: %v", err)
	}

	if count != 3 {
		t.Errorf("Expected batch count 3, got %d", count)
	}

	// List predictions
	list, err := client.ListPredictions(ctx, &ListPredictionsOptions{
		ModelID: model.ID,
	})
	if err != nil {
		t.Fatalf("ListPredictions failed: %v", err)
	}

	if list.Total != 4 {
		t.Errorf("Expected 4 predictions, got %d", list.Total)
	}
}

func TestIntegration_DriftWorkflow(t *testing.T) {
	client := NewClient(WithBaseURL(getTestURL()))
	ctx, cancel := context.WithTimeout(context.Background(), 60*time.Second)
	defer cancel()

	// Create model
	modelName := "drift-test-model-" + time.Now().Format("20060102150405")
	model, err := client.RegisterModel(ctx, RegisterModelInput{
		Name:           modelName,
		PredictionType: "classification",
		Features: []FeatureInput{
			{Name: "feature1", DataType: DataTypeNumeric},
		},
	})
	if err != nil {
		t.Fatalf("RegisterModel failed: %v", err)
	}
	defer client.DeleteModel(ctx, model.ID)

	// Get drift status (should be unknown initially)
	status, err := client.GetDriftStatus(ctx, model.ID)
	if err != nil {
		t.Fatalf("GetDriftStatus failed: %v", err)
	}

	if status.OverallStatus != DriftStatusOK && status.OverallStatus != "unknown" {
		t.Logf("Initial drift status: %s", status.OverallStatus)
	}

	// Set reference data
	_, err = client.SetReferenceData(ctx, model.ID, SetReferenceDataInput{
		FeatureStatistics: map[string]interface{}{
			"feature1": map[string]interface{}{
				"mean": 0.0,
				"std":  1.0,
				"min":  -3.0,
				"max":  3.0,
			},
		},
		NSamples: 1000,
	})
	if err != nil {
		t.Fatalf("SetReferenceData failed: %v", err)
	}

	// Log some predictions
	for i := 0; i < 50; i++ {
		_, err := client.LogPrediction(ctx, LogPredictionInput{
			ModelID:    model.ID,
			Features:   map[string]interface{}{"feature1": float64(i-25) / 10.0},
			Prediction: i % 2,
		})
		if err != nil {
			t.Fatalf("LogPrediction failed: %v", err)
		}
	}

	// Get drift history
	history, err := client.ListDriftHistory(ctx, model.ID, nil)
	if err != nil {
		t.Fatalf("ListDriftHistory failed: %v", err)
	}

	t.Logf("Drift history has %d items", history.Total)
}

func TestIntegration_AlertsWorkflow(t *testing.T) {
	client := NewClient(WithBaseURL(getTestURL()))
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()

	// List alerts
	alerts, err := client.ListAlerts(ctx, nil)
	if err != nil {
		t.Fatalf("ListAlerts failed: %v", err)
	}

	t.Logf("Found %d alerts", alerts.Total)

	// If there are alerts, try to get one
	if len(alerts.Items) > 0 {
		alert, err := client.GetAlert(ctx, alerts.Items[0].ID)
		if err != nil {
			t.Fatalf("GetAlert failed: %v", err)
		}

		if alert.ID != alerts.Items[0].ID {
			t.Errorf("Expected alert ID '%s', got '%s'", alerts.Items[0].ID, alert.ID)
		}
	}
}

func TestIntegration_ErrorHandling(t *testing.T) {
	client := NewClient(WithBaseURL(getTestURL()))
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()

	// Try to get non-existent model
	_, err := client.GetModel(ctx, "non-existent-model-id")
	if !IsNotFound(err) {
		t.Errorf("Expected NotFound error, got: %v", err)
	}

	// Try to log prediction for non-existent model
	_, err = client.LogPrediction(ctx, LogPredictionInput{
		ModelID:    "non-existent-model-id",
		Features:   map[string]interface{}{"x": 1.0},
		Prediction: 1,
	})
	if !IsNotFound(err) {
		t.Errorf("Expected NotFound error for prediction, got: %v", err)
	}

	// Try to create duplicate model
	modelName := "duplicate-test-" + time.Now().Format("20060102150405")
	model, err := client.RegisterModel(ctx, RegisterModelInput{
		Name: modelName,
	})
	if err != nil {
		t.Fatalf("First RegisterModel failed: %v", err)
	}
	defer client.DeleteModel(ctx, model.ID)

	// Try to create again
	_, err = client.RegisterModel(ctx, RegisterModelInput{
		Name: modelName,
	})
	if !IsConflict(err) {
		t.Errorf("Expected Conflict error for duplicate model, got: %v", err)
	}
}

func TestIntegration_ContextCancellation(t *testing.T) {
	client := NewClient(WithBaseURL(getTestURL()))

	// Create already-cancelled context
	ctx, cancel := context.WithCancel(context.Background())
	cancel()

	_, err := client.HealthCheck(ctx)
	if err == nil {
		t.Error("Expected error with cancelled context")
	}
}

func TestIntegration_Timeout(t *testing.T) {
	// Create client with very short timeout
	client := NewClient(
		WithBaseURL(getTestURL()),
		WithTimeout(1*time.Nanosecond),
	)

	ctx := context.Background()

	_, err := client.HealthCheck(ctx)
	// Should either timeout or succeed very quickly
	if err != nil {
		// Timeout is expected
		t.Logf("Got expected error: %v", err)
	}
}
