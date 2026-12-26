"""Tests for check_docs.py. Run: python3 -m unittest discover -s project-docs-style-guide/tests"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

CHECK = Path(__file__).resolve().parent.parent / "scripts" / "check_docs.py"
ENV = {**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")}, "GIT_CONFIG_GLOBAL": os.devnull,
       "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t",
       "GIT_COMMITTER_EMAIL": "t@example.com", "PYTHONDONTWRITEBYTECODE": "1",
       # every commit gets the same date: the checker must follow history, not the clock
       "GIT_AUTHOR_DATE": "2026-12-01T10:00:00Z", "GIT_COMMITTER_DATE": "2026-12-01T10:00:00Z"}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name).resolve() / "shop"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        self.write("app/orders.py", "x = 1\n")

    def git(self, *args, cwd=None):
        return subprocess.run(["git", *args], cwd=cwd or self.repo, check=True, capture_output=True, text=True, env=ENV).stdout

    def write(self, name, text):
        p = self.repo / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return p

    def page(self, name, sources="[app/orders.py]", body="Text.", extra=""):
        front = f"sources: {sources}\n" if sources is not None else ""
        return self.write(name, f"---\ntitle: T\n{front}{extra}---\n\n{body}\n")

    def commit(self, message="c"):
        self.git("add", "-A")
        self.git("commit", "-qm", message)

    def check(self, *args, code=0, cwd=None):
        out = subprocess.run([sys.executable, str(CHECK), *args], cwd=cwd or self.repo, capture_output=True, text=True, env=ENV)
        self.assertEqual(out.returncode, code, out.stdout + out.stderr)
        return out.stdout + out.stderr


class TestStale(Base):
    def setUp(self):
        super().setUp()
        self.page("docs/dev/orders.md")
        self.commit("start")

    def code(self, text):
        self.write("app/orders.py", text)

    def edit_page(self):
        p = self.repo / "docs/dev/orders.md"
        p.write_text(p.read_text() + "More.\n")

    def test_same_commit_is_clean(self):
        self.assertIn("0 error(s), 0 warning(s)", self.check())

    def test_code_changed_after_page(self):
        self.code("x = 2\n"); self.commit()
        self.assertIn("stale          docs/dev/orders.md: not checked since a change to app/orders.py", self.check())
        self.check("--strict", code=1)

    def test_code_changed_again_after_the_page_on_the_same_branch(self):
        self.git("switch", "-qc", "feat")
        self.code("x = 2\n"); self.commit()
        self.edit_page(); self.commit()
        self.assertNotIn("stale", self.check("--since", "main"))
        self.code("x = 3\n"); self.commit()
        self.assertIn("stale", self.check("--since", "main"))
        self.assertIn("stale", self.check())

    def test_checked_line_clears_a_page_that_is_still_right(self):
        self.code("x = 2\n"); self.commit()
        self.page("docs/dev/orders.md", extra="checked: 2026-12-27 14:05\n")
        self.assertNotIn("stale", self.check())
        self.commit()
        self.assertNotIn("stale", self.check())

    def test_change_merged_from_another_branch_was_not_seen_by_the_page(self):
        self.git("switch", "-qc", "code"); self.code("x = 2\n"); self.commit()
        self.git("switch", "-q", "main"); self.edit_page(); self.commit()
        self.git("merge", "-q", "--no-edit", "code")
        self.assertIn("stale", self.check())

    def test_uncommitted_changes(self):
        self.code("x = 2\n")
        self.assertIn("stale", self.check())
        self.assertIn("stale", self.check("--since", "main"))
        self.edit_page()
        self.assertNotIn("stale", self.check())
        os.utime(self.repo / "app/orders.py", (4e9, 4e9))  # saved again, long after the page
        self.assertIn("stale", self.check())

    def test_since_ignores_what_was_stale_before_the_branch(self):
        self.code("x = 2\n"); self.commit()
        self.git("switch", "-qc", "feat")
        self.write("app/new.py", "y = 1\n"); self.commit()
        out = self.check("--since", "main")
        self.assertNotIn("stale", out)
        self.assertIn("undocumented   changed code no page lists: app/new.py", out)

    def test_deleted_source_is_an_error(self):
        self.git("rm", "-q", "app/orders.py"); self.commit()
        self.assertIn("missing-source docs/dev/orders.md: `app/orders.py` matches no file", self.check(code=1))

    def test_accents_and_arabic_in_file_names(self):
        self.write("app/reçu الطلب.py", "a = 1\n")
        self.page("docs/guide/reçu.md", "[app/reçu الطلب.py]"); self.commit()
        self.assertNotIn("guide", self.check())
        self.write("app/reçu الطلب.py", "a = 2\n"); self.commit()
        self.assertIn("stale          docs/guide/reçu.md", self.check())


class TestCannotRun(Base):
    def test_shallow_clone_is_refused_not_passed(self):
        self.page("docs/a.md"); self.commit()
        self.write("app/orders.py", "x = 2\n"); self.commit()
        shallow = self.repo.parent / "shallow"
        self.git("clone", "-q", "--depth", "1", self.repo.as_uri(), str(shallow))
        self.assertIn("shallow clone", self.check(code=2, cwd=shallow))

    def test_no_pages_is_refused_not_passed(self):
        (self.repo / "docs").mkdir()
        self.commit()
        self.assertIn("no Markdown pages found", self.check(code=2))
        self.assertIn("does not exist", self.check("nowhere", code=2))

    def test_not_a_repository(self):
        plain = self.repo.parent / "plain"
        (plain / "docs").mkdir(parents=True)
        (plain / "docs/a.md").write_text("Hi\n")
        self.check(code=2, cwd=plain)


class TestPages(Base):
    def test_plain_folder_and_readme_with_a_comment(self):
        self.write("README.md", "<!-- sources: app/orders.py, Makefile -->\n# Shop\n")
        self.write("Makefile", "test:\n")
        self.page("docs/a.md", "[]"); self.commit()
        self.assertIn("2 page(s)", self.check("docs", "README.md", "--strict"))
        self.write("Makefile", "test: x\n"); self.commit()
        self.assertIn("stale          README.md: not checked since a change to Makefile", self.check("docs", "README.md"))

    def test_front_matter_lists(self):
        self.write("docs/a.md", "---\ntitle: A\nsources:\n  - 'app/*.py'\n  - app\n---\nHi\n")
        self.write("docs/b.md", "---\ntitle: B\nsources:\n- app/orders.py\n---\nHi\n"); self.commit()
        self.check("--strict")
        self.write("app/orders.py", "x = 2\n"); self.commit()
        out = self.check()
        self.assertIn("docs/a.md", out)
        self.assertIn("docs/b.md", out)

    def test_page_without_sources_warns(self):
        self.page("docs/a.md", None); self.commit()
        self.assertIn("no-sources     docs/a.md", self.check())
        self.check("--strict", code=1)

    def test_an_example_in_a_code_block_is_not_the_page_s_own_list(self):
        self.write("docs/a.md", "# A\n\n```markdown\n<!-- sources: app/orders.py -->\n```\nOr `<!-- sources: x -->`.\n"); self.commit()
        self.assertIn("no-sources", self.check())

    def test_broken_paths(self):
        self.page("docs/a.md", "[]", "`app/ordres.py`, `app/orders.py:3`, `public_html/x/`, `docs/build/`, `app/*.py`, `app/1.0.0`, `app/orders.refund`\n\n```\n`app/no.py`\n```")
        self.commit()
        out = self.check()
        self.assertIn("broken-path    docs/a.md: `app/ordres.py` does not exist", out)
        self.assertIn("0 error(s), 1 warning(s)", out)


class TestDocusaurus(Base):
    I18N = "docs/i18n/ar/docusaurus-plugin-content-docs/current/"

    def setUp(self):
        super().setUp()
        self.write("docs/docusaurus.config.ts", "export default {};\n")
        self.page("docs/guide/index.md", "[]")

    def test_translations(self):
        self.page("docs/guide/orders.md", "[]")
        self.page(self.I18N + "index.md", "[]", extra="reviewed: false\n")
        self.page(self.I18N + "gone.md", "[]"); self.commit()
        self.page("docs/guide/index.md", "[]", "Changed."); self.commit()
        out = self.check(code=1)
        self.assertIn(f"orphan         {self.I18N}gone.md", out)
        self.assertIn(f"outdated       {self.I18N}index.md: guide/index.md changed after it", out)
        self.assertIn("untranslated   ar: 1 guide page(s): orders.md", out)
        self.assertIn("unreviewed     ar: 1 draft translation(s): guide/index.md", out)

    def test_site_made_by_hand_with_a_docs_folder(self):
        self.page("docs/docs/intro.md"); self.commit()
        self.write("app/orders.py", "x = 2\n"); self.commit()
        self.assertIn("stale          docs/docs/intro.md", self.check())

    def test_site_with_other_folder_names_is_refused_not_passed(self):
        (self.repo / "docs/guide/index.md").rename(self.repo / "docs/intro.md"); self.commit()
        self.assertIn("no Markdown pages found", self.check(code=2))


if __name__ == "__main__":
    unittest.main()
