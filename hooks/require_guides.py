#!/usr/bin/env python3
"""Claude Code hook: Claude opens a project's style guides before it edits or commits there.

A project opts in with one line in its CLAUDE.md or AGENTS.md. Without the line, nothing happens:

    - Style guides: django, task-to-merge

Then, once per session, the first action a guide covers is refused until Claude has loaded that guide. It makes Claude
open the guide; it cannot make sure that every rule is followed.

    python3 require_guides.py install      add the hook to your Claude settings (~/.claude/settings.json, with a backup)
    python3 require_guides.py uninstall    take it out again

Called without an argument, it is the hook: it reads the event on stdin.
"""
import fnmatch
import json
import os
import re
import shlex
import shutil
import subprocess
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
    "task-to-merge": {"branch", "commit", "request"},
    "release-version": {"tag"},
    "issue-report": {"issue"},
}
LINE = re.compile(r"^\s*(?:[-*]\s+)?\**style guides?\**\s*:\**\s*(.+)$", re.I | re.M)
HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)(\w+)\1([^\n]*)\n.*?\n[ \t]*\2[ \t]*(?=\n|$)", re.S)

CONFIG = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
STATE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "claude-style-guides"
EVENTS = {
    "PreToolUse": "Edit|Write|NotebookEdit|Bash",
    "PostToolUse": "Skill|Read",
    "UserPromptExpansion": None,
    "SessionStart": "clear",
}


# --- what the project asks for ---

def project_of(folder):
    """The top folder of the Git project that holds this folder, or None."""
    folder = Path(folder)
    return next((p for p in (folder, *folder.parents) if (p / ".git").exists()), None)


