"""Tests for hooks/require_guides.py, run as Claude Code runs it. Run: python3 -m unittest discover -s tests"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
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
        key = "command" if tool in ("Bash", "PowerShell") else "file_path"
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

    def test_a_byte_order_mark(self):
        """Some editors on Windows, and PowerShell 5.1, put one at the start of a file."""
        self.assertEqual(self.refused("Edit", self.make("marked", "\ufeff- Style guides: django\n") / "a.py"), ["django"])
        self.write(self.project / "spikes/CLAUDE.md", "\ufeff- Style guides: none\n")
        self.assertEqual(self.refused("Edit", self.project / "spikes/a.py"), [])

    def test_the_guides_in_a_list_below_the_line(self):
        for number, text in enumerate(("Style guides:\n\n- django-style-guide\n- changelog\n", "**Style guides:**\n* `changelog`  <!-- x -->\n* django\n",
                                       "- Style guides:\n  - django\n\n  - changelog\n- Tests: pytest\n", "Style guides:\ndjango, changelog\n")):
            shop = self.make(f"list-{number}", text)
            with self.subTest(text):
                self.assertEqual([self.refused("Edit", shop / name) for name in ("a.py", "CHANGELOG.md", "a.txt")], [["django"], ["changelog"], []])

    @unittest.skipUnless(os.name == "nt", "only Windows logs in to a server because of a path")
    def test_a_file_on_a_network_share_is_not_looked_at(self):
        """The user hasn't approved the edit yet. A path with \\\\?\\ in front stands in for a share, so that this test calls nobody."""
        share = "\\\\?\\" + str(self.project)
        for path in (share + "\\a.py", share.replace("\\", "/") + "/a.py"):
            self.assertEqual(self.refused("Edit", path), [], path)
            self.assertEqual(self.refused("Edit", path, cwd=share), ["django"], path)  # the project itself is on the share

    def test_agents_md_and_worktree(self):
        other = self.make("other", "**Style guides:** Django\n", file="AGENTS.md")
        self.assertEqual(self.refused("Edit", other / "a.py"), ["django"])
        tree = self.tmp / "tree"
        self.write(tree / ".git", "gitdir: elsewhere\n")
        self.write(tree / "CLAUDE.md", "- Style guide: django\n")
        self.assertEqual(self.refused("Edit", tree / "a.py"), ["django"])


