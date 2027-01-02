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
| `/atdd-skills:add_style` | Adds a style guide later, also [one from somewhere else](#use-a-guide-from-somewhere-else) |
| `/atdd-skills:remove_style` | Removes a style guide |
| `/atdd-skills:list_style` | Shows every style guide, and which ones this project has |
| `/atdd-skills:update` | Brings the project's style guides up to date |
| `/atdd-skills:review` | Before you open a pull request: checks your branch against the "Before you finish" list of each guide that covers it |
| `/atdd-skills:uninstall` | Removes the style guides and their configuration from the project |

You need Git and access to this repository on GitHub, and nothing else for the commands themselves. They work on Linux, macOS and
Windows.

The plugin holds only these commands. The guides are copied into the project, so everyone who clones it has the same version,
without the plugin and without access to this repository.

[SETUP.md](SETUP.md) has the steps behind the commands that change a project, how the hook makes Claude open the guides, and how to
remove an older install.

### Check a branch before its pull request

Commit your work, then run `/atdd-skills:review`. To compare with another branch than the remote's default one, name it:
`/atdd-skills:review origin/develop`. An agent that didn't do the work reads the changes and the lists. It names each broken rule with
its file and line, and says what it couldn't check, such as whether the tests passed. It changes nothing, and it doesn't look for bugs:
`/code-review` does that.

On branches of up to 400 changed lines it took 20 to 65 seconds, and 0.20 to 0.60 dollars at API prices.

## Use a guide from somewhere else

Your team can keep guides in a repository of its own. Give the address of any Git repository that you can clone, private ones too:

```text
/atdd-skills:add_style https://github.com/acme/guides vue-style-guide
```

- **What works:** a folder with a `SKILL.md` and a name that ends in `-style-guide`. Leave out the name to choose from a list.
- **You decide first.** Claude shows what is in the guide, such as scripts and commands that run by themselves, and copies it only
  after you agree. It asks again for each new version. Use only guides from people you trust: your whole team's Claude follows them.
- **Listing, updating and removing** work as for the guides here. The guide follows the main branch of its repository. To stay on one
  version, name a tag: `... vue-style-guide at v1.2.0`.
- **From a folder on your computer:** `/atdd-skills:add_style ../guides vue-style-guide`. `/atdd-skills:update` can't update such a
  copy: add it again from the folder.

## Versions

[CHANGELOG.md](CHANGELOG.md) says what changed. `claude plugin list` shows which version of the commands you have. To get the
newest, run both of these in a terminal, then restart Claude Code:

```bash
claude plugin marketplace update atdd-dev
claude plugin update atdd-skills@atdd-dev
```

The guides have no version of their own: each command copies them from the newest release, and `/atdd-skills:list_style` shows
which of yours are outdated. What is on `main` but not released yet reaches nobody.

## Write a style guide

Every guide has the same parts, from [`template/`](template/SKILL.md): when to use it, the rules, "Before you finish" and "Rails for
agents". So Claude knows when to load it, checks its own work against it, and knows where to stop and ask.

1. Copy the folder `template` to `style-guides/<topic>-style-guide`.
2. Write the prompts in `evals/evals.json` first, and try them without the guide. What Claude does wrong is what the guide is for.
3. Fill in `SKILL.md`: replace each `TODO`, and follow and then delete the comments.
4. Try the same prompts with the guide: copy its folder, without `evals`, into `.claude/skills` of a test project. Change the guide
   until Claude does what you expect.
5. Add the guide to the table at the top of this page, and add a line to the changelog.
6. Run the tests. They say what is missing or differs from the template:

```bash
python3 -m unittest discover -s tests                        # after any change to a guide, the hook, the plugin or SETUP.md
python3 -m unittest discover -s style-guides/<guide>/tests   # after changing the scripts of a guide
```

**A guide for your own project only** follows the same template. Put it in the project, in
`.claude/skills/<topic>-style-guide/SKILL.md`, with your own license or none, and add its name to the `Style guides` line in the
project's `CLAUDE.md`. The `/atdd-skills` commands leave it alone. If the project has the hook (`/atdd-skills:setup` adds it), Claude has to load your
guide too before it changes a file that the guide covers. Try it: ask Claude to change such a file in a new session. If it doesn't
load the guide first, look at `covers-files`: [SETUP.md](SETUP.md#what-a-guide-covers).

On Windows, write `python` instead of `python3`. Every pull request also runs all the tests on Linux, macOS and Windows. Only the
tests of the docs site's `release.sh` are skipped on Windows, because Git Bash has no `rsync` and `zip`.

## License

[MIT](LICENSE). You may use, copy and change the guides, also in projects for clients, if you keep the license notice. Each
guide has it in its frontmatter, so it goes along into your projects.
