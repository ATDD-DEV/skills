---
description: Add a style guide to this project, also one from another Git repository or a folder
argument-hint: "[address or folder] [django-style-guide ...]"
disable-model-invocation: true
---
Find the newest release of the style guides. It is the first tag that this prints, without the ones that have a `-` in them, such
as `v1.0.0-rc.1`:

```bash
git ls-remote --tags --refs --sort=-version:refname https://github.com/ATDD-DEV/skills "v*"
```

Clone the repository, with its whole history, into a new temporary folder outside this project, and go to that tag. Write
`refs/tags/` in front of it: a branch can have the same name.

```bash
git clone https://github.com/ATDD-DEV/skills FOLDER
git -C FOLDER checkout --detach refs/tags/TAG
```

If there is no such tag, or one of these commands fails, say so and stop. Never use `main` instead: it can hold work that isn't
released. Say which release you use.

Then follow "Add a guide" in the clone's `SETUP.md`.

Guides the person named, and the address or folder they come from, if any: $ARGUMENTS