class TestWhatAGuideCovers(Base):
    """A guide says it in its SKILL.md. So the hook also works for a guide that a project wrote for itself."""

    def guide(self, metadata, name="acme", frontmatter="---\nname: x\ndescription: d\n{}---\n\n# x\n"):
        self.write(self.shop / f".claude/skills/{name}-style-guide/SKILL.md", frontmatter.format(metadata))

    def setUp(self):
        super().setUp()
        self.shop = self.make("shop", "- Style guides: acme-style-guide\n")

    def covered(self, *names):
        return [name for name in names if self.refused("Edit", self.shop / name) == ["acme"]]

    def test_files(self):
        names = ("a.py", "api/a.py", "api/v1/a.ts", "web/api/a.ts", "Dockerfile", "ops/Dockerfile", "README.md")
        for value, found in (('"*.py"', ["a.py", "api/a.py"]), ('"api/*"', ["api/a.py", "api/v1/a.ts"]), ('"api/"', ["api/a.py", "api/v1/a.ts"]),
                             ("'./api/*.ts, *.md'  # ours", ["api/v1/a.ts", "README.md"]), ('["*.md", "a.py"]', ["a.py", "README.md"]),
                             ('\n    - "*.md"\n\n    # ours\n    - a.py', ["a.py", "README.md"]), ('"api/**/*.py, **/Dockerfile"', ["api/a.py", "Dockerfile", "ops/Dockerfile"]),
                             ('"api\\*.ts"', ["api/v1/a.ts"]), ('""', [])):
            with self.subTest(value):
                self.guide(f"metadata:\n  team: web\n  covers-files: {value}\n  other: x\n")
                self.assertEqual(self.covered(*names), found)

    def test_loaded_then_free(self):
        self.guide('metadata:\n  covers-files: "*.py"\n')
        self.load("acme-style-guide")
        self.assertEqual(self.refused("Edit", self.shop / "a.py"), [])

    def test_commands(self):
        self.guide("metadata:\n  covers-commands: Tag, request\n")
        for command, guides in (("git tag v1", ["acme"]), ("gh pr create", ["acme"]), ("git commit -m x", []), ("gh issue create", [])):
            self.assertEqual(self.refused("Bash", command, cwd=self.shop), guides, command)

    def test_files_changed_from_the_shell(self):
        self.guide('metadata:\n  covers-files: "api/*.xyz"\n')
        self.assertEqual(self.refused("Bash", "echo x > api/a.xyz", cwd=self.shop, session="write"), ["acme"])
        self.assertEqual(self.refused("Bash", "python make.py api/a.xyz", cwd=self.shop), [])
        self.assertEqual(self.refused("Bash", "git commit -am x", cwd=self.shop), [])
        self.write(self.shop / "api/a.xyz", "changed by make.py")
        self.assertEqual(self.refused("Bash", "git commit -am x", cwd=self.shop), ["acme"])

    def test_a_guide_does_not_cover_its_own_folder(self):
        """Or Claude has to load it before it can update it. On Windows, CHANGELOG* also matches changelog-style-guide."""
        self.guide('metadata:\n  covers-files: "*"\n')
        self.assertEqual(self.covered(".claude/skills/acme-style-guide/.copied-from", ".claude/skills/other-style-guide/SKILL.md", "acme.py"),
                         [".claude/skills/other-style-guide/SKILL.md", "acme.py"])
        for name in (".copied-from", "SKILL.md"):
            self.assertEqual(self.refused("Write", self.project / ".claude/skills/changelog-style-guide" / name), [], name)

    def test_only_where_the_project_asks_for_it(self):
        self.guide('metadata:\n  covers-files: "*"\n', name="other")
        self.assertEqual(self.refused("Edit", self.shop / "a.py"), [])

    def test_the_guide_decides_and_not_the_list_in_the_hook(self):
        django = self.make("django", "- Style guides: django\n")
        for text, found in (('---\nname: x\nmetadata:\n  covers-files: "*.txt"\n---\n', [[], ["django"]]), ("---\nname: x\n---\n", [["django"], []])):
            self.write(self.claude / "skills/django-style-guide/SKILL.md", text)  # the second is a copy from before guides could say it
            self.assertEqual([self.refused("Edit", django / name) for name in ("a.py", "a.txt")], found)

    def test_what_is_no_metadata_counts_for_nothing(self):
        line = 'covers-files: "*"\n'
        for frontmatter in ("---\nname: x\n---\nmetadata:\n  " + line, "---\n" + line + "---\n", "---\nother:\n  " + line + "---\n", "---\nmetadata:\n  " + line, "", "---"):
            with self.subTest(frontmatter):
                self.guide("", frontmatter=frontmatter)
                self.assertEqual(self.covered("a.py"), [])

    @unittest.skipUnless(os.name == "nt", "only Windows calls a server because of a path")
    def test_a_path_instead_of_a_name_is_not_looked_at(self):
        """A path with \\\\?\\ in front stands in for a server, so that this test calls nobody."""
        self.guide('metadata:\n  covers-files: "*"\n')
        for start in ("\\\\?\\", "//?/"):
            name = start + str(self.shop / ".claude/skills/acme-style-guide")
            other = self.make(f"other{len(name)}{start[0] == '/'}", f"- Style guides: {name}\n")
            self.assertEqual(self.refused("Edit", other / "a.py"), [], name)

    def test_a_path_out_of_the_folder_is_not_looked_at(self):
        self.write(self.tmp / "acme-style-guide/SKILL.md", '---\nmetadata:\n  covers-files: "*"\n---\n')
        for number, name in enumerate(("../../../acme-style-guide", str(self.tmp / "acme-style-guide"))):
            other = self.make(f"path{number}", f"- Style guides: {name}\n")
            self.assertEqual(self.refused("Edit", other / "a.py"), [], name)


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

    def test_after_a_compaction_the_guides_are_due_again(self):
        """Their text may be cut or gone. The files that were changed before it still are."""
        def commit_after(source):
            self.load("django-style-guide", session=source)
            self.assertEqual(self.refused("Bash", "sed -i s/1/2/ shop/views.py", session=source), [])
            self.write(self.project / "shop/views.py", f"changed before {source}")
            self.hook("SessionStart", session=source, source=source)
            self.load("task-workflow-style-guide", session=source)
            return self.refused("Bash", "git commit -am x", session=source)

        self.assertEqual({source: commit_after(source) for source in ("compact", "clear", "startup")}, {"compact": ["django"], "clear": [], "startup": []})
        self.assertEqual(self.refused("Edit", self.project / "a.py", session="compact"), ["django"])
        self.load("django-style-guide", session="compact")
        self.assertEqual(self.refused("Edit", self.project / "a.py", session="compact"), [])

    def test_a_subagent_is_compacted_by_itself(self):
        """Claude Code then sends the event with the subagent's own agent_id."""
        agents = {"main": {}, "a1": {"agent_id": "a1"}, "a2": {"agent_id": "a2"}}
        for who in agents.values():
            self.load("django-style-guide", **who)
        self.hook("SessionStart", source="compact", agent_id="a1")
        self.assertEqual({name: self.refused("Edit", self.project / "a.py", **who) for name, who in agents.items()}, {"main": [], "a1": ["django"], "a2": []})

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

    def test_every_way_to_make_a_branch(self):
        for command in ("git worktree add ../wt -b feat/x origin/main", "git worktree add -B feat/x ../wt", "git worktree add ../wt", "git worktree add --lock --reason 'on a stick' ../wt",
                        "git branch feat/x", "git branch -f feat/x origin/main", "git branch --track feat/x origin/main", "git branch -c old new", "git checkout -bfeat/x",
                        "git checkout -qb feat/x", "git switch --create=feat/x", "git switch --orphan feat/x"):
            with self.subTest(command):
                self.assertEqual(self.refused("Bash", command), ["task-workflow"])
        for command in ("git worktree list", "git worktree add ../wt feat/x", "git worktree add --detach ../wt", "git worktree remove ../wt", "git branch", "git branch -a", "git branch -vv",
                        "git branch -d feat/x", "git branch -D feat/x", "git branch -m old new", "git branch --list 'feat/*'", "git branch --contains abc123", "git branch --merged main",
                        "git branch -u origin/main feat/x", "git branch --show-current", "git branch 2>&1 | head", "git switch -", "git checkout -- -b", "git checkout main -- a.txt"):
            with self.subTest(command):
                self.assertEqual(self.refused("Bash", command), [])

    def test_behind_another_program(self):
        for command in ("timeout 60 git commit -m x", "timeout -k 5 --signal=KILL 60 git commit -m x", "timeout -s KILL 60 git commit -m x", "env A=1 B=2 git commit -m x",
                        "env -u GIT_DIR git commit -m x", "/usr/bin/env git commit -m x", "nohup nice -n 5 git commit -m x", "time -p git commit -m x", "sudo -u bob git commit -m x",
                        "A=1 timeout 60 git commit -m x", "git.exe commit -m x", "if a; then b; elif git commit -m x; then c; fi", "until git commit -m x; do ls; done",
                        "gh -R o/r pr create", "gh pr --repo o/r create", "gh --repo=o/r pr new", "glab -R o/r mr create"):
            with self.subTest(command):
                self.assertEqual(self.refused("Bash", command), ["task-workflow"])
        for command in ("timeout 60 git status", "env", "env A=1", "timeout 60", "timeout 60 echo git commit", "command -v git", "gh -R o/r pr list", "gh -R o/r pr view 1",
                        "gh pr list --search create", "env -C ../other git commit -m x"):  # the last one: in a folder that isn't followed
            with self.subTest(command):
                self.assertEqual(self.refused("Bash", command), [])
        self.assertEqual(self.refused("Bash", "timeout 60 sed -i s/1/2/ a.py"), ["django"])

    def test_blocks_in_powershell(self):
        for command in ("git add -A; if ($?) {git commit -m x}", "git add -A; if ($?) { git commit -m x }", "if ($?) {git commit}", "if ($a) { git push } else {git commit -m x}",
                        "if ($a) {ls} elseif ($b) {git switch -c x}", "try { git commit -m x } catch { 'no' }", "try {ls} finally {git commit -m x}", "foreach ($x in 1..3) {git branch b$x}",
                        "& 'C:\\Program Files\\Git\\cmd\\git.exe' commit -m x", "& {git commit -m x}"):
            with self.subTest(command):
                self.assertEqual(self.refused("PowerShell", command), ["task-workflow"])
        for command in ("if ($?) {git status}", "if ($?) { 'git commit -m x' }", "if ($a) {git push} else {git branch -a}", "if ($?) {git branch}", "git show stash@{0}", "echo ${git} commit",
                        "$h = @{ text = 'git commit' }"):
            with self.subTest(command):
                self.assertEqual(self.refused("PowerShell", command), [])
        self.assertEqual(self.refused("PowerShell", "if ($a) {ls} else {'x' > a.py}"), ["django"])

    def test_the_project_the_command_works_in(self):
        plain = self.make("plain", "")
        for command in (f"cd '{self.project}' && git commit -m x", f"git -C '{self.project}' commit -m x", f"cd / ; cd '{self.project}'; git commit -m x"):
            self.assertEqual(self.refused("Bash", command, cwd=plain), ["task-workflow"], command)
        self.assertEqual(self.refused("Bash", f"cd '{plain}' && git commit -m x"), [])
        self.assertEqual(self.refused("Bash", 'cd "$DIR" && git commit -m x'), ["task-workflow"])  # unknown folder: the current one counts
        self.assertEqual(self.refused("Bash", "cd .. && git commit -m x"), [])
        self.assertEqual(self.refused("Bash", f"(cd '{plain}' && ls); git commit -m x"), ["task-workflow"])

    def test_a_commit_covers_files_changed_from_the_shell(self):
        self.load("task-workflow-style-guide")
        self.assertEqual(self.refused("Bash", "sed -i s/a/b/ notes.txt && git commit -am x"), [])
        self.assertEqual(self.refused("Bash", "sed -i s/0/1/ shop/models.py && git commit -qam x", session="one"), ["django", "task-workflow"])
        self.assertEqual(self.refused("Bash", "cat > shop/views.py <<'E'\nx = 1\nE", agent_id="helper"), ["django"])
        self.load("django-style-guide", agent_id="helper")
        self.assertEqual(self.refused("Bash", "git commit -m x"), [])  # nothing was written yet
        self.assertEqual(self.refused("Bash", "cat > shop/views.py <<'E'\nx = 1\nE", agent_id="helper"), [])
        self.write(self.project / "shop/views.py", "x = 1")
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
        for command in ("sed -i s/0/1/ a.py; git add -A && git commit -m x", "cd sub && echo x > a.py", "echo x | tee a.py", "gh pr create", "git switch -c x"):
            self.assertTrue(self.refused("Bash", command))
        self.assertTrue(self.refused("Edit", self.project / "a.py"))
        self.assertNotRegex(HOOK.read_text(encoding="utf-8"), r"subprocess|os\.(system|popen|exec|spawn)")

    def test_tags_and_issues(self):
        other = self.make("other", "- Style guides: release-version\n")
        for command, guides in (("git tag -a v1 -m x", ["release-version"]), ("git tag v1", ["release-version"]), ("gh release create v1", ["release-version"]),
                                ("git tag -a v1 -m 'Drop the -d flag'", ["release-version"]), ("git tag -am '-l' v1", ["release-version"]), ("git tag --message -d v1", ["release-version"]), ("git tag --message= v1", ["release-version"]),
                                ("git tag -s -u KEY v1 -F notes.txt", ["release-version"]), ("timeout 9 gh -R o/r release create v1", ["release-version"]),
                                ("git tag -n5 'v*'", []), ("git tag --contains abc123", []), ("git tag -v v1", []), ("git tag -l 'v*'", []), ("git tag -d v1", []), ("git tag --sort=-v:refname", []), ("git commit -m x", [])):
            self.assertEqual(self.refused("Bash", command, cwd=other), guides, command)


