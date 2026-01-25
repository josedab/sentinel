package sentinel

import (
	"errors"
	"net/http"
	"testing"
)

func TestAPIError(t *testing.T) {
	t.Run("Error message without request ID", func(t *testing.T) {
		err := &APIError{
			StatusCode: 404,
			Message:    "Not found",
		}

		expected := "sentinel API error (status 404): Not found"
		if err.Error() != expected {
			t.Errorf("expected %q, got %q", expected, err.Error())
		}
	})

	t.Run("Error message with request ID", func(t *testing.T) {
		err := &APIError{
			StatusCode: 500,
			Message:    "Internal error",
			RequestID:  "req-123",
		}

		expected := "sentinel API error (status 500, request req-123): Internal error"
		if err.Error() != expected {
			t.Errorf("expected %q, got %q", expected, err.Error())
		}
	})

	t.Run("IsNotFound", func(t *testing.T) {
		notFound := &APIError{StatusCode: http.StatusNotFound}
		ok := &APIError{StatusCode: http.StatusOK}

		if !notFound.IsNotFound() {
			t.Error("expected IsNotFound to return true for 404")
		}
		if ok.IsNotFound() {
			t.Error("expected IsNotFound to return false for 200")
		}
	})

	t.Run("IsConflict", func(t *testing.T) {
		conflict := &APIError{StatusCode: http.StatusConflict}
		ok := &APIError{StatusCode: http.StatusOK}

		if !conflict.IsConflict() {
			t.Error("expected IsConflict to return true for 409")
		}
		if ok.IsConflict() {
			t.Error("expected IsConflict to return false for 200")
		}
	})

	t.Run("IsUnauthorized", func(t *testing.T) {
		unauthorized := &APIError{StatusCode: http.StatusUnauthorized}
		ok := &APIError{StatusCode: http.StatusOK}

		if !unauthorized.IsUnauthorized() {
			t.Error("expected IsUnauthorized to return true for 401")
		}
		if ok.IsUnauthorized() {
			t.Error("expected IsUnauthorized to return false for 200")
		}
	})

	t.Run("IsForbidden", func(t *testing.T) {
		forbidden := &APIError{StatusCode: http.StatusForbidden}
		ok := &APIError{StatusCode: http.StatusOK}

		if !forbidden.IsForbidden() {
			t.Error("expected IsForbidden to return true for 403")
		}
		if ok.IsForbidden() {
			t.Error("expected IsForbidden to return false for 200")
		}
	})

	t.Run("IsServerError", func(t *testing.T) {
		tests := []struct {
			statusCode int
			expected   bool
		}{
			{500, true},
			{501, true},
			{502, true},
			{503, true},
			{599, true},
			{400, false},
			{404, false},
			{200, false},
		}

		for _, tc := range tests {
			err := &APIError{StatusCode: tc.statusCode}
			if err.IsServerError() != tc.expected {
				t.Errorf("IsServerError for %d: expected %v, got %v",
					tc.statusCode, tc.expected, err.IsServerError())
			}
		}
	})

	t.Run("IsRetryable", func(t *testing.T) {
		tests := []struct {
			statusCode int
			expected   bool
		}{
			{http.StatusTooManyRequests, true},
			{http.StatusServiceUnavailable, true},
			{http.StatusGatewayTimeout, true},
			{http.StatusInternalServerError, false},
			{http.StatusNotFound, false},
			{http.StatusBadRequest, false},
		}

		for _, tc := range tests {
			err := &APIError{StatusCode: tc.statusCode}
			if err.IsRetryable() != tc.expected {
				t.Errorf("IsRetryable for %d: expected %v, got %v",
					tc.statusCode, tc.expected, err.IsRetryable())
			}
		}
	})
}

func TestConnectionError(t *testing.T) {
	t.Run("Error message", func(t *testing.T) {
		cause := errors.New("connection refused")
		err := &ConnectionError{
			URL:   "http://localhost:8000",
			Cause: cause,
		}

		expected := "failed to connect to http://localhost:8000: connection refused"
		if err.Error() != expected {
			t.Errorf("expected %q, got %q", expected, err.Error())
		}
	})

	t.Run("Unwrap returns cause", func(t *testing.T) {
		cause := errors.New("connection refused")
		err := &ConnectionError{
			URL:   "http://localhost:8000",
			Cause: cause,
		}

		if err.Unwrap() != cause {
			t.Error("expected Unwrap to return the cause")
		}
	})
}

func TestValidationError(t *testing.T) {
	err := &ValidationError{
		Field:   "name",
		Message: "cannot be empty",
	}

	expected := "validation error for name: cannot be empty"
	if err.Error() != expected {
		t.Errorf("expected %q, got %q", expected, err.Error())
	}
}

func TestTimeoutError(t *testing.T) {
	err := &TimeoutError{
		Operation: "health check",
		Duration:  "30s",
	}

	expected := "operation health check timed out after 30s"
	if err.Error() != expected {
		t.Errorf("expected %q, got %q", expected, err.Error())
	}
}

func TestIsAPIError(t *testing.T) {
	t.Run("returns true for APIError", func(t *testing.T) {
		err := &APIError{StatusCode: 404}
		if !IsAPIError(err) {
			t.Error("expected IsAPIError to return true")
		}
	})

	t.Run("returns false for other errors", func(t *testing.T) {
		err := errors.New("generic error")
		if IsAPIError(err) {
			t.Error("expected IsAPIError to return false")
		}
	})
}

func TestIsNotFoundHelper(t *testing.T) {
	t.Run("returns true for 404 APIError", func(t *testing.T) {
		err := &APIError{StatusCode: http.StatusNotFound}
		if !IsNotFound(err) {
			t.Error("expected IsNotFound to return true")
		}
	})

	t.Run("returns false for other APIErrors", func(t *testing.T) {
		err := &APIError{StatusCode: http.StatusOK}
		if IsNotFound(err) {
			t.Error("expected IsNotFound to return false")
		}
	})

	t.Run("returns false for non-APIErrors", func(t *testing.T) {
		err := errors.New("generic error")
		if IsNotFound(err) {
			t.Error("expected IsNotFound to return false for non-APIError")
		}
	})
}

func TestIsConflictHelper(t *testing.T) {
	t.Run("returns true for 409 APIError", func(t *testing.T) {
		err := &APIError{StatusCode: http.StatusConflict}
		if !IsConflict(err) {
			t.Error("expected IsConflict to return true")
		}
	})

	t.Run("returns false for other APIErrors", func(t *testing.T) {
		err := &APIError{StatusCode: http.StatusOK}
		if IsConflict(err) {
			t.Error("expected IsConflict to return false")
		}
	})

	t.Run("returns false for non-APIErrors", func(t *testing.T) {
		err := errors.New("generic error")
		if IsConflict(err) {
			t.Error("expected IsConflict to return false for non-APIError")
		}
	})
}
