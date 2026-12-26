# ATDD-DEV skills

Claude Code skills for how ATDD-DEV writes Django and Flutter code, and how work moves from task to release.

| Skill | What it covers |
|---|---|
| [`changelog-style-guide`](changelog-style-guide/SKILL.md) | Changelogs and release notes on any stack: what earns an entry, how a bullet is built, where breaking changes go, with a checker |
| [`django-style-guide`](django-style-guide/SKILL.md) | Django and Wagtail: thin models, forms and views, business logic in `services.py`, templates split into partials |
| [`release-version-style-guide`](release-version-style-guide/SKILL.md) | Planning a release, version numbers, tags, patches to old versions and withdrawals on any stack, with a pre-tag check |
| [`flutter-style-guide`](flutter-style-guide/SKILL.md) | Flutter with bloc/cubit: cubits own each flow and reach the UI through interfaces, plus code style, testing and engineering practice |
| [`project-docs-style-guide`](project-docs-style-guide/SKILL.md) | Project docs written from the code with any tool, a checker for pages the code has outgrown, and a ready Docusaurus site with safe uploads |
| [`task-to-merge-style-guide`](task-to-merge-style-guide/SKILL.md) | Task to merge on any stack: tasks in GitHub, GitLab, Jira, another tracker or plain files, one branch per task, `main` changed only by pull or merge request |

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
python3 -m unittest discover -s <skill>/tests
```
