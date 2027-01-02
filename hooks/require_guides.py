#!/usr/bin/env python3
"""Claude Code hook: Claude opens a project's style guides before it edits or commits there.

A project opts in with one line in its CLAUDE.md or AGENTS.md. Without the line, nothing happens:

    - Style guides: django-style-guide, task-workflow-style-guide

A folder in the project can have such a line of its own, for the files in it. "none" stands for no guide.

Then, once per session, the first action a guide covers is refused until Claude has loaded that guide. It makes Claude
open the guide; it cannot make sure that every rule is followed.
When Claude Code compacts the conversation, it starts over, because the text of a guide may be cut or gone.

A guide says what it covers at the top of its SKILL.md, also one that a project wrote for itself:

    metadata:
      covers-files: "*.py, templates/*.html"
      covers-commands: commit, request

It reads the event on stdin. The project's .claude/settings.json runs it, with what is in settings.json next to this file. That command
starts Python only once, because on Windows a start can take longer than all the rest: the same start checks the version and runs this
file. It takes the next Python after any exit code but 0 and 70.

In a project (.claude/hooks/) this file is a copy from ATDD-DEV/skills. Don't edit it there: change it in that repository,
then run /atdd-skills:update.
"""
import fnmatch
import functools
import glob
import json
import os
import re
import sys
import time
from pathlib import Path

SUFFIX = "-style-guide"
# What the commands of a guide can be: see kind_of()
KINDS = {"branch", "commit", "request", "tag", "issue"}
# What a guide covers when its SKILL.md doesn't say it. Only for copies from before the guides did: don't add one here.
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
LINE = re.compile(r"^[ \t]*(?:[-*][ \t]+)?\**style guides?\**[ \t]*:\**[ \t]*(.*)$", re.I | re.M)
# What stands below that line when nothing follows on it: a list, or else one line of text
BELOW = re.compile(r"\s*^([ \t]*)[-*+][ \t]+.+(?:\n\s*^\1[-*+][ \t]+.+)*|\s*.+", re.M)
HEREDOC = re.compile(r"(?<!<)<<(-)?[ \t]*(['\"]?)(\w+)\2([^\n]*)\n(?:(?P<body>.*?)\n)?(?(1)\t*)\3[ \t]*(?=\n|$)", re.S)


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
TOKEN = re.compile(r"\d*(?P<redirect>>>|>\||>&|>|<>|<<<|<<|<&|<|&>>?)|(?P<end>[;&|()\n\ue080])|(?P<word>[^\s;&|()<>\ue080]+)")
# Plain text is moved to characters that mean nothing to TOKEN, and back afterwards. The first one stands for an empty word.
HIDE = {i: 0xE000 + i for i in range(1, 128)}
SHOW = {0xE000: None, **{hidden: i for i, hidden in HIDE.items()}}
# In PowerShell, { and } are words of their own, also in {git push}. This stands for the }, and ends a part. ${name} is left as it is.
BRACE = re.compile(r"\$\{[^{}]*\}|(?P<open>\{)|\}")
BLOCK = "\ue080"
# What can stand before a command
KEYWORDS = {"if", "then", "elif", "else", "while", "until", "do", "!", "{", "try", "catch", "finally", "command"}
# Programs that run the command behind them: (the options that take the next word, how many words come before the command).
# An option that runs it in another folder is left out on purpose: then the command isn't found, which is better than the wrong project.
RUNNERS = {
    "timeout": ({"-k", "-s", "--kill-after", "--signal"}, 1),
    "env": ({"-u", "--unset"}, 0),
    "nice": ({"-n", "--adjustment"}, 0),
    "stdbuf": ({"-i", "-o", "-e", "--input", "--output", "--error"}, 0),
    "sudo": ({"-u", "-g", "-h", "-p", "-C", "-r", "-t", "-T", "-U", "--user", "--group", "--host", "--prompt"}, 0),
    "time": ({"-f", "-o", "--format", "--output"}, 0),
    "nohup": (set(), 0),
    "exec": ({"-a"}, 0),
}
RUNNERS["gtimeout"] = RUNNERS["timeout"]  # its name on macOS
# What looks like the name of a file, anywhere in a command
NAME = re.compile(r"(?<![\w./-])(?:~(?=/)|[a-zA-Z]:(?=/))?[\w./-]*(?:\w\.\w+|\.env\b)")
# Programs, and commands of Git, that change no file they are given. This only matters where a change can't be seen: see watch().
READERS = {
    *"cat head tail less wc ls grep egrep fgrep rg diff cmp stat file echo printf test [ basename dirname which cd".split(),
    # PowerShell, in lower case, with the short names
    *"get-content gc type select-string sls get-childitem gci dir get-item gi test-path resolve-path split-path join-path get-filehash".split(),
    *"write-output write-host measure-object measure select-object select where-object where ? sort-object sort group-object group".split(),
    *"compare-object format-table ft format-list fl convertto-json out-string out-host out-null set-location sl push-location".split(),
}
GIT_READERS = {"diff", "log", "show", "status", "blame", "grep", "ls-files"}
# Where output goes to be thrown away
NOWHERE = {"/dev/null", "$null", "NUL", "nul"}
# PowerShell commands that hand the files they find to the next one, and the one that runs something on each
FINDERS = {"get-childitem", "gci", "dir", "ls", "get-item", "gi"}
EACH = {"foreach-object", "foreach", "%"}
# What only looks at such a file, such as $_.Name, or .Length and -replace after a bracket
VALUE = re.compile(r"(?!.*\.(delete|moveto|encrypt|decrypt)$)(\$(_|psitem))?(\.\w+)*$|-\w+$", re.I)
# How often one command may look for a file. More takes seconds, and Claude Code stops the hook after 15.
LOOKUPS = 5000
# The start of a path that is the same from every folder
FULL = re.compile(r"[/~\\]|[a-zA-Z]:")

