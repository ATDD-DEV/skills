---
name: git-workflow-style-guide
description: Task-to-release git workflow for a solo developer. Findings become stable-ID tasks in TASKS.md (BUG-1, FEAT-2, ARCH-3); each task gets a short-lived branch from origin/main whose first commit logs its ID; commits cite the ID; main changes only through pull requests, and local main stays an exact copy of origin/main (git hooks enforce it); releases can be declared in ROADMAP.md and shipped as tags. Use it whenever work is started, logged, switched, finished or shipped - "log this as a task", "next ID", "start BUG-7", "open a PR", "is main up to date", "I committed on main by mistake", "clean up my branches", "my tree is a mess", "run a review / Analyze Plan Fix Submit", tagging, versioning, release planning ("what's left for 1.0", "can I add X to this release", "is this ready to ship") - and before the first edit of any fix, feature or refactor, to put the work on the right branch, even if the user does not name the workflow.
---

# Git workflow

One pipeline. Each step hands the next an **ID**:

```
find -> ID in TASKS.md -> branch from origin/main, first commit "Log ID" -> commits (Refs: ID) -> verify, tick
     -> pull request -> merge commit on main -> [milestone] -> tag
```

| File / thing | Answers | Detail in |
|---|---|---|
| `TASKS.md` | What is the work? (ID, description, checkbox) | `references/analyze-plan-fix.md` |
| branches, commits, pull requests, hooks | Which change belongs to which task, and how it reaches `main` | `references/git.md` |
| `ROADMAP.md` (optional) | Which release does each task ship in? | `references/roadmap.md` |
| git tags | What actually shipped? | `references/git.md` |
| Django projects only | Migrations, switching branches, worktrees, deploy checks | `references/django.md` |

This skill owns `TASKS.md`. Read only the reference you need; most requests need just this page.

