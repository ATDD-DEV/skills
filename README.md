<p align="center">
  <img src=".github/images/banner.webp" width="100%" alt="ATDD: Claude can code. Give it good habits. Style guides for Claude Code, each shown as a fennec fox: frameworks, security, issue-report, task-workflow, changelog, release-version and project-docs.">
</p>

# ATDD-DEV skills

This project teaches Claude Code to follow good practices when it develops software.

| Skill | What it does for you | Needs |
|---|---|---|
| [`django-style-guide`](style-guides/django-style-guide/SKILL.md) | Keeps Django code clean and easy to change, with each kind of code in its own place | nothing |
| [`security-style-guide`](style-guides/security-style-guide/SKILL.md) | Helps every team, mobile, backend or web, build things that are hard to misuse, with a page for each kind of work | nothing |
| [`issue-report-style-guide`](style-guides/issue-report-style-guide/SKILL.md) | Helps you write bug reports and tasks that someone else can understand and act on without asking you | nothing |
| [`task-workflow-style-guide`](style-guides/task-workflow-style-guide/SKILL.md) | Guides you through a task step by step: create a branch, make the change, test it and open a pull request | Bash; `gh` or `glab` if your tasks are on GitHub or GitLab |
| [`changelog-style-guide`](style-guides/changelog-style-guide/SKILL.md) | Helps you tell users what changed in a release, in words that matter to them | Bash |
| [`release-version-style-guide`](style-guides/release-version-style-guide/SKILL.md) | Helps you choose the next version number and release it safely, or take back a bad release | Bash |
| [`project-docs-style-guide`](style-guides/project-docs-style-guide/SKILL.md) | Helps you write guides for users and developers, and shows which pages are out of date | Python; for a docs site also Node, `make` and Bash |

"Needs" is for the scripts and tools that a guide uses. Without Bash or Python the guide still works: it tells Claude how to do
the script's checks by hand, which takes longer. On Windows, Bash means Git Bash, which comes with Git for Windows.

## Install in a project

This video shows it in 2 minutes: install the plugin, set up a project, and see Claude load the guides before it writes code.

https://github.com/user-attachments/assets/910d5fa2-68d0-48fc-81b7-5ee0571c3f01

The skills are installed with a Claude Code plugin. Add it once:

```text
/plugin install atdd-skills --marketplace https://github.com/ATDD-DEV/skills.git
```

Or, in a terminal:

```bash
claude plugin install atdd-skills --marketplace https://github.com/ATDD-DEV/skills.git
```

Then open Claude Code in a project's top folder and use its commands:

| Command | What it does |
|---|---|
| `/atdd-skills:setup` | Prepares the project and asks which style guides you want |
| `/atdd-skills:add_style` | Adds a style guide later |
| `/atdd-skills:remove_style` | Removes a style guide |
| `/atdd-skills:list_style` | Shows every style guide, and which ones this project has |
| `/atdd-skills:update` | Brings the project's style guides up to date |
| `/atdd-skills:uninstall` | Removes the style guides and their configuration from the project |

You need Git and access to this repository on GitHub, and nothing else for the commands themselves. They work on Linux, macOS and
Windows.

The plugin holds only these commands. The guides are copied into the project, so everyone who clones it has the same version,
without the plugin and without access to this repository.

[SETUP.md](SETUP.md) has the steps behind each command, how the hook makes Claude open the guides, and how to remove an older
install.

## Versions

[CHANGELOG.md](CHANGELOG.md) says what changed. `claude plugin list` shows which version of the commands you have. To get the
newest, run both of these in a terminal, then restart Claude Code:

```bash
claude plugin marketplace update atdd-dev
claude plugin update atdd-skills@atdd-dev
```

The guides have no version of their own: each command copies them from the newest release, and `/atdd-skills:list_style` shows
which of yours are outdated. What is on `main` but not released yet reaches nobody.

## Add or change a skill

Create `style-guides/<name>/SKILL.md` with `name:` (the same as the folder), `description:` and `license:` in its frontmatter.
To try it before you push, copy its folder into the `.claude/skills` folder of a project.

After changing a skill's scripts, run its tests:

```bash
python3 -m unittest discover -s style-guides/<skill>/tests
python3 -m unittest discover -s tests                        # after changing the hook, the plugin or SETUP.md
```

On Windows, write `python` instead of `python3`. Every pull request also runs all the tests on Linux, macOS and Windows. Only the
tests of the docs site's `release.sh` are skipped on Windows, because Git Bash has no `rsync` and `zip`.

## License

[MIT](LICENSE). You may use, copy and change the guides, also in projects for clients, if you keep the license notice. Each
guide has it in its frontmatter, so it goes along into your projects.
