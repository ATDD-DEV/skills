#!/usr/bin/env python3
"""Regression tests for the scripts (triage, next_id, install_hooks, roadmap_check) and the hooks.

Run:  python3 -I tests/test_scripts.py
Each test builds a throwaway project in a temp dir; nothing in the repo is touched.
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"


def run(cmd, cwd):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def git(cwd, *args):
    r = run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *args], cwd)
    assert r.returncode == 0, r.stderr
    return r


def checker(d):
    return run([sys.executable, "-I", str(SCRIPTS / "roadmap_check.py"), str(d)], d)


def triage(d):
    return run(["bash", str(SCRIPTS / "triage.sh"), str(d)], d)


def next_id(d, prefix):
    return run(["bash", str(SCRIPTS / "next_id.sh"), prefix, str(d)], d)


def install_hooks(d, *args):
    return run(["bash", str(SCRIPTS / "install_hooks.sh"), str(d), *args], d)


def try_git(cwd, *args, env=None):
    import os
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
        (work / "TASKS.md").write_text("- [ ] **BUG-1** a\n", encoding="utf-8")
        git(work, "add", "TASKS.md")
        git(work, "commit", "-qm", "x")
        git(work, "push", "-q", "-u", "origin", "main")
        git(work, "remote", "set-head", "origin", "main")
        return work


class TestChecker(Project):
    def test_missing_tasks_exit_2(self):
        self.assertEqual(checker(self.d).returncode, 2)

    def test_no_roadmap_lists_unscheduled(self):
        self.write("TASKS.md", "- [ ] **BUG-1** a\n")
        r = checker(self.d)
        self.assertEqual(r.returncode, 0)
        self.assertIn("UNSCHEDULED open tasks (1): BUG-1", r.stdout)

    def test_consistent(self):
        self.write("TASKS.md", "- [x] **BUG-1** a\n- [ ] **FEAT-2** b\n")
        self.write("ROADMAP.md", "## A\nStatus: active\n### Scope\n- BUG-1\n- FEAT-2 (could)\n")
        r = checker(self.d)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("1/2 done", r.stdout)
        self.assertIn("open: FEAT-2", r.stdout)

    def test_done_section_note_counts_as_done(self):
        # regression: used to report "BUG-1 is in ROADMAP but not in TASKS.md"
        self.write("TASKS.md", "## Done\n- BUG-1 fixed login\n## Bugs\n- [ ] **BUG-2** x\n")
        self.write("ROADMAP.md", "## A\nStatus: active\n### Scope\n- BUG-1\n- BUG-2\n")
        r = checker(self.d)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("1/2 done", r.stdout)

    def test_duplicate_task_id_is_error(self):
        self.write("TASKS.md", "- [ ] **BUG-2** a\n- [ ] **BUG-2** b\n")
        r = checker(self.d)
        self.assertEqual(r.returncode, 1)
        self.assertIn("BUG-2 is defined more than once", r.stdout)

    def test_roadmap_id_not_in_tasks(self):
        self.write("TASKS.md", "- [ ] **BUG-1** a\n")
        self.write("ROADMAP.md", "## A\nStatus: active\n### Scope\n- BUG-9\n")
        r = checker(self.d)
        self.assertEqual(r.returncode, 1)
        self.assertIn("BUG-9 is in ROADMAP", r.stdout)

    def test_id_in_two_places(self):
        self.write("TASKS.md", "- [ ] **BUG-1** a\n")
        self.write("ROADMAP.md", "## A\nStatus: active\n### Scope\n- BUG-1\n## Backlog\n- BUG-1\n")
        r = checker(self.d)
        self.assertEqual(r.returncode, 1)
        self.assertIn("multiple places", r.stdout)

    def test_two_active_milestones(self):
        self.write("TASKS.md", "- [ ] **BUG-1** a\n- [ ] **BUG-2** b\n")
        self.write("ROADMAP.md",
                   "## A\nStatus: active\n### Scope\n- BUG-1\n## B\nStatus: active\n### Scope\n- BUG-2\n")
        r = checker(self.d)
        self.assertEqual(r.returncode, 1)
        self.assertIn("more than one active", r.stdout)

    def test_released_with_open_task(self):
        self.write("TASKS.md", "- [ ] **BUG-1** a\n")
        self.write("ROADMAP.md", "## A\nStatus: released\n### Scope\n- BUG-1\n")
        self.assertEqual(checker(self.d).returncode, 1)

    def test_scope_ignores_ids_mentioned_in_prose(self):
        # a note like "- Note: depends on FEAT-2" is not FEAT-2 being in scope
        self.write("TASKS.md", "- [ ] **BUG-3** a\n- [ ] **FEAT-2** b\n")
        self.write("ROADMAP.md",
                   "## A\nStatus: active\n### Scope\n- BUG-3\n- Note: depends on FEAT-2\n")
        r = checker(self.d)
        self.assertIn("0/1 done", r.stdout)
        self.assertIn("UNSCHEDULED open tasks (1): FEAT-2", r.stdout)

    def test_non_ascii_files(self):
        self.write("TASKS.md", "- [ ] **BUG-1** café — bug\n")
        self.write("ROADMAP.md", "## Lancement été\nStatus: active\n### Scope\n- BUG-1\n")
        self.assertEqual(checker(self.d).returncode, 0)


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

    def test_never_modifies_repo(self):
        git(self.d, "init", "-q", "-b", "main")
        git(self.d, "commit", "-q", "--allow-empty", "-m", "x")
        (self.d / "f").write_text("1")
        before = git(self.d, "status", "--porcelain").stdout
        triage(self.d)
        self.assertEqual(before, git(self.d, "status", "--porcelain").stdout)


class TestNextId(Project):
    def test_bad_prefix_is_usage_error(self):
        git(self.d, "init", "-q", "-b", "main")
        self.assertEqual(next_id(self.d, "bug").returncode, 64)

    def test_no_tasks_starts_at_one(self):
        git(self.d, "init", "-q", "-b", "main")
        git(self.d, "commit", "-q", "--allow-empty", "-m", "x")
        self.assertEqual(next_id(self.d, "BUG").stdout.strip(), "BUG-1")

    def test_uncommitted_line_counts(self):
        git(self.d, "init", "-q", "-b", "main")
        self.write("TASKS.md", "- [ ] **BUG-2** a\n")
        self.assertEqual(next_id(self.d, "BUG").stdout.strip(), "BUG-3")

    def test_numeric_not_text_order_and_prefix_boundary(self):
        git(self.d, "init", "-q", "-b", "main")
        self.write("TASKS.md", "- [ ] **BUG-9** a\n- [ ] **BUG-10** b\n- [ ] **DEBUG-50** c\n")
        self.assertEqual(next_id(self.d, "BUG").stdout.strip(), "BUG-11")

    def test_other_local_branch_counts(self):
        git(self.d, "init", "-q", "-b", "main")
        self.write("TASKS.md", "- [ ] **BUG-1** a\n")
        git(self.d, "add", "TASKS.md")
        git(self.d, "commit", "-qm", "x")
        git(self.d, "switch", "-qc", "fix/BUG-5-y")
        self.write("TASKS.md", "- [ ] **BUG-1** a\n- [ ] **BUG-5** b\n")
        git(self.d, "commit", "-qam", "Log BUG-5")
        git(self.d, "switch", "-q", "main")
        self.assertEqual(next_id(self.d, "BUG").stdout.strip(), "BUG-6")

    def test_remote_branch_counts(self):
        work = self.clone_with_origin()
        git(work, "switch", "-qc", "fix/BUG-7-z")
        (work / "TASKS.md").write_text("- [ ] **BUG-1** a\n- [ ] **BUG-7** b\n", encoding="utf-8")
        git(work, "commit", "-qam", "Log BUG-7")
        git(work, "push", "-q", "origin", "fix/BUG-7-z")
        git(work, "switch", "-q", "main")
        git(work, "branch", "-qD", "fix/BUG-7-z")          # only origin/fix/BUG-7-z holds BUG-7 now
        self.assertEqual(next_id(work, "BUG").stdout.strip(), "BUG-8")

    def test_tasks_file_in_a_subdirectory(self):
        git(self.d, "init", "-q", "-b", "main")
        (self.d / "project").mkdir()
        (self.d / "project" / "TASKS.md").write_text("- [ ] **OPS-4** a\n", encoding="utf-8")
        self.assertEqual(next_id(self.d, "OPS").stdout.strip(), "OPS-5")

    def test_leading_zero_is_decimal(self):
        git(self.d, "init", "-q", "-b", "main")
        self.write("TASKS.md", "- [ ] **BUG-08** a\n")
        self.assertEqual(next_id(self.d, "BUG").stdout.strip(), "BUG-9")

    def test_hostile_file_names_run_nothing(self):
        git(self.d, "init", "-q", "-b", "main")
        (self.d / "-e.*|TASKS.md").write_text("x\n", encoding="utf-8")
        (self.d / r"\bBUG-[0-9]+\b").write_text("n[$(touch PWNED)]\n", encoding="utf-8")
        self.assertEqual(next_id(self.d, "BUG").stdout.strip(), "BUG-1")
        self.assertFalse((self.d / "PWNED").exists())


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


if __name__ == "__main__":
    unittest.main(verbosity=2)
