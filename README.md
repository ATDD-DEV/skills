# ATDD-DEV skills

Suggested ways of doing things at ATDD-DEV, so our work feels like it comes from one team. Use the guides that help you,
and if you know a better way, suggest it here so everyone benefits. They are Claude Code skills, so Claude can use them too.

| Skill | What it does for you |
|---|---|
| [`django-style-guide`](django-style-guide/SKILL.md) | Keeps Django code clean and easy to change, with each kind of code in its own place |
| [`security-style-guide`](security-style-guide/SKILL.md) | Helps every team, mobile, backend or web, build things that are hard to misuse, with a page for each kind of work |
| [`issue-report-style-guide`](issue-report-style-guide/SKILL.md) | Helps you write bug reports and tasks that someone else can understand and act on without asking you |
| [`task-workflow-style-guide`](task-workflow-style-guide/SKILL.md) | Guides you through a task step by step: create a branch, make the change, test it and open a pull request |
| [`changelog-style-guide`](changelog-style-guide/SKILL.md) | Helps you tell users what changed in a release, in words that matter to them |
| [`release-version-style-guide`](release-version-style-guide/SKILL.md) | Helps you choose the next version number and release it safely, or take back a bad release |
| [`project-docs-style-guide`](project-docs-style-guide/SKILL.md) | Helps you write guides for users and developers, and shows which pages are out of date |

## Install for yourself

```bash
git clone https://github.com/ATDD-DEV/skills.git ~/atdd-skills
~/atdd-skills/install.sh
```

This links each skill into `~/.claude/skills` (set `CLAUDE_SKILLS_DIR` to use another folder). It never replaces a real
folder unless you pass `--force`, which keeps a backup; an existing link with the same name is pointed at this repo.
Restart Claude Code afterwards. Keep the clone: the links point into it.

To update, run `git pull` in the clone. Run `install.sh` again only when a skill has been added.

## Share with a team

Skills in `~/.claude/skills` exist on your computer only. To give them to everyone who works on a project, copy the ones it
needs into the project and commit them:

```bash
./install.sh --project ~/my-project task-workflow-style-guide django-style-guide
./install.sh --project ~/my-project --check     # is any copy behind, edited or missing? changes nothing
./install.sh --project ~/my-project             # bring the copies up to date
```

Run `git pull` in the clone first. The script never commits, and stops without changing anything when a copy was edited in
the project, is newer than your clone, or would be ignored by the project's `.gitignore`.

- **Everyone who can read the project can read the copies**, clients included.
- **Change a skill here, not in the project.** Then update the copies, through a pull request in each project.
- **Your personal skill wins** over the project's copy with the same name. `--check` says when the two differ.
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

To have it in every project that has the line, wherever you start Claude, add it to your own settings as well:

```bash
python3 hooks/require_guides.py install       # keeps a backup; "uninstall" takes it out again
```

Keep the clone: your settings point into it. If you installed it before 27 December 2026, pull and run `install` again, since
the older entry blocks every action when the script is missing.

## Older skills

If you have the older `dz-django-style-guide` or `dz-git-workflow` skills, remove them from
`~/.claude/skills` first. They cover the same work, so Claude could load either copy.

`task-to-merge-style-guide` is now called `task-workflow-style-guide`. After pulling, remove the old link and add the new one:

```bash
rm ~/.claude/skills/task-to-merge-style-guide
./install.sh
```

In a project that has a copy, delete `.claude/skills/task-to-merge-style-guide`, run `./install.sh --project DIR
task-workflow-style-guide`, and use the new name in its `CLAUDE.md`. Until then the hook accepts the old name.

`flutter-style-guide` is off `main` for now. After pulling, remove its link, which leads nowhere:

```bash
rm ~/.claude/skills/flutter-style-guide
```

In a project that has a copy, delete `.claude/skills/flutter-style-guide`.

## Add or change a skill

Create `<name>/SKILL.md` with `name:` (the same as the folder) and `description:` in its frontmatter, then run
`./install.sh`.

After changing a skill's scripts, run its tests:

```bash
python3 -m unittest discover -s <skill>/tests
python3 -m unittest discover -s tests            # after changing install.sh
```
