---
description: Prepare this project for the ATDD-DEV style guides, and choose which ones to install
argument-hint: "[django-style-guide ...]"
disable-model-invocation: true
---
Find the newest release of the style guides. It is the first tag that this prints, without the ones that have a `-` in them, such
as `v1.0.0-rc.1`:

```bash
git ls-remote --tags --refs --sort=-version:refname https://github.com/ATDD-DEV/skills "v*"
```

Clone that tag, with its whole history, into a new temporary folder outside this project:
`git clone --branch TAG https://github.com/ATDD-DEV/skills FOLDER`. If there is no such tag, or one of the two commands fails,
say so and stop. Never use `main` instead: it can hold work that isn't released. Say which release you use.

Then follow "Set up a project" in the clone's `SETUP.md`.

Guides the person named, if any: $ARGUMENTS
