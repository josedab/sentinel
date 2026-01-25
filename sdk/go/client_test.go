package sentinel

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"
)

func TestNewClient(t *testing.T) {
	t.Run("default values", func(t *testing.T) {
		client := NewClient()

		if client.baseURL != DefaultBaseURL {
			t.Errorf("expected baseURL %s, got %s", DefaultBaseURL, client.baseURL)
		}
		if client.timeout != DefaultTimeout {
			t.Errorf("expected timeout %v, got %v", DefaultTimeout, client.timeout)
		}
		if client.apiKey != "" {
			t.Errorf("expected empty apiKey, got %s", client.apiKey)
		}
	})

	t.Run("with options", func(t *testing.T) {
		client := NewClient(
			WithBaseURL("https://api.example.com"),
			WithAPIKey("test-key"),
			WithTimeout(60*time.Second),
		)

		if client.baseURL != "https://api.example.com" {
			t.Errorf("expected baseURL https://api.example.com, got %s", client.baseURL)
		}
		if client.apiKey != "test-key" {
			t.Errorf("expected apiKey test-key, got %s", client.apiKey)
		}
		if client.timeout != 60*time.Second {
			t.Errorf("expected timeout 60s, got %v", client.timeout)
		}
	})

	t.Run("strips trailing slash from URL", func(t *testing.T) {
		client := NewClient(WithBaseURL("https://api.example.com/"))

		if client.baseURL != "https://api.example.com" {
			t.Errorf("expected trailing slash stripped, got %s", client.baseURL)
		}
	})

	t.Run("with custom HTTP client", func(t *testing.T) {
		customClient := &http.Client{Timeout: 5 * time.Second}
		client := NewClient(WithHTTPClient(customClient))

		if client.httpClient != customClient {
			t.Error("expected custom HTTP client to be used")
		}
	})

	t.Run("with retry settings", func(t *testing.T) {
		client := NewClient(WithRetry(5, 2*time.Second))

		if client.maxRetries != 5 {
			t.Errorf("expected maxRetries 5, got %d", client.maxRetries)
		}
		if client.retryDelay != 2*time.Second {
			t.Errorf("expected retryDelay 2s, got %v", client.retryDelay)
		}
	})
}

func TestClientRequest(t *testing.T) {
	t.Run("successful GET request", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if r.Method != http.MethodGet {
				t.Errorf("expected GET, got %s", r.Method)
			}
			w.Header().Set("Content-Type", "application/json")
			json.NewEncoder(w).Encode(map[string]string{"status": "ok"})
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		var result map[string]string
		err := client.get(context.Background(), "/test", nil, &result)

		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if result["status"] != "ok" {
			t.Errorf("expected status ok, got %s", result["status"])
		}
	})

	t.Run("successful POST request", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if r.Method != http.MethodPost {
				t.Errorf("expected POST, got %s", r.Method)
			}
			if r.Header.Get("Content-Type") != "application/json" {
				t.Errorf("expected Content-Type application/json")
			}

			var body map[string]string
			json.NewDecoder(r.Body).Decode(&body)
			if body["name"] != "test" {
				t.Errorf("expected name=test in body")
			}

			w.Header().Set("Content-Type", "application/json")
			json.NewEncoder(w).Encode(map[string]string{"id": "123"})
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		var result map[string]string
		err := client.post(context.Background(), "/test", map[string]string{"name": "test"}, &result)

		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if result["id"] != "123" {
			t.Errorf("expected id 123, got %s", result["id"])
		}
	})

	t.Run("sets API key header", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			apiKey := r.Header.Get("X-API-Key")
			if apiKey != "secret-key" {
				t.Errorf("expected X-API-Key secret-key, got %s", apiKey)
			}
			w.WriteHeader(http.StatusOK)
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL), WithAPIKey("secret-key"))
		client.get(context.Background(), "/test", nil, nil)
	})

	t.Run("handles 404 error", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			w.WriteHeader(http.StatusNotFound)
			json.NewEncoder(w).Encode(map[string]string{"detail": "Not found"})
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		err := client.get(context.Background(), "/missing", nil, nil)

		if err == nil {
			t.Fatal("expected error, got nil")
		}
		if !IsNotFound(err) {
			t.Errorf("expected not found error, got %v", err)
		}
	})

	t.Run("handles 409 conflict error", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			w.WriteHeader(http.StatusConflict)
			json.NewEncoder(w).Encode(map[string]string{"detail": "Already exists"})
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		err := client.post(context.Background(), "/create", nil, nil)

		if err == nil {
			t.Fatal("expected error, got nil")
		}
		if !IsConflict(err) {
			t.Errorf("expected conflict error, got %v", err)
		}
	})

	t.Run("retries on server error", func(t *testing.T) {
		attempts := 0
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			attempts++
			if attempts < 2 {
				w.WriteHeader(http.StatusServiceUnavailable)
				return
			}
			w.WriteHeader(http.StatusOK)
		}))
		defer server.Close()

		client := NewClient(
			WithBaseURL(server.URL),
			WithRetry(3, 10*time.Millisecond),
		)

		err := client.get(context.Background(), "/test", nil, nil)

		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if attempts != 2 {
			t.Errorf("expected 2 attempts, got %d", attempts)
		}
	})

	t.Run("respects context cancellation", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			time.Sleep(100 * time.Millisecond)
			w.WriteHeader(http.StatusOK)
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		ctx, cancel := context.WithTimeout(context.Background(), 10*time.Millisecond)
		defer cancel()

		err := client.get(ctx, "/test", nil, nil)

		if err == nil {
			t.Fatal("expected context cancellation error")
		}
	})

	t.Run("DELETE request", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if r.Method != http.MethodDelete {
				t.Errorf("expected DELETE, got %s", r.Method)
			}
			w.WriteHeader(http.StatusNoContent)
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		err := client.delete(context.Background(), "/test/123")

		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
	})
}

func TestClientUserAgent(t *testing.T) {
	server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		userAgent := r.Header.Get("User-Agent")
		if userAgent != DefaultUserAgent {
			t.Errorf("expected User-Agent %s, got %s", DefaultUserAgent, userAgent)
		}
		w.WriteHeader(http.StatusOK)
	}))
	defer server.Close()

	client := NewClient(WithBaseURL(server.URL))
	client.get(context.Background(), "/test", nil, nil)
}
