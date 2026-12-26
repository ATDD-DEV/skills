# Adapter: one file per task

For a project with no hosted tracker, or one that must work offline. One file per task, because a shared list conflicts
as soon as two branches add or tick neighbouring lines. Random IDs, because two clones cannot agree on the next number.

`tasks/T-3f9a1c-export-timeout.md`:

```markdown
---
title: Exporting a big report times out
type: bug
priority: high
status: open
release: none
---
`reports/export.py:88` loads every row into memory.

Done when a 1-million-row export finishes without growing memory.
```

New ID. **Run this on its own, before writing the file, and use what it prints.** Never make one up, even if the command
fails: invented IDs look random but repeat, and then two tasks share one. If it cannot run, ask the user to run it.

```bash
echo "T-$(od -An -N3 -tx1 /dev/urandom | tr -d ' \n')"
```

`status` is `open`, `done` or `dropped`. "In progress" is not a status: it is a branch that carries the ID.

| Step | Command |
|---|---|
| Search first | `grep -ril "<words>" tasks/` |
| What is open | `grep -lx 'status: open' tasks/*.md` |
| What is in a release | `grep -lx 'release: 1.4' tasks/*.md` |
| Who has it | `git branch -a --list '*T-3f9a1c*'` |

- **Log** by adding the file on the branch you are on, uncommitted until the user says go, then as its own commit. There is no hurry: the ID cannot clash. A
  review's findings go together on a `chore/log-<topic>` branch. Nothing is written on `main`.
- **Starting a task whose file is not on `main` yet:** cherry-pick the commit that added it onto the new branch.
- **Close** when the work is finished and tested, not before, by setting `status: done` on the task's branch, in the same request as the code, so both reach `main`
  together. Keep closed files: the ID in old commits still leads somewhere.
- The list on a branch is only as fresh as its last rebase. Read it on an up-to-date `main`.
- **The request** comes from the code host's adapter. With no host: `references/git.md`, "No remote".
