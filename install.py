#!/usr/bin/env python3
"""Put style guides in a project, or take them out. The plugin's commands run this; SETUP.md has the steps around it.

    python3 install.py list PROJECT                 show every guide, and which ones the project has
    python3 install.py setup PROJECT GUIDE...       add these guides and the hook, and update what is already there
    python3 install.py add PROJECT GUIDE...         add these guides
    python3 install.py update PROJECT               update every guide the project has, and the hook
    python3 install.py remove PROJECT GUIDE...      delete these guides
    python3 install.py uninstall PROJECT            delete every guide, and the hook with its settings

A guide is copied from this clone into the project's .claude/skills, to commit there. Next to it, a file .copied-from
records what was copied. That is how a later run knows whether somebody edited the copy.

It looks at everything first. If one guide can't be copied or deleted, it says why and changes nothing.
It never commits, and never installs anything in ~/.claude.
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO / "hooks"))
sys.dont_write_bytecode = True
import require_guides  # noqa: E402  the hook, which can also add itself to a project

RECORD = ".copied-from"
NOT_COPIED = ("evals", "tests")  # folders of a guide that a project has no use for
HOOK = require_guides.IN_PROJECT
SETTINGS = ".claude/settings.json"

# What a guide, or the hook, can be in a project.
MISSING, INSTALLED, OUTDATED = "not installed", "installed", "outdated"
EDITED = "edited"      # somebody changed the copy in the project
GONE = "gone"          # this repository no longer has the guide
NOT_OURS = "not ours"  # a link, or a skill that this script did not copy

WHY = {
    MISSING: "it is not in this project",
    EDITED: "it was changed inside the project. Move the change to the skills repository, or delete the copy yourself",
    NOT_OURS: "a skill with this name is already there, and this script did not copy it",
}


def git(folder, *args, **options):
    # Inside a Git hook, these point to another repository.
    env = {name: value for name, value in os.environ.items() if name not in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX")}
    return subprocess.run(["git", "-C", str(folder), *args], capture_output=True, text=True, env=env, **options)


# --- comparing a copy with the guide it came from ---

def files_here(name):
    """The files of a guide in this clone that a project gets, as paths inside its folder. Only files that Git knows:
    anything else that lies there, such as a .env, must not end up in a project."""
    tracked = git(REPO, "ls-files", "-z", "--", name).stdout.split("\0")
    paths = [Path(path).relative_to(name) for path in tracked if path and (REPO / path).is_file()]
    return [path for path in paths if path.parts[0] not in NOT_COPIED]


def files_in(copy):
    """The files of a copy in a project, as paths inside its folder. Also the ones that somebody added."""
    paths = [path.relative_to(copy) for path in copy.rglob("*") if not path.is_dir()]
    return [path for path in paths if "__pycache__" not in path.parts and path.name not in (RECORD, ".DS_Store")]


def git_hash(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def file_hash(path):
    """The hash Git gives a file. Line endings don't count, because Git may change them on checkout."""
    return git_hash(path.read_bytes().replace(b"\r", b""))


def folder_hash(folder, files):
    """One hash for the names and contents of these files."""
    hashes = {f"./{path.as_posix()}".encode(): file_hash(folder / path).encode() for path in files}
    return git_hash(b"".join(b"%s %s\n" % (name, hashes[name]) for name in sorted(hashes)))


def recorded_hash(copy):
    for line in (copy / RECORD).read_text(encoding="utf-8").splitlines():
        if line.startswith("content: "):
            return line[len("content: "):].strip()
    return None


def guides_here():
    return sorted(path.split("/")[0] for path in git(REPO, "ls-files", "--", ":(glob)*/SKILL.md").stdout.splitlines())


def guides_in(project):
    """The guides that this script copied into the project."""
    return sorted(path.parent.name for path in (project / ".claude/skills").glob(f"*/{RECORD}") if not path.parent.is_symlink())


