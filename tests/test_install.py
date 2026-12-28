"""Tests for install.sh, on a small skills repository made for each test. Run: python3 -m unittest discover -s tests"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

INSTALL = Path(__file__).resolve().parent.parent / "install.sh"


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.env = {**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")}, "HOME": str(self.tmp / "home"), "USERPROFILE": str(self.tmp / "home"),
                    "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
                    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}
        self.env.pop("CLAUDE_CONFIG_DIR", None)
        self.home = self.tmp / "home/.claude/skills"
        self.repo, self.project = self.tmp / "skills repo", self.tmp / "my project"
        for d in (self.repo, self.project):
            d.mkdir()
            self.git(d, "init", "-q", "-b", "main")
        shutil.copy(INSTALL, self.repo / "install.sh")
        for name in ("a-style-guide", "b-style-guide"):
            self.write(self.repo / name / "SKILL.md", f"---\nname: {name}\n---\nOne\n")
            self.write(self.repo / name / "evals/evals.json", "{}\n")
            self.write(self.repo / name / "tests/test_x.py", "x\n")
        script = self.write(self.repo / "a-style-guide/scripts/run me.sh", "#!/bin/sh\necho hi\n")
        script.chmod(0o755)
        self.commit(self.repo)
        self.copies = self.project / ".claude/skills"

    def write(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="")
        return path

    def git(self, cwd, *args):
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True, env=self.env).stdout

    def commit(self, where):
        self.git(where, "add", "-A")
        self.git(where, "commit", "-qm", "c")

    def change(self, text="Two\n", name="a-style-guide"):
        self.write(self.repo / name / "SKILL.md", text)
        self.commit(self.repo)

    def run_it(self, *args, code=0, repo=None):
        out = subprocess.run(["bash", str((repo or self.repo) / "install.sh"), *args], capture_output=True, text=True, env=self.env, cwd=self.tmp)
        self.assertEqual(out.returncode, code, out.stdout + out.stderr)
        return out.stdout + out.stderr

    def to_project(self, *args, **kw):
        return self.run_it("--project", str(self.project), *args, **kw)

    def files(self):
        return sorted(str(p.relative_to(self.copies)) for p in self.copies.rglob("*") if p.is_file())


class TestOnlyInProjects(Base):
    def test_wrong_options_do_nothing(self):
        for args in ([], ["--force"], ["--chek"], ["--check"], ["a-style-guide"], ["--project"], ["--project", ""]):
            with self.subTest(args):
                self.run_it(*args, code=2)
        self.assertIn("--project DIR", self.run_it(code=2))
        self.assertFalse(self.home.exists())


class TestCopy(Base):
    def test_copies_only_what_was_named_without_tests(self):
        out = self.to_project("a-style-guide/")
        self.assertEqual(self.files(), ["a-style-guide/.copied-from", "a-style-guide/SKILL.md", "a-style-guide/scripts/run me.sh"])
        self.assertTrue(os.access(self.copies / "a-style-guide/scripts/run me.sh", os.X_OK))
        self.assertIn("Not committed", out)
        self.assertFalse(self.home.exists())
        self.assertIn("ok        a-style-guide", self.to_project("--check"))

    def test_options_in_any_order(self):
        self.run_it("a-style-guide", "--project", str(self.project), "b-style-guide")
        self.assertEqual(sorted(p.name for p in self.copies.iterdir()), ["a-style-guide", "b-style-guide"])

    def test_a_teammates_clone_has_it(self):
        self.to_project("a-style-guide")
        self.commit(self.project)
        self.git(self.tmp, "clone", "-q", str(self.project), "mate")
        self.assertTrue((self.tmp / "mate/.claude/skills/a-style-guide/SKILL.md").is_file())
        self.run_it("--project", str(self.tmp / "mate"), "--check")

    def test_behind_then_updated(self):
        self.to_project("a-style-guide", "b-style-guide")
        self.change()
        self.assertIn("BEHIND    a-style-guide", self.to_project("--check", code=1))
        out = self.to_project()
        self.assertIn("updated   a-style-guide", out)
        self.assertIn("ok        b-style-guide", out)
        self.assertEqual((self.copies / "a-style-guide/SKILL.md").read_text(), "Two\n")
        self.to_project("--check")

    def test_a_file_removed_from_the_skill_goes_away(self):
        self.to_project("a-style-guide")
        self.git(self.repo, "rm", "-q", "a-style-guide/scripts/run me.sh")
        self.commit(self.repo)
        self.to_project()
        self.assertNotIn("a-style-guide/scripts/run me.sh", self.files())

    def test_a_change_to_tests_only_is_not_behind(self):
        self.to_project("a-style-guide")
        self.write(self.repo / "a-style-guide/tests/test_x.py", "y\n")
        self.commit(self.repo)
        self.assertIn("ok        a-style-guide", self.to_project("--check"))

    def test_uncommitted_work_in_the_clone_is_not_copied(self):
        self.write(self.repo / "a-style-guide/SKILL.md", "Draft\n")
        self.assertIn("uncommitted changes", self.to_project("a-style-guide"))
        self.assertIn("One", (self.copies / "a-style-guide/SKILL.md").read_text())

    def test_windows_line_endings_are_not_an_edit(self):
        self.to_project("a-style-guide")
        for p in self.copies.rglob("*"):
            if p.is_file():
                p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
        self.to_project("--check")
        self.change()
        self.assertIn("BEHIND", self.to_project("--check", code=1))
        self.to_project()


class TestStops(Base):
    def stops(self, word, *args):
        before = {p: p.read_bytes() for p in self.project.rglob("*") if p.is_file() and ".git" not in p.parts}
        out = self.to_project(*args, code=2)
        self.assertIn(word, out)
        self.assertEqual({p: p.read_bytes() for p in self.project.rglob("*") if p.is_file() and ".git" not in p.parts}, before)
        return out

    def test_edited_copy_and_then_none_is_updated(self):
        self.to_project("a-style-guide", "b-style-guide")
        for change in ("edit", "add", "delete"):
            with self.subTest(change):
                shutil.rmtree(self.copies)
                self.to_project("a-style-guide", "b-style-guide")
                if change == "edit":
                    self.write(self.copies / "a-style-guide/SKILL.md", "Ours\n")
                elif change == "add":
                    self.write(self.copies / "a-style-guide/tests/ours.md", "Ours\n")
                else:
                    (self.copies / "a-style-guide/scripts/run me.sh").unlink()
                self.change(f"New {change}\n", "b-style-guide")
                self.stops("EDITED    a-style-guide")
                self.assertIn("EDITED", self.to_project("--check", code=1))

    def test_an_old_clone_does_not_bring_back_old_rules(self):
        self.git(self.tmp, "clone", "-q", str(self.repo), "old")
        self.change()
        self.to_project("a-style-guide")
        out = self.run_it("--project", str(self.project), code=2, repo=self.tmp / "old")
        self.assertIn("NEWER     a-style-guide", out)
        self.assertEqual((self.copies / "a-style-guide/SKILL.md").read_text(), "Two\n")
        self.git(self.tmp / "old", "fetch", "-q")
        self.assertIn("1 commit(s) behind", self.run_it("--project", str(self.project), "--check", code=1, repo=self.tmp / "old"))

    def test_folder_or_link_that_is_not_ours(self):
        self.write(self.copies / "a-style-guide/SKILL.md", "theirs")
        self.stops("NOT OURS", "a-style-guide", "b-style-guide")
        shutil.rmtree(self.copies / "a-style-guide")
        (self.copies / "a-style-guide").symlink_to(self.repo / "a-style-guide")
        self.stops("LINK", "a-style-guide")

    def test_ignored_by_the_project(self):
        for rule in (".claude/", "scripts/", "*.sh"):
            with self.subTest(rule):
                self.write(self.project / ".gitignore", rule + "\n")
                self.stops("Nothing was copied", "a-style-guide")
                self.assertFalse(self.copies.exists())
        self.write(self.project / ".gitignore", ".claude/*\n!.claude/skills/\n")  # what the message proposes
        self.to_project("a-style-guide")

    def test_wrong_folder_or_name(self):
        self.stops("no skill called", "c-style-guide")
        self.stops("not a skill name", "../a-style-guide")
        self.stops("Name the ones it needs: a-style-guide b-style-guide")
        self.stops("unknown option", "--force", "a-style-guide")
        (self.project / "sub").mkdir()
        (self.tmp / "plain").mkdir()
        for path, word in ((self.project / "sub", "top folder"), (self.tmp / "plain", "not a Git repository"),
                           (self.tmp / "nowhere", "no such folder"), (self.repo, "skills repository itself")):
            self.assertIn(word, self.run_it("--project", str(path), "a-style-guide", code=2))
        self.assertFalse(self.copies.exists())

    def test_skills_folder_that_is_a_link(self):
        (self.project / ".claude").mkdir()
        (self.tmp / "elsewhere").mkdir()
        self.copies.symlink_to(self.tmp / "elsewhere")
        self.stops("is a link", "a-style-guide")
        self.assertEqual(list((self.tmp / "elsewhere").iterdir()), [])


class TestHook(Base):
    def setUp(self):
        super().setUp()
        self.source = self.write(self.repo / "hooks/require_guides.py", (INSTALL.parent / "hooks/require_guides.py").read_text(encoding="utf-8"))
        self.commit(self.repo)
        self.write(self.project / "CLAUDE.md", "- Style guides: a\n")
        self.script, self.settings = self.project / ".claude/hooks/require_guides.py", self.project / ".claude/settings.json"

    def test_only_when_asked_and_then_kept_up_to_date(self):
        self.to_project("a-style-guide")
        self.assertFalse(self.script.exists() or self.settings.exists())
        self.assertNotIn("the hook", self.to_project("--check"))
        self.assertIn("MISSING   the hook", self.to_project("--check", "--hook", code=1))
        self.assertIn("copied    the hook", self.to_project("--hook"))
        self.assertEqual(self.script.read_bytes(), self.source.read_bytes())
        self.assertIn("PreToolUse", self.settings.read_text())
        self.assertIn("ok        the hook", self.to_project("--check"))
        self.write(self.source, self.source.read_text(encoding="utf-8") + "# newer\n")
        self.commit(self.repo)
        self.assertIn("BEHIND    the hook", self.to_project("--check", code=1))
        self.assertIn("updated   the hook", self.to_project())
        self.assertEqual(self.script.read_bytes(), self.source.read_bytes())

    def test_an_edited_hook_stops_everything(self):
        self.to_project("--hook", "a-style-guide")
        self.write(self.script, "mine\n")
        self.assertIn("EDITED    the hook", self.to_project("--check", code=1))
        self.assertIn("nothing was copied", self.to_project("b-style-guide", code=2))
        self.assertEqual((self.script.read_text(), (self.copies / "b-style-guide").exists()), ("mine\n", False))

    def test_windows_line_endings_are_not_an_edit(self):
        self.to_project("--hook")
        self.script.write_bytes(self.script.read_bytes().replace(b"\n", b"\r\n"))
        self.assertIn("ok        the hook", self.to_project("--check"))

    def test_ignored_files_are_refused(self):
        self.write(self.project / ".gitignore", ".claude/*\n!.claude/skills/\n")
        self.assertIn("!.claude/hooks/", self.to_project("--hook", "a-style-guide", code=2))
        self.assertFalse((self.project / ".claude").exists())
        self.write(self.project / ".gitignore", ".claude/*\n!.claude/skills/\n!.claude/hooks/\n!.claude/settings.json\n")
        self.to_project("--hook", "a-style-guide")

    def test_links_are_refused_before_anything_is_copied(self):
        for name in ("hooks", "settings.json", "hooks/require_guides.py"):
            with self.subTest(name):
                outside = self.write(self.tmp / "outside", "mine")
                link = self.project / ".claude" / name
                link.parent.mkdir(parents=True, exist_ok=True)
                link.symlink_to(outside)
                self.assertIn("is a link", self.to_project("--hook", "a-style-guide", code=2))
                self.assertEqual((outside.read_text(), self.copies.exists()), ("mine", False))
                link.unlink()

    def test_needs_a_project(self):
        self.run_it("--hook", code=2)


class TestRemove(Base):
    def setUp(self):
        super().setUp()
        self.write(self.repo / "hooks/require_guides.py", (INSTALL.parent / "hooks/require_guides.py").read_text(encoding="utf-8"))
        self.commit(self.repo)
        self.settings = self.project / ".claude/settings.json"

    def everything(self):
        return {str(p.relative_to(self.project)): p.read_bytes() for p in self.project.rglob("*") if p.is_file() and ".git" not in p.parts}

    def refuses(self, word, *args):
        before = self.everything()
        self.assertIn(word, self.to_project(*args, code=2))
        self.assertEqual(self.everything(), before)

    def test_list(self):
        self.assertRegex(self.to_project("--list"), r"not installed +a-style-guide\nnot installed +b-style-guide\nnot installed +the hook")
        self.assertEqual(self.everything(), {})
        self.to_project("--hook", "a-style-guide")
        self.assertRegex(self.to_project("--list"), r"\Ainstalled +a-style-guide\nnot installed +b-style-guide\ninstalled +the hook")
        self.change()
        self.assertRegex(self.to_project("--list"), r"outdated +a-style-guide")
        self.write(self.copies / "a-style-guide/SKILL.md", "Ours\n")
        self.assertRegex(self.to_project("--list"), r"edited +a-style-guide")
        self.git(self.repo, "mv", "a-style-guide", "z-style-guide")
        self.commit(self.repo)
        self.assertRegex(self.to_project("--list"), r"gone +a-style-guide")

    def test_remove_takes_only_what_was_named(self):
        self.to_project("--hook", "a-style-guide", "b-style-guide")
        self.change()  # an outdated copy can go too
        self.assertIn("removed   a-style-guide", self.to_project("--remove", "a-style-guide"))
        self.assertFalse((self.copies / "a-style-guide").exists())
        self.assertTrue((self.copies / "b-style-guide/SKILL.md").is_file() and self.settings.is_file())

    def test_remove_a_skill_the_repository_no_longer_has(self):
        self.to_project("a-style-guide")
        self.git(self.repo, "mv", "a-style-guide", "z-style-guide")
        self.commit(self.repo)
        self.to_project("--remove", "a-style-guide")
        self.assertEqual(self.everything(), {})

    def test_uninstall_leaves_the_project_as_it_was(self):
        self.write(self.project / "app.py", "x\n")
        before = self.everything()
        self.to_project("--hook", "a-style-guide", "b-style-guide")
        self.assertIn("removed   the hook", self.to_project("--uninstall"))
        self.assertEqual(self.everything(), before)
        self.assertFalse((self.project / ".claude").exists())
        self.assertIn("Nothing to remove", self.to_project("--uninstall"))

    def test_uninstall_keeps_what_is_not_ours(self):
        mine = '{"permissions": {"allow": ["Bash(ls)"]}}'
        self.write(self.settings, mine)
        self.write(self.copies / "own/SKILL.md", "theirs")
        self.to_project("--hook", "a-style-guide")
        self.to_project("--uninstall")
        self.assertEqual(self.files(), ["own/SKILL.md"])
        self.assertEqual("".join(self.settings.read_text().split()), "".join(mine.split()))

    def test_refuses_and_then_removes_nothing(self):
        self.to_project("--hook", "a-style-guide", "b-style-guide")
        self.write(self.copies / "own/SKILL.md", "theirs")
        self.refuses("NOT OURS", "--remove", "b-style-guide", "own")
        self.refuses("MISSING", "--remove", "b-style-guide", "c-style-guide")
        self.refuses("not a skill name", "--remove", "../skills")
        self.refuses("name the skills", "--remove")
        self.refuses("use one of", "--remove", "--check", "a-style-guide")
        self.refuses("take no skill names", "--uninstall", "a-style-guide")
        self.refuses("--hook only", "--uninstall", "--hook")
        text = self.settings.read_text()
        self.write(self.settings, "{ // comment, with require_guides.py\n}")
        self.refuses("neither was anything else", "--uninstall")
        self.write(self.settings, text)
        self.write(self.copies / "a-style-guide/SKILL.md", "Ours\n")
        self.refuses("EDITED    a-style-guide", "--remove", "a-style-guide", "b-style-guide")
        self.refuses("EDITED    a-style-guide", "--uninstall")
        self.to_project("--remove", "b-style-guide")
        shutil.rmtree(self.copies / "a-style-guide")
        self.write(self.project / ".claude/hooks/require_guides.py", "mine\n")
        self.refuses("EDITED    the hook", "--uninstall")


class TestNotes(Base):
    def test_check_without_copies_is_not_a_pass(self):
        self.to_project("--check", code=2)
        self.to_project("a-style-guide")
        self.assertIn("MISSING   b-style-guide", self.to_project("b-style-guide", "--check", code=1))

    def test_skill_removed_from_the_repository(self):
        self.to_project("a-style-guide")
        self.git(self.repo, "mv", "a-style-guide", "z-style-guide")
        self.commit(self.repo)
        self.assertIn("GONE      a-style-guide", self.to_project("--check", code=1))
        self.to_project(code=2)

    def test_personal_version_hides_the_copy(self):
        self.assertNotIn("instead", self.to_project("a-style-guide"))
        self.home.mkdir(parents=True)
        (self.home / "a-style-guide").symlink_to(self.repo / "a-style-guide")  # what older versions of the script made
        self.assertIn("on this computer Claude uses", self.to_project("--check"))

    def test_branch_other_than_main(self):
        self.git(self.repo, "switch", "-qc", "try")
        self.assertIn("on try, not main", self.to_project("a-style-guide"))


if __name__ == "__main__":
    unittest.main()
