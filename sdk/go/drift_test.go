package sentinel

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"
)

func TestGetDriftStatus(t *testing.T) {
	t.Run("successful get", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if r.URL.Path != "/api/v1/models/model-123/drift/status" {
				t.Errorf("expected /api/v1/models/model-123/drift/status, got %s", r.URL.Path)
			}

			response := DriftReport{
				ID:            "report-123",
				ModelID:       "model-123",
				OverallStatus: DriftStatusWarning,
				OverallScore:  0.15,
				NReference:    1000,
				NCurrent:      500,
				CreatedAt:     time.Now(),
				FeatureResults: []FeatureDriftResult{
					{FeatureName: "f1", DriftScore: 0.15, Status: DriftStatusWarning, Method: "ks_test"},
				},
			}
			json.NewEncoder(w).Encode(response)
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		status, err := client.GetDriftStatus(context.Background(), "model-123")

		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if status.OverallStatus != DriftStatusWarning {
			t.Errorf("expected warning status, got %s", status.OverallStatus)
		}
		if status.OverallScore != 0.15 {
			t.Errorf("expected score 0.15, got %f", status.OverallScore)
		}
		if len(status.FeatureResults) != 1 {
			t.Errorf("expected 1 feature result, got %d", len(status.FeatureResults))
		}
	})

	t.Run("not found returns error", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			w.WriteHeader(http.StatusNotFound)
			json.NewEncoder(w).Encode(map[string]string{"detail": "No drift data"})
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		_, err := client.GetDriftStatus(context.Background(), "model-123")

		if !IsNotFound(err) {
			t.Errorf("expected not found error, got %v", err)
		}
	})
}

func TestTriggerDriftCheck(t *testing.T) {
	t.Run("successful trigger", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if r.Method != http.MethodPost {
				t.Errorf("expected POST, got %s", r.Method)
			}
			if r.URL.Path != "/api/v1/models/model-123/drift/check" {
				t.Errorf("expected /api/v1/models/model-123/drift/check, got %s", r.URL.Path)
			}

			response := DriftReport{
				ID:            "report-456",
				ModelID:       "model-123",
				OverallStatus: DriftStatusOK,
				OverallScore:  0.05,
				NReference:    1000,
				NCurrent:      200,
				CreatedAt:     time.Now(),
			}
			json.NewEncoder(w).Encode(response)
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		report, err := client.TriggerDriftCheck(context.Background(), "model-123", nil)

		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if report.ID != "report-456" {
			t.Errorf("expected report-456, got %s", report.ID)
		}
		if report.OverallStatus != DriftStatusOK {
			t.Errorf("expected ok status, got %s", report.OverallStatus)
		}
	})

	t.Run("with options", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			var input map[string]interface{}
			json.NewDecoder(r.Body).Decode(&input)

			if input["force"] != true {
				t.Error("expected force=true in body")
			}

			response := DriftReport{
				ID:            "report-789",
				ModelID:       "model-123",
				OverallStatus: DriftStatusOK,
			}
			json.NewEncoder(w).Encode(response)
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		force := true
		report, err := client.TriggerDriftCheck(context.Background(), "model-123", &TriggerDriftCheckOptions{
			Force: &force,
		})

		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if report.ID != "report-789" {
			t.Errorf("expected report-789, got %s", report.ID)
		}
	})
}

func TestGetDriftReport(t *testing.T) {
	t.Run("successful get", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if r.URL.Path != "/api/v1/drift/reports/report-123" {
				t.Errorf("expected /api/v1/drift/reports/report-123, got %s", r.URL.Path)
			}

			response := DriftReport{
				ID:            "report-123",
				ModelID:       "model-456",
				OverallStatus: DriftStatusCritical,
				OverallScore:  0.35,
			}
			json.NewEncoder(w).Encode(response)
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		report, err := client.GetDriftReport(context.Background(), "report-123")

		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if report.OverallStatus != DriftStatusCritical {
			t.Errorf("expected critical status, got %s", report.OverallStatus)
		}
	})
}

func TestListDriftHistory(t *testing.T) {
	t.Run("successful list", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if r.URL.Path != "/api/v1/models/model-123/drift/history" {
				t.Errorf("expected /api/v1/models/model-123/drift/history, got %s", r.URL.Path)
			}

			response := PaginatedResponse[DriftReport]{
				Items: []DriftReport{
					{ID: "report-1", OverallStatus: DriftStatusOK, CreatedAt: time.Now()},
					{ID: "report-2", OverallStatus: DriftStatusWarning, CreatedAt: time.Now().Add(-time.Hour)},
				},
				Total:    2,
				Page:     1,
				PageSize: 10,
			}
			json.NewEncoder(w).Encode(response)
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		result, err := client.ListDriftHistory(context.Background(), "model-123", nil)

		if err != nil {
			t.Fatalf("unexpected error: %v", err)
		}
		if len(result.Items) != 2 {
			t.Errorf("expected 2 items, got %d", len(result.Items))
		}
	})

	t.Run("with pagination", func(t *testing.T) {
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			query := r.URL.Query()
			if query.Get("page") != "2" {
				t.Errorf("expected page=2, got %s", query.Get("page"))
			}
			if query.Get("page_size") != "5" {
				t.Errorf("expected page_size=5, got %s", query.Get("page_size"))
			}

			response := PaginatedResponse[DriftReport]{Items: []DriftReport{}, Total: 0}
			json.NewEncoder(w).Encode(response)
		}))
		defer server.Close()

		client := NewClient(WithBaseURL(server.URL))

		client.ListDriftHistory(context.Background(), "model-123", &ListDriftHistoryOptions{
			Page:     2,
			PageSize: 5,
		})
	})
}

func TestFeatureDriftResult(t *testing.T) {
	result := FeatureDriftResult{
		FeatureName: "feature1",
		DriftScore:  0.15,
		Status:      DriftStatusWarning,
		Method:      "ks_test",
	}

	if result.FeatureName != "feature1" {
		t.Errorf("expected feature1, got %s", result.FeatureName)
	}
	if result.Status.IsDrifted() != true {
		t.Error("expected IsDrifted to return true for warning")
	}
}
