import rtl from 'postcss-rtlcss';
import {defineConfig, type DefaultTheme, type HeadConfig} from 'vitepress';

// One setup, separate sites. What every guide shares is here; each guide's .vitepress/config.ts holds its name, address and menu.
// package.json asks for a newer Vite than VitePress 1.6.4 does, because the older one has known vulnerabilities.
const PRODUCT = '__TITLE__';

type Menu = DefaultTheme.SidebarItem[];
type Guide = {
  folder: string;
  name: string;
  description: string;
  port: number; // for `make start`
  url: string; // scheme and host only: https://docs.example.com
  base?: string; // the path it is served under, with both slashes: '/' or '/docs/'
  internal: boolean; // true: for the team. Kept out of search engines, and release.sh uploads it only behind a password
  editUrl?: string; // ends in /:path
  sidebar: Menu;
  translations?: Record<string, {name: string; description: string; sidebar: Menu}>; // pages in <folder>/<language>/
};

// The interface's own words, per language. Add a language here before using it in `translations`.
const LANGUAGES: Record<string, {label: string; dir?: 'rtl'; theme: DefaultTheme.Config; search: object}> = {
  fr: {
    label: 'Français',
    theme: {
      outline: {label: 'Sur cette page'},
      docFooter: {prev: 'Page précédente', next: 'Page suivante'},
      lastUpdated: {text: 'Mis à jour le'},
      darkModeSwitchLabel: 'Apparence',
      sidebarMenuLabel: 'Menu',
      returnToTopLabel: 'Haut de page',
      langMenuLabel: 'Changer de langue',
      notFound: {title: 'Page introuvable', quote: '', linkText: 'Retour à l’accueil', linkLabel: 'Retour à l’accueil'},
    },
    search: {
      button: {buttonText: 'Rechercher', buttonAriaLabel: 'Rechercher'},
      modal: {
        noResultsText: 'Aucun résultat pour',
        resetButtonTitle: 'Effacer',
        backButtonTitle: 'Fermer',
        displayDetails: 'Afficher les détails',
        footer: {selectText: 'ouvrir', navigateText: 'parcourir', closeText: 'fermer'},
      },
    },
  },
  ar: {
    label: 'العربية',
    dir: 'rtl',
    theme: {
      outline: {label: 'في هذه الصفحة'},
      docFooter: {prev: 'الصفحة السابقة', next: 'الصفحة التالية'},
      lastUpdated: {text: 'آخر تحديث'},
      darkModeSwitchLabel: 'المظهر',
      sidebarMenuLabel: 'القائمة',
      returnToTopLabel: 'العودة إلى الأعلى',
      langMenuLabel: 'تغيير اللغة',
      notFound: {title: 'الصفحة غير موجودة', quote: '', linkText: 'العودة إلى الرئيسية', linkLabel: 'العودة إلى الرئيسية'},
    },
    search: {
      button: {buttonText: 'بحث', buttonAriaLabel: 'بحث'},
      modal: {
        noResultsText: 'لا توجد نتائج لـ',
        resetButtonTitle: 'مسح',
        backButtonTitle: 'إغلاق',
        displayDetails: 'عرض التفاصيل',
        footer: {selectText: 'فتح', navigateText: 'تنقل', closeText: 'إغلاق'},
      },
    },
  },
};

export const guide = ({folder, name, description, port, url, base = '/', internal, editUrl, sidebar, translations = {}}: Guide) => {
  const languages = Object.entries(translations);
  const head: HeadConfig[] = internal
    ? [['meta', {name: 'robots', content: 'noindex'}], ['meta', {name: 'docs-audience', content: 'internal'}]]
    : [];
  return defineConfig({
    title: `${PRODUCT}: ${name}`,
    description,
    base,
    head,
    outDir: `../build/${folder}`, // not VitePress's hidden .vitepress/dist
    lastUpdated: true,
    // VitePress puts a page's front matter in the built site. The source list is for check_docs.py, not for readers.
    transformPageData: (page) => {
      delete page.frontmatter.sources;
    },
    sitemap: internal ? undefined : {hostname: url + base},
    locales: languages.length
      ? {
          root: {label: 'English', lang: 'en'},
          ...Object.fromEntries(
            languages.map(([code, t]) => [
              code,
              {
                label: LANGUAGES[code].label,
                lang: code,
                dir: LANGUAGES[code].dir ?? 'ltr',
                title: `${PRODUCT}: ${t.name}`,
                description: t.description,
                themeConfig: {...LANGUAGES[code].theme, siteTitle: t.name, logoLink: `/${code}/`, sidebar: t.sidebar},
              },
            ]),
          ),
        }
      : undefined,
    themeConfig: {
      siteTitle: name,
      sidebar,
      editLink: editUrl ? {pattern: editUrl} : undefined,
      // The language menu opens the guide's first page. With `true` it opens the same page in the other language, which is
      // a "not found" page until everything is translated.
      i18nRouting: false,
      search: {
        provider: 'local',
        options: {
          locales: Object.fromEntries(languages.map(([code]) => [code, {translations: LANGUAGES[code].search}])),
          miniSearch: {
            options: {
              // Runs in the browser too, so it must stand alone. Accents and vowel signs don't count, and Arabic words are
              // found with or without "al-" (and "wal-", "bil-", ...).
              processTerm: (term: string) => {
                const plain = term.toLowerCase().normalize('NFD').replace(/\p{M}/gu, '').replace(/ى/g, 'ي').replace(/ة$/, 'ه');
                return plain.replace(/^(?:[وفبك]?ال|لل)(?=.{3})/, '');
              },
            },
          },
        },
      },
    },
    vite: {
      server: {port, strictPort: true},
      css: {postcss: {plugins: [rtl({ltrPrefix: ':where([dir="ltr"])', rtlPrefix: ':where([dir="rtl"])'})]}},
    },
  });
};
