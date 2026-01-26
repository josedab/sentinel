# ADR-0011: Alert Deduplication and Rate Limiting

## Status

Accepted

## Date

2024-05-15

## Context

ML monitoring systems can generate high volumes of alerts:
- Drift detection runs periodically (e.g., every 5 minutes)
- Multiple features may drift simultaneously
- Temporary spikes can trigger many alerts before stabilizing
- Multiple models may share similar issues (e.g., upstream data problem)

Without controls, operators experience **alert fatigue**:
- Important alerts get lost in noise
- On-call engineers become desensitized
- Response time degrades as alerts are ignored
- Team morale suffers from constant interruptions

### Requirements

- Prevent duplicate alerts for the same ongoing issue
- Limit alert volume per model and globally
- Preserve critical alerts even during storms
- Support multiple notification channels with different limits
- Enable alerting to resume when issues are resolved

## Decision

We implement **alert deduplication with configurable windows** and **rate limiting at multiple levels**.

### AlertManager Design

```python
class AlertManager:
    def __init__(
        self,
        storage: Storage,
        deduplication_window_minutes: int = 60,
        max_alerts_per_hour: int = 100,
        max_alerts_per_model_per_hour: int = 10,
    ):
        self._channels: dict[str, AlertChannel] = {}
        self._model_channels: dict[str, list[str]] = {}
        self._recent_alerts: dict[str, datetime] = {}  # For deduplication

    async def create_alert_from_report(
        self,
        report: DriftReport,
    ) -> Alert | None:
        """Create alert from drift report with deduplication."""
        alert_key = self._get_deduplication_key(report)

        # Check deduplication
        if self._is_duplicate(alert_key):
            logger.debug(f"Suppressed duplicate alert: {alert_key}")
            return None

        # Check rate limits
        if not self._check_rate_limits(report.model_id):
            logger.warning(f"Rate limit exceeded for {report.model_id}")
            return None

        # Create and store alert
        alert = Alert(
            model_id=report.model_id,
            severity=self._determine_severity(report),
            title=f"Drift detected in {report.model_id}",
            message=self._format_message(report),
            drift_report_id=report.report_id,
        )

        await self.storage.save_alert(alert)
        self._record_alert(alert_key, report.model_id)

        return alert
```

### Deduplication Strategy

```python
def _get_deduplication_key(self, report: DriftReport) -> str:
    """Generate key for deduplication.

    Key components:
    - model_id: Same model
    - status: Same severity level
    - top_features: Same features drifting

    This allows new alerts when:
    - Different model drifts
    - Severity escalates (warning -> critical)
    - Different features start drifting
    """
    top_features = sorted(report.top_drifted_features[:3])
    return f"{report.model_id}:{report.status}:{','.join(top_features)}"

def _is_duplicate(self, key: str) -> bool:
    """Check if alert is duplicate within window."""
    if key not in self._recent_alerts:
        return False

    last_alert = self._recent_alerts[key]
    elapsed = (datetime.utcnow() - last_alert).total_seconds()
    window_seconds = self.deduplication_window_minutes * 60

    return elapsed < window_seconds

def _record_alert(self, key: str, model_id: str) -> None:
    """Record alert for deduplication and rate limiting."""
    now = datetime.utcnow()
    self._recent_alerts[key] = now
    self._model_alert_times[model_id].append(now)
    self._global_alert_times.append(now)
```

### Rate Limiting

```python
def _check_rate_limits(self, model_id: str) -> bool:
    """Check if alert is within rate limits."""
    now = datetime.utcnow()
    hour_ago = now - timedelta(hours=1)

    # Global rate limit
    global_count = sum(
        1 for t in self._global_alert_times if t > hour_ago
    )
    if global_count >= self.max_alerts_per_hour:
        return False

    # Per-model rate limit
    model_count = sum(
        1 for t in self._model_alert_times.get(model_id, [])
        if t > hour_ago
    )
    if model_count >= self.max_alerts_per_model_per_hour:
        return False

    return True
```

### Severity-Based Bypass

Critical alerts can bypass rate limits:

```python
async def create_alert_from_report(
    self,
    report: DriftReport,
    bypass_rate_limit: bool = False,
) -> Alert | None:
    severity = self._determine_severity(report)

    # Critical alerts bypass per-model limits
    if severity == AlertSeverity.CRITICAL:
        bypass_rate_limit = True

    if not bypass_rate_limit and not self._check_rate_limits(report.model_id):
        return None

    # ... create alert
```

### Multi-Channel Routing

Different channels can have different limits:

```python
@dataclass
class ChannelConfig:
    channel: AlertChannel
    min_severity: AlertSeverity = AlertSeverity.WARNING
    max_per_hour: int = 50
    deduplication_window_minutes: int = 60

class AlertManager:
    async def send_alert(
        self,
        alert: Alert,
        channel_names: list[str] | None = None,
    ) -> dict[str, bool]:
        """Send alert to configured channels."""
        if channel_names is None:
            channel_names = self._get_channels_for_model(alert.model_id)

        results = {}
        for name in channel_names:
            config = self._channel_configs.get(name)
            if config is None:
                continue

            # Check channel-specific limits
            if alert.severity.value < config.min_severity.value:
                results[name] = False
                continue

            if not self._check_channel_rate_limit(name, config):
                results[name] = False
                continue

            # Send to channel
            try:
                success = await config.channel.send(alert)
                results[name] = success
            except Exception as e:
                logger.error(f"Failed to send to {name}: {e}")
                results[name] = False

        return results
```

