#!/usr/bin/env python3
"""Create the Docusaurus docs site inside a project, from this skill's template.

    python3 scaffold.py <project-root> --title "Shop" --url https://docs.example.com \
        [--tagline "..."] [--base-url /] [--locales en,fr,ar] [--dir docs] \
        [--repo-url https://github.com/org/repo] [--branch main] [--github-pages]

Copies assets/site to <project-root>/<dir> and fills in the placeholders. It never overwrites:
if <dir> already holds files, it stops and lists them. Run `npm install` in <dir> afterwards.
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import urlparse

SKILL_DIR = Path(__file__).resolve().parent.parent
TEMPLATE = SKILL_DIR / "assets" / "site"
KNOWN_LOCALES = {"en", "fr", "ar"}
TEXT_SUFFIXES = {".ts", ".tsx", ".md", ".mdx", ".json", ".css", ".sh", ".conf", ".yml", ""}


def fail(message: str) -> None:
    print(f"error: {message}", file=sys.stderr)
    sys.exit(1)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("project_root", type=Path)
    p.add_argument("--title", required=True, help="site title, usually the product name")
    p.add_argument("--tagline", default="Documentation")
    p.add_argument("--url", required=True, help="scheme and host only, e.g. https://docs.example.com")
    p.add_argument("--base-url", default="/", help="path the site is served under: / or /repo/")
    p.add_argument("--locales", default="en", help="comma list, English first: en,fr,ar")
    p.add_argument("--dir", default="docs", help="folder for the site inside the project")
    p.add_argument("--repo-url", default="", help="https://github.com/org/repo, for 'Edit this page' on dev docs")
    p.add_argument("--branch", default="main", help="the default branch: edit links and the Pages workflow use it")
    p.add_argument("--github-pages", action="store_true", help="add .github/workflows/docs.yml")
    return p.parse_args()


def validate(a: argparse.Namespace) -> list[str]:
    parsed = urlparse(a.url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        fail(f"--url must look like https://docs.example.com, got {a.url!r}")
    if parsed.path not in {"", "/"}:
        fail(f"--url takes no path ({parsed.path!r}); put it in --base-url")
    if not (a.base_url.startswith("/") and a.base_url.endswith("/")):
        fail(f"--base-url must start and end with '/', got {a.base_url!r}")
    locales = [x.strip() for x in a.locales.split(",") if x.strip()]
    if not locales or locales[0] != "en":
        fail("--locales must start with en (the language the docs are written in)")
    unknown = set(locales) - KNOWN_LOCALES
    if unknown:
        print(f"note: no label or direction preset for {sorted(unknown)}; add one to LOCALE_CONFIGS in docusaurus.config.ts")
    if "/" in a.dir or a.dir in {"", ".", ".."}:
        fail("--dir must be a single folder name such as docs")
    return locales


def main() -> None:
    a = parse_args()
    locales = validate(a)
    root = a.project_root.resolve()
    if not root.is_dir():
        fail(f"{root} is not a directory")
    site = root / a.dir
    if site.exists() and any(site.iterdir()):
        listing = "\n  ".join(sorted(p.name for p in site.iterdir())[:20])
        fail(
            f"{site} already exists and is not empty:\n  {listing}\n"
            "Nothing was changed. Either move its Markdown into the new site later (dev/ for developer\n"
            "notes), or choose another folder with --dir website."
        )

    workflow = root / ".github" / "workflows" / "docs.yml"
    if a.github_pages and workflow.exists():
        fail(f"{workflow} already exists; nothing was changed")

    slug = re.sub(r"[^a-z0-9]+", "-", root.name.lower()).strip("-") or "project"
    repo = a.repo_url.rstrip("/")
    values = {
        "__TITLE__": a.title,
        "__TAGLINE__": a.tagline,
        "__URL__": a.url.rstrip("/"),
        "__BASE_URL__": a.base_url,
        "__DEV_EDIT_URL__": f"{repo}/edit/{a.branch}/{a.dir}/" if repo else "",
        "__LOCALES__": json.dumps(locales).replace('"', "'"),
        "__SLUG__": slug,
        "__BRANCH__": a.branch,
    }

    shutil.copytree(TEMPLATE, site, dirs_exist_ok=True, ignore=shutil.ignore_patterns("node_modules", "build", ".docusaurus"))
    for path in site.rglob("*"):
        if path.is_file() and path.suffix in TEXT_SUFFIXES and path.name != ".gitkeep":
            text = path.read_text(encoding="utf-8")
            new = text
            for key, value in values.items():
                # Values inside TS string literals must not break the quotes.
                safe = value.replace("\\", "\\\\").replace("'", "\\'") if path.suffix == ".ts" and key != "__LOCALES__" else value
                new = new.replace(key, safe)
            if new != text:
                path.write_text(new, encoding="utf-8")

    if a.github_pages:
        workflow.parent.mkdir(parents=True, exist_ok=True)
        text = (TEMPLATE / "deploy" / "github-pages.yml").read_text(encoding="utf-8")
        text = text.replace("__BRANCH__", a.branch)
        if a.dir != "docs":
            text = text.replace("docs/", f"{a.dir}/").replace("working-directory: docs", f"working-directory: {a.dir}")
        workflow.write_text(text, encoding="utf-8")

    left = [str(p.relative_to(root)) for p in site.rglob("*") if p.is_file() and "__" in p.read_text(errors="ignore") and re.search(r"__[A-Z_]+__", p.read_text(errors="ignore"))]
    print(f"created {site.relative_to(root)}/ ({', '.join(locales)}; dev edit links: {'on' if repo else 'off'})")
    if a.github_pages:
        print(f"created {workflow.relative_to(root)} (then Settings -> Pages -> Source: GitHub Actions)")
    if left:
        print("placeholders left in: " + ", ".join(left))
    print(f"next: cd {a.dir} && npm install && npm start")


if __name__ == "__main__":
    main()
