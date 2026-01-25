---
slug: welcome-to-sentinel
title: Welcome to Sentinel
authors: [sentinel-team]
tags: [announcement]
---

We're excited to introduce **Sentinel**, a production-ready ML monitoring platform for detecting data drift, feature drift, and prediction distribution changes in your machine learning models.

<!-- truncate -->

## Why We Built Sentinel

Machine learning models in production face a silent killer: **data drift**. The data your model sees in production inevitably differs from its training data, causing performance to degrade over time. Without proper monitoring, you won't know there's a problem until your users complain or your metrics tank.

Sentinel solves this by providing:

- **Real-time drift detection** using statistical algorithms (KS Test, PSI, JS Divergence, Chi-Square)
- **Per-feature monitoring** with automatic type inference
- **Flexible alerting** via Slack, PagerDuty, email, or webhooks
- **Native Prometheus metrics** for enterprise monitoring stacks
- **Multiple SDKs** - Python, Go, and CLI for different workflows

## Getting Started

The fastest way to try Sentinel is with Docker:

```bash
docker-compose up
```

This starts the API server, dashboard, and seeds demo data so you can see drift detection in action immediately.

For detailed instructions, check out our [Quickstart Guide](/docs/getting-started/quickstart).

## What's Next

We're actively developing Sentinel and have exciting features planned:

- **Concept drift detection** for tracking model performance degradation
- **Automated retraining triggers** when drift exceeds thresholds
- **More integrations** with popular ML platforms
- **Enhanced visualization** in the dashboard

## Get Involved

Sentinel is open source under the MIT license. We welcome contributions!

- [GitHub Repository](https://github.com/sentinel-ml/sentinel)
- [Documentation](/docs/)
- [GitHub Discussions](https://github.com/sentinel-ml/sentinel/discussions)

Give us a star on GitHub if you find Sentinel useful, and let us know what features you'd like to see!
