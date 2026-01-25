// Basic example demonstrating core Sentinel Go SDK functionality.
package main

import (
	"context"
	"fmt"
	"log"
	"time"

	sentinel "github.com/sentinel-ml/sentinel-go"
)

func main() {
	// Create a new client
	client := sentinel.NewClient(
		sentinel.WithBaseURL("http://localhost:8000"),
		sentinel.WithTimeout(30*time.Second),
	)

	ctx := context.Background()

	// Check API health
	health, err := client.HealthCheck(ctx)
	if err != nil {
		log.Fatalf("Health check failed: %v", err)
	}
	fmt.Printf("API Status: %s (version %s)\n", health.Status, health.Version)

	// Register a model
	model, err := client.RegisterModel(ctx, sentinel.RegisterModelInput{
		Name:           "example-model",
		Version:        "1.0.0",
		Description:    "Example model for demonstration",
		PredictionType: "classification",
		Features: []sentinel.FeatureInput{
			{Name: "feature1", DataType: sentinel.DataTypeNumeric},
			{Name: "feature2", DataType: sentinel.DataTypeNumeric},
			{Name: "category", DataType: sentinel.DataTypeCategorical},
		},
		WarningThreshold:  0.1,
		CriticalThreshold: 0.2,
	})
	if err != nil {
		log.Fatalf("Failed to register model: %v", err)
	}
	fmt.Printf("Registered model: %s (ID: %s)\n", model.Name, model.ID)

	// Log a prediction
	predID, err := client.LogPrediction(ctx, sentinel.LogPredictionInput{
		ModelID: model.ID,
		Features: map[string]interface{}{
			"feature1": 1.5,
			"feature2": 2.5,
			"category": "A",
		},
		Prediction:      1,
		PredictionProba: []float64{0.2, 0.8},
	})
	if err != nil {
		log.Fatalf("Failed to log prediction: %v", err)
	}
	fmt.Printf("Logged prediction: %s\n", predID)

	// Get drift status
	status, err := client.GetDriftStatus(ctx, model.ID)
	if err != nil {
		if sentinel.IsNotFound(err) {
			fmt.Println("No drift data available yet")
		} else {
			log.Printf("Failed to get drift status: %v", err)
		}
	} else {
		fmt.Printf("Drift status: %s (score: %.4f)\n", status.OverallStatus, status.OverallScore)
	}

	// List models
	models, err := client.ListModels(ctx, &sentinel.ListModelsOptions{PageSize: 10})
	if err != nil {
		log.Fatalf("Failed to list models: %v", err)
	}
	fmt.Printf("Total models: %d\n", models.Total)

	// Clean up - delete the model
	if err := client.DeleteModel(ctx, model.ID); err != nil {
		log.Printf("Failed to delete model: %v", err)
	} else {
		fmt.Println("Model deleted successfully")
	}
}
