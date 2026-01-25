import type {ReactNode} from 'react';
import clsx from 'clsx';
import Link from '@docusaurus/Link';
import useDocusaurusContext from '@docusaurus/useDocusaurusContext';
import Layout from '@theme/Layout';
import HomepageFeatures from '@site/src/components/HomepageFeatures';
import Heading from '@theme/Heading';
import CodeBlock from '@theme/CodeBlock';

import styles from './index.module.css';

function HomepageHeader() {
  const {siteConfig} = useDocusaurusContext();
  return (
    <header className={clsx('hero hero--primary', styles.heroBanner)}>
      <div className="container">
        <Heading as="h1" className="hero__title">
          {siteConfig.title}
        </Heading>
        <p className="hero__subtitle">{siteConfig.tagline}</p>
        <div className={styles.buttons}>
          <Link
            className="button button--secondary button--lg"
            to="/docs/">
            Get Started
          </Link>
          <Link
            className="button button--outline button--secondary button--lg margin-left--md"
            to="/docs/getting-started/quickstart">
            Quickstart Guide
          </Link>
        </div>
      </div>
    </header>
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
      </div>
    </section>
  );
}

function CTASection(): ReactNode {
  return (
    <section className={styles.ctaSection}>
      <div className="container text--center">
        <Heading as="h2">Ready to Monitor Your Models?</Heading>
        <p>Get started with Sentinel in under 5 minutes using Docker.</p>
        <div className={styles.ctaButtons}>
          <Link
            className="button button--primary button--lg"
            to="/docs/getting-started/docker-quickstart">
            Docker Quickstart
          </Link>
          <Link
            className="button button--outline button--primary button--lg margin-left--md"
            href="https://github.com/sentinel-ml/sentinel">
            View on GitHub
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
        <CodeShowcase />
        <MetricsSection />
        <CTASection />
      </main>
    </Layout>
  );
}
