# ATDD-DEV skills

## Changing `main`

- **`main` changes only through a pull request,** however small the change is: every `/atdd-skills` command follows what is on
  `main`, so a mistake there reaches everyone at once. Make a branch from `origin/main`, push that, and open a pull request.
- Merge a pull request only when the user says so.
- The GitHub ruleset in `.github/rulesets/main.json` refuses everything else. Never switch it off or go around it.

## Versioning

- Scheme: semver, tags `vX.Y.Z`. Between releases, `main` has the next version with `-dev`.
- Version lives in: `plugin/.claude-plugin/plugin.json`
- Releases: tagged on `main`
- Contract, what must keep working for people who don't update their plugin:
  - the names of the commands and of the guides
  - the headings in `SETUP.md` that the commands name. An installed command reads the newest `SETUP.md`, so a renamed heading
    breaks it at once.
  - the `commit:` line in `.copied-from`, and the `Style guides` line in a project's `CLAUDE.md`
- **A change in `plugin/` reaches people only when the version goes up.** Changes to the guides and `SETUP.md` reach them at once.

## Changelog

- `CHANGELOG.md`, by kind of change. Add to `Unreleased` in the same pull request as the change.
- Readers, most important first: people who run the commands in a project, teammates who clone that project, people who write
  guides here.
- A change inside a guide is an entry when Claude will work differently because of it.
