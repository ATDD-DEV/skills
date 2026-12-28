"""Tests for hooks/require_guides.py, run as Claude Code runs it. Run: python3 -m unittest discover -s tests"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parent.parent / "hooks" / "require_guides.py"
# What Claude Code runs a hook's command with. On Windows that is Git Bash, and plain "bash" would start the one of WSL.
SHELL = "/bin/sh" if os.name != "nt" else str(Path(subprocess.check_output(["git", "--exec-path"], text=True).strip()).parents[2] / "bin/bash.exe")
# Runs a script, and stops it with exit code 3 the moment it starts another program
WATCHED = """import os, runpy, sys
def watch(event, args):
    if event == "subprocess.Popen" or event.startswith(("os.exec", "os.fork", "os.posix_spawn", "os.spawn", "os.startfile", "os.system", "pty.spawn")):
        os.write(2, f"started a program: {event}".encode()); os._exit(3)
sys.addaudithook(watch)
runpy.run_path(sys.argv[1], run_name="__main__")
"""


class Base(unittest.TestCase):
    python = [sys.executable]

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        home = str(self.tmp / "home")  # Python on Windows reads USERPROFILE, not HOME
        self.env = {**{k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "CLAUDE_", "XDG_"))}, "HOME": home, "USERPROFILE": home}
        self.claude = self.tmp / "home/.claude"
        for guide in ("django", "task-workflow", "changelog", "release-version"):
            self.write(self.claude / f"skills/{guide}-style-guide/SKILL.md", "x")
        self.project = self.make("my shop", "# Shop\n\n- Style guides: django, `task-workflow-style-guide`, changelog  <!-- x -->\n")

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
        # UTF-8 and nothing escaped, as Claude Code sends it
        out = subprocess.run([*self.python, str(HOOK)], input=json.dumps(data, ensure_ascii=False), capture_output=True, encoding="utf-8", env=self.env)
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
        self.load("task-workflow-style-guide")
        self.load("graphify")
        self.assertEqual(self.refused("Edit", self.project / "a.py"), ["django"])

    def test_files_no_guide_covers(self):
        for name in ("notes.md", "settings.json", "app.js"):
            self.assertEqual(self.refused("Edit", self.project / name), [], name)
        self.assertEqual(self.refused("Edit", self.project / "CHANGELOG.md"), ["changelog"])

    def test_security_covers_code_settings_and_packages(self):
        self.write(self.claude / "skills/security-style-guide/SKILL.md", "x")
        shop = self.make("shop", "- Style guides: django, security-style-guide\n")
        for name in ("orders/api.ts", "lib/main.dart", "templates/cart.html", "deploy.sh", ".env", "config/.env.production", "Dockerfile",
                     "ci/build.yml", "web/package.json", "requirements-dev.txt", "android/app/src/main/AndroidManifest.xml"):
            self.assertEqual(self.refused("Edit", shop / name, session=name), ["django", "security"] if name.endswith("html") else ["security"], name)
        for name in ("README.md", "docs/environment.md", "static/site.css", "logo.svg", "data.json"):
            self.assertEqual(self.refused("Edit", shop / name), [], name)
        self.assertEqual(self.refused("Edit", shop / "views.py"), ["django", "security"])  # both in one go
        self.load("django-style-guide")
        self.load("security-style-guide")
        self.assertEqual(self.refused("Edit", shop / "views.py"), [])

    def test_security_covers_files_changed_from_the_shell(self):
        self.write(self.claude / "skills/security-style-guide/SKILL.md", "x")
        shop = self.make("shop", "- Style guides: security-style-guide\n")
        for command, guides in (("echo KEY=1 > .env; git add -f .env; git commit -m x", ["security"]), ("sed -i s/a/b/ api.ts && git commit -am x", ["security"]),
                                ("sed -i s/a/b/ README.md && git commit -am x", []), ("git commit -m 'read process.env again'", [])):
            self.assertEqual(self.refused("Bash", command, cwd=shop, session=command), guides, command)

    def test_projects_that_did_not_ask(self):
        plain = self.make("plain", "# Plain\n\nWe like style guides.\n")
        self.assertEqual(self.refused("Edit", plain / "a.py"), [])
        self.assertEqual(self.refused("Bash", "git commit -m x", cwd=plain), [])
        self.assertEqual(self.refused("Write", self.tmp / "loose.py"), [])

    def test_the_file_decides_not_the_current_folder(self):
        plain = self.make("plain", "")
        self.assertEqual(self.refused("Edit", self.project / "a.py", cwd=plain), ["django"])
        self.assertEqual(self.refused("Edit", plain / "a.py"), [])

    def test_accents_and_arabic_in_the_path(self):
        self.assertEqual(self.refused("Edit", self.make("reçu الطلب", "- Style guides: django\n") / "a.py"), ["django"])

    def test_agents_md_and_worktree(self):
        other = self.make("other", "**Style guides:** Django\n", file="AGENTS.md")
        self.assertEqual(self.refused("Edit", other / "a.py"), ["django"])
        tree = self.tmp / "tree"
        self.write(tree / ".git", "gitdir: elsewhere\n")
        self.write(tree / "CLAUDE.md", "- Style guide: django\n")
        self.assertEqual(self.refused("Edit", tree / "a.py"), ["django"])


class TestRenamed(Base):
    """task-to-merge became task-workflow. Projects that still use the old name must stay covered."""

    def test_a_project_that_asks_for_the_old_name(self):
        for number, name in enumerate(("task-to-merge", "`task-to-merge-style-guide`")):
            old = self.make(f"old-{number}", f"- Style guides: {name}\n")
            self.assertEqual(self.refused("Bash", "git commit -m x", cwd=old, session=name), ["task-workflow"])
            self.load("task-workflow-style-guide", session=name)
            self.assertEqual(self.refused("Bash", "git commit -m x", cwd=old, session=name), [])

    def test_a_project_with_only_the_old_copy(self):
        shutil.rmtree(self.claude / "skills/task-workflow-style-guide")
        for number, asked in enumerate(("task-to-merge", "task-workflow")):
            old = self.make(f"old-{number}", f"- Style guides: {asked}\n")
            self.write(old / ".claude/skills/task-to-merge-style-guide/SKILL.md", "x")
            self.assertEqual(self.refused("Bash", "git commit -m x", cwd=old, session=asked), ["task-to-merge"])
            self.load("task-to-merge-style-guide", session=asked)
            self.assertEqual(self.refused("Bash", "git commit -m x", cwd=old, session=asked), [])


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
                self.assertEqual(self.refused("Bash", command), ["task-workflow"])

    def test_commands_that_do_not(self):
        for command in ("git status", "git log --grep commit", "ls", "echo git commit", "git switch main", "git tag", "git checkout main", "gh pr list",
                        "gh issue create", "cat > x <<'E'\ngit commit -m x\nE", "grep 'git commit' README.md", "git tag -a v1 -m x"):
            with self.subTest(command):
                self.assertEqual(self.refused("Bash", command), [])

    def test_the_project_the_command_works_in(self):
        plain = self.make("plain", "")
        for command in (f"cd '{self.project}' && git commit -m x", f"git -C '{self.project}' commit -m x", f"cd / ; cd '{self.project}'; git commit -m x"):
            self.assertEqual(self.refused("Bash", command, cwd=plain), ["task-workflow"], command)
        self.assertEqual(self.refused("Bash", f"cd '{plain}' && git commit -m x"), [])
        self.assertEqual(self.refused("Bash", 'cd "$DIR" && git commit -m x'), ["task-workflow"])  # unknown folder: the current one counts

    def test_a_commit_covers_files_changed_from_the_shell(self):
        self.load("task-workflow-style-guide")
        self.assertEqual(self.refused("Bash", "sed -i s/a/b/ notes.txt && git commit -am x"), [])
        self.assertEqual(self.refused("Bash", "sed -i s/0/1/ shop/models.py && git commit -qam x", session="one"), ["django", "task-workflow"])
        self.assertEqual(self.refused("Bash", "cat > shop/views.py <<'E'\nx = 1\nE", agent_id="helper"), [])
        self.assertEqual(self.refused("Bash", "git switch -c fix/1-a"), [])
        self.assertEqual(self.refused("Bash", "git add -A && git commit -m x"), ["django"])
        self.load("django-style-guide")
        self.assertEqual(self.refused("Bash", "git add -A && git commit -m x"), [])

    def test_starts_no_other_program(self):
        # The hook runs before the user has approved the command, perhaps in a clone of someone else's project. Any program
        # it started there, Git above all, could be made to run what that project names.
        self.python = [sys.executable, "-c", WATCHED]
        for start in ("import subprocess; subprocess.run(['git'])", "import os; os.system('git')"):
            out = subprocess.run([*self.python, str(self.write(self.tmp / "start.py", start))], capture_output=True, env=self.env)
            self.assertEqual(out.returncode, 3, "the trap does not work, so this test proves nothing")
        for command in ("sed -i s/0/1/ a.py; git add -A && git commit -m x", "gh pr create", "git switch -c x"):
            self.assertTrue(self.refused("Bash", command))
        self.assertTrue(self.refused("Edit", self.project / "a.py"))
        self.assertNotRegex(HOOK.read_text(encoding="utf-8"), r"subprocess|os\.(system|popen|exec|spawn)")

    def test_tags_and_issues(self):
        other = self.make("other", "- Style guides: release-version\n")
        for command, guides in (("git tag -a v1 -m x", ["release-version"]), ("git tag v1", ["release-version"]), ("gh release create v1", ["release-version"]),
                                ("git tag -l 'v*'", []), ("git tag -d v1", []), ("git tag --sort=-v:refname", []), ("git commit -m x", [])):
            self.assertEqual(self.refused("Bash", command, cwd=other), guides, command)


class TestInProject(Base):
    """What a teammate gets: a clone, an empty home folder, and whatever Python their computer has."""

    def setUp(self):
        super().setUp()
        self.write(self.project / ".claude/skills/task-workflow-style-guide/SKILL.md", "x")
        for name, place in (("require_guides.py", ".claude/hooks/require_guides.py"), ("settings.json", ".claude/settings.json")):
            self.write(self.project / place, (HOOK.parent / name).read_text(encoding="utf-8"))
        shutil.rmtree(self.tmp / "home")
        self.clone = self.tmp / "a teammate's clone"
        git = lambda *args: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=self.project, env=self.env, check=True, capture_output=True)
        git("add", "-A")
        git("commit", "-qm", "x")
        git("clone", "-q", ".", str(self.clone))

    def path_with(self, *pythons):
        folder = self.tmp / "-".join(["bin", *pythons])
        folder.mkdir()
        for name in pythons:
            self.write(folder / name, f"#!/bin/sh\nexec '{Path(sys.executable).as_posix()}' \"$@\"\n").chmod(0o755)
        return str(folder)

    def fire(self, event="PreToolUse", path=None, cwd=None, **fields):
        """Run the clone's own settings, as Claude Code does."""
        hooks = json.loads((self.clone / ".claude/settings.json").read_text(encoding="utf-8"))["hooks"][event][0]["hooks"]
        command = hooks[-1]["command"]  # at the start of a session, the first one is the reminder
        data = {"hook_event_name": event, "session_id": "s", "cwd": str(cwd or self.clone), "tool_name": "Bash", "tool_input": {"command": "git commit -m x"}, **fields}
        env = {**self.env, "CLAUDE_PROJECT_DIR": str(self.clone), **({"PATH": path} if path else {})}
        out = subprocess.run([SHELL, "-c", command], input=json.dumps(data), capture_output=True, encoding="utf-8", env=env, cwd=cwd or self.clone)
        self.assertEqual((out.returncode, out.stderr), (0, ""))
        return json.loads(out.stdout) if out.stdout else {}

    def test_works_from_the_clone_alone(self):
        reply = self.fire()["hookSpecificOutput"]
        self.assertEqual(reply["permissionDecision"], "deny")
        self.assertIn(str(self.clone / ".claude/skills/task-workflow-style-guide/SKILL.md"), reply["permissionDecisionReason"])
        self.fire("PostToolUse", tool_name="Skill", tool_input={"skill": "task-workflow-style-guide"})
        self.assertEqual(self.fire(), {})
        self.assertIn("deny", json.dumps(self.fire(tool_name="PowerShell", session_id="windows")))

    def test_nothing_in_the_project_points_at_this_computer(self):
        for name in (".claude/settings.json", ".claude/hooks/require_guides.py"):
            text = (self.clone / name).read_text(encoding="utf-8")
            for place in (str(self.tmp), str(HOOK.parent), str(Path.home())):
                self.assertNotIn(place, text, name)

    def test_whatever_python_is_called(self):
        for name in ("python3", "python", "py"):
            self.assertIn("deny", json.dumps(self.fire(path=self.path_with(name), session_id=name)), name)

    def test_a_python_that_does_not_work_is_passed_over(self):
        path = self.path_with("python")
        for body in ("echo Python was not found; exit 9", "exit 1"):  # the Microsoft Store's stand-in; an old version
            self.write(Path(path) / "python3", f"#!/bin/sh\n{body}\n").chmod(0o755)
            self.assertIn("deny", json.dumps(self.fire(path=path)))

    def test_without_python_nothing_is_blocked(self):
        path = self.path_with()
        for event in ("PreToolUse", "PostToolUse", "UserPromptExpansion", "SessionStart"):
            self.assertEqual(self.fire(event, path=path), {}, event)

    def test_a_branch_without_the_script_blocks_nothing(self):
        (self.clone / ".claude/hooks/require_guides.py").unlink()
        self.assertEqual(self.fire(), {})

    def test_the_project_cannot_slip_in_modules(self):
        for module in ("json", "re", "shlex", "fnmatch"):
            for folder in (self.clone, self.clone / ".claude/hooks"):
                self.write(folder / f"{module}.py", "raise SystemExit('planted module ran')")
        self.assertIn("deny", json.dumps(self.fire()))


class TestSettings(unittest.TestCase):
    """What a project's settings get. They must do no harm on a computer without Python, or on Windows without Git Bash."""

    def setUp(self):
        self.events = json.loads((HOOK.parent / "settings.json").read_text(encoding="utf-8"))["hooks"]
        self.hooks = [hook for groups in self.events.values() for group in groups for hook in group["hooks"]]

    def test_a_hook_that_cannot_run_never_blocks(self):
        """On Windows without Git Bash, Claude Code runs these in PowerShell, where they fail. Without this it blocks every edit."""
        self.assertEqual([hook.get("onFailure") for hook in self.hooks], ["continue"] * len(self.hooks))

    def test_every_hook_can_be_found_again_to_remove_it(self):
        self.assertTrue(all("require_guides.py" in hook["command"] for hook in self.hooks))

    def test_the_reminder_is_plain_text_for_any_shell(self):
        reminder = self.events["SessionStart"][0]["hooks"][0]["command"]
        self.assertRegex(reminder, r"^echo '[^'$`\\\\]+'$")


if __name__ == "__main__":
    unittest.main()
