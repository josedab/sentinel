import type {ReactNode} from 'react';
import {useState} from 'react';
import clsx from 'clsx';
import Link from '@docusaurus/Link';
import useDocusaurusContext from '@docusaurus/useDocusaurusContext';
import Layout from '@theme/Layout';
import HomepageFeatures from '@site/src/components/HomepageFeatures';
import Heading from '@theme/Heading';
import CodeBlock from '@theme/CodeBlock';
import Tabs from '@theme/Tabs';
import TabItem from '@theme/TabItem';

import styles from './index.module.css';

function BadgesSection(): ReactNode {
  return (
    <div className={styles.badges}>
      <a href="https://github.com/sentinel-ml/sentinel/actions/workflows/ci.yml">
        <img src="https://github.com/sentinel-ml/sentinel/actions/workflows/ci.yml/badge.svg" alt="CI" />
      </a>
      <a href="https://codecov.io/gh/sentinel-ml/sentinel">
        <img src="https://codecov.io/gh/sentinel-ml/sentinel/branch/main/graph/badge.svg" alt="codecov" />
      </a>
      <a href="https://badge.fury.io/py/sentinel-ml">
        <img src="https://badge.fury.io/py/sentinel-ml.svg" alt="PyPI version" />
      </a>
      <a href="https://www.python.org/downloads/">
        <img src="https://img.shields.io/badge/python-3.9+-blue.svg" alt="Python 3.9+" />
      </a>
      <a href="https://opensource.org/licenses/MIT">
        <img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License: MIT" />
      </a>
    </div>
  );
}

function InstallCommand(): ReactNode {
  const [copied, setCopied] = useState(false);
  const command = 'pip install sentinel-ml';

  const handleCopy = () => {
    navigator.clipboard.writeText(command);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className={styles.installCommand}>
      <code className={styles.commandText}>$ {command}</code>
      <button
        className={styles.copyButton}
        onClick={handleCopy}
        title="Copy to clipboard"
        aria-label="Copy install command"
      >
        {copied ? '✓' : '📋'}
      </button>
    </div>
  );
}

function HomepageHeader() {
  const {siteConfig} = useDocusaurusContext();
  return (
    <header className={clsx('hero hero--primary', styles.heroBanner)}>
      <div className="container">
        <BadgesSection />
        <Heading as="h1" className="hero__title">
          {siteConfig.title}
        </Heading>
        <p className="hero__subtitle">{siteConfig.tagline}</p>
        <p className={styles.heroDescription}>
          Catch model degradation before it impacts your users. Sentinel monitors your ML models
          in production with statistical drift detection, real-time alerting, and seamless integrations.
        </p>
        <InstallCommand />
        <div className={styles.buttons}>
          <Link
            className="button button--secondary button--lg"
            to="/docs/">
            Get Started
          </Link>
          <Link
            className="button button--outline button--secondary button--lg"
            to="/docs/getting-started/quickstart">
            5-Minute Tutorial
          </Link>
          <Link
            className="button button--outline button--secondary button--lg"
            href="https://github.com/sentinel-ml/sentinel">
            GitHub
          </Link>
        </div>
      </div>
    </header>
  );
}

function InstallOptions(): ReactNode {
  return (
    <section className={styles.installSection}>
      <div className="container">
        <div className="text--center margin-bottom--lg">
          <Heading as="h2">Quick Install</Heading>
          <p>Choose your preferred installation method</p>
        </div>
        <Tabs>
          <TabItem value="pip" label="pip" default>
            <CodeBlock language="bash" title="Install with pip">
{`# Basic installation
pip install sentinel-ml

# With all extras (dashboard, alerts, CLI)
pip install sentinel-ml[all]

# Start monitoring
sentinel-api`}
            </CodeBlock>
          </TabItem>
          <TabItem value="docker" label="Docker">
            <CodeBlock language="bash" title="Run with Docker Compose">
{`# Clone the repository
git clone https://github.com/sentinel-ml/sentinel.git
cd sentinel

# Start with demo data
docker-compose --profile demo up

# Access:
# - API: http://localhost:8000
# - Dashboard: http://localhost:8501
# - Docs: http://localhost:8000/docs`}
            </CodeBlock>
          </TabItem>
          <TabItem value="go" label="Go SDK">
            <CodeBlock language="bash" title="Install Go SDK">
{`go get github.com/sentinel-ml/sentinel-go`}
            </CodeBlock>
            <CodeBlock language="go" title="Quick example">
{`package main

import (
    "context"
    sentinel "github.com/sentinel-ml/sentinel-go"
)

func main() {
    client := sentinel.NewClient(
        sentinel.WithBaseURL("http://localhost:8000"),
    )

    status, _ := client.GetDriftStatus(context.Background(), "model-id")
    fmt.Printf("Drift: %s\\n", status.OverallStatus)
}`}
            </CodeBlock>
          </TabItem>
        </Tabs>
      </div>
    </section>
  );
}

