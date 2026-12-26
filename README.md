# ATDD-DEV skills

Claude Code skills for how ATDD-DEV writes Django and Flutter code, and how work moves from task to release and is
described to the people who use it.

| Skill | What it covers |
|---|---|
| [`changelog-style-guide`](changelog-style-guide/SKILL.md) | Changelogs and release notes on any stack: what earns an entry, how a bullet is built, where breaking changes go, with a checker |
| [`release-version-style-guide`](release-version-style-guide/SKILL.md) | Version numbers, tags, releases, patches to old versions and withdrawals on any stack, with a pre-tag check |
| [`django-style-guide`](django-style-guide/SKILL.md) | Django and Wagtail: thin models, forms and views, business logic in `services.py`, templates split into partials |
| [`flutter-style-guide`](flutter-style-guide/SKILL.md) | Flutter with bloc/cubit: cubits own each flow and reach the UI through interfaces, plus code style, testing and engineering practice |
| [`git-workflow-style-guide`](git-workflow-style-guide/SKILL.md) | Task IDs in `TASKS.md`, one branch per task, pull-request-only `main`, optional release milestones and tags |

## Install

```bash
git clone https://github.com/ATDD-DEV/skills.git ~/atdd-skills
~/atdd-skills/install.sh
```

This links each skill into `~/.claude/skills` (set `CLAUDE_SKILLS_DIR` to use another folder). It never replaces a real
folder unless you pass `--force`, which keeps a backup; an existing link with the same name is pointed at this repo.
Restart Claude Code afterwards. Keep the clone: the links point into it.

To update, run `git pull` in the clone. Run `install.sh` again only when a skill has been added.

If you have the older `dz-django-style-guide`, `dz-flutter-style-guide` or `dz-git-workflow` skills, remove them from
`~/.claude/skills` first. They cover the same work, so Claude could load either copy.

## Add or change a skill

Create `<name>/SKILL.md` with `name:` (the same as the folder) and `description:` in its frontmatter, then run
`./install.sh`.

After changing a skill's scripts, run its tests:

```bash
python3 -m unittest discover -s changelog-style-guide/tests
python3 -m unittest discover -s release-version-style-guide/tests
cd git-workflow-style-guide/tests && python3 -m unittest test_scripts
```
