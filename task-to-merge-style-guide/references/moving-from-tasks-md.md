# Moving from TASKS.md

For a project that tracks work as checkboxes in one `TASKS.md`, with IDs such as `BUG-7`. Worth it when branches keep
conflicting in that file, when many commits touch nothing else, or when it has grown too long to read. Nothing here
runs until the user has chosen a tracker.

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
