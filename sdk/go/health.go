package sentinel

import "context"

// HealthCheck performs a health check on the API.
func (c *Client) HealthCheck(ctx context.Context) (*HealthStatus, error) {
	var result HealthStatus
	if err := c.get(ctx, "/health", nil, &result); err != nil {
		return nil, err
	}
	return &result, nil
}

// ReadinessCheck performs a readiness check on the API.
func (c *Client) ReadinessCheck(ctx context.Context) (*HealthStatus, error) {
	var result HealthStatus
	if err := c.get(ctx, "/ready", nil, &result); err != nil {
		return nil, err
	}
	return &result, nil
}

// Ping checks if the API is reachable.
func (c *Client) Ping(ctx context.Context) error {
	_, err := c.HealthCheck(ctx)
	return err
}