function ArchitectureDiagram(): ReactNode {
  return (
    <section className={styles.architectureSection}>
      <div className="container">
        <div className="text--center margin-bottom--lg">
          <Heading as="h2">How It Works</Heading>
          <p>Sentinel integrates seamlessly into your ML pipeline</p>
        </div>
        <div className={styles.architectureDiagram}>
          <svg viewBox="0 0 900 400" className={styles.diagramSvg}>
            {/* ML Model Box */}
            <g>
              <rect x="50" y="150" width="140" height="80" rx="8" className={styles.diagramBox} />
              <text x="120" y="185" className={styles.diagramTitle}>ML Model</text>
              <text x="120" y="210" className={styles.diagramSubtext}>Your predictions</text>
            </g>

            {/* Arrow 1 */}
            <g>
              <line x1="190" y1="190" x2="260" y2="190" className={styles.diagramArrow} markerEnd="url(#arrowhead)" />
              <text x="225" y="175" className={styles.diagramLabel}>SDK</text>
            </g>

            {/* Sentinel Core Box */}
            <g>
              <rect x="270" y="120" width="180" height="140" rx="8" className={styles.diagramBoxPrimary} />
              <text x="360" y="155" className={styles.diagramTitlePrimary}>Sentinel</text>
              <text x="360" y="180" className={styles.diagramSubtextPrimary}>Drift Detection</text>
              <text x="360" y="200" className={styles.diagramSubtextPrimary}>Feature Monitoring</text>
              <text x="360" y="220" className={styles.diagramSubtextPrimary}>Alert Management</text>
              <text x="360" y="240" className={styles.diagramSubtextPrimary}>Metrics Export</text>
            </g>

            {/* Arrow 2 - to Alerts */}
            <g>
              <line x1="450" y1="160" x2="520" y2="100" className={styles.diagramArrow} markerEnd="url(#arrowhead)" />
            </g>

            {/* Alerts Box */}
            <g>
              <rect x="530" y="50" width="140" height="80" rx="8" className={styles.diagramBox} />
              <text x="600" y="85" className={styles.diagramTitle}>Alerts</text>
              <text x="600" y="110" className={styles.diagramSubtext}>Slack, PagerDuty</text>
            </g>

            {/* Arrow 3 - to Dashboard */}
            <g>
              <line x1="450" y1="190" x2="520" y2="190" className={styles.diagramArrow} markerEnd="url(#arrowhead)" />
            </g>

            {/* Dashboard Box */}
            <g>
              <rect x="530" y="150" width="140" height="80" rx="8" className={styles.diagramBox} />
              <text x="600" y="185" className={styles.diagramTitle}>Dashboard</text>
              <text x="600" y="210" className={styles.diagramSubtext}>Visualizations</text>
            </g>

            {/* Arrow 4 - to Prometheus */}
            <g>
              <line x1="450" y1="220" x2="520" y2="280" className={styles.diagramArrow} markerEnd="url(#arrowhead)" />
            </g>

            {/* Prometheus Box */}
            <g>
              <rect x="530" y="250" width="140" height="80" rx="8" className={styles.diagramBox} />
              <text x="600" y="285" className={styles.diagramTitle}>Prometheus</text>
              <text x="600" y="310" className={styles.diagramSubtext}>/metrics</text>
            </g>

            {/* Arrow 5 - to Grafana */}
            <g>
              <line x1="670" y1="290" x2="740" y2="290" className={styles.diagramArrow} markerEnd="url(#arrowhead)" />
            </g>

            {/* Grafana Box */}
            <g>
              <rect x="750" y="250" width="120" height="80" rx="8" className={styles.diagramBox} />
              <text x="810" y="285" className={styles.diagramTitle}>Grafana</text>
              <text x="810" y="310" className={styles.diagramSubtext}>Dashboards</text>
            </g>

            {/* Reference Data - bottom */}
            <g>
              <rect x="270" y="300" width="180" height="60" rx="8" className={styles.diagramBoxSecondary} />
              <text x="360" y="325" className={styles.diagramTitle}>Reference Data</text>
              <text x="360" y="345" className={styles.diagramSubtext}>Training distribution</text>
            </g>

            {/* Arrow from Reference to Sentinel */}
            <g>
              <line x1="360" y1="300" x2="360" y2="260" className={styles.diagramArrow} markerEnd="url(#arrowhead)" />
            </g>

            {/* Arrowhead marker definition */}
            <defs>
              <marker id="arrowhead" markerWidth="10" markerHeight="7" refX="9" refY="3.5" orient="auto">
                <polygon points="0 0, 10 3.5, 0 7" className={styles.diagramArrowHead} />
              </marker>
            </defs>
          </svg>
        </div>
        <div className="text--center margin-top--lg">
          <Link className="button button--primary button--lg" to="/docs/core-concepts/architecture-overview">
            Learn More About Architecture
          </Link>
        </div>
      </div>
    </section>
  );
}

