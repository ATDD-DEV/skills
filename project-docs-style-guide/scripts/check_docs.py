#!/usr/bin/env python3
"""Find documentation that no longer matches the code. Read-only. Python standard library and git only.

    python3 check_docs.py [path ...]                 every page (default: docs/)
    python3 check_docs.py [path ...] --since origin/main
                                                     only pages whose sources this branch changed,
                                                     plus changed code no page claims
    python3 check_docs.py [path ...] --strict        exit 1 on warnings too (for CI)

A path is a Docusaurus site, a folder of Markdown, or one Markdown file such as README.md.

Each page lists the code it describes, as paths from the repository root (globs allowed), in front matter
or in an HTML comment. An empty list says the page describes no code:

    ---                                              <!-- sources: apps/orders/services.py, Makefile -->
    sources:
      - apps/orders/services.py
      - apps/orders/templates/orders/*.html
    ---

A page is stale when a source has a change that the page's last edit had not seen: the comparison follows the
git history, not dates. If the page is still right, change its `checked:` line and commit; that counts as an edit.
A squash merge puts code and page in one commit and hides the difference, so run this before merging.

Errors (exit 1):
  missing-source    a listed source matches no file: the code moved or was deleted
  orphan            a translation whose English page is gone
Warnings (exit 0 unless --strict):
  stale             a source changed after the page was last edited
  outdated          the English page changed after its translation
  broken-path       an inline `path/like/this.py` that is not in the repository (a plan or a history page may mean it)
  no-sources        a page that does not list its sources
Info:
  untranslated      English guide pages with no translation, per locale
  unreviewed        translations marked `reviewed: false`
  undocumented      (--since) changed code files that no page lists as a source
Exit 2: the check could not run (no pages found, shallow clone, not a git repository).
"""
from __future__ import annotations

import argparse
import fnmatch
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

DOC_SUFFIXES = {".md", ".mdx"}
# Docusaurus docs folder -> its folder name under i18n/<locale>/
INSTANCES = {
    "guide": "docusaurus-plugin-content-docs",
    "docs": "docusaurus-plugin-content-docs",
    "dev": "docusaurus-plugin-content-docs-dev",
}
CODE_SPAN = re.compile(r"(?<!`)`([^`\n]+)`(?!`)")
PATHLIKE = re.compile(r"^[\w.@-]+(/[\w.@*-]+)+/?$")
FENCE = re.compile(r"^(```|~~~).*?^\1", re.S | re.M)
SOURCES_COMMENT = re.compile(r"<!--\s*sources:(.*?)-->", re.S)
SKIPPED_DIRS = {"node_modules", ".git", "build", ".docusaurus", "__pycache__", ".dart_tool", "venv", ".venv"}


def stop(message: str) -> None:
    print(f"error: {message}", file=sys.stderr)
    sys.exit(2)


@dataclass
class Page:
    sources: list[str] | None  # None = not listed
    body: str
    reviewed: bool = True  # `reviewed: false` marks a draft translation


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    info: list[str] = field(default_factory=list)


def split_list(text: str) -> list[str]:
    return [s.strip().strip("'\"") for s in re.split(r"[,\n]", text.strip().strip("[]")) if s.strip().strip("'\"")]


def parse_page(path: Path) -> Page:
    text = path.read_text(encoding="utf-8", errors="replace")
    sources: list[str] | None = None
    reviewed = True
    body = text
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            front, body = text[3:end], text[end + 4 :]
            lines = front.splitlines()
            reviewed = not any(re.match(r"^reviewed:\s*false\s*$", line) for line in lines)
            for i, line in enumerate(lines):
                m = re.match(r"^sources:\s*(.*)$", line)
                if not m:
                    continue
                if m.group(1).strip():
                    sources = split_list(m.group(1))
                else:
                    sources = []
                    for item in lines[i + 1 :]:
                        im = re.match(r"^\s*-\s+(.+)$", item)
                        if not im:
                            break
                        sources.append(im.group(1).strip().strip("'\""))
                break
    if sources is None:
        m = SOURCES_COMMENT.search(CODE_SPAN.sub("", FENCE.sub("", body)))
        if m:
            sources = split_list(m.group(1))
    return Page(sources, body, reviewed)


