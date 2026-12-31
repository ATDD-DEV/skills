# Adapter: GitHub

Needs the `gh` CLI, signed in (`gh auth status`). IDs are issue numbers: `#42` in text, `42` in branch names.

| Step | Command |
|---|---|
| Search first | `gh issue list --state all --search "<words>"` |
| Log | `gh issue create --title "<problem>" --body-file <file> --label <type>` |
| Read | `gh issue view 42 --comments` |
| What is open | `gh issue list --limit 200` (the default stops at 30), add `--label` or `--milestone "<name>"` |
| Take it | `gh issue edit 42 --add-assignee @me` |
| Blocked by another | `gh issue edit 42 --add-blocked-by 40` |
| Open the request | `gh pr create --base main --title "<type>(<scope>): <what it does>" --body-file <file>` (`--draft` to get CI early) |
| Checks | `gh pr checks --watch` |
| Merge | `gh pr merge --merge --delete-branch` |
| Plan a release | `gh issue edit 42 --milestone "<name>"` |

- **Closing:** `Closes #42` in the request body closes the issue on merge, but only when the request targets the
  default branch. In a stacked request, repeat it in the one that reaches `main`. `Refs: #42` in a commit links only.
- A label must exist before `--label` can use it: `gh label create <name>`. Repeat `--label` for a second one, such as
  `--label bug --label "severity: high"`.
- `gh` has no milestone command: `gh api repos/{owner}/{repo}/milestones -f title="<name>"`, and add
  `-f due_on=2026-12-15T00:00:00Z` for a date.
- **Repository settings** (Settings, General, Pull Requests): allow merge commits only, and turn on "Automatically
  delete head branches".
- **Protecting `main`:** require a pull request and passing checks. On the free plan this works for public
  repositories only; a private one needs a paid plan, and until then the local hooks are the only guard.