CONFIG = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
STATE = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache") / "claude-style-guides"


# --- what the project asks for ---

@functools.lru_cache(maxsize=None)
def project_of(folder):
    """The top folder of the Git project that holds this folder, or None."""
    return next((p for p in (folder, *folder.parents) if os.path.exists(p / ".git")), None)  # never an error, whatever the name


def inside(path, root):
    """The path from the project's top folder. relative_to() does the same, but takes long when there are many folders."""
    return path.as_posix()[len(root.as_posix()):].lstrip("/")


def guide_name(skill):
    name = skill.removesuffix(SUFFIX)
    return RENAMED.get(name, name)


def names_asked(text):
    """What follows "Style guides:", on the same line or below it. Empty when there is no such line, or nothing follows."""
    if not (line := LINE.search(text)):
        return []
    clean = lambda names: [n for n in (n.strip(" \t.*+-").lower() for n in re.split("[,\n]", re.sub("<!--.*", "", names).replace("`", ""))) if n]
    if names := clean(line[1]):
        return names
    below = BELOW.match(text, line.end())
    return clean(below[0]) if below else []


@functools.lru_cache(maxsize=None)
def guides_of(folder, root):
    """The guides for the files in this folder: the nearest line decides, as with the nearest AGENTS.md."""
    for place in (folder, *folder.parents):
        for name in ("CLAUDE.md", ".claude/CLAUDE.md", "AGENTS.md"):
            try:
                text = (place / name).read_text(encoding="utf-8-sig", errors="replace")  # some editors on Windows add a byte order mark
            except OSError:
                continue
            if names := names_asked(text):
                # Below the top folder, "Style guide: see docs/style.md" must not switch the project's guides off.
                if place == root or all(n == "none" or n.endswith(SUFFIX) or guide_name(n) in {*FILES, *COMMANDS} for n in names):
                    return [guide_name(n) for n in names if n != "none"]
        if place == root:
            break
    return []


def skill_file(guide, root):
    """Where the guide is installed. None when it isn't: then Claude has no way to load it."""
    if not re.fullmatch(r"[\w.-]+", guide):  # a path, not a name. On Windows, looking at //server/x would call that server.
        return None
    return in_folder(guide, CONFIG / "skills") or in_folder(guide, root / ".claude/skills")


def in_folder(guide, skills):
    names = [guide, *(old for old, new in RENAMED.items() if new == guide)]
    return next((path for name in names if (path := skills / (name + SUFFIX) / "SKILL.md").is_file()), None)


# --- what a guide covers ---

