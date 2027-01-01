#!/usr/bin/env python3
"""Find documentation that no longer matches the code. Read-only. Python standard library and git only.

    python3 check_docs.py [path ...]                 every page (default: docs/)
    python3 check_docs.py [path ...] --since origin/main
                                                     only pages whose sources this branch changed,
                                                     plus changed code no page claims
    python3 check_docs.py [path ...] --links         only the links
    python3 check_docs.py [path ...] --strict        exit 1 on warnings too (for CI)

A path is a folder of Markdown, or one Markdown file such as README.md. A folder with a .vitepress/config file is a
VitePress guide: its menu and its translations (fr/, ar/ ...) are checked too.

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
  broken-link       a link or image, or a line of a guide's menu, that leads to no file. Web addresses and the
                    #heading part of a link are not checked
  orphan            a translation whose English page is gone
Warnings (exit 0 unless --strict):
  stale             a source changed after the page was last edited
  outdated          the English page changed after its translation
  broken-path       an inline `path/like/this.py` that is not in the repository (a plan or a history page may mean it)
  no-sources        a page that does not list its sources
  not-in-menu       a page of a guide that its menu does not show
Info:
  untranslated      English pages with no translation, per locale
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
from urllib.parse import unquote

DOC_SUFFIXES = {".md", ".mdx"}
LANGUAGE = re.compile(r"^[a-z]{2}(-[A-Za-z]{2,4})?$")
# [text](target "title"), ![alt](<target>), and [name]: target at the start of a line
LINK = re.compile(r"\]\(\s*(?:<([^>\n]+)>|([^\s()]*(?:\([^\s()]*\)[^\s()]*)*))[^)\n]*\)|^ {0,3}\[[^\]^\n][^\]\n]*\]:\s*<?([^\s>]+)", re.M)
MENU_LINK = re.compile(r"\blink:\s*(['\"`])(/[^'\"`]*)\1")
CODE_SPAN = re.compile(r"(?<!`)`([^`\n]+)`(?!`)")
PATHLIKE = re.compile(r"^[\w.@-]+(/[\w.@*-]+)+/?$")
# The line that opens a code block, also in a list or a quote
FENCE = re.compile(r"((?:[ \t>]|(?:[-*+]|\d{1,9}[.)])[ \t])*)(`{3,}(?=[^`]*$)|~{3,})")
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


def without_code(text: str) -> str:
    """The text without its code blocks. One that is never closed stays, so that nothing after it goes unchecked."""
    kept: list[str] = []
    block: list[str] = []
    marks, indent = "", 0
    for line in text.split("\n"):
        if block:
            block.append(line)
            end = line.expandtabs(4).strip(" >")
            before = line.expandtabs(4).partition(end)[0] if end else ""
            # Deeper than this, in another quote or with fewer marks, it is a line of the example
            if (len(end) >= len(marks) and not end.strip(marks[0])
                    and len(before) <= indent + 3 and before.count(">") == block[0].split(marks)[0].count(">")):
                block = []
                kept.append("")
        elif fence := FENCE.match(line):
            block, marks, indent = [line], fence[2], len(fence[1].expandtabs(4))
        else:
            kept.append(line)
    return "\n".join(kept + block)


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
        m = SOURCES_COMMENT.search(CODE_SPAN.sub("", without_code(body)))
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

    def git(self, *args: str, given: str | None = None) -> str:
        """What git prints. `given` goes to its standard input."""
        out = subprocess.run(["git", "-C", str(self.root), *args], input=given, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if out.returncode != 0:
            stop(f"git {' '.join(args)[:200]} failed: {out.stderr.strip()}")
        return out.stdout

    def names(self, *args: str, given: str | None = None) -> list[str]:
        """Run a git command that prints paths; -z keeps accents and Arabic in file names intact."""
        out = self.git(args[0], "-z", *args[1:], given=given)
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
            # Not as arguments: Windows allows about 32,000 characters, and a page can have more sources or edits than that
            lines = ["HEAD", *(f"^{edit}" for edit in edits), "--", *(f":(literal){s}" for s in sources)]
            found |= set(self.names("log", "--format=", "--name-only", "--no-renames", "--stdin", given="\n".join(lines) + "\n"))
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
    for span in sorted(set(CODE_SPAN.findall(without_code(page.body)))):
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


def guides_under(folder: Path) -> list[Path]:
    """The VitePress guides in a folder, the folder itself included."""
    return sorted(p.parent for p in folder.rglob(".vitepress")
                  if p.is_dir() and any(p.glob("config*")) and not set(p.relative_to(folder).parts) & SKIPPED_DIRS)


def menu_and_config(guide: Path) -> str:
    files = [p for p in (guide / ".vitepress").glob("config*") if p.is_file()] + list((guide / ".vitepress" / "config").glob("*"))
    text = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in sorted(files) if p.is_file())
    return re.sub(r"^\s*//.*$", "", text, flags=re.M)


def language_of(page: Path, guide: Path, config: str) -> str | None:
    """`fr` for fr/orders.md, when the guide's config has an `fr:` entry. A folder such as db/ is not a language."""
    first = page.relative_to(guide).parts[0]
    known = LANGUAGE.match(first) and re.search(rf"(?<![\w-])['\"]?{re.escape(first)}['\"]?\s*:\s*\{{", config)
    return first if known else None


