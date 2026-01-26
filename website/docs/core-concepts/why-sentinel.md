---
sidebar_position: 8
title: Why Sentinel
description: How Sentinel compares to other ML monitoring solutions.
---

# Why Sentinel?

Choosing the right ML monitoring tool is critical for maintaining model performance in production. This page explains what makes Sentinel different and when it's the right choice.

## The Problem Sentinel Solves

Machine learning models degrade silently. Unlike traditional software that fails loudly with errors, ML models continue producing outputs—just increasingly wrong ones. By the time you notice accuracy dropping, your model may have been making poor decisions for weeks.

**Data drift** is the root cause: the statistical properties of production data inevitably differ from training data. Customer behavior changes, market conditions shift, upstream data pipelines evolve. Your model sees patterns it wasn't trained on.

Sentinel catches drift early through continuous statistical monitoring, alerting you before degradation impacts users.

## Sentinel vs. The Alternatives

### Manual Monitoring

Many teams start with custom scripts and dashboards:

| Aspect | Manual Monitoring | Sentinel |
|--------|-------------------|----------|
| **Setup time** | Days to weeks | Minutes |
| **Statistical rigor** | Ad-hoc metrics | Validated algorithms (KS, PSI, Chi-Square, JS) |
| **Maintenance** | Ongoing engineering effort | Zero maintenance |
| **Alerting** | Build from scratch | Built-in (Slack, PagerDuty, Email, Webhooks) |
| **Visualization** | Custom dashboards | Streamlit dashboard + Grafana templates |
| **Multi-model** | Duplicated code per model | Unified API for all models |

**When manual makes sense:** You have a single, stable model and engineering capacity to maintain custom tooling.

**When Sentinel wins:** Multiple models, limited DevOps resources, or need for consistent monitoring practices across teams.

### Evidently AI

Evidently is a popular open-source ML monitoring library:

| Aspect | Evidently | Sentinel |
|--------|-----------|----------|
| **Architecture** | Python library (batch) | API service (real-time) |
| **Integration** | Embed in pipelines | SDK calls from any service |
| **Real-time** | Limited (primarily batch) | Native real-time support |
| **Storage** | You manage | Built-in (SQLite, PostgreSQL) |
| **API** | Python only | REST API + Python, Go, CLI |
| **Alerting** | Build yourself | Built-in channels |
| **Reports** | Rich HTML reports | Dashboard + Prometheus metrics |

**When Evidently wins:** Batch pipelines, need for detailed drift reports, data science-focused workflows.

**When Sentinel wins:** Real-time monitoring, microservices architecture, need for ops-friendly alerting and metrics.

### Arize AI / Fiddler / WhyLabs

Commercial ML observability platforms:

| Aspect | Commercial Platforms | Sentinel |
|--------|---------------------|----------|
| **Cost** | $1,000-10,000+/month | Free (open source) |
| **Data privacy** | Data leaves your infrastructure | Self-hosted, data stays local |
| **Features** | Extensive (explainability, fairness, etc.) | Focused on drift detection |
| **Setup** | Vendor onboarding | Self-service |
| **Customization** | Limited | Full source access |
| **Vendor lock-in** | High | None |

**When commercial wins:** Enterprise compliance requirements, need for managed service, extensive feature set beyond drift.

**When Sentinel wins:** Cost-sensitive teams, data privacy requirements, need for customization, want to avoid vendor lock-in.

### Prometheus + Custom Metrics

Some teams export model metrics to Prometheus directly:

| Aspect | Raw Prometheus | Sentinel |
|--------|---------------|----------|
| **Statistical tests** | DIY | Built-in (KS, PSI, Chi-Square, JS) |
| **Reference data** | Manual management | Automatic storage and comparison |
| **Feature-level tracking** | Complex setup | Native support |
| **Model registry** | None | Built-in |
| **ML-specific alerts** | Build yourself | Pre-configured thresholds |

**When raw Prometheus wins:** Already deep in Prometheus ecosystem, minimal monitoring needs.

**When Sentinel wins:** Need ML-specific statistical tests, want feature-level drift detection, don't want to build ML monitoring from scratch.

## Sentinel's Sweet Spot

Sentinel is purpose-built for teams that need:

### 1. Real-Time Drift Detection

Monitor every prediction as it happens, not in batch jobs hours later. Sub-millisecond logging overhead means no impact on model latency.

```python
# Predictions are logged in real-time
@monitor_prediction(model_id="fraud-detector")
def predict(features):
    return model.predict(features)
```

### 2. Statistical Rigor Without Complexity

Four battle-tested algorithms (KS Test, PSI, Chi-Square, Jensen-Shannon) with sensible defaults. No PhD required.

```python
# Automatic algorithm selection based on feature type
detector = UnifiedDriftDetector(
    numeric_method="ks_test",
    categorical_method="chi_square",
)
```

### 3. Ops-Friendly Integration

REST API, Prometheus metrics, and alerting channels that integrate with existing infrastructure.

```bash
# Native Prometheus metrics
curl http://localhost:8000/metrics

# Alerts go to your existing channels
SENTINEL_SLACK_WEBHOOK_URL=https://hooks.slack.com/...
```

### 4. Multi-Language Support

Python SDK for data scientists, Go SDK for Kubernetes-native deployments, CLI for operations.

```go
// Go SDK for high-performance services
client := sentinel.NewClient(
    sentinel.WithBaseURL("http://sentinel:8000"),
)
status, _ := client.GetDriftStatus(ctx, modelID)
```

### 5. Self-Hosted Simplicity

Run on your infrastructure with a single Docker command. Your data never leaves your network.

```bash
docker-compose --profile demo up
# API, Dashboard, and demo data running in minutes
```

## When NOT to Use Sentinel

Be honest about limitations:

- **Need extensive explainability?** Consider commercial platforms or Evidently.
- **Batch-only pipelines?** Evidently may be simpler to integrate.
- **Need managed service?** Look at commercial options.
- **Require enterprise support SLAs?** Sentinel is community-supported.
- **Need fairness/bias monitoring?** Not Sentinel's focus (yet).

## Decision Framework

Choose Sentinel if you answer "yes" to most of these:

- [ ] You have ML models in production (or will soon)
- [ ] You need real-time monitoring (not just batch)
- [ ] Data privacy matters (prefer self-hosted)
- [ ] You want to avoid vendor lock-in
- [ ] You have existing Prometheus/Grafana infrastructure
- [ ] Your team spans data science and engineering
- [ ] You want to start monitoring in under an hour

## Getting Started

Ready to try Sentinel? Start with the quickest path:

```bash
# One command to see it in action
docker-compose --profile demo up
```

Then explore:
- [5-Minute Quickstart](/docs/getting-started/quickstart)
- [Docker Quickstart with Demo Data](/docs/getting-started/docker-quickstart)
- [Core Concepts](/docs/core-concepts/drift-detection)

## Community

Sentinel is MIT licensed and community-driven:

- [GitHub Repository](https://github.com/sentinel-ml/sentinel)
- [GitHub Discussions](https://github.com/sentinel-ml/sentinel/discussions)
- [Discord Community](https://discord.gg/sentinel-ml)

Questions? Open a [GitHub Discussion](https://github.com/sentinel-ml/sentinel/discussions) or join Discord.