def said_in(text):
    """{"covers-files": [...], "covers-commands": [...]} from the metadata at the top of a SKILL.md, without what isn't there."""
    lines = text.splitlines()
    if not lines or lines[0].rstrip() != "---":
        return {}
    found, inside_metadata, key = {}, False, None
    for line in lines[1:]:
        if line.rstrip() == "---":
            return found
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if not line.startswith((" ", "\t")):
            inside_metadata, key = line.split(":")[0].rstrip() == "metadata", None
        elif not inside_metadata:
            continue
        elif item := re.match(r"\s*-\s+(.*)", line):
            if key in found:
                found[key] += values_in(item[1])
        elif pair := re.match(r"\s*([\w-]+)\s*:(.*)", line):
            key = pair[1]
            if key in ("covers-files", "covers-commands"):
                found[key] = values_in(pair[2])
    return {}  # the end is missing, so Claude Code doesn't take it for frontmatter either


def values_in(text):
    """The values in "a, b", in [a, b] or in one line of a list."""
    text = re.sub(r"\s#.*", "", " " + text).strip()
    if text.startswith("[") and text.endswith("]"):
        text = text[1:-1]
    return [value for value in (value.strip(" \t\"'") for value in text.split(",")) if value]


def patterns_of(value):
    """How fnmatch has to look for it. Its * also matches a /, so *.py is every Python file, in any folder."""
    value = re.sub(r"^(\./|/)+", "", value.replace("\\", "/"))
    value += "*" if value.endswith("/") else ""
    return {value, value.replace("**/", "")}  # **/ can also stand for no folder at all


@functools.lru_cache(maxsize=None)
def covered_by(guide, root):
    """(patterns of files, kinds of commands) of this guide, in this project."""
    said = {}
    if path := skill_file(guide, root):
        try:
            with path.open(encoding="utf-8-sig", errors="replace") as f:
                said = said_in(f.read(50_000))
        except OSError:
            pass
    if not said:
        return tuple(FILES.get(guide, ())), COMMANDS.get(guide, set())
    files = {pattern for value in said.get("covers-files", ()) for pattern in patterns_of(value)}
    return tuple(files), {value.lower() for value in said.get("covers-commands", ())}


def covers(guide, path, root):
    """Never the guide's own folder: Claude would have to load a guide before it can update it."""
    return any(fnmatch.fnmatch(path, pattern) for pattern in covered_by(guide, root)[0]) and f"/{guide}{SUFFIX}/" not in f"/{path.lower()}"


@functools.lru_cache(maxsize=None)
def guides_for(root):
    """Every guide that can cover a file in this project, whether or not the project asks for it."""
    installed = set()
    for skills in (CONFIG / "skills", root / ".claude/skills"):
        try:
            installed |= {guide_name(name) for name in os.listdir(skills) if name.endswith(SUFFIX)}
        except OSError:
            pass
    return sorted({*FILES, *installed})


# --- what Claude is about to do ---


def tool_of(words):
    """The program, without its folder: git for /usr/bin/git, git.exe and C:\\Git\\cmd\\git.exe"""
    return words[0].replace("\\", "/").rsplit("/", 1)[-1].lower().removesuffix(".exe") if words else ""


def unwrapped(words):
    """The command itself, without what stands before it: A=1 timeout 60 git commit"""
    at = 0
    while at < len(words):
        if re.match(r"\w+=", words[at]) or words[at].lower() in KEYWORDS:
            at += 1
        elif (tool := tool_of(words[at:at + 1])) in RUNNERS:
            valued, more = RUNNERS[tool]
            at += 1
            while at < len(words) and words[at].startswith("-"):
                at += 2 if words[at] in valued else 1
            at += more
        else:
            break
    return words[at:]


def git_verb(words):
    """The command given to Git, and what follows it."""
    rest = words[1:]
    while rest and rest[0].startswith("-"):
        rest = rest[2:] if rest[0] in ("-C", "-c", "--git-dir", "--work-tree") else rest[1:]
    return (rest[0], rest[1:]) if rest else ("", [])


def split_up(args, short="", long=()):
    """(options, names). What is given to an option, such as a message, is in neither.

    short has the letters of the options that take a value, and long the names of such options.
    """
    options, names, args = set(), [], iter(args)
    for arg in args:
        if arg == "--":
            names += args
        elif arg.startswith("--"):
            options.add(arg.split("=")[0])
            if arg in long:  # without a = the value is the next word
                next(args, None)
        elif arg.startswith("-") and arg != "-":  # -am x is -a and -m x
            for at, letter in enumerate(arg[1:], 2):
                options.add("-" + letter)
                if letter in short:
                    if at == len(arg):
                        next(args, None)
                    break
        else:
            names.append(arg)
    return options, names


