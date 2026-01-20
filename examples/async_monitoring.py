"""Asynchronous monitoring example using the Sentinel async SDK.

This example demonstrates:
- Using the async client with context manager
- Concurrent prediction logging
- Async drift checking
- Batch operations for improved performance
"""

import asyncio
import random
from datetime import datetime, timedelta

from sentinel.sdk import AsyncSentinelClient
from sentinel.core.models import Feature
from sentinel.core.types import DataType


async def setup_model(client: AsyncSentinelClient) -> str:
    """Register a model and set reference data.

    Returns:
        The model ID.
    """
    # Register model with features
    model = await client.register_model(
        name="async-demo-model",
        version="1.0.0",
        description="Demo model for async monitoring",
        features=[
            Feature(name="feature_a", data_type=DataType.NUMERIC),
            Feature(name="feature_b", data_type=DataType.NUMERIC),
            Feature(name="category", data_type=DataType.CATEGORICAL),
        ],
        prediction_type="classification",
    )
    print(f"Registered model: {model.name} (ID: {model.id})")

    # Set reference data
    await client.set_reference_data(
        model_id=model.id,
        feature_statistics={
            "feature_a": {
                "mean": 50.0,
                "std": 15.0,
                "min": 0.0,
                "max": 100.0,
            },
            "feature_b": {
                "mean": 0.0,
                "std": 1.0,
                "min": -3.0,
                "max": 3.0,
            },
            "category": {
                "categories": ["A", "B", "C", "D"],
                "counts": [400, 300, 200, 100],
            },
        },
        n_samples=1000,
    )
    print("Reference data set")

    return model.id


async def log_prediction_task(
    client: AsyncSentinelClient,
    model_id: str,
    task_id: int,
) -> None:
    """Log a single prediction (for concurrent execution).

    Args:
        client: Sentinel async client.
        model_id: Model identifier.
        task_id: Task identifier for logging.
    """
    categories = ["A", "B", "C", "D"]

    features = {
        "feature_a": random.gauss(50, 15),
        "feature_b": random.gauss(0, 1),
        "category": random.choice(categories),
    }

    prediction = random.choice([0, 1])
    prediction_proba = [0.3, 0.7] if prediction == 1 else [0.8, 0.2]

    await client.log_prediction(
        model_id=model_id,
        features=features,
        prediction=prediction,
        prediction_proba=prediction_proba,
    )


async def log_predictions_concurrent(
    client: AsyncSentinelClient,
    model_id: str,
    n_predictions: int,
    concurrency: int = 10,
) -> None:
    """Log predictions concurrently using asyncio.

    Args:
        client: Sentinel async client.
        model_id: Model identifier.
        n_predictions: Total number of predictions to log.
        concurrency: Maximum concurrent requests.
    """
    print(f"\nLogging {n_predictions} predictions with concurrency={concurrency}...")
    start_time = datetime.now()

    # Use semaphore to limit concurrency
    semaphore = asyncio.Semaphore(concurrency)

    async def bounded_task(task_id: int) -> None:
        async with semaphore:
            await log_prediction_task(client, model_id, task_id)

    # Create and run all tasks
    tasks = [bounded_task(i) for i in range(n_predictions)]
    await asyncio.gather(*tasks)

    elapsed = (datetime.now() - start_time).total_seconds()
    rate = n_predictions / elapsed
    print(f"  Logged {n_predictions} predictions in {elapsed:.2f}s ({rate:.1f}/s)")


async def log_predictions_batch(
    client: AsyncSentinelClient,
    model_id: str,
    n_predictions: int,
    batch_size: int = 100,
) -> None:
    """Log predictions in batches for better throughput.

    Args:
        client: Sentinel async client.
        model_id: Model identifier.
        n_predictions: Total number of predictions to log.
        batch_size: Size of each batch.
    """
    print(f"\nLogging {n_predictions} predictions in batches of {batch_size}...")
    start_time = datetime.now()

    categories = ["A", "B", "C", "D"]
    logged = 0

    while logged < n_predictions:
        current_batch_size = min(batch_size, n_predictions - logged)
        predictions = []

        for _ in range(current_batch_size):
            prediction = random.choice([0, 1])
            predictions.append({
                "model_id": model_id,
                "features": {
                    "feature_a": random.gauss(50, 15),
                    "feature_b": random.gauss(0, 1),
                    "category": random.choice(categories),
                },
                "prediction": prediction,
                "prediction_proba": [0.3, 0.7] if prediction == 1 else [0.8, 0.2],
            })

        count = await client.log_predictions_batch(predictions)
        logged += count

    elapsed = (datetime.now() - start_time).total_seconds()
    rate = n_predictions / elapsed
    print(f"  Logged {logged} predictions in {elapsed:.2f}s ({rate:.1f}/s)")


async def check_drift_async(client: AsyncSentinelClient, model_id: str) -> None:
    """Check drift status asynchronously.

    Args:
        client: Sentinel async client.
        model_id: Model identifier.
    """
    print("\nChecking drift status...")

    # Get current status
    status = await client.get_drift_status(model_id)
    print(f"  Current status: {status['status']}")
    print(f"  Overall score: {status['overall_score']:.4f}")

    # Trigger a full drift check
    print("\nTriggering drift check...")
    report = await client.trigger_drift_check(model_id)
    print(f"  Report ID: {report.id}")
    print(f"  Overall status: {report.overall_status}")

    if report.feature_results:
        print("  Feature results:")
        for name, result in report.feature_results.items():
            print(f"    {name}: score={result.score:.4f}")


async def monitor_drift_periodically(
    client: AsyncSentinelClient,
    model_id: str,
    interval_seconds: int = 5,
    iterations: int = 3,
) -> None:
    """Monitor drift status periodically.

    Args:
        client: Sentinel async client.
        model_id: Model identifier.
        interval_seconds: Check interval in seconds.
        iterations: Number of checks to perform.
    """
    print(f"\nMonitoring drift every {interval_seconds}s ({iterations} iterations)...")

    for i in range(iterations):
        status = await client.get_drift_status(model_id)
        timestamp = datetime.now().strftime("%H:%M:%S")
        print(f"  [{timestamp}] Status: {status['status']}, Score: {status['overall_score']:.4f}")

        if i < iterations - 1:
            await asyncio.sleep(interval_seconds)


async def main() -> None:
    """Run async monitoring example."""
    print("=== Sentinel Async Monitoring Example ===\n")

    # Use async context manager for automatic cleanup
    async with AsyncSentinelClient("http://localhost:8000") as client:
        # Check API health
        health = await client.health_check()
        print(f"API Status: {health['status']}")

        # Setup model
        model_id = await setup_model(client)

        # Compare concurrent vs batch logging
        await log_predictions_concurrent(client, model_id, n_predictions=100, concurrency=10)
        await log_predictions_batch(client, model_id, n_predictions=100, batch_size=50)

        # Check drift
        await check_drift_async(client, model_id)

        # Monitor periodically
        await monitor_drift_periodically(client, model_id, interval_seconds=2, iterations=3)

        # Get drift history
        print("\nFetching drift history...")
        reports, total = await client.get_drift_history(model_id, page_size=5)
        print(f"  Found {total} drift reports")
        for report in reports:
            print(f"    {report.id}: {report.overall_status} ({report.timestamp})")

    print("\n=== Async monitoring example completed ===")


if __name__ == "__main__":
    asyncio.run(main())
