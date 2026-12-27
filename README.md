# ATDD-DEV skills

This project teaches Claude Code to follow good practices when it develops software.

| Skill | What it does for you |
|---|---|
| [`django-style-guide`](django-style-guide/SKILL.md) | Keeps Django code clean and easy to change, with each kind of code in its own place |
| [`security-style-guide`](security-style-guide/SKILL.md) | Helps every team, mobile, backend or web, build things that are hard to misuse, with a page for each kind of work |
| [`issue-report-style-guide`](issue-report-style-guide/SKILL.md) | Helps you write bug reports and tasks that someone else can understand and act on without asking you |
| [`task-workflow-style-guide`](task-workflow-style-guide/SKILL.md) | Guides you through a task step by step: create a branch, make the change, test it and open a pull request |
| [`changelog-style-guide`](changelog-style-guide/SKILL.md) | Helps you tell users what changed in a release, in words that matter to them |
| [`release-version-style-guide`](release-version-style-guide/SKILL.md) | Helps you choose the next version number and release it safely, or take back a bad release |
| [`project-docs-style-guide`](project-docs-style-guide/SKILL.md) | Helps you write guides for users and developers, and shows which pages are out of date |

## Install in a project

The skills are installed in each project that uses them, not on your computer. Everyone who clones the project then has the
same version, with nothing to install.

### Let Claude do it

Open Claude Code in the project's top folder and paste this. Use the same prompt later to bring the skills up to date.

```text
Install the ATDD-DEV skills in this project, or bring them up to date if it already has them.

1. If .claude, CLAUDE.md or AGENTS.md has uncommitted changes, show me and stop.
2. Clone all of https://github.com/ATDD-DEV/skills (no --depth) into a new temporary folder outside this project, and read
   its README.md. If you can't clone it, stop and tell me: I may not have access.
3. If this project already has some of the skills, run the clone's install.sh with --project and --check first.
   Then look at the project and tell me which skills fit it, with one reason for each. Wait for my answer.
4. Run the clone's install.sh with --project, --hook and the skills I chose. If it refuses, show me its message and stop.
   Don't copy or change the files yourself, and don't install anything in ~/.claude.
5. In CLAUDE.md (or AGENTS.md if that is what the project uses), add or update the one line that names the guides, without
   "-style-guide". For example: - Style guides: django, task-workflow
6. Run install.sh with --check, show me what changed in Git, and repeat any note the script printed. Delete the temporary
   folder. Don't commit: I'll review it first.
```

Claude asks you which skills to install, and leaves the commit to you. You need access to this repository on GitHub; the
people who clone your project don't. Restart Claude Code afterwards.

### Do it yourself

Clone this repository once, anywhere outside your projects:

```bash
git clone https://github.com/ATDD-DEV/skills.git ~/atdd-skills
cd ~/atdd-skills
```

Copy the skills a project needs into its `.claude/skills` folder, then commit them there:

```bash
./install.sh --project ~/my-project task-workflow-style-guide django-style-guide
./install.sh --project ~/my-project --check     # is any copy behind, edited or missing? changes nothing
./install.sh --project ~/my-project             # bring the copies up to date
```

Run `git pull` in the clone first. The script never commits, and stops without changing anything when a copy was edited in
the project, is newer than your clone, or would be ignored by the project's `.gitignore`. The project doesn't need the clone
afterwards: only the person who updates the copies does.

- **Everyone who can read the project can read the copies**, clients included.
- **Change a skill here, not in the project.** Then update the copies, through a pull request in each project.
- **A skill in `~/.claude/skills` hides the project's copy** with the same name, so you would follow other rules than your
  team. The script says when you have one. [Remove it](#remove-an-install-on-your-computer).
- If the project formats or lints every file, leave out `.claude/skills`: a reformatted copy counts as edited.

## Make Claude open the guides

Claude decides by itself when to load a skill, and sometimes doesn't. Say in the project's `CLAUDE.md` or `AGENTS.md` which
ones apply. This line is often enough:

```markdown
- Style guides: django, task-workflow
```

To make sure Claude opens them, put the hook in the project. Everyone who clones it then has it, with nothing to install:

```bash
./install.sh --project ~/my-project --hook task-workflow-style-guide django-style-guide
```

That adds two files next to the copied skills, `.claude/hooks/require_guides.py` and `.claude/settings.json`. The first edit,
commit or pull request that a guide covers is refused until Claude has loaded the guide, once per session. Later,
`--project` updates the hook with the skills, and `--check` compares it.

- It makes Claude open the guide. It can't make sure that every rule is followed.
- **Start Claude Code in the project's top folder.** It doesn't read a project's settings from a folder above or below it.
- It needs Python 3.9 or later. Without it nothing is blocked, and Claude Code says at the start that the check is off.
- Claude Code asks each person once whether they trust the folder. The hook runs only after that.
- Files changed by a shell command are checked at the commit, not before, and only if the command names them.

## Remove an install on your computer

Before 28 December 2026, `install.sh` could also link the skills into `~/.claude/skills`, and the hook could go into your own
settings. First copy the skills into each project that needs them. Then, in the clone you installed from:

```bash
find ~/.claude/skills -maxdepth 1 -type l -lname "$PWD/*" -print -delete    # only links into this clone
python3 hooks/require_guides.py uninstall                                   # keeps a backup of your settings
```

Restart Claude Code afterwards.

## Older skills

If you have the older `dz-django-style-guide` or `dz-git-workflow` skills, remove them from
`~/.claude/skills` first. They cover the same work, so Claude could load either copy.

`task-to-merge-style-guide` is now called `task-workflow-style-guide`. In a project that has a copy, delete
`.claude/skills/task-to-merge-style-guide`, run `./install.sh --project DIR task-workflow-style-guide`, and use the new name
in its `CLAUDE.md`. Until then the hook accepts the old name.

`flutter-style-guide` is off `main` for now. In a project that has a copy, delete `.claude/skills/flutter-style-guide`.

## Add or change a skill

Create `<name>/SKILL.md` with `name:` (the same as the folder) and `description:` in its frontmatter, and commit it:
`install.sh` copies committed versions only. To try it, copy it into a project.

After changing a skill's scripts, run its tests:

```bash
python3 -m unittest discover -s <skill>/tests
python3 -m unittest discover -s tests            # after changing install.sh
```
