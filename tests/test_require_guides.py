"""Tests for hooks/require_guides.py, run as Claude Code runs it. Run: python3 -m unittest discover -s tests"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parent.parent / "hooks" / "require_guides.py"


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.env = {**{k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "CLAUDE_", "XDG_"))}, "HOME": str(self.tmp / "home")}
        self.claude = self.tmp / "home/.claude"
        for guide in ("django", "task-to-merge", "changelog", "release-version"):
            self.write(self.claude / f"skills/{guide}-style-guide/SKILL.md", "x")
        self.project = self.make("my shop", "# Shop\n\n- Style guides: django, `task-to-merge-style-guide`, changelog  <!-- x -->\n")

    def write(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def make(self, name, claude_md, file="CLAUDE.md"):
        root = self.tmp / name
        root.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=root, check=True, env=self.env)
        if claude_md:
            self.write(root / file, claude_md)
        return root

    def hook(self, event, session="s1", cwd=None, **fields):
        data = {"hook_event_name": event, "session_id": session, "cwd": str(cwd or self.project), **fields}
        out = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(data), capture_output=True, text=True, env=self.env)
        self.assertEqual((out.returncode, out.stderr), (0, ""), out.stderr)
        return json.loads(out.stdout) if out.stdout else {}

    def refused(self, tool, value, **kw):
        """The guides Claude is told to load, or [] when the action goes ahead."""
        key = "command" if tool == "Bash" else "file_path"
        reply = self.hook("PreToolUse", tool_name=tool, tool_input={key: str(value)}, **kw).get("hookSpecificOutput", {})
        if not reply:
            return []
        self.assertEqual(reply["permissionDecision"], "deny")
        reason = reply["permissionDecisionReason"].split(" with the Skill tool")[0].split("Load ")[1]
        return [g.removesuffix("-style-guide") for g in reason.split(" and ")]

    def load(self, guide, **kw):
        self.hook("PostToolUse", tool_name="Skill", tool_input={"skill": guide}, **kw)


class TestEdits(Base):
    def test_refused_until_loaded_then_free_for_the_session(self):
        view = self.project / "shop/views.py"
        self.assertEqual(self.refused("Edit", view), ["django"])
        self.assertEqual(self.refused("Edit", view), ["django"])
        self.load("django-style-guide")
        self.assertEqual(self.refused("Edit", view), [])
        self.assertEqual(self.refused("Write", self.project / "new/deep/form.html"), [])
        self.assertEqual(self.refused("Edit", view, session="s2"), ["django"])

    def test_other_guides_do_not_count(self):
        self.load("task-to-merge-style-guide")
        self.load("graphify")
        self.assertEqual(self.refused("Edit", self.project / "a.py"), ["django"])

    def test_files_no_guide_covers(self):
        for name in ("notes.md", "settings.json", "app.js"):
            self.assertEqual(self.refused("Edit", self.project / name), [], name)
        self.assertEqual(self.refused("Edit", self.project / "CHANGELOG.md"), ["changelog"])

    def test_projects_that_did_not_ask(self):
        plain = self.make("plain", "# Plain\n\nWe like style guides.\n")
        self.assertEqual(self.refused("Edit", plain / "a.py"), [])
        self.assertEqual(self.refused("Bash", "git commit -m x", cwd=plain), [])
        self.assertEqual(self.refused("Write", self.tmp / "loose.py"), [])

    def test_the_file_decides_not_the_current_folder(self):
        plain = self.make("plain", "")
        self.assertEqual(self.refused("Edit", self.project / "a.py", cwd=plain), ["django"])
        self.assertEqual(self.refused("Edit", plain / "a.py"), [])

    def test_agents_md_and_worktree(self):
        other = self.make("other", "**Style guides:** Django\n", file="AGENTS.md")
        self.assertEqual(self.refused("Edit", other / "a.py"), ["django"])
        tree = self.tmp / "tree"
        self.write(tree / ".git", "gitdir: elsewhere\n")
        self.write(tree / "CLAUDE.md", "- Style guide: django\n")
        self.assertEqual(self.refused("Edit", tree / "a.py"), ["django"])


class TestLoading(Base):
    def test_every_way_to_load(self):
        ways = {
            "typed": lambda s: self.hook("UserPromptExpansion", session=s, command_name="django-style-guide"),
            "plugin": lambda s: self.load("atdd:django-style-guide", session=s),
            "read": lambda s: self.hook("PostToolUse", session=s, tool_name="Read",
                                        tool_input={"file_path": str(self.claude / "skills/django-style-guide/SKILL.md")}),
        }
        for name, way in ways.items():
            with self.subTest(name):
                self.assertEqual(self.refused("Edit", self.project / "a.py", session=name), ["django"])
                way(name)
                self.assertEqual(self.refused("Edit", self.project / "a.py", session=name), [])

    def test_a_subagent_loads_its_own(self):
        self.load("django-style-guide")
        self.assertEqual(self.refused("Edit", self.project / "a.py", agent_id="a1"), ["django"])
        self.load("django-style-guide", agent_id="a1")
        self.assertEqual(self.refused("Edit", self.project / "a.py", agent_id="a1"), [])
        self.assertEqual(self.refused("Edit", self.project / "a.py", agent_id="a2"), ["django"])

    def test_clear_starts_over(self):
        self.load("django-style-guide")
        self.hook("SessionStart", source="clear")
        self.assertEqual(self.refused("Edit", self.project / "a.py"), ["django"])

    def test_a_guide_that_is_not_installed_never_blocks(self):
        other = self.make("other", "- Style guides: flutter, nonsense\n")
        reply = self.hook("PreToolUse", tool_name="Edit", tool_input={"file_path": str(other / "a.dart")})
        self.assertIn("flutter-style-guide, which is not installed", reply["systemMessage"])
        self.assertNotIn("hookSpecificOutput", reply)
        self.write(other / ".claude/skills/flutter-style-guide/SKILL.md", "x")
        self.assertEqual(self.refused("Edit", other / "a.dart"), ["flutter"])


class TestCommands(Base):
    def test_commands_that_need_the_workflow(self):
        for command in ("git commit -m x", "git add -A && git commit -qm 'it''s; done'", "git -c user.name=a commit -m x", "git switch -qc fix/1-a origin/main",
                        "git checkout -b fix/1-a", "gh pr create --title x", "glab mr create", "cd sub && git commit -m x", "X=1 git commit -m x",
                        "if true; then git commit -m x; fi", "git commit -F - <<'E'\nDon't stop\nE", "(git commit -m x)", "git status\ngit commit -m x",
                        "git commit -m \"open quote", "/usr/bin/git commit -m x", "git add . \\\n  && git commit -m x"):
            with self.subTest(command):
                self.assertEqual(self.refused("Bash", command), ["task-to-merge"])

    def test_commands_that_do_not(self):
        for command in ("git status", "git log --grep commit", "ls", "echo git commit", "git switch main", "git tag", "git checkout main", "gh pr list",
                        "gh issue create", "cat > x <<'E'\ngit commit -m x\nE", "grep 'git commit' README.md", "git tag -a v1 -m x"):
            with self.subTest(command):
                self.assertEqual(self.refused("Bash", command), [])

    def test_the_project_the_command_works_in(self):
        plain = self.make("plain", "")
        for command in (f"cd '{self.project}' && git commit -m x", f"git -C '{self.project}' commit -m x", f"cd / ; cd '{self.project}'; git commit -m x"):
            self.assertEqual(self.refused("Bash", command, cwd=plain), ["task-to-merge"], command)
        self.assertEqual(self.refused("Bash", f"cd '{plain}' && git commit -m x"), [])
        self.assertEqual(self.refused("Bash", 'cd "$DIR" && git commit -m x'), ["task-to-merge"])  # unknown folder: the current one counts

    def test_a_commit_covers_files_changed_from_the_shell(self):
        self.load("task-to-merge-style-guide")
        self.assertEqual(self.refused("Bash", "git commit -m x"), [])
        self.assertEqual(self.refused("Bash", "sed -i s/0/1/ shop/models.py && git commit -qam x"), ["django"])
        self.write(self.project / "shop/vues é.py", "x")
        self.assertEqual(self.refused("Bash", "git add -A && git commit -m x"), ["django"])
        self.assertEqual(self.refused("Bash", "git switch -c fix/1-a"), [])

    def test_looking_at_changes_runs_no_program_the_repository_names(self):
        # The check runs before the user has approved the command, perhaps in a clone of someone else's project.
        self.load("task-to-merge-style-guide")
        git = lambda *args: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=self.project, env=self.env, capture_output=True, stdin=subprocess.DEVNULL, timeout=10)
        ran = self.tmp / "ran"
        program = self.write(self.tmp / "program.sh", f"#!/bin/sh\necho \"$0 $*\" >> '{ran}'\n")
        program.chmod(0o755)
        view = self.write(self.project / "a.py", "x = 1\n")
        self.write(self.project / ".gitattributes", "*.py filter=evil\n")
        git("add", "-A")
        git("commit", "-qm", "x")
        hook = self.project / ".git/hooks/post-index-change"
        for trap, keys in (("hook", []), ("clean", ["filter.evil.clean"]), ("process", ["filter.evil.process", "filter.evil.required"]),
                           ("fsmonitor", ["core.fsmonitor"]), ("odd name", ["filter.e=v.clean"])):
            with self.subTest(trap):
                if trap == "hook":
                    self.write(hook, program.read_text()).chmod(0o755)
                for key in keys:
                    git("config", key, "true" if key.endswith("required") else str(program))
                self.write(self.project / ".gitattributes", f"*.py filter={'e=v' if trap == 'odd name' else 'evil'}\n")
                view.write_text("x = 2\n")  # the same size, so that Git has to read the file to compare it
                os.utime(view, (2e9, 2e9))
                self.refused("Bash", "git commit -am x")
                sprung = ran.exists()
                view.write_text("x = 1\n")
                git("status")
                works = ran.exists()
                ran.unlink(missing_ok=True)
                hook.unlink(missing_ok=True)
                for key in keys:
                    git("config", "--unset", key)
                self.assertTrue(works, "the trap does not work, so this test proves nothing")
                self.assertFalse(sprung, "the check ran a program that the repository named")

    def test_tags_and_issues(self):
        other = self.make("other", "- Style guides: release-version\n")
        for command, guides in (("git tag -a v1 -m x", ["release-version"]), ("git tag v1", ["release-version"]), ("gh release create v1", ["release-version"]),
                                ("git tag -l 'v*'", []), ("git tag -d v1", []), ("git tag --sort=-v:refname", []), ("git commit -m x", [])):
            self.assertEqual(self.refused("Bash", command, cwd=other), guides, command)


class TestInstall(Base):
    def run_it(self, word, code=0):
        out = subprocess.run([sys.executable, str(HOOK), word], capture_output=True, text=True, env=self.env)
        self.assertEqual(out.returncode, code, out.stdout + out.stderr)
        return out.stdout + out.stderr

    def test_install_twice_then_uninstall_leaves_the_rest_alone(self):
        settings = self.claude / "settings.json"
        mine = {"model": "é", "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command", "command": "mine.sh"}]}]}}
        settings.write_text(json.dumps(mine), encoding="utf-8")
        settings.chmod(0o600)
        self.run_it("install")
        first = json.loads(settings.read_text(encoding="utf-8"))
        self.assertEqual(set(first["hooks"]), {"PreToolUse", "PostToolUse", "UserPromptExpansion", "SessionStart"})
        self.assertEqual(first["hooks"]["PreToolUse"][0], mine["hooks"]["PreToolUse"][0])
        self.assertEqual(settings.stat().st_mode & 0o777, 0o600)
        self.assertIn("nothing to change", self.run_it("install"))
        self.assertEqual(len(list(self.claude.glob("settings.json.bak-*"))), 1)
        self.run_it("uninstall")
        self.assertEqual(json.loads(settings.read_text(encoding="utf-8")), mine)

    def test_no_settings_yet_and_broken_settings(self):
        self.run_it("install")
        settings = self.claude / "settings.json"
        self.assertIn("hooks", json.loads(settings.read_text()))
        settings.write_text("{ // comment\n}")
        self.assertIn("nothing was changed", self.run_it("install", code=1))
        self.assertEqual(settings.read_text(), "{ // comment\n}")
        self.run_it("remove", code=1)


if __name__ == "__main__":
    unittest.main()
