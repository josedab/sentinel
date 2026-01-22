"""Usage metering for multi-tenant system.

This module provides usage tracking and metering
for billing and analytics purposes.
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any
from uuid import uuid4

logger = logging.getLogger(__name__)


class UsageMetric(str, Enum):
    """Types of usage metrics to track."""

    # Core operations
    PREDICTIONS = "predictions"
    DRIFT_CHECKS = "drift_checks"
    ALERTS_SENT = "alerts_sent"
    API_CALLS = "api_calls"

    # Storage
    STORAGE_BYTES = "storage_bytes"
    DATA_RETENTION_DAYS = "data_retention_days"

    # Features
    MODELS_ACTIVE = "models_active"
    FEATURES_TRACKED = "features_tracked"
    USERS_ACTIVE = "users_active"

    # Advanced
    EXPLANATIONS = "explanations"
    REMEDIATIONS = "remediations"
    CUSTOM_METRICS = "custom_metrics"


class AggregationPeriod(str, Enum):
    """Time periods for aggregation."""

    HOURLY = "hourly"
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"


@dataclass
class UsageRecord:
    """Individual usage record.

    Attributes:
        record_id: Unique identifier.
        tenant_id: Tenant identifier.
        metric: Usage metric type.
        value: Usage value.
        timestamp: When usage occurred.
        metadata: Additional context.
    """

    record_id: str
    tenant_id: str
    metric: UsageMetric
    value: float
    timestamp: datetime = field(default_factory=datetime.utcnow)
    model_id: str | None = None
    user_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def create(
        cls,
        tenant_id: str,
        metric: UsageMetric,
        value: float,
        model_id: str | None = None,
        user_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> "UsageRecord":
        """Create a new usage record.

        Args:
            tenant_id: Tenant identifier.
            metric: Usage metric.
            value: Usage value.
            model_id: Optional model identifier.
            user_id: Optional user identifier.
            metadata: Additional context.

        Returns:
            New usage record.
        """
        return cls(
            record_id=str(uuid4()),
            tenant_id=tenant_id,
            metric=metric,
            value=value,
            model_id=model_id,
            user_id=user_id,
            metadata=metadata or {},
        )

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "record_id": self.record_id,
            "tenant_id": self.tenant_id,
            "metric": self.metric.value,
            "value": self.value,
            "timestamp": self.timestamp.isoformat(),
            "model_id": self.model_id,
            "user_id": self.user_id,
        }


@dataclass
class AggregatedUsage:
    """Aggregated usage data.

    Attributes:
        tenant_id: Tenant identifier.
        metric: Usage metric type.
        period: Aggregation period.
        period_start: Start of period.
        period_end: End of period.
        total: Total usage in period.
        count: Number of records.
        average: Average per record.
        peak: Peak value in period.
    """

    tenant_id: str
    metric: UsageMetric
    period: AggregationPeriod
    period_start: datetime
    period_end: datetime
    total: float = 0.0
    count: int = 0
    average: float = 0.0
    peak: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "tenant_id": self.tenant_id,
            "metric": self.metric.value,
            "period": self.period.value,
            "period_start": self.period_start.isoformat(),
            "period_end": self.period_end.isoformat(),
            "total": self.total,
            "count": self.count,
            "average": self.average,
            "peak": self.peak,
        }


@dataclass
class UsageSummary:
    """Summary of tenant usage.

    Attributes:
        tenant_id: Tenant identifier.
        period_start: Start of summary period.
        period_end: End of summary period.
        metrics: Usage by metric type.
        total_cost: Estimated cost (if billing enabled).
    """

    tenant_id: str
    period_start: datetime
    period_end: datetime
    metrics: dict[UsageMetric, AggregatedUsage] = field(default_factory=dict)
    total_cost: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "tenant_id": self.tenant_id,
            "period_start": self.period_start.isoformat(),
            "period_end": self.period_end.isoformat(),
            "metrics": {
                k.value: v.to_dict() for k, v in self.metrics.items()
            },
            "total_cost": self.total_cost,
        }


class MeteringService:
    """Service for usage metering.

    Tracks and aggregates usage metrics for billing,
    analytics, and quota enforcement.

    Example:
        ```python
        metering = MeteringService(storage)

        # Record usage
        await metering.record_usage(
            tenant_id="tenant-123",
            metric=UsageMetric.PREDICTIONS,
            value=100,
        )

        # Get usage summary
        summary = await metering.get_usage_summary(
            tenant_id="tenant-123",
            start_time=datetime(2024, 1, 1),
            end_time=datetime(2024, 1, 31),
        )
        ```
    """

    def __init__(
        self,
        storage: Any,
        pricing: dict[UsageMetric, float] | None = None,
    ) -> None:
        """Initialize metering service.

        Args:
            storage: Storage backend.
            pricing: Optional pricing per metric unit.
        """
        self.storage = storage
        self.pricing = pricing or {}
        self._buffer: list[UsageRecord] = []
        self._buffer_size = 100

    async def record_usage(
        self,
        tenant_id: str,
        metric: UsageMetric,
        value: float = 1.0,
        model_id: str | None = None,
        user_id: str | None = None,
        metadata: dict[str, Any] | None = None,
        flush: bool = False,
    ) -> UsageRecord:
        """Record a usage event.

        Args:
            tenant_id: Tenant identifier.
            metric: Usage metric.
            value: Usage value.
            model_id: Optional model identifier.
            user_id: Optional user identifier.
            metadata: Additional context.
            flush: Force immediate storage.

        Returns:
            Created usage record.
        """
        record = UsageRecord.create(
            tenant_id=tenant_id,
            metric=metric,
            value=value,
            model_id=model_id,
            user_id=user_id,
            metadata=metadata,
        )

        self._buffer.append(record)

        if flush or len(self._buffer) >= self._buffer_size:
            await self._flush_buffer()

        return record

    async def _flush_buffer(self) -> None:
        """Flush buffered records to storage."""
        if not self._buffer:
            return

        await self.storage.save_usage_records(self._buffer)
        self._buffer = []

    async def flush(self) -> None:
        """Force flush all buffered records."""
        await self._flush_buffer()

    async def get_usage(
        self,
        tenant_id: str,
        metric: UsageMetric | None = None,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        model_id: str | None = None,
        limit: int = 1000,
    ) -> list[UsageRecord]:
        """Get usage records.

        Args:
            tenant_id: Tenant identifier.
            metric: Optional metric filter.
            start_time: Start of time range.
            end_time: End of time range.
            model_id: Optional model filter.
            limit: Maximum records.

        Returns:
            List of usage records.
        """
        # Flush buffer first to include recent records
        await self._flush_buffer()

        return await self.storage.get_usage_records(
            tenant_id=tenant_id,
            metric=metric,
            start_time=start_time,
            end_time=end_time,
            model_id=model_id,
            limit=limit,
        )

    async def get_aggregated_usage(
        self,
        tenant_id: str,
        metric: UsageMetric,
        period: AggregationPeriod,
        start_time: datetime,
        end_time: datetime | None = None,
    ) -> list[AggregatedUsage]:
        """Get aggregated usage data.

        Args:
            tenant_id: Tenant identifier.
            metric: Usage metric.
            period: Aggregation period.
            start_time: Start of range.
            end_time: End of range (default: now).

        Returns:
            List of aggregated usage data.
        """
        await self._flush_buffer()

        end_time = end_time or datetime.utcnow()

        # Get raw records
        records = await self.storage.get_usage_records(
            tenant_id=tenant_id,
            metric=metric,
            start_time=start_time,
            end_time=end_time,
            limit=100000,
        )

        # Determine period boundaries
        aggregations = []
        current_start = start_time

        while current_start < end_time:
            if period == AggregationPeriod.HOURLY:
                current_end = current_start + timedelta(hours=1)
            elif period == AggregationPeriod.DAILY:
                current_end = current_start + timedelta(days=1)
            elif period == AggregationPeriod.WEEKLY:
                current_end = current_start + timedelta(weeks=1)
            else:  # MONTHLY
                # Approximate month as 30 days
                current_end = current_start + timedelta(days=30)

            # Filter records for this period
            period_records = [
                r for r in records
                if current_start <= r.timestamp < current_end
            ]

            if period_records:
                values = [r.value for r in period_records]
                aggregation = AggregatedUsage(
                    tenant_id=tenant_id,
                    metric=metric,
                    period=period,
                    period_start=current_start,
                    period_end=min(current_end, end_time),
                    total=sum(values),
                    count=len(values),
                    average=sum(values) / len(values),
                    peak=max(values),
                )
            else:
                aggregation = AggregatedUsage(
                    tenant_id=tenant_id,
                    metric=metric,
                    period=period,
                    period_start=current_start,
                    period_end=min(current_end, end_time),
                )

            aggregations.append(aggregation)
            current_start = current_end

        return aggregations

    async def get_usage_summary(
        self,
        tenant_id: str,
        start_time: datetime,
        end_time: datetime | None = None,
    ) -> UsageSummary:
        """Get comprehensive usage summary.

        Args:
            tenant_id: Tenant identifier.
            start_time: Start of period.
            end_time: End of period (default: now).

        Returns:
            Usage summary.
        """
        await self._flush_buffer()

        end_time = end_time or datetime.utcnow()

        # Get all records
        records = await self.storage.get_usage_records(
            tenant_id=tenant_id,
            start_time=start_time,
            end_time=end_time,
            limit=100000,
        )

        # Group by metric
        metrics: dict[UsageMetric, list[float]] = {}
        for record in records:
            if record.metric not in metrics:
                metrics[record.metric] = []
            metrics[record.metric].append(record.value)

        # Create aggregations
        summary_metrics = {}
        total_cost = 0.0

        for metric, values in metrics.items():
            aggregation = AggregatedUsage(
                tenant_id=tenant_id,
                metric=metric,
                period=AggregationPeriod.MONTHLY,
                period_start=start_time,
                period_end=end_time,
                total=sum(values),
                count=len(values),
                average=sum(values) / len(values) if values else 0,
                peak=max(values) if values else 0,
            )
            summary_metrics[metric] = aggregation

            # Calculate cost if pricing available
            if metric in self.pricing:
                total_cost += aggregation.total * self.pricing[metric]

        return UsageSummary(
            tenant_id=tenant_id,
            period_start=start_time,
            period_end=end_time,
            metrics=summary_metrics,
            total_cost=total_cost if self.pricing else None,
        )

    async def get_metric_total(
        self,
        tenant_id: str,
        metric: UsageMetric,
        start_time: datetime,
        end_time: datetime | None = None,
    ) -> float:
        """Get total for a specific metric.

        Args:
            tenant_id: Tenant identifier.
            metric: Usage metric.
            start_time: Start of period.
            end_time: End of period.

        Returns:
            Total usage value.
        """
        await self._flush_buffer()

        end_time = end_time or datetime.utcnow()

        records = await self.storage.get_usage_records(
            tenant_id=tenant_id,
            metric=metric,
            start_time=start_time,
            end_time=end_time,
            limit=100000,
        )

        return sum(r.value for r in records)

    async def get_usage_by_model(
        self,
        tenant_id: str,
        start_time: datetime,
        end_time: datetime | None = None,
    ) -> dict[str, dict[UsageMetric, float]]:
        """Get usage breakdown by model.

        Args:
            tenant_id: Tenant identifier.
            start_time: Start of period.
            end_time: End of period.

        Returns:
            Usage by model and metric.
        """
        await self._flush_buffer()

        end_time = end_time or datetime.utcnow()

        records = await self.storage.get_usage_records(
            tenant_id=tenant_id,
            start_time=start_time,
            end_time=end_time,
            limit=100000,
        )

        # Group by model
        by_model: dict[str, dict[UsageMetric, float]] = {}
        for record in records:
            model_id = record.model_id or "unknown"
            if model_id not in by_model:
                by_model[model_id] = {}
            if record.metric not in by_model[model_id]:
                by_model[model_id][record.metric] = 0.0
            by_model[model_id][record.metric] += record.value

        return by_model

    async def get_usage_trend(
        self,
        tenant_id: str,
        metric: UsageMetric,
        days: int = 30,
    ) -> list[dict[str, Any]]:
        """Get daily usage trend.

        Args:
            tenant_id: Tenant identifier.
            metric: Usage metric.
            days: Number of days to analyze.

        Returns:
            Daily usage trend data.
        """
        end_time = datetime.utcnow()
        start_time = end_time - timedelta(days=days)

        aggregations = await self.get_aggregated_usage(
            tenant_id=tenant_id,
            metric=metric,
            period=AggregationPeriod.DAILY,
            start_time=start_time,
            end_time=end_time,
        )

        trend = []
        for i, agg in enumerate(aggregations):
            entry = {
                "date": agg.period_start.date().isoformat(),
                "total": agg.total,
                "average": agg.average,
                "change_percent": None,
            }

            # Calculate day-over-day change
            if i > 0 and aggregations[i - 1].total > 0:
                prev_total = aggregations[i - 1].total
                entry["change_percent"] = ((agg.total - prev_total) / prev_total) * 100

            trend.append(entry)

        return trend

    async def estimate_cost(
        self,
        tenant_id: str,
        start_time: datetime,
        end_time: datetime | None = None,
    ) -> dict[str, Any]:
        """Estimate cost for a period.

        Args:
            tenant_id: Tenant identifier.
            start_time: Start of period.
            end_time: End of period.

        Returns:
            Cost breakdown.
        """
        if not self.pricing:
            return {"error": "No pricing configured"}

        summary = await self.get_usage_summary(tenant_id, start_time, end_time)

        breakdown = {}
        total = 0.0

        for metric, agg in summary.metrics.items():
            if metric in self.pricing:
                cost = agg.total * self.pricing[metric]
                breakdown[metric.value] = {
                    "usage": agg.total,
                    "unit_price": self.pricing[metric],
                    "cost": cost,
                }
                total += cost

        return {
            "tenant_id": tenant_id,
            "period_start": start_time.isoformat(),
            "period_end": (end_time or datetime.utcnow()).isoformat(),
            "breakdown": breakdown,
            "total_cost": total,
        }

    async def compare_periods(
        self,
        tenant_id: str,
        period1_start: datetime,
        period1_end: datetime,
        period2_start: datetime,
        period2_end: datetime,
    ) -> dict[str, Any]:
        """Compare usage between two periods.

        Args:
            tenant_id: Tenant identifier.
            period1_start: Start of first period.
            period1_end: End of first period.
            period2_start: Start of second period.
            period2_end: End of second period.

        Returns:
            Comparison data.
        """
        summary1 = await self.get_usage_summary(
            tenant_id, period1_start, period1_end
        )
        summary2 = await self.get_usage_summary(
            tenant_id, period2_start, period2_end
        )

        comparison = {}

        all_metrics = set(summary1.metrics.keys()) | set(summary2.metrics.keys())
        for metric in all_metrics:
            period1_total = (
                summary1.metrics[metric].total
                if metric in summary1.metrics else 0
            )
            period2_total = (
                summary2.metrics[metric].total
                if metric in summary2.metrics else 0
            )

            change = period2_total - period1_total
            change_percent = (
                (change / period1_total * 100) if period1_total > 0 else None
            )

            comparison[metric.value] = {
                "period1": period1_total,
                "period2": period2_total,
                "change": change,
                "change_percent": change_percent,
            }

        return {
            "tenant_id": tenant_id,
            "period1": {
                "start": period1_start.isoformat(),
                "end": period1_end.isoformat(),
            },
            "period2": {
                "start": period2_start.isoformat(),
                "end": period2_end.isoformat(),
            },
            "comparison": comparison,
        }