def leads_somewhere(target: str, start: Path, guide: Path | None) -> bool:
    file = start / target.lstrip("/")
    if file.is_file() or (file.is_dir() and guide is None):
        return True
    if guide is None:
        return False
    if target.endswith("/") or target == "" or file.is_dir():
        return (file / "index.md").is_file()
    if file.with_name(file.name + ".md").is_file() or (file.suffix == ".html" and file.with_suffix(".md").is_file()):
        return True
    return target.startswith("/") and (guide / "public" / target.lstrip("/")).is_file()


def check_links(path: Path, repo: Repo, guide: Path | None, rel: str, report: Report) -> None:
    text = CODE_SPAN.sub("", re.sub(r"<!--.*?-->", "", without_code(path.read_text(encoding="utf-8", errors="replace")), flags=re.S))
    for found in LINK.finditer(text):
        link = next((g for g in found.groups() if g), "")
        target = unquote(re.split(r"[#?]", link)[0])
        if not target or re.match(r"^([a-z][a-z0-9+.-]*:|//)", link, re.I) or "{" in link:
            continue  # a heading on this page, a web address, a template
        start = (guide or repo.root) if target.startswith("/") else path.parent
        if not Path(os.path.normpath(start / target.lstrip("/"))).is_relative_to(repo.root):
            continue  # ../../issues/12: a page of the code host
        if not leads_somewhere(target, start, guide):
            report.errors.append(f"broken-link    {rel}: {link}")


def check_menu(guide: Path, pages: list[Path], rel, report: Report) -> None:
    config = menu_and_config(guide)
    links = {m.group(2) for m in MENU_LINK.finditer(config)}
    if not links:
        return  # a menu that is generated, or none
    shown = set()
    for link in sorted(links):
        target = re.split(r"[#?]", link)[0]
        if leads_somewhere(target, guide, guide):
            shown.add(re.sub(r"(\.html|\.md)$", "", target.strip("/")) or "index")
        else:
            report.errors.append(f"broken-link    {rel(guide)}: the menu's {link}")
    for page in pages:
        name = page.relative_to(guide).with_suffix("").as_posix()
        if name not in shown and name.removesuffix("/index") not in shown:
            report.warnings.append(f"not-in-menu    {rel(page)}: add it to `sidebar` in the guide's .vitepress config")