**Scripts** (`<skill-dir>` is the directory holding this file; run them from the project root, don't read them):
`triage.sh .` (read-only snapshot of branch, tree, `main` against `origin/main`, live branches, hooks),
`next_id.sh BUG` (the next free ID across the working tree and every local and remote branch),
`install_hooks.sh .` (once per clone, with the user's yes: refuse a commit on `main` and a push to it),
`python3 <skill-dir>/scripts/roadmap_check.py .` (release progress). Shell scripts run with `bash <skill-dir>/scripts/...`.

## The core rules

1. **Local `main` is a copy of `origin/main`.** Nothing is committed on it, not a task line and not a typo fix. It
   moves only with `git pull --ff-only`. A commit made on local `main` either gets pushed past review or sits there
   while `main` drifts, and every branch cut from it carries the stray commit along.
2. **`main` changes only through a pull request**, merged with a merge commit (the PR is the task boundary, and
   `git log --first-parent main` lists them). A repo with no remote merges locally instead: `references/git.md`.
3. **No substantive work without an ID.** A feature, fix or refactor with no task gets a one-line entry in
   `TASKS.md` first (`- [ ] **BUG-7** description, path:line`). IDs are stable: never reuse or renumber one. Typos,
   formatting, dependency and version bumps need no ID; they still go on a branch (`chore/<short-name>`), with no
   `Refs`.
4. **One task = one branch, cut from `origin/main`:** `git fetch --prune && git switch -c fix/BUG-7-login-throttle
   --no-track origin/main`. Cutting from `origin/main`, not local `main`, keeps any stray local commit out, and
   `--no-track` stops a bare `git pull` from merging `main` into the branch. A worktree is for *concurrent* work only,
   and only where the project can run twice side by side (`references/git.md`).
5. **An ID is logged by a commit of its own, never on `main`.** Take the number from `next_id.sh` (it scans every
   branch, so two open branches cannot take the same one), then commit the line at once, since an uncommitted line is
   invisible to the next scan:
   - starting the task now: the first commit of its new branch (`Log BUG-7`);
   - noticed in the middle of another task: alone on the current branch; it reaches `main` with that PR;
   - a review's findings: one `tasks/<date>-<topic>` branch, merged as a small PR.
   To start a task whose ID is not on `main` yet, branch from `origin/main` and `git cherry-pick` its Log commit.
6. **One commit = one reason to revert it**, with `Refs: BUG-7` in the footer. If the message needs "and", split it.
7. **Verify before ticking.** Run the tests, then flip `- [ ]` to `- [x]` on the same branch, right away.
8. **Don't fix while analysing.** Findings go to `TASKS.md` first; fixing comes after the user has seen the list.
9. **Drift check.** If the diff now touches a second concern, say so and propose a new ID and branch. Unrelated things
   noticed mid-task are logged (rule 5), not fixed in this diff.
10. **Limit work in flight:** about three live branches, none older than about a week, and a merged branch is
    deleted the day it merges. Unfinished parallel work is where this workflow usually breaks down.

## Starting any task

Run `triage.sh` and report it in 3-5 lines: branch, tree, `main` against `origin/main`, live branches, hooks.

- **About to edit on `main` or on another task's branch:** create the task branch first. Uncommitted edits come along
  with `git switch -c`, so it is never too late before the first commit.
- **Local `main` is ahead of `origin/main`:** those commits belong to some task. Say so and offer the repair in
  `references/git.md` ("Committed on main") before starting anything new.
- **Clean tree:** create the branch (rule 4) and log the ID (rule 5).
- **Dirty tree:** the rule is "clean before you *switch* task, rebase, merge or remove a worktree", not "never edit".
  If the dirty files belong to the task in progress, carry on. If they belong to something else, untangle them first
  (`references/git.md`, "Untangling a mixed tree"). Park unfinished work as a WIP commit on its branch, not a stash
  (stashes are shared across worktrees and lose their task).
- **Too much in flight** (triage flags it): say so and suggest finishing, splitting or deleting one.
- **Hooks not installed:** offer `install_hooks.sh` once. They catch the mistake rule 1 is about, for you and for Claude.

## Finishing a task

`git fetch --prune && git rebase origin/main`, run the tests again (Django: also `makemigrations --check`), tick the
box, then propose `git push -u origin HEAD` and `gh pr create --base main` with a body that says what changed, why,
how it was checked, and `Refs: BUG-7`. After the PR is merged on GitHub: `git switch main && git pull --ff-only &&
git branch -d <branch>`. Details and repairs: `references/git.md`.

## Releasing (only when the user wants it)

Planning ahead is optional. If the user declares "this release will contain these tasks", use
`references/roadmap.md`. If they just want to ship what is done, tag the merge commit on `main` (or follow the
project's own release document if it has release branches) and skip the roadmap. Either way, **whatever is deployed
must be a tag**, and any release artifact is named with it (`<name>-v1.4.0.zip`), so "what is live?" always has an
answer. A version bump on `main` after a release goes through a `chore/` branch and a PR like everything else.

## Rails for Claude

- **Never commit, push, merge, tag, force-push or open a PR on your own initiative.** Propose the exact commands and
  message; run them when the user says go. Creating a local branch or worktree for a task the user asked you to start
  is fine; do not do it for work they haven't asked for.
- **Never use `--no-verify` or `ALLOW_MAIN=1`** unless the user asks for that exact command. The hooks exist to stop
  the habit of committing on `main`; going around them quietly brings it back.
- Never `--force` onto `main` or a shared branch. On your own branch: `--force-with-lease --force-if-includes`.
- Don't `git reset --hard`, `git clean -fd`, `git checkout -- .`, move `main` back, or delete branches or stashes
  without showing exactly what would be lost or moved and getting a yes. `git reflog` is the recovery path.
- Never tick a box, or change milestone state, to make a checker go green. Fix reality instead.
- If the repo has its own conventions (its `CLAUDE.md`, `git log --oneline -30`, existing branch names, its merge
  method), follow the repo and say where you deviate from this skill.
- The rails are prose, so they are advisory: a `permissions` `ask` rule in `~/.claude/settings.json` for
  `git commit`, `git push` and `git tag` is what enforces them. Offer to add one; do not add it unprompted.
- Keep output short: the triage summary or the checker summary, not the file.