function CodeShowcase(): ReactNode {
  const pythonCode = `from sentinel.sdk import SentinelClient

# Connect to Sentinel
client = SentinelClient("http://localhost:8000")

# Register a model
model = client.register_model(
    name="fraud-detector",
    features=[
        {"name": "amount", "type": "numeric"},
        {"name": "merchant_category", "type": "categorical"},
    ]
)

# Log predictions
client.log_prediction(
    model_id=model.id,
    features={"amount": 150.00, "merchant_category": "retail"},
    prediction=0.15,
)

# Check for drift
status = client.get_drift_status(model.id)
print(f"Drift status: {status['overall_status']}")`;

  return (
    <section className={styles.codeShowcase}>
      <div className="container">
        <div className="row">
          <div className="col col--5">
            <Heading as="h2">Simple Integration</Heading>
            <p>
              Monitor your ML models in just a few lines of code. Sentinel's Python SDK
              makes it easy to track predictions and detect data drift in real-time.
            </p>
            <ul>
              <li>Register models with feature definitions</li>
              <li>Log predictions with minimal overhead</li>
              <li>Automatic drift detection</li>
              <li>Configurable alerting thresholds</li>
            </ul>
            <Link
              className="button button--primary button--lg"
              to="/docs/sdks/python">
              View SDK Docs
            </Link>
          </div>
          <div className="col col--7">
            <CodeBlock language="python" title="monitor.py">
              {pythonCode}
            </CodeBlock>
          </div>
        </div>
      </div>
    </section>
  );
}

function MetricsSection(): ReactNode {
  return (
    <section className={styles.metricsSection}>
      <div className="container">
        <div className="text--center margin-bottom--xl">
          <Heading as="h2">Built for Production</Heading>
          <p className={styles.metricsSubtitle}>
            Enterprise-ready features for monitoring ML models at scale
          </p>
        </div>
        <div className="row">
          <div className="col col--3 text--center">
            <div className={styles.metricCard}>
              <div className={styles.metricNumber}>4</div>
              <div className={styles.metricLabel}>Drift Algorithms</div>
              <p>KS Test, PSI, Chi-Square, Jensen-Shannon</p>
            </div>
          </div>
          <div className="col col--3 text--center">
            <div className={styles.metricCard}>
              <div className={styles.metricNumber}>10k+</div>
              <div className={styles.metricLabel}>Predictions/sec</div>
              <p>With PostgreSQL backend</p>
            </div>
          </div>
          <div className="col col--3 text--center">
            <div className={styles.metricCard}>
              <div className={styles.metricNumber}>3</div>
              <div className={styles.metricLabel}>SDKs</div>
              <p>Python, Go, CLI</p>
            </div>
          </div>
          <div className="col col--3 text--center">
            <div className={styles.metricCard}>
              <div className={styles.metricNumber}>4</div>
              <div className={styles.metricLabel}>Alert Channels</div>
              <p>Slack, PagerDuty, Email, Webhooks</p>
            </div>
          </div>
        </div>
        <div className="text--center margin-top--lg">
          <Link className="button button--secondary button--lg" to="/docs/core-concepts/benchmarks">
            View Benchmarks
          </Link>
        </div>
      </div>
    </section>
  );
}

