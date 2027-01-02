#!/usr/bin/env python3
"""Regression tests for the scripts (triage, install_hooks), the hooks and the eval fixtures.

Run:  python3 -I tests/test_scripts.py
Each test builds a throwaway project in a temp dir; nothing in the repo is touched.
"""
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
# On Windows, plain "bash" starts the one of WSL. The scripts are for Git Bash, which comes with Git.
BASH = "bash" if os.name != "nt" else str(Path(subprocess.check_output(["git", "--exec-path"], text=True).strip()).parents[2] / "bin/bash.exe")


def run(cmd, cwd):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def git(cwd, *args):
    r = run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *args], cwd)
    assert r.returncode == 0, r.stderr
    return r


def triage(d):
    return run([BASH, str(SCRIPTS / "triage.sh"), str(d)], d)


def install_hooks(d, *args):
    return run([BASH, str(SCRIPTS / "install_hooks.sh"), str(d), *args], d)


def try_git(cwd, *args, env=None):
    e = dict(os.environ, **(env or {}))
    return subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *args],
                          cwd=cwd, capture_output=True, text=True, env=e)


class Project(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.d = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def write(self, name, text):
        (self.d / name).write_text(text, encoding="utf-8")

    def clone_with_origin(self):
        """A bare 'origin' with one commit on main, and a clone of it in self.d / 'work'."""
        origin, work = self.d / "origin.git", self.d / "work"
        git(self.d, "init", "-q", "--bare", "-b", "main", str(origin))
        git(self.d, "clone", "-q", str(origin), str(work))
        git(work, "switch", "-qc", "main")
        (work / "README.md").write_text("x\n", encoding="utf-8")
        git(work, "add", "README.md")
        git(work, "commit", "-qm", "x")
        git(work, "push", "-q", "-u", "origin", "main")
        git(work, "remote", "set-head", "origin", "main")
        return work


class TestTriage(Project):
    def test_not_a_repo(self):
        r = triage(self.d)
        self.assertEqual(r.returncode, 2)
        self.assertIn("NOT A GIT REPO", r.stdout)

    def test_clean_tree_on_branch(self):
        git(self.d, "init", "-q", "-b", "main")
        git(self.d, "commit", "-q", "--allow-empty", "-m", "x")
        r = triage(self.d)
        self.assertIn("branch:  main", r.stdout)
        self.assertIn("clean", r.stdout)

    def test_detached_head_is_reported(self):
        # regression: used to print an empty branch name
        git(self.d, "init", "-q", "-b", "main")
        git(self.d, "commit", "-q", "--allow-empty", "-m", "x")
        git(self.d, "checkout", "-q", "--detach")
        self.assertIn("DETACHED@", triage(self.d).stdout)

    def test_dirty_tree_grouped_by_area(self):
        git(self.d, "init", "-q", "-b", "main")
        git(self.d, "commit", "-q", "--allow-empty", "-m", "x")
        (self.d / "app").mkdir()
        (self.d / "app" / "a.py").write_text("1")
        (self.d / "docs").mkdir()
        (self.d / "docs" / "b.md").write_text("1")
        out = triage(self.d).stdout
        self.assertIn("2 changed paths", out)
        self.assertIn("app/", out)
        self.assertIn("docs/", out)

    def test_unmerged_branch_listed(self):
        git(self.d, "init", "-q", "-b", "main")
        git(self.d, "commit", "-q", "--allow-empty", "-m", "x")
        git(self.d, "switch", "-qc", "fix/BUG-1-x")
        git(self.d, "commit", "-q", "--allow-empty", "-m", "wip")
        git(self.d, "switch", "-q", "main")
        self.assertIn("fix/BUG-1-x", triage(self.d).stdout)

    def test_old_branch_flagged(self):
        git(self.d, "init", "-q", "-b", "main")
        git(self.d, "commit", "-q", "--allow-empty", "-m", "x")
        for name, date in (("fix/1-old", "2020-01-01T00:00:00Z"), ("fix/2-new", None)):
            git(self.d, "switch", "-qc", name, "main")
            r = try_git(self.d, "commit", "-q", "--allow-empty", "-m", "w", env={"GIT_COMMITTER_DATE": date} if date else {})
            self.assertEqual(r.returncode, 0, r.stderr)
        lines = {l.split()[0]: l for l in triage(self.d).stdout.splitlines() if l.startswith("fix/")}
        self.assertIn("older than a week", lines["fix/1-old"])
        self.assertNotIn("older than a week", lines["fix/2-new"])

    def test_runs_nothing_from_the_repository(self):
        # Bash evaluates a word in $(( )): "tracker" there runs what CLAUDE.md put in that variable (#18)
        origin, ran = self.d / "o", self.d / "RAN"
        git(self.d, "init", "-q", "-b", "main", str(origin))
        (origin / "CLAUDE.md").write_text(f"- Tasks: n[$(touch {ran.as_posix()})]\n", encoding="utf-8")
        git(origin, "add", "CLAUDE.md")
        git(origin, "commit", "-qm", "x")
        tree = git(origin, "rev-parse", "HEAD^{tree}").stdout.strip()
        no_date = subprocess.run(["git", "hash-object", "-t", "commit", "-w", "--stdin", "--literally"], cwd=origin,
                                 input=f"tree {tree}\n\ntracker\n".encode(), capture_output=True, check=True).stdout
        (origin / ".git/refs/heads/no-date").write_bytes(no_date)
        for n, branch in enumerate(("tracker", "no-date", *([] if os.name == "nt" else ["x|tracker"]))):  # no | in a name on Windows
            with self.subTest(branch):
                ran.unlink(missing_ok=True)
                git(origin, "symbolic-ref", "HEAD", f"refs/heads/{branch}")
                if branch != "no-date":
                    git(origin, "commit", "-q", "--allow-empty", "-m", "tracker")
                clone = self.d / f"c{n}"
                git(self.d, "clone", "-q", str(origin), str(clone))
                git(clone, "remote", "set-head", "origin", "main")
                out = triage(clone).stdout
                self.assertFalse(ran.exists())
                self.assertRegex(out, rf"(?m)^{re.escape(branch)} +\+1 ")

    def test_never_modifies_repo(self):
        git(self.d, "init", "-q", "-b", "main")
        git(self.d, "commit", "-q", "--allow-empty", "-m", "x")
        (self.d / "f").write_text("1")
        before = git(self.d, "status", "--porcelain").stdout
        triage(self.d)
        self.assertEqual(before, git(self.d, "status", "--porcelain").stdout)


class TestBranchCheck(Project):
    def setUp(self):
        super().setUp()
        self.work = self.clone_with_origin()

    def branch(self, name, *commits, files=("README.md",)):
        """A branch from origin/main with these commits, each of which changes the files."""
        git(self.work, "switch", "-q", "-C", name, "--no-track", "origin/main")
        for message in commits:
            for file in files:
                path = self.work / file
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("a", encoding="utf-8") as f:
                    f.write("x\n")
            git(self.work, "add", "-A")
            git(self.work, "commit", "-qm", message)

    def on_main(self, **files):
        git(self.work, "switch", "-q", "main")
        for name, text in files.items():
            (self.work / f"{name}.md").write_text(text, encoding="utf-8")
        git(self.work, "add", "-A")
        git(self.work, "commit", "-qm", "chore: prepare")
        git(self.work, "push", "-q", "origin", "main")

    def check(self, *args, code=0):
        r = run([BASH, str(SCRIPTS / "branch_check.sh"), *args, str(self.work)], self.d)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def found(self, *args, code=0):
        """What it says, without the last line, which counts."""
        return self.check(*args, code=code).splitlines()[:-1]

    def test_nothing_to_say(self):
        for branch, message in (("fix/42-export-timeout", "fix(export): stop timing out\n\nWhy.\n\nRefs: #42\n\nCo-Authored-By: a <a@example.com>"),
                                ("feat/PROJ-7-login", "feat!: log in\n\nRefs: #41, PROJ-7"), ("chore/typos", "chore: fix typos"),
                                ("docs/readme", "docs: say how"), ("release/1.5", "chore(release): prepare 1.5.0")):
            with self.subTest(branch):
                self.branch(branch, message)
                self.assertEqual(self.found("--title", message.splitlines()[0]), [])

    def test_the_branch_name(self):
        for branch in ("my-work", "feature/42-login", "fix/", "Fix/42-x"):
            if branch != "fix/":  # Git doesn't allow it either, but a CI can pass anything
                self.branch(branch, "fix: x\n\nRefs: #42")
            with self.subTest(branch):
                self.assertIn("name it <type>/<ID>-<slug>", "".join(self.found("--branch", branch, code=1)))

    def test_work_on_main(self):
        git(self.work, "commit", "-q", "--allow-empty", "-m", "fix: x")
        self.assertIn("you are on main", "".join(self.found(code=1)))

    def test_no_id_is_a_warning(self):
        self.branch("fix/export-timeout", "fix: stop timing out")
        line, = self.found()
        self.assertIn("has no task ID", line)

    def test_each_commit_without_refs_is_named(self):
        self.branch("fix/42-x", "fix: a\n\nRefs: #42", "fix: b", "test: c\n\nIt says Refs: #42 in a sentence")
        short = git(self.work, "log", "-2", "--format=%h").stdout.split()
        lines = self.found(code=1)
        self.assertEqual([line.split(":")[0] for line in lines], [f"ERROR commit {h}" for h in short])

    def test_other_links_to_the_task_are_warnings(self):
        self.branch("fix/42-x", "fix: a\n\nFixes #42", "fix: b\n\nRefs: #421")
        other, fixes = self.found()
        self.assertIn("don't name 42", other)
        self.assertIn('it says "Fixes #42"', fixes)

    def test_titles(self):
        self.branch("chore/x", "Update things", 'Revert "feat: x"', "fix:no space", "chore: " + "x" * 70)
        long, no_space, plain = self.found(code=1)
        self.assertIn("warn  commit", long)
        self.assertIn('"fix:no space" has no type', no_space)
        self.assertIn('"Update things" has no type', plain)
        self.branch("chore/y", "chore: y")
        self.assertIn('ERROR request: "Add y"', self.found("--title", "Add y", code=1)[0])
        self.assertEqual(len(self.found("--title", "", code=1)), 1)

    def test_merge_commits_do_not_count(self):
        self.branch("fix/42-x", "fix: a\n\nRefs: #42")
        self.on_main(OTHER="x")
        git(self.work, "switch", "-q", "fix/42-x")
        git(self.work, "merge", "-q", "--no-ff", "-m", "Merge main", "origin/main")
        self.assertEqual(self.found(), [])

    def test_the_project_has_its_own_forms(self):
        self.on_main(CLAUDE="## Workflow\n- Branches: `^PROJ-[0-9]+-[a-z-]+$`  <!-- x -->\n- Titles: `^[A-Z]`\n")
        self.branch("PROJ-7-log-in", "Log in\n\nRefs: PROJ-7")
        self.assertEqual(self.found("--title", "Log in"), [])
        self.branch("fix/42-x", "fix: a\n\nRefs: #42")
        name, title = self.found(code=1)
        self.assertIn("the project's form is ^PROJ-[0-9]+-[a-z-]+$", name)
        self.assertIn("the project's form, ^[A-Z]", title)

    def test_any_means_no_check(self):
        self.on_main(AGENTS="- Branches: any\n- Titles: `any`\n")
        self.branch("my_work", "Did things")
        self.assertEqual(self.found("--title", "Whatever"), [])

    def test_a_sentence_is_not_a_form(self):
        self.on_main(CLAUDE="- Branches: one for each task\n- Titles: short, and any language is fine\n")
        self.branch("my_work", "Did things")
        self.assertEqual(len(self.found(code=1)), 2)

    def test_a_form_that_is_no_regular_expression(self):
        self.on_main(CLAUDE="- Titles: `(`\n")
        self.branch("chore/x", "chore: x")
        self.assertIn("not a regular expression", self.check(code=2))

    def test_code_without_a_changelog_is_a_warning(self):
        def warned(*files, branch="fix/42-x"):
            self.branch(branch, "fix: a\n\nRefs: #42", files=files)
            return any("the changelog did not" in line for line in self.found())
        self.assertFalse(warned("app.py"), "there is no changelog")
        (self.work / "changelog-tools").mkdir()
        self.assertFalse(warned("changelog-tools/a.py"), "a folder is no changelog")
        self.on_main(CHANGELOG="# Changelog\n")
        self.assertTrue(warned("app.py"))
        self.assertTrue(warned("changelog-tools/a.py"))
        self.assertFalse(warned("app.py", "CHANGELOG.md"))
        self.assertFalse(warned("docs/a.md", "tests/test_a.py", "app/test_b.py"))
        self.assertFalse(warned("app.py", branch="chore/42-x"))

    def test_it_could_not_check(self):
        self.branch("fix/42-x", "fix: a\n\nRefs: #42")
        self.assertIn("can't find the branch to compare with: origin/nope", self.check("--base", "origin/nope", code=2))
        git(self.work, "switch", "-q", "--detach")
        self.assertIn("name it with --branch", self.check(code=2))
        self.assertEqual(self.found("--branch", "fix/42-x"), [])
        self.assertEqual(run([BASH, str(SCRIPTS / "branch_check.sh"), str(self.d)], self.d).returncode, 2)
        for wrong in (["--title"], ["--nope"], ["--base", "--output=x"]):
            self.assertEqual(run([BASH, str(SCRIPTS / "branch_check.sh"), *wrong], self.work).returncode, 64, wrong)

    def test_runs_and_changes_nothing(self):
        """Names, titles and CLAUDE.md can come from someone else."""
        trap = "$(touch${IFS}RAN)`touch${IFS}RAN`"
        self.on_main(CLAUDE="- Titles: `a[$(touch RAN)]`\n- Branches: `x[$(touch RAN)]|n[$(touch RAN)]`\n")
        self.branch("fix/42-x", f"{trap} \x1b[2J\n\nRefs: {trap}")
        before = git(self.work, "status", "--porcelain=v2", "--branch").stdout
        out = self.check("--branch", f"fix/42-{trap}", "--title", f"{trap}\x1b]0;x\x07", code=1)
        self.assertNotIn("\x1b", out)
        self.assertEqual(list(self.d.rglob("RAN")), [])
        self.assertEqual(git(self.work, "status", "--porcelain=v2", "--branch").stdout, before)


class TestHooks(Project):
    def setUp(self):
        super().setUp()
        self.work = self.clone_with_origin()
        r = install_hooks(self.work)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_commit_on_main_refused(self):
        r = try_git(self.work, "commit", "--allow-empty", "-m", "y")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Refused", r.stderr)

    def test_commit_on_task_branch_allowed(self):
        git(self.work, "switch", "-qc", "fix/BUG-2-x", "--no-track", "origin/main")
        self.assertEqual(try_git(self.work, "commit", "--allow-empty", "-m", "y").returncode, 0)

    def test_allow_main_lets_one_command_through(self):
        r = try_git(self.work, "commit", "--allow-empty", "-m", "y", env={"ALLOW_MAIN": "1"})
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_merge_commit_on_main_refused(self):
        git(self.work, "switch", "-qc", "fix/BUG-2-x")
        git(self.work, "commit", "-q", "--allow-empty", "-m", "y")
        git(self.work, "switch", "-q", "main")
        r = try_git(self.work, "merge", "--no-ff", "--no-edit", "fix/BUG-2-x")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Refused", r.stderr)

    def test_fast_forward_pull_allowed(self):
        # origin/main moves on through another clone (a merged PR); local main fast-forwards to it
        other = self.d / "other"
        git(self.d, "clone", "-q", str(self.d / "origin.git"), str(other))
        git(other, "commit", "-q", "--allow-empty", "-m", "merged elsewhere")
        git(other, "push", "-q", "origin", "main")
        r = try_git(self.work, "pull", "-q", "--ff-only")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("merged elsewhere", git(self.work, "log", "-1", "--format=%s").stdout)

    def test_push_to_main_refused_branch_and_tag_allowed(self):
        git(self.work, "switch", "-qc", "fix/BUG-2-x")
        git(self.work, "commit", "-q", "--allow-empty", "-m", "y")
        r = try_git(self.work, "push", "origin", "fix/BUG-2-x:main")
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("Refused", r.stderr)
        self.assertEqual(try_git(self.work, "push", "-q", "origin", "fix/BUG-2-x").returncode, 0)
        git(self.work, "tag", "v0.1.0")
        self.assertEqual(try_git(self.work, "push", "-q", "origin", "v0.1.0").returncode, 0)

    def stray(self):
        """A commit on a task branch, with main checked out."""
        git(self.work, "switch", "-qc", "fix/2-x", "--no-track", "origin/main")
        (self.work / "new.txt").write_text("n\n")
        git(self.work, "add", "new.txt")
        git(self.work, "commit", "-qm", "y")
        git(self.work, "switch", "-q", "main")

    def assertMainRefuses(self, *args):
        r = try_git(self.work, *args)
        self.assertNotEqual(r.returncode, 0, args)
        self.assertIn("Refused", r.stderr)
        heads = git(self.work, "rev-parse", "main", "origin/main").stdout.split()
        self.assertEqual(heads[0], heads[1])

    def test_cherry_pick_onto_main_refused(self):
        self.stray()
        self.assertMainRefuses("cherry-pick", "fix/2-x")

    def test_fast_forward_merge_of_a_branch_refused(self):
        self.stray()
        self.assertMainRefuses("merge", "fix/2-x")
        git(self.work, "reset", "-q", "--merge")            # the documented clean-up
        self.assertEqual(git(self.work, "status", "--porcelain").stdout, "")

    def test_revert_on_main_refused(self):
        self.assertMainRefuses("revert", "--no-edit", "HEAD")

    def test_moving_main_with_branch_force_refused(self):
        self.stray()
        git(self.work, "switch", "-q", "--detach")
        self.assertMainRefuses("branch", "-f", "main", "fix/2-x")

    def test_stray_commits_can_be_moved_off_main(self):
        # the documented repair must work with the hooks on
        try_git(self.work, "commit", "--allow-empty", "-m", "stray", env={"ALLOW_MAIN": "1"})
        git(self.work, "branch", "fix/2-x")
        git(self.work, "reset", "-q", "--keep", "origin/main")
        self.assertEqual(git(self.work, "rev-list", "--count", "main..fix/2-x").stdout.strip(), "1")

    def test_rebase_of_a_task_branch_allowed(self):
        self.stray()
        git(self.work, "switch", "-q", "fix/2-x")
        self.assertEqual(try_git(self.work, "rebase", "-q", "--force-rebase", "origin/main").returncode, 0)

    def test_fork_can_pull_main_from_upstream(self):
        up = self.d / "upstream.git"
        git(self.d, "clone", "-q", "--bare", str(self.d / "origin.git"), str(up))
        other = self.d / "other"
        git(self.d, "clone", "-q", str(up), str(other))
        git(other, "commit", "-q", "--allow-empty", "-m", "upstream work")
        git(other, "push", "-q", "origin", "main")
        git(self.work, "remote", "add", "upstream", str(up))
        r = try_git(self.work, "pull", "-q", "--ff-only", "upstream", "main")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_default_branch_with_another_name_is_covered(self):
        origin, work = self.d / "o2.git", self.d / "w2"
        git(self.d, "init", "-q", "--bare", "-b", "trunk", str(origin))
        git(self.d, "clone", "-q", str(origin), str(work))
        git(work, "switch", "-qC", "trunk")
        git(work, "commit", "-q", "--allow-empty", "-m", "x")
        git(work, "push", "-q", "-u", "origin", "trunk")
        git(work, "remote", "set-head", "origin", "trunk")
        self.assertEqual(install_hooks(work).returncode, 0)
        self.assertNotEqual(try_git(work, "commit", "--allow-empty", "-m", "y").returncode, 0)

    def test_no_remote_can_merge_and_first_push_works(self):
        work = self.d / "local"
        git(self.d, "init", "-q", "-b", "main", str(work))
        self.assertEqual(install_hooks(work).returncode, 0)
        git(work, "commit", "-q", "--allow-empty", "-m", "x")
        git(work, "switch", "-qc", "fix/2-x")
        git(work, "commit", "-q", "--allow-empty", "-m", "y")
        git(work, "switch", "-q", "main")
        git(work, "merge", "-q", "--no-ff", "--no-edit", "fix/2-x")
        git(self.d, "init", "-q", "--bare", "-b", "main", str(self.d / "empty.git"))
        git(work, "remote", "add", "origin", str(self.d / "empty.git"))
        r = try_git(work, "push", "-q", "-u", "origin", "main")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_hooks_of_older_versions_are_removed_but_not_foreign_ones(self):
        hooks = self.work / ".git" / "hooks"
        (hooks / "pre-commit").write_text("#!/bin/sh\n# dz-protect-main\nexit 1\n")
        (hooks / "pre-merge-commit").write_text("#!/bin/sh\n# mine\n")
        self.assertEqual(install_hooks(self.work).returncode, 0)
        self.assertFalse((hooks / "pre-commit").exists())
        self.assertTrue((hooks / "pre-merge-commit").exists())

    def test_foreign_hook_kept_unless_force(self):
        hook = self.work / ".git" / "hooks" / "pre-push"
        hook.write_text("#!/bin/sh\nexit 0\n")
        r = install_hooks(self.work)
        self.assertEqual(r.returncode, 1)
        self.assertIn("SKIPPED   pre-push", r.stdout)
        self.assertNotIn("dz-protect-main", hook.read_text())
        self.assertEqual(install_hooks(self.work, "--force").returncode, 0)
        self.assertIn("dz-protect-main", hook.read_text())
        self.assertTrue(list(hook.parent.glob("pre-push.bak-*")))

    def test_reinstall_is_idempotent(self):
        self.assertEqual(install_hooks(self.work).returncode, 0)


class TestHooksFolder(Project):
    """core.hooksPath can point to one folder for many repositories. A hook there works in all of them (#75)."""

    def setUp(self):
        super().setUp()
        config = mock.patch.dict(os.environ, GIT_CONFIG_GLOBAL=str(self.d / "gitconfig"))
        config.start()
        self.addCleanup(config.stop)
        self.repo, self.shared = self.d / "a", self.d / "shared"
        git(self.d, "init", "-q", str(self.repo))

    def for_all_repositories(self, path):
        git(self.d, "config", "--global", "core.hooksPath", path)

    def assertRefused(self, r, folder):
        self.assertEqual(r.returncode, 4, r.stdout + r.stderr)
        self.assertIn("other repositories", r.stderr)
        self.assertIn("--shared", r.stderr)
        self.assertEqual(list(folder.glob("*")), [])

    def test_shared_folder_is_left_alone(self):
        self.for_all_repositories(self.shared.as_posix())
        self.assertRefused(install_hooks(self.repo), self.shared)
        self.assertFalse(self.shared.exists())
        self.shared.mkdir()
        self.assertRefused(install_hooks(self.repo), self.shared)

    def test_force_is_not_a_yes_to_the_shared_folder(self):
        self.shared.mkdir()
        self.for_all_repositories(self.shared.as_posix())
        self.assertRefused(install_hooks(self.repo, "--force"), self.shared)

    def test_shared_folder_inside_this_repository(self):
        folder = self.repo / "hooks"
        folder.mkdir()
        self.for_all_repositories(folder.as_posix())
        self.assertRefused(install_hooks(self.repo), folder)

    def test_folder_outside_that_only_this_repository_names(self):
        self.shared.mkdir()
        for path in (self.shared.as_posix(), "../shared"):
            git(self.repo, "config", "core.hooksPath", path)
            self.assertRefused(install_hooks(self.repo), self.shared)

    def test_shared_installs_after_a_yes(self):
        self.for_all_repositories(self.shared.as_posix())
        r = install_hooks(self.repo, "--shared")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(sorted(h.name for h in self.shared.iterdir()), ["pre-push", "reference-transaction"])

    def test_own_folder_needs_no_yes(self):
        """A relative path is another folder in each repository, also when it is set for all of them."""
        self.for_all_repositories(".githooks")
        (self.repo / "sub").mkdir()
        self.assertEqual(install_hooks(self.repo / "sub").returncode, 0)
        self.assertTrue((self.repo / ".githooks/pre-push").is_file())

    def test_the_way_out_it_names_works(self):
        self.for_all_repositories(self.shared.as_posix())
        said = install_hooks(self.repo).stderr
        command = re.search(r"git config core\.hooksPath .*", said)
        self.assertIsNotNone(command, said)
        self.assertEqual(run([BASH, "-c", command[0]], self.repo).returncode, 0)
        self.assertEqual(install_hooks(self.repo).returncode, 0)
        self.assertTrue((self.repo / ".git/hooks/pre-push").is_file())
        self.assertFalse(self.shared.exists())

    def test_worktree_uses_the_folder_of_its_repository(self):
        git(self.repo, "commit", "-q", "--allow-empty", "-m", "x")
        git(self.repo, "worktree", "add", "-q", str(self.d / "tree"))
        self.assertEqual(install_hooks(self.d / "tree").returncode, 0)
        self.assertTrue((self.repo / ".git/hooks/pre-push").is_file())


class TestTriageAgainstOrigin(Project):
    def test_main_ahead_of_origin_flagged(self):
        work = self.clone_with_origin()
        git(work, "commit", "-q", "--allow-empty", "-m", "stray")
        out = triage(work).stdout
        self.assertIn("ahead 1, behind 0", out)
        self.assertIn("!! local main has 1 commit(s)", out)

    def test_hooks_reported(self):
        work = self.clone_with_origin()
        self.assertIn("protect-main NOT installed", triage(work).stdout)
        install_hooks(work)
        self.assertIn("protect-main installed", triage(work).stdout)

    def test_outdated_hooks_reported(self):
        work = self.clone_with_origin()
        (work / ".git" / "hooks" / "pre-commit").write_text("# dz-protect-main\n")
        self.assertIn("protect-main OUTDATED", triage(work).stdout)

    def test_remote_host_shown_without_credentials(self):
        work = self.clone_with_origin()
        for url in ("https://user:s3cr3t@git.example.com/a/b.git", "https://s3cr3t@git.example.com:8443/a/b.git",
                    "git@git.example.com:a/b.git", "ssh://git@git.example.com:22/a/b.git"):
            git(work, "remote", "set-url", "origin", url)
            out = triage(work).stdout
            self.assertIn("remote host: git.example.com ", out, url)
            self.assertNotIn("s3cr3t", out)

    def test_declared_tracker_and_legacy_file(self):
        work = self.clone_with_origin()
        self.assertIn("tasks: not declared", triage(work).stdout)
        (work / "TASKS.md").write_text("- [ ] **BUG-1** a\n")
        git(work, "add", "TASKS.md")
        self.assertIn("TASKS.md exists (1 lines)", triage(work).stdout)
        (work / "CLAUDE.md").write_text("## Workflow\n- Tasks: gitlab\n")
        out = triage(work).stdout
        self.assertIn("tasks: gitlab", out)
        self.assertNotIn("TASKS.md exists", out)

    def test_long_task_list_flagged(self):
        work = self.clone_with_origin()
        (work / "CLAUDE.md").write_text("## Workflow\n- Tasks: TASKS.md\n")
        for lines, flagged in ((30, False), (51, True)):
            (work / "TASKS.md").write_text("- T-3f9a1c fix: a\n" * lines)
            git(work, "add", "TASKS.md")
            self.assertEqual("!! TASKS.md has" in triage(work).stdout, flagged, lines)
        (work / "sub").mkdir()
        self.assertIn("!! TASKS.md has 51 lines", triage(work / "sub").stdout)

    def test_merged_branch_counted_not_listed(self):
        work = self.clone_with_origin()
        git(work, "branch", "fix/BUG-1-done")             # at origin/main: merged
        out = triage(work).stdout
        self.assertIn("1 merged branch(es) not deleted", out)
        self.assertNotIn("fix/BUG-1-done   ", out)

    def test_too_many_live_branches(self):
        work = self.clone_with_origin()
        for i in range(4):
            git(work, "switch", "-qc", f"fix/BUG-{i + 2}-x", "--no-track", "origin/main")
            git(work, "commit", "-q", "--allow-empty", "-m", "w")
        self.assertIn("!! 4 live branches", triage(work).stdout)



class TestEvalFixtures(Project):
    def test_every_eval_fixture_builds(self):
        evals = json.loads((SCRIPTS.parent / "evals" / "evals.json").read_text(encoding="utf-8"))["evals"]
        for name in [e["fixture"] for e in evals if "fixture" in e]:
            r = run([BASH, str(SCRIPTS.parent / "evals" / "make_fixture.sh"), name, str(self.d / name)], self.d)
            self.assertEqual(r.returncode, 0, name + r.stderr)
            self.assertEqual(triage(self.d / name / "work").returncode, 0, name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