def makes_branch(verb, args):
    if verb in ("switch", "checkout"):
        return bool(split_up(args, "cCbB")[0] & {"-c", "-C", "-b", "-B", "--create", "--force-create", "--orphan"})
    if verb == "worktree" and args[:1] == ["add"]:
        options, names = split_up(args[1:], "bB", ("--reason",))
        # With only a folder, Git makes a branch with the name of that folder
        return bool(options & {"-b", "-B", "--orphan"}) or len(names) == 1 and not options & {"-d", "--detach"}
    if verb == "branch":  # with any other option it lists, renames, deletes or changes branches
        options, names = split_up(args)
        return bool(names) and options <= {"-f", "-q", "-t", "-c", "-C", "--force", "--quiet", "--track", "--no-track", "--copy",
                                           "--create-reflog", "--recurse-submodules"}
    return False


def makes_tag(args):
    options, names = split_up(args, "mFu", ("--message", "--file", "--local-user", "--cleanup", "--trailer"))
    return bool(names) and not options & {"-l", "-d", "-v", "-n", "--list", "--delete", "--verify", "--contains", "--no-contains", "--merged",
                                          "--no-merged", "--points-at", "--sort"}


def kind_of(words):
    """branch, commit, request, tag or issue, for a command that makes one."""
    tool = tool_of(words)
    if tool == "git":
        verb, args = git_verb(words)
        if verb == "commit":
            return "commit"
        if makes_branch(verb, args):
            return "branch"
        if verb == "tag" and makes_tag(args):
            return "tag"
    elif tool in ("gh", "glab"):
        names = split_up(words[1:], "R", ("--repo",))[1]
        if names[1:2] in (["create"], ["new"]):
            return {"pr": "request", "mr": "request", "issue": "issue", "release": "tag"}.get(names[0])
    return None


def path_from(folder, name):
    """The path a command means by this name, or None when the shell still has to work it out."""
    name = name.replace("\\", "/")
    if re.search(r"[$`]", name) or name.startswith("//"):  # looking at //server/x would call that server
        return None
    if os.name == "nt":  # Git Bash writes C:/ as /c/
        name = re.sub(r"^/([a-zA-Z])(?=/|$)", r"\1:/", name)
    return Path(os.path.normpath(folder / os.path.expanduser(name)))


def files_of(words):
    """The files that tee or sed -i writes."""
    tool, args = tool_of(words), words[1:]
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
    """(words, folder, known, targets, files, end) for each part of a shell command.

    folder is where it runs, as far as that is known. targets is what it sends output to, as written. files are the paths it
    clearly writes. end is the character that ends the part.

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

    command = LITERAL[tool].sub(hide, HEREDOC.sub(r"\4\n", command))
    if tool == "PowerShell":
        command = BRACE.sub(lambda found: found[0] if found[0].startswith("$") else " " if found["open"] else BLOCK, command)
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
        words = unwrapped(words)
        if tool == "PowerShell":
            if len(words) > 2 and words[0].startswith("$") and words[1] == "=":
                words = words[2:]
            if len(words) == 1 and re.search(r"\s", words[0]):  # only a text, such as a message for later
                words = []
        targets = names[:]
        names += files_of(words) if words else []
        # After a cd that can't be followed, only a full path says where a file is.
        files = [path_from(folder, n) for n in names if known or FULL.match(n)] if clear else []
        yield words, folder, known, targets, [path for path in files if path], token["end"]
        if words and words[0].lower() in ("cd", "chdir", "pushd", "set-location", "sl", "push-location"):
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


def reads(words):
    """Whether this command surely changes none of the files it names."""
    tool = tool_of(words)
    if tool == "git":
        return git_verb(words)[0] in GIT_READERS
    return tool in READERS or tool == "sed" and not any(re.match(r"-[a-zA-Z]*i|--in-place", w) for w in words)


def runs_on_found(words):
    """What find or xargs runs on files that the command doesn't name, or []."""
    tool = tool_of(words)
    if tool == "find":
        at = next((i for i, w in enumerate(words) if w in ("-exec", "-execdir", "-ok", "-okdir", "-delete")), None)
        return [] if at is None else words[at:] if words[at] == "-delete" else words[at + 1:]
    if tool == "xargs":
        rest = words[1:]
        while rest and rest[0].startswith("-"):
            rest = rest[2:] if rest[0] in ("-n", "-I", "-P", "-d", "-L", "-s", "-a", "-E") else rest[1:]
        return rest
    return []


