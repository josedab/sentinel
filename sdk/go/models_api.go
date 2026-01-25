package sentinel

import (
	"context"
	"fmt"
	"net/url"
	"strconv"
)

// FeatureInput represents input for creating a feature.
type FeatureInput struct {
	Name        string   `json:"name"`
	DataType    DataType `json:"data_type"`
	Description string   `json:"description,omitempty"`
	Importance  *float64 `json:"importance,omitempty"`
}

// RegisterModelInput represents input for registering a model.
type RegisterModelInput struct {
	Name                      string                 `json:"name"`
	Version                   string                 `json:"version,omitempty"`
	Description               string                 `json:"description,omitempty"`
	Features                  []FeatureInput         `json:"features,omitempty"`
	PredictionType            string                 `json:"prediction_type,omitempty"`
	DriftCheckIntervalMinutes int                    `json:"drift_check_interval_minutes,omitempty"`
	MinSamplesForDrift        int                    `json:"min_samples_for_drift,omitempty"`
	WarningThreshold          float64                `json:"warning_threshold,omitempty"`
	CriticalThreshold         float64                `json:"critical_threshold,omitempty"`
	AlertOnWarning            *bool                  `json:"alert_on_warning,omitempty"`
	AlertOnCritical           *bool                  `json:"alert_on_critical,omitempty"`
	AlertChannels             []string               `json:"alert_channels,omitempty"`
	Metadata                  map[string]interface{} `json:"metadata,omitempty"`
}

// UpdateModelInput represents input for updating a model.
type UpdateModelInput struct {
	Description               string                 `json:"description,omitempty"`
	DriftCheckIntervalMinutes int                    `json:"drift_check_interval_minutes,omitempty"`
	MinSamplesForDrift        int                    `json:"min_samples_for_drift,omitempty"`
	WarningThreshold          float64                `json:"warning_threshold,omitempty"`
	CriticalThreshold         float64                `json:"critical_threshold,omitempty"`
	AlertOnWarning            *bool                  `json:"alert_on_warning,omitempty"`
	AlertOnCritical           *bool                  `json:"alert_on_critical,omitempty"`
	AlertChannels             []string               `json:"alert_channels,omitempty"`
	Metadata                  map[string]interface{} `json:"metadata,omitempty"`
}

// ListModelsOptions represents options for listing models.
type ListModelsOptions struct {
	Page     int
	PageSize int
}

// RegisterModel registers a new model with Sentinel.
func (c *Client) RegisterModel(ctx context.Context, input RegisterModelInput) (*Model, error) {
	if input.Name == "" {
		return nil, &ValidationError{Field: "name", Message: "name is required"}
	}

	// Set defaults
	if input.Version == "" {
		input.Version = "1.0.0"
	}
	if input.PredictionType == "" {
		input.PredictionType = "classification"
	}

	var result Model
	if err := c.post(ctx, "/models", input, &result); err != nil {
		return nil, err
	}
	return &result, nil
}

// GetModel retrieves a model by ID.
func (c *Client) GetModel(ctx context.Context, modelID string) (*Model, error) {
	if modelID == "" {
		return nil, &ValidationError{Field: "modelID", Message: "modelID is required"}
	}

	var result Model
	if err := c.get(ctx, fmt.Sprintf("/models/%s", modelID), nil, &result); err != nil {
		return nil, err
	}
	return &result, nil
}

// ListModels lists all registered models.
func (c *Client) ListModels(ctx context.Context, opts *ListModelsOptions) (*PaginatedResponse[Model], error) {
	params := url.Values{}
	if opts != nil {
		if opts.Page > 0 {
			params.Set("page", strconv.Itoa(opts.Page))
		}
		if opts.PageSize > 0 {
			params.Set("page_size", strconv.Itoa(opts.PageSize))
		}
	}

	var result PaginatedResponse[Model]
	if err := c.get(ctx, "/models", params, &result); err != nil {
		return nil, err
	}
	return &result, nil
}

// UpdateModel updates an existing model.
func (c *Client) UpdateModel(ctx context.Context, modelID string, input UpdateModelInput) (*Model, error) {
	if modelID == "" {
		return nil, &ValidationError{Field: "modelID", Message: "modelID is required"}
	}

	var result Model
	if err := c.put(ctx, fmt.Sprintf("/models/%s", modelID), input, &result); err != nil {
		return nil, err
	}
	return &result, nil
}

// DeleteModel deletes a model and all associated data.
func (c *Client) DeleteModel(ctx context.Context, modelID string) error {
	if modelID == "" {
		return &ValidationError{Field: "modelID", Message: "modelID is required"}
	}

	return c.delete(ctx, fmt.Sprintf("/models/%s", modelID))
}

// SetReferenceDataInput represents input for setting reference data.
type SetReferenceDataInput struct {
	FeatureStatistics    map[string]map[string]interface{} `json:"feature_statistics"`
	NSamples             int                               `json:"n_samples"`
	PredictionStatistics map[string]interface{}            `json:"prediction_statistics,omitempty"`
}

// SetReferenceData sets reference data for a model.
func (c *Client) SetReferenceData(ctx context.Context, modelID string, input SetReferenceDataInput) (*ReferenceDataset, error) {
	if modelID == "" {
		return nil, &ValidationError{Field: "modelID", Message: "modelID is required"}
	}
	if input.NSamples <= 0 {
		return nil, &ValidationError{Field: "n_samples", Message: "n_samples must be positive"}
	}

	var result ReferenceDataset
	if err := c.post(ctx, fmt.Sprintf("/models/%s/reference", modelID), input, &result); err != nil {
		return nil, err
	}
	return &result, nil
}

// GetReferenceData gets the reference data for a model.
func (c *Client) GetReferenceData(ctx context.Context, modelID string) (*ReferenceDataset, error) {
	if modelID == "" {
		return nil, &ValidationError{Field: "modelID", Message: "modelID is required"}
	}

	var result ReferenceDataset
	if err := c.get(ctx, fmt.Sprintf("/models/%s/reference", modelID), nil, &result); err != nil {
		return nil, err
	}
	return &result, nil
}
