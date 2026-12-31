"""Runs the Git commands that SETUP.md gives to Claude, on a small skills repository made for each test."""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SETUP = (ROOT / "SETUP.md").read_text(encoding="utf-8")
A, B = "a-style-guide", "b-style-guide"


def commands(heading):
    """The commands in one section of SETUP.md, in order."""
    section = re.search(rf"^### {re.escape(heading)}\n(.*?)(?=^##|\Z)", SETUP, re.S | re.M)[1]
    return [line.strip() for block in re.findall(r"```bash\n(.*?)```", section, re.S) for line in block.strip().splitlines()]


class TestSteps(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.env = {**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")}, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1",
                    "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}
        self.clone, self.project = self.tmp / "skills clone", self.tmp / "my project"
        for folder in (self.clone, self.project):
            folder.mkdir()
            self.git(folder, "init", "-q", "-b", "main")
        self.guides = self.clone / "style-guides"
        for guide in (A, B):
            for name in ("SKILL.md", "references/more.md", "evals/evals.json", "tests/test_x.py"):
                self.write(self.guides / guide / name, "One\n")
        self.write(self.clone / "hooks/require_guides.py", "hook 1\n")
        self.commit(self.clone)
        self.write(self.project / "CLAUDE.md", "# Shop\n")
        self.commit(self.project)
        self.skills = self.project / ".claude/skills"
        self.hook = self.project / ".claude/hooks/require_guides.py"

    def write(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode())
        return path

    def git(self, folder, *args):
        return subprocess.run(["git", *args], cwd=folder, check=True, capture_output=True, text=True, env=self.env).stdout

    def commit(self, folder):
        self.git(folder, "add", "-A")
        self.git(folder, "commit", "-qm", "c")

    def run_step(self, command, guide=A, commit="", ok=(0,)):
        """Fill in the words that SETUP.md says to replace, and run the command without a shell."""
        words = [re.sub(r'"', "", word) for word in command.split(" ")]
        values = {"CLONE": str(self.clone), "PROJECT": str(self.project), "GUIDE": guide, "COMMIT": commit}
        if "COPIED" in command:
            values["COPIED"] = self.copied(commit)
        words = [re.sub("CLONE|PROJECT|GUIDE|COMMIT|COPIED", lambda m: values[m[0]], word) for word in words]
        out = subprocess.run(words, cwd=self.tmp, capture_output=True, text=True, env=self.env)
        self.assertIn(out.returncode, ok, f"{words}: {out.stderr}")
        return out.stdout.strip()

    def copied(self, commit):
        """Where the guides are in that commit."""
        return f"{commit}:style-guides" if self.run_step(commands("See what the project has")[0], commit=commit) else commit

    def copy(self, guide=A):
        gone, *checkout = commands("Copy a guide")
        self.skills.mkdir(parents=True, exist_ok=True)
        record = self.skills / guide / ".copied-from"
        if record.is_file():
            for path in self.run_step(gone, guide, self.recorded(guide)).splitlines():
                (self.skills / path).unlink()
        for command in checkout:
            self.run_step(command, guide)
        self.write(record, f"Copied from ATDD-DEV/skills.\ncommit: {self.git(self.clone, 'rev-parse', 'HEAD')}")

    def recorded(self, guide):
        return re.search(r"^commit: (\w+)", (self.skills / guide / ".copied-from").read_text(), re.M)[1]

    def state(self, guide=A):
        """The table in SETUP.md."""
        read_tree, edited, added, outdated = commands("See what the project has")[1:5]
        commit = self.recorded(guide)
        self.run_step(read_tree, guide, commit)
        if self.run_step(edited, guide, commit) or self.run_step(added, guide, commit) != f"{guide}/.copied-from":
            return "edited"
        if not (self.guides / guide).is_dir():
            return "gone"
        return "outdated" if self.run_step(outdated, guide, commit) else "installed"

    def hook_state(self):
        now, latest, versions = (self.run_step(command) for command in commands("See what the project has")[5:])
        return "installed" if now == latest else "outdated" if now in versions else "edited"

    def files(self):
        return sorted(p.relative_to(self.skills).as_posix() for p in self.skills.rglob("*") if p.is_file())

    def change(self):
        """A newer version, without one of the files."""
        self.write(self.guides / A / "SKILL.md", "Two\n")
        (self.guides / A / "references/more.md").unlink()
        self.write(self.guides / A / "references/new.md", "New\n")
        self.commit(self.clone)

    def test_copy_takes_only_what_a_project_needs(self):
        self.write(self.guides / A / ".env", "SECRET=1\n")  # not in Git
        self.copy()
        self.assertEqual(self.files(), [f"{A}/.copied-from", f"{A}/SKILL.md", f"{A}/references/more.md"])
        self.assertEqual(self.state(), "installed")

    def test_outdated_then_updated(self):
        self.copy()
        self.copy(B)
        self.change()
        self.assertEqual((self.state(), self.state(B)), ("outdated", "installed"))
        self.copy()
        self.assertEqual(self.files()[:3], [f"{A}/.copied-from", f"{A}/SKILL.md", f"{A}/references/new.md"])
        self.assertEqual((self.state(), (self.skills / A / "SKILL.md").read_text()), ("installed", "Two\n"))

    def old_layout(self):
        """Every copy made up to v0.2.0 is from a commit with the guides in the top folder."""
        for guide in (A, B):
            self.git(self.clone, "mv", f"style-guides/{guide}", guide)
        self.commit(self.clone)
        for guide in (A, B):  # as the steps of v0.2.0 did it
            self.write(self.skills / guide / ".copied-from", f"Copied from ATDD-DEV/skills.\ncommit: {self.git(self.clone, 'rev-parse', 'HEAD')}")
            self.git(self.clone, f"--work-tree={self.skills}", "checkout", "HEAD", "--", guide, f":(exclude){guide}/evals", f":(exclude){guide}/tests")
        self.guides.mkdir(exist_ok=True)
        for guide in (A, B):
            self.git(self.clone, "mv", guide, f"style-guides/{guide}")
        self.commit(self.clone)

    def test_a_copy_from_before_the_guides_had_their_own_folder(self):
        self.old_layout()
        self.assertEqual((self.state(), self.state(B)), ("installed", "installed"))  # the move alone changes nothing
        self.change()
        self.assertEqual((self.state(), self.state(B)), ("outdated", "installed"))
        self.write(self.skills / B / "SKILL.md", "Ours\n")
        self.assertEqual(self.state(B), "edited")
        self.copy()
        self.assertEqual([f for f in self.files() if f.startswith(A)], [f"{A}/.copied-from", f"{A}/SKILL.md", f"{A}/references/new.md"])
        self.assertEqual((self.state(), (self.skills / A / "SKILL.md").read_text()), ("installed", "Two\n"))

    def test_every_kind_of_edit_is_seen_also_in_an_outdated_guide(self):
        for newer in (False, True):
            for edit in ("change", "add", "delete"):
                with self.subTest(edit=edit, newer=newer):
                    self.git(self.clone, "reset", "-q", "--hard")
                    self.copy()
                    if newer:
                        self.write(self.guides / A / "SKILL.md", f"{edit}\n")
                        self.commit(self.clone)
                    path = self.skills / A / ("ours.md" if edit == "add" else "SKILL.md")
                    path.unlink() if edit == "delete" else self.write(path, "Ours\n")
                    self.assertEqual(self.state(), "edited")
                    self.git(self.clone, "read-tree", "HEAD")
                    path.unlink(missing_ok=True)

    def test_scripts_keep_linux_line_endings_when_git_writes_windows_ones(self):
        with_scripts = {path.parents[1] for path in ROOT.glob("style-guides/*/scripts/*.sh")}
        rules, = {(guide / ".gitattributes").read_text(encoding="utf-8") for guide in with_scripts}  # the same in each
        self.env.update(GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="core.autocrlf", GIT_CONFIG_VALUE_0="true")
        script = f"{A}/scripts/x.sh"
        self.write(self.guides / script, "one\ntwo\n")
        self.commit(self.clone)
        self.copy()
        self.assertEqual((self.skills / script).read_bytes(), b"one\r\ntwo\r\n")  # an old copy, from before the fix
        self.write(self.guides / A / ".gitattributes", rules)
        self.commit(self.clone)
        self.assertEqual(self.state(), "outdated")
        self.copy()
        self.assertEqual(self.state(), "installed")
        self.commit(self.project)
        self.git(self.tmp, "clone", "-q", str(self.project), "teammate")
        for skills in (self.skills, self.tmp / "teammate/.claude/skills"):
            self.assertEqual((skills / script).read_bytes(), b"one\ntwo\n")

    def test_a_change_to_its_tests_only_is_not_outdated(self):
        self.copy()
        self.write(self.guides / A / "tests/test_x.py", "Two\n")
        self.commit(self.clone)
        self.assertEqual(self.state(), "installed")

    def test_a_guide_that_was_renamed(self):
        self.copy()
        (self.guides / A).rename(self.guides / "z-style-guide")
        self.commit(self.clone)
        self.assertEqual(self.state(), "gone")
        self.write(self.skills / A / "SKILL.md", "Ours\n")
        self.assertEqual(self.state(), "edited")

    def test_delete_refuses_what_is_not_committed(self):
        delete, = commands("Delete a guide")
        self.copy()
        self.copy(B)
        self.commit(self.project)
        self.write(self.skills / A / "SKILL.md", "Ours\n")
        self.run_step(delete, ok=(1,))
        self.assertTrue((self.skills / A / "references/more.md").is_file())
        self.git(self.project, "checkout", "-q", ".")
        self.run_step(delete)
        self.assertEqual(sorted(p.name for p in self.skills.iterdir()), [B])

    def test_the_hook(self):
        copy = commands("Copy the hook")
        (self.project / ".claude").mkdir()
        for command in copy:
            self.run_step(command)
        self.assertEqual((self.hook.read_text(), self.hook_state()), ("hook 1\n", "installed"))
        # Git can take the old copy for the new one, and leave it, when both have the same size and time. On Windows that happened
        # by chance (all in one second). With this setting Git looks at nothing else, so it happens every time, on every system.
        self.env.update(GIT_CONFIG_COUNT="1", GIT_CONFIG_KEY_0="core.checkStat", GIT_CONFIG_VALUE_0="minimal")
        for path in (self.hook, self.write(self.clone / "hooks/require_guides.py", "hook 2\n")):
            os.utime(path, (1_700_000_000, 1_700_000_000))
        self.commit(self.clone)
        self.assertEqual(self.hook_state(), "outdated")
        for command in copy:
            self.run_step(command)
        self.assertEqual(self.hook.read_text(), "hook 2\n")
        self.write(self.hook, "mine\n")
        self.assertEqual(self.hook_state(), "edited")

    def test_the_files_where_a_folder_can_have_its_own_line(self):
        for name in ("spikes/CLAUDE.md", "a/b/AGENTS.md", "a/MYCLAUDE.md", "node_modules/x/CLAUDE.md"):
            self.write(self.project / name, "x\n")
        self.write(self.project / ".gitignore", "node_modules/\n")
        listed, = commands("The line that names the guides")
        self.assertEqual(sorted(self.run_step(listed).splitlines()), ["a/b/AGENTS.md", "spikes/CLAUDE.md"])

    def test_what_the_project_ignores_is_seen(self):
        ignored, = commands("Set up a project")
        self.assertEqual(self.run_step(ignored, ok=(1,)), "")
        self.write(self.project / ".gitignore", ".claude/\n")
        self.assertEqual(len(self.run_step(ignored).splitlines()), 3)
        self.write(self.project / ".gitignore", "references/\n")
        self.copy()
        self.assertIn(f"!! .claude/skills/{A}/references/", self.run_step(commands("Finish")[0]))

    def test_uncommitted_changes_are_seen(self):
        changes, = commands("Before you start")
        self.assertEqual(self.run_step(changes), "")
        self.write(self.project / ".claude/settings.local.json", "{}")
        self.write(self.project / "app.py", "x")
        self.assertEqual(self.run_step(changes), "")
        self.write(self.project / "CLAUDE.md", "# Mine\n")
        self.assertIn("CLAUDE.md", self.run_step(changes))


if __name__ == "__main__":
    unittest.main()
