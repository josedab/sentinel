package sentinel

// DataType represents the type of a feature.
type DataType string

const (
	// DataTypeNumeric represents a numeric feature.
	DataTypeNumeric DataType = "numeric"
	// DataTypeCategorical represents a categorical feature.
	DataTypeCategorical DataType = "categorical"
	// DataTypeText represents a text feature.
	DataTypeText DataType = "text"
	// DataTypeUnknown represents an unknown feature type.
	DataTypeUnknown DataType = "unknown"
)

// DriftStatus represents the drift detection status.
type DriftStatus string

const (
	// DriftStatusOK indicates no drift detected.
	DriftStatusOK DriftStatus = "ok"
	// DriftStatusWarning indicates warning-level drift.
	DriftStatusWarning DriftStatus = "warning"
	// DriftStatusCritical indicates critical drift.
	DriftStatusCritical DriftStatus = "critical"
)

// IsDrifted returns true if the status indicates drift.
func (s DriftStatus) IsDrifted() bool {
	return s == DriftStatusWarning || s == DriftStatusCritical
}

// AlertSeverity represents the severity of an alert.
type AlertSeverity string

const (
	// AlertSeverityInfo represents an informational alert.
	AlertSeverityInfo AlertSeverity = "info"
	// AlertSeverityWarning represents a warning alert.
	AlertSeverityWarning AlertSeverity = "warning"
	// AlertSeverityCritical represents a critical alert.
	AlertSeverityCritical AlertSeverity = "critical"
)
