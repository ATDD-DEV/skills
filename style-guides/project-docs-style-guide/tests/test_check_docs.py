"""Tests for check_docs.py. Run: python3 -m unittest discover -s style-guides/project-docs-style-guide/tests"""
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
        out = subprocess.run([sys.executable, str(CHECK), *args], cwd=cwd or self.repo, capture_output=True, encoding="utf-8", env=ENV)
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

    def test_more_sources_than_fit_on_a_command_line(self):
        folder = "app/" + "a_long_name_for_a_folder/" * 4
        for i in range(400):
            self.write(f"{folder}generated_{i}.py", "x\n")
        self.write(f"{folder}é [1] طلب.py", "x\n")
        self.page("docs/all.md", "['app/*']"); self.commit()
        self.assertIn("0 error(s), 0 warning(s)", self.check())
        for name in ("generated_399.py", "é [1] طلب.py"):
            self.write(folder + name, "y\n"); self.commit()
            self.assertIn(f"stale          docs/all.md: not checked since a change to {folder}{name}\n", self.check())
            self.page("docs/all.md", "['app/*']", body=f"Seen {name}."); self.commit()
            self.assertNotIn("docs/all.md", self.check())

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

    def test_examples_in_a_list(self):
        self.write("docs/a.md", "# A\n\n- Write:\n\n  ```markdown\n  <!-- sources: app/gone.py -->\n  `app/gone.py`\n  ```\n\n<!-- sources: app/orders.py -->\n"); self.commit()
        self.assertIn("0 error(s), 0 warning(s)", self.check())

    def test_broken_paths(self):
        self.page("docs/a.md", "[]", "`app/ordres.py`, `app/orders.py:3`, `public_html/x/`, `docs/build/`, `app/*.py`, `app/1.0.0`, `app/orders.refund`\n\n```\n`app/no.py`\n```")
        self.commit()
        out = self.check()
        self.assertIn("broken-path    docs/a.md: `app/ordres.py` does not exist", out)
        self.assertIn("0 error(s), 1 warning(s)", out)


class TestLinks(Base):
    def links(self, body, name="docs/index.md"):
        self.page("docs/deploy.md", "[]")
        self.write("docs/img/a (1).png", "x")
        self.page(name, "[]", body); self.commit()
        out = subprocess.run([sys.executable, str(CHECK), "docs", "--links"], cwd=self.repo, capture_output=True, text=True, env=ENV)
        found = [line.split(": ", 1)[1] for line in out.stdout.splitlines() if "broken-link" in line]
        self.assertEqual(out.returncode, 1 if found else 0, out.stdout + out.stderr)
        return found

    def test_good_links(self):
        self.assertEqual(self.links("""
[a](deploy.md) [b](./deploy.md#step-2) [c](<img/a (1).png>) ![d](img/a%20(1).png "A title") [e](../app/orders.py) [f](/docs/deploy.md)
[g](https://example.com/x.md) [h](mailto:a@example.com) [i](#here) [j](../../issues/12) [k](//cdn.example.com/x) [l](../app/) [m]({{ url }})

[ref]: deploy.md "Deploy"
[^1]: a footnote, not a link
"""), [])

    def test_broken_links(self):
        self.assertEqual(self.links("[a](gone.md#x)\n![b](img/gone.png)\n[c](/gone.md)\n[d](deploy)\n\n[ref]: old/gone.md\n"),
                         ["gone.md#x", "img/gone.png", "/gone.md", "deploy", "old/gone.md"])

    def test_code_and_comments_are_not_links(self):
        self.assertEqual(self.links("`[a](gone.md)`\n<!-- [b](gone.md) -->\n```md\n[c](gone.md)\n```\n"), [])

    def test_code_blocks_in_lists_and_quotes(self):
        for text in ("1. Step\n\n   ```md\n   [c](gone.md)\n   ```\n", "- a\n  - b\n\n        ~~~\n        [c](gone.md)\n        ~~~\n", "- a\n\n\t```\n\t[c](gone.md)\n\t```\n",
                     "- ```md\n  [c](gone.md)\n  ```\n", "10. ```md\n    [c](gone.md)\n    ```\n", "> ```md\n> [c](gone.md)\n> ```\n", "1. a\n\n   ```md\n[c](gone.md)\n   ```\n",
                     # a block in a block
                     "````md\n```md\n[c](gone.md)\n```\n[c](gone.md)\n````\n", "```md\n1. a\n\n    ```md\n    [c](gone.md)\n    ```\n\n[c](gone.md)\n```\n",
                     "```md\n~~~\n[c](gone.md)\n```\n", "```md\n> ```\n> [c](gone.md)\n> ```\n[c](gone.md)\n```\n"):
            with self.subTest(text):
                self.assertEqual(self.links(text), [])

    def test_links_around_code_blocks_are_still_checked(self):
        for text in ("1. Step\n\n   ```md\n   x\n   ```\n\n   [c](gone.md)\n", "   ```md\n   x\n   ```\n[c](gone.md)\n", "- ```x``` [c](gone.md)\n", "1. a\n\n   ```md\n   never closed\n\n[c](gone.md)\n",
                     "````md\n```\n````\n[c](gone.md)\n", "```md\nx\n`````\n[c](gone.md)\n", "- a\n  - [c](gone.md)\n"):
            with self.subTest(text):
                self.assertEqual(len(self.links(text)), 1)

    def test_a_full_check_reports_them_too(self):
        self.page("docs/index.md", "[]", "[a](gone.md)"); self.commit()
        self.assertIn("broken-link    docs/index.md: gone.md", self.check(code=1))


