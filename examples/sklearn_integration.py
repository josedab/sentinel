"""Example of integrating Sentinel with scikit-learn models.

This example demonstrates:
- Training a sklearn model
- Computing reference statistics from training data
- Using the @monitor_prediction decorator
- Monitoring predictions in production
"""

import numpy as np
from sklearn.datasets import make_classification
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

from sentinel.sdk import SentinelClient, set_global_client
from sentinel.sdk.decorators import monitor_prediction, MonitoredModel
from sentinel.core.models import Feature
from sentinel.core.types import DataType


def compute_feature_statistics(X: np.ndarray, feature_names: list[str]) -> dict:
    """Compute reference statistics from training data."""
    stats = {}
    for i, name in enumerate(feature_names):
        values = X[:, i]
        stats[name] = {
            "mean": float(np.mean(values)),
            "std": float(np.std(values)),
            "min": float(np.min(values)),
            "max": float(np.max(values)),
            "p25": float(np.percentile(values, 25)),
            "p50": float(np.percentile(values, 50)),
            "p75": float(np.percentile(values, 75)),
        }
    return stats


def main() -> None:
    """Run sklearn integration example."""
    # Generate synthetic classification data
    print("Generating synthetic data...")
    X, y = make_classification(
        n_samples=5000,
        n_features=10,
        n_informative=5,
        n_redundant=2,
        n_classes=2,
        random_state=42,
    )

    feature_names = [f"feature_{i}" for i in range(X.shape[1])]

    # Split data
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    # Scale features
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)

    # Train model
    print("Training RandomForest classifier...")
    model = RandomForestClassifier(n_estimators=100, random_state=42)
    model.fit(X_train_scaled, y_train)

    accuracy = model.score(X_test_scaled, y_test)
    print(f"Model accuracy: {accuracy:.4f}")

    # Initialize Sentinel client
    client = SentinelClient("http://localhost:8000")
    set_global_client(client)

    # Register model with Sentinel
    print("\nRegistering model with Sentinel...")
    sentinel_model = client.register_model(
        name="sklearn-rf-classifier",
        version="1.0.0",
        description="Random Forest classifier trained on synthetic data",
        features=[
            Feature(name=name, data_type=DataType.NUMERIC)
            for name in feature_names
        ],
        prediction_type="classification",
    )
    print(f"Model registered: {sentinel_model.id}")

    # Compute and set reference statistics from training data
    print("Setting reference statistics from training data...")
    ref_stats = compute_feature_statistics(X_train_scaled, feature_names)
    client.set_reference_data(
        model_id=sentinel_model.id,
        feature_statistics=ref_stats,
        n_samples=len(X_train),
    )

    # Method 1: Using the decorator
    print("\nMethod 1: Using @monitor_prediction decorator")

    @monitor_prediction(model_id=sentinel_model.id)
    def predict_with_monitoring(features: dict) -> int:
        """Make prediction with automatic monitoring."""
        X = np.array([[features[name] for name in feature_names]])
        X_scaled = scaler.transform(X)
        return int(model.predict(X_scaled)[0])

    # Make some predictions using decorator
    for i in range(10):
        features = {name: float(X_test[i, j]) for j, name in enumerate(feature_names)}
        prediction = predict_with_monitoring(features)
        if i < 3:
            print(f"  Sample {i+1}: prediction={prediction}")

    # Method 2: Using MonitoredModel wrapper
    print("\nMethod 2: Using MonitoredModel wrapper")

    class MyModel:
        """Custom model wrapper."""

        def __init__(self, sklearn_model, scaler, feature_names):
            self.model = sklearn_model
            self.scaler = scaler
            self.feature_names = feature_names

        def predict(self, features: dict) -> tuple[int, list[float]]:
            """Make prediction with probabilities."""
            X = np.array([[features[name] for name in self.feature_names]])
            X_scaled = self.scaler.transform(X)
            prediction = int(self.model.predict(X_scaled)[0])
            proba = self.model.predict_proba(X_scaled)[0].tolist()
            return prediction, proba

    my_model = MyModel(model, scaler, feature_names)
    monitored = MonitoredModel(my_model, sentinel_model.id, client)

    # Make predictions using wrapper
    for i in range(10, 20):
        features = {name: float(X_test[i, j]) for j, name in enumerate(feature_names)}
        prediction, proba = monitored.predict(features)
        if i < 13:
            print(f"  Sample {i+1}: prediction={prediction}, proba={proba}")

    # Method 3: Manual batch logging
    print("\nMethod 3: Manual batch logging")

    # Prepare batch predictions
    predictions = []
    for i in range(20, 50):
        features = {name: float(X_test[i, j]) for j, name in enumerate(feature_names)}
        X = np.array([[X_test[i, j] for j in range(X.shape[1])]])
        X_scaled = scaler.transform(X)
        pred = int(model.predict(X_scaled)[0])
        proba = model.predict_proba(X_scaled)[0].tolist()

        predictions.append({
            "model_id": sentinel_model.id,
            "features": features,
            "prediction": pred,
            "prediction_proba": proba,
        })

    client.log_predictions_batch(predictions)
    print(f"  Logged {len(predictions)} predictions in batch")

    # Check drift status
    print("\nChecking drift status...")
    status = client.get_drift_status(sentinel_model.id)
    print(f"  Status: {status['status']}")
    print(f"  Overall Score: {status['overall_score']:.4f}")

    # Simulate drift by modifying test data
    print("\nSimulating data drift...")
    X_drifted = X_test.copy()
    X_drifted[:, 0] += 3  # Shift feature_0
    X_drifted[:, 1] *= 2  # Scale feature_1
    X_drifted_scaled = scaler.transform(X_drifted)

    # Log drifted predictions
    for i in range(100):
        features = {name: float(X_drifted[i, j]) for j, name in enumerate(feature_names)}
        X = np.array([[X_drifted[i, j] for j in range(X_drifted.shape[1])]])
        X_scaled = scaler.transform(X)
        pred = int(model.predict(X_scaled)[0])
        proba = model.predict_proba(X_scaled)[0].tolist()

        client.log_prediction(
            model_id=sentinel_model.id,
            features=features,
            prediction=pred,
            prediction_proba=proba,
        )

    # Trigger drift check
    print("Triggering drift check on drifted data...")
    report = client.trigger_drift_check(sentinel_model.id)
    print(f"  Overall Status: {report.overall_status}")
    print(f"  Overall Score: {report.overall_score:.4f}")

    if report.drifted_features:
        print(f"  Drifted features: {report.drifted_features}")

    print("\nsklearn integration example completed!")


if __name__ == "__main__":
    main()
