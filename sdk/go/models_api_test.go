package sentinel

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"
)

func TestRegisterModel(t *testing.T) {
	t.Run("successful registration", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if r.Method != http.MethodPost {
				t.Errorf("expected POST, got %s", r.Method)
			}
			if r.URL.Path != "/api/v1/models" {
				t.Errorf("expected /api/v1/models, got %s", r.URL.Path)
			}

			var input RegisterModelInput
			json.NewDecoder(r.Body).Decode(&input)

			if input.Name != "test-model" {
				t.Errorf("expected name test-model, got %s", input.Name)
			}

			response := Model{
				ID:             "model-123",
				Name:           input.Name,
				PredictionType: input.PredictionType,
				CreatedAt:      time.Now(),
			}
			json.NewEncoder(w).Encode(response)
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		model, err := client.RegisterModel(context.Background(), RegisterModelInput{
			Name:           "test-model",
			PredictionType: "classification",
			Features: []FeatureInput{
				{Name: "feature1", DataType: DataTypeNumeric},
			},
		})

		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if model.ID != "model-123" {
			t.Errorf("expected ID model-123, got %s", model.ID)
		}
	})
}

func TestGetModel(t *testing.T) {
	t.Run("successful get", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if r.URL.Path != "/api/v1/models/model-123" {
				t.Errorf("expected /api/v1/models/model-123, got %s", r.URL.Path)
			}

			response := Model{
				ID:   "model-123",
				Name: "test-model",
			}
			json.NewEncoder(w).Encode(response)
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		model, err := client.GetModel(context.Background(), "model-123")

		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if model.ID != "model-123" {
			t.Errorf("expected ID model-123, got %s", model.ID)
		}
	})

	t.Run("not found", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			w.WriteHeader(http.StatusNotFound)
			json.NewEncoder(w).Encode(map[string]string{"detail": "Model not found"})
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		_, err := client.GetModel(context.Background(), "missing")

		if !IsNotFound(err) {
			t.Errorf("expected not found error, got %v", err)
		}
	})
}

func TestListModels(t *testing.T) {
	t.Run("successful list", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if r.URL.Path != "/api/v1/models" {
				t.Errorf("expected /api/v1/models, got %s", r.URL.Path)
			}

			response := PaginatedResponse[Model]{
				Items: []Model{
					{ID: "model-1", Name: "model-one"},
					{ID: "model-2", Name: "model-two"},
				},
				Total:    2,
				Page:     1,
				PageSize: 10,
			}
			json.NewEncoder(w).Encode(response)
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		result, err := client.ListModels(context.Background(), nil)

		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if len(result.Items) != 2 {
			t.Errorf("expected 2 items, got %d", len(result.Items))
		}
		if result.Total != 2 {
			t.Errorf("expected total 2, got %d", result.Total)
		}
	})

	t.Run("with pagination options", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			query := r.URL.Query()
			if query.Get("page") != "2" {
				t.Errorf("expected page=2, got %s", query.Get("page"))
			}
			if query.Get("page_size") != "5" {
				t.Errorf("expected page_size=5, got %s", query.Get("page_size"))
			}

			response := PaginatedResponse[Model]{Items: []Model{}, Total: 0}
			json.NewEncoder(w).Encode(response)
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		client.ListModels(context.Background(), &ListModelsOptions{
			Page:     2,
			PageSize: 5,
		})
	})
}

func TestDeleteModel(t *testing.T) {
	t.Run("successful delete", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if r.Method != http.MethodDelete {
				t.Errorf("expected DELETE, got %s", r.Method)
			}
			if r.URL.Path != "/api/v1/models/model-123" {
				t.Errorf("expected /api/v1/models/model-123, got %s", r.URL.Path)
			}
			w.WriteHeader(http.StatusNoContent)
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		err := client.DeleteModel(context.Background(), "model-123")

		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
	})
}

func TestSetReferenceData(t *testing.T) {
	t.Run("successful set", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if r.Method != http.MethodPost {
				t.Errorf("expected POST, got %s", r.Method)
			}
			if r.URL.Path != "/api/v1/models/model-123/reference" {
				t.Errorf("expected /api/v1/models/model-123/reference, got %s", r.URL.Path)
			}

			var input SetReferenceDataInput
			json.NewDecoder(r.Body).Decode(&input)

			if input.NSamples != 1000 {
				t.Errorf("expected n_samples 1000, got %d", input.NSamples)
			}

			response := ReferenceData{
				ModelID:  "model-123",
				NSamples: 1000,
			}
			json.NewEncoder(w).Encode(response)
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		ref, err := client.SetReferenceData(context.Background(), "model-123", SetReferenceDataInput{
			NSamples: 1000,
			FeatureStatistics: map[string]map[string]interface{}{
				"feature1": {"mean": 0.0, "std": 1.0},
			},
		})

		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if ref.NSamples != 1000 {
			t.Errorf("expected n_samples 1000, got %d", ref.NSamples)
		}
	})
}
