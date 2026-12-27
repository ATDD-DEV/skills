# ATDD-DEV skills

Claude Code skills for how ATDD-DEV writes Django and Flutter code, how work moves from task to release, and how the result is shown.

| Skill | What it covers |
|---|---|
| [`changelog-style-guide`](changelog-style-guide/SKILL.md) | Changelogs and release notes on any stack: what earns an entry, how a bullet is built, where breaking changes go, with a checker |
| [`django-style-guide`](django-style-guide/SKILL.md) | Django and Wagtail: thin models, forms and views, business logic in `services.py`, templates split into partials |
| [`release-version-style-guide`](release-version-style-guide/SKILL.md) | Planning a release, version numbers, tags, patches to old versions and withdrawals on any stack, with a pre-tag check |
| [`flutter-style-guide`](flutter-style-guide/SKILL.md) | Flutter with bloc/cubit: cubits own each flow and reach the UI through interfaces, plus code style, testing and engineering practice |
| [`project-docs-style-guide`](project-docs-style-guide/SKILL.md) | Project docs written from the code with any tool, a checker for pages the code has outgrown, and a ready VitePress setup: separate user and developer guides, with safe uploads |
| [`task-workflow-style-guide`](task-workflow-style-guide/SKILL.md) | From task to merge on any stack: tasks in GitHub, GitLab, Jira, another tracker or a short `TASKS.md`, one branch per task, `main` changed only by pull or merge request |
| [`tutorial-video-style-guide`](tutorial-video-style-guide/SKILL.md) | Narrated tutorial videos of an Android app with HyperFrames: the real app filmed by a script, a local voice, captions, zooms, and a checked MP4 |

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

To enforce it, put the hook in the project. Everyone who clones it then has it, with nothing to install:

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

If you have the older `dz-django-style-guide`, `dz-flutter-style-guide` or `dz-git-workflow` skills, remove them from
`~/.claude/skills` first. They cover the same work, so Claude could load either copy.

`task-to-merge-style-guide` is now called `task-workflow-style-guide`. After pulling, remove the old link and add the new one:

```bash
rm ~/.claude/skills/task-to-merge-style-guide
./install.sh
```

In a project that has a copy, delete `.claude/skills/task-to-merge-style-guide`, run `./install.sh --project DIR
task-workflow-style-guide`, and use the new name in its `CLAUDE.md`. Until then the hook accepts the old name.

## Add or change a skill

Create `<name>/SKILL.md` with `name:` (the same as the folder) and `description:` in its frontmatter, then run
`./install.sh`.

After changing a skill's scripts, run its tests:

```bash
python3 -m unittest discover -s <skill>/tests
python3 -m unittest discover -s tests            # after changing install.sh
```
