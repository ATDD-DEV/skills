# Git details

Defaults. When the repo already does something else (its `CLAUDE.md`, `git log --oneline -30`, `git branch -a`), the
repo wins, except for the type prefix ("Titles" below); say where you deviate. Commands for tasks and requests are in the project's adapter
(`references/trackers/`); everything here is plain Git. `42` stands for any task ID (`PROJ-42`, `T-3f9a1c`).

## Contents
- Conventions
- Start a task
- While working
- Finish: verify and open the request
- Merge and clean up
- Work that needs an unmerged branch
- Repairs: committed on main, wrong branch, mixed tree, lost work
- Weekly check
- One-time setup
- What Git does not merge or switch
- Check every request in CI
- Worktrees
- No remote

## Conventions

| Thing | Convention |
|---|---|
| Base | `origin/main`, always fetched first; local `main` is only a copy of it |
| Branch | `<type>/<ID>-<slug>`, types `feat fix refactor perf docs test`; `chore/<slug>` for the fast path. Slug: two to four lowercase words with hyphens |
| Commit | Conventional Commits `type(scope): imperative summary` (<= 72 chars); the body says *why*; footer `Refs: #42` (several: `Refs: #42, #43`) |
| Request title | the same `type(scope): summary`, for the request as a whole; see "Titles" |
| Integration | a pull or merge request into `main`, merged with a **merge commit** |

Why a merge commit: `git log --first-parent main` reads as the list of requests, `git bisect --first-parent`
finds the request that broke something even when a commit inside it was never tested alone, and `git revert -m 1` takes a
whole task back out. Squash loses the per-commit "one reason to revert"; rebase-merge loses the task boundary.

### Titles

| Case | Request title |
|---|---|
| Normal | `fix(export): stop big exports timing out` |
| The tracker links by key (Jira) | `fix(export): stop big exports timing out (PROJ-42)` |
| Breaking change | `feat(api)!: remove the v1 endpoints` |

- **Type:** the branch's own (`feat fix refactor perf docs test chore`). The scope is optional.
- **Several kinds of commits:** the type of the main purpose; a fix with its tests is `fix`. If no purpose is the main
  one, it is probably two requests.
- **The type doesn't replace the summary.** `fix: export` says nothing; say what is different after the merge.
- **The repo has plain titles so far:** use the prefix from now on, in commits and requests. Only a written rule
  (`CLAUDE.md`, `AGENTS.md`, `CONTRIBUTING.md`, a title check in CI) says otherwise. Leave old commits and merged titles alone.

## Start a task

```bash
git fetch --prune
git switch -c fix/42-export-timeout --no-track origin/main
```

Cutting from `origin/main`, not local `main`, keeps any stray local commit out. `--no-track` stops a bare `git pull`
from merging `main` into the branch.

## While working

- Before each commit look at `git diff --staged --stat`. If it spans unrelated areas, split it (`git add -p`). Don't
  mix mechanical changes (formatting, regenerated migrations, renames) with logic in one commit.
- Something unrelated turns up: log it in the tracker, don't fix it here.
- **WIP commits:** to park unfinished work, commit on the branch with "WIP" in the summary and the real `Refs`
  (`feat(shop): WIP pricing view`). Rewrite before the request (`git reset --soft <commit before the WIPs>` and
  commit properly), because a broken checkpoint misleads bisect.
- Rebase onto `origin/main` whenever `main` moves under you; a branch that is a day behind is cheap to rebase, one a
  week behind is not.

## Finish: verify and open the request

```bash
git fetch --prune
git rebase origin/main                    # or: git rebase -x "<test command>" origin/main  (tests every commit)
<run the tests>                           # again: the rebase produced states that were never run
git push -u origin HEAD                   # a rebased branch that was pushed before: --force-with-lease --force-if-includes
```

Then open the request with the adapter's command.

- Use `rebase -x` when the suite takes a minute or two; with a slow suite, test the tip and rely on
  `bisect --first-parent`.
- The body: what changed and why, how it was checked (which tests and manual checks ran, and which did not), and the
  task ID, in the form the adapter gives.
- To get CI running before you are done, open it as a draft as soon as the branch is pushed.
- Never merge into local `main` and push it. The hooks refuse both.

## Merge and clean up

Merge on the code host with a merge commit once CI is green. Then:

```bash
git switch main && git pull --ff-only     # main moves forward to origin/main, never makes a commit of its own
git branch -d fix/42-export-timeout       # -d refuses an unmerged branch: find out why before reaching for -D
```