class TestVitePress(Base):
    GUIDE = "docs/user_guide/"

    def setUp(self):
        super().setUp()
        self.menu("/", "/orders")
        self.page(self.GUIDE + "index.md", "[]")
        self.page(self.GUIDE + "orders.md", "[]")

    def menu(self, *links, extra=""):
        items = ", ".join(f"{{text: 'x', link: '{link}'}}" for link in links)
        self.write(self.GUIDE + ".vitepress/config.ts", f"export default {{\n  sidebar: [{items}],\n{extra}}};\n")

    def test_links_as_vitepress_reads_them(self):
        self.write(self.GUIDE + "public/logo.svg", "x")
        self.page(self.GUIDE + "db/index.md", "[]", "[a](/orders) [b](../orders.html) [c](../orders) [d](/logo.svg) [e](/) [f](/db/) [g](./)")
        self.menu("/", "/orders", "/db/"); self.commit()
        self.assertIn("0 error(s), 0 warning(s)", self.check())
        self.page(self.GUIDE + "index.md", "[]", "[a](/gone) [b](gone.html) [c](/docs/user_guide/orders.md)"); self.commit()
        self.assertIn("3 error(s)", self.check(code=1))

    def test_menu(self):
        self.page(self.GUIDE + "refunds.md", "[]")
        self.menu("/", "/orders", "/gone", extra="  // {link: '/refunds'}\n"); self.commit()
        out = self.check(code=1)
        self.assertIn("broken-link    docs/user_guide: the menu's /gone", out)
        self.assertIn("not-in-menu    docs/user_guide/refunds.md", out)
        self.write(self.GUIDE + ".vitepress/config.ts", "export default {sidebar: generated()};\n"); self.commit()
        self.assertIn("0 error(s), 0 warning(s)", self.check())

    def test_translations(self):
        self.menu("/", "/orders", "/ar/", "/ar/gone", extra="  translations: {ar: {name: 'x'}},\n")
        self.page(self.GUIDE + "ar/index.md", "[]", extra="reviewed: false\n")
        self.page(self.GUIDE + "ar/gone.md", "[]"); self.commit()
        self.page(self.GUIDE + "index.md", "[]", "Changed."); self.commit()
        out = self.check(code=1)
        self.assertIn("orphan         docs/user_guide/ar/gone.md: no English page docs/user_guide/gone.md", out)
        self.assertIn("outdated       docs/user_guide/ar/index.md: docs/user_guide/index.md changed after it", out)
        self.assertIn("untranslated   ar: 1 page(s) of docs/user_guide: orders.md", out)
        self.assertIn("unreviewed     ar: 1 draft translation(s): ar/index.md", out)

    def test_since_names_changed_code_that_no_page_lists(self):
        for number, languages in enumerate(((), ("ar",), ("ar", "zu"))):
            with self.subTest(languages):
                self.git("switch", "-qC", f"base{number}")
                self.menu("/", "/orders", *(f"/{code}/" for code in languages), extra="".join(f"  {code}: {{}},\n" for code in languages))
                for code in languages:
                    self.page(f"{self.GUIDE}{code}/index.md", "[]")
                self.write("app/orders.py", "x = 1\n"); self.commit()
                self.git("switch", "-qC", "feat")
                self.write("app/orders.py", f"x = 2{number}\n"); self.commit()
                out = self.check("--since", f"base{number}")
                self.assertIn("undocumented   changed code no page lists: app/orders.py", out)
                self.assertIn(f"{len(languages)} translated locale(s): 0 error(s), 0 warning(s)", out)

    def test_a_short_folder_name_is_not_a_language(self):
        self.page(self.GUIDE + "db/tables.md", "[]")
        self.menu("/", "/orders", "/db/tables"); self.commit()
        self.assertIn("0 translated locale(s): 0 error(s), 0 warning(s)", self.check())

    def test_pages_beside_the_guides_are_checked_too(self):
        self.page("docs/ops/deploy.md"); self.commit()
        self.write("app/orders.py", "x = 2\n"); self.commit()
        self.assertIn("stale          docs/ops/deploy.md", self.check())


if __name__ == "__main__":
    unittest.main()
