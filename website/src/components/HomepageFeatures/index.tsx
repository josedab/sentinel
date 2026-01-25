import type {ReactNode} from 'react';
import clsx from 'clsx';
import Heading from '@theme/Heading';
import styles from './styles.module.css';

type FeatureItem = {
  title: string;
  icon: string;
  description: ReactNode;
};

const FeatureList: FeatureItem[] = [
  {
    title: 'Drift Detection',
    icon: '📊',
    description: (
      <>
        Detect data drift using multiple statistical algorithms including
        Kolmogorov-Smirnov test, Population Stability Index, Chi-Square test,
        and Jensen-Shannon divergence.
      </>
    ),
  },
  {
    title: 'Real-time Monitoring',
    icon: '⚡',
    description: (
      <>
        Monitor predictions in real-time with sub-millisecond logging overhead.
        Track feature distributions and prediction patterns as they happen.
      </>
    ),
  },
  {
    title: 'Framework Agnostic',
    icon: '🔌',
    description: (
      <>
        Works with any ML framework—scikit-learn, PyTorch, TensorFlow, XGBoost,
        or custom models. If it makes predictions, Sentinel can monitor it.
      </>
    ),
  },
  {
    title: 'Prometheus Metrics',
    icon: '📈',
    description: (
      <>
        Native Prometheus metrics endpoint for seamless integration with your
        existing monitoring stack. Grafana dashboards included.
      </>
    ),
  },
  {
    title: 'Flexible Alerting',
    icon: '🔔',
    description: (
      <>
        Send alerts to Slack, PagerDuty, email, or custom webhooks. Configure
        thresholds per model with cooldown periods to avoid alert fatigue.
      </>
    ),
  },
  {
    title: 'Multiple SDKs',
    icon: '🛠️',
    description: (
      <>
        Python SDK for data scientists, Go SDK for Kubernetes deployments, and
        a CLI for operations. Use what fits your workflow.
      </>
    ),
  },
];

function Feature({title, icon, description}: FeatureItem) {
  return (
    <div className={clsx('col col--4')}>
      <div className="text--center">
        <span className={styles.featureIcon} role="img" aria-label={title}>
          {icon}
        </span>
      </div>
      <div className="text--center padding-horiz--md">
        <Heading as="h3">{title}</Heading>
        <p>{description}</p>
      </div>
    </div>
  );
}

export default function HomepageFeatures(): ReactNode {
  return (
    <section className={styles.features}>
      <div className="container">
        <div className="row">
          {FeatureList.map((props, idx) => (
            <Feature key={idx} {...props} />
          ))}
        </div>
      </div>
    </section>
  );
}
