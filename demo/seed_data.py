"""Demo data seeding script for Sentinel."""

import argparse
import logging
import sys
import time
from datetime import datetime, timedelta
from typing import Any

import httpx

from demo.generators.drift_simulator import DriftSimulator
from demo.generators.models import DemoModel, get_demo_models

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


class DemoDataSeeder:
    """Seeds demo data into Sentinel API."""

    def __init__(
        self,
        api_url: str = "http://localhost:8000",
        api_key: str | None = None,
    ) -> None:
        """Initialize the seeder.

        Args:
            api_url: Sentinel API URL.
            api_key: Optional API key.
        """
        self.api_url = api_url.rstrip("/")
        headers = {}
        if api_key:
            headers["X-API-Key"] = api_key

        self.client = httpx.Client(
            base_url=self.api_url,
            headers=headers,
            timeout=30.0,
        )
        self.simulator = DriftSimulator(seed=42)

    def wait_for_api(self, max_retries: int = 30, delay: float = 2.0) -> bool:
        """Wait for API to be ready.

        Args:
            max_retries: Maximum number of retries.
            delay: Delay between retries.

        Returns:
            True if API is ready, False otherwise.
        """
        logger.info(f"Waiting for API at {self.api_url}...")

        for attempt in range(max_retries):
            try:
                response = self.client.get("/health")
                if response.status_code == 200:
                    logger.info("API is ready")
                    return True
            except Exception:
                pass

            logger.info(f"Attempt {attempt + 1}/{max_retries} - API not ready, retrying...")
            time.sleep(delay)

        logger.error("API did not become ready")
        return False

    def register_model(self, model: DemoModel) -> str | None:
        """Register a model with the API.

        Args:
            model: Demo model definition.

        Returns:
            Model ID if successful, None otherwise.
        """
        # Check if model already exists
        try:
            response = self.client.get("/models", params={"page_size": 100})
            if response.status_code == 200:
                data = response.json()
                for existing in data.get("items", []):
                    if existing.get("name") == model.name:
                        logger.info(f"Model '{model.name}' already exists, skipping registration")
                        return existing.get("id")
        except Exception:
            pass

        # Register new model
        features = []
        for feat in model.features:
            features.append({
                "name": feat.name,
                "data_type": feat.data_type,
                "description": f"Demo feature: {feat.name}",
            })

        payload = {
            "name": model.name,
            "description": model.description,
            "version": "1.0.0",
            "prediction_type": model.prediction_type,
            "features": features,
            "warning_threshold": 0.1,
            "critical_threshold": 0.2,
            "metadata": model.metadata,
        }

        try:
            response = self.client.post("/models", json=payload)
            if response.status_code in (200, 201):
                data = response.json()
                model_id = data.get("id")
                logger.info(f"Registered model '{model.name}' with ID: {model_id}")
                return model_id
            else:
                logger.error(f"Failed to register model: {response.text}")
        except Exception as e:
            logger.error(f"Error registering model: {e}")

        return None

    def set_reference_data(
        self,
        model_id: str,
        model: DemoModel,
        n_samples: int = 1000,
    ) -> bool:
        """Set reference data for a model.

        Args:
            model_id: Model ID.
            model: Demo model definition.
            n_samples: Number of reference samples.

        Returns:
            True if successful.
        """
        # Generate reference statistics
        feature_stats: dict[str, dict[str, Any]] = {}

        for feat in model.features:
            values = [
                self.simulator.generate_reference_value(feat)
                for _ in range(n_samples)
            ]

            if feat.data_type == "categorical":
                # Calculate category distribution
                counts: dict[str, int] = {}
                for v in values:
                    counts[str(v)] = counts.get(str(v), 0) + 1
                distribution = {k: v / n_samples for k, v in counts.items()}
                feature_stats[feat.name] = {
                    "type": "categorical",
                    "distribution": distribution,
                    "n_samples": n_samples,
                }
            else:
                # Calculate numeric statistics
                numeric_values = [float(v) for v in values]
                feature_stats[feat.name] = {
                    "type": "numeric",
                    "mean": sum(numeric_values) / len(numeric_values),
                    "std": (sum((v - sum(numeric_values) / len(numeric_values)) ** 2
                                for v in numeric_values) / len(numeric_values)) ** 0.5,
                    "min": min(numeric_values),
                    "max": max(numeric_values),
                    "n_samples": n_samples,
                }

        payload = {
            "feature_statistics": feature_stats,
            "n_samples": n_samples,
        }

        try:
            response = self.client.post(
                f"/models/{model_id}/reference",
                json=payload,
            )
            if response.status_code in (200, 201):
                logger.info(f"Set reference data for model {model_id}")
                return True
            else:
                logger.error(f"Failed to set reference data: {response.text}")
        except Exception as e:
            logger.error(f"Error setting reference data: {e}")

        return False

    def log_predictions(
        self,
        model_id: str,
        model: DemoModel,
        n_predictions: int = 500,
        drift_start_pct: float = 0.6,
    ) -> int:
        """Log predictions with gradual drift.

        Args:
            model_id: Model ID.
            model: Demo model definition.
            n_predictions: Number of predictions to log.
            drift_start_pct: When to start drift (0.0-1.0).

        Returns:
            Number of predictions logged.
        """
        logger.info(f"Logging {n_predictions} predictions for model {model_id}")

        predictions = []
        base_time = datetime.utcnow() - timedelta(hours=24)

        for i in range(n_predictions):
            # Calculate drift progress
            progress = i / n_predictions
            if progress < drift_start_pct:
                drift_progress = 0.0
            else:
                drift_progress = (progress - drift_start_pct) / (1.0 - drift_start_pct)

            # Generate features
            features = self.simulator.generate_features(model, drift_progress)

            # Generate prediction
            pred, proba = self.simulator.generate_prediction(model, features)

            # Calculate timestamp
            timestamp = base_time + timedelta(hours=24 * progress)

            predictions.append({
                "model_id": model_id,
                "features": features,
                "prediction": pred,
                "prediction_proba": proba,
                "timestamp": timestamp.isoformat(),
                "metadata": {"batch": "demo", "drift_progress": drift_progress},
            })

            # Log in batches
            if len(predictions) >= 100:
                self._log_batch(predictions)
                predictions = []

        # Log remaining
        if predictions:
            self._log_batch(predictions)

        logger.info(f"Logged {n_predictions} predictions for model {model_id}")
        return n_predictions

    def _log_batch(self, predictions: list[dict[str, Any]]) -> None:
        """Log a batch of predictions."""
        try:
            response = self.client.post(
                "/predictions/batch",
                json={"predictions": predictions},
            )
            if response.status_code not in (200, 201):
                logger.warning(f"Batch log returned {response.status_code}")
        except Exception as e:
            logger.error(f"Error logging predictions: {e}")

    def trigger_drift_check(self, model_id: str) -> None:
        """Trigger a drift check for a model.

        Args:
            model_id: Model ID.
        """
        try:
            response = self.client.post(f"/drift/{model_id}/check", json={})
            if response.status_code in (200, 201):
                data = response.json()
                status = data.get("overall_status", "unknown")
                score = data.get("overall_score", 0)
                logger.info(f"Drift check for {model_id}: status={status}, score={score:.4f}")
            else:
                logger.warning(f"Drift check failed: {response.text}")
        except Exception as e:
            logger.error(f"Error triggering drift check: {e}")


