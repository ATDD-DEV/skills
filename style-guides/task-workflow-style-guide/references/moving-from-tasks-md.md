# When TASKS.md has grown too long

For a project that tracks work as checkboxes in one `TASKS.md`, with IDs such as `BUG-7`. Two ways out, and nothing here
runs until the user has chosen one:

- **Shorten it:** one person or a small team, and the open tasks fit on a screen or two.
- **Move to a hosted tracker:** several people log tasks, branches keep conflicting in the file, or tasks need
  discussion, screenshots or an assignee.

## Shorten it

1. **Settle open branches first**, as below: rewriting the file conflicts with every branch that edits it.
2. **Triage** the open tasks with the user into *do*, *not now* and *never*. Only *do* stays.
3. **Show the new list** in the form of `references/trackers/tasks-md.md`, one line each, and get a yes. Old IDs stay
   (`BUG-7`); new tasks get the random kind.
4. **One request** replaces the file. Its message names the last commit with the long version, because
   `git show <commit>:TASKS.md` is where finished tasks and long notes now live. Rules or decisions written in the file are
   not tasks: move them to the docs in the same request.
5. **Declare it** in `CLAUDE.md` or `AGENTS.md` (`Tasks: TASKS.md`), and correct any text there that says to tick tasks.

## Move to a hosted tracker

1. **Settle open branches first.** Merge or finish the ones that edit `TASKS.md`; what they add would be missed.
2. **Triage before moving.** List the open tasks with their age and sort them with the user into *do*, *not now* and
   *never*. Expect *never* to be large. Moving a dead backlog only gives it a nicer home.
3. **Show the exact list to be created**, with titles, types and release, and get a yes. Then create one and check it
   before the rest. Creating many at once notifies people and can hit rate limits, so go in small batches.
4. **Keep the old ID in the new title** (`Export times out (was BUG-7)`), so the ID in old commits and branches still
   finds the task. Write down old ID -> new ID as you go: if it stops halfway, that list says where to resume.
5. **Closed tasks stay behind.** Git history and the old file hold them.
6. **Retire the file in one request:** put a line at the top saying where tasks live now and that the rest is history,
   declare the tracker (SKILL.md, "Where tasks live"), and turn a `ROADMAP.md` into milestones the same way.
