#!/usr/bin/env python3
"""Claude Code hook: Claude opens a project's style guides before it edits or commits there.

A project opts in with one line in its CLAUDE.md or AGENTS.md. Without the line, nothing happens:

    - Style guides: django, task-workflow

Then, once per session, the first action a guide covers is refused until Claude has loaded that guide. It makes Claude
open the guide; it cannot make sure that every rule is followed.

    python3 require_guides.py install DIR      put the hook in a project, for everyone who clones it
    python3 require_guides.py uninstall DIR    take it out again

Without DIR, it is for you alone, in all projects: ~/.claude/settings.json, with a backup. Called without any argument, it
is the hook, and reads the event on stdin.

In a project (.claude/hooks/) this file is a copy from ATDD-DEV/skills. Don't edit it there: change it in that repository,
then copy it again with its install.sh.
"""
import fnmatch
import json
import os
import re
import shlex
import shutil
import sys
import tempfile
import time
from pathlib import Path

SUFFIX = "-style-guide"
# Which edited files, and which commands, each guide covers.
FILES = {
    "django": ["*.py", "*.html"],
    "flutter": ["*.dart"],
    "changelog": ["CHANGELOG*", "*/CHANGELOG*"],
    "project-docs": ["README.md", "docs/*.md"],
}
COMMANDS = {
    "task-workflow": {"branch", "commit", "request"},
    "release-version": {"tag"},
    "issue-report": {"issue"},
}
# Guides that got another name. Projects may still ask for the old one, or hold a copy under it.
RENAMED = {"task-to-merge": "task-workflow"}
LINE = re.compile(r"^\s*(?:[-*]\s+)?\**style guides?\**\s*:\**\s*(.+)$", re.I | re.M)
HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)(\w+)\1([^\n]*)\n.*?\n[ \t]*\2[ \t]*(?=\n|$)", re.S)

CONFIG = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
STATE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "claude-style-guides"
EVENTS = {
    "PreToolUse": "Edit|Write|NotebookEdit|Bash|PowerShell",
    "PostToolUse": "Skill|Read",
    "UserPromptExpansion": None,
    "SessionStart": "startup|clear",
}
# What your own settings run. "python3 <missing file>" ends with code 2, which Claude Code takes for a refusal, so a moved clone
# would block every action. This ends with code 1 instead: the action goes ahead and the user sees the message.
# It needs -I: with -c alone, Python would import modules from the project that Claude works in.
START = ("import os, runpy, sys; sys.argv = sys.argv[1:]; os.path.isfile(sys.argv[0]) or sys.exit("
         "'Style guides are not enforced: ' + sys.argv[0] + ' is missing'); runpy.run_path(sys.argv[0], run_name='__main__')")
# What a project's settings run, on any computer: Python has another name on some, and a teammate may not have it at all.
# Then nothing is refused, and one message at the start of the session says so. The text is for sh, or Git Bash on Windows.
IN_PROJECT = ".claude/hooks/require_guides.py"
SHARED = (f's="$CLAUDE_PROJECT_DIR/{IN_PROJECT}"; [ ! -f "$s" ] || for p in python3 python py; do '
          '"$p" -I -c "import sys; sys.exit(sys.version_info < (3, 9))" >/dev/null 2>&1 && exec "$p" -I "$s"; done; ')
OFF = """echo '{"systemMessage": "This project asks Claude to open its style guides, but the check is off: it needs Python 3.9 or later."}'"""


# --- what the project asks for ---

def project_of(folder):
    """The top folder of the Git project that holds this folder, or None."""
    folder = Path(folder)
    return next((p for p in (folder, *folder.parents) if (p / ".git").exists()), None)


def guide_name(skill):
    name = skill.removesuffix(SUFFIX)
    return RENAMED.get(name, name)


