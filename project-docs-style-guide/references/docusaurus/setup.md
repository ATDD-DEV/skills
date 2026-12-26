# Docusaurus: setup and configuration

Checked with Docusaurus 3.10.2 (December 2026), `@easyops-cn/docusaurus-search-local` 0.55.3 and Node 26.

```
<project>/docs/                the site, with its own package.json; Node is needed only to build
├── guide/                     user guide -> /guide/
├── dev/                       developer docs -> /dev/, only in the internal build
├── i18n/ar/..., i18n/fr/...   translations of the guide and of the labels
├── deploy/                    htaccess, htaccess-internal.example, nginx.conf, github-pages.yml
├── scripts/release.sh         build, then zip or upload
└── docusaurus.config.ts       SITE and LOCALES at the top hold everything that differs per project
```

## Creating it

1. `node --version`: 20 or later.
2. From the project root:

   ```bash
   python3 <skill-dir>/scripts/scaffold.py . --title "Product name" --url https://docs.example.com \
       --locales en,fr,ar --repo-url https://github.com/org/repo [--branch main] [--base-url /] [--github-pages]
   cd docs && npm install && npm run build
   ```

   Only the languages somebody will maintain. `--url` is scheme and host; a sub-path goes in `--base-url`.
3. **`docs/` already holds something:** the script stops and changes nothing. Show the user what is there and ask. Loose
   notes can become developer pages (`git mv docs docs-old`, create the site, `git mv docs-old/*.md docs/dev/`, add front
   matter, fix the syntax below). Anything else stays, and the site goes in `--dir website`.
4. Build once before writing: a failing build is easier to fix with two pages than with twenty.
5. Commit the folder with `package-lock.json`.

On Windows, run the npm commands in WSL: they set a variable the Unix way.

## Known vulnerabilities

`npm audit` reports many problems in the packages Docusaurus builds with. In December 2026 a plain 3.10.2 site had 43, 17 of
them critical. The `overrides` in `package.json` pin three patched packages, which left 38: 17 high and none critical.

- They sit in the **build tools**: they run on the machine that builds or previews the site. Visitors get plain files.
- So build only pages you trust, don't expose `npm start` to a network, and don't build strangers' pull requests on a
  machine that holds secrets.
- **Don't run `npm audit fix --force`:** its "fix" is to go back to Docusaurus 3.7.0.
- After an upgrade, remove the `overrides` one at a time. Keep those that `npm audit` still needs.

## What the template sets, and why

| Setting | Value | Why |
| --- | --- | --- |
| Docs instances | `guide/` (preset, id `default`) at `/guide/`; `dev/` (id `dev`) at `/dev/` | Two audiences, two sidebars, translated separately, and the public build can drop one |
| `trailingSlash` | `true` | Pages are `x/index.html`, links end in `/`: Apache/LiteSpeed, nginx and GitHub Pages serve that without rewrites, and no host adds a redirect |
| `future.v4` | `true` | Opts into the v4 defaults now, so the v4 upgrade is small |
| `onBrokenLinks`, `onBrokenAnchors`, `markdown.hooks.onBrokenMarkdownLinks` | `throw` | A broken link fails the build instead of reaching readers |
| `markdown.mermaid` + `@docusaurus/theme-mermaid` | on | Architecture and flow diagrams as text that diffs and reviews |
| Search | `@easyops-cn/docusaurus-search-local`, one index per locale | Works offline, on internal hosts and on shared hosting; no Algolia account; Arabic and French stemming |
| Blog | off | Release notes belong in a changelog page, not a dated blog |
| `showLastUpdateTime` | on | Readers see how old a page is (from git: CI needs full history, `fetch-depth: 0`) |
| `editUrl` | dev docs only | Users can't edit the repository; developers can |
| `DOCS_INTERNAL=1` | adds the `dev` instance, its navbar item, search entries and homepage card | Public unless asked otherwise: a host that runs `npm run build` by itself can't publish internal pages |

All per-project values are in `SITE` and `LOCALES` at the top of `docusaurus.config.ts`.

## Common changes

**Order and group pages.** Each folder's sidebar is generated from the file tree. Order with front
matter `sidebar_position: 2`; a folder gets `_category_.json`:

```json
{"label": "Orders", "position": 3, "link": {"type": "generated-index", "description": "Taking, changing and refunding orders."}}
```

Number prefixes in file names (`01-install.md`) also order pages (Docusaurus strips them from the
URL), but inserting a page renames its neighbours: prefer `sidebar_position`.

**Page URL.** It follows the file path (`guide/orders/refund.md` -> `/guide/orders/refund/`). Set
`slug:` only to keep an old URL alive after a move; otherwise links in the wild break silently.

