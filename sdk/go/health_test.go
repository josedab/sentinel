package sentinel

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestHealthCheck(t *testing.T) {
	t.Run("healthy response", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if r.URL.Path != "/health" {
				t.Errorf("expected /health, got %s", r.URL.Path)
			}
			json.NewEncoder(w).Encode(HealthResponse{
				Status:  "healthy",
				Version: "1.0.0",
			})
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		health, err := client.HealthCheck(context.Background())

		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if health.Status != "healthy" {
			t.Errorf("expected status healthy, got %s", health.Status)
		}
		if health.Version != "1.0.0" {
			t.Errorf("expected version 1.0.0, got %s", health.Version)
		}
	})

	t.Run("unhealthy response", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			w.WriteHeader(http.StatusServiceUnavailable)
			json.NewEncoder(w).Encode(map[string]string{"detail": "Service unavailable"})
		}))
		defer server.Close()

		client := NewClient(
			WithBaseURL(server.URL),
			WithRetry(0, 0), // Disable retries for this test
		)

		_, err := client.HealthCheck(context.Background())

		if err == nil {
			t.Fatal("expected error for unhealthy service")
		}
	})
}

func TestReadinessCheck(t *testing.T) {
	t.Run("ready response", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if r.URL.Path != "/ready" {
				t.Errorf("expected /ready, got %s", r.URL.Path)
			}
			json.NewEncoder(w).Encode(ReadinessResponse{
				Ready: true,
			})
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		readiness, err := client.ReadinessCheck(context.Background())

		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if !readiness.Ready {
			t.Error("expected ready to be true")
		}
	})

	t.Run("not ready response", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			json.NewEncoder(w).Encode(ReadinessResponse{
				Ready: false,
			})
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		readiness, err := client.ReadinessCheck(context.Background())

		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if readiness.Ready {
			t.Error("expected ready to be false")
		}
	})
}

func TestPing(t *testing.T) {
	t.Run("successful ping", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if r.URL.Path != "/health" {
				t.Errorf("expected /health, got %s", r.URL.Path)
			}
			json.NewEncoder(w).Encode(HealthResponse{Status: "healthy"})
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		err := client.Ping(context.Background())

		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
	})

	t.Run("failed ping", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			w.WriteHeader(http.StatusInternalServerError)
		}))
		defer server.Close()

		client := NewClient(
			WithBaseURL(server.URL),
			WithRetry(0, 0),
		)

		err := client.Ping(context.Background())

		if err == nil {
			t.Fatal("expected error for failed ping")
		}
	})
}
