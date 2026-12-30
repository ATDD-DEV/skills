#!/usr/bin/env python3
"""Claude Code hook: Claude opens a project's style guides before it edits or commits there.

A project opts in with one line in its CLAUDE.md or AGENTS.md. Without the line, nothing happens:

    - Style guides: django-style-guide, task-workflow-style-guide

Then, once per session, the first action a guide covers is refused until Claude has loaded that guide. It makes Claude
open the guide; it cannot make sure that every rule is followed.
When Claude Code compacts the conversation, it starts over, because the text of a guide may be cut or gone.

It reads the event on stdin. The project's .claude/settings.json runs it, with what is in settings.json next to this file.

In a project (.claude/hooks/) this file is a copy from ATDD-DEV/skills. Don't edit it there: change it in that repository,
then run /atdd-skills:update.
"""
import fnmatch
import json
import os
import re
import sys
import time
from pathlib import Path

SUFFIX = "-style-guide"
# Which edited files, and which commands, each guide covers.
FILES = {
    "django": ["*.py", "*.html"],
    "flutter": ["*.dart"],
    "changelog": ["CHANGELOG*", "*/CHANGELOG*"],
    "project-docs": ["README.md", "docs/*.md"],
    # All code, not only files with a name like "login": the usual hole is a plain view that shows someone else's data.
    "security": [
        *("*." + kind for kind in (
            "py js jsx mjs cjs ts tsx vue svelte html php rb go rs java kt kts swift m dart cs c cc cpp h sh ps1 sql tf gradle").split()),
        # Settings, secrets and packages
        ".env*", "*/.env*", "*.yml", "*.yaml", "Dockerfile*", "*/Dockerfile*", "*package.json", "*requirements*.txt", "*pyproject.toml",
        "*AndroidManifest.xml", "*Info.plist",
    ],
}
COMMANDS = {
    "task-workflow": {"branch", "commit", "request"},
    "release-version": {"tag"},
    "issue-report": {"issue"},
}
# Guides that got another name. Projects may still ask for the old one, or hold a copy under it.
RENAMED = {"task-to-merge": "task-workflow"}
LINE = re.compile(r"^\s*(?:[-*]\s+)?\**style guides?\**\s*:\**\s*(.+)$", re.I | re.M)
HEREDOC = re.compile(r"(?<!<)<<(-)?[ \t]*(['\"]?)(\w+)\2([^\n]*)\n(?:.*?\n)?(?(1)\t*)\3[ \t]*(?=\n|$)", re.S)


def literal(escape, *more):
    """What a shell with this escape character takes as plain text, or skips."""
    e = re.escape(escape)
    return re.compile("|".join([
        *more,
        r"(?P<comment>(?<![^\s;&|()])#[^\n]*)",
        rf"{e}.",
        r"'[^']*'",
        # A $(...) in double quotes can have double quotes of its own. When it is too deep to follow, any next quote ends it.
        rf'"(?:{e}.|\$\((?:{e}.|"[^"]*"|\'[^\']*\'|[^()"\'{e}])*\)|\$(?!\()|[^"${e}])*"',
        rf'(?P<guess>"(?:{e}.|[^"{e}])*")',
    ]), re.S)


LITERAL = {
    "Bash": literal("\\", r"\$'(?:\\.|[^'\\])*'", r"(?<!\S)\[\[\s.*?\s\]\]"),
    "PowerShell": literal("`", r"(?P<block><#.*?#>)", r"@(?P<q>['\"])[ \t]*\n.*?\n(?P=q)@"),
}
TOKEN = re.compile(r"\d*(?P<redirect>>>|>\||>&|>|<>|<<<|<<|<&|<|&>>?)|(?P<end>[;&|()\n])|(?P<word>[^\s;&|()<>]+)")
# Plain text is moved to characters that mean nothing to TOKEN, and back afterwards. The first one stands for an empty word.
HIDE = {i: 0xE000 + i for i in range(1, 128)}
SHOW = {0xE000: None, **{hidden: i for i, hidden in HIDE.items()}}
# The start of a path that is the same from every folder
FULL = re.compile(r"[/~\\]|[a-zA-Z]:")

CONFIG = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
STATE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "claude-style-guides"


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


def path_from(folder, name):
    """The path a command means by this name, or None when the shell still has to work it out."""
    if re.search(r"[$`]", name):
        return None
    name = name.replace("\\", "/")
    if os.name == "nt":  # Git Bash writes C:/ as /c/
        name = re.sub(r"^/([a-zA-Z])(?=/|$)", r"\1:/", name)
    return Path(os.path.normpath(folder / os.path.expanduser(name)))


def files_of(words):
    """The files that tee or sed -i writes."""
    tool, args = os.path.basename(words[0]), words[1:]
    if tool == "tee":
        return [a for a in args if not a.startswith("-")]
    if tool != "sed":
        return []
    in_place, script, names = False, False, []
    while args:
        arg = args.pop(0)
        if arg == "--":
            names += args
            break
        if arg.startswith("--"):
            in_place |= arg.startswith("--in-place")
            if arg.startswith(("--expression", "--file")):
                script = True
                args = args if "=" in arg else args[1:]
        elif option := re.match(r"-[nErsuz]*([ief])(.*)", arg, re.S):
            if option[1] == "i":  # what follows is the ending for a backup
                in_place = True
            else:
                script = True
                args = args if option[2] else args[1:]
        elif arg and not arg.startswith("-"):  # sed on macOS has an empty word after -i
            names.append(arg)
    return names[0 if script else 1:] if in_place else []


