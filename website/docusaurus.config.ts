import {themes as prismThemes} from 'prism-react-renderer';
import type {Config} from '@docusaurus/types';
import type * as Preset from '@docusaurus/preset-classic';

const config: Config = {
  title: 'Sentinel',
  tagline: 'Real-time ML Monitoring for Data Drift Detection',
  favicon: 'img/favicon.ico',

  future: {
    v4: true,
  },

  url: 'https://sentinel-ml.github.io',
  baseUrl: '/sentinel/',

  organizationName: 'sentinel-ml',
  projectName: 'sentinel',

  onBrokenLinks: 'throw',

  markdown: {
    hooks: {
      onBrokenMarkdownLinks: 'warn',
    },
  },

  i18n: {
    defaultLocale: 'en',
    locales: ['en'],
  },

  presets: [
    [
      'classic',
      {
        docs: {
          sidebarPath: './sidebars.ts',
          editUrl: 'https://github.com/sentinel-ml/sentinel/tree/main/website/',
          showLastUpdateAuthor: true,
          showLastUpdateTime: true,
        },
        blog: {
          showReadingTime: true,
          feedOptions: {
            type: ['rss', 'atom'],
            xslt: true,
          },
          editUrl: 'https://github.com/sentinel-ml/sentinel/tree/main/website/',
        },
        theme: {
          customCss: './src/css/custom.css',
        },
      } satisfies Preset.Options,
    ],
  ],

  themes: [
    [
      '@easyops-cn/docusaurus-search-local',
      {
        hashed: true,
        language: ['en'],
        highlightSearchTermsOnTargetPage: true,
        explicitSearchResultPath: true,
      },
    ],
  ],

  themeConfig: {
    image: 'img/sentinel-social-card.png',
    colorMode: {
      defaultMode: 'light',
      disableSwitch: false,
      respectPrefersColorScheme: true,
    },
    announcementBar: {
      id: 'star_us',
      content:
        '⭐ If you find Sentinel useful, give us a star on <a target="_blank" rel="noopener noreferrer" href="https://github.com/sentinel-ml/sentinel">GitHub</a>!',
      backgroundColor: '#3b82f6',
      textColor: '#ffffff',
      isCloseable: true,
    },
    navbar: {
      title: 'Sentinel',
      logo: {
        alt: 'Sentinel Logo',
        src: 'img/logo.svg',
      },
      items: [
        {
          type: 'docSidebar',
          sidebarId: 'docsSidebar',
          position: 'left',
          label: 'Docs',
        },
        {
          to: '/docs/guides/sklearn-integration',
          label: 'Guides',
          position: 'left',
        },
        {
          to: '/docs/api-reference/overview',
          label: 'API',
          position: 'left',
        },
        {to: '/blog', label: 'Blog', position: 'left'},
        {
          href: 'https://github.com/sentinel-ml/sentinel',
          label: 'GitHub',
          position: 'right',
        },
      ],
    },
    footer: {
      style: 'dark',
      links: [
        {
          title: 'Documentation',
          items: [
            {
              label: 'Getting Started',
              to: '/docs/getting-started/installation',
            },
            {
              label: 'Core Concepts',
              to: '/docs/core-concepts/drift-detection',
            },
            {
              label: 'Guides',
              to: '/docs/guides/sklearn-integration',
            },
            {
              label: 'API Reference',
              to: '/docs/api-reference/overview',
            },
          ],
        },
        {
          title: 'SDKs',
          items: [
            {
              label: 'Python SDK',
              to: '/docs/sdks/python',
            },
            {
              label: 'Go SDK',
              to: '/docs/sdks/go',
            },
            {
              label: 'CLI',
              to: '/docs/sdks/cli',
            },
          ],
        },
        {
          title: 'Community',
          items: [
            {
              label: 'Contributing',
              to: '/docs/community/contributing',
            },
            {
              label: 'Code of Conduct',
              to: '/docs/community/code-of-conduct',
            },
            {
              label: 'GitHub Discussions',
              href: 'https://github.com/sentinel-ml/sentinel/discussions',
            },
            {
              label: 'Discord',
              href: 'https://discord.gg/sentinel-ml',
            },
          ],
        },
        {
          title: 'More',
          items: [
            {
              label: 'Blog',
              to: '/blog',
            },
            {
              label: 'Changelog',
              to: '/docs/community/changelog',
            },
            {
              label: 'GitHub',
              href: 'https://github.com/sentinel-ml/sentinel',
            },
            {
              label: 'Releases',
              href: 'https://github.com/sentinel-ml/sentinel/releases',
            },
          ],
        },
      ],
      copyright: `Copyright © ${new Date().getFullYear()} Sentinel ML. Built with Docusaurus.`,
    },
    prism: {
      theme: prismThemes.github,
      darkTheme: prismThemes.dracula,
      additionalLanguages: ['bash', 'python', 'go', 'yaml', 'json', 'toml'],
    },
  } satisfies Preset.ThemeConfig,
};

export default config;
