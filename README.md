# ATDD-DEV skills

Claude Code skills for how ATDD-DEV writes Django and Flutter code, and how work moves from task to release.

| Skill | What it covers |
|---|---|
| [`changelog-style-guide`](changelog-style-guide/SKILL.md) | Changelogs and release notes on any stack: what earns an entry, how a bullet is built, where breaking changes go, with a checker |
| [`django-style-guide`](django-style-guide/SKILL.md) | Django and Wagtail: thin models, forms and views, business logic in `services.py`, templates split into partials |
| [`release-version-style-guide`](release-version-style-guide/SKILL.md) | Planning a release, version numbers, tags, patches to old versions and withdrawals on any stack, with a pre-tag check |
| [`flutter-style-guide`](flutter-style-guide/SKILL.md) | Flutter with bloc/cubit: cubits own each flow and reach the UI through interfaces, plus code style, testing and engineering practice |
| [`project-docs-style-guide`](project-docs-style-guide/SKILL.md) | Project docs written from the code with any tool, a checker for pages the code has outgrown, and a ready Docusaurus site with safe uploads |
| [`task-to-merge-style-guide`](task-to-merge-style-guide/SKILL.md) | Task to merge on any stack: tasks in GitHub, GitLab, Jira, another tracker or a short `TASKS.md`, one branch per task, `main` changed only by pull or merge request |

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
./install.sh --project ~/my-project task-to-merge-style-guide django-style-guide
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
- Style guides: django, task-to-merge
```

To enforce it, add the hook to your own Claude settings, once per computer:

```bash
python3 hooks/require_guides.py install       # keeps a backup; "uninstall" takes it out again
```

In a project with that line, the first edit, commit or pull request that a guide covers is refused until Claude has loaded
the guide, once per session. Projects without the line are not affected, and a guide that isn't installed never blocks.

- It makes Claude open the guide. It can't make sure that every rule is followed.
- Files changed by a shell command are checked at the commit, not before, and only if the command names them.
- It needs Python 3.9 or later. Keep the clone: your settings point into it. If the script is missing, Claude Code shows a
  hook error and goes on without the check.
- Installed it before 27 December 2026? Pull and run `install` again: the older entry blocks every action if the script is
  missing.

## Older skills

If you have the older `dz-django-style-guide`, `dz-flutter-style-guide` or `dz-git-workflow` skills, remove them from
`~/.claude/skills` first. They cover the same work, so Claude could load either copy.

## Add or change a skill

Create `<name>/SKILL.md` with `name:` (the same as the folder) and `description:` in its frontmatter, then run
`./install.sh`.

After changing a skill's scripts, run its tests:

```bash
python3 -m unittest discover -s <skill>/tests
python3 -m unittest discover -s tests            # after changing install.sh
```
