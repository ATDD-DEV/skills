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


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        home = str(self.tmp / "home")  # Python on Windows reads USERPROFILE, not HOME: without it, "install" changes your own settings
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
        self.load("task-workflow-style-guide")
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
        ran, bin_ = self.tmp / "ran", self.tmp / "bin"
        for name in ("git", "sh", "gh", "glab"):
            self.write(bin_ / name, f"#!/bin/sh\necho {name} >> '{ran}'\n").chmod(0o755)
        self.env["PATH"] = str(bin_)
        subprocess.run(["git"], env=self.env)
        self.assertTrue(ran.exists(), "the trap does not work, so this test proves nothing")
        ran.unlink()
        for command in ("sed -i s/0/1/ a.py; git add -A && git commit -m x", "gh pr create", "git switch -c x"):
            self.assertTrue(self.refused("Bash", command))
        self.assertTrue(self.refused("Edit", self.project / "a.py"))
        self.assertFalse(ran.exists())
        self.assertNotRegex(HOOK.read_text(encoding="utf-8"), r"subprocess|os\.(system|popen|exec|spawn)")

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

    def start(self, event="PreToolUse"):
        """Run the installed entry the way Claude Code does, for a commit in the project."""
        entry = json.loads((self.claude / "settings.json").read_text(encoding="utf-8"))["hooks"][event][0]["hooks"][0]
        data = {"hook_event_name": event, "session_id": "s", "cwd": str(self.project), "tool_name": "Bash", "tool_input": {"command": "git commit -m x"}}
        return subprocess.run([entry["command"], *entry["args"]], input=json.dumps(data), capture_output=True, text=True, env=self.env, cwd=self.project)

    def test_the_installed_entry_works_and_a_missing_script_does_not_block(self):
        clone = self.write(self.tmp / "my clone/require_guides.py", HOOK.read_text(encoding="utf-8"))
        subprocess.run([sys.executable, str(clone), "install"], env=self.env, check=True, capture_output=True)
        for module in ("json", "re", "runpy", "shlex"):  # a project must not be able to slip its own modules in
            self.write(self.project / f"{module}.py", "raise SystemExit('planted module ran')")
        out = self.start()
        self.assertEqual((out.returncode, out.stderr), (0, ""))
        self.assertEqual(json.loads(out.stdout)["hookSpecificOutput"]["permissionDecision"], "deny")
        clone.unlink()
        for event in ("PreToolUse", "PostToolUse", "UserPromptExpansion", "SessionStart"):
            out = self.start(event)
            self.assertEqual((out.returncode, out.stdout), (1, ""), event)  # 2 would block
            self.assertEqual(out.stderr, f"Style guides are not enforced: {clone} is missing\n")

    def test_install_replaces_an_entry_from_an_older_version(self):
        settings = self.claude / "settings.json"
        old = {"type": "command", "command": "python3", "args": ["/old/clone/hooks/require_guides.py"], "timeout": 15}
        settings.write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [old]}]}}))
        self.run_it("install")
        self.assertNotIn("/old/clone", settings.read_text())
        self.assertEqual(len(json.loads(settings.read_text())["hooks"]["PreToolUse"]), 1)

    def test_no_settings_yet_and_broken_settings(self):
        self.run_it("install")
        settings = self.claude / "settings.json"
        self.assertIn("hooks", json.loads(settings.read_text()))
        settings.write_text("{ // comment\n}")
        self.assertIn("nothing was changed", self.run_it("install", code=1))
        self.assertEqual(settings.read_text(), "{ // comment\n}")
        self.run_it("remove", code=1)


