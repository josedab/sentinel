package sentinel

import (
	"context"
	"fmt"
	"net/url"
	"strconv"
	"time"
)

// DriftStatusResponse represents the drift status response.
type DriftStatusResponse struct {
	ModelID        string        `json:"model_id"`
	OverallStatus  DriftStatus   `json:"overall_status"`
	OverallScore   float64       `json:"overall_score"`
	Timestamp      time.Time     `json:"timestamp"`
	FeatureResults []DriftResult `json:"feature_results"`
}

// TriggerDriftCheckInput represents input for triggering a drift check.
type TriggerDriftCheckInput struct {
	StartTime *time.Time `json:"start_time,omitempty"`
	EndTime   *time.Time `json:"end_time,omitempty"`
}

// ListDriftHistoryOptions represents options for listing drift history.
type ListDriftHistoryOptions struct {
	StartTime *time.Time
	EndTime   *time.Time
	Page      int
	PageSize  int
}

// GetDriftStatus gets the current drift status for a model.
func (c *Client) GetDriftStatus(ctx context.Context, modelID string) (*DriftStatusResponse, error) {
	if modelID == "" {
		return nil, &ValidationError{Field: "modelID", Message: "modelID is required"}
	}

	var result DriftStatusResponse
	if err := c.get(ctx, fmt.Sprintf("/drift/%s/status", modelID), nil, &result); err != nil {
		return nil, err
	}
	return &result, nil
}

// TriggerDriftCheck triggers an immediate drift check for a model.
func (c *Client) TriggerDriftCheck(ctx context.Context, modelID string, input *TriggerDriftCheckInput) (*DriftReport, error) {
	if modelID == "" {
		return nil, &ValidationError{Field: "modelID", Message: "modelID is required"}
	}

	body := input
	if body == nil {
		body = &TriggerDriftCheckInput{}
	}

	var result DriftReport
	if err := c.post(ctx, fmt.Sprintf("/drift/%s/check", modelID), body, &result); err != nil {
		return nil, err
	}
	return &result, nil
}

// GetDriftReport gets a specific drift report by ID.
func (c *Client) GetDriftReport(ctx context.Context, reportID string) (*DriftReport, error) {
	if reportID == "" {
		return nil, &ValidationError{Field: "reportID", Message: "reportID is required"}
	}

	var result DriftReport
	if err := c.get(ctx, fmt.Sprintf("/drift/reports/%s", reportID), nil, &result); err != nil {
		return nil, err
	}
	return &result, nil
}

// ListDriftHistory lists drift reports for a model.
func (c *Client) ListDriftHistory(ctx context.Context, modelID string, opts *ListDriftHistoryOptions) (*PaginatedResponse[DriftReport], error) {
	if modelID == "" {
		return nil, &ValidationError{Field: "modelID", Message: "modelID is required"}
	}

	params := url.Values{}
	if opts != nil {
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

	var result PaginatedResponse[DriftReport]
	if err := c.get(ctx, fmt.Sprintf("/drift/%s/history", modelID), params, &result); err != nil {
		return nil, err
	}
	return &result, nil
}
