# ROADMAP.md: declare a release, then protect it

Use this only when the user wants to declare a release ahead.

`ROADMAP.md` stores **only task IDs**, never descriptions or checkbox state (a second copy would drift). Progress is
computed from `TASKS.md` by `<skill-dir>/scripts/roadmap_check.py`. Run it on an up-to-date `main` (`git switch main && git pull --ff-only`): a box ticked on an unmerged branch is not
progress yet.

## Format (the script parses this)
```markdown
# ROADMAP

## Public launch
Status: active            <!-- planned | active | released -->
Target: 2026-12-15        <!-- a date, or "none" -->
Version: next MINOR       <!-- decided at tag time; write the number only when tagging -->
Goal: A visitor can browse, order and pay without help.

### Scope
- FEAT-1
- BUG-3

### Out of scope
- Multi-language support (-> later)

### Scope changes
- 2026-11-20 added BUG-7: checkout crash found in testing

## Backlog
- FEAT-9
```
One `## <name>` per milestone, IDs only under `### Scope`, each ID in exactly one milestone or Backlog, every
Scope-changes line dated with a reason. Name milestones by **goal**; the version number is assigned when you tag,
from what actually shipped.

## Declaring a milestone
1. Run `python3 <skill-dir>/scripts/roadmap_check.py .` (works with no ROADMAP.md; lists open tasks as unscheduled).
2. Draft with the user, pushing back at each step: **Goal first** ("when this ships, X is true for Y"; two "and"s means
   two milestones) -> **scope** from existing IDs (no ID, no scope) -> **Out of scope** (name tempting extras now so
   a later "no" is cheap) -> **size check**: ask what they would cut with half the time, and compare scope to their
   measured pace (tasks finished per week in past milestones). The checker's >10-task warning is only a smoke alarm.
3. **Mark each task Must or Could** (e.g. `- FEAT-4  (could)`); aim for roughly 60% Must at most 20% Could. Without it,
   "cut lowest priority first" has nothing real to cut. Leave slack (~20-25%) for production bugs and client requests.
4. Show the ROADMAP diff before writing it. Only one milestone is `active`; detail only the next one or two. Later
   ones stay a goal line with no scope.

## Date vs scope
You can fix at most one. A **launch** defined by a feature list is scope-driven: set `Target: none` or treat the
date as a forecast. After launch, small time-boxed milestones (fixed date, cut scope) work well. Ask which the user
means; don't assume. A failed quality check moves the date; a late feature moves out of the milestone.

## During the milestone
Work only tasks in the active Scope, plus hotfixes. For anything else offer: (a) add it and name what leaves,
(b) next milestone or Backlog, (c) a hotfix, only if it is a production bug. **Scope changes** go through: state the trade, get the user's yes, edit Scope,
append a dated line to Scope changes, re-run the checker. A **hotfix** is fixed on `main` first, then patched onto the latest tag
(`references/git.md`, "Versions, tags, hotfixes").

## Is it ready? (release gate)
Copy this checklist and report each item as done or not:

```
- [ ] 1. Checker run on main reports no ERROR lines (fix the cause, re-run until clean)
- [ ] 2. Every Scope ID is [x] (a cut goes through the scope-change protocol first)
- [ ] 3. On main: tests pass, CI mirrors production, tree clean
- [ ] 4. Deploy safety: migrations reviewed; fresh backup exists and a restore has been tried once;
         rollback path (previous artifact kept); deployed site reports the new release
- [ ] 5. The Goal sentence is true - the user checks it themselves. Tasks done is not goal met.
```
Django specifics for items 3-4: `references/django.md`.

Then, with the user's approval only: tag, set `Status: released`, add `Released: <date> (tag vX.Y.Z)`, and move leftover
ideas to the next milestone or Backlog. A released milestone's Scope is **frozen** (the checker does not detect edits;
use `git log -p ROADMAP.md`). Corrections go into a later milestone.

## Retrospective (keep it, 2 minutes)
Compare original Scope (first version in git history) with what shipped: planned / delivered / added / dropped, date
hit or missed. If scope grew by more than 30% or dates slipped repeatedly, propose smaller milestones. This is the only
way to replace guessed numbers with your own; review the whole process after 3-5 milestones and drop what went unused.
