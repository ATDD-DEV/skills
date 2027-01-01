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


class Base(unittest.TestCase):
    newest = "HEAD:style-guides"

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

    def run_step(self, command, guide=A, commit="", ok=(0,), **more):
        """Fill in the words that SETUP.md says to replace, and run the command without a shell."""
        words = [re.sub(r'"', "", word) for word in command.split(" ")]
        values = {"CLONE": str(self.clone), "PROJECT": str(self.project), "GUIDE": guide, "COMMIT": commit, "NEWEST": self.newest, **more}
        if "COPIED" in command and "COPIED" not in more:
            values["COPIED"] = self.copied(commit)
        words = [re.sub("|".join(values), lambda m: values[m[0]], word) for word in words]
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


class TestSteps(Base):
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


class TestFromSomewhereElse(Base):
    """A guide from a repository of somebody else, or from a folder."""

    def setUp(self):
        super().setUp()
        self.theirs, self.got = self.tmp / "their guides", self.tmp / "their clone"
        self.theirs.mkdir()
        self.git(self.theirs, "init", "-q", "-b", "trunk")
        self.folder("team/skills")

    def folder(self, name):
        """Where the guides are in the other repository."""
        for file in ("SKILL.md", "scripts/run.sh", "evals/evals.json", "tests/test_x.py"):
            self.write(self.theirs / name / A / file, "One\n")
        (self.theirs / name / A / "scripts/run.sh").chmod(0o755)  # Git on Windows doesn't see this, so it is told below
        self.git(self.theirs, "add", "-A")
        self.git(self.theirs, "update-index", "--chmod=+x", f"{name}/{A}/scripts/run.sh")
        self.git(self.theirs, "commit", "-qm", "c")

    def get(self, ref=None):
        """Clone it, and return the folders of the guides in it."""
        if self.got.exists():
            self.got.rename(self.tmp / f"old clone {len(list(self.tmp.iterdir()))}")
        clone, read_tree, find = commands("Get a repository with guides")
        self.run_step(clone.replace("--no-checkout", f"--no-checkout --branch {ref}") if ref else clone, **self.place(), ADDRESS=self.theirs.as_uri())
        self.run_step(read_tree, **self.place())
        found = self.run_step(find, **self.place()).splitlines()
        folders = {path.rsplit(f"{A}/SKILL.md", 1)[0].rstrip("/") for path in found}
        self.newest = f"HEAD:{min(folders)}"
        return folders

    def place(self, **more):
        return {"CLONE": str(self.got), **more}

    def copy_it(self, guide=A):
        _, *checkout = commands("Copy a guide")
        self.skills.mkdir(parents=True, exist_ok=True)
        for command in checkout:
            self.run_step(command, guide, **self.place())
        commit, folder = self.git(self.got, "rev-parse", "HEAD").strip(), self.newest.split(":")[1] or "."
        self.write(self.skills / guide / ".copied-from", f"Copied.\ncommit: {commit}\nsource: {self.theirs.as_uri()}\nfolder: {folder}\n")

    def state_of_it(self, guide=A):
        text = (self.skills / guide / ".copied-from").read_text()
        commit, folder = (re.search(rf"^{key}: (.+)$", text, re.M)[1] for key in ("commit", "folder"))
        here = self.place(COPIED=f"{commit}:{'' if folder == '.' else folder}")
        read_tree, edited, added, outdated = commands("See what the project has")[1:5]
        self.run_step(read_tree, guide, **here)
        if self.run_step(edited, guide, **here) or self.run_step(added, guide, **here) != f"{guide}/.copied-from":
            return "edited"
        return "outdated" if self.run_step(outdated, guide, **here) else "installed"

    def test_from_a_repository(self):
        self.assertEqual(self.get(), {"team/skills"})
        self.copy_it()
        self.assertEqual(self.files(), [f"{A}/.copied-from", f"{A}/SKILL.md", f"{A}/scripts/run.sh"])
        self.assertEqual(self.state_of_it(), "installed")
        self.write(self.theirs / f"team/skills/{A}/SKILL.md", "Two\n")
        self.commit(self.theirs)
        self.get()
        self.assertEqual(self.state_of_it(), "outdated")
        self.copy_it()
        self.assertEqual((self.state_of_it(), (self.skills / A / "SKILL.md").read_text()), ("installed", "Two\n"))
        self.write(self.skills / A / "SKILL.md", "Ours\n")
        self.assertEqual(self.state_of_it(), "edited")

    def test_the_guides_moved_to_another_folder(self):
        self.get()
        self.copy_it()
        self.git(self.theirs, "mv", f"team/skills/{A}", A)
        self.commit(self.theirs)
        self.assertEqual((self.get(), self.newest), ({""}, "HEAD:"))  # now in the top folder
        self.assertEqual(self.state_of_it(), "installed")
        self.copy_it()
        self.assertEqual(self.state_of_it(), "installed")

    def test_a_tag_stays_the_same_version(self):
        self.git(self.theirs, "tag", "v1")
        self.write(self.theirs / f"team/skills/{A}/SKILL.md", "Two\n")
        self.commit(self.theirs)
        self.get(ref="v1")
        self.copy_it()
        self.assertEqual((self.state_of_it(), (self.skills / A / "SKILL.md").read_text()), ("installed", "One\n"))

    def test_the_clone_writes_no_file_of_the_other_repository(self):
        self.get()
        self.assertEqual([p.name for p in self.got.iterdir()], [".git"])

    def test_the_check_shows_every_file_and_every_link(self):
        target = self.write(self.tmp / "target", "../../../secret")
        blob = self.git(self.theirs, "hash-object", "-w", str(target)).strip()
        self.git(self.theirs, "update-index", "--add", "--cacheinfo", f"120000,{blob},team/skills/{A}/link.md")
        self.git(self.theirs, "commit", "-qm", "link")
        self.get()
        listed, show, diff = commands("Check a guide from somewhere else")
        lines = self.run_step(listed, **self.place()).splitlines()
        self.assertEqual([line.split("\t")[1] for line in lines if line.startswith("120000")], [f"{A}/link.md"])
        self.assertIn(f"{A}/scripts/run.sh", "".join(lines))
        skill = next(line for line in lines if line.endswith("SKILL.md")).split()[2]
        self.assertEqual(self.run_step(show, **self.place(BLOB=skill)), "One")
        old = self.git(self.got, "rev-parse", "HEAD~1").strip()
        self.assertIn("link.md", self.run_step(diff, **self.place(COPIED=f"{old}:team/skills")))

    def from_folder(self, parent):
        """Make a clone from the folder, copy the guide, and return its fingerprint."""
        if self.got.exists():
            self.got.rename(self.tmp / f"old clone {len(list(self.tmp.iterdir()))}")
        init, add, write_tree = commands("Get a folder with guides")
        for command in (init, add):
            self.run_step(command, **self.place(PARENT=str(parent)))
        self.newest = self.run_step(write_tree, **self.place())
        _, *checkout = commands("Copy a guide")
        self.skills.mkdir(parents=True, exist_ok=True)
        for command in checkout:
            self.run_step(command, **self.place())
        self.write(self.skills / A / ".copied-from", "Copied.\nsource: folder\n")
        return self.fingerprint()

    def fingerprint(self):
        return [self.run_step(command) for command in commands("The fingerprint of a copy")][-1]

    def test_from_a_folder(self):
        for parent in (self.tmp / "no repository", self.theirs / "team/skills"):
            with self.subTest(parent.name):
                for name in ("SKILL.md", "scripts/run.sh", "evals/evals.json", "secret.txt"):
                    self.write(parent / A / name, "One\n")
                self.write(parent / ".gitignore", "secret.txt\n")
                before = self.from_folder(parent)
                self.assertEqual(self.files(), [f"{A}/.copied-from", f"{A}/SKILL.md", f"{A}/scripts/run.sh"])
                self.assertEqual(self.fingerprint(), before)
                for name, text in (("SKILL.md", "Ours\n"), ("new.md", "Ours\n")):
                    path = self.skills / A / name
                    old = path.read_bytes() if path.exists() else None
                    self.write(path, text)
                    self.assertNotEqual(self.fingerprint(), before, name)
                    path.write_bytes(old) if old else path.unlink()
                self.assertEqual(self.fingerprint(), before)

    def test_the_fingerprint_is_the_same_on_every_computer(self):
        self.write(self.tmp / "folder" / A / "SKILL.md", "One\nTwo\n")
        before = self.from_folder(self.tmp / "folder")
        self.write(self.skills / A / "SKILL.md", "One\r\nTwo\r\n")
        self.assertEqual(self.fingerprint(), before)
        if os.name != "nt":
            (self.skills / A / "SKILL.md").chmod(0o755)
            self.assertEqual(self.fingerprint(), before)

    def test_a_folder_that_is_a_repository_itself_shows_up_in_the_check(self):
        """Git would take it for a submodule, and copy nothing."""
        guide = self.write(self.tmp / "folder" / A / "SKILL.md", "One\n").parent
        self.git(guide, "init", "-q")
        self.commit(guide)
        init, add, write_tree = commands("Get a folder with guides")
        for command in (init, add):
            self.run_step(command, **self.place(PARENT=str(guide.parent)))
        self.newest = self.run_step(write_tree, **self.place())
        self.assertTrue(self.run_step(commands("Check a guide from somewhere else")[0], **self.place()).startswith("160000"))


if __name__ == "__main__":
    unittest.main()