def parts_of(command, cwd, tool):
    """(words, folder, files) for each part of a shell command: where it runs, and the files it clearly writes.

    A wrong refusal is worse than a missed one, which the commit still catches. So when anything is unclear, there are no files.
    """
    clear = True

    def hide(found):
        nonlocal clear
        text, kinds = found[0], found.groupdict()
        if kinds["comment"] or kinds.get("block"):
            return " "
        clear = clear and not kinds["guess"]
        if text[0] in "'\"":
            text = text[1:-1] if text[0] == "'" else re.sub(r"[\\`]([$`\"\\])", r"\1", text[1:-1])
        elif text[0] in "\\`":
            text = text[1:]
            if text == "\n":
                return ""
        elif text.startswith("$'"):
            text = text[2:-1]
        return "\ue000" + text.translate(HIDE)

    command = LITERAL[tool].sub(hide, HEREDOC.sub(r"\4\n", command.replace("\r\n", "\n")))
    clear = clear and not re.search(r"['\"]|(?<!<)<<(?!<)", command)  # a quote or a heredoc that doesn't close
    folder, known, outer = Path(cwd), True, []
    words, names, redirect = [], [], ""
    for token in TOKEN.finditer(command + "\n"):
        if token["redirect"]:
            redirect = token["redirect"]
            continue
        if token["word"]:
            word = token["word"].translate(SHOW)
            if not redirect:
                words.append(word)
            elif redirect in (">", ">>", ">|", "&>", "&>>") or redirect == ">&" and not re.fullmatch(r"[\d-]+", word):
                names.append(word)
            redirect = ""
            continue
        while words and (re.match(r"\w+=", words[0]) or words[0] in ("then", "do", "else", "!", "{", "time", "command", "sudo", "if")):
            words = words[1:]
        names += files_of(words) if words else []
        # After a cd that can't be followed, only a full path says where a file is.
        files = [path_from(folder, n) for n in names if known or FULL.match(n)] if clear else []
        yield words, folder, [path for path in files if path]
        if words and words[0].lower() in ("cd", "chdir", "pushd", "set-location", "push-location"):
            name = next((w for w in words[1:] if w == "-" or not w.startswith("-")), "~")
            target = None if name == "-" or re.search(r"[*?]", name) else path_from(folder, name)
            known = bool(target) and (known or bool(FULL.match(name)))
            folder = target or folder
        elif words and words[0].lower() in ("popd", "pop-location"):
            known = False
        if token["end"] == "(":  # a cd in here ends with it
            outer.append((folder, known))
        elif token["end"] == ")" and outer:
            folder, known = outer.pop()
        words, names, redirect = [], [], ""


def file_guides(command):
    """Guides for the kinds of files that a shell command names."""
    names = re.findall(r"[\w./-]*(?:\w\.\w+|\.env\b)", command)
    return {guide for guide in FILES if any(covers(guide, name) for name in names)}


def edit_guides(path):
    """The guides that a change to this file needs, as {guide: project}. Its own project decides, not the current folder."""
    root = project_of(path.parent) if path.is_absolute() else None
    return {g: root for g in guides_of(root) if covers(g, path.relative_to(root).as_posix())} if root else {}


def wanted(event):
    """The guides this action needs, as {guide: project}."""
    data, need = event.get("tool_input") or {}, {}
    if event["tool_name"] in ("Bash", "PowerShell"):
        command = data.get("command", "")
        # Not every command shows that it writes a file, so the guides for the files it names are also due at the commit. Asking
        # Git instead would run programs that the project's own Git settings name, before the user has approved anything.
        note(session_file(event), file_guides(command))
        for words, folder, files in parts_of(command, event["cwd"], event["tool_name"]):
            for path in files:
                need.update(edit_guides(path))
            if not words or not (kind := kind_of(words)):
                continue
            if os.path.basename(words[0]) == "git" and "-C" in words[:-1]:
                folder = path_from(folder, words[words.index("-C") + 1]) or folder
            root = project_of(folder)
            due = lines_of(session_file(event)) if kind == "commit" else set()
            need.update({g: root for g in (guides_of(root) if root else []) if kind in COMMANDS.get(g, ()) or g in due})
        return need
    return edit_guides(Path((data.get("file_path") or data.get("notebook_path") or "").replace("\\", "/")))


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
        if event.get("source") != "compact":  # a compaction can drop a guide's text, but the changed files are still changed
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
                    "check what you already changed against it, then do this again. Needed once per session, and again after a compaction. Without a Skill tool, read "
                    + " and ".join(str(p) for p in first.values()) + "."}}
        if absent:
            return {"systemMessage": f"This project asks for {', '.join(absent)}, which is not installed on this computer. Going on without it."}
    return None


if __name__ == "__main__":
    reply = answer(json.load(sys.stdin.buffer))  # bytes: Python on Windows would not read the text as UTF-8
    if reply:
        print(json.dumps(reply))
