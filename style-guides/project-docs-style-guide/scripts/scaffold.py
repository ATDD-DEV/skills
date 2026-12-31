#!/usr/bin/env python3
"""Add the guides to a project, from this skill's template: one VitePress setup that builds separate sites.

    python3 scaffold.py <project-root> --title "Shop" --url https://docs.example.com \
        [--guides user,developer] [--locales en,fr,ar] [--dir docs] [--base-url /] \
        [--dev-url https://team.example.com] [--repo-url https://github.com/org/repo] [--branch main] [--github-pages]

--url, --base-url and --locales are the user guide's. Copies assets/site to <project-root>/<dir> and fills in the
placeholders. The folder may already hold other files: they stay where they are. If one of them has a name the template
needs, the script lists it and changes nothing. It installs nothing: `make start` in <dir> does. Standard library only.
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import urlparse

TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "site"
GUIDES = ("user", "developer")
LEFT_OUT = shutil.ignore_patterns("node_modules", "build", "cache", "package-lock.json")
# language -> the guide's name, its description, and the first page's text
TRANSLATED = {
    "fr": ("Guide utilisateur", "Comment utiliser {title}, une tâche par page", "Ce guide explique comment utiliser {title}, une tâche par page."),
    "ar": ("دليل المستخدم", "كيفية استخدام {title}، مهمة واحدة في كل صفحة", "يشرح هذا الدليل كيفية استخدام {title}، مهمة واحدة في كل صفحة."),
}


def fail(message: str) -> None:
    print(f"error: {message}", file=sys.stderr)
    sys.exit(1)


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("project_root", type=Path)
    p.add_argument("--title", required=True, help="the product's name")
    p.add_argument("--url", default="", help="the user guide's address, scheme and host only: https://docs.example.com")
    p.add_argument("--base-url", default="/", help="path the user guide is served under: / or /repo/")
    p.add_argument("--dev-url", default="", help="the developer guide's address, if it gets one")
    p.add_argument("--guides", default="user,developer", help="user,developer or only one of them")
    p.add_argument("--locales", default="en", help="the user guide's languages, English first: en,fr,ar")
    p.add_argument("--dir", default="docs", help="folder inside the project")
    p.add_argument("--repo-url", default="", help="https://github.com/org/repo, for 'Edit this page' in the developer guide")
    p.add_argument("--branch", default="main", help="the default branch: edit links and the Pages workflow use it")
    p.add_argument("--github-pages", action="store_true", help="add .github/workflows/docs.yml, which publishes the user guide")
    return p.parse_args()


def validate(a: argparse.Namespace) -> tuple[list[str], list[str]]:
    guides = [x.strip() for x in a.guides.split(",") if x.strip()]
    if not guides or set(guides) - set(GUIDES):
        fail(f"--guides takes {' and '.join(GUIDES)}, or one of them, got {a.guides!r}")
    if "user" in guides and not a.url:
        fail("the user guide needs its address: --url https://docs.example.com")
    if a.github_pages and "user" not in guides:
        fail("--github-pages publishes the user guide, and --guides leaves it out")
    for option, url in (("--url", a.url), ("--dev-url", a.dev_url)):
        parsed = urlparse(url)
        if url and (parsed.scheme not in {"http", "https"} or not parsed.netloc):
            fail(f"{option} must look like https://docs.example.com, got {url!r}")
        if parsed.path not in {"", "/"}:
            fail(f"{option} takes no path ({parsed.path!r}); " + ("put it in --base-url" if option == "--url" else "set `base` in its config"))
    if not re.fullmatch(r"/([A-Za-z0-9._-]+/)*", a.base_url):
        fail(f"--base-url must start and end with '/', got {a.base_url!r}")
    locales = [x.strip() for x in a.locales.split(",") if x.strip()]
    if not locales or locales[0] != "en":
        fail("--locales must start with en (the language the docs are written in)")
    unknown = sorted(set(locales) - {"en", *TRANSLATED})
    if unknown:
        fail(f"no preset for {', '.join(unknown)}. Leave it out here, then add it to LANGUAGES in guide.config.ts and to `translations`")
    if "/" in a.dir or a.dir in {"", ".", ".."}:
        fail("--dir must be a single folder name such as docs")
    return guides, locales


def translations(title: str, locales: list[str]) -> str:
    """The `translations` entries of the user guide's config."""
    rows = []
    for code in locales[1:]:
        name, description, _ = TRANSLATED[code]
        text = quoted(description.format(title=title))
        rows.append(f"    {code}: {{name: '{name}', description: '{text}', sidebar: [{{text: '{name}', link: '/{code}/'}}]}},\n")
    return "{\n" + "".join(rows) + "  }" if rows else "{}"