Let the code host delete the remote branch on merge (a repository setting); `fetch.prune` then drops it here.

## Work that needs an unmerged branch

Branch from that branch instead of `origin/main`, and open the request against it. Merge the first one, then check
where the second one points: some hosts move it to `main` when the first branch is deleted, some don't. Say so in both
bodies. Stack two at most: if the second could be written without the first, it should be.

## Repairs

### Committed on main

Triage shows `local main has N commit(s) that origin/main lacks`. First keep the commits on a task branch, which changes
nothing else:

```bash
git switch main
git log --oneline origin/main..main       # the stray commits
git branch fix/42-export-timeout
```

**Then stop and ask.** Show the user the commits, the branch that now holds them, and the two commands below. "Sort it out"
is not yet a yes: they haven't seen what moves. After their yes:

```bash
git reset --keep origin/main              # main is a copy again; --keep refuses if it would lose local edits
git switch fix/42-export-timeout
```

If the commits belong to a task whose branch already exists with nothing on it (`git log origin/main..<branch>` is
empty), use `git branch -f <branch>` instead of `git branch <branch>`. If they belong to several tasks, branch them all, then drop
from each branch what is not its own (`git rebase --onto`, or cherry-pick each commit onto a fresh branch from
`origin/main`). If the stray commits were already pushed to `origin/main`, stop: that is history others may have, so
`git revert` it through a request instead of rewriting it.

### Committed on the wrong task branch

The last commit, not yet pushed:

```bash
git switch <right branch> && git cherry-pick <commit>
git switch <wrong branch> && git reset --keep HEAD~1      # pushed already: then --force-with-lease on that branch
```

### A hook refused a merge or cherry-pick on main

Files are now changed. `main` did not move, but Git had already updated the files. They are on the other branch too, so on a tree that was clean before:
`git cherry-pick --abort`, or `git reset --merge` after a merge. It drops staged changes: look at `git status` first.

### Untangling a mixed tree

Goal: one pile of changes -> N single-purpose branches, nothing lost.
1. **Safety net:** `git stash push -u -m "safety-$(date +%F-%H%M)"` then `git stash apply` (or commit to `wip/safety`).
2. **Classify** files and hunks by concern with `git status` and `git diff`. Show the user a table (concern -> files ->
   proposed ID and branch) and **get agreement before moving anything**. Call out files whose hunks belong to
   different concerns.
3. **Peel off one concern at a time,** each on its own branch from `origin/main`: whole files with `git add <files>`,
   partial files with `git add -p` (or an edited patch and `git apply --cached`). Park the rest with a named
   `git stash push -p`.
4. After each commit run `git status` and `git diff --stat`.
5. Done when the tree is clean and every change is on exactly one branch. Each branch must pass its tests **alone**;
   if one only works with its sibling, they were not independent: say so and stack them, or combine them.

### Anything else

`git reflog` (and `git reflog <branch>`) shows where every ref has been. A commit nothing points to
stays recoverable for about 30 days.

## Weekly check

```bash
git fetch --prune
bash <skill-dir>/scripts/triage.sh .      # main against origin, live branches and their age, merged ones not deleted
```

More than three live branches, or one older than a week: finish it, split it or delete it. Merged branches: delete.
The stash list should be empty.

## One-time setup

Per clone (hooks and config are not versioned, so a new clone needs them again):

```bash
bash <skill-dir>/scripts/install_hooks.sh .   # nothing local lands on main, and nothing is pushed to it
git config pull.ff only                        # a pull never makes a merge commit
git config fetch.prune true                    # branches deleted on the remote disappear here
```

The hooks are a seatbelt, not a lock: `--no-verify` and `ALLOW_MAIN=1` get past them. `ALLOW_MAIN=1` exists for a
release script that has to commit on `main` (a version bump): run it with that, then move the commit off `main` as
in "Committed on main" and send it as a request. If an existing hook is in the way, `install_hooks.sh` (git 2.28 or later) leaves it alone and
says so; call ours from it, or use `--force` (keeps a `.bak`).

If `core.hooksPath` names a folder that other repositories may use too, the script installs nothing and shows two ways:
hooks for this repository only, or `--shared` for all that use the folder. Ask the user; never pick `--shared` yourself.

