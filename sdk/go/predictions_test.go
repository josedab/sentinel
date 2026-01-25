package sentinel

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"
)

func TestLogPrediction(t *testing.T) {
	t.Run("successful log", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if r.Method != http.MethodPost {
				t.Errorf("expected POST, got %s", r.Method)
			}
			if r.URL.Path != "/api/v1/predictions" {
				t.Errorf("expected /api/v1/predictions, got %s", r.URL.Path)
			}

			var input LogPredictionInput
			json.NewDecoder(r.Body).Decode(&input)

			if input.ModelID != "model-123" {
				t.Errorf("expected model_id model-123, got %s", input.ModelID)
			}

			w.Header().Set("Content-Type", "application/json")
			json.NewEncoder(w).Encode(map[string]string{"id": "pred-456"})
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		predID, err := client.LogPrediction(context.Background(), LogPredictionInput{
			ModelID: "model-123",
			Features: map[string]interface{}{
				"feature1": 1.5,
				"feature2": "A",
			},
			Prediction:      1,
			PredictionProba: []float64{0.2, 0.8},
		})

		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if predID != "pred-456" {
			t.Errorf("expected pred-456, got %s", predID)
		}
	})
}

func TestLogPredictionsBatch(t *testing.T) {
	t.Run("successful batch log", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if r.Method != http.MethodPost {
				t.Errorf("expected POST, got %s", r.Method)
			}
			if r.URL.Path != "/api/v1/predictions/batch" {
				t.Errorf("expected /api/v1/predictions/batch, got %s", r.URL.Path)
			}

			var input []LogPredictionInput
			json.NewDecoder(r.Body).Decode(&input)

			if len(input) != 2 {
				t.Errorf("expected 2 predictions, got %d", len(input))
			}

			w.Header().Set("Content-Type", "application/json")
			json.NewEncoder(w).Encode(map[string]int{"count": 2})
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		predictions := []LogPredictionInput{
			{ModelID: "model-123", Features: map[string]interface{}{"f1": 1.0}, Prediction: 0},
			{ModelID: "model-123", Features: map[string]interface{}{"f1": 2.0}, Prediction: 1},
		}

		count, err := client.LogPredictionsBatch(context.Background(), predictions)

		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if count != 2 {
			t.Errorf("expected count 2, got %d", count)
		}
	})
}

func TestListPredictions(t *testing.T) {
	t.Run("successful list", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if r.URL.Path != "/api/v1/predictions" {
				t.Errorf("expected /api/v1/predictions, got %s", r.URL.Path)
			}

			query := r.URL.Query()
			if query.Get("model_id") != "model-123" {
				t.Errorf("expected model_id=model-123, got %s", query.Get("model_id"))
			}

			now := time.Now()
			response := PaginatedResponse[Prediction]{
				Items: []Prediction{
					{ID: "pred-1", ModelID: "model-123", Timestamp: now},
					{ID: "pred-2", ModelID: "model-123", Timestamp: now},
				},
				Total:    2,
				Page:     1,
				PageSize: 10,
			}
			json.NewEncoder(w).Encode(response)
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		result, err := client.ListPredictions(context.Background(), &ListPredictionsOptions{
			ModelID: "model-123",
		})

		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if len(result.Items) != 2 {
			t.Errorf("expected 2 items, got %d", len(result.Items))
		}
	})

	t.Run("with time range", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			query := r.URL.Query()
			if query.Get("start_time") == "" {
				t.Error("expected start_time query parameter")
			}
			if query.Get("end_time") == "" {
				t.Error("expected end_time query parameter")
			}

			response := PaginatedResponse[Prediction]{Items: []Prediction{}, Total: 0}
			json.NewEncoder(w).Encode(response)
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		start := time.Now().Add(-24 * time.Hour)
		end := time.Now()

		client.ListPredictions(context.Background(), &ListPredictionsOptions{
			ModelID:   "model-123",
			StartTime: &start,
			EndTime:   &end,
		})
	})
}