def pages_under(folder: Path) -> list[Path]:
    return sorted(p for p in folder.rglob("*") if p.suffix in DOC_SUFFIXES and p.is_file()
                  and not set(p.relative_to(folder).parts) & SKIPPED_DIRS)


def listed(names: list[str], limit: int = 8) -> str:
    return ", ".join(names[:limit]) + (f" (+{len(names) - limit} more)" if len(names) > limit else "")


def guides_around(page: Path, top: Path) -> list[Path]:
    return [p for p in page.parents if p.is_relative_to(top) and (p / ".vitepress").is_dir()]


def finish(report: Report, summary: str, strict: bool) -> None:
    for label, lines in (("ERROR ", report.errors), ("WARN  ", report.warnings), ("INFO  ", report.info)):
        for line in lines:
            print(f"{label} {line}")
    print(f"{summary}: {len(report.errors)} error(s), {len(report.warnings)} warning(s)")
    sys.exit(1 if report.errors or (strict and report.warnings) else 0)


def main() -> None:
    for stream in (sys.stdout, sys.stderr):  # Python on Windows can't print every file name otherwise
        stream.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*", type=Path, help="folder or Markdown file (default: docs)")
    ap.add_argument("--since", help="git ref to compare with, e.g. origin/main")
    ap.add_argument("--links", action="store_true", help="only check the links")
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
    guides: list[Path] = []
    for target in targets:
        if target.is_file():
            pages.append(target)
        else:
            pages += pages_under(target)
            guides += guides_under(target)
    pages, guides = list(dict.fromkeys(pages)), list(dict.fromkeys(guides))
    if not pages:
        stop(f"no Markdown pages found in {', '.join(rel(t) or '.' for t in targets)}")

    doc_folders = [rel(t) + "/" for t in targets if t.is_dir() and t != repo.root]
    page_names = {rel(p) for p in pages}
    code = [f for f in repo.files if f not in page_names]
    report = Report()

    for path in pages:
        guide = next(iter(guides_around(path, repo.root)), None)
        check_links(path, repo, guide, rel(path), report)
    for guide in guides:
        check_menu(guide, [p for p in pages if p.is_relative_to(guide)], rel, report)
    if a.links:
        finish(report, f"{len(pages)} page(s)", a.strict)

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

    locales: set[str] = set()
    for guide in guides:
        config = menu_and_config(guide)
        english_pages = [p for p in pages if p.is_relative_to(guide) and language_of(p, guide, config) is None]
        for locale in sorted({code for p in pages if p.is_relative_to(guide) and (code := language_of(p, guide, config))}):
            locales.add(locale)
            translated = [p for p in pages if p.is_relative_to(guide / locale)]
            drafts = [p.relative_to(guide).as_posix() for p in translated if not parse_page(p).reviewed]
            for path in translated:
                english = guide / path.relative_to(guide / locale)
                if not english.exists():
                    report.errors.append(f"orphan         {rel(path)}: no English page {rel(english)}")
                elif repo.unseen(rel(path), [rel(english)]):
                    report.warnings.append(f"outdated       {rel(path)}: {rel(english)} changed after it")
            if drafts:
                report.info.append(f"unreviewed     {locale}: {len(drafts)} draft translation(s): {listed(drafts)}")
            missing = [p.relative_to(guide).as_posix() for p in english_pages if not (guide / locale / p.relative_to(guide)).exists()]
            if missing:
                report.info.append(f"untranslated   {locale}: {len(missing)} page(s) of {rel(guide)}: {listed(missing)}")

    if changed is not None:
        undocumented = sorted(f for f in code if f in changed and f not in claimed
                              and Path(f).suffix not in DOC_SUFFIXES and not f.startswith(tuple(doc_folders)))
        if undocumented:
            report.info.append(f"undocumented   changed code no page lists: {listed(undocumented, 10)}")

    finish(report, f"{len(pages)} page(s), {len(locales)} translated locale(s)", a.strict)


if __name__ == "__main__":
    main()