Per repository, on the code host: allow merge commits only, delete branches on merge, and protect `main` if the plan
allows it (the adapter says where). Protection on the server is the real lock; the hooks cover one clone.

## Without Bash

On Windows, `bash` in PowerShell is often the one of WSL. Git Bash is usually there too; call it by its path:
`& "C:\Program Files\Git\bin\bash.exe" <skill-dir>/scripts/triage.sh .`

No Bash at all: these print what `triage.sh` looks at, in any shell. Put the default branch's name for `main`.

```bash
git status                                                  # branch, changes, a merge or rebase in progress
git rev-list --left-right --count main...origin/main        # local main: commits ahead, commits behind
git for-each-ref --no-merged=origin/main --format="%(refname:short), %(committerdate:relative): %(subject)" refs/heads
git branch --merged origin/main                             # these can be deleted, except main
git stash list
git rev-parse --git-path hooks                              # the hooks folder
```

Instead of `branch_check.sh`, read these and compare them with "Conventions", or with the project's own forms:

```bash
git branch --show-current                                   # <type>/<ID>-<slug>, or chore/<slug>
git log --no-merges origin/main..HEAD                       # each title, and Refs: <ID> in each commit
git diff --stat origin/main...HEAD                          # code changed: does the changelog need an entry?
```

The tracker is in the project's `CLAUDE.md` or `AGENTS.md`. The hooks are installed if `reference-transaction` in the hooks
folder has the text `dz-protect-main` in it.

**Installing the hooks:** Git runs them with a shell of its own, so they work without Bash. They need Git 2.28 or later. If the
hooks folder has a `reference-transaction` or `pre-push` without `dz-protect-main` in it, stop and say so: it is somebody
else's. Otherwise copy those two files from `<skill-dir>/assets/hooks/` into the hooks folder, unchanged. On Linux and macOS,
also run `chmod +x` on both. Delete a `pre-commit` or `pre-merge-commit` that has `dz-protect-main` in it: an older version put
it there.

## What Git does not merge or switch

- **Ordered migrations:** two branches that each add "the next" schema migration merge without a conflict and still
  break the sequence. After the rebase, run the framework's own check before opening the request.
- **State outside the repo:** switching branches does not undo migrations already applied to the local database. Undo
  the branch's own migrations before leaving it, or use a throwaway database.
- **Dependencies and generated files:** when a lockfile, container file or generated code differs between branches,
  reinstall or regenerate after switching.

## Check every request in CI

`branch_check.sh` ends with 1 when something has to be fixed, and with 2 when it couldn't check. So the same check can hold for
everyone, also for people who don't use an agent. Add it only when the user asks. On GitHub, with the guide in `.claude/skills`:

```yaml
on:
  pull_request:
    types: [opened, edited, synchronize, reopened]   # edited: the title can change
permissions:
  contents: read
jobs:
  branch:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
        with:
          ref: ${{ github.event.pull_request.head.sha }}
          fetch-depth: 0                             # the whole history, to compare with the base
      - env:                                         # never put these into the command itself: anyone can write a title
          BASE: origin/${{ github.base_ref }}
          BRANCH: ${{ github.head_ref }}
          TITLE: ${{ github.event.pull_request.title }}
        run: bash .claude/skills/task-workflow-style-guide/scripts/branch_check.sh --base "$BASE" --branch "$BRANCH" --title "$TITLE"
```

## Worktrees

For concurrent work only: an agent running while you work, a long test run, an urgent fix while another task is
mid-flight. For sequential work, `git switch` in one checkout is simpler. A worktree isolates files, not the running
app: each one needs its own dependencies, local settings, database, dev-server port and session cookie name, and none of the
ignored files are copied. Check before creating one:

- A Docker Compose stack that bind-mounts the checkout (`volumes: [".:/app"]`) and binds fixed ports cannot run twice.
  From a second worktree `docker compose up` fails on the ports, and `docker compose exec` either finds no stack (the
  project name comes from the directory) or reaches the first checkout's containers and tests the wrong code.
- If the project cannot run twice, use worktrees for reading code only, and keep agents that run tests in the main
  checkout.

`git worktree add --no-track -b fix/43-x ../<repo>--43 origin/main`; remove with `git worktree remove` (refuses while
dirty).

## No remote

A local-only repository has no request to merge through. Keep the branches; integrate with
`git switch main && git merge --no-ff <branch>` after rebasing and testing, then `git branch -d <branch>`. The hooks
allow this as long as no remote has a `main`.