@unittest.skipIf(os.name == "nt", "builds a PATH out of links")
class TestInProject(Base):
    """What a teammate gets: a clone, an empty home folder, and whatever Python their computer has."""

    def setUp(self):
        super().setUp()
        self.write(self.project / ".claude/skills/task-workflow-style-guide/SKILL.md", "x")
        self.out = self.run_it("install", self.project)
        shutil.rmtree(self.tmp / "home")
        self.clone = self.tmp / "a teammate's clone"
        git = lambda *args: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=self.project, env=self.env, check=True, capture_output=True)
        git("add", "-A")
        git("commit", "-qm", "x")
        git("clone", "-q", ".", str(self.clone))

    def run_it(self, *args):
        out = subprocess.run([sys.executable, str(HOOK), *map(str, args)], capture_output=True, text=True, env=self.env)
        self.assertEqual(out.returncode, 0, out.stderr)
        return out.stdout

    def path_with(self, *pythons):
        folder = self.tmp / "-".join(["bin", *pythons])
        folder.mkdir()
        for name in pythons:
            (folder / name).symlink_to(sys.executable)
        return str(folder)

    def fire(self, event="PreToolUse", path=None, cwd=None, **fields):
        """Run the clone's own settings, as Claude Code does."""
        command = json.loads((self.clone / ".claude/settings.json").read_text(encoding="utf-8"))["hooks"][event][0]["hooks"][0]["command"]
        data = {"hook_event_name": event, "session_id": "s", "cwd": str(cwd or self.clone), "tool_name": "Bash", "tool_input": {"command": "git commit -m x"}, **fields}
        env = {**self.env, "CLAUDE_PROJECT_DIR": str(self.clone), **({"PATH": path} if path else {})}
        out = subprocess.run(["/bin/sh", "-c", command], input=json.dumps(data), capture_output=True, text=True, env=env, cwd=cwd or self.clone)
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

    def test_without_python_nothing_is_blocked_and_one_message_says_so(self):
        path = self.path_with()
        self.assertEqual([self.fire(e, path=path) for e in ("PreToolUse", "PostToolUse", "UserPromptExpansion")], [{}, {}, {}])
        self.assertIn("the check is off", self.fire("SessionStart", path=path, source="startup")["systemMessage"])
        self.assertEqual(self.fire("SessionStart", source="startup"), {})

    def test_a_branch_without_the_script_blocks_nothing(self):
        (self.clone / ".claude/hooks/require_guides.py").unlink()
        self.assertEqual(self.fire(), {})

    def test_the_project_cannot_slip_in_modules(self):
        for module in ("json", "re", "shlex", "fnmatch"):
            for folder in (self.clone, self.clone / ".claude/hooks"):
                self.write(folder / f"{module}.py", "raise SystemExit('planted module ran')")
        self.assertIn("deny", json.dumps(self.fire()))

    def test_links_are_refused_and_nothing_outside_is_touched(self):
        for number, link in enumerate((".claude", ".claude/hooks", ".claude/settings.json", ".claude/hooks/require_guides.py")):
            for target in ("folder", "file", "nothing"):
                with self.subTest(link=link, target=target):
                    other = self.make(f"other-{number}-{target}", "- Style guides: a\n")
                    outside = self.tmp / f"outside-{number}-{target}"
                    if target == "folder":
                        self.write(outside / "settings.json", "{}")
                        self.write(outside / "require_guides.py", "mine")
                    elif target == "file":
                        self.write(outside, "{}")
                    (other / link).parent.mkdir(parents=True, exist_ok=True)
                    (other / link).symlink_to(outside)
                    before = sorted((str(p), p.read_text()) for p in [outside, *outside.rglob("*")] if p.is_file())
                    for word in ("install", "uninstall"):
                        out = subprocess.run([sys.executable, str(HOOK), word, str(other)], capture_output=True, text=True, env=self.env)
                        self.assertEqual((out.returncode, "is a link" in out.stderr), (1, True), out.stderr)
                    self.assertEqual(sorted((str(p), p.read_text()) for p in [outside, *outside.rglob("*")] if p.is_file()), before)
                    self.assertTrue((other / link).is_symlink())
                    self.assertEqual(outside.exists(), target != "nothing")

    def test_other_settings_stay_and_uninstall_takes_out_only_ours(self):
        other = self.make("other", "# Nothing\n")
        mine = {"permissions": {"allow": ["Bash(ls)"]}, "hooks": {"Stop": [{"hooks": [{"type": "command", "command": "mine.sh"}]}]}}
        settings = self.write(other / ".claude/settings.json", json.dumps(mine))
        self.assertIn("names no guides yet", self.run_it("install", other))
        self.run_it("install", other)
        now = json.loads(settings.read_text())
        self.assertEqual((now["permissions"], now["hooks"]["Stop"], len(now["hooks"]["PreToolUse"])), (mine["permissions"], mine["hooks"]["Stop"], 1))
        self.run_it("uninstall", other)
        self.assertEqual(json.loads(settings.read_text()), mine)
        self.assertEqual([p.name for p in (other / ".claude").rglob("*") if p.is_file()], ["settings.json"])
        self.assertIn("django-style-guide is not in .claude/skills", self.out)


if __name__ == "__main__":
    unittest.main()