function ComparisonSection(): ReactNode {
  return (
    <section className={styles.comparisonSection}>
      <div className="container">
        <div className="text--center margin-bottom--lg">
          <Heading as="h2">Why Sentinel?</Heading>
          <p>Purpose-built for ML monitoring with a focus on simplicity and performance</p>
        </div>
        <div className="row">
          <div className="col col--4">
            <div className={styles.comparisonCard}>
              <div className={styles.comparisonIcon}>🎯</div>
              <Heading as="h3">Focused</Heading>
              <p>
                Unlike general observability platforms, Sentinel is built specifically for
                ML drift detection. No bloat, no complexity—just the features you need.
              </p>
            </div>
          </div>
          <div className="col col--4">
            <div className={styles.comparisonCard}>
              <div className={styles.comparisonIcon}>🚀</div>
              <Heading as="h3">Fast</Heading>
              <p>
                Sub-millisecond logging overhead means you can monitor every prediction
                without impacting your model's latency. Batch APIs for high-throughput.
              </p>
            </div>
          </div>
          <div className="col col--4">
            <div className={styles.comparisonCard}>
              <div className={styles.comparisonIcon}>🔓</div>
              <Heading as="h3">Open Source</Heading>
              <p>
                MIT licensed with no vendor lock-in. Self-host on your infrastructure,
                keep your data private, and extend it to fit your needs.
              </p>
            </div>
          </div>
        </div>
        <div className="text--center margin-top--lg">
          <Link className="button button--outline button--primary button--lg" to="/docs/core-concepts/why-sentinel">
            See Full Comparison
          </Link>
        </div>
      </div>
    </section>
  );
}

function UsedBySection(): ReactNode {
  return (
    <section className={styles.usedBySection}>
      <div className="container text--center">
        <Heading as="h2">Trusted by ML Teams</Heading>
        <p className={styles.usedBySubtitle}>
          Join teams using Sentinel to monitor their production models
        </p>
        <div className={styles.usedByLogos}>
          <div className={styles.usedByPlaceholder}>
            <span>Your Logo Here</span>
            <p>Using Sentinel? <a href="https://github.com/sentinel-ml/sentinel/issues">Let us know!</a></p>
          </div>
        </div>
      </div>
    </section>
  );
}

function CTASection(): ReactNode {
  return (
    <section className={styles.ctaSection}>
      <div className="container text--center">
        <Heading as="h2">Ready to Monitor Your Models?</Heading>
        <p>Get started with Sentinel in under 5 minutes.</p>
        <div className={styles.ctaButtons}>
          <Link
            className="button button--primary button--lg"
            to="/docs/getting-started/quickstart">
            Start Tutorial
          </Link>
          <Link
            className="button button--outline button--primary button--lg"
            to="/docs/getting-started/docker-quickstart">
            Try with Docker
          </Link>
          <Link
            className="button button--outline button--primary button--lg"
            href="https://github.com/sentinel-ml/sentinel">
            Star on GitHub
          </Link>
        </div>
      </div>
    </section>
  );
}

export default function Home(): ReactNode {
  const {siteConfig} = useDocusaurusContext();
  return (
    <Layout
      title="Real-time ML Monitoring"
      description="Sentinel is a real-time ML monitoring platform for detecting data drift, feature drift, and prediction distribution changes in machine learning models.">
      <HomepageHeader />
      <main>
        <HomepageFeatures />
        <InstallOptions />
        <ArchitectureDiagram />
        <CodeShowcase />
        <MetricsSection />
        <ComparisonSection />
        <UsedBySection />
        <CTASection />
      </main>
    </Layout>
  );
}