**Logo and favicon.** Put files in `static/img/`, then in the config: `favicon: 'img/favicon.ico'`
and `navbar.logo: {alt: 'Product', src: 'img/logo.svg'}`. Reuse the application's own logo.

**Colours.** `src/css/custom.css`, the `--ifm-color-primary*` shades. Use the application's brand
colour so the docs feel like part of the product.

**Add a locale.** Append it to `LOCALES` (English stays first), add a `LOCALE_CONFIGS` entry if it is
not `en`, `fr` or `ar` (`direction: 'rtl'` for right-to-left scripts), then follow
`translation.md`. The search plugin needs the locale to be one lunr supports (`ar`, `fr`, `de`,
`es`, `it`, `tr`, … are).

**Homepage.** `src/pages/index.tsx`: two cards. To make the guide the homepage instead, delete
`src/pages/index.tsx` and set the preset docs `routeBasePath: '/'` (then guide pages live at
`/install/`, not `/guide/install/`; update `docsRouteBasePath` of the search theme to match).

**Static files.** Anything in `static/` is copied to the site root as is (`static/files/manual.pdf`
-> `/files/manual.pdf`). Images for pages go next to the page and are linked relatively
(`![Orders list](./img/orders-list.png)`): the build checks and hashes them.

## Versioned docs: usually not

`npm run docusaurus docs:version 1.0` (guide) or `docs:version:dev 1.0` freezes a copy of every page.
From then on every fix has to be made in each copy. Do it only when **several versions are in use
at once and differ for the reader**: a mobile app whose old versions stay installed, a library with
users on two majors. A website or a single deployed app has one live version: its docs are the
current pages, and git history is the archive. Say this to the user before cutting a version.

## Markdown and MDX

Every `.md` and `.mdx` file is compiled as MDX 3. What breaks the build:

| Written | Fails because | Write instead |
| --- | --- | --- |
| `<!-- note -->` | HTML comments aren't MDX | `{/* note */}` |
| `{% include "x.html" %}`, `{{ value }}` in prose | `{` opens a JavaScript expression | backticks: `` `{% include "x.html" %}` ``, or a code block |
| `List<Order>`, `<Model>` in prose (a `<` touching a word; `a < b` with spaces is fine) | `<` opens a JSX tag | backticks, or `&lt;` |
| `<https://example.com>` | MDX has no autolinks | `[example.com](https://example.com)` or the bare URL |
| `<br>`, `<img src="x">` | unclosed tags | `<br />`, `<img src="x" />`, or Markdown |

Useful syntax:

~~~md
:::tip[Optional title]
Admonitions: note, tip, info, warning, danger.
:::

```bash title="Run from the project root"
python manage.py migrate
```

```mermaid
flowchart LR
  Browser --> Server --> Application --> Database
```
~~~

Tabs (one page, per platform) need an `.mdx` file and an import:
`import Tabs from '@theme/Tabs'; import TabItem from '@theme/TabItem';`.

Links between pages: relative file paths (`[Refunds](./refunds.md)`, `[Deploy](../deployment.md)`).
The build resolves and checks them; a URL path written by hand is not checked the same way.
A link from a guide page to a dev page (another instance) can only be a URL, and must not exist in
the public build: don't link from the guide into `dev/`.

## Commands

| Command (in `docs/`) | Does |
| --- | --- |
| `npm start` | dev server with every page, English only, reloads on save |
| `npm run start:ar` / `start:fr` | dev server in one locale (one locale at a time in dev) |
| `npm run build` | the public site, all locales, into `build/` |
| `npm run build:internal` | the same with the developer docs |
| `npm run serve` | serves `build/` locally, to check the real output, locale switcher included |
| `npm run write-translations -- --locale ar` | writes the label JSON files for a locale |
| `npm run clear` | clears the cache when the dev server shows stale content |

## Upgrading Docusaurus

All `@docusaurus/*` packages must have the same version. In `docs/`:

```bash
npm view @docusaurus/core version        # latest
npm i @docusaurus/core@X @docusaurus/faster@X @docusaurus/preset-classic@X @docusaurus/theme-mermaid@X
npm i -D @docusaurus/module-type-aliases@X @docusaurus/tsconfig@X @docusaurus/types@X
npm run build
```

Read the release notes between the two versions first (https://docusaurus.io/changelog). On a major
version (v4), read the upgrade guide and upgrade on its own branch, never with content changes.
Check that the search plugin's `peerDependencies` accept the new version (`npm view
@easyops-cn/docusaurus-search-local peerDependencies`).
