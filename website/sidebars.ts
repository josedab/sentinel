import type {SidebarsConfig} from '@docusaurus/plugin-content-docs';

const sidebars: SidebarsConfig = {
  docsSidebar: [
    'intro',
    {
      type: 'category',
      label: 'Getting Started',
      collapsed: false,
      items: [
        'getting-started/installation',
        'getting-started/quickstart',
        'getting-started/docker-quickstart',
      ],
    },
    {
      type: 'category',
      label: 'Core Concepts',
      items: [
        'core-concepts/drift-detection',
        'core-concepts/models-and-features',
        'core-concepts/reference-data',
        'core-concepts/monitoring-workflow',
        'core-concepts/alerting',
      ],
    },
    {
      type: 'category',
      label: 'Guides',
      items: [
        'guides/sklearn-integration',
        'guides/pytorch-integration',
        'guides/mlflow-integration',
        'guides/prometheus-grafana',
        'guides/alerting-setup',
        'guides/production-deployment',
      ],
    },
    {
      type: 'category',
      label: 'SDKs',
      items: [
        'sdks/python',
        'sdks/go',
        'sdks/cli',
      ],
    },
    {
      type: 'category',
      label: 'API Reference',
      items: [
        'api-reference/overview',
        'api-reference/models',
        'api-reference/predictions',
        'api-reference/drift',
        'api-reference/alerts',
        'api-reference/metrics',
      ],
    },
    {
      type: 'category',
      label: 'Configuration',
      items: [
        'configuration/environment-variables',
        'configuration/drift-thresholds',
        'configuration/storage',
      ],
    },
    {
      type: 'category',
      label: 'Troubleshooting',
      items: [
        'troubleshooting/common-issues',
        'troubleshooting/debugging',
        'troubleshooting/faq',
      ],
    },
  ],
};

export default sidebars;
