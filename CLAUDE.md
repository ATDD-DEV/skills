# ATDD-DEV skills

## Changing `main`

- **`main` changes only through a pull request,** however small the change is: the next release is made from it. Make a branch
  from `origin/main`, push that, and open a pull request.
- Merge a pull request only when the user says so. GitHub refuses it until the tests have passed on Linux and Windows. macOS isn't
  required yet, because GitHub doesn't always have a machine for it: if it failed, look why before you ask to merge.
- The GitHub ruleset in `.github/rulesets/main.json` refuses everything else. Never switch it off or go around it.

## Guides

- A guide follows `template/SKILL.md`, and `tests/test_guides.py` checks it. To write one: `README.md`, "Write a style guide".
- To change what every guide must have, change the template, the test and all the guides in one pull request.

## Versioning

- Scheme: semver, tags `vX.Y.Z`. Between releases, `main` has the next version with `-dev`.
- Version lives in: `plugin/.claude-plugin/plugin.json`
- Releases: tagged on `main`
- Contract, what must keep working for people who don't update their plugin:
  - the names of the commands and of the guides
  - the headings in `SETUP.md` that the commands name. An installed command reads the `SETUP.md` of the newest release, so a
    renamed heading breaks it.
  - the `commit:`, `source:`, `folder:`, `ref:` and `files:` lines in `.copied-from`, and the `Style guides` line in a project's `CLAUDE.md`
  - the heading "Before you finish", `covers-files` and `covers-commands` in a guide: an installed `/atdd-skills:review` looks for them
- **People get a change with a release, not with a merge.** The commands copy the guides from the newest `v*` tag that has no `-`,
  and the marketplace takes the commands from the tag in its `ref`.
- **The pull request of a release** sets the version, renames `Unreleased` in the changelog, and sets `ref` in
  `.claude-plugin/marketplace.json`. Push the tag right after it is merged: until then, nobody can install the plugin. The next
  pull request that changes something sets the next version with `-dev`, and leaves `ref` alone.
- A pushed `v*` tag is never moved or deleted: `.github/rulesets/release-tags.json`.
- No branch is named like a release, such as `v0.2.0`: installing the plugin would take the branch instead of the tag.
  `.github/rulesets/version-branches.json` refuses it.

## Changelog

- `CHANGELOG.md`, by kind of change. Add to `Unreleased` in the same pull request as the change.
- Readers, most important first: people who run the commands in a project, teammates who clone that project, people who write
  guides here.
- A change inside a guide is an entry when Claude will work differently because of it.