def guide_state(project, name):
    copy = project / ".claude/skills" / name
    if not copy.exists() and not copy.is_symlink():
        return MISSING
    if copy.is_symlink() or not (copy / RECORD).is_file():
        return NOT_OURS
    now = folder_hash(copy, files_in(copy))
    if name in guides_here() and now == folder_hash(REPO / name, files_here(name)):
        return INSTALLED
    if now != recorded_hash(copy):
        return EDITED
    return OUTDATED if name in guides_here() else GONE


def hook_state(project):
    copy, source = project / HOOK, REPO / "hooks/require_guides.py"
    if not copy.exists():
        return MISSING
    now = file_hash(copy)
    if now == file_hash(source):
        return INSTALLED
    # The hook has no record. If the copy is no version from this repository's history, somebody edited it.
    versions = git(REPO, "rev-list", "--objects", "HEAD", "--", "hooks/require_guides.py").stdout
    return OUTDATED if now in versions else EDITED


# --- the jobs ---

def show(project):
    guides = guides_here()
    for name in guides + [name for name in guides_in(project) if name not in guides]:
        print(f"{guide_state(project, name):<14} {name}")
        note_personal_copy(project, name)
    print(f"{hook_state(project):<14} the hook")


def copy_guides(project, names, with_hook):
    """Add or update these guides. The hook too, when asked, or when the project already has it."""
    unknown = [name for name in names if name not in guides_here()]
    if unknown:
        sys.exit(f"error: there is no guide called {', '.join(unknown)}. There are: {', '.join(guides_here())}")
    with_hook = with_hook or hook_state(project) != MISSING
    states = {name: guide_state(project, name) for name in names}
    stop_if({name: state for name, state in states.items() if state in (EDITED, NOT_OURS)})
    if with_hook:
        check_hook(project)
    stop_if_ignored(project, names, with_hook)

    for name, state in states.items():
        if state != INSTALLED:
            copy_guide(project, name)
        print({MISSING: "added", OUTDATED: "updated"}.get(state, "up to date").ljust(14), name)
        note_personal_copy(project, name)
    if with_hook:
        require_guides.change_project(project, add=True)


def copy_guide(project, name):
    skills = project / ".claude/skills"
    skills.mkdir(parents=True, exist_ok=True)
    # Make the copy next to the old one, and swap them when it is complete. The new folder has a random name, so nothing in
    # the project, such as a link to another place, can already be there.
    with tempfile.TemporaryDirectory(dir=skills, prefix=".new-") as temporary:
        new, copy = Path(temporary) / name, skills / name
        for path in files_here(name):
            (new / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO / name / path, new / path)
        commit = git(REPO, "log", "-1", "--format=%H", "--", name).stdout.strip()
        (new / RECORD).write_text(
            "Copied from ATDD-DEV/skills. Don't edit these files here: change the guide there, then run /atdd-skills:update.\n"
            f"commit: {commit}\ncontent: {folder_hash(new, files_in(new))}\n", encoding="utf-8")
        if copy.exists():
            shutil.rmtree(copy)
        new.rename(copy)


def update(project):
    names = guides_in(project)
    if not names and hook_state(project) == MISSING:
        sys.exit("error: this project has no style guides yet")
    for name in names:
        if name not in guides_here():
            print(f"{GONE:<14} {name}: it was renamed or removed, so it stays as it is. See \"Older skills\" in SETUP.md")
    copy_guides(project, [name for name in names if name in guides_here()], with_hook=False)


def remove(project, names):
    stop_if({name: state for name in names if (state := guide_state(project, name)) in (MISSING, EDITED, NOT_OURS)})
    for name in names:
        shutil.rmtree(project / ".claude/skills" / name)
        print(f"{'removed':<14} {name}")
    delete_empty_folders(project)


