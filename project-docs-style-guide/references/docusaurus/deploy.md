# Docusaurus: building and deploying

Every upload is the user's decision: show the command first, and run `--dry-run` before the first real one.

## First: which build, where

| Target | Readers | Build | Protect developer docs by |
| --- | --- | --- | --- |
| Public subdomain (cPanel or VPS) | users | `build` | leaving them out |
| Protected subdomain (cPanel or VPS) | the team | `build:internal` | HTTP basic auth on the whole site |
| Netlify, Vercel, Cloudflare Pages | anyone with the link | `build` | leaving them out: don't set `DOCS_INTERNAL` there |
| GitHub Pages | anyone with the link | `build` (the workflow does this) | leaving them out: Pages is public even for a private repository, except on GitHub Enterprise with private Pages |
| Local only | you | `build:internal` | not deploying |

Want both a public guide and team-only developer docs? Two deployments of the same commit: the
public build to the public host, the full build to a protected one (or local only).

`url` and `baseUrl` in `docusaurus.config.ts` must match where the site is served, or assets 404:

| Served at | `url` | `baseUrl` |
| --- | --- | --- |
| `https://docs.example.com/` | `https://docs.example.com` | `/` |
| `https://example.com/docs/` | `https://example.com` | `/docs/` |
| `https://org.github.io/repo/` | `https://org.github.io` | `/repo/` |
| GitHub Pages with a custom domain | `https://docs.example.com` | `/`, plus `static/CNAME` containing `docs.example.com` |

`release.sh` names every build after the git tag or commit it came from, and writes the same into
`docs-release.txt` on the site, so "which docs are live?" has an answer.

## What `release.sh` refuses

- **No `--public` or `--internal`:** it has no default.
- **Uploading the developer docs with no password** in `deploy/htaccess-internal`. If it is set on the server
  (nginx, or cPanel Directory Privacy alone), add `--host-protected --netrc FILE`: the server's own `.htaccess`
  is then left as it is.
  The file holds one login in curl's format (`machine HOST login USER password PASSWORD`). The user creates it, outside
  the repository and with `chmod 600`. Agents don't read it or ask for the password.
- **Sending developer docs to an address that doesn't ask for a password.** Before any page, it sends the password rule and
  one harmless file with a random code. The address must answer 401 over https and give that code back, which proves that it
  serves this folder and not another protected one. Plain http must lead to https or be closed. Any other answer stops it.
  If this site's address differs from `url` in `docusaurus.config.ts`, give it with `--check-url`. The DNS and the
  certificate have to work before the first upload.
- **A folder with someone else's files in it.** The upload deletes what is not in the build, so the folder must be new, empty,
  or an earlier upload (it has `docs-release.txt`). `public_html` and other main web folders are always refused.
  Never create `docs-release.txt` by hand to get past this: it is the only thing between a typo and a deleted site.

## Local only

```bash
cd docs && npm run build:internal && npm run serve        # http://localhost:3000, all locales, the real output
```

## cPanel shared hosting

The host has no Node: build on your machine or in CI, upload the result. Apache or LiteSpeed serves
the files; `deploy/htaccess` becomes `build/.htaccess` (404 page, HTTPS, caching, no directory listing).

1. **Give the docs their own document root.** cPanel → Domains → create `docs.example.com` with
   document root `/home/USER/docs.example.com` (outside `public_html`). Not `public_html/docs`: the
   `.htaccess` of an application in `public_html` may take over every path below it, and the docs would
   be unreachable or would hide one of its pages. Then let AutoSSL issue the certificate.
2. **Team-only docs:** cPanel → Directory Privacy → the document root → "Password protect", add a
   user. Then copy `docs/deploy/htaccess-internal.example` to `docs/deploy/htaccess-internal` and set
   the password file path it names. `release.sh` (internal build) appends it to the site's `.htaccess`.
   This step matters: every deploy replaces `.htaccess`, so protection set only in cPanel disappears
   at the next upload (unless you use `--host-protected`). Basic auth sends the password with every request: HTTPS only.