class TestFolders(Base):
    """A folder can have a line of its own. The nearest one decides."""

    def setUp(self):
        super().setUp()
        self.write(self.claude / "skills/security-style-guide/SKILL.md", "x")
        self.shop = self.make("shop", "- Style guides: django, security, task-workflow\n")

    def asks(self, name, session=None):
        """What Write, Edit and a shell command ask for. It must be the same."""
        path = self.shop / name
        found = [self.refused("Write", path, session=session or name), self.refused("Edit", path, session=session or name),
                 self.refused("Bash", f"echo x > {name}", cwd=self.shop, session=session or name)]
        self.assertEqual(found, [found[0]] * 3)
        return found[0]

    def test_a_folder_without_guides(self):
        self.write(self.shop / "scripts/spikes/CLAUDE.md", "- Style guides: none\n")
        for name in ("scripts/spikes/try.py", "scripts/spikes/deep/er/try.py"):
            self.assertEqual(self.asks(name), [], name)
        for name in ("scripts/other.py", "scripts/spikes.py", "a.py"):
            self.assertEqual(self.asks(name), ["django", "security"], name)

    def test_a_folder_that_keeps_one(self):
        for number, line in enumerate(("- Style guides: security-style-guide", "**Style guide:** `security`  <!-- throwaway -->")):
            self.write(self.shop / f"spikes{number}/AGENTS.md", line + "\n")
            self.assertEqual(self.asks(f"spikes{number}/try.py"), ["security"])

    def test_the_nearest_line_decides(self):
        self.write(self.shop / "a/CLAUDE.md", "- Style guides: none\n")
        self.write(self.shop / "a/b/CLAUDE.md", "- Style guides: django\n")
        self.write(self.shop / "a/b/c/CLAUDE.md", "# Nothing about it\n")
        self.assertEqual([self.asks(n) for n in ("a/x.py", "a/b/x.py", "a/b/c/x.py")], [[], ["django"], ["django"]])

    def test_a_line_about_something_else_changes_nothing(self):
        for number, line in enumerate(("Style guide: see docs/style.md", "- Style guide: PEP 8", "Style guides: none of these apply, really")):
            self.write(self.shop / f"f{number}/CLAUDE.md", line + "\n")
            self.assertEqual(self.asks(f"f{number}/x.py"), ["django", "security"], line)

    def test_a_line_with_nothing_on_it_never_switches_guides_off(self):
        for number, text in enumerate(("Style guides:\n", "**Style guides:**  <!-- later -->\n", "- Style guides: \n- Tests: none\n", "Style guides:\n\n- Use tabs\n- none of Black\n")):
            self.write(self.shop / f"e{number}/CLAUDE.md", text)
            self.assertEqual(self.asks(f"e{number}/x.py"), ["django", "security"], text)

    def test_a_list_below_the_line(self):
        for number, (text, guides) in enumerate((("Style guides:\n\n- django-style-guide\n", ["django"]), ("- Style guides:\n  - none\n- Tests: x\n", []))):
            self.write(self.shop / f"l{number}/CLAUDE.md", text)
            self.assertEqual(self.asks(f"l{number}/x.py"), guides, text)

    def test_commits_branches_and_requests_still_ask(self):
        self.write(self.shop / "spikes/CLAUDE.md", "- Style guides: none\n")
        for command in ("git commit -m x", "git switch -c fix/1-a", "gh pr create", "git add spikes/try.py && git commit -m x"):
            for cwd in (self.shop, self.shop / "spikes"):
                self.assertEqual(self.refused("Bash", command.replace("spikes/", "") if cwd != self.shop else command, cwd=cwd, session="s2"), ["task-workflow"], command)
        self.assertEqual(self.refused("Bash", "git add spikes/try.py other.py && git commit -m x", cwd=self.shop, session="s3"), ["django", "security", "task-workflow"])

    def test_a_whole_project_without_guides(self):
        self.assertEqual(self.refused("Edit", self.make("none", "- Style guides: none\n") / "a.py"), [])


