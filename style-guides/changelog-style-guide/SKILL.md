---
name: changelog-style-guide
description: House style for changelogs and release notes in any language or stack - what earns an entry, who it is written for, how one bullet is built, where breaking changes and upgrade steps go, and what must never appear. Use it whenever a CHANGELOG or release notes are written, updated, reviewed or shortened, when work that users, integrators or operators will notice is finished ("add this to the changelog", "write the release notes", "what changed since v1.2", "what do I tell the client", app store "what's new" text), when a release is being prepared, and when setting up a changelog for a project, even if the user does not mention a style. Not for choosing the version number or tagging, which is release-version-style-guide.
license: MIT, Copyright (c) 2026 ATDD-DEV
metadata:
  covers-files: "CHANGELOG*, */CHANGELOG*"
---

# Changelog style

A changelog answers one question for someone who did not write the code: **"what changes for me, and what must I do?"**
Commits answer a different one (why the code changed), so a changelog is written, not exported from `git log`.

If the project has its own rules (`CHANGELOG_STYLE.md`, or a changelog section in its `CLAUDE.md` or `AGENTS.md`),
they win. Read them first, and follow the shape of the newest entries where they are silent.

## Know the readers

Name them, in order of priority, before writing: people calling an API, people deploying it, people clicking in it.
Each bullet is for one of them. If nobody on the list would notice a change, it is not an entry.

A new project: copy `assets/CHANGELOG_STYLE.template.md` into it and fill in the readers and sections with the user.

## Shape

```markdown
# Changelog

## Unreleased

### Breaking changes
### Added
### Changed
### Deprecated
### Fixed
### Security
### Upgrading

## v1.4.0 - 2026-12-26
```

- **Newest first.** Leave out empty sections. One heading per release, spelled like its tag.
- **`Unreleased` becomes the version** when the release is prepared. If the project already knows the next number, it
  may use that instead.
- **Date:** in the heading when releases are tagged on `main`. When they are cut on release branches, leave it out: the
  tag has the date, and editing the heading on two branches makes them conflict.
- **Sections by area instead** (API, Configuration, Migrations, Operations...) suit a service whose readers each need
  one part. Pick one way per project. *Breaking changes* stays first and *Upgrading* last in both.

## A bullet

**What the reader can now do, or sees differently. Then what they must do, if anything. Then the task ID.**

- **One change, about 40 words at most.** The first sentence stands alone, because many readers stop there. Needs more?
  Write it in the docs and link it: long bullets hide each other.
- **Use the reader's names:** the exact path, setting, command or screen label, not the class that changed.
- **For a fix, the symptom:** what went wrong for them, not what was wrong in the code.
- **Say it plainly.** No marketing, no emoji, no "various improvements".
- **Say what is not true yet:** "not yet tested on a real tenant" belongs in the bullet, not in someone's memory.

| Instead of | Write |
|---|---|
| Refactor `ExportService` to use a generator | Exporting a large report no longer times out (#42). |
| Improved validation | `POST /orders` refuses an empty `items` list with `422`. Before, it created an empty order (#57). |
| Add `RETRY_MAX` | New setting `RETRY_MAX` (default `3`): how often a failed call is tried again. Optional (#61). |

## Breaking changes

**Every one goes in *Breaking changes*, at the top, whatever area it touches.** One buried in *API* or *Changed* is found
in production. Each says what breaks, who is affected, and what to do:

> `POST /sign` now requires `target`. Clients that leave it out get `422`. Send `{"kind": "originating"}` to keep the
> old behaviour (#73).

Breaking is judged from the reader's side: a removed or renamed setting, a new required one, a stricter check, a
changed default or a one-way migration all count, even when no API changed.

## Upgrading

Numbered steps for whoever installs it, in the order they are done: new required settings, migrations (does it rewrite
data, lock a large table, can it be undone?), restarts, and how to go back. No steps needed: leave the section out.

## Security

Say what is now refused, limited or logged. Do not explain how to exploit what was fixed, and do not announce it before
the fix is available. Give the advisory or CVE number when there is one.

## Writing it

1. **As the work lands, in the same request as the code,** while someone still knows why it matters.
2. **From the diff, not only the messages.** One commit often holds several changes. Look at what the diff touched:
   public interfaces, settings, migrations, permissions, dependencies.
3. **Many branches at once?** They conflict at the top of the file. Use one file per change
   (`changelog.d/<ID>.md`, holding the section name and the bullet) and gather them into the entry at release.
4. **Catching up on a gap:** list what was merged since the last tag (`git log --first-parent --oneline <tag>..`), read
   each diff, and show the user the draft with what you left out and why. If you can't tell whether users would notice
   something, ask; don't guess.
5. **Check it:** "Before you finish", below.

## What to leave out

Refactors, renames, tests, CI, editor settings and docs-only changes that alter nothing for a reader; planned or
half-built work; and changes that were made and undone between two releases.

**Never:** secrets, tokens, private URLs, customer names, email addresses or real tenant IDs, examples included. A
changelog is copied, mailed and indexed; assume strangers read it.

## After the release

An entry is history: don't rewrite it. Correct a factual mistake, or add a missed breaking change, and say so in the
entry. A withdrawn release keeps its entry, marked `[YANKED]` in the heading with the reason.

## Release notes are not the changelog

Release notes are the short version for people who will not read the changelog: a message to a client, a release page, an
app store. Write them from the finished entry, never from commits. Three to five points, most useful first, in the
readers' language and words, then anything they must do and a link to the full entry. Leave out internal IDs. If the
audience reads another language, translate the notes, not the changelog, and have a speaker check them. Stores limit the
length: check the current limit.

## Before you finish

Check the result. Fix what fails, then check again.

1. **Run** `bash <skill-dir>/scripts/changelog_check.sh CHANGELOG.md`. It reads the newest entry (`--all` for every one) and
   reports long bullets, breaking changes outside their section, empty or repeated sections, versions out of order, and text
   that looks like a secret. Fix the text, or say why the finding is fine.
   **Without Bash:** read the newest entry for each of those yourself, and look for secrets in the whole file. Say that you
   checked it by hand. On Windows, `bash` in PowerShell is often the one of WSL, so first try Git Bash by its path:
   `& "C:\Program Files\Git\bin\bash.exe" <skill-dir>/scripts/changelog_check.sh CHANGELOG.md`.
2. **Read each bullet as its reader:** does the first sentence alone say what changes for them?
3. **Compare with the diff:** is every change that a reader would notice there, and nothing that isn't in the diff?

Say what you left out, and why.

## Rails for agents

- **Draft; the user publishes.** Never send, post or publish on your own initiative.
- **Never invent** a task ID, a number or a date to complete a bullet. Leave it out.
- Don't rewrite the entry of a version that is released: "After the release" says what may change.