def uninstall(project):
    names, settings = guides_in(project), project / SETTINGS
    has_hook = hook_state(project) != MISSING or (settings.is_file() and "require_guides.py" in settings.read_text(encoding="utf-8"))
    if not names and not has_hook:
        return print("Nothing to remove: this project has no style guides from this repository")
    stop_if({name: EDITED for name in names if guide_state(project, name) == EDITED})
    if has_hook:
        check_hook(project)
        require_guides.change_project(project, add=False)  # first, because it stops when it can't read the settings
        if settings.is_file() and json.loads(settings.read_text(encoding="utf-8")) == {}:
            settings.unlink()
        print(f"{'removed':<14} the hook")
    remove(project, names)


# --- reasons to stop, before anything is changed ---

def stop_if(problems):
    if problems:
        sys.exit("\n".join(f"{state:<14} {name}: {WHY[state]}" for name, state in problems.items()) + "\nerror: nothing was changed")


def check_hook(project):
    for name in (".claude/hooks", SETTINGS, HOOK):
        if (project / name).is_symlink():
            sys.exit(f"error: {name} is a link, which means nothing on a teammate's computer. Nothing was changed")
    if hook_state(project) == EDITED:
        stop_if({"the hook": EDITED})


def stop_if_ignored(project, names, with_hook):
    """Files that the project's Git ignores would never reach the team."""
    files = [f".claude/skills/{name}/{path.as_posix()}" for name in names for path in [Path(RECORD), *files_here(name)]]
    if with_hook:
        files += [HOOK, SETTINGS]
    ignored = git(project, "check-ignore", "--stdin", input="\n".join(files)).stdout.splitlines()
    if ignored:
        sys.exit(f"error: the project's .gitignore hides {ignored[0]}, so the team would not get it. Nothing was changed.\n"
                 "If the rule is '.claude/', write these lines in its place:\n"
                 ".claude/*\n!.claude/skills/\n!.claude/hooks/\n!.claude/settings.json")


def project_folder(text):
    project = Path(text).resolve()
    if not project.is_dir():
        sys.exit(f"error: there is no folder {project}")
    top = git(project, "rev-parse", "--show-toplevel").stdout.strip()
    if not top:
        sys.exit(f"error: {project} is not a Git repository, so there is no team to share with")
    if Path(top).resolve() != project:
        sys.exit(f"error: use the top folder of the project: {top}")
    if project == REPO:
        sys.exit("error: that is the skills repository itself")
    if (project / ".claude").is_symlink() or (project / ".claude/skills").is_symlink():
        sys.exit("error: .claude/skills is a link in this project, so the team would not get the guides")
    return project


# --- small helpers ---

def note_personal_copy(project, name):
    """Claude uses a skill in ~/.claude/skills instead of the project's one with the same name."""
    personal = require_guides.CONFIG / "skills" / name
    if (personal / "SKILL.md").is_file() and (project / ".claude/skills" / name).exists():
        print(f"note: on this computer Claude uses {personal} instead of the project's copy. Remove it (see SETUP.md)")


def delete_empty_folders(project):
    for name in (".claude/skills", ".claude/hooks", ".claude"):
        folder = project / name
        if folder.is_dir() and not any(folder.iterdir()):
            folder.rmdir()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("job", choices=["list", "setup", "add", "update", "remove", "uninstall"])
    parser.add_argument("project")
    parser.add_argument("guides", nargs="*")
    args = parser.parse_args()
    if args.job in ("setup", "add", "remove") and not args.guides:
        parser.error(f"name the guides to {args.job}")
    if args.job in ("list", "update", "uninstall") and args.guides:
        parser.error(f"{args.job} takes no guides")

    project = project_folder(args.project)
    guides = list(dict.fromkeys(args.guides))  # each one once
    if args.job == "list":
        show(project)
    elif args.job == "setup":
        there = [name for name in guides_in(project) if name in guides_here() and name not in guides]
        copy_guides(project, guides + there, with_hook=True)
    elif args.job == "add":
        copy_guides(project, guides, with_hook=False)
    elif args.job == "update":
        update(project)
    elif args.job == "remove":
        remove(project, guides)
    else:
        uninstall(project)


if __name__ == "__main__":
    main()