class TestCommit(Base):
    """A commit asks for the guides of the files that commands in this session changed, in this project."""

    def setUp(self):
        super().setUp()
        self.view = self.write(self.project / "shop/views.py", "x = 1\n")
        self.other = self.make("other", "- Style guides: django\n")
        self.plain = self.make("plain", "")
        self.number = 0

    def after(self, command, change=None, commit="git add -A && git commit -m x", cwd=None, tool="Bash", where=None):
        """What a commit asks for, after Claude ran this command and it did this change."""
        self.number += 1
        session = f"n{self.number}"
        self.load("task-workflow-style-guide", session=session)
        self.assertEqual(self.refused(tool, command, session=session, cwd=cwd), [], "the command itself")
        if change:
            change()
        return self.refused("Bash", commit, session=session, cwd=where)

    def grow(self, path=None):
        path = path or self.view
        return lambda: self.write(path, (path.read_text(encoding="utf-8") if path.exists() else "") + "y = 2\n")

    def test_a_file_that_did_not_change_does_not_count(self):
        for command in ("cat shop/views.py", "grep -n x shop/views.py", "head shop/views.py | sort", "ls shop/*.py", "git diff shop/views.py", "git log -- shop/views.py",
                        "cat > notes.txt <<'E'\nsee shop/views.py\nE", "cat < shop/views.py > notes.txt", "sed -n 1,5p shop/views.py", "find . -name '*.py'",
                        # nobody has to list these as commands that only read
                        "python3 -m pytest shop/views.py", "ruff check shop/views.py", "frob shop/views.py", "python3 manage.py test", "awk 1 shop/views.py",
                        "find . -name '*.py' -exec grep -l x {} +", "find . -name '*.py' | xargs -n 1 wc -l", "cat $D/views.py", "curl -s https://example.com/a.py",
                        "gh issue create --title 'views.py is slow'", "git switch -c fix/views.py"):
            with self.subTest(command):
                if "switch" in command or "gh " in command:
                    self.assertEqual(self.after(command.replace("git switch -c", "echo")), [])
                else:
                    self.assertEqual(self.after(command), [])

    def test_a_file_that_changed_counts_whatever_changed_it(self):
        self.view.with_name("old.txt").write_text("x", encoding="utf-8")
        for command in ("frob shop/views.py", "perl -pi -e s/1/2/ shop/views.py", "bash -c 'echo x > shop/views.py'", "F=shop/views.py; echo x >> $F", "ruff format shop/*.py",
                        "python3 - <<'E'\nopen('shop/views.py', 'a').write('x')\nE", "git apply <<'E'\n--- a/shop/views.py\n+++ b/shop/views.py\nE", "cd shop && frob views.py",
                        f"frob '{self.view}'", f"cat '{self.view}'; make"):
            with self.subTest(command):
                self.assertEqual(self.after(command, self.grow()), ["django"])
        for name, change in (("shop/new.py", self.grow(self.project / "shop/new.py")), ("shop/moved.py", lambda: (self.project / "shop/old.txt").rename(self.project / "shop/moved.py")),
                             ("shop/views.py", self.view.unlink)):
            self.assertEqual(self.after(f"frob {name}", change), ["django"], name)

    def test_the_state_from_before_the_first_command_counts(self):
        self.load("task-workflow-style-guide")
        self.refused("Bash", "frob shop/views.py")
        self.grow()()
        self.refused("Bash", "cat shop/views.py")
        self.assertEqual(self.refused("Bash", "git commit -am x"), ["django"])

    def test_names_that_cannot_be_worked_out_count(self):
        for command in ("frob $D/views.py", "echo x > $F.py", "echo x > \"$(pwd)/a.py\"", "cd \"$D\" && frob views.py", "find . -name '*.py' -delete", "find . -name '*.py' -exec sed -i s/1/2/ {} +",
                        "grep -rl x --include='*.py' . | xargs sed -i s/1/2/", "python3 - <<'E'\nopen(f'{d}/a.py', 'w')\nE", "perl -pi -e s/1/2/ {a,b}.py"):
            with self.subTest(command):
                self.assertEqual(self.after(command), ["django"])

    def test_files_given_to_git_count(self):
        for command in ("git add shop/views.py", "git rm -q shop/views.py", "git mv shop/views.py shop/v.py", "git -C shop add views.py"):
            self.assertEqual(self.after(command, commit="git commit -m x"), ["django"], command)
        for commit, guides in (("git commit -m x shop/views.py", ["django"]), ("git add shop/views.py && git commit -m x", ["django"]), ("frob shop/views.py; git commit -am x", ["django"]),
                               ("git commit -m shop/views.py", []), ("git commit -am 'Fix shop/views.py'", []), ("git diff shop/views.py && git commit -m x", []),
                               ("git commit -F - <<'E'\nFix shop/views.py\nE", []), ("cat > m.txt <<'E'\nFix shop/views.py\nE\ngit commit -F m.txt", []),
                               ("git commit -m \"$(cat <<'E'\nFix shop/views.py\nE\n)\"", []), ("git commit -m x; frob shop/views.py", []),
                               ("python3 - <<'E'\nopen('shop/views.py', 'a')\nE\ngit commit -am x", ["django"])):
            with self.subTest(commit):
                self.assertEqual(self.after("ls", commit=commit), guides)

    def test_reading_in_powershell_asks_for_nothing(self):
        for command in ("Get-Content shop\\views.py", "gc shop\\views.py -Raw", "GET-CONTENT shop/views.py | Select-String x", "Get-ChildItem -Recurse -Filter *.py", "gci shop/*.py | Select-Object Name",
                        "Test-Path shop\\views.py", "$text = Get-Content shop\\views.py", "Get-ChildItem *.py | ForEach-Object { $_.Name }", "dir *.py | % { Get-Content $_ }", "dir *.py | % { (Get-Content $_).Length }",
                        "(Get-ChildItem shop/*.py).Count", "$m = @'\nFix shop/views.py\n'@"):
            with self.subTest(command):
                self.assertEqual(self.after(command, tool="PowerShell"), [])
                self.assertEqual(self.after("ls", commit="ls"), [])
                self.number += 1
                self.load("task-workflow-style-guide", session=f"p{self.number}")
                self.assertEqual(self.refused("PowerShell", command + "; git commit -m docs", session=f"p{self.number}"), [])
        for command in ("Get-Content $dir\\views.py", "Select-String -Path \"$root\\*.py\" -Pattern foo"):
            self.assertEqual(self.after(command, tool="PowerShell"), [], command)

    def test_changing_in_powershell_still_counts(self):
        for command in ("Set-Content shop\\views.py x", "(Get-Content shop\\views.py) -replace 'a', 'b' | Set-Content shop\\views.py", "$x = frob shop\\views.py"):
            with self.subTest(command):
                self.assertEqual(self.after(command, self.grow(), tool="PowerShell"), ["django"])
        for command in ("Get-ChildItem -Recurse -Filter *.py | Remove-Item", "gci -r *.py | % { Set-Content $_ x }", "gci -r *.py | ForEach-Object -Process { Set-Content $_ x }", "dir *.py | ForEach-Object { (Get-Content $_) -replace 'a', 'b' | Set-Content $_ }",
                        "Get-ChildItem *.py | Where-Object Length | ForEach-Object {ruff format $_}", "dir *.py | % { $_.Delete() }", "dir *.py | % {if ($_.Length) {Get-Content $_} elseif ($a) {ruff format $_}}", "dir *.py | % {Get-Content $_} | % {ruff format $_}", "Set-Content $dir\\views.py x"):
            with self.subTest(command):  # what changes doesn't show in the command
                self.assertEqual(self.after(command, tool="PowerShell"), ["django"])

    def test_only_files_of_the_project_that_is_committed(self):
        theirs = self.write(self.other / "app.py", "x")
        frob = f"frob '{theirs}'"
        self.assertEqual(self.after(frob, self.grow(theirs)), [])
        for commit, where in (("git commit -m x", self.other), (f"cd '{self.other}' && git commit -m x", None), (f"git -C '{self.other}' commit -m x", None)):
            self.assertEqual(self.after(frob, self.grow(theirs), commit, where=where), ["django"], commit)
        for command in (f"cd '{self.other}' && frob app.py", f"git -C '{self.other}' add app.py", f"cd '{self.other}' && frob $D/a.py"):
            self.assertEqual(self.after(command, self.grow(theirs)), [], command)
            self.assertEqual(self.after(command, self.grow(theirs), where=self.other), ["django"], command)
        sed = f"sed -i s/1/2/ '{self.plain}/app.py'"  # a project that names no guide
        self.assertEqual(self.after(sed, self.grow(self.plain / "app.py")), [])
        self.assertEqual(self.after(sed, self.grow(self.plain / "app.py"), where=self.plain), [])

    def test_the_line_of_the_folder_counts_here_too(self):
        self.write(self.project / "spikes/CLAUDE.md", "- Style guides: none\n")
        self.assertEqual(self.after("frob spikes/try.py", self.grow(self.project / "spikes/try.py")), [])
        self.assertEqual(self.after("git add spikes/try.py"), [])

    def test_a_record_of_the_older_hook(self):
        self.load("task-workflow-style-guide")
        for path in (self.tmp / "home/.cache/claude-style-guides").iterdir():
            self.write(path.with_name("s1.files"), "django\nsecurity\n")
        self.assertEqual(self.refused("Bash", "git commit -m x"), [])