def pipes_on(parts):
    """Where PowerShell hands files that it finds to something that may change them, as in: dir *.py | % { Set-Content $_ x }"""
    found = None
    for words, folder, *_, end in parts:
        tool, rest = tool_of(words), words
        if tool in EACH:
            rest = [w for w in words[1:] if not w.startswith("-")]  # such as -Process
        if found and rest and not reads(rest) and not VALUE.match(rest[0]):
            return found
        found = found if end in "|()" + BLOCK else None
        if end == "|" and tool in FINDERS:
            found = folder
    return None


def names_in(text):
    """(name, clear) for what looks like a file in this text. It isn't clear when the name starts with something unknown."""
    if len(text) < 300 and "\n" not in text:  # the whole word: it can have spaces or a *
        yield text, not re.search(r"[$`{]", text)
    for found in NAME.finditer(text):
        name, before = found[0], text[max(found.start() - 1, 0):found.start()]
        yield name, before != "$" and not (before in ("}", "`", ")") and name.startswith("/"))
        if name.startswith(("a/", "b/")):  # in a patch
            yield name[2:], True


def committed_names(args):
    """The files named in the arguments of git commit. A message is no file."""
    names, skip = [], False
    for arg in args:
        if not skip and not arg.startswith("-"):
            names.append(arg)
        skip = not skip and bool(re.match(r"(-[a-zA-Z]*[mFCct]|--(message|file|author|date|template|trailer|reuse-message|reedit-message|fixup|squash))$", arg))
    return names


def state_of(path):
    """Changes when the file does. Git compares the same two things before it looks inside a file."""
    paths = [path]
    if re.search(r"[*?]", str(path)):
        paths = sorted(glob.iglob(str(path).replace("[", "[[]")))
    states = []
    for each in paths:
        try:
            found = os.stat(each)
            states.append(f"{found.st_mtime_ns}.{found.st_size}")
        except (OSError, ValueError):
            states.append("")
    return " ".join(states)


