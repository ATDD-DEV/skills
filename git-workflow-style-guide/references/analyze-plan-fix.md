# TASKS.md: Analyze -> Plan -> Fix -> Submit

Use for a review, a bug hunt, or any batch of fixes to track across sessions. The stages stay separate: finding things,
deciding what to do, and doing it. Nothing is fixed without being recorded, nothing recorded without a priority.

## 1. Analyze
Read the code asked about and produce findings (bugs, missing validation, smells, dead code, missing tests). **Do not
fix anything yet, even one-liners.** Note `file:line` for each.

## 2. Plan: write findings into TASKS.md
Read the existing `TASKS.md` first (it may have changed). If none exists, start with a one-line description:

```markdown
# TASKS

Findings from an architecture review of `app/`. Ordered by priority. Unchecked = not started.
```

For each finding:
1. Pick or create a category section (`## Bugs`, `## Architecture`, ...). Names fit the project.
2. Assign the next ID: short uppercase prefix + number. Common prefixes: `BUG`, `FEAT`, `ARCH`, `PERF`, `SEC`, `TEST`,
   `DOC`; reuse the project's existing prefixes before inventing one. Never reuse or renumber an ID, even after the
   task is done or deleted. Take the number from `bash <skill-dir>/scripts/next_id.sh BUG` after `git fetch --prune`:
   it reads the working tree and every local and remote branch, because another open branch may already hold the
   next number. Several new IDs of one prefix: the script's answer, then count up.
3. Write an unchecked checkbox, ID bolded, one to a few sentences, and a location when there is one:
   ```markdown
   - [ ] **BUG-2** Add a "no face detected" check in `smile_challenge.py` before indexing
         `face_feature["stats"]`, so a faceless image raises `NoFaceDetectedError`, not an uncaught `TypeError`.
   ```
   Continuation lines align under the text.
4. Order by priority within the section, not discovery order.
5. **Where the lines go: never on `main`.** A review's batch goes on one branch from `origin/main`,
   `tasks/<YYYY-MM-DD>-<topic>` (creating it is fine), committed as one `Log BUG-5 to BUG-9 and ARCH-2` commit with
   a `Refs:` footer listing them, and merged as a small PR. A single finding noticed mid-task is a commit of its own on
   the current branch. Either way, propose the commit; the user says go.

Show the list (or diff) to the user before any code changes. This is where they reprioritise or reject.

## 3. Fix
Work unchecked tasks top to bottom unless told otherwise: implement, **verify** (tests or observed behaviour), then flip
`[ ]` to `[x]` immediately, not in a batch at the end. A fix that reveals a new problem gets a new ID, not a silent
extension of the current task. Each task gets its own branch from `origin/main` (`references/git.md`); a task whose Log commit is not
on `main` yet starts by cherry-picking that commit.

## 4. Submit
Summarise what changed and which IDs it closes. Prepare the commits and the pull request (`references/git.md`,
"Finish"), but do not make them yourself.

**Closed tasks stay where they are as `- [x] **ID** ...`; do not move or delete them** (the roadmap checker reads
them). If `TASKS.md` already has a "Done" section for session notes, an entry there is a plain list line starting
with the ID and how it was verified (`- BUG-2 verified by test_smile.py`); the checker treats those as done.
