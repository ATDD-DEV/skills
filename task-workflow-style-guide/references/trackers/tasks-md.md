# Adapter: a short TASKS.md

For a project with no hosted tracker, or one that must work offline. One file, open tasks only, **one line each**, most
important first:

```markdown
# Tasks

Open tasks only, one line each, most important first. The request that finishes a task deletes its line.

- T-3f9a1c fix: exporting a big report times out, `reports/export.py:88` [1.4]
- T-b07e52 feat: customers can download their invoices
```

A line is the ID, the type its branch will have, the problem and where it is, and the release in brackets if it has one.
No checkboxes, status, dates or notes: a task in the file is open, and "in progress" is a branch that carries its ID.

**The list is short because nothing else goes in it.** What the fixer needs beyond the line (steps, a log, what "done"
looks like) goes in the message of the commit that adds it, where `git log -S` finds it later. When lines keep needing
more than that, when there are more than about 30, or when several people log tasks every week, the project has outgrown a
file: say so once, and offer a hosted tracker.

New ID. **Run this on its own, before writing the line, and use what it prints.** Never make one up, even if the command
fails: invented IDs look random but repeat, and then two tasks share one. If it cannot run, ask the user to run it. IDs are
random because two clones cannot agree on the next number, and deleted lines no longer show which numbers were used.

```bash
echo "T-$(od -An -N3 -tx1 /dev/urandom | tr -d ' \n')"
```

| Step | Command |
|---|---|
| Search first | `grep -in "<word>" TASKS.md`, then finished ones: `git log --oneline -i -G"<word>" -- TASKS.md` |
| What is open | `git show origin/main:TASKS.md` |
| What is left in a release | `grep -F '[1.4' TASKS.md` (`[1.4 could]` marks one that may be cut) |
| Who has it | `git branch -a --list '*T-3f9a1c*'` |
| What became of it | `git log -S'T-3f9a1c' -- TASKS.md`: the commits that added and deleted the line |

- **Log** by adding the line on the branch you are on, uncommitted until the user says go, then as its own commit. A
  review's findings go together on a `chore/log-<topic>` branch. Nothing is written on `main`.
- **Starting a new task right away:** give it an ID and a branch, and no line. The line would be added and deleted in the
  same request, and could conflict twice on the way. The branch shows that it is in progress, and the request says what it was.
  Add the line if you stop before it is finished.
- **Starting a task whose line is on another branch, not merged yet:** cherry-pick the commit that added it, so that this
  branch can delete it.
- **Close** when the work is finished and tested, not before, by deleting the line on the task's branch, in the same request
  as the code, so both reach `main` together. Dropping a task is deleting its line too; the commit message says why.
- **A conflict in the file** means two branches touched neighbouring lines. Keep the new lines of both sides, and don't
  bring back a line that one side deleted.
- **The request** comes from the code host's adapter. With no host: `references/git.md`, "No remote".

`Tasks: files` in an older declaration means one file per task in `tasks/`. Keep using them as they are, and offer once to
move the open ones into `TASKS.md`.
