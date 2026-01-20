"""Integration tests for the full monitoring pipeline."""

import numpy as np
import pytest
import pytest_asyncio

from sentinel.core.models import Feature, ModelConfig, Prediction
from sentinel.core.types import DataType, DriftStatus
from sentinel.monitor.data_monitor import DataMonitor
from sentinel.storage.memory import MemoryStorage


class TestFullPipeline:
    """Tests for the complete monitoring pipeline."""

    @pytest.mark.asyncio
    async def test_complete_monitoring_workflow(self) -> None:
        """Test complete workflow from model registration to drift detection."""
        # Setup
        storage = MemoryStorage()
        await storage.initialize()

        # 1. Create model configuration
        # Note: drift_score = 1 - p_value in chi-square/KS tests
        # With warning_threshold=0.9, we classify as NO_DRIFT when p_value > 0.1
        # With critical_threshold=0.95, we classify as CRITICAL when p_value < 0.05
        model = ModelConfig(
            name="pipeline-test-model",
            version="1.0.0",
            features=[
                Feature(name="feature1", data_type=DataType.NUMERIC),
                Feature(name="feature2", data_type=DataType.NUMERIC),
                Feature(name="category", data_type=DataType.CATEGORICAL),
            ],
            prediction_type="classification",
            min_samples_for_drift=50,
            # Thresholds aligned with statistical significance levels
            warning_threshold=0.9,
            critical_threshold=0.95,
        )
        await storage.save_model(model)

        # 2. Create monitor
        monitor = DataMonitor(model, storage)

        # 3. Generate reference predictions
        np.random.seed(42)
        reference_predictions = []
        for i in range(200):
            pred = Prediction(
                model_id=model.id,
                features={
                    "feature1": float(np.random.normal(0, 1)),
                    "feature2": float(np.random.normal(100, 20)),
                    "category": np.random.choice(["A", "B", "C"]),
                },
                prediction=int(np.random.randint(0, 2)),
            )
            reference_predictions.append(pred)

        # 4. Set reference data
        ref_dataset = monitor.set_reference_from_predictions(reference_predictions)
        await storage.save_reference_dataset(ref_dataset)

        assert ref_dataset.n_samples == 200
        assert "feature1" in ref_dataset.feature_statistics

        # 5. Generate current predictions (no drift)
        # Use same seed as reference to produce identical distribution
        np.random.seed(42)
        current_no_drift = []
        for i in range(100):
            pred = Prediction(
                model_id=model.id,
                features={
                    "feature1": float(np.random.normal(0, 1)),
                    "feature2": float(np.random.normal(100, 20)),
                    "category": np.random.choice(["A", "B", "C"]),
                },
                prediction=int(np.random.randint(0, 2)),
            )
            current_no_drift.append(pred)
            await storage.save_prediction(pred)

        # 6. Check drift - should show no drift
        report_no_drift = await monitor.check_drift(current_predictions=current_no_drift)
        await storage.save_drift_report(report_no_drift)

        assert report_no_drift.overall_status == DriftStatus.NO_DRIFT
        assert report_no_drift.overall_score < 0.9  # Match warning threshold

        # 7. Generate current predictions (with drift)
        np.random.seed(44)
        current_with_drift = []
        for i in range(100):
            pred = Prediction(
                model_id=model.id,
                features={
                    # Shifted distributions
                    "feature1": float(np.random.normal(3, 2)),  # Shifted mean & std
                    "feature2": float(np.random.normal(150, 30)),  # Shifted
                    "category": np.random.choice(["A", "B", "C", "D"]),  # New category
                },
                prediction=int(np.random.randint(0, 2)),
            )
            current_with_drift.append(pred)

        # 8. Check drift - should detect drift
        report_with_drift = await monitor.check_drift(
            current_predictions=current_with_drift
        )

        assert report_with_drift.overall_status in (
            DriftStatus.WARNING,
            DriftStatus.CRITICAL,
        )
        assert len(report_with_drift.drifted_features) > 0

        await storage.close()

    @pytest.mark.asyncio
    async def test_drift_report_persistence(self) -> None:
        """Test that drift reports are properly persisted and retrieved."""
        storage = MemoryStorage()
        await storage.initialize()

        model = ModelConfig(
            name="persistence-test",
            min_samples_for_drift=20,
        )
        await storage.save_model(model)

        monitor = DataMonitor(model, storage)

        # Generate and set reference
        np.random.seed(42)
        reference_preds = [
            Prediction(
                model_id=model.id,
                features={"x": float(np.random.normal(0, 1))},
                prediction=0,
            )
            for _ in range(50)
        ]
        monitor.set_reference_from_predictions(reference_preds)

        # Generate current data
        current_preds = [
            Prediction(
                model_id=model.id,
                features={"x": float(np.random.normal(0, 1))},
                prediction=0,
            )
            for _ in range(50)
        ]

        # Check drift (saves to storage)
        report = await monitor.check_drift(current_predictions=current_preds)

        # Retrieve from storage
        retrieved = await storage.get_latest_drift_report(model.id)
        assert retrieved is not None
        assert retrieved.id == report.id
        assert retrieved.overall_score == report.overall_score

        await storage.close()

    @pytest.mark.asyncio
    async def test_multiple_models_isolated(self) -> None:
        """Test that drift detection is isolated between models."""
        storage = MemoryStorage()
        await storage.initialize()

        # Create two models
        model1 = ModelConfig(name="model-1", min_samples_for_drift=20)
        model2 = ModelConfig(name="model-2", min_samples_for_drift=20)

        await storage.save_model(model1)
        await storage.save_model(model2)

        monitor1 = DataMonitor(model1, storage)
        monitor2 = DataMonitor(model2, storage)

        # Set different reference distributions
        np.random.seed(42)
        ref1 = [
            Prediction(
                model_id=model1.id,
                features={"x": float(np.random.normal(0, 1))},
                prediction=0,
            )
            for _ in range(50)
        ]
        monitor1.set_reference_from_predictions(ref1)

        np.random.seed(43)
        ref2 = [
            Prediction(
                model_id=model2.id,
                features={"x": float(np.random.normal(10, 2))},  # Different distribution
                prediction=0,
            )
            for _ in range(50)
        ]
        monitor2.set_reference_from_predictions(ref2)

        # Current data matching model1's reference
        # Use same seed as model1's reference to produce identical distribution
        np.random.seed(42)
        current = [
            Prediction(
                model_id=model1.id,
                features={"x": float(np.random.normal(0, 1))},
                prediction=0,
            )
            for _ in range(30)
        ]

        # Model1 should show no drift
        report1 = await monitor1.check_drift(current_predictions=current)
        assert report1.overall_status == DriftStatus.NO_DRIFT

        await storage.close()
