# Adapter: GitLab

Needs the `glab` CLI, signed in (`glab auth status`). Works with GitLab.com and self-managed servers. IDs are the
project's issue numbers: `#42` in text, `42` in branch names. Merge requests have their own numbers, written `!17`.

| Step | Command |
|---|---|
| Search first | `glab issue list --all --search "<words>"` |
| Log | `glab issue create --title "<problem>" --description-file <file> --label <type> --yes` |
| Read | `glab issue view 42 --comments` |
| What is open | `glab issue list --per-page 100` (the default stops at 30), add `--label` or `--milestone "<name>"` |
| Take it | `glab issue update 42 --assignee <username>` |
| Open the request | `glab mr create --target-branch main --title "<type>(<scope>): <what it does>" --description-file <file> --remove-source-branch --yes` (`--draft` to get CI early) |
| Checks | `glab ci status --wait` |
| Merge | `glab mr merge <number>` (it sets auto-merge unless `--auto-merge=false`) |
| Plan a release | `glab milestone create --title "<name>"`, then `glab issue update 42 --milestone "<name>"` |

- **Closing:** `Closes #42` in the merge request description closes the issue when it merges into the default branch.
  A self-managed server can change the pattern. `Refs: #42` in a commit links only.
- A vulnerability or anything sensitive: `glab issue create --confidential`.
- **Project settings** (Settings, Merge requests): merge method "Merge commit".
- **Protecting `main`:** protected branches are available on every tier and the default branch is protected from the
  start. Set "Allowed to push" to no one, so that only a merge request changes it.
