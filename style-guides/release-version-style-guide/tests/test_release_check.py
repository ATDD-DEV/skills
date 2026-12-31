#!/usr/bin/env python3
"""Tests for release_check.sh and the eval fixtures.  Run: python3 -m unittest discover -s style-guides/release-version-style-guide/tests"""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
# On Windows, plain "bash" starts the one of WSL. The scripts are for Git Bash, which comes with Git.
BASH = "bash" if os.name != "nt" else str(Path(subprocess.check_output(["git", "--exec-path"], text=True).strip()).parents[2] / "bin/bash.exe")


class TestReleaseCheck(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.d = Path(self._tmp.name)
        self.w = self.d / "work"
        self.git(self.d, "init", "-q", "--bare", "-b", "main", "origin.git")
        self.git(self.d, "clone", "-q", "origin.git", "work")
        self.git(self.w, "switch", "-qC", "main")

    def git(self, cwd, *args):
        r = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "tag.gpgSign=false", *args], cwd=cwd,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def release(self, version, *tags, entry="- x", push=True):
        (self.w / "VERSION").write_text(version + "\n")
        (self.w / "CHANGELOG.md").write_text(f"# Changelog\n\n## v{version}\n\n{entry}\n")
        self.git(self.w, "add", ".")
        self.git(self.w, "commit", "-qm", "r")
        for t in tags:
            self.git(self.w, "tag", "-a", t, "-m", t)
        if push:
            self.git(self.w, "push", "-q", "-u", "origin", "main")

    def check(self, *args):
        return subprocess.run([BASH, str(SKILL / "scripts" / "release_check.sh"), *args, "--in", "VERSION", "--repo",
                               str(self.w)], capture_output=True, text=True)

    def ready(self, *args):
        r = self.check(*args)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def blocked(self, expected, *args):
        r = self.check(*args)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(expected, r.stdout)

    def test_ready_and_changes_nothing(self):
        self.release("1.10.0", "v1.9.0")
        out = self.ready("v1.10.0")
        self.assertIn("READY", out)
        self.assertNotIn("warn", out)
        tags = subprocess.run(["git", "tag"], cwd=self.w, capture_output=True, text=True).stdout
        self.assertEqual(tags, "v1.9.0\n")

    def test_first_release_and_unprefixed_tags(self):
        self.release("0.1.0")
        self.assertIn("last release: none", self.ready("0.1.0"))
        self.git(self.w, "tag", "-a", "0.0.9", "-m", "x")
        self.assertIn("git tag -a 0.1.0", self.ready("0.1.0"))

    def test_bad_version_is_usage_error(self):
        for v in ("1.5", "1.05.0", "latest", "1.5.0;id", "x[$(id)].0.0"):
            self.assertEqual(self.check(v).returncode, 64, v)

    def test_number_reused_or_going_back(self):
        self.release("1.5.0", "v1.5.0")
        self.blocked("already exists", "1.5.0")
        self.blocked("not after 1.5.0", "1.4.0")

    def test_tag_only_on_the_remote(self):
        self.release("1.5.0", "v1.5.0")
        self.git(self.w, "push", "-q", "origin", "v1.5.0")
        self.git(self.w, "tag", "-d", "v1.5.0")
        self.blocked("already on origin", "1.5.0")

    def test_patch_of_an_older_line(self):
        self.release("1.4.1", "v1.4.0", "v2.0.0")
        self.assertIn("last on 1.4: 1.4.0", self.ready("1.4.1"))

    def test_skipped_number_warns(self):
        self.release("1.7.0", "v1.5.0")
        self.assertIn("skips numbers", self.ready("1.7.0"))

    def test_dirty_tree_and_unpushed_commit(self):
        self.release("1.5.0")
        self.release("1.6.0", push=False)
        self.blocked("not on the remote", "1.6.0")
        self.ready("1.6.0", "--not-pushed")
        (self.w / "junk").write_text("x")
        self.blocked("not clean", "1.6.0", "--not-pushed")

    def test_version_file_must_match_exactly(self):
        self.release("1.5.0")
        for text, ok in (("version: 1.5.0+27", True), ('v = "1.5.0"', True), ("1.5.0.dev0", False), ("11.5.0", False)):
            (self.w / "VERSION").write_text(text + "\n")
            out = self.check("1.5.0").stdout
            self.assertEqual("does not contain" not in out, ok, text)

    def test_changelog_entry_missing_or_empty(self):
        self.release("1.5.0")
        self.blocked('no "## v1.6.0" entry', "1.6.0")
        self.release("1.7.0", entry="### Added")
        self.blocked("lists no change", "1.7.0")

    def test_breaking_changes_decide_the_number(self):
        entry = "### Breaking changes\n\n- `a` is gone"
        self.release("1.6.0", "v1.5.0", entry=entry)
        self.blocked("MAJOR", "1.6.0")
        self.release("2.0.0", entry=entry)
        self.ready("2.0.0")

    def test_breaking_changes_below_one(self):
        entry = "### Breaking changes\n\n- `a` is gone"
        self.release("0.5.1", "v0.5.0", entry=entry)
        self.blocked("MINOR", "0.5.1")
        self.release("0.6.0", entry=entry)
        self.ready("0.6.0")

    def test_pre_release_needs_no_entry(self):
        self.release("1.5.0", "v1.4.0")
        self.assertIn("ecosystem", self.ready("1.6.0-rc.1"))


class TestEvalFixtures(unittest.TestCase):
    def test_every_eval_fixture_builds(self):
        evals = json.loads((SKILL / "evals" / "evals.json").read_text(encoding="utf-8"))["evals"]
        with tempfile.TemporaryDirectory() as d:
            for name in [e["fixture"] for e in evals if "fixture" in e]:
                r = subprocess.run([BASH, str(SKILL / "evals" / "make_fixture.sh"), name, f"{d}/{name}"],
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, name + r.stderr)


if __name__ == "__main__":
    unittest.main()