def guides_of(root):
    for name in ("CLAUDE.md", ".claude/CLAUDE.md", "AGENTS.md"):
        try:
            found = LINE.search((root / name).read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        if found:
            names = re.sub(r"<!--.*", "", found[1]).replace("`", "").split(",")
            return [guide_name(n) for n in (n.strip(" .*").lower() for n in names) if n]
    return []


def skill_file(guide, root):
    """Where the guide is installed. None when it isn't: then Claude has no way to load it."""
    return in_folder(guide, CONFIG / "skills") or in_folder(guide, root / ".claude/skills")


def in_folder(guide, skills):
    names = [guide, *(old for old, new in RENAMED.items() if new == guide)]
    return next((path for name in names if (path := skills / (name + SUFFIX) / "SKILL.md").is_file()), None)


# --- what Claude is about to do ---

def covers(guide, path):
    return any(fnmatch.fnmatch(path, pattern) for pattern in FILES.get(guide, []))


def kind_of(words):
    """branch, commit, request, tag or issue, for a command that makes one."""
    tool, rest = os.path.basename(words[0]), words[1:]
    if tool == "git":
        while rest and rest[0].startswith("-"):
            rest = rest[2:] if rest[0] in ("-C", "-c", "--git-dir", "--work-tree") else rest[1:]
        verb, args = (rest[0], rest[1:]) if rest else ("", [])
        if verb == "commit":
            return "commit"
        if verb == "switch" and any(re.match(r"-[a-zA-Z]*[cC]|--(force-)?create", a) for a in args):
            return "branch"
        if verb == "checkout" and any(re.match(r"-[a-zA-Z]*[bB]$", a) for a in args):
            return "branch"
        if verb == "tag" and any(not a.startswith("-") for a in args) and not re.search(
                r"(^| )(-l|--list|-d|--delete|-v|--verify|-n\d*|--contains|--merged|--no-merged|--points-at|--sort)", " ".join(args)):
            return "tag"
    elif tool in ("gh", "glab") and rest[1:2] and rest[1] in ("create", "new"):
        return {"pr": "request", "mr": "request", "issue": "issue", "release": "tag"}.get(rest[0])
    return None


def git_actions(command, cwd):
    """(kind, folder) for each part of a shell command that makes a branch, commit, request, tag or issue."""
    command = HEREDOC.sub(r"\3\n", command).replace("\\\n", " ")
    try:
        lexer = shlex.shlex(command.replace("\n", " ; "), posix=True, punctuation_chars=";&|()")
        lexer.whitespace_split = True
        lexer.commenters = ""
        tokens = list(lexer)
    except ValueError:  # quotes that don't close: look at the words alone
        tokens = re.sub(r"[;&|()'\"\n]", lambda m: " ; " if m[0] in ";&|\n" else " ", command).split()
    folder, words, found = Path(cwd), [], []

    def at(base, target):
        # A path the shell still has to work out can't be followed; stay in the folder we know.
        return base if re.search(r"[$`*]", target) else base / os.path.expanduser(target)

    for token in [*tokens, ";"]:
        if token and not set(token) <= set(";&|()"):
            words.append(token)
            continue
        while words and (re.match(r"\w+=", words[0]) or words[0] in ("then", "do", "else", "!", "{", "time", "command", "sudo", "if")):
            words = words[1:]
        if words[:1] == ["cd"] and len(words) > 1:
            folder = at(folder, words[-1])
        elif words and (kind := kind_of(words)):
            where = folder
            if os.path.basename(words[0]) == "git" and "-C" in words[:-1]:
                where = at(folder, words[words.index("-C") + 1])
            found.append((kind, where))
        words = []
    return found


def file_guides(command):
    """Guides for the kinds of files that a shell command names."""
    names = re.findall(r"[\w./-]*\w\.\w+", command)
    return {guide for guide in FILES if any(covers(guide, name) for name in names)}


def wanted(event):
    """The guides this action needs, as {guide: project}."""
    data, need = event.get("tool_input") or {}, {}
    if event["tool_name"] in ("Bash", "PowerShell"):
        command = data.get("command", "")
        # A shell command can change files with no edit to refuse, so their guides are due at the commit. They are known from
        # the names in this session's commands. Asking Git instead would run programs that the project's own Git settings
        # name, before the user has approved anything.
        files = file_guides(command)
        note(session_file(event), files)
        for kind, folder in git_actions(command, event["cwd"]):
            root = project_of(folder)
            due = lines_of(session_file(event)) if kind == "commit" else set()
            need.update({g: root for g in (guides_of(root) if root else []) if kind in COMMANDS.get(g, ()) or g in due})
        return need
    path = Path((data.get("file_path") or data.get("notebook_path") or "").replace("\\", "/"))
    root = project_of(path.parent) if path.is_absolute() else None
    if root:
        relative = path.relative_to(root).as_posix()
        need.update({g: root for g in guides_of(root) if covers(g, relative)})
    return need


# --- what Claude has loaded ---

def state_file(event, part):
    return STATE / re.sub(r"[^\w.-]", "_", f"{event.get('session_id', '')}.{part}")


def record_of(event):
    # A subagent starts with an empty memory, so it has a record of its own.
    return state_file(event, event.get("agent_id") or "main")


def session_file(event):
    # Shared with the subagents: one of them may change the files that another commits.
    return state_file(event, "files")


def lines_of(path):
    try:
        return set(path.read_text(encoding="utf-8").split())
    except OSError:
        return set()


def note(path, guides):
    new = set(guides) - lines_of(path)
    if not new:
        return
    STATE.mkdir(parents=True, exist_ok=True)
    for old in STATE.iterdir():
        if time.time() - old.stat().st_mtime > 30 * 86400:
            old.unlink(missing_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write("".join(guide + "\n" for guide in sorted(new)))


def remember(event, skill):
    guide = skill.split(":")[-1].lstrip("/")
    if guide.endswith(SUFFIX):
        note(record_of(event), [guide_name(guide)])


# --- the hook ---

def answer(event):
    name = event.get("hook_event_name")
    if name == "SessionStart":
        record_of(event).unlink(missing_ok=True)
        session_file(event).unlink(missing_ok=True)
    elif name == "UserPromptExpansion":
        remember(event, event.get("command_name") or "")
    elif name == "PostToolUse":
        data = event.get("tool_input") or {}
        path = Path((data.get("file_path") or "").replace("\\", "/"))
        remember(event, data.get("skill") or (path.parent.name if path.name == "SKILL.md" else ""))
    elif name == "PreToolUse":
        need = wanted(event)
        have = lines_of(record_of(event)) if need else set()
        missing = {g: skill_file(g, root) for g, root in need.items() if g not in have}
        absent = [g + SUFFIX for g, path in missing.items() if path is None]
        first = {path.parent.name: path for path in missing.values() if path}
        if first:
            return {"hookSpecificOutput": {
                "hookEventName": "PreToolUse", "permissionDecision": "deny",
                "permissionDecisionReason":
                    f"This project's style guides come first. Load {' and '.join(first)} with the Skill tool, "
                    "check what you already changed against it, then do this again. Needed once per session. Without a Skill tool, read "
                    + " and ".join(str(p) for p in first.values()) + "."}}
        if absent:
            return {"systemMessage": f"This project asks for {', '.join(absent)}, which is not installed on this computer. Going on without it."}
    return None


# --- installing ---

def is_ours(hook):
    return any("require_guides.py" in str(part) for part in [hook.get("command", ""), *(hook.get("args") or [])])


def entry_for(event, project):
    if project:
        return {"type": "command", "command": SHARED + (OFF if event == "SessionStart" else "exit 0"), "timeout": 15}
    return {"type": "command", "command": "python3", "args": ["-I", "-c", START, str(Path(__file__).resolve())], "timeout": 15}


def change_project(project, add):
    if not (project / ".git").exists():
        sys.exit(f"{project} is not the top folder of a Git project")
    copy = project / IN_PROJECT
    for path in (project / ".claude", copy.parent, project / ".claude/settings.json", copy):
        if path.is_symlink():  # it would change a file outside the project, and mean nothing on a teammate's computer
            sys.exit(f"{path} is a link; nothing was changed")
    change_settings(add, project)
    if add:
        copy.parent.mkdir(parents=True, exist_ok=True)
        if not copy.exists() or not copy.samefile(__file__):
            copy.write_bytes(Path(__file__).read_bytes())
        guides = guides_of(project)
        if not guides:
            print("note: CLAUDE.md names no guides yet, so nothing is enforced. Add a line such as: - Style guides: django, task-workflow")
        for guide in guides:
            if not in_folder(guide, project / ".claude/skills"):
                print(f"note: {guide}{SUFFIX} is not in .claude/skills, so it is not enforced for a teammate who doesn't have it")
    else:
        copy.unlink(missing_ok=True)


def change_settings(add, project=None):
    path = ((project / ".claude" if project else CONFIG) / "settings.json").resolve()
    text = path.read_text(encoding="utf-8") if path.exists() else "{}"
    try:
        settings = json.loads(text)
        hooks = settings.get("hooks") or {}
        kept = {event: [g for g in ({**group, "hooks": [h for h in group["hooks"] if not is_ours(h)]} for group in groups) if g["hooks"]]
                for event, groups in hooks.items()}
    except (ValueError, AttributeError, KeyError, TypeError) as error:
        sys.exit(f"{path} is not in a form this script understands ({error!r}); nothing was changed")
    if add:
        for event, matcher in EVENTS.items():
            kept.setdefault(event, []).append({**({"matcher": matcher} if matcher else {}), "hooks": [entry_for(event, project)]})
    settings["hooks"] = {event: groups for event, groups in kept.items() if groups}
    if not settings["hooks"]:
        del settings["hooks"]
    if settings == json.loads(text):
        return print(f"nothing to change in {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and not project:  # a project has its Git history
        backup = path.with_name(f"{path.name}.bak-{time.strftime('%Y%m%d-%H%M%S')}")
        shutil.copy2(path, backup)
        print(f"backup: {backup}")
    handle, new = tempfile.mkstemp(dir=path.parent, prefix=".settings-")
    with os.fdopen(handle, "w", encoding="utf-8") as f:
        f.write(json.dumps(settings, indent=2, ensure_ascii=False) + "\n")
    os.chmod(new, path.stat().st_mode & 0o777 if path.exists() else 0o644 if project else 0o600)
    os.replace(new, path)
    print(f"{'added to' if add else 'removed from'} {path}. It applies to new Claude Code sessions.")


if __name__ == "__main__":
    if sys.argv[1:2] in (["install"], ["uninstall"]) and len(sys.argv) == 3:
        change_project(Path(sys.argv[2]).resolve(), sys.argv[1] == "install")
    elif sys.argv[1:] in (["install"], ["uninstall"]):
        change_settings(sys.argv[1] == "install")
    elif sys.argv[1:]:
        sys.exit(__doc__)
    else:
        reply = answer(json.load(sys.stdin))
        if reply:
            print(json.dumps(reply))
