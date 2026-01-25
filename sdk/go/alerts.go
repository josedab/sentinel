package sentinel

import (
	"context"
	"fmt"
	"net/url"
	"strconv"
)

// ListAlertsOptions represents options for listing alerts.
type ListAlertsOptions struct {
	ModelID      string
	Acknowledged *bool
	Page         int
	PageSize     int
}

// AcknowledgeAlertInput represents input for acknowledging an alert.
type AcknowledgeAlertInput struct {
	AcknowledgedBy string `json:"acknowledged_by,omitempty"`
}

// ListAlerts lists alerts with optional filtering.
func (c *Client) ListAlerts(ctx context.Context, opts *ListAlertsOptions) (*PaginatedResponse[Alert], error) {
	params := url.Values{}

	if opts != nil {
		if opts.ModelID != "" {
			params.Set("model_id", opts.ModelID)
		}
		if opts.Acknowledged != nil {
			params.Set("acknowledged", strconv.FormatBool(*opts.Acknowledged))
		}
		if opts.Page > 0 {
			params.Set("page", strconv.Itoa(opts.Page))
		}
		if opts.PageSize > 0 {
			params.Set("page_size", strconv.Itoa(opts.PageSize))
		}
	}

	var result PaginatedResponse[Alert]
	if err := c.get(ctx, "/alerts", params, &result); err != nil {
		return nil, err
	}
	return &result, nil
}

// GetAlert gets an alert by ID.
func (c *Client) GetAlert(ctx context.Context, alertID string) (*Alert, error) {
	if alertID == "" {
		return nil, &ValidationError{Field: "alertID", Message: "alertID is required"}
	}

	var result Alert
	if err := c.get(ctx, fmt.Sprintf("/alerts/%s", alertID), nil, &result); err != nil {
		return nil, err
	}
	return &result, nil
}

// AcknowledgeAlert acknowledges an alert.
func (c *Client) AcknowledgeAlert(ctx context.Context, alertID string, acknowledgedBy string) (*Alert, error) {
	if alertID == "" {
		return nil, &ValidationError{Field: "alertID", Message: "alertID is required"}
	}

	input := AcknowledgeAlertInput{AcknowledgedBy: acknowledgedBy}

	var result Alert
	if err := c.post(ctx, fmt.Sprintf("/alerts/%s/acknowledge", alertID), input, &result); err != nil {
		return nil, err
	}
	return &result, nil
}

// GetUnacknowledgedAlerts is a convenience method to get all unacknowledged alerts.
func (c *Client) GetUnacknowledgedAlerts(ctx context.Context) (*PaginatedResponse[Alert], error) {
	acknowledged := false
	return c.ListAlerts(ctx, &ListAlertsOptions{
		Acknowledged: &acknowledged,
		PageSize:     1000,
	})
}

// GetAlertsByModel is a convenience method to get alerts for a specific model.
func (c *Client) GetAlertsByModel(ctx context.Context, modelID string) (*PaginatedResponse[Alert], error) {
	return c.ListAlerts(ctx, &ListAlertsOptions{
		ModelID:  modelID,
		PageSize: 1000,
	})
}
