// Drift monitoring example demonstrating continuous drift detection.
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
		Name:           "drift-monitoring-example",
		PredictionType: "classification",
		Features: []sentinel.FeatureInput{
			{Name: "amount", DataType: sentinel.DataTypeNumeric},
			{Name: "frequency", DataType: sentinel.DataTypeNumeric},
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
			"amount": {
				"type":      "numeric",
				"mean":      100.0,
				"std":       20.0,
				"min":       10.0,
				"max":       200.0,
				"n_samples": 1000,
			},
			"frequency": {
				"type":      "numeric",
				"mean":      5.0,
				"std":       2.0,
				"min":       1.0,
				"max":       10.0,
				"n_samples": 1000,
			},
		},
	})
	if err != nil {
		log.Fatalf("Failed to set reference data: %v", err)
	}
	fmt.Println("Set reference data")

	// Simulate predictions with gradual drift
	rng := rand.New(rand.NewSource(time.Now().UnixNano()))
	fmt.Println("Logging predictions with simulated drift...")

	for batch := 0; batch < 5; batch++ {
		// Drift factor increases with each batch
		driftFactor := float64(batch) * 0.1

		predictions := make([]sentinel.LogPredictionInput, 50)
		for i := 0; i < 50; i++ {
			// Apply drift to the 'amount' feature
			baseAmount := 100.0 + (driftFactor * 50.0)
			amount := baseAmount + rng.NormFloat64()*20.0
			frequency := 5.0 + rng.NormFloat64()*2.0

			predictions[i] = sentinel.LogPredictionInput{
				ModelID: model.ID,
				Features: map[string]interface{}{
					"amount":    amount,
					"frequency": frequency,
				},
				Prediction: rng.Intn(2),
			}
		}

		count, err := client.LogPredictionsBatch(ctx, predictions)
		if err != nil {
			log.Printf("Failed to log batch %d: %v", batch, err)
			continue
		}
		fmt.Printf("Batch %d: Logged %d predictions (drift factor: %.1f)\n", batch+1, count, driftFactor)
	}

	// Trigger drift check
	fmt.Println("\nTriggering drift check...")
	report, err := client.TriggerDriftCheck(ctx, model.ID, nil)
	if err != nil {
		log.Fatalf("Failed to trigger drift check: %v", err)
	}

	fmt.Printf("\nDrift Report:\n")
	fmt.Printf("  Overall Status: %s\n", report.OverallStatus)
	fmt.Printf("  Overall Score: %.4f\n", report.OverallScore)
	fmt.Printf("  Samples Analyzed: %d\n", report.NCurrent)

	fmt.Printf("\nFeature Results:\n")
	for _, result := range report.FeatureResults {
		statusIcon := "✓"
		if result.Status.IsDrifted() {
			statusIcon = "⚠"
		}
		if result.Status == sentinel.DriftStatusCritical {
			statusIcon = "✗"
		}
		fmt.Printf("  %s %s: score=%.4f status=%s\n",
			statusIcon, result.FeatureName, result.DriftScore, result.Status)
	}

	// List drift history
	history, err := client.ListDriftHistory(ctx, model.ID, &sentinel.ListDriftHistoryOptions{
		PageSize: 5,
	})
	if err != nil {
		log.Printf("Failed to get drift history: %v", err)
	} else {
		fmt.Printf("\nDrift History: %d reports\n", history.Total)
	}

	// Check alerts
	alerts, err := client.GetAlertsByModel(ctx, model.ID)
	if err != nil {
		log.Printf("Failed to get alerts: %v", err)
	} else {
		fmt.Printf("\nAlerts: %d total\n", alerts.Total)
		for _, alert := range alerts.Items {
			fmt.Printf("  - [%s] %s: %s\n", alert.Severity, alert.Title, alert.Message)
		}
	}
}
