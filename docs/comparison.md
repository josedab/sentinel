# Comparison with Alternatives

Sentinel is one of several ML monitoring solutions available. This page compares Sentinel with other popular tools to help you choose the right solution for your needs.

## Quick Comparison

| Feature | Sentinel | Evidently | Alibi Detect | NannyML | WhyLabs |
|---------|----------|-----------|--------------|---------|---------|
| **License** | MIT | Apache 2.0 | Apache 2.0 | LGPL | Commercial |
| **Deployment** | Self-hosted | Self-hosted | Library | Self-hosted | SaaS |
| **Real-time API** | Yes | No | No | No | Yes |
| **Built-in Dashboard** | Yes (Streamlit) | Yes (HTML) | No | Yes | Yes |
| **Alerting** | Yes | No | No | No | Yes |
| **Python SDK** | Yes | Yes | Yes | Yes | Yes |
| **Async Support** | Yes | No | No | No | N/A |

## Detailed Comparison

### Sentinel vs Evidently

[Evidently](https://github.com/evidentlyai/evidently) is an excellent tool for ML monitoring with rich visualization capabilities.

**Choose Evidently if:**

- You need rich, interactive HTML reports for stakeholder presentations
- You're working primarily in Jupyter notebooks
- You need extensive visualization of drift metrics
- You want a mature, well-documented library

**Choose Sentinel if:**

- You need a REST API for real-time prediction logging
- You want async/await support for high-throughput systems
- You need built-in alerting (Slack, Email, PagerDuty)
- You prefer FastAPI-style integration patterns
- You want a lightweight, self-hosted solution

**Code Comparison:**

=== "Evidently"
    ```python
    from evidently.report import Report
    from evidently.metric_preset import DataDriftPreset

    report = Report(metrics=[DataDriftPreset()])
    report.run(reference_data=ref_df, current_data=curr_df)
    report.save_html("drift_report.html")
    ```

=== "Sentinel"
    ```python
    from sentinel.sdk.client import SentinelClient

    client = SentinelClient("http://localhost:8000")
    client.log_prediction(model_id, features, prediction)
    report = client.check_drift(model_id)
    ```

---

### Sentinel vs Alibi Detect

[Alibi Detect](https://github.com/SeldonIO/alibi-detect) provides state-of-the-art drift detection algorithms with academic rigor.

**Choose Alibi Detect if:**

- You need advanced algorithms (MMD, LSDD, classifier-based detection)
- You're working on research or need academic-quality implementations
- You need TensorFlow/PyTorch model-specific detectors
- You want the most comprehensive algorithm selection

**Choose Sentinel if:**

- You need a complete monitoring solution (not just detection)
- You want a simple setup without deep ML framework dependencies
- You need production features like alerting and storage
- You prefer REST API over library-only usage

**Algorithm Comparison:**

| Algorithm | Sentinel | Alibi Detect |
|-----------|----------|--------------|
| KS Test | Yes | Yes |
| Chi-Square | Yes | Yes |
| PSI | Yes | No |
| JS Divergence | Yes | No |
| MMD | No | Yes |
| LSDD | No | Yes |
| Classifier-based | No | Yes |
| Spot-the-diff | No | Yes |

---

### Sentinel vs NannyML

[NannyML](https://github.com/NannyML/nannyml) specializes in performance estimation and data drift detection.

**Choose NannyML if:**

- You need performance estimation without ground truth
- You want CBPE (Confidence-Based Performance Estimation)
- You need multivariate drift detection
- You want built-in data quality checks

**Choose Sentinel if:**

- You have ground truth labels available
- You need real-time prediction logging via API
- You want integrated alerting workflows
- You prefer async-first architecture

---

### Sentinel vs WhyLabs

[WhyLabs](https://whylabs.ai/) is a commercial SaaS platform for ML monitoring.

**Choose WhyLabs if:**

- You want a fully managed solution
- You need enterprise features and support
- You have budget for a commercial tool
- You need advanced anomaly detection

**Choose Sentinel if:**

- You need self-hosted, on-premise deployment
- You want full control over your data
- You prefer open-source solutions
- You have compliance requirements preventing SaaS usage

---

## Feature Matrix

### Drift Detection Algorithms

| Algorithm | Sentinel | Evidently | Alibi Detect | NannyML |
|-----------|:--------:|:---------:|:------------:|:-------:|
| Kolmogorov-Smirnov | Yes | Yes | Yes | Yes |
| Population Stability Index | Yes | Yes | No | No |
| Jensen-Shannon Divergence | Yes | Yes | No | Yes |
| Chi-Square | Yes | Yes | Yes | Yes |
| Wasserstein Distance | No | Yes | No | Yes |
| MMD (Maximum Mean Discrepancy) | No | No | Yes | No |
| Classifier-based | No | No | Yes | No |
| Multivariate | No | Yes | Yes | Yes |

### Deployment & Integration

| Feature | Sentinel | Evidently | Alibi Detect | NannyML |
|---------|:--------:|:---------:|:------------:|:-------:|
| REST API | Yes | No | No | No |
| Async/Await Support | Yes | No | No | No |
| Docker Image | Yes | No | No | Yes |
| Kubernetes Ready | Yes | No | No | Yes |
| Streamlit Dashboard | Yes | No | No | No |
| HTML Reports | No | Yes | No | Yes |
| Jupyter Integration | Yes | Yes | Yes | Yes |

### Alerting & Notifications

| Channel | Sentinel | Evidently | Alibi Detect | NannyML |
|---------|:--------:|:---------:|:------------:|:-------:|
| Slack | Yes | No | No | No |
| Email | Yes | No | No | No |
| PagerDuty | Yes | No | No | No |
| Webhook | Yes | No | No | No |

---

## When to Use Sentinel

Sentinel is the right choice when you need:

1. **Production-ready API** - REST API for logging predictions in real-time
2. **Async-first design** - High throughput with async/await patterns
3. **Built-in alerting** - Get notified via Slack, Email, or PagerDuty
4. **Simple deployment** - Docker-ready, self-hosted solution
5. **FastAPI ecosystem** - Familiar patterns if you use FastAPI
6. **Lightweight** - Minimal dependencies, easy to understand

## When to Consider Alternatives

Consider other tools when you need:

- **Rich HTML reports** → Evidently
- **Advanced algorithms** → Alibi Detect
- **Performance estimation** → NannyML
- **Managed solution** → WhyLabs

---

## Migration Guides

### From Evidently

```python
# Before (Evidently)
from evidently.metric_preset import DataDriftPreset
report = Report(metrics=[DataDriftPreset()])
report.run(reference_data=ref_df, current_data=curr_df)

# After (Sentinel)
from sentinel.sdk.client import SentinelClient
client = SentinelClient("http://localhost:8000")
await client.set_reference(model_id, ref_df.to_dict('list'))
# Log predictions as they come in
for pred in predictions:
    await client.log_prediction(model_id, pred.features, pred.value)
# Check drift
report = await client.check_drift(model_id)
```

### From Alibi Detect

```python
# Before (Alibi Detect)
from alibi_detect.cd import KSDrift
cd = KSDrift(reference_data, p_val=0.05)
preds = cd.predict(current_data)

# After (Sentinel)
from sentinel.drift.ks_test import KSTestDetector
detector = KSTestDetector(critical_threshold=0.05)
result = detector.detect(reference_data, current_data, "feature_name")
```

---

## Community & Support

| Aspect | Sentinel | Evidently | Alibi Detect | NannyML |
|--------|----------|-----------|--------------|---------|
| GitHub Stars | - | 5k+ | 2k+ | 1k+ |
| Documentation | Good | Excellent | Good | Good |
| Community | Growing | Large | Medium | Medium |
| Commercial Support | No | Yes | Yes (Seldon) | Yes |

---

## Conclusion

Each tool has its strengths. Sentinel focuses on being a **production-ready, API-first monitoring solution** with built-in alerting. If you need:

- A complete monitoring platform with API → **Sentinel**
- Rich reports and visualizations → **Evidently**
- Advanced detection algorithms → **Alibi Detect**
- Performance estimation → **NannyML**
- Managed enterprise solution → **WhyLabs**

Try Sentinel if you're building a production ML system that needs real-time monitoring with alerting capabilities.
