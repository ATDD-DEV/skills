"""Tests for install.py, on a small skills repository made for each test. Run: python3 -m unittest discover -s tests"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        home = str(self.tmp / "home")
        self.env = {**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")}, "HOME": home, "USERPROFILE": home,
                    "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
                    "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}
        self.env.pop("CLAUDE_CONFIG_DIR", None)
        self.home = self.tmp / "home/.claude/skills"
        self.repo, self.project = self.tmp / "skills repo", self.tmp / "my project"
        for folder in (self.repo, self.project):
            folder.mkdir()
            self.git(folder, "init", "-q", "-b", "main")
        shutil.copy(HERE / "install.py", self.repo)
        self.hook_source = self.write(self.repo / "hooks/require_guides.py", (HERE / "hooks/require_guides.py").read_text(encoding="utf-8"))
        for name in ("a-style-guide", "b-style-guide"):
            self.write(self.repo / name / "SKILL.md", f"---\nname: {name}\n---\nOne\n")
            self.write(self.repo / name / "evals/evals.json", "{}\n")
            self.write(self.repo / name / "tests/test_x.py", "x\n")
        self.write(self.repo / "a-style-guide/scripts/run me.sh", "#!/bin/sh\necho hi\n").chmod(0o755)
        self.commit(self.repo)
        self.write(self.project / "CLAUDE.md", "- Style guides: a-style-guide\n")
        self.copies = self.project / ".claude/skills"
        self.hook, self.settings = self.project / ".claude/hooks/require_guides.py", self.project / ".claude/settings.json"

    def write(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="") if sys.version_info >= (3, 10) else path.write_bytes(text.encode())
        return path

    def git(self, cwd, *args):
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True, env=self.env).stdout

    def commit(self, where):
        self.git(where, "add", "-A")
        self.git(where, "commit", "-qm", "c")

    def change(self, name="a-style-guide"):
        self.write(self.repo / name / "SKILL.md", "Two\n")
        self.commit(self.repo)

    def rename_a_guide(self):
        self.git(self.repo, "mv", "a-style-guide", "z-style-guide")
        self.commit(self.repo)

    def run_it(self, job, *guides, project=None, code=0):
        out = subprocess.run([sys.executable, str(self.repo / "install.py"), job, str(project or self.project), *guides],
                             capture_output=True, text=True, env=self.env, cwd=self.tmp)
        self.assertEqual(out.returncode, code, out.stdout + out.stderr)
        return out.stdout + out.stderr

    def states(self, project=None):
        """What the list job says: {name: state}."""
        lines = [line for line in self.run_it("list", project=project).splitlines() if not line.startswith("note")]
        return {line[14:].strip(): line[:14].strip() for line in lines}

    def everything(self):
        return {p.relative_to(self.project).as_posix(): p.read_bytes() for p in self.project.rglob("*") if p.is_file() and ".git" not in p.parts}

    def stops(self, word, job, *guides, code=1):
        before = self.everything()
        out = self.run_it(job, *guides, code=code)
        self.assertIn(word, out)
        self.assertEqual(self.everything(), before)
        return out


class TestAdd(Base):
    def test_copies_only_what_was_named_without_its_tests(self):
        self.assertIn("added", self.run_it("add", "a-style-guide"))
        self.assertEqual(sorted(p.relative_to(self.copies).as_posix() for p in self.copies.rglob("*") if p.is_file()),
                         ["a-style-guide/.copied-from", "a-style-guide/SKILL.md", "a-style-guide/scripts/run me.sh"])
        self.assertTrue(os.access(self.copies / "a-style-guide/scripts/run me.sh", os.X_OK))
        self.assertFalse(self.hook.exists() or self.settings.exists() or self.home.exists())
        self.assertEqual(self.states(), {"a-style-guide": "installed", "b-style-guide": "not installed", "the hook": "not installed"})

    def test_a_teammates_clone_has_it(self):
        self.run_it("setup", "a-style-guide")
        self.commit(self.project)
        self.git(self.tmp, "clone", "-q", str(self.project), "mate")
        self.assertEqual(self.states(self.tmp / "mate"), {"a-style-guide": "installed", "b-style-guide": "not installed", "the hook": "installed"})

    def test_a_record_made_by_the_old_shell_script_still_counts(self):
        """The hash must stay the same, or every guide that projects already have would look edited."""
        self.run_it("add", "b-style-guide")
        self.assertIn("content: 9bd9327055f667e9559d6f243698852583fdf3c8\n", (self.copies / "b-style-guide/.copied-from").read_text())


class TestUpdate(Base):
    def test_outdated_then_updated(self):
        self.run_it("add", "a-style-guide", "b-style-guide")
        self.change()
        self.assertEqual(self.states()["a-style-guide"], "outdated")
        out = self.run_it("update")
        self.assertRegex(out, r"updated +a-style-guide\nup to date +b-style-guide")
        self.assertEqual((self.copies / "a-style-guide/SKILL.md").read_text(), "Two\n")

    def test_a_file_removed_from_the_guide_goes_away(self):
        self.run_it("add", "a-style-guide")
        self.git(self.repo, "rm", "-q", "a-style-guide/scripts/run me.sh")
        self.commit(self.repo)
        self.run_it("update")
        self.assertFalse((self.copies / "a-style-guide/scripts").exists())

    def test_a_change_to_its_tests_only_is_not_outdated(self):
        self.run_it("add", "a-style-guide")
        self.write(self.repo / "a-style-guide/tests/test_x.py", "y\n")
        self.assertEqual(self.states()["a-style-guide"], "installed")

    def test_windows_line_endings_are_not_an_edit(self):
        self.run_it("setup", "a-style-guide")
        for path in [self.hook, *self.copies.rglob("*")]:
            if path.is_file():
                path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual((self.states()["a-style-guide"], self.states()["the hook"]), ("installed", "installed"))
        self.change()
        self.assertEqual(self.states()["a-style-guide"], "outdated")
        self.run_it("update")

    def test_a_renamed_guide_stays_and_the_others_are_updated(self):
        self.run_it("add", "a-style-guide", "b-style-guide")
        self.rename_a_guide()
        self.change("b-style-guide")
        self.assertEqual(self.states()["a-style-guide"], "gone")
        out = self.run_it("update")
        self.assertIn("Older skills", out)
        self.assertIn("updated", out)
        self.assertTrue((self.copies / "a-style-guide/SKILL.md").is_file())

    def test_nothing_to_update(self):
        self.stops("no style guides yet", "update")


class TestHook(Base):
    def test_setup_adds_it_and_updates_what_is_there(self):
        self.run_it("add", "a-style-guide")
        self.change()
        self.run_it("setup", "b-style-guide")
        self.assertEqual(self.states(), {"a-style-guide": "installed", "b-style-guide": "installed", "the hook": "installed"})
        self.assertIn("PreToolUse", self.settings.read_text())
        self.assertEqual(self.hook.read_bytes(), self.hook_source.read_bytes())

    def test_it_is_updated_with_the_guides(self):
        self.run_it("setup", "a-style-guide")
        self.write(self.hook_source, self.hook_source.read_text(encoding="utf-8") + "# newer\n")
        self.commit(self.repo)
        self.assertEqual(self.states()["the hook"], "outdated")
        self.run_it("update")
        self.assertEqual(self.hook.read_bytes(), self.hook_source.read_bytes())

    def test_an_edited_hook_stops_everything(self):
        self.run_it("setup", "a-style-guide")
        self.write(self.hook, "mine\n")
        self.assertEqual(self.states()["the hook"], "edited")
        for job in (["add", "b-style-guide"], ["update"], ["uninstall"]):
            self.stops("the hook", *job)

    def test_links_are_refused(self):
        for name in ("hooks", "settings.json", "hooks/require_guides.py"):
            with self.subTest(name):
                outside = self.write(self.tmp / "outside", "mine")
                link = self.project / ".claude" / name
                link.parent.mkdir(parents=True, exist_ok=True)
                link.symlink_to(outside)
                self.assertIn("is a link", self.run_it("setup", "a-style-guide", code=1))
                self.assertEqual((outside.read_text(), self.copies.exists()), ("mine", False))
                link.unlink()


class TestRemove(Base):
    def test_takes_only_what_was_named(self):
        self.run_it("setup", "a-style-guide", "b-style-guide")
        self.change()  # an outdated copy can go too
        self.run_it("remove", "a-style-guide")
        self.assertEqual(self.states(), {"a-style-guide": "not installed", "b-style-guide": "installed", "the hook": "installed"})

    def test_a_guide_the_repository_no_longer_has(self):
        before = self.everything()
        self.run_it("add", "a-style-guide")
        self.rename_a_guide()
        self.run_it("remove", "a-style-guide")
        self.assertEqual(self.everything(), before)

    def test_uninstall_leaves_the_project_as_it_was(self):
        before = self.everything()
        self.run_it("setup", "a-style-guide", "b-style-guide")
        self.run_it("uninstall")
        self.assertEqual(self.everything(), before)
        self.assertFalse((self.project / ".claude").exists())
        self.assertIn("Nothing to remove", self.run_it("uninstall"))

    def test_uninstall_keeps_what_is_not_ours(self):
        mine = {"permissions": {"allow": ["Bash(ls)"]}}
        self.write(self.settings, json.dumps(mine))
        self.write(self.copies / "own/SKILL.md", "theirs")
        self.run_it("setup", "a-style-guide")
        self.run_it("uninstall")
        self.assertEqual([p.name for p in self.copies.iterdir()], ["own"])
        self.assertEqual(json.loads(self.settings.read_text()), mine)

    def test_settings_it_cannot_read_stop_the_uninstall(self):
        self.run_it("setup", "a-style-guide")
        self.write(self.settings, "{ // comment, with require_guides.py\n}")
        self.stops("nothing was changed", "uninstall")


class TestStops(Base):
    def test_an_edited_guide_and_then_nothing_changes(self):
        for change in ("edit", "add", "delete"):
            with self.subTest(change):
                shutil.rmtree(self.project / ".claude", ignore_errors=True)
                self.run_it("setup", "a-style-guide", "b-style-guide")
                if change == "edit":
                    self.write(self.copies / "a-style-guide/SKILL.md", "Ours\n")
                elif change == "add":
                    self.write(self.copies / "a-style-guide/tests/ours.md", "Ours\n")
                else:
                    (self.copies / "a-style-guide/scripts/run me.sh").unlink()
                self.assertEqual(self.states()["a-style-guide"], "edited")
                for job in (["update"], ["setup", "b-style-guide"], ["remove", "b-style-guide", "a-style-guide"], ["uninstall"]):
                    self.stops("a-style-guide: it was changed", *job)

    def test_a_skill_or_link_that_is_not_ours(self):
        self.write(self.copies / "a-style-guide/SKILL.md", "theirs")
        self.stops("did not copy it", "add", "b-style-guide", "a-style-guide")
        self.stops("did not copy it", "remove", "a-style-guide")
        shutil.rmtree(self.copies / "a-style-guide")
        (self.copies / "a-style-guide").symlink_to(self.repo / "a-style-guide")
        self.stops("did not copy it", "add", "a-style-guide")
        self.stops("did not copy it", "remove", "a-style-guide")
        self.assertTrue((self.repo / "a-style-guide/SKILL.md").is_file())

    def test_ignored_by_the_project(self):
        for rule in (".claude/", "scripts/", "*.sh"):
            with self.subTest(rule):
                self.write(self.project / ".gitignore", rule + "\n")
                message = self.stops("hides", "setup", "a-style-guide")
        proposed = message.split("in its place:\n")[1]
        self.write(self.project / ".gitignore", proposed)
        self.run_it("setup", "a-style-guide")

    def test_wrong_words(self):
        self.stops("no guide called c-style-guide", "add", "c-style-guide")
        self.stops("no guide called ../a-style-guide", "add", "../a-style-guide")
        self.stops("not in this project", "remove", "a-style-guide")
        self.run_it("add", "b-style-guide")
        self.stops("not ours", "remove", "../..")
        self.stops("name the guides", "add", code=2)
        self.stops("takes no guides", "uninstall", "a-style-guide", code=2)
        self.stops("invalid choice", "--force", code=2)

    def test_wrong_folder(self):
        (self.project / "sub").mkdir()
        (self.tmp / "plain").mkdir()
        for path, word in ((self.project / "sub", "top folder"), (self.tmp / "plain", "not a Git repository"),
                           (self.tmp / "nowhere", "no folder"), (self.repo, "skills repository itself")):
            self.assertIn(word, self.run_it("add", "a-style-guide", project=path, code=1))

    def test_a_skills_folder_that_is_a_link(self):
        (self.project / ".claude").mkdir()
        (self.tmp / "elsewhere").mkdir()
        self.copies.symlink_to(self.tmp / "elsewhere")
        self.stops("is a link", "add", "a-style-guide")
        self.assertEqual(list((self.tmp / "elsewhere").iterdir()), [])

    def test_a_link_in_the_project_does_not_lead_the_copy_outside(self):
        outside = self.write(self.tmp / "outside/SKILL.md", "mine").parent
        self.copies.mkdir(parents=True)
        (self.copies / ".a-style-guide.new").symlink_to(outside)
        self.run_it("add", "a-style-guide")
        self.assertEqual([(p.name, p.read_text()) for p in outside.iterdir()], [("SKILL.md", "mine")])
        self.assertFalse((self.copies / "a-style-guide").is_symlink())

    def test_a_file_that_is_not_in_git_is_not_copied(self):
        self.write(self.repo / "a-style-guide/.env", "SECRET=1\n")
        self.write(self.repo / "draft-style-guide/SKILL.md", "x\n")
        self.run_it("add", "a-style-guide")
        self.assertFalse((self.copies / "a-style-guide/.env").exists())
        self.assertEqual(self.states(), {"a-style-guide": "installed", "b-style-guide": "not installed", "the hook": "not installed"})

    def test_a_personal_copy_is_reported(self):
        self.assertNotIn("instead", self.run_it("add", "a-style-guide"))
        self.write(self.home / "a-style-guide/SKILL.md", "x")
        self.assertIn("on this computer Claude uses", self.run_it("list"))


if __name__ == "__main__":
    unittest.main()
