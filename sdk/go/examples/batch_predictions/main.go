// Batch predictions example demonstrating efficient prediction logging.
package main

import (
	"context"
	"fmt"
	"log"
	"math/rand"
	"time"

	sentinel "github.com/sentinel-ml/sentinel-go"
)

func main() {
	client := sentinel.NewClient(
		sentinel.WithBaseURL("http://localhost:8000"),
	)

	ctx := context.Background()

	// Register a model
	model, err := client.RegisterModel(ctx, sentinel.RegisterModelInput{
		Name:           "batch-example-model",
		PredictionType: "classification",
		Features: []sentinel.FeatureInput{
			{Name: "value", DataType: sentinel.DataTypeNumeric},
			{Name: "category", DataType: sentinel.DataTypeCategorical},
		},
	})
	if err != nil {
		log.Fatalf("Failed to register model: %v", err)
	}
	defer client.DeleteModel(ctx, model.ID)

	fmt.Printf("Registered model: %s\n", model.ID)

	// Generate batch predictions
	categories := []string{"A", "B", "C"}
	rng := rand.New(rand.NewSource(time.Now().UnixNano()))

	predictions := make([]sentinel.LogPredictionInput, 100)
	for i := 0; i < 100; i++ {
		ts := time.Now().Add(-time.Duration(100-i) * time.Minute)
		predictions[i] = sentinel.LogPredictionInput{
			ModelID: model.ID,
			Features: map[string]interface{}{
				"value":    rng.Float64() * 100,
				"category": categories[rng.Intn(len(categories))],
			},
			Prediction:      rng.Intn(2),
			PredictionProba: []float64{rng.Float64(), rng.Float64()},
			Timestamp:       &ts,
		}
	}

	// Log predictions in batch
	start := time.Now()
	count, err := client.LogPredictionsBatch(ctx, predictions)
	if err != nil {
		log.Fatalf("Failed to log batch predictions: %v", err)
	}
	elapsed := time.Since(start)

	fmt.Printf("Logged %d predictions in %v\n", count, elapsed)
	fmt.Printf("Rate: %.2f predictions/second\n", float64(count)/elapsed.Seconds())

	// List predictions
	preds, err := client.ListPredictions(ctx, &sentinel.ListPredictionsOptions{
		ModelID:  model.ID,
		PageSize: 10,
	})
	if err != nil {
		log.Fatalf("Failed to list predictions: %v", err)
	}
	fmt.Printf("Total predictions stored: %d\n", preds.Total)
}