class TestAfterAScript(Base):
    """A script doesn't show that it writes a file, so it goes ahead. The guide is asked for right after it, not only at the commit."""
    SCRIPT = "python3 - <<'E'\nopen('shop/views.py', 'a').write('x')\nE"

    def setUp(self):
        super().setUp()
        self.view = self.write(self.project / "shop/views.py", "x = 1\n")
        self.load("task-workflow-style-guide")

    def run_script(self, command=SCRIPT, path=None, tool="Bash", **kw):
        """Claude runs this command, and it changes the file."""
        self.assertEqual(self.refused(tool, command, **kw), [], "the command itself")
        path = path or self.view
        self.write(path, (path.read_text(encoding="utf-8") if path.exists() else "") + "y = 2\n")

    def test_the_next_change_is_refused_until_the_guide_is_loaded(self):
        for number, (tool, value) in enumerate((("Bash", "python3 -m pytest"), ("Bash", "git push"), ("PowerShell", "python -m pytest"), ("Edit", self.project / "notes.txt"),
                                                ("Bash", self.SCRIPT), ("Bash", "cat notes.txt > b.txt"), ("Bash", "cat a 2>/dev/null > b.txt"))):
            with self.subTest(value):
                one = {"session": f"n{number}"}
                self.load("task-workflow-style-guide", **one)
                self.run_script(**one)
                self.assertEqual(self.refused(tool, value, **one), ["django"])
                self.assertEqual(self.refused(tool, value, **one), ["django"], "asked until it is loaded")
                self.load("django-style-guide", **one)
                self.assertEqual(self.refused(tool, value, **one), [])

    def test_every_way_to_name_the_file(self):
        for number, (tool, command) in enumerate((("Bash", "perl -pi -e s/1/2/ shop/views.py"), ("Bash", "ruff format shop/*.py"), ("Bash", "cd shop && frob views.py"), ("Bash", f"frob '{self.view}'"),
                                                  ("PowerShell", "Set-Content shop\\views.py x"))):
            with self.subTest(command):
                one = {"session": f"w{number}"}
                self.run_script(command, tool=tool, **one)
                self.assertEqual(self.refused("Bash", "make", **one), ["django"])

    def test_a_new_file_and_a_deleted_one(self):
        self.run_script("frob shop/new.py", self.project / "shop/new.py")
        self.assertEqual(self.refused("Bash", "make"), ["django"])
        self.assertEqual(self.refused("Bash", "frob shop/views.py", session="two"), [])
        self.view.unlink()
        self.assertEqual(self.refused("Bash", "make", session="two"), ["django"])

    def test_looking_goes_ahead_and_forgets_nothing(self):
        self.run_script()
        for command in ("cat shop/views.py", "git diff", "git status && ls", "cd shop", "git diff --stat; cat CLAUDE.md AGENTS.md 2>/dev/null", "grep -rn x . 2>&1 | head"):
            self.assertEqual(self.refused("Bash", command), [], command)
        for command in ("Get-Content shop\\views.py", "Get-ChildItem shop 2>$null"):
            self.assertEqual(self.refused("PowerShell", command), [], command)
        self.assertEqual(self.refused("Bash", "make"), ["django"])

    def test_a_command_that_only_read_the_file(self):
        for command in ("python3 -m pytest shop/views.py", "ruff check shop/views.py", self.SCRIPT):
            self.assertEqual(self.refused("Bash", command), [])
            self.assertEqual(self.refused("Bash", "make"), [], command)

    def test_nothing_is_asked_when_the_guide_is_loaded(self):
        self.load("django-style-guide")
        self.run_script()
        self.assertEqual(self.refused("Bash", "make"), [])

    def test_only_what_the_last_command_did(self):
        """A later change, such as one by the user, is no reason to stop Claude in something else. The commit still asks."""
        self.assertEqual(self.refused("Bash", "frob shop/views.py"), [])
        self.assertEqual(self.refused("Bash", "make"), [])
        self.write(self.view, "changed in an editor")
        self.assertEqual(self.refused("Bash", "make"), [])
        self.assertEqual(self.refused("Bash", "git commit -am x"), ["django"])

    def test_a_change_that_comes_later_is_caught_at_the_commit(self):
        self.assertEqual(self.refused("Bash", "frob shop/views.py &"), [])
        self.assertEqual(self.refused("Bash", "make"), [])
        self.write(self.view, "it was still running")
        self.assertEqual(self.refused("Bash", "git commit -am x"), ["django"])

    def test_another_agent_is_not_stopped(self):
        self.run_script(agent_id="a1")
        self.assertEqual(self.refused("Bash", "make"), [])
        self.assertEqual(self.refused("Bash", "make", agent_id="a2"), [])
        self.assertEqual(self.refused("Bash", "make", agent_id="a1"), ["django"])

    def test_a_guide_that_is_not_installed_says_nothing_here(self):
        other = self.make("other", "- Style guides: flutter\n")
        self.run_script(f"frob '{other}/a.dart'", other / "a.dart")
        self.assertEqual(self.hook("PreToolUse", tool_name="Bash", tool_input={"command": "make"}), {})

    def test_a_record_that_is_half_written(self):
        self.run_script()
        record, = (self.tmp / "home/.cache/claude-style-guides").glob("*.last")
        record.write_text(record.read_text(encoding="utf-8")[:-5], encoding="utf-8")
        self.assertEqual(self.refused("Bash", "make"), [])
        self.assertEqual(self.refused("Bash", "git commit -am x"), ["django"])


