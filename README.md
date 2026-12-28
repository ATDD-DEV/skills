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

Open Claude Code in the project's top folder and paste this. Use the same prompt later to bring the skills up to date.

```text
Clone https://github.com/ATDD-DEV/skills into a temporary folder and follow its SETUP.md to install the skills in this project.
```

Claude asks you which skills to install, and leaves the commit to you. You need access to this repository on GitHub; the
people who clone your project don't.

The skills go into each project, not on your computer, so everyone who clones the project has the same version.
[SETUP.md](SETUP.md) has the steps Claude follows, how to install by hand, how to make Claude open the guides, and how to
remove an older install.

## Add or change a skill

Create `<name>/SKILL.md` with `name:` (the same as the folder) and `description:` in its frontmatter, and commit it:
`install.sh` copies committed versions only. To try it, copy it into a project.

After changing a skill's scripts, run its tests:

```bash
python3 -m unittest discover -s <skill>/tests
python3 -m unittest discover -s tests            # after changing install.sh
```
