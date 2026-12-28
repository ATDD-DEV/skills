# The guides: setup and configuration

One VitePress setup that builds **separate sites**, one per kind of reader. Checked with VitePress 1.6.4, Vite 7 and Node 26
(December 2026).

```
<project>/docs/
├── Makefile                   every command; `make` lists them
├── package.json               one set of packages for all guides
├── guide.config.ts            what the guides share: product name, languages, search, layout
├── theme/                     colours and the Arabic font
├── user_guide/                a guide: its pages, and .vitepress/config.ts with its name, address, readers and menu
├── developer_guide/           another one, marked `internal: true`
├── deploy/, scripts/          server rules and release.sh: see deploy.md
└── build/                     the built sites, one folder each, ignored by Git
```

Why separate sites and not one with a hidden part: a page that is not in the build cannot leak from it, and each guide gets
its own menu, search and address.

## Ask first

Four answers decide everything, and a wrong guess means doing it again. Ask them together:

1. **Who reads it?** Users, developers and operators, or both. Who may see each one?
2. **One guide or two?** Two when both kinds of reader exist.
3. **Which folder?** `docs/` unless the user says otherwise. Show what is in it already.
4. **Which languages?** Only those somebody will maintain.

Say what it costs in the same message: about 105 MB of packages in `docs/node_modules` (ignored by Git), Node 20.19 or later
on the machine that builds, and nothing added to the application.

## Creating it

```bash
python3 <skill-dir>/scripts/scaffold.py . --title "Product name" --url https://docs.example.com \
    [--guides user,developer] [--locales en,fr,ar] [--repo-url https://github.com/org/repo] [--branch main] \
    [--base-url /docs/] [--dev-url https://team.example.com] [--dir docs] [--github-pages]
cd docs && make build
```

- **`docs/` already holds files:** they stay where they are and are not part of the sites. If one has a name the template
  needs, such as `docs/Makefile`, the script lists it and changes nothing. Moving old pages into a guide is the user's
  decision: show the list first, use `git mv`, then fix the links (`make check` finds the broken ones).
- Build once before writing: a failing build is easier to fix with two pages than with twenty.
- Commit the folder with `package-lock.json`.
- **Without Python** (`python` and `py` don't work either): copy `<skill-dir>/assets/site` to `docs/` yourself, without
  overwriting a file and without the guide that isn't wanted. Then replace each `__NAME__` with the value that `values` in
  `scaffold.py` gives it; `{__TRANSLATIONS__}` is `{}` when the guide is only in English. This prints what you missed:
  `git grep --untracked -nE "__[A-Z_]+__" -- docs`.

**Keep it independent of the application.** Reading or building the guides never needs the application, its database or its
containers. If the project builds a Docker image from this folder, add the guides, `docs/node_modules/` and `docs/build/` to
`.dockerignore`. The root `Makefile` stays as it is.

## Commands, in `docs/`

| Command | Does |
|---|---|
| `make start` | opens every guide: http://localhost:3000 (user), http://localhost:3001 (developer); reloads on save |
| `make user`, `make developer` | opens one |
| `make build` | builds every guide into `build/<name>_guide/` and prints the path |
| `make build-user`, `make build-developer` | builds one |
| `make check` | runs `check_docs.py` on the guides, and checks the links in all of `docs/` |
| `make clean` | deletes the packages and the built sites |

They install the packages when needed. **To read the docs, use `make start`.** `build/` is for a web server: opening its
`index.html` by double-click shows a page without styles. Say so when you hand over.

**Without `make`**, as on most Windows computers: run `npm install` once in `docs/`, then `npx vitepress dev user_guide` to open a
guide or `npx vitepress build user_guide` to build it. For `make check`, run `check_docs.py` as in `SKILL.md`.

## Common changes

- **A new page** needs a line in `sidebar` in its guide's `.vitepress/config.ts`. Without it nobody finds the page; `make
  check` reports `not-in-menu`. Groups: `{text: 'Orders', items: [{text: 'Refund an order', link: '/orders/refund'}]}`.
- **Another guide** (`admin_guide/`): copy a guide's folder, change `folder`, `name`, `port`, `url` and `internal`. The
  Makefile finds it by itself.
- **`internal`** is required. `true` keeps the guide out of search engines and makes `release.sh` ask for a password.
- **Colours:** `theme/custom.css`. Use the application's brand colour.
- **Logo:** put it in the guide's `public/` folder and add `logo: '/logo.svg'` to `themeConfig` in `guide.config.ts`.
- **Another language:** add it to `LANGUAGES` in `guide.config.ts`, then follow `translation.md`.

## Page syntax

Standard Markdown, plus:

~~~md
::: tip Optional title
Also: info, warning, danger, details.
:::
~~~

- Links between pages are relative file paths (`[Refunds](./refunds.md)`). A broken one fails the build.
- A link out of the guide, to another guide or to a file of the project, fails too. Use the full web address.
- `{{ value }}` is run as code, in inline code too: write `<span v-pre>{{ value }}</span>`. Code blocks are safe.
- `<Model>` in a sentence is read as a tag: put it in backticks.
- Mermaid is not included: a diagram shows as code. On a code host it is drawn, so keep it there and link to it, or save it as
  an SVG. Add a plugin only if the user wants diagrams in the guide.

## Why VitePress

Measured in December 2026 with one small guide on one machine. Run it again before changing tools:

| Tool | Installed size | What decided |
|---|---|---|
| **VitePress** | 104 MB | small, broken links fail the build, search and languages built in, 0 known vulnerabilities with the override below |
| mdBook | 13 MB | doesn't report broken links, prints the `sources:` block on the page |
| MkDocs | 37 MB | works; plain look |
| Hugo | 73 MB | the theme tried did not build |
| Sphinx with Furo | 114 MB | works; made for reStructuredText |
| Zensical | 132 MB | works |
| Material for MkDocs | 157 MB | works |
| Starlight | 220 MB | 7 known vulnerabilities; not built |
| Docusaurus | 540 MB | five times the size; 38 known vulnerabilities even with patches |

A project that already has one of these keeps it.

## Vulnerabilities and upgrades

- `package.json` has `"overrides": {"vite": "^7.0.0"}`: the Vite that VitePress 1.6.4 brings by itself has known
  vulnerabilities, one of them critical. `npm audit` finds 0 with it. Remove it once VitePress brings a newer Vite.
- The packages run only on the machine that builds. Visitors get plain files. Still, don't expose `make start` to a network,
  and don't build strangers' pull requests on a machine that holds secrets.
- To upgrade: read the release notes, change the version, `npm install`, `make build`, and look at a page in each language.
