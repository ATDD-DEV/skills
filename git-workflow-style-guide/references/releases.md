# Releases: plan one, then protect it

Use this only when the user wants to plan a release ahead or asks whether one is ready. A release is a milestone in the
tracker (or its equivalent), so progress is a query, never a second list to maintain.

## Planning

1. **Goal first:** "when this ships, X is true for Y". Two "and"s means two releases. Name it by the goal; the version
   number is decided when you tag, from what actually shipped.
2. **Scope** from existing tasks only. No task, no scope.
3. **Out of scope:** name the tempting extras now, so a later "no" is cheap. Write goal and exclusions in the
   milestone's description.
4. **Mark each task must or could.** Without it, "cut the lowest priority first" has nothing to cut. Leave slack for
   production bugs.
5. **Size check:** ask what they would cut with half the time, and compare the scope with what past releases closed.

**Date or scope, not both.** A launch defined by features moves its date; a time-boxed release cuts scope. Ask which.

Plan in detail only the next one. To **add something midway**, state the trade: what leaves, or how far the date moves.
Get a yes, then move the tasks and note the date and the reason in the milestone. A production bug goes ahead of all
this, as a hotfix (`references/git.md`).

## Is it ready?

```
- [ ] 1. Every task in the milestone is closed (a cut task was moved out, with its reason)
- [ ] 2. On main: tests and CI pass, tree clean, and CI resembles production
- [ ] 3. Data: schema or data changes reviewed; a fresh backup exists and a restore has been tried once
- [ ] 4. Way back: the previous version can be put back, and the running system reports which version it is
- [ ] 5. The goal sentence is true, checked by the user. Tasks closed is not goal met
```

Report each as done or not. Then, with the user's approval only: tag, build from the tag, close the milestone and move
leftovers to the next one.

**Afterwards, two minutes:** planned, delivered, added, dropped, date hit or missed. If scope grew by more than about a
third or dates keep slipping, make the next one smaller.
