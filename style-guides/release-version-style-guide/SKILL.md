---
name: release-version-style-guide
description: House style for version numbers, tags and releases in any language or stack - planning one and checking it is ready, which scheme fits the project, how to choose the next number, where the version is written, how to tag, cut a release, ship a patch or hotfix to an old version, use pre-releases, and withdraw a bad one. Use it whenever a release is planned or its scope changes, or a version is chosen, bumped, tagged, released, patched or withdrawn ("what version should this be", "bump the version", "tag it", "cut a release", "is this breaking", "are we ready for 1.0", "what's left for the launch", "can we squeeze X in", "hotfix production", "which version is live", app build numbers), and when setting up versioning for a project, even if the user only says "ship it". Not for writing the changelog text, which is changelog-style-guide.
license: MIT, Copyright (c) 2026 ATDD-DEV
metadata:
  covers-commands: tag
---

# Release and version style

A version number is a promise to whoever depends on the software, and a tag is the only proof of what was shipped. So:
**choose the number from what changed, tag it once, and never change what a published tag means.**

The project's own release document or script wins over this page. Look for one first (`docs/`, `scripts/`, a release
section in `CLAUDE.md` or `AGENTS.md`, the CI configuration) and follow it; say where it differs from this.

## Which scheme

| The project is | Use |
|---|---|
| A library, an API, anything other code depends on | [Semantic Versioning](https://semver.org): `MAJOR.MINOR.PATCH` |
| An app, website or service that people use or operate | The same three numbers, read from their side (next table) |
| Released by the calendar, where age matters more than compatibility | Calendar versions, `2026.12.0` |
| A mobile or desktop app in a store | One of the above, plus a build number that rises with every upload |

Don't switch scheme without a reason users would recognise. If you must, the new numbers have to sort after the old.

**Write down what the promise covers.** Compatibility is meaningless until the project says what must stay compatible:
the HTTP API, the command line, settings, file formats, the database when an older version must still run on it. Put it
in the project's `CLAUDE.md` or `AGENTS.md`:

```markdown
## Versioning
- Scheme: semver, tags `vX.Y.Z`
- Contract: the HTTP API in docs/api.md, environment variables
- Version lives in: <the one file>
- Releases: tagged on main        <!-- or: cut on release/X.Y -->
```

## Which number

Go through what changed since the last tag (the changelog entry, then the diff for anything it missed). The biggest
change decides:

| Since the last release | From 1.0.0 on | Below 1.0.0 |
|---|---|---|
| Someone must act, or something they relied on stops working | MAJOR | MINOR |
| Something new; something deprecated | MINOR | MINOR |
| Only fixes that restore intended behaviour | PATCH | PATCH |
| Nothing a user could notice | no release needed | no release needed |

- **Breaking is about the reader, not the diff size.** A new required setting, a stricter check, a changed default or a
  migration that cannot be undone breaks people without touching the API. A fix that others built on can too.
- **Numbers after a bump go back to zero:** 1.4.2 -> 1.5.0 -> 2.0.0. They are numbers, not decimals: 1.10.0 follows 1.9.0.
- **Deprecate before removing.** Ship at least one MINOR that still works and says what to use instead.
- **1.0.0 is due when people depend on it in production,** not when it feels finished. Staying at 0.x to avoid the
  promise doesn't free anyone who already relies on it.
- **A big release is not a MAJOR one,** and a small breaking change is not a MINOR one. Marketing names are separate.
- **Plan by goal, number at release.** Name milestones by what they achieve. Numbers given in advance get skipped,
  then documents and task lists point at versions that never existed. Skipping one is harmless; say so in the changelog.

State the number **and the change that decided it**: "1.5.0: adds export, nothing breaks". When it could go either way,
show the user the change in question and let them decide.

## Where the version is written

**One place.** Everything else reads it from there, or from the tag at build time. A second copy will be wrong one day.

- The running software reports it (an "about" screen, `--version`, a health endpoint), so "which version is live?" is
  answered by the system and not from memory.
- `main` between releases may carry a development version (`1.5.0-dev`), so a build from it is never mistaken for one.
- Artifacts carry it: `name-v1.5.0.zip`, image tag `1.5.0`. Never deploy something known only as `latest`.
- Spelling differs by ecosystem; the meaning doesn't. A tag `v1.5.0-rc.1` is `1.5.0-rc.1` in SemVer tools and
  `1.5.0rc1` in Python. Flutter writes the build number after a plus: `1.5.0+27`. Check the package tool's own rules.

## Tags

- `vX.Y.Z`, annotated: `git tag -a v1.5.0 -m "1.5.0"`. Keep the `v` or drop it, but do the same every time.
- On a commit that is on the remote and passed CI. Build from the tag, never from a working folder.
- **Never move or delete a tag once it is pushed.** Someone may have built from it, and two different "1.5.0" cannot be
  told apart. A mistake is fixed by the next number. Before pushing, moving it is fine.
  **This holds when the user asks for it:** they may not know the cost. Don't move it yet. Say what breaks, offer the next
  number ready to run, and move the tag only if they still want it after that.
- Other bookmarks (`before-migration`) must not look like versions.

## Releasing

To plan a release, change its scope or say what is left, read `references/planning.md`. To ship what is already merged, start
here; no plan is needed.

Default: **tag on `main`**. Use **release branches** only when an old version must get fixes while `main` moves on:
`references/release-branches.md`.

1. **It is ready:** the checklist in `references/planning.md`, and a complete changelog entry (`changelog-style-guide`
   if installed).
2. **Choose the number** as above; get the user's yes.
3. **Prepare it in a request:** the version in its one place, and `Unreleased` renamed in the changelog. Merge it.
4. **Check,** on an up-to-date `main`:
   `bash <skill-dir>/scripts/release_check.sh 1.5.0 --in <version file>` (read-only: number, tags, tree, changelog).
   Then the project's tests. If `bash` is missing or fails to start: "Checking without Bash" below.
5. **Tag** the merged commit and push only the tag: `git push origin v1.5.0`. Hooks that protect `main` allow this.
6. **Build from the tag, deploy, and ask the running system for its version.** Not done until it answers `1.5.0`.
7. **Release notes** go where the users look.

**Before a deploy that changes data:** a fresh backup, and a way back that someone has tried.

### Checking without Bash

On Windows, `bash` in PowerShell is often the one of WSL. Git Bash is usually there too; call it by its path:
`& "C:\Program Files\Git\bin\bash.exe" <skill-dir>/scripts/release_check.sh 1.5.0 --in <version file>`

No Bash at all: these show what the script looks at, in any shell. Stop at the first one that is not as it should be.

```bash
git fetch origin
git tag --list --sort=-v:refname              # 1.5.0 is not there, and comes right after the newest of its line
git ls-remote --tags origin v1.5.0            # prints nothing: nobody else has used the number
git status --short                            # prints nothing
git branch -r --contains HEAD                 # prints a branch, unless this is a release branch before its first push
```

Then read the files: the version file has exactly `1.5.0`, the changelog has an entry for it with at least one change, nothing
is left under `Unreleased`, and an entry with breaking changes has the number that "Which number" asks for. Say that you
checked it by hand.

## Fixing something already released

First see what `main` holds that is not released: `git log --oneline <tag>..origin/main`. Don't judge it from the order of a
plain `git log`, which can list unreleased work below the tag.

- **A bug in production, and `main` has only fixes on it:** fix it on `main`, release the next PATCH.
- **`main` already holds unfinished or new work:** patch from the tag, `references/release-branches.md`.
- **A bad release:** roll back first, then fix forward with the next number. Mark the bad one as withdrawn in the
  changelog and on the release page or registry, saying why and which version to use. Don't reuse its number.
- **A breaking change slipped into a MINOR or PATCH:** release a fix that restores the old behaviour, then bring the
  change back in a MAJOR.

## Pre-releases

`1.5.0-beta.1`, then `-rc.1`, sorts before `1.5.0`. Use one when real people will test it and you will act on what they
say. An `rc` that survives becomes the release unchanged; if it needs a fix, that is `rc.2`. Not for daily builds.

## Before you finish

Check the result. Fix what fails, then check again.

1. `release_check.sh` passes for the number you propose, or you did "Checking without Bash".
2. Did you name the change that decided the number?
3. Is the version in its one place, and does nothing still show the old one?
4. After the deploy: does the running system answer with the new version?

Use the word for how far it is: "prepared", "tagged" or "live". Only the last one is a release that people have.

## Rails for agents

- **Never tag, push a tag, publish or deploy on your own initiative.** Do everything that stays on this machine
  (branch, cherry-pick, version, changelog, tests), then stop and show the number, its reason and the exact commands to
  tag and push. "Get the fix out" or "ship it" asks for that preparation; since a pushed tag cannot be taken back, the
  push needs its own yes.
- **Publishing is often permanent.** Many registries never accept the same number twice, even after deletion. Say so
  before the command that does it, and use the tool's dry run when it has one.
- Never change a test, a check or the changelog to make a release pass. Report what blocks it.
- Don't bump versions in unrelated work: two branches that both bump will conflict.