def quoted(value: str) -> str:
    """For use inside a '...' string in a .ts file."""
    return value.replace("\\", "\\\\").replace("'", "\\'")


def main() -> None:
    for stream in (sys.stdout, sys.stderr):  # Python on Windows can't print every file name otherwise
        stream.reconfigure(encoding="utf-8")
    a = parse_args()
    guides, locales = validate(a)
    root = a.project_root.resolve()
    if not root.is_dir():
        fail(f"{root} is not a directory")
    site = root / a.dir
    repo = a.repo_url.rstrip("/")
    values = {
        "{__TRANSLATIONS__}": translations(a.title, locales),
        "__TITLE__": a.title,
        "__URL__": a.url.rstrip("/"),
        "__DEV_URL__": a.dev_url.rstrip("/"),
        "__BASE_URL__": a.base_url,
        "__DEV_EDIT_URL__": f"{repo}/edit/{a.branch}/{a.dir}/developer_guide/:path" if repo else "",
        "__SLUG__": re.sub(r"[^a-z0-9]+", "-", root.name.lower()).strip("-") or "project",
        "__BRANCH__": a.branch,
    }

    files: dict[Path, str] = {}
    skipped = {f"{g}_guide" for g in GUIDES if g not in guides}
    for source in sorted(TEMPLATE.rglob("*")):
        name = source.relative_to(TEMPLATE)
        if not source.is_file() or name.parts[0] in skipped or any(LEFT_OUT(str(TEMPLATE), [part]) for part in name.parts):
            continue
        text = source.read_text(encoding="utf-8")
        for key, value in values.items():
            text = text.replace(key, quoted(value) if source.suffix == ".ts" and not key.startswith("{") else value)
        if a.dir != "docs" and name.name == "github-pages.yml":
            text = text.replace("docs/", f"{a.dir}/").replace("working-directory: docs", f"working-directory: {a.dir}")
        files[site / name] = text
    if "user" in guides:
        for code in locales[1:]:
            name, _, welcome = TRANSLATED[code]
            files[site / "user_guide" / code / "index.md"] = (
                f"---\ntitle: {name}\nsources: []\nreviewed: false\n---\n\n# {name}\n\n{welcome.format(title=a.title)}\n")
    if a.github_pages:
        files[root / ".github" / "workflows" / "docs.yml"] = files[site / "deploy" / "github-pages.yml"]

    # Everything is checked before the first file is written.
    taken = sorted(str(p.relative_to(root)) for p in files if p.exists() or p.is_symlink())
    taken += sorted({str(p.relative_to(root)) for f in files for p in f.parents if p.is_relative_to(root) and p.exists() and not p.is_dir()})
    if taken:
        fail("these files already exist:\n  " + "\n  ".join(taken) + "\nNothing was changed. Rename them, or choose another folder with --dir.")
    others = sorted(p.name for p in site.iterdir()) if site.is_dir() else []

    for path, text in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    script = site / "scripts" / "release.sh"
    script.chmod(script.stat().st_mode | 0o111)

    print(f"created in {a.dir}/: " + ", ".join(f"{g}_guide" for g in guides) + (f" (user guide in {', '.join(locales)})" if "user" in guides else ""))
    if others:
        print(f"already there, left as it was: {', '.join(others)}")
    if a.github_pages:
        print("created .github/workflows/docs.yml (then Settings -> Pages -> Source: GitHub Actions)")
    if any(root.glob("Dockerfile*")) or any(root.glob("*compose*.y*ml")):
        print(f"this project builds a Docker image: keep the guides out of it, with {a.dir}/node_modules/, {a.dir}/build/ and the guides in .dockerignore")
    print(f"next: cd {a.dir} && make start     (the first time, it installs about 105 MB of packages)")


if __name__ == "__main__":
    main()
