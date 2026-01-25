package sentinel

import (
	"context"
	"net/url"
	"strconv"
	"time"
)

// LogPredictionInput represents input for logging a single prediction.
type LogPredictionInput struct {
	ModelID         string                 `json:"model_id"`
	Features        map[string]interface{} `json:"features"`
	Prediction      interface{}            `json:"prediction"`
	PredictionProba []float64              `json:"prediction_proba,omitempty"`
	Actual          interface{}            `json:"actual,omitempty"`
	Timestamp       *time.Time             `json:"timestamp,omitempty"`
	Metadata        map[string]interface{} `json:"metadata,omitempty"`
}

// LogPredictionResponse represents the response from logging a prediction.
type LogPredictionResponse struct {
	ID string `json:"id"`
}

// BatchPredictionInput represents input for batch prediction logging.
type BatchPredictionInput struct {
	Predictions []LogPredictionInput `json:"predictions"`
}

// BatchPredictionResponse represents the response from batch prediction logging.
type BatchPredictionResponse struct {
	Count int `json:"count"`
}

// ListPredictionsOptions represents options for listing predictions.
type ListPredictionsOptions struct {
	ModelID   string
	StartTime *time.Time
	EndTime   *time.Time
	Page      int
	PageSize  int
}

// LogPrediction logs a single prediction to Sentinel.
func (c *Client) LogPrediction(ctx context.Context, input LogPredictionInput) (string, error) {
	if input.ModelID == "" {
		return "", &ValidationError{Field: "model_id", Message: "model_id is required"}
	}
	if input.Features == nil {
		return "", &ValidationError{Field: "features", Message: "features is required"}
	}

	var result LogPredictionResponse
	if err := c.post(ctx, "/predictions", input, &result); err != nil {
		return "", err
	}
	return result.ID, nil
}

// LogPredictionsBatch logs multiple predictions in a single request.
func (c *Client) LogPredictionsBatch(ctx context.Context, predictions []LogPredictionInput) (int, error) {
	if len(predictions) == 0 {
		return 0, &ValidationError{Field: "predictions", Message: "at least one prediction is required"}
	}

	// Validate each prediction
	for i, p := range predictions {
		if p.ModelID == "" {
			return 0, &ValidationError{
				Field:   "predictions",
				Message: "model_id is required for prediction at index " + strconv.Itoa(i),
			}
		}
		if p.Features == nil {
			return 0, &ValidationError{
				Field:   "predictions",
				Message: "features is required for prediction at index " + strconv.Itoa(i),
			}
		}
	}

	input := BatchPredictionInput{Predictions: predictions}
	var result BatchPredictionResponse
	if err := c.post(ctx, "/predictions/batch", input, &result); err != nil {
		return 0, err
	}
	return result.Count, nil
}

// ListPredictions lists predictions with optional filtering.
func (c *Client) ListPredictions(ctx context.Context, opts *ListPredictionsOptions) (*PaginatedResponse[Prediction], error) {
	params := url.Values{}

	if opts != nil {
		if opts.ModelID != "" {
			params.Set("model_id", opts.ModelID)
		}
		if opts.StartTime != nil {
			params.Set("start_time", opts.StartTime.Format(time.RFC3339))
		}
		if opts.EndTime != nil {
			params.Set("end_time", opts.EndTime.Format(time.RFC3339))
		}
		if opts.Page > 0 {
			params.Set("page", strconv.Itoa(opts.Page))
		}
		if opts.PageSize > 0 {
			params.Set("page_size", strconv.Itoa(opts.PageSize))
		}
	}

	var result PaginatedResponse[Prediction]
	if err := c.get(ctx, "/predictions", params, &result); err != nil {
		return nil, err
	}
	return &result, nil
}
