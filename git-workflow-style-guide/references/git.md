# Git details

Defaults. When the repo already does something else (its `CLAUDE.md`, `git log --oneline -30`, `git branch -a`), the
repo wins; say where you deviate.

## Contents
- Conventions
- Start a task
- While working
- Finish: verify and open the pull request
- Merge and clean up
- Work that needs an unmerged branch
- Repairs: committed on main, wrong branch, mixed tree, lost work
- Weekly check
- One-time setup
- Worktrees
- No remote
- Versions, tags, hotfixes

## Conventions

| Thing | Convention |
|---|---|
| Base | `origin/main`, always fetched first; local `main` is only a copy of it |
| Branch | `<type>/<ID>-<slug>`, types `feat fix refactor perf docs test`; `tasks/<YYYY-MM-DD>-<topic>` for logging review findings; `chore/<slug>` for work with no ID. Slug: two to four lowercase words with hyphens |
| Commit | Conventional Commits `type(scope): imperative summary` (<= 72 chars) unless the repo writes plain subjects; the body says *why*; footer `Refs: BUG-3` (several: `Refs: BUG-3, BUG-4`) |
| Integration | a pull request into `main`, merged with **Create a merge commit** |
| Release | tag `vMAJOR.MINOR.PATCH` on `main`'s merge commit, or on the project's release branch if it has them |

Why a merge commit: `git log --first-parent main` reads as the list of pull requests, `git bisect --first-parent`
finds the PR that broke something even when a commit inside it was never tested alone, and `git revert -m 1` takes a
whole task back out. Squash loses the per-commit "one reason to revert"; rebase-merge loses the task boundary.

## Start a task

```bash
git fetch --prune
bash <skill-dir>/scripts/next_id.sh BUG               # -> BUG-62 (highest across tree and every branch, plus one)
git switch -c fix/BUG-62-export-timeout --no-track origin/main
# add "- [ ] **BUG-62** what is wrong, path:line" to its section of TASKS.md
git commit -m "Log BUG-62" -m "Refs: BUG-62" -- TASKS.md   # at once: the next scan must see it
```

Commit the Log line before anything else, even if the fix will take minutes: it is what reserves the number.

## While working

- Before each commit look at `git diff --staged --stat`. If it spans unrelated areas, split it (`git add -p`). Don't
  mix mechanical changes (formatting, regenerated migrations, renames) with logic in one commit.
- Something unrelated turns up: log it as its own commit on this branch (SKILL.md rule 5), don't fix it here.
- **WIP commits:** to park unfinished work, commit on the branch with "WIP" in the summary and the real `Refs`
  (`feat(shop): WIP pricing view`). Rewrite before the pull request (`git reset --soft <commit before the WIPs>` and
  commit properly), because a broken checkpoint misleads bisect.
- Rebase onto `origin/main` whenever `main` moves under you; a branch that is a day behind is cheap to rebase, one a
  week behind is not.

## Finish: verify and open the pull request

```bash
git fetch --prune
git rebase origin/main                    # or: git rebase -x "<test command>" origin/main  (tests every commit)
<run the tests>                           # again: the rebase produced states that were never run
git push -u origin HEAD                   # a rebased branch that was pushed before: --force-with-lease --force-if-includes
gh pr create --base main --title "<what it does> (BUG-62)" --body-file <file>
```

- Use `rebase -x` when the suite takes a minute or two; with a slow suite, test the tip and rely on
  `bisect --first-parent`.
- Tick the box in `TASKS.md` in the same branch before the PR, with a short `Done <date>:` note when it helps.
- The PR body: what changed and why, how it was checked (test counts, which live or manual checks ran and which did
  not), and `Refs: BUG-62`.
- To get CI running before you are done, open the PR as a draft (`--draft`) as soon as the branch is pushed.
- Never merge into local `main` and push it. The hooks refuse both.

## Merge and clean up

Merge on GitHub with **Create a merge commit** once CI is green. Then:

```bash
git switch main && git pull --ff-only     # main moves forward to origin/main, never makes a commit of its own
git branch -d fix/BUG-62-export-timeout   # -d refuses an unmerged branch: find out why before reaching for -D
```

GitHub deletes the remote branch when "Automatically delete head branches" is on; `fetch.prune` then drops it here.

## Work that needs an unmerged branch

Branch from that branch instead of `origin/main`, and open the PR with `--base <that branch>`. Merge the first one;
when GitHub deletes its branch, it moves the second PR's base to `main`. Say so in both PR bodies. Stack two at most:
if the second could be written without the first, it should be.

