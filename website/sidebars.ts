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
        'core-concepts/semantic-drift',
        'core-concepts/models-and-features',
        'core-concepts/reference-data',
        'core-concepts/monitoring-workflow',
        'core-concepts/alerting',
        'core-concepts/architecture-overview',
        'core-concepts/why-sentinel',
        'core-concepts/benchmarks',
      ],
    },
    {
      type: 'category',
      label: 'Guides',
      items: [
        {
          type: 'category',
          label: 'ML Framework Integrations',
          items: [
            'guides/sklearn-integration',
            'guides/pytorch-integration',
            'guides/mlflow-integration',
          ],
        },
        {
          type: 'category',
          label: 'LLM Observability',
          items: [
            'guides/llm-observability',
          ],
        },
        {
          type: 'category',
          label: 'Enterprise Features',
          items: [
            'guides/multitenancy',
            'guides/rbac',
            'guides/automated-remediation',
            'guides/compliance-audit',
          ],
        },
        {
          type: 'category',
          label: 'Advanced',
          items: [
            'guides/streaming-kafka',
            'guides/kubernetes-operator',
            'guides/performance-tracking',
            'guides/explainability',
          ],
        },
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
        'api-reference/remediation',
      ],
    },
    {
      type: 'category',
      label: 'Configuration',
      items: [
        'configuration/environment-variables',
        'configuration/drift-thresholds',
        'configuration/storage',
        'configuration/tenants',
        'configuration/audit-trail',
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
    {
      type: 'category',
      label: 'Community',
      items: [
        'community/contributing',
        'community/code-of-conduct',
        'community/changelog',
      ],
    },
  ],
};

export default sidebars;