### Alert Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Triggered: Drift detected
    Triggered --> Deduplicated: Duplicate within window
    Triggered --> RateLimited: Limit exceeded
    Triggered --> Sent: Channels notified
    Deduplicated --> [*]: Suppressed
    RateLimited --> [*]: Suppressed
    Sent --> Acknowledged: User action
    Sent --> AutoResolved: Drift resolved
    Acknowledged --> Resolved: Manual close
    AutoResolved --> [*]
    Resolved --> [*]
```

### Auto-Resolution

Alerts auto-resolve when the underlying issue clears:

```python
async def check_and_resolve_alerts(self) -> list[Alert]:
    """Check active alerts and resolve if conditions cleared."""
    resolved = []

    active_alerts = await self.storage.get_active_alerts()

    for alert in active_alerts:
        # Get latest drift report
        report = await self.storage.get_latest_drift_report(alert.model_id)

        if report and report.status == DriftStatus.NO_DRIFT:
            alert.status = AlertStatus.AUTO_RESOLVED
            alert.resolved_at = datetime.utcnow()
            alert.resolution_note = "Drift returned to normal"
            await self.storage.save_alert(alert)
            resolved.append(alert)

    return resolved
```

### Configuration

```python
@dataclass
class AlertConfig:
    # Global limits
    max_alerts_per_hour: int = 100
    max_alerts_per_model_per_hour: int = 10

    # Deduplication
    deduplication_window_minutes: int = 60
    deduplication_key_fields: list[str] = field(
        default_factory=lambda: ["model_id", "status", "top_features"]
    )

    # Severity thresholds
    warning_threshold: float = 0.1
    critical_threshold: float = 0.2

    # Auto-resolution
    auto_resolve_enabled: bool = True
    auto_resolve_check_interval: int = 300  # 5 minutes

    # Escalation
    escalation_enabled: bool = False
    escalation_after_minutes: int = 30
    escalation_channels: list[str] = field(default_factory=list)
```

### Environment Variables

```bash
# Deduplication
SENTINEL_ALERT_DEDUP_WINDOW_MINUTES=60

# Rate limits
SENTINEL_ALERT_MAX_PER_HOUR=100
SENTINEL_ALERT_MAX_PER_MODEL_PER_HOUR=10

# Thresholds
SENTINEL_ALERT_WARNING_THRESHOLD=0.1
SENTINEL_ALERT_CRITICAL_THRESHOLD=0.2

# Auto-resolution
SENTINEL_ALERT_AUTO_RESOLVE=true
SENTINEL_ALERT_AUTO_RESOLVE_INTERVAL=300
```

## Consequences

### Positive

- **Reduced noise**: Duplicate and excessive alerts suppressed
- **Focus on important**: Critical alerts preserved
- **Operator sanity**: Sustainable alert volume
- **Automatic recovery**: Alerts resolve when issues clear
- **Flexibility**: Per-channel and per-model configuration

### Negative

- **Potential missed alerts**: Rate limiting may suppress legitimate alerts
- **Complexity**: Multiple levels of configuration
- **State management**: Must track recent alerts for deduplication
- **Tuning required**: Thresholds need adjustment per deployment

### Mitigations

- **Critical bypass**: Critical alerts bypass per-model limits
- **Metrics**: Track suppression rates for tuning
- **Escalation**: Escalate if alerts persist after acknowledgment
- **Dashboard**: Show suppressed alerts in UI for visibility

## Alternatives Considered

### No Deduplication

**Rejected** because:
- Alert storms during incidents
- Operator fatigue and burnout
- Important signals lost in noise

### Time-Based Batching

**Considered** because:
- Simple implementation
- Predictable behavior

**Partially adopted** - alerts within deduplication window are effectively batched.

### ML-Based Alert Correlation

**Considered for future** because:
- Could identify related alerts
- Reduce noise intelligently

**Not implemented initially** because:
- Requires training data
- Complex to implement well
- Deduplication handles most cases

### Exponential Backoff

**Considered** because:
- Gradually reduces frequency
- Self-adjusting

**Rejected** because:
- May suppress too aggressively over time
- Harder to reason about
- Fixed window simpler for operators

## Monitoring and Tuning

### Metrics to Track

```python
# Prometheus metrics
alert_created_total = Counter(
    "sentinel_alerts_created_total",
    "Total alerts created",
    ["model_id", "severity"]
)

alert_suppressed_total = Counter(
    "sentinel_alerts_suppressed_total",
    "Alerts suppressed by dedup/rate limit",
    ["model_id", "reason"]  # duplicate, rate_limit
)

alert_sent_total = Counter(
    "sentinel_alerts_sent_total",
    "Alerts sent to channels",
    ["channel", "success"]
)
```

### Tuning Guidelines

| Symptom | Adjustment |
|---------|------------|
| Too many alerts | Increase dedup window, lower rate limits |
| Missing alerts | Decrease dedup window, raise rate limits |
| Critical alerts missed | Ensure critical bypass is enabled |
| Channels overwhelmed | Set per-channel limits |
| Slow resolution | Enable auto-resolve, reduce check interval |

## References

- [Google SRE: Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/)
- [PagerDuty: Alert Fatigue](https://www.pagerduty.com/resources/learn/what-is-alert-fatigue/)
- [Prometheus Alerting Best Practices](https://prometheus.io/docs/practices/alerting/)