class TestShellWrites(Base):
    """A shell command that clearly writes a file is refused like an edit. One that doesn't must go ahead: the commit still checks it."""

    def each(self, commands, guides, tool="Bash", **kw):
        for command in commands:
            with self.subTest(command):
                self.assertEqual(self.refused(tool, command, **kw), guides)

    def test_refused_until_loaded(self):
        writes = {
            ">": "echo x > shop/report.py",
            ">>": "printf x >> shop/report.py",
            "tee": "echo x | tee shop/report.py",
            "tee -a": "echo x | tee -a shop/report.py",
            "sed -i": "sed -i s/1/2/ shop/report.py",
            "heredoc": "cat > shop/report.py <<'E'\nprint(1)\nE",
        }
        for name, command in writes.items():
            with self.subTest(name):
                self.assertEqual(self.refused("Bash", command, session=name), ["django"])
                self.load("django-style-guide", session=name)
                self.assertEqual(self.refused("Bash", command, session=name), [])

    def test_other_ways_to_write_the_same(self):
        self.each(("echo x >shop/a.py", "echo x>a.py", "echo x >| a.py", "make &> a.py", "make &>>a.py", "make >& a.py", "make 2> a.py", "> a.py", "echo x > 'my file.py'",
                   'echo x > "shop"/a.py', "cat <<E > a.py\nx\nE", "cat > a.py <<-E\n\tx\n\tE", "cat > a.py <<E\nE", "ls; echo x > a.py; ls", "ls\necho x > a.py",
                   "echo x \\\n  > a.py", "if true; then echo x > a.py; fi", "(echo x > a.py)", "echo $(date) > a.py", "echo it\\'s > a.py", "echo 'don'\\''t' > a.py",
                   'echo "$(grep "x" b.txt)" > a.py', "echo x > a.py 2>&1", "python3 - <<'E' > a.py\nprint('\"')\nE", "cat <<<x > a.py",
                   "echo x | tee notes.txt a.py", "echo x | sudo tee a.py > /dev/null", "X=1 tee a.py < b", "sed -i.bak s/1/2/ a.py", "sed -i '' s/1/2/ a.py",
                   "sed -Ei 's/(1)/2/; s/3/4/' a.py", "sed -i -e s/1/2/ -e s/3/4/ a.py", "sed --in-place=.bak --expression=s/1/2/ a.py", "sed -n -i -f fix.sed a.py",
                   "sed -i s/1/2/ notes.txt shop/*.py", "/usr/bin/sed -i s/1/2/ a.py"), ["django"])

    def test_nothing_that_is_not_a_write(self):
        self.each((
            # quotes, heredoc text and comments
            "echo 'x > a.py'", 'echo "x > a.py"', 'echo "a \\" > a.py"', "echo x \\> a.py", "echo $'it\\'s > a.py'", 'echo "$(grep "a > b.py" notes.txt)"',
            'echo "$(echo "$(echo "x > a.py")")"', "cat > notes.txt <<'E'\necho x > a.py\nE", "cat > notes.txt <<E\n  E\necho x > a.py\nE", "cat > notes.txt <<E\nE\nls",
            "gh issue create --body \"$(cat <<'E'\nIt's: echo x > a.py\nE\n)\"", "ls  # not > a.py", "ls # don't\nls # it's > a.py", "[[ $a > b.py ]] && ls",
            # other places and other directions
            "python3 a.py 2>&1", "python3 a.py > /dev/null 2>&1", "python3 a.py &> /dev/null", "python3 a.py >&2", "python3 a.py 2>&- | tee out.txt", "python3 < a.py",
            "python3 a.py > out.txt", "cat a.py | tee", "python3 a.py 2> >(cat)",
            # sed that only reads, or a script that looks like a file
            "sed s/1/2/ a.py", "sed -n 1,5p a.py", "sed -e s/-i/x/ a.py", "sed -i s/a.py/b.py notes.txt", "sed -i -e s/a.py/b.py -- notes.txt", "sed -f fix.py -i notes.txt",
            "grep tee a.py", "echo sed -i s/1/2/ a.py",
            # not clear enough to refuse
            "cat > a.py <<'E'\nnever closed", "echo 'never closed > a.py", "echo x > $F.py", "echo x > `name`.py", "echo x > $(name).py",
        ), [])

    def test_the_project_of_the_file(self):
        plain = self.make("plain", "")
        (self.tmp / "loose").mkdir()
        (self.project / "sub").mkdir()
        self.each((f"cd '{self.project}' && echo x > a.py", f"cd '{self.project}/sub'; echo x | tee ../a.py", f"echo x > '{self.project}/new/a.py'", "echo x > '../my shop/a.py'",
                   f"cd '{self.project}' > /dev/null && sed -i s/1/2/ a.py", f'cd "$D"; cd \'{self.project}\'; echo x > a.py', f'cd "$D"; echo x > \'{self.project}/a.py\'',
                   f"(cd '{self.project}' && echo x > a.py)"), ["django"], cwd=plain)
        self.each((f"(cd '{self.project}' && ls); echo x > a.py", f"D=$(cd '{self.project}' && pwd); echo x > a.py"), [], cwd=plain)
        self.each((f"cd '{plain}' && echo x > a.py", f"echo x > '{plain}/a.py'", "echo x > ../loose/a.py", "echo x > ../a.py", f"cd '{self.tmp}/loose' && sed -i s/1/2/ a.py",
                   "cd .. && echo x > a.py", "cd && echo x > a.py", "echo x > ~/a.py"), [])
        self.each(('cd "$DIR" && echo x > a.py', "cd $(mktemp -d) && cat > a.py <<'E'\nx\nE", "cd - && echo x > a.py", 'cd "$DIR"; cd sub; echo x > a.py',
                   "pushd sub; popd; echo x > a.py"), [])  # it could be a temporary folder
        self.each((f"(cd '{plain}'; ls); echo x > a.py", '(cd "$DIR"; ls); echo x > a.py'), ["django"])

    def test_every_guide_that_covers_the_files(self):
        other = self.make("other", "- Style guides: changelog\n")
        self.assertEqual(self.refused("Bash", f"echo x > a.py; echo x > '{other}/CHANGELOG.md'"), ["django", "changelog"])
        self.assertEqual(self.refused("Bash", f"echo x > '{other}/a.py'"), [])

    def test_powershell(self):
        self.each(("'x' > shop\\a.py", '"C:\\dir\\" > a.py', "'x' | tee a.py", "@'\nit's\n'@ > a.py", "'x' >> .\\a.py", "cd shop; 'x' > a.py",
                   f"cd '{self.project}\\shop'; 'x' > ..\\a.py"), ["django"], tool="PowerShell")
        self.each(("echo 'x > a.py'", 'echo "a `" > a.py"', "@'\nit's > a.py\n'@ > notes.txt", "<# x > a.py #> ls", "'x' > $null", "'x' > $env:TEMP\\a.py", "python a.py 2>&1",
                   f"Set-Location '{self.tmp}'; 'x' > a.py", "Set-Location -Path $env:TEMP; 'x' > a.py"), [], tool="PowerShell")

    @unittest.skipUnless(os.name == "nt", "how Git Bash writes a path on Windows")
    def test_git_bash_paths(self):
        plain = self.make("plain", "")
        project = f"/{self.project.drive[0].lower()}{self.project.as_posix()[2:]}"
        self.each((f"echo x > '{project}/a.py'", f"cd '{project}' && echo x > a.py"), ["django"], cwd=plain)
        self.assertEqual(self.refused("Bash", f"cd '{project}' && git commit -m x", cwd=plain, session="s2"), ["task-workflow"])

    def test_a_long_command_takes_no_time(self):
        for command in ('"$(' * 5000, "\"$(x) " * 5000, "cat <<E " * 2000, "'\"" * 5001, "echo '" + "x > y " * 50000 + "' > a.txt", "[[ " * 5000, "(" * 20000,
                        "echo " + "x" * 200000, "x." * 50000, "a/" * 5000 + "b.py", "; ".join(f"cd d{i}; frob f{i}.py" for i in range(300)), "; ".join(f"cd /d{i}; F=f{i}.py" for i in range(1000)),
                        "env " * 50000 + "ls", "timeout 5 " * 30000 + "ls", "git branch -a " + "x " * 10000, "git tag -" + "a" * 100000 + " v1",
                        "cat <<'E'\n" + "".join(f"shop/f{i}.py\n" for i in range(3000)) + "E"):
            with self.subTest(command[:10]):
                start = time.monotonic()
                self.refused("Bash", command)
                self.assertLess(time.monotonic() - start, 10)  # Claude Code stops the hook after 15 seconds. GitHub's Intel Macs are slow: up to 4 here.


