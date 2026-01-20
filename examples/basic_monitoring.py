"""Basic example of using Sentinel for ML model monitoring.

This example demonstrates:
- Registering a model with features
- Setting reference data from training distributions
- Logging predictions
- Checking drift status
"""

import random
from sentinel.sdk import SentinelClient
from sentinel.core.models import Feature
from sentinel.core.types import DataType


def main() -> None:
    """Run basic monitoring example."""
    # Initialize client
    client = SentinelClient("http://localhost:8000")

    # Check API health
    health = client.health_check()
    print(f"API Status: {health['status']}")

    # Register a model with features
    model = client.register_model(
        name="fraud-detection-model",
        version="1.0.0",
        description="Credit card fraud detection model",
        features=[
            Feature(name="transaction_amount", data_type=DataType.NUMERIC),
            Feature(name="merchant_category", data_type=DataType.CATEGORICAL),
            Feature(name="time_since_last_transaction", data_type=DataType.NUMERIC),
            Feature(name="transaction_country", data_type=DataType.CATEGORICAL),
        ],
        prediction_type="classification",
    )
    print(f"Registered model: {model.name} (ID: {model.id})")

    # Set reference data from training statistics
    client.set_reference_data(
        model_id=model.id,
        feature_statistics={
            "transaction_amount": {
                "mean": 150.0,
                "std": 200.0,
                "min": 0.01,
                "max": 5000.0,
            },
            "merchant_category": {
                "categories": ["retail", "food", "gas", "online", "travel"],
                "counts": [3500, 2500, 1500, 2000, 500],
            },
            "time_since_last_transaction": {
                "mean": 24.0,
                "std": 48.0,
                "min": 0.0,
                "max": 720.0,
            },
            "transaction_country": {
                "categories": ["US", "UK", "CA", "DE", "FR", "Other"],
                "counts": [7000, 1500, 500, 400, 300, 300],
            },
        },
        n_samples=10000,
    )
    print("Reference data set successfully")

    # Simulate logging predictions
    categories = ["retail", "food", "gas", "online", "travel"]
    countries = ["US", "UK", "CA", "DE", "FR", "Other"]

    print("\nLogging predictions...")
    for i in range(100):
        # Generate sample prediction data
        features = {
            "transaction_amount": random.gauss(150, 200),
            "merchant_category": random.choice(categories),
            "time_since_last_transaction": max(0, random.gauss(24, 48)),
            "transaction_country": random.choice(countries),
        }

        # Simulate model prediction
        is_fraud = random.random() < 0.02
        prediction = 1 if is_fraud else 0
        prediction_proba = [0.1, 0.9] if is_fraud else [0.95, 0.05]

        client.log_prediction(
            model_id=model.id,
            features=features,
            prediction=prediction,
            prediction_proba=prediction_proba,
        )

        if (i + 1) % 25 == 0:
            print(f"  Logged {i + 1} predictions")

    # Check drift status
    print("\nChecking drift status...")
    status = client.get_drift_status(model.id)
    print(f"  Status: {status['status']}")
    print(f"  Overall Score: {status['overall_score']:.4f}")

    # Trigger manual drift check
    print("\nTriggering drift check...")
    report = client.trigger_drift_check(model.id)
    print(f"  Report ID: {report.id}")
    print(f"  Overall Status: {report.overall_status}")
    print(f"  Features with drift: {report.drifted_features}")

    # Print feature-level results
    if report.feature_results:
        print("\nFeature-level results:")
        for feature_name, result in report.feature_results.items():
            print(f"  {feature_name}: score={result.score:.4f}, status={result.status}")

    print("\nBasic monitoring example completed!")


if __name__ == "__main__":
    main()
