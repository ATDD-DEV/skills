# Changelog

## Unreleased

### Added

- `/atdd-skills:review` checks your branch before you open a pull request. An agent that didn't do the work compares the changes with
  the "Before you finish" list of each guide, and names each broken rule with its file and line (#108).
- `task-workflow-style-guide`: Claude now runs a script before a pull request that checks the branch's name, the titles and the
  `Refs: <ID>` of each commit. If your project names them differently, write that in its `CLAUDE.md`, or Claude is told to follow the
  guide: see "Where tasks live". The script also works in CI (#107).
- `/atdd-skills:add_style` also takes a guide from another Git repository or from a folder, such as
  `/atdd-skills:add_style https://github.com/acme/guides vue-style-guide`. Claude shows what is in it and asks before it copies it, and
  again for each update. The name of the guide has to end in `-style-guide`: README, "Use a guide from somewhere else".

### Changed

- The hook holds Claude up less, most of all on Windows. It runs before every edit and every command, and on the computer where we measured
  it that now takes 0.15 seconds instead of 0.4.
- When Claude changes a file with a script, the hook now asks for the guide right after it, before the next edit or command. Before, it
  asked only at the commit, when the code was already written and tested (#110).

### Fixed

- The hook now also makes Claude load a guide before these commands, which it let through before (#70):
  - a branch: `git worktree add`, `git branch feat/x`, `git checkout -bfeat/x` and `--orphan`
  - a tag with a message that has something like `-d` in it
  - a pull request with the repository first: `gh -R owner/name pr create`
  - any of them behind `timeout`, `env`, `nice`, `nohup` or `sudo -u name`, after `elif`, as `git.exe`, or in a PowerShell block such as
    `if ($?) {git commit}`
- `project-docs-style-guide`: `check_docs.py` no longer reports example links in a code block that is in a list or a quote. It also
  reads a block with four or more backticks to its end (#74).
- `project-docs-style-guide`: on Windows, `check_docs.py` no longer stops with an error when the sources of a page match hundreds of
  files (#73).
- `project-docs-style-guide`: `check_docs.py --since` now works for docs that are a VitePress guide. It stopped with an error, or,
  when the guide has translations, could leave out the changed code that no page lists.

## v0.3.1 - 2026-12-31

Run `/atdd-skills:update` in each project that has `task-workflow-style-guide`. The other guides are the same as in v0.3.0.

### Fixed

- `task-workflow-style-guide`: `install_hooks.sh` no longer protects `main` in all your repositories when Git uses one hooks folder
  for them (`core.hooksPath`). It installs nothing there until you agree. If it did that before: delete `reference-transaction` and
  `pre-push` from the folder that `git config core.hooksPath` shows, if they contain `dz-protect-main` (#75).
- `task-workflow-style-guide`: when commits landed on `main` by mistake, Claude puts them on a branch, then shows them and asks before
  it moves `main` back. Before, it moved `main` without asking (#98).

## v0.3.0 - 2026-12-31

Run `/atdd-skills:update` in each project, to get the new guides and the new hook.

### Added

- The hook now also makes Claude load a guide that you wrote for your own project. Say at the top of the guide which files and Git
  commands it covers: `SETUP.md`, "What a guide covers" (#93).
- A template to write a style guide, for this repository or only for your own project: README, "Write a style guide". The tests
  refuse a guide here that doesn't follow it (#92).

### Changed

- Every guide now ends with "Before you finish": Claude checks its own work, and says what it didn't check (#92).
- `django-style-guide`: the project's own written rules win over the guide. Claude says where it does something else (#92).
- In this repository, the guides are now in the folder `style-guides`. The commands still recognise the copies in your projects.
  Only a link to a guide on `main` needs `style-guides/` in it (#91).

### Fixed

- On Windows, Claude no longer has to load `changelog-style-guide` before it can update that guide. In the update to this version
  it still has to, because that one runs with your old hook (#94).

## v0.2.0 - 2026-12-30

Run `/atdd-skills:update` in each project: all of this is in the hook, and each project has its own copy of it.

### Added

- A folder can ask for other style guides than the rest of the project, or for none, such as a folder with throwaway scripts. Put
  a `Style guides` line in a `CLAUDE.md` or `AGENTS.md` in that folder: `SETUP.md`, "Other guides for one folder". If a folder
  already has such a line, it now counts (#58).

### Changed

- At a commit, the hook asks only for the guides of files that changed after a command named them, and that are in the project
  being committed. Before, `cat shop/views.py` was enough, and so was a file in another project (#58).

### Fixed

- After Claude Code compacts a conversation, Claude has to load each guide again before the next action it covers. Before, a guide
  still counted as loaded, although its text could be gone. This also holds for subagents (#59).
- The hook now also refuses a shell command that clearly writes a file (`>`, `>>`, `tee` or `sed -i`) until Claude has loaded the
  guide for that file. Before, Claude was only stopped at the commit, when the code was already written (#57).
- The reminder at the start of a session tells Claude to load each guide before the first action it covers. Before, it sounded as if
  Claude had to load all of them before the first change (#60).
- `/atdd-skills:update` also updates the hook when only its settings changed, such as this reminder (#60).
- The hook finds the right project for a commit after `cd ..`, after a `cd` inside `( )`, and on Windows after `cd /c/...` (#57).
- The hook no longer hangs on a command with a very long word, such as an image as text (#58), and answers sooner when `CLAUDE.md`
  has thousands of blank lines (#65).
- The hook works when `CLAUDE.md` starts with a byte order mark, which some editors on Windows add. Before, it could do nothing in
  the whole project, without a word (#67).
- The guides can also be a list below `Style guides:`. Before, the hook ignored such a list (#66).
- Reading a file with PowerShell, such as `Get-Content shop\views.py`, no longer asks for its guide at the commit (#68).

### Security

- On Windows, the hook no longer looks at a file on a network share before you have approved the edit, unless Claude Code runs on
  that share. Before, an edit of `\\server\share\a.py` could make Windows contact that server, and send it your login name and a
  hash of your password.

## v0.1.1 - 2026-12-28

### Fixed

- The commands always use the release itself. Before, a branch with the same name as the release was used instead, without a
  warning (#50).

## v0.1.0 - 2026-12-28

The first release. The automatic tests run on Linux, macOS and Windows (#32). They don't try the commands with Claude itself.

### Breaking changes

- `install.sh` is gone. Install and update the style guides with the `/atdd-skills` commands. Guides that it copied into a
  project are still recognised (#29).
- The guides can no longer be linked into `~/.claude/skills`. They go into each project, so everyone who clones it has the same
  ones (#28).

### Added

- Plugin `atdd-skills`, with six commands: `setup`, `add_style`, `remove_style`, `list_style`, `update` and `uninstall`. None of
  them needs Python or commits anything (#29).
- Seven style guides: `django`, `security`, `issue-report`, `task-workflow`, `changelog`, `release-version` and `project-docs`,
  each with `-style-guide` after its name. Some run scripts that need Bash or Python. The README and the commands say which,
  and without them Claude does the script's checks by hand (#31).
- A hook in the project that makes Claude load a guide before the first change it covers. It needs Python 3.9 or later. Without
  it, Claude gets a reminder instead. `security-style-guide` covers all code, settings and package files (#33).

- The commands install the newest release, not what is on `main` at that moment. They say which release they use (#35).
- MIT license: you may use, copy and change the guides, also in projects for clients, if you keep the notice (#36).

### Changed

- `issue-report-style-guide`: Claude puts the severity of a bug in a label or in the tracker's own field, no longer in the text.

### Fixed

- On Windows without Git Bash, the hook no longer blocks every edit it covers (#29).
- On Windows, the hook also works in a project whose path has accents or Arabic letters. Before, it did nothing there (#32).
- On Windows, the scripts of `project-docs` no longer stop with an error at a file name with Arabic letters (#32).
- The scripts of `task-workflow`, `changelog` and `release-version` no longer stop with a syntax error when Git writes Windows
  line endings (`core.autocrlf=true`). Git Bash on Windows accepted those already; Bash on Linux and macOS did not (#30).

### Upgrading

Only if you already use the guides:

1. Install the plugin, as the README says. If you already have it, update it: README, "Versions". Until then, its commands keep
   using `main` (#35).
2. Run `/atdd-skills:update` in each project that has the guides, and commit the result.
3. If the scripts still stop with a syntax error in another clone of the project, pull the update there. Then run
   `git rm -r -q -- .claude/skills` and `git checkout HEAD -- .claude/skills`, which write the files again (#30).
4. If you linked the guides into `~/.claude/skills`, remove the links: `SETUP.md`, "Remove an install on your computer".