class TestLongFiles(Base):
    def test_many_blank_lines_take_no_time(self):
        for text, guides in (("# Shop" + "\n" * 50000 + "text\n", []), ("\n" * 50000 + "- Style guides: django\n", ["django"]), ("Style guides:" + "\n" * 50000, []), ("Style guides:\n- a" + "\n" * 50000 + "x", []),
                             ("- Style guides:" + " " * 50000 + "\n", [])):
            self.write(self.project / "CLAUDE.md", text)
            start = time.monotonic()
            self.assertEqual(self.refused("Edit", self.project / "a.py"), guides, text[:30].strip())
            self.assertLess(time.monotonic() - start, 5)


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
        """What the hook answers, when all goes well."""
        out = self.run_settings(event, path, cwd, **fields)
        self.assertEqual((out.returncode, out.stderr), (0, ""))
        return json.loads(out.stdout) if out.stdout else {}

    def run_settings(self, event="PreToolUse", path=None, cwd=None, system=None, **fields):
        """Run the clone's own settings, as Claude Code does."""
        hooks = json.loads((self.clone / ".claude/settings.json").read_text(encoding="utf-8"))["hooks"][event][0]["hooks"]
        command = hooks[-1]["command"]  # at the start of a session, the first one is the reminder
        data = {"hook_event_name": event, "session_id": "s", "cwd": str(cwd or self.clone), "tool_name": "Bash", "tool_input": {"command": "git commit -m x"}, **fields}
        env = {**self.env, "CLAUDE_PROJECT_DIR": str(self.clone), **({"PATH": path} if path else {}), **({"OS": system} if system else {})}
        return subprocess.run([SHELL, "-c", command], input=json.dumps(data), capture_output=True, encoding="utf-8", env=env, cwd=cwd or self.clone)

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
        for body in ("echo Python was not found; exit 9", "exit 1"):  # the Microsoft Store's stand-in; any other failure
            self.write(Path(path) / "python3", f"#!/bin/sh\n{body}\n").chmod(0o755)
            for system in ("Linux", "Windows_NT"):
                self.assertIn('"deny"', self.run_settings(path=path, system=system).stdout)

    def test_an_old_python_is_passed_over(self):
        path = self.path_with("python")
        old = "import sys; sys.version_info = (3, 8, 18); sys.argv = sys.argv[1:]; exec(sys.argv.pop(0))"
        # Called as: python3 -I -c CODE FILE
        self.write(Path(path) / "python3", f"#!/bin/sh\nexec '{Path(sys.executable).as_posix()}' -I -c '{old}' \"$3\" \"$4\"\n").chmod(0o755)
        self.assertIn('"deny"', self.run_settings(path=path, system="Linux").stdout)
        (Path(path) / "python").unlink()
        self.assertEqual(self.run_settings(path=path, system="Linux").stdout, "")

    def test_python_starts_only_once(self):
        """On Windows, each start can take longer than all the rest. There, python3 is often a launcher that is slower than python."""
        path = self.path_with("python3", "python", "py")
        log = self.tmp / "started"
        for name in ("python3", "python", "py"):
            script = (Path(path) / name).read_text(encoding="utf-8")
            self.write(Path(path) / name, script.replace("exec", f"echo {name} >> '{log.as_posix()}'\nexec")).chmod(0o755)
        for system, first in (("Linux", "python3"), ("Windows_NT", "python")):
            log.unlink(missing_ok=True)
            self.assertIn('"deny"', self.run_settings(path=path, system=system).stdout)
            self.assertEqual(log.read_text(encoding="utf-8").split(), [first], system)

    def test_an_error_in_the_hook_is_shown_and_blocks_nothing(self):
        script = self.clone / ".claude/hooks/require_guides.py"
        self.write(script, script.read_text(encoding="utf-8").replace("def answer(event):\n", "def answer(event):\n    raise ValueError('broken')\n"))
        out = self.run_settings()
        self.assertEqual((out.returncode, out.stdout), (70, ""))  # only 2 blocks
        self.assertEqual(out.stderr.count("ValueError: broken"), 1, "another Python tried it again")
        self.assertIn("require_guides.py", out.stderr)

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

    def test_the_hook_runs_when_guides_have_to_be_loaded_again(self):
        self.assertEqual([group["matcher"] for group in self.events["SessionStart"]], ["startup|clear|compact"])

    def test_every_hook_can_be_found_again_to_remove_it(self):
        self.assertTrue(all("require_guides.py" in hook["command"] for hook in self.hooks))

    def test_the_reminder_is_plain_text_for_any_shell(self):
        reminder = self.events["SessionStart"][0]["hooks"][0]["command"]
        self.assertRegex(reminder, r"^echo '[^'$`\\\\]+'$")

    def test_the_reminder_asks_for_a_guide_only_when_it_is_needed(self):
        reminder = self.events["SessionStart"][0]["hooks"][0]["command"]
        self.assertIn("Load each style guide before the first action it covers", reminder)
        self.assertNotIn("before the first change", reminder)


if __name__ == "__main__":
    unittest.main()
