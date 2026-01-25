package sentinel

import "time"

// Feature represents a model feature definition.
type Feature struct {
	Name        string   `json:"name"`
	DataType    DataType `json:"data_type"`
	Description string   `json:"description,omitempty"`
	Importance  *float64 `json:"importance,omitempty"`
}

// Model represents a registered model configuration.
type Model struct {
	ID                        string                 `json:"id"`
	Name                      string                 `json:"name"`
	Version                   string                 `json:"version"`
	Description               string                 `json:"description,omitempty"`
	Features                  []Feature              `json:"features"`
	PredictionType            string                 `json:"prediction_type"`
	CreatedAt                 time.Time              `json:"created_at"`
	UpdatedAt                 time.Time              `json:"updated_at"`
	DriftCheckIntervalMinutes int                    `json:"drift_check_interval_minutes"`
	MinSamplesForDrift        int                    `json:"min_samples_for_drift"`
	WarningThreshold          float64                `json:"warning_threshold"`
	CriticalThreshold         float64                `json:"critical_threshold"`
	AlertOnWarning            bool                   `json:"alert_on_warning"`
	AlertOnCritical           bool                   `json:"alert_on_critical"`
	AlertChannels             []string               `json:"alert_channels"`
	Metadata                  map[string]interface{} `json:"metadata,omitempty"`
}

// Prediction represents a logged prediction.
type Prediction struct {
	ID              string                 `json:"id"`
	ModelID         string                 `json:"model_id"`
	Timestamp       time.Time              `json:"timestamp"`
	Features        map[string]interface{} `json:"features"`
	Prediction      interface{}            `json:"prediction"`
	PredictionProba []float64              `json:"prediction_proba,omitempty"`
	Actual          interface{}            `json:"actual,omitempty"`
	Metadata        map[string]interface{} `json:"metadata,omitempty"`
}

// DriftResult represents drift detection result for a single feature.
type DriftResult struct {
	FeatureName       string                 `json:"feature_name"`
	DetectorType      string                 `json:"detector_type"`
	Statistic         float64                `json:"statistic"`
	PValue            *float64               `json:"p_value,omitempty"`
	DriftScore        float64                `json:"drift_score"`
	Status            DriftStatus            `json:"status"`
	ThresholdWarning  float64                `json:"threshold_warning"`
	ThresholdCritical float64                `json:"threshold_critical"`
	Metadata          map[string]interface{} `json:"metadata,omitempty"`
}

// DriftReport represents a comprehensive drift analysis report.
type DriftReport struct {
	ID               string                 `json:"id"`
	ModelID          string                 `json:"model_id"`
	Timestamp        time.Time              `json:"timestamp"`
	ReferenceStart   time.Time              `json:"reference_start"`
	ReferenceEnd     time.Time              `json:"reference_end"`
	CurrentStart     time.Time              `json:"current_start"`
	CurrentEnd       time.Time              `json:"current_end"`
	NReference       int                    `json:"n_reference"`
	NCurrent         int                    `json:"n_current"`
	FeatureResults   []DriftResult          `json:"feature_results"`
	PredictionResult *DriftResult           `json:"prediction_result,omitempty"`
	OverallStatus    DriftStatus            `json:"overall_status"`
	OverallScore     float64                `json:"overall_score"`
	Metadata         map[string]interface{} `json:"metadata,omitempty"`
}

// DriftedFeatures returns the names of features that have drifted.
func (r *DriftReport) DriftedFeatures() []string {
	var drifted []string
	for _, result := range r.FeatureResults {
		if result.Status.IsDrifted() {
			drifted = append(drifted, result.FeatureName)
		}
	}
	return drifted
}

// Alert represents an alert notification.
type Alert struct {
	ID             string                 `json:"id"`
	ModelID        string                 `json:"model_id"`
	Timestamp      time.Time              `json:"timestamp"`
	Severity       AlertSeverity          `json:"severity"`
	Title          string                 `json:"title"`
	Message        string                 `json:"message"`
	DriftReportID  string                 `json:"drift_report_id,omitempty"`
	Acknowledged   bool                   `json:"acknowledged"`
	AcknowledgedAt *time.Time             `json:"acknowledged_at,omitempty"`
	AcknowledgedBy string                 `json:"acknowledged_by,omitempty"`
	Metadata       map[string]interface{} `json:"metadata,omitempty"`
}

// ReferenceDataset represents reference data for drift comparison.
type ReferenceDataset struct {
	ID                   string                            `json:"id"`
	ModelID              string                            `json:"model_id"`
	CreatedAt            time.Time                         `json:"created_at"`
	NSamples             int                               `json:"n_samples"`
	FeatureStatistics    map[string]map[string]interface{} `json:"feature_statistics"`
	PredictionStatistics map[string]interface{}            `json:"prediction_statistics,omitempty"`
	Metadata             map[string]interface{}            `json:"metadata,omitempty"`
}

// HealthStatus represents API health check response.
type HealthStatus struct {
	Status     string            `json:"status"`
	Version    string            `json:"version"`
	Timestamp  time.Time         `json:"timestamp"`
	Components map[string]string `json:"components,omitempty"`
}

// PaginatedResponse represents a paginated list response.
type PaginatedResponse[T any] struct {
	Items    []T  `json:"items"`
	Total    int  `json:"total"`
	Page     int  `json:"page"`
	PageSize int  `json:"page_size"`
	HasMore  bool `json:"has_more"`
}