class Repo:
    def __init__(self, start: Path) -> None:
        self.root = start
        self.root = Path(self.git("rev-parse", "--show-toplevel").strip()).resolve()
        if self.git("rev-parse", "--is-shallow-repository").strip() == "true":
            stop("this is a shallow clone, so git cannot say what changed after what. Fetch the full history: "
                 "`git fetch --unshallow`; in CI, `fetch-depth: 0` (GitHub), `GIT_DEPTH: 0` (GitLab), "
                 "`clone: depth: full` (Bitbucket)")
        self.head = subprocess.run(["git", "-C", str(self.root), "rev-parse", "-q", "--verify", "HEAD"],
                                   capture_output=True, text=True).stdout.strip()
        self.files = [f for f in self.names("ls-files", "--cached", "--others", "--exclude-standard")
                      if not set(f.split("/")) & SKIPPED_DIRS and (self.root / f).exists()]
        self.dirty = self.read_dirty()

    def git(self, *args: str) -> str:
        out = subprocess.run(["git", "-C", str(self.root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if out.returncode != 0:
            stop(f"git {' '.join(args)[:200]} failed: {out.stderr.strip()}")
        return out.stdout

    def names(self, *args: str) -> list[str]:
        """Run a git command that prints paths; -z keeps accents and Arabic in file names intact."""
        out = self.git(args[0], "-z", *args[1:])
        return list(dict.fromkeys(n.lstrip("\n") for n in out.split("\0") if n.strip()))

    def read_dirty(self) -> set[str]:
        dirty: set[str] = set()
        entries = iter(self.git("status", "--porcelain", "-z", "--untracked-files=all").split("\0"))
        for entry in entries:
            if not entry:
                continue
            dirty.add(entry[3:])
            if entry[0] in "RC":
                dirty.add(next(entries, ""))  # the old name
        return dirty

    def mtime(self, rel: str) -> float:
        try:
            return os.stat(self.root / rel).st_mtime
        except OSError:
            return 0.0

    def unseen(self, page: str, sources: list[str]) -> list[str]:
        """The sources with a change that the last edit of `page` had not seen."""
        if not sources:
            return []
        if page in self.dirty:  # being edited now: it has seen every commit, but maybe not a later edit
            limit = self.mtime(page) + 2
            return sorted(s for s in sources if s in self.dirty and self.mtime(s) > limit)
        found = {s for s in sources if s in self.dirty}
        if self.head:
            edits = self.git("log", "--format=%H", "--", f":(literal){page}").split()
            literal = [f":(literal){s}" for s in sources]
            found |= set(self.names("log", "--format=", "--name-only", "--no-renames", "HEAD", "--not", *edits, "--", *literal))
        return sorted(found & set(sources))


def expand(repo: Repo, pattern: str, files: list[str]) -> list[str]:
    pattern = pattern.strip("/")
    if any(c in pattern for c in "*?["):
        return [f for f in files if fnmatch.fnmatch(f, pattern)]
    if (repo.root / pattern).is_dir():
        return [f for f in files if f.startswith(pattern + "/")]
    return [pattern] if pattern in files else []


def check_paths(page: Page, repo: Repo, rel: str, report: Report) -> None:
    top_dirs = {f.split("/")[0] for f in repo.files if "/" in f and not f.startswith(".")}
    suffixes = {Path(f).suffix for f in repo.files}
    for span in sorted(set(CODE_SPAN.findall(FENCE.sub("", page.body)))):
        span = span.strip().split(":")[0]  # path:line
        if not PATHLIKE.match(span) or "*" in span:
            continue
        parts = span.rstrip("/").split("/")
        if parts[0] not in top_dirs or set(parts) & SKIPPED_DIRS:
            continue  # a server path, URL route, example or generated folder
        if not span.endswith("/") and Path(span).suffix not in suffixes:
            continue  # a tag such as `portal/1.0.0`, or a function such as `apps/orders.refund`
        if not (repo.root / span.rstrip("/")).exists():
            report.warnings.append(f"broken-path    {rel}: `{span}` does not exist")


def is_docusaurus(folder: Path) -> bool:
    return any((folder / f"docusaurus.config.{ext}").exists() for ext in ("ts", "js", "mjs", "cjs", "mts"))


def pages_under(folder: Path) -> list[Path]:
    return sorted(p for p in folder.rglob("*") if p.suffix in DOC_SUFFIXES and p.is_file()
                  and not set(p.relative_to(folder).parts) & SKIPPED_DIRS)


def listed(names: list[str], limit: int = 8) -> str:
    return ", ".join(names[:limit]) + (f" (+{len(names) - limit} more)" if len(names) > limit else "")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*", type=Path, help="site, folder or Markdown file (default: docs)")
    ap.add_argument("--since", help="git ref to compare with, e.g. origin/main")
    ap.add_argument("--strict", action="store_true", help="exit 1 on warnings too")
    a = ap.parse_args()

    targets = [p.resolve() for p in (a.paths or [Path("docs")])]
    for target in targets:
        if not target.exists():
            stop(f"{target} does not exist; pass the docs folder, or a file such as README.md")
    repo = Repo(targets[0] if targets[0].is_dir() else targets[0].parent)
    for target in targets:
        if not target.is_relative_to(repo.root):
            stop(f"{target} is outside the repository {repo.root}")

    def rel(p: Path) -> str:
        return p.relative_to(repo.root).as_posix()

    pages: list[Path] = []
    sites: list[Path] = []
    for target in targets:
        if target.is_file():
            pages.append(target)
        elif is_docusaurus(target):
            folders = [target / name for name in INSTANCES if (target / name).is_dir()]
            pages += [p for f in folders for p in pages_under(f)]
            sites.append(target)
        else:
            pages += pages_under(target)
    pages = list(dict.fromkeys(pages))
    if not pages:
        stop(f"no Markdown pages found in {', '.join(rel(t) or '.' for t in targets)}. In a Docusaurus site they are "
             f"expected in {', '.join(INSTANCES)}; pass another folder by name")

    doc_folders = [rel(t) + "/" for t in targets if t.is_dir() and t != repo.root]
    page_names = {rel(p) for p in pages}
    code = [f for f in repo.files if f not in page_names]
    report = Report()

    changed: set[str] | None = None
    if a.since:
        base = repo.git("merge-base", a.since, "HEAD").strip()
        changed = set(repo.names("diff", "--name-only", "--no-renames", base)) | repo.dirty

    claimed: set[str] = set()
    for path in pages:
        name = rel(path)
        page = parse_page(path)
        check_paths(page, repo, name, report)
        if page.sources is None:
            report.warnings.append(f"no-sources     {name}: list the files it describes, or an empty list")
            continue
        matched: list[str] = []
        for pattern in page.sources:
            hits = expand(repo, pattern, code)
            if not hits:
                report.errors.append(f"missing-source {name}: `{pattern}` matches no file")
            matched += hits
        claimed.update(matched)
        behind = repo.unseen(name, sorted(set(matched)))
        if changed is not None:
            behind = [s for s in behind if s in changed]
        if behind:
            report.warnings.append(f"stale          {name}: not checked since a change to {listed(behind, 5)}")

    locales: list[str] = []
    for site in sites:
        i18n = site / "i18n"
        found = sorted(p.name for p in i18n.iterdir() if p.is_dir()) if i18n.is_dir() else []
        locales += found
        for locale in found:
            for folder, plugin in INSTANCES.items():
                english_root, root = site / folder, i18n / locale / plugin / "current"
                if not english_root.is_dir():
                    continue
                translated = pages_under(root) if root.is_dir() else []
                drafts = []
                for path in translated:
                    name, sub = rel(path), path.relative_to(root).as_posix()
                    page = parse_page(path)
                    check_paths(page, repo, name, report)
                    if not page.reviewed:
                        drafts.append(f"{folder}/{sub}")
                    english = english_root / sub
                    if not english.exists():
                        report.errors.append(f"orphan         {name}: no English page {folder}/{sub}")
                    elif repo.unseen(name, [rel(english)]):
                        report.warnings.append(f"outdated       {name}: {folder}/{sub} changed after it")
                if drafts:
                    report.info.append(f"unreviewed     {locale}: {len(drafts)} draft translation(s): {listed(drafts)}")
                if folder != "dev":
                    have = {p.relative_to(root).as_posix() for p in translated}
                    missing = [p.relative_to(english_root).as_posix() for p in pages_under(english_root)
                               if p.relative_to(english_root).as_posix() not in have]
                    if missing:
                        report.info.append(f"untranslated   {locale}: {len(missing)} guide page(s): {listed(missing)}")

    if changed is not None:
        undocumented = sorted(f for f in code if f in changed and f not in claimed
                              and Path(f).suffix not in DOC_SUFFIXES and not f.startswith(tuple(doc_folders)))
        if undocumented:
            report.info.append(f"undocumented   changed code no page lists: {listed(undocumented, 10)}")

    for label, lines in (("ERROR ", report.errors), ("WARN  ", report.warnings), ("INFO  ", report.info)):
        for line in lines:
            print(f"{label} {line}")
    print(f"{len(pages)} page(s), {len(set(locales))} translated locale(s): "
          f"{len(report.errors)} error(s), {len(report.warnings)} warning(s)")
    sys.exit(1 if report.errors or (a.strict and report.warnings) else 0)


if __name__ == "__main__":
    main()
