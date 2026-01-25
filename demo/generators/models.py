"""Demo model definitions."""

from dataclasses import dataclass, field
from typing import Any


@dataclass
class DemoFeature:
    """Demo feature definition."""

    name: str
    data_type: str
    min_value: float | None = None
    max_value: float | None = None
    categories: list[str] | None = None
    drift_target: bool = False  # Will this feature drift?
    drift_amount: float = 0.3  # How much to shift


@dataclass
class DemoModel:
    """Demo model definition."""

    name: str
    description: str
    prediction_type: str
    features: list[DemoFeature]
    prediction_classes: list[Any] | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


def get_demo_models() -> list[DemoModel]:
    """Get list of demo models to seed.

    Returns:
        List of DemoModel definitions.
    """
    return [
        # Fraud Detection Model
        DemoModel(
            name="fraud-detection",
            description="Credit card fraud detection model",
            prediction_type="classification",
            prediction_classes=[0, 1],  # 0 = legit, 1 = fraud
            features=[
                DemoFeature(
                    name="transaction_amount",
                    data_type="numeric",
                    min_value=1.0,
                    max_value=10000.0,
                    drift_target=True,  # This will drift
                    drift_amount=0.4,
                ),
                DemoFeature(
                    name="transaction_hour",
                    data_type="numeric",
                    min_value=0,
                    max_value=23,
                ),
                DemoFeature(
                    name="merchant_category",
                    data_type="categorical",
                    categories=["retail", "food", "travel", "entertainment", "other"],
                ),
                DemoFeature(
                    name="is_online",
                    data_type="categorical",
                    categories=["true", "false"],
                ),
                DemoFeature(
                    name="distance_from_home",
                    data_type="numeric",
                    min_value=0.0,
                    max_value=1000.0,
                ),
            ],
            metadata={"team": "fraud-prevention", "tier": "critical"},
        ),
        # Churn Prediction Model
        DemoModel(
            name="churn-prediction",
            description="Customer churn prediction model",
            prediction_type="classification",
            prediction_classes=[0, 1],  # 0 = stay, 1 = churn
            features=[
                DemoFeature(
                    name="monthly_charges",
                    data_type="numeric",
                    min_value=20.0,
                    max_value=200.0,
                    drift_target=True,
                    drift_amount=0.35,
                ),
                DemoFeature(
                    name="tenure_months",
                    data_type="numeric",
                    min_value=1,
                    max_value=72,
                ),
                DemoFeature(
                    name="contract_type",
                    data_type="categorical",
                    categories=["month-to-month", "one-year", "two-year"],
                ),
                DemoFeature(
                    name="payment_method",
                    data_type="categorical",
                    categories=["credit_card", "bank_transfer", "electronic_check"],
                ),
                DemoFeature(
                    name="total_charges",
                    data_type="numeric",
                    min_value=100.0,
                    max_value=8000.0,
                ),
            ],
            metadata={"team": "customer-success", "tier": "high"},
        ),
        # Recommendation Ranker Model
        DemoModel(
            name="recommendation-ranker",
            description="Product recommendation ranking model",
            prediction_type="regression",
            features=[
                DemoFeature(
                    name="session_duration",
                    data_type="numeric",
                    min_value=10.0,
                    max_value=3600.0,
                    drift_target=True,
                    drift_amount=0.5,
                ),
                DemoFeature(
                    name="items_viewed",
                    data_type="numeric",
                    min_value=1,
                    max_value=50,
                ),
                DemoFeature(
                    name="user_segment",
                    data_type="categorical",
                    categories=["new", "returning", "loyal", "at-risk"],
                ),
                DemoFeature(
                    name="device_type",
                    data_type="categorical",
                    categories=["mobile", "desktop", "tablet"],
                ),
                DemoFeature(
                    name="time_since_last_purchase",
                    data_type="numeric",
                    min_value=0,
                    max_value=365,
                ),
            ],
            metadata={"team": "recommendations", "tier": "medium"},
        ),
    ]
