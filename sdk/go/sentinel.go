// Package sentinel provides a Go client for the Sentinel ML Monitoring API.
//
// Sentinel is a real-time ML monitoring platform for detecting data drift,
// feature drift, and prediction distribution changes in machine learning models.
//
// Basic usage:
//
//	client := sentinel.NewClient(
//	    sentinel.WithBaseURL("http://localhost:8000"),
//	    sentinel.WithAPIKey("your-api-key"),
//	)
//
//	// Register a model
//	model, err := client.RegisterModel(ctx, sentinel.RegisterModelInput{
//	    Name:           "my-model",
//	    PredictionType: "classification",
//	    Features: []sentinel.FeatureInput{
//	        {Name: "age", DataType: sentinel.DataTypeNumeric},
//	        {Name: "gender", DataType: sentinel.DataTypeCategorical},
//	    },
//	})
//
//	// Log a prediction
//	predID, err := client.LogPrediction(ctx, sentinel.LogPredictionInput{
//	    ModelID:    model.ID,
//	    Features:   map[string]interface{}{"age": 25, "gender": "male"},
//	    Prediction: 1,
//	})
//
//	// Check drift status
//	status, err := client.GetDriftStatus(ctx, model.ID)
package sentinel

// Version of the Go SDK
const Version = "0.1.0"