3. **Build and upload.**
   - With SSH (Terminal or key access):
     ```bash
     docs/scripts/release.sh --public --rsync USER@HOST:/home/USER/docs.example.com --dry-run   # then without it
     ```
     The folder becomes exactly the build, so deleted pages disappear. If cPanel put a file in the new
     folder, the script stops and names the command to look at it. For a non-standard
     SSH port, add a `Host` entry in `~/.ssh/config` and use its name.
   - Without SSH: `docs/scripts/release.sh --public` makes `<name>-public-<tag>.zip`. Upload that one
     file with File Manager or SFTP to the home folder (never file by file: a cut upload leaves empty
     files), then in cPanel Terminal, or extract with File Manager into a new folder and rename:
     ```bash
     cd ~ && rm -rf docs-new && mkdir docs-new && unzip -q <name>-public-<tag>.zip -d docs-new \
       && test -f docs-new/index.html && test -f docs-new/.htaccess \
       && rm -rf docs-prev && mv docs.example.com docs-prev && mv docs-new docs.example.com
     ```
     Swapping folders, not extracting over the old site, removes deleted pages and keeps one
     rollback (`docs-prev`). If the old folder held anything the build doesn't (`.well-known/`), move
     it across before deleting `docs-prev`.
4. **Verify:** a protected site asks for the password (in a private window), the home page, one deep page reloaded directly (`/guide/getting-started/`), `/ar/` and
   `/fr/` if built, a missing page (the 404 page), search, and that `/dev/` is a 404 on a public site.

## VPS with nginx

```bash
# once, on the server
sudo mkdir -p /var/www/<name>-docs/releases && sudo chown -R "$USER" /var/www/<name>-docs
sudo cp nginx.conf /etc/nginx/sites-available/<name>-docs     # from docs/deploy/, server_name edited
sudo ln -s /etc/nginx/sites-available/<name>-docs /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx && sudo certbot --nginx -d docs.example.com
```

Each release goes into its own folder and `current` points at it, so switching and rolling back are
one atomic link change:

```bash
tag=$(git describe --tags --always)
docs/scripts/release.sh --public --rsync deploy@HOST:/var/www/<name>-docs/releases/$tag
ssh deploy@HOST "ln -sfn /var/www/<name>-docs/releases/$tag /var/www/<name>-docs/current"
```

Rollback: point `current` at the previous release folder. Delete old releases, keeping about three.
Team-only docs: uncomment the `auth_basic` lines in the nginx file and create the password file
(`sudo htpasswd -c /etc/nginx/.htpasswd-docs <user>`, from `apache2-utils`) **before** the first upload, then use
`--internal --host-protected --netrc FILE`.

## GitHub Pages

`scaffold.py --github-pages` writes `.github/workflows/docs.yml`; otherwise copy
`docs/deploy/github-pages.yml` there. It builds on every pull request that touches `docs/` (a broken
link fails the check) and deploys on push to `main`.

1. Repository Settings → Pages → Source: **GitHub Actions**.
2. Set `url` and `baseUrl` from the table above. Custom domain: `static/CNAME`, a DNS `CNAME` record
   to `org.github.io`, then "Enforce HTTPS" in the Pages settings.
3. Commit `docs/package-lock.json`: the workflow uses `npm ci`.

To also run the drift check in CI, copy `<skill-dir>/scripts/check_docs.py` to `docs/scripts/` and add
a step after `npm ci`: `python3 scripts/check_docs.py .` (errors only; add `--strict` once the site
has no warnings left). The checkout already has the full history it needs.

## When something is wrong after a deploy

| Symptom | Cause |
| --- | --- |
| Page loads without styles, or blank; console shows 404s for `/assets/…` | `baseUrl` doesn't match the path the site is served under |
| Home page works, a reloaded deep page is a 404 | the files weren't all uploaded, or the server doesn't serve `index.html` for a folder (`DirectoryIndex`, nginx `try_files $uri $uri/`) |
| Every page redirects or adds a second slash | another `.htaccess` (a parent folder's, or the application's) rewrites the path: give the docs their own document root |
| `/ar/` shows English | that page has no Arabic translation yet (expected), or the build ran for one locale only (`--locale`) |
| Search finds nothing in one language | that locale was built without its index: run a full `npm run build`, not `start` |
| Old content after a deploy | browser cache of `.html`: the `.htaccess`/nginx rules send `no-cache` for HTML; check they were deployed |
| "Last updated" shows the build date for every page | the build had no git history (shallow clone): `fetch-depth: 0` |
