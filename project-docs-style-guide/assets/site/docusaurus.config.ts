import {themes as prismThemes} from 'prism-react-renderer';
import type {Config} from '@docusaurus/types';
import type * as Preset from '@docusaurus/preset-classic';

// Runs in Node.js at build time, not in the browser.
//
// Two audiences, two docs instances:
//   guide/ -> /guide/  end-user guide, translated into every locale
//   dev/   -> /dev/    developer docs, English only (other locales fall back to English)
//
// A plain build is the public site: the developer docs are left out entirely (pages, sidebar, navbar
// link and search index). They are added only when DOCS_INTERNAL=1 is set, so forgetting an option, or a
// host that runs `npm run build` by itself, can never publish them.
const PUBLIC = process.env.DOCS_INTERNAL !== '1';

// Filled in by scaffold.py. Change here, then rebuild.
const SITE = {
  title: '__TITLE__',
  tagline: '__TAGLINE__',
  url: '__URL__', // scheme + host only, no path: https://docs.example.com
  baseUrl: '__BASE_URL__', // path the site is served under, with both slashes: '/' or '/my-repo/'
  devEditUrl: '__DEV_EDIT_URL__', // "Edit this page" on developer docs; '' to hide
};

const LOCALES: string[] = __LOCALES__;

const LOCALE_CONFIGS: Record<string, {label: string; direction?: 'ltr' | 'rtl'; htmlLang: string}> = {
  en: {label: 'English', htmlLang: 'en'},
  fr: {label: 'Français', htmlLang: 'fr'},
  ar: {label: 'العربية', direction: 'rtl', htmlLang: 'ar'},
};

const config: Config = {
  title: SITE.title,
  tagline: SITE.tagline,
  url: SITE.url,
  baseUrl: SITE.baseUrl,

  // One URL shape on every host: /guide/install/ served from guide/install/index.html.
  // Apache/LiteSpeed, nginx and GitHub Pages all serve that without rewrite rules.
  trailingSlash: true,

  future: {
    v4: true,
  },

  onBrokenLinks: 'throw',
  onBrokenAnchors: 'throw',
  markdown: {
    mermaid: true,
    hooks: {
      onBrokenMarkdownLinks: 'throw',
    },
  },

  customFields: {
    public: PUBLIC,
  },

  i18n: {
    defaultLocale: 'en',
    locales: LOCALES,
    localeConfigs: Object.fromEntries(
      LOCALES.map((locale) => [locale, LOCALE_CONFIGS[locale] ?? {label: locale, htmlLang: locale}]),
    ),
  },

  presets: [
    [
      'classic',
      {
        docs: {
          path: 'guide',
          routeBasePath: 'guide',
          sidebarPath: './sidebars.ts',
          // No edit link: end users cannot edit the repository.
          showLastUpdateTime: true,
        },
        blog: false,
        theme: {
          customCss: './src/css/custom.css',
        },
      } satisfies Preset.Options,
    ],
  ],

  plugins: PUBLIC
    ? []
    : [
        [
          '@docusaurus/plugin-content-docs',
          {
            id: 'dev',
            path: 'dev',
            routeBasePath: 'dev',
            sidebarPath: './sidebars.ts',
            editUrl: SITE.devEditUrl || undefined,
            showLastUpdateTime: true,
          },
        ],
      ],

  themes: [
    '@docusaurus/theme-mermaid',
    [
      '@easyops-cn/docusaurus-search-local',
      {
        hashed: true,
        language: LOCALES,
        docsRouteBasePath: PUBLIC ? ['guide'] : ['guide', 'dev'],
        docsDir: PUBLIC ? ['guide'] : ['guide', 'dev'],
        indexBlog: false,
        indexPages: false,
        highlightSearchTermsOnTargetPage: true,
      },
    ],
  ],

  themeConfig: {
    colorMode: {
      respectPrefersColorScheme: true,
    },
    docs: {
      sidebar: {
        hideable: true,
      },
    },
    navbar: {
      title: SITE.title,
      items: [
        {type: 'docSidebar', sidebarId: 'main', position: 'left', label: 'User guide'},
        ...(PUBLIC
          ? []
          : [{type: 'docSidebar', sidebarId: 'main', docsPluginId: 'dev', position: 'left', label: 'Developers'} as const]),
        ...(LOCALES.length > 1 ? [{type: 'localeDropdown', position: 'right'} as const] : []),
      ],
    },
    footer: {
      style: 'light',
      copyright: `© ${new Date().getFullYear()} ${SITE.title}`,
    },
    prism: {
      theme: prismThemes.github,
      darkTheme: prismThemes.dracula,
      additionalLanguages: ['bash', 'dart', 'nginx', 'apacheconf', 'ini', 'markup-templating', 'django'],
    },
  } satisfies Preset.ThemeConfig,
};

export default config;