def watch(event, command, parts):
    """Note the files that a command names, and how they are now. At the commit, only the ones that changed count.

    So nobody has to know which commands only read. A file counts at once when it is given to Git for the commit, or when the
    commit is in this same command, because then nothing can be compared. A name that can't be worked out counts too.
    Returns {file: how it is now}.
    """
    seen, now, guesses = {}, {}, {}

    def kinds(name, root):
        return {guide for guide in guides_for(root) if covers(guide, name, root)} if root else set()

    def guess_all(folder):
        """For a command that changes files it only finds: any kind of file it speaks of counts."""
        for word in (w for part in parts for w in part[0]):
            guesses.setdefault(folder, set()).update(kinds(word.split("=")[-1], project_of(folder)))

    def add(text, folder, known, counts=False, reading=False):
        add_names(names_in(text), folder, known, counts, reading)

    def add_everywhere(text, counts=False, reading=False):
        """For names that don't show in which of the command's folders they are."""
        names = list(dict.fromkeys(names_in(text)))
        for folder, known in list(places)[:max(1, LOOKUPS // max(1, len(names)))]:
            add_names(names, folder, known, counts, reading)

    def add_names(names, folder, known, counts, reading):
        for name, clear in names:
            if name.startswith("//"):  # a web address
                continue
            path = path_from(folder, name) if clear and (known or FULL.match(name)) else None
            if path:
                root = project_of(path.parent)
                if root and path not in seen and kinds(inside(path, root), root):
                    seen[path] = now[path] = state_of(path)
                if counts and path in seen:
                    seen[path] = None
            elif not reading:
                guesses.setdefault(folder, set()).update(kinds(name, project_of(folder)))

    commits = [i for i, part in enumerate(parts) if part[0] and kind_of(part[0]) == "commit"]
    for i, (words, folder, known, targets, *_) in enumerate(parts):
        kind, given = kind_of(words) if words else None, words
        verb, args = git_verb(words) if tool_of(words) == "git" else ("", [])
        if verb and "-C" in words[:-1]:
            folder = path_from(folder, words[words.index("-C") + 1]) or folder
        reading, counts = reads(words), verb in ("add", "stage", "mv", "rm", "commit")
        if kind:  # the rest is a title, a message or a name
            given = committed_names(args) if kind == "commit" else []
        for word in given:
            add(word, folder, known, counts or not reading and i < max(commits, default=-1), reading)
        for target in targets:
            add(target, folder, known)
        if (program := runs_on_found(words)) and not reads(program):
            guess_all(folder)
    if event["tool_name"] == "PowerShell" and (folder := pipes_on(parts)):
        guess_all(folder)
    places = dict.fromkeys((part[1], part[2]) for part in parts)
    for found in HEREDOC.finditer(command):
        # Text for a file or a message counts for nothing. Given to any other program, it can be code that writes the files it names.
        line = command[:found.start()].rsplit("\n", 1)[-1]
        if found["body"] and not re.search(r"\b(cat|tee|git|gh|glab)\b(?! apply)", line):
            add_everywhere(found["body"], counts=bool(commits))
    add_everywhere(command, reading=True)  # what is left, such as F=a.py: it only counts if the file changes

    noted = watched(event)
    lines = [json.dumps({"path": str(p), "state": state}) for p, state in seen.items() if p not in noted or state is None]
    lines += [json.dumps({"folder": str(f), "guides": sorted(guides)}) for f, guides in guesses.items() if guides and project_of(f)]
    note(session_file(event), lines)
    return now


def only_looks(parts):
    """Whether this command surely changes nothing."""
    return all(set(targets) <= NOWHERE and (not words or reads(words)) for words, _, _, targets, *_ in parts)


def changed_by_last(event):
    """The guides for the files that Claude's last command named and that are different now, as {guide: project}.

    A script doesn't show that it writes a file, so it isn't refused. This asks right after it, and not only at the commit.
    """
    need = {}
    for line in lines_of(last_file(event)):
        try:
            path, state = json.loads(line)
        except ValueError:  # another tool call is writing it: the commit still checks the file
            continue
        if state_of(path) != state:
            need.update(edit_guides(Path(path)))
    return {g: root for g, root in need.items() if skill_file(g, root)}


def remember_last(event, states):
    """Note how the files are before the command runs. Which guides they need is looked up only for what changed: for many it takes seconds."""
    if states:
        STATE.mkdir(parents=True, exist_ok=True)
        last_file(event).write_text("\n".join(json.dumps([str(path), state]) for path, state in states.items()), encoding="utf-8")
    else:
        last_file(event).unlink(missing_ok=True)


def records(event):
    for line in sorted(lines_of(session_file(event))):
        try:
            record = json.loads(line)
        except ValueError:  # written by an older hook
            continue
        if isinstance(record, dict):
            yield record


def watched(event):
    """{path: state when first named}. None when the file counts whatever its state."""
    found = {}
    for record in records(event):
        if "path" in record:
            path = Path(record["path"])
            found[path] = None if record["state"] is None or found.get(path, "") is None else record["state"]
    return found


def due_at_commit(event, root):
    """The guides for the files of this project that commands in this session changed."""
    need = {}
    for path, state in watched(event).items():
        if state is None or state_of(path) != state:
            need.update(edit_guides(path, root))
    for record in records(event):
        if "folder" in record and same(project_of(Path(record["folder"])), root):
            need.update({g: root for g in guides_of(Path(record["folder"]), root) if g in record["guides"]})
    return need


def same(one, other):
    try:
        return one == other or bool(one) and os.path.samefile(one, other)
    except OSError:
        return False


def edit_guides(path, only=None):
    """The guides that a change to this file needs, as {guide: project}. Its own project decides, not the current folder.

    With only, a file of another project than that one needs nothing.
    """
    root = project_of(path.parent) if path.is_absolute() else None
    if not root or only and not same(root, only):
        return {}
    return {g: root for g in guides_of(path.parent, root) if covers(g, inside(path, root), root)}


def wanted(event):
    """(the guides this action needs, as {guide: project}; {file that a command names: how it is now}, or None when it changes nothing)"""
    data, need = event.get("tool_input") or {}, {}
    if event["tool_name"] in ("Bash", "PowerShell"):
        command = data.get("command", "").replace("\r\n", "\n")
        parts = list(parts_of(command, event["cwd"], event["tool_name"]))
        # Not every command shows that it writes a file, so files it names are also checked at the commit. Asking Git what
        # changed would run programs that the project's own Git settings name, before the user has approved anything.
        named = watch(event, command, parts)
        if only_looks(parts):  # it can go ahead, and the command before it is still the last one that may have changed something
            named = None
        elif not any(words and kind_of(words) == "commit" for words, *_ in parts):  # a commit asks for its own project, below
            need.update(changed_by_last(event))
        for words, folder, _, _, files, _ in parts:
            for path in files:
                need.update(edit_guides(path))
            if not words or not (kind := kind_of(words)):
                continue
            if tool_of(words) == "git" and "-C" in words[:-1]:
                folder = path_from(folder, words[words.index("-C") + 1]) or folder
            if root := project_of(folder):
                need.update(due_at_commit(event, root) if kind == "commit" else {})
                need.update({g: root for g in guides_of(root, root) if kind in covered_by(g, root)[1]})
        return need, named
    path = Path((data.get("file_path") or data.get("notebook_path") or "").replace("\\", "/"))
    # On Windows, looking at //server/x calls that server and can log in to it. The user hasn't approved the edit yet, so
    # this only looks at a share when Claude Code already runs there.
    if path.drive.startswith("\\") and path.drive.lower() != Path(event["cwd"]).drive.lower():
        return {}, None
    return {**changed_by_last(event), **edit_guides(path)}, None


# --- what Claude has loaded ---

def state_file(event, part):
    return STATE / re.sub(r"[^\w.-]", "_", f"{event.get('session_id', '')}.{part}")


def record_of(event):
    # A subagent starts with an empty memory, so it has a record of its own.
    return state_file(event, event.get("agent_id") or "main")


def session_file(event):
    # Shared with the subagents: one of them may change the files that another commits.
    return state_file(event, "files")


def last_file(event):
    # Not shared: what one agent's command did is no reason to stop another.
    return state_file(event, (event.get("agent_id") or "main") + ".last")


def lines_of(path):
    try:
        return set(path.read_text(encoding="utf-8").splitlines())
    except OSError:
        return set()


def note(path, lines):
    new = set(lines) - lines_of(path)
    if not new:
        return
    STATE.mkdir(parents=True, exist_ok=True)
    for old in STATE.iterdir():
        if time.time() - old.stat().st_mtime > 30 * 86400:
            old.unlink(missing_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write("".join(line + "\n" for line in sorted(new)))


def remember(event, skill):
    guide = skill.split(":")[-1].lstrip("/")
    if guide.endswith(SUFFIX):
        note(record_of(event), [guide_name(guide)])


# --- the hook ---

def answer(event):
    name = event.get("hook_event_name")
    if name == "SessionStart":
        record_of(event).unlink(missing_ok=True)
        last_file(event).unlink(missing_ok=True)
        if event.get("source") != "compact":  # a compaction can drop a guide's text, but the changed files are still changed
            session_file(event).unlink(missing_ok=True)
    elif name == "UserPromptExpansion":
        remember(event, event.get("command_name") or "")
    elif name == "PostToolUse":
        data = event.get("tool_input") or {}
        path = Path((data.get("file_path") or "").replace("\\", "/"))
        remember(event, data.get("skill") or (path.parent.name if path.name == "SKILL.md" else ""))
    elif name == "PreToolUse":
        need, named = wanted(event)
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
        if named is not None:  # the command goes ahead
            remember_last(event, named)
        if absent:
            return {"systemMessage": f"This project asks for {', '.join(absent)}, which is not installed on this computer. Going on without it."}
    return None


if __name__ == "__main__":
    try:
        reply = answer(json.load(sys.stdin.buffer))  # bytes: Python on Windows would not read the text as UTF-8
    except Exception:
        import traceback
        traceback.print_exc()
        sys.exit(70)  # Claude Code shows the error and goes on. With 1, it would look like a Python that doesn't work.
    if reply:
        print(json.dumps(reply))