## Repairs

**Committed on `main`** (triage shows `local main has N commit(s) that origin/main lacks`):

```bash
git switch main
git log --oneline origin/main..main       # the stray commits: show them to the user
git branch fix/BUG-62-export-timeout      # keep them on a task branch first
git reset --keep origin/main              # then main is a copy again; --keep refuses if it would lose local edits
git switch fix/BUG-62-export-timeout
```

If the commits belong to a task whose branch already exists with nothing on it (`git log origin/main..<branch>` is
empty), use `git branch -f <branch>` on the third line. If they belong to several tasks, branch them all, then drop
from each branch what is not its own (`git rebase --onto`, or cherry-pick each commit onto a fresh branch from
`origin/main`). If the stray commits were already pushed to `origin/main`, stop: that is history others may have, so
`git revert` it in a PR instead of rewriting it.

**Committed on the wrong task branch** (the last commit, not yet pushed):

```bash
git switch <right branch> && git cherry-pick <commit>
git switch <wrong branch> && git reset --keep HEAD~1      # pushed already: then --force-with-lease on that branch
```

**Untangling a mixed tree.** Goal: one pile of changes -> N single-purpose branches, nothing lost.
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

**Anything else:** `git reflog` (and `git reflog <branch>`) shows where every ref has been. A commit nothing points to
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
bash <skill-dir>/scripts/install_hooks.sh .   # refuses a commit or merge commit on main, and a push to main
git config pull.ff only                        # a pull never makes a merge commit
git config fetch.prune true                    # branches deleted on GitHub disappear here
```

The hooks are a seatbelt, not a lock: `--no-verify` and `ALLOW_MAIN=1` get past them. `ALLOW_MAIN=1` exists for a
release script that has to commit on `main` (a version bump): run it with that, then move the commit off `main` as
in "Committed on main" and send it as a PR. If an existing hook is in the way, `install_hooks.sh` leaves it alone and
says so; call ours from it, or use `--force` (keeps a `.bak`).

Per repository on GitHub (Settings, General, Pull Requests): allow merge commits only, and turn on "Automatically
delete head branches". Branch protection on `main` is the real lock, but GitHub offers it for private repositories
only on paid plans; where it is available, require a pull request and passing CI.

## Worktrees

For concurrent work only: an agent running while you work, a long test run, an urgent fix while another task is
mid-flight. For sequential work, `git switch` in one checkout is simpler. A worktree isolates files, not the running
app: each one needs its own virtualenv, `.env`, database, dev-server port and session cookie name, and none of the
ignored files are copied. Check before creating one:

- A Docker Compose stack that bind-mounts the checkout (`volumes: [".:/app"]`) and binds fixed ports cannot run twice.
  From a second worktree `docker compose up` fails on the ports, and `docker compose exec` either finds no stack (the
  project name comes from the directory) or reaches the first checkout's containers and tests the wrong code.
- If the project cannot run twice, use worktrees for reading code only, and keep agents that run tests in the main
  checkout.

`git worktree add -b fix/BUG-3-x ../<repo>--BUG-3 origin/main`; remove with `git worktree remove` (refuses while
dirty). Django specifics: `references/django.md`.

## No remote

A local-only repository has no pull request to merge through. Keep the branches and the Log commits; integrate with
`git switch main && git merge --no-ff <branch>` after rebasing and testing, then `git branch -d <branch>`. Don't
install the hooks: they would refuse that merge.

## Versions, tags, hotfixes

- SemVer needs a public API, which a website lacks. Treat MINOR as "release with features", PATCH as "fixes only",
  and don't agonise over MAJOR. `1.0.0` = "first version I'd put my name on", written in the milestone Goal.
- `git tag -a v1.4.0 -m "..."` on the merge commit, then `git push origin v1.4.0` (pushing a tag is not pushing
  `main`; the hooks allow it). Notes from `git log --first-parent v1.3.0..v1.4.0 --oneline` (or the
  `changelog-generator` skill).
- **Hotfix:** fix on `main` first, through a normal task branch and PR. If `main` already holds unreleased work, cut
  `release/1.4` from the tag, `git cherry-pick -x <fix>` onto it, tag `v1.4.1` there, and keep that branch for later
  patches. A release branch gets only cherry-picks and release commits, never new work, and is never merged back.
- Build the release artifact only from an exact tag.
