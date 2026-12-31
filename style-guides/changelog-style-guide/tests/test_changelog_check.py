#!/usr/bin/env python3
"""Tests for changelog_check.sh and the eval fixtures.  Run: python3 -m unittest discover -s style-guides/changelog-style-guide/tests"""
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
# On Windows, plain "bash" starts the one of WSL. The scripts are for Git Bash, which comes with Git.
BASH = "bash" if os.name != "nt" else str(Path(subprocess.check_output(["git", "--exec-path"], text=True).strip()).parents[2] / "bin/bash.exe")


class TestChangelogCheck(unittest.TestCase):
    def check(self, text, *args):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "CHANGELOG.md"
            f.write_text(text, encoding="utf-8")
            return subprocess.run([BASH, str(SKILL / "scripts" / "changelog_check.sh"), str(f), *args],
                                  capture_output=True, text=True)

    def ok(self, text, *args):
        r = self.check(text, *args)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r.stdout

    def bad(self, text, expected, *args):
        r = self.check(text, *args)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(expected, r.stdout)

    def test_good_entry_is_silent(self):
        out = self.ok("# Changelog\n\n## Unreleased\n\n### Breaking changes\n\n- `a` is gone. Use `b` (#1).\n\n"
                      "### Added\n\n- Export (#2).\n\n## [v1.10.0] - 2026-12-26\n\n- x\n\n## v1.9.0\n\n- y\n", "--all")
        self.assertIn("0 errors, 0 warnings", out)

    def test_missing_file_and_no_entries(self):
        self.assertEqual(self.check("# Changelog\n").returncode, 2)
        r = subprocess.run([BASH, str(SKILL / "scripts" / "changelog_check.sh"), "/nonexistent"], capture_output=True)
        self.assertEqual(r.returncode, 2)

    def test_breaking_change_outside_its_section(self):
        self.bad("## v2.0.0\n### API\n- **Breaking:** `a` is gone.\n", 'under "API"')
        self.bad("## v2.0.0\n- **Breaking (web):** no section at all.\n", "a breaking change")

    def test_long_bullet_counts_wrapped_lines(self):
        text = "## v1.0.0\n### Added\n- " + "word " * 35 + "\n  " + "word " * 35 + "\n- short\n"
        self.assertIn("warn  3: 70 words", self.ok(text))
        self.assertNotIn("words in one", self.ok(text, "--max-words", "80"))

    def test_only_newest_entry_unless_all(self):
        text = "## v1.1.0\n- x\n## v1.0.0\n### API\n- **Breaking:** y\n"
        self.ok(text)
        self.bad(text, "ERROR 5", "--all")

    def test_empty_repeated_and_misplaced_sections(self):
        out = self.ok("## v1.0.0\n### Added\n### Fixed\n- a\n### Fixed\n- b\n### Breaking changes\n- c\n")
        self.assertIn('empty section "Added"', out)
        self.assertIn('"Fixed" appears twice', out)
        self.assertIn('"Breaking changes" goes first', out)

    def test_order_duplicates_and_unreleased(self):
        self.bad("## v1.9.0\n- a\n## v1.10.0\n- b\n", "newest goes first")
        self.bad("## v1.1.0\n- a\n## v1.1.0\n- b\n", "two entries")
        self.bad("## v1.1.0\n- a\n## Unreleased\n- b\n", "must be the first entry")

    def test_secrets_and_addresses(self):
        self.bad("## v1.0.0\n- token ghp_" + "a1B2" * 9 + "\n", "looks like a secret")
        self.assertIn("email address", self.ok("## v1.0.0\n- ask jo@acme.io\n"))
        self.assertNotIn("email address", self.ok("## v1.0.0\n- ask jo@example.com\n"))

    def test_secret_is_found_wherever_it_hides(self):
        token = "ghp_" + "a1B2" * 9
        for text in (f"## v1.0.0\n- a\n\n```\ncurl {token}\n```\n", f"## v1.0.0\n- a\n  ~~~\n  {token}\n  ~~~\n",
                     f"## v1.0.0\n### {token}\n- a\n", f"## {token}\n- a\n", f"intro {token}\n\n## v1.0.0\n- a\n",
                     f"## v1.1.0\n- a\n## v1.0.0\n- old {token}\n", f"## v1.0.0\n- a\n```{token}\n```\n"):
            self.bad(text, "looks like a secret")

    def test_code_block_ends_only_at_its_own_marker(self):
        self.assertIn("1 bullets", self.ok("## v1.0.0\n- a\n\n````\n```\n~~~\n- no\n````\n"))
        self.bad("## v1.0.0\n- a\n\n```\n~~~\n- **Breaking:** b\n", "never closed")
        self.bad("## v1.0.0\n- a ok\n```x``` inline\n- **Breaking:** b\n", "a breaking change")

    def test_code_blocks_are_not_headings(self):
        self.assertIn("newest entry: 1 bullets", self.ok("## v1.0.0\n- a\n\n```\n## v9.9.9\n- no\n```\n"))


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