def seed_demo_data(
    api_url: str = "http://localhost:8000",
    api_key: str | None = None,
    n_predictions: int = 500,
    wait_for_api: bool = True,
) -> bool:
    """Seed demo data into Sentinel.

    Args:
        api_url: Sentinel API URL.
        api_key: Optional API key.
        n_predictions: Number of predictions per model.
        wait_for_api: Whether to wait for API to be ready.

    Returns:
        True if successful.
    """
    seeder = DemoDataSeeder(api_url=api_url, api_key=api_key)

    if wait_for_api and not seeder.wait_for_api():
        return False

    demo_models = get_demo_models()
    logger.info(f"Seeding {len(demo_models)} demo models")

    for model in demo_models:
        logger.info(f"Processing model: {model.name}")

        # Register model
        model_id = seeder.register_model(model)
        if not model_id:
            continue

        # Set reference data
        seeder.set_reference_data(model_id, model)

        # Log predictions with drift
        seeder.log_predictions(model_id, model, n_predictions=n_predictions)

        # Trigger drift check
        seeder.trigger_drift_check(model_id)

    logger.info("Demo data seeding complete!")
    return True


def main() -> int:
    """Main entry point."""
    parser = argparse.ArgumentParser(description="Seed demo data into Sentinel")
    parser.add_argument(
        "--api-url",
        default="http://localhost:8000",
        help="Sentinel API URL",
    )
    parser.add_argument(
        "--api-key",
        default=None,
        help="API key for authentication",
    )
    parser.add_argument(
        "--predictions",
        type=int,
        default=500,
        help="Number of predictions per model",
    )
    parser.add_argument(
        "--no-wait",
        action="store_true",
        help="Don't wait for API to be ready",
    )

    args = parser.parse_args()

    success = seed_demo_data(
        api_url=args.api_url,
        api_key=args.api_key,
        n_predictions=args.predictions,
        wait_for_api=not args.no_wait,
    )

    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
