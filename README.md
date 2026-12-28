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

Add the commands to your Claude Code once:

```text
/plugin install atdd-skills --marketplace https://github.com/ATDD-DEV/skills.git
```

Then open Claude Code in a project's top folder and use them there:

| Command | What it does |
|---|---|
| `/atdd-skills:setup` | Prepares the project and asks which style guides you want |
| `/atdd-skills:add_style` | Adds a style guide later |
| `/atdd-skills:remove_style` | Removes a style guide |
| `/atdd-skills:list_style` | Shows every style guide, and which ones this project has |
| `/atdd-skills:update` | Brings the project's style guides up to date |
| `/atdd-skills:uninstall` | Removes the style guides and their configuration from the project |

No command commits anything: you review the changes first. You need access to this repository on GitHub.

The plugin holds only these commands. The guides are copied into the project, so everyone who clones it has the same version,
without the plugin and without access to this repository.

If you don't want the plugin, paste this instead:

```text
Clone https://github.com/ATDD-DEV/skills into a temporary folder and follow its SETUP.md to install the skills in this project.
```

[SETUP.md](SETUP.md) has the steps Claude follows, how to install by hand, how to make Claude open the guides, and how to
remove an older install.

## Add or change a skill

Create `<name>/SKILL.md` with `name:` (the same as the folder) and `description:` in its frontmatter, and commit it:
`install.sh` copies committed versions only. To try it, copy it into a project.

After changing a skill's scripts, run its tests:

```bash
python3 -m unittest discover -s <skill>/tests
python3 -m unittest discover -s tests            # after changing install.sh, the hook, the plugin or SETUP.md
```
