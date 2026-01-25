package sentinel

import "testing"

func TestDataType(t *testing.T) {
	t.Run("DataType constants", func(t *testing.T) {
		if DataTypeNumeric != "numeric" {
			t.Errorf("expected numeric, got %s", DataTypeNumeric)
		}
		if DataTypeCategorical != "categorical" {
			t.Errorf("expected categorical, got %s", DataTypeCategorical)
		}
		if DataTypeText != "text" {
			t.Errorf("expected text, got %s", DataTypeText)
		}
		if DataTypeUnknown != "unknown" {
			t.Errorf("expected unknown, got %s", DataTypeUnknown)
		}
	})
}

func TestDriftStatus(t *testing.T) {
	t.Run("DriftStatus constants", func(t *testing.T) {
		if DriftStatusOK != "ok" {
			t.Errorf("expected ok, got %s", DriftStatusOK)
		}
		if DriftStatusWarning != "warning" {
			t.Errorf("expected warning, got %s", DriftStatusWarning)
		}
		if DriftStatusCritical != "critical" {
			t.Errorf("expected critical, got %s", DriftStatusCritical)
		}
	})

	t.Run("IsDrifted returns true for warning", func(t *testing.T) {
		if !DriftStatusWarning.IsDrifted() {
			t.Error("expected IsDrifted to return true for warning")
		}
	})

	t.Run("IsDrifted returns true for critical", func(t *testing.T) {
		if !DriftStatusCritical.IsDrifted() {
			t.Error("expected IsDrifted to return true for critical")
		}
	})

	t.Run("IsDrifted returns false for ok", func(t *testing.T) {
		if DriftStatusOK.IsDrifted() {
			t.Error("expected IsDrifted to return false for ok")
		}
	})
}

func TestAlertSeverity(t *testing.T) {
	t.Run("AlertSeverity constants", func(t *testing.T) {
		if AlertSeverityInfo != "info" {
			t.Errorf("expected info, got %s", AlertSeverityInfo)
		}
		if AlertSeverityWarning != "warning" {
			t.Errorf("expected warning, got %s", AlertSeverityWarning)
		}
		if AlertSeverityCritical != "critical" {
			t.Errorf("expected critical, got %s", AlertSeverityCritical)
		}
	})
}