def guides_of(root):
    for name in ("CLAUDE.md", ".claude/CLAUDE.md", "AGENTS.md"):
        try:
            found = LINE.search((root / name).read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        if found:
            names = re.sub(r"<!--.*", "", found[1]).replace("`", "").split(",")
            return [n.removesuffix(SUFFIX) for n in (n.strip(" .*").lower() for n in names) if n]
    return []


def skill_file(guide, root):
    """Where the guide is installed. None when it isn't: then Claude has no way to load it."""
    for base in (CONFIG / "skills", root / ".claude/skills"):
        path = base / (guide + SUFFIX) / "SKILL.md"
        if path.is_file():
            return path
    return None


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


def changed_files(root):
    """Files that differ from the last commit. Runs no program that the repository's own Git settings name: this happens
    before the user has approved Claude's command, and the project may be a clone of someone else's."""
    def git(*args):
        return subprocess.run(["git", "--no-optional-locks", *args], cwd=root, capture_output=True, text=True,
                              stdin=subprocess.DEVNULL, timeout=6).stdout

    filters = [n for n in git("config", "-z", "--name-only", "--get-regexp", r"^filter\..*\.(clean|smudge|process|required)$").split("\0") if n]
    if any("=" in name for name in filters):
        return []  # -c can't switch these off; the file names in the command still count
    settings = ["core.fsmonitor=false", f"core.hooksPath={os.devnull}", "core.quotepath=off",
                *(name + ("=false" if name.endswith(".required") else "=") for name in filters)]
    out = git(*(part for setting in settings for part in ("-c", setting)),
              "status", "--porcelain", "-uall", "--no-renames", "--ignore-submodules=all")
    return [line[3:].strip('"') for line in out.splitlines()]


def wanted(event):
    """The guides this action needs, as {guide: project}."""
    data, need = event.get("tool_input") or {}, {}
    if event["tool_name"] == "Bash":
        command = data.get("command", "")
        if not re.search(r"\b(git|gh|glab)\b", command):
            return need
        for kind, folder in git_actions(command, event["cwd"]):
            root = project_of(folder)
            guides = guides_of(root) if root else []
            # A commit also covers the files themselves: a shell command may have changed them, with no edit to refuse, or be
            # about to, in the same line as the commit. So the file names in the command count too.
            files = []
            if kind == "commit" and any(g in FILES for g in guides):
                files = changed_files(root) + re.findall(r"[\w./-]+\.\w+", command)
            need.update({g: root for g in guides if kind in COMMANDS.get(g, ()) or any(covers(g, f) for f in files)})
        return need
    path = Path((data.get("file_path") or data.get("notebook_path") or "").replace("\\", "/"))
    root = project_of(path.parent) if path.is_absolute() else None
    if root:
        relative = path.relative_to(root).as_posix()
        need.update({g: root for g in guides_of(root) if covers(g, relative)})
    return need


# --- what Claude has loaded ---

def record_of(event):
    # A subagent starts with an empty memory, so it has a record of its own.
    name = f"{event.get('session_id', '')}.{event.get('agent_id') or 'main'}"
    return STATE / re.sub(r"[^\w.-]", "_", name)


def remember(event, skill):
    guide = skill.split(":")[-1].lstrip("/")
    if not guide.endswith(SUFFIX):
        return
    STATE.mkdir(parents=True, exist_ok=True)
    for old in STATE.iterdir():
        if time.time() - old.stat().st_mtime > 30 * 86400:
            old.unlink(missing_ok=True)
    with record_of(event).open("a", encoding="utf-8") as f:
        f.write(guide.removesuffix(SUFFIX) + "\n")


def loaded(event):
    try:
        return set(record_of(event).read_text(encoding="utf-8").split())
    except OSError:
        return set()


# --- the hook ---

def answer(event):
    name = event.get("hook_event_name")
    if name == "SessionStart":
        record_of(event).unlink(missing_ok=True)
    elif name == "UserPromptExpansion":
        remember(event, event.get("command_name") or "")
    elif name == "PostToolUse":
        data = event.get("tool_input") or {}
        path = Path((data.get("file_path") or "").replace("\\", "/"))
        remember(event, data.get("skill") or (path.parent.name if path.name == "SKILL.md" else ""))
    elif name == "PreToolUse":
        need = wanted(event)
        have = loaded(event) if need else set()
        missing = {g: skill_file(g, root) for g, root in need.items() if g not in have}
        absent = [g + SUFFIX for g, path in missing.items() if path is None]
        first = {g + SUFFIX: path for g, path in missing.items() if path}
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
    return any(str(part).endswith("require_guides.py") for part in [hook.get("command", ""), *(hook.get("args") or [])])


def change_settings(add):
    path = (CONFIG / "settings.json").resolve()
    text = path.read_text(encoding="utf-8") if path.exists() else "{}"
    try:
        settings = json.loads(text)
        hooks = settings.get("hooks") or {}
        kept = {event: [g for g in ({**group, "hooks": [h for h in group["hooks"] if not is_ours(h)]} for group in groups) if g["hooks"]]
                for event, groups in hooks.items()}
    except (ValueError, AttributeError, KeyError, TypeError) as error:
        sys.exit(f"{path} is not in a form this script understands ({error!r}); nothing was changed")
    if add:
        entry = {"type": "command", "command": "python3", "args": [str(Path(__file__).resolve())], "timeout": 15}
        for event, matcher in EVENTS.items():
            kept.setdefault(event, []).append({**({"matcher": matcher} if matcher else {}), "hooks": [entry]})
    settings["hooks"] = {event: groups for event, groups in kept.items() if groups}
    if not settings["hooks"]:
        del settings["hooks"]
    if settings == json.loads(text):
        return print(f"nothing to change in {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        backup = path.with_name(f"{path.name}.bak-{time.strftime('%Y%m%d-%H%M%S')}")
        shutil.copy2(path, backup)
        print(f"backup: {backup}")
    handle, new = tempfile.mkstemp(dir=path.parent, prefix=".settings-")
    with os.fdopen(handle, "w", encoding="utf-8") as f:
        f.write(json.dumps(settings, indent=2, ensure_ascii=False) + "\n")
    os.chmod(new, path.stat().st_mode & 0o777 if path.exists() else 0o600)
    os.replace(new, path)
    print(f"{'added to' if add else 'removed from'} {path}. It applies to new Claude Code sessions.")


if __name__ == "__main__":
    if sys.argv[1:] in (["install"], ["uninstall"]):
        change_settings(sys.argv[1] == "install")
    elif sys.argv[1:]:
        sys.exit(__doc__)
    else:
        reply = answer(json.load(sys.stdin))
        if reply:
            print(json.dumps(reply))
