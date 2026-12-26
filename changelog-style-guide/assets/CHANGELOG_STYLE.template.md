# Changelog style

Project rules for `CHANGELOG.md`. Where this file is silent, `changelog-style-guide` applies.

## Readers

In order of priority:

1. **<who>:** they need to know about <what>.
2. **<who>:** they need to know about <what>.

## Sections

<Keep one of the two.>

- By kind: Breaking changes, Added, Changed, Deprecated, Fixed, Security, Upgrading.
- By area, *Breaking changes* first and *Upgrading* last:

| The diff touches | Goes under |
|---|---|
| `<path>` | <section> |

## This project

- Heading: `## vX.Y.Z - YYYY-MM-DD` <or without a date, if releases are cut on release branches>
- Task ID at the end of a bullet: `(#42)`
- Never include: <customer names, tenant IDs...>. Placeholders: `<tenant id>`
