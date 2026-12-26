#!/usr/bin/env bash
# Print the next free task ID for a prefix:  next_id.sh BUG  ->  BUG-62
# Scans every TASKS.md in the working tree (uncommitted lines count) and in every local and remote-tracking branch,
# so two open branches cannot take the same number. Read-only. Run `git fetch --prune` first so remote branches are
# current, and commit the new task line at once: until it is committed, no other branch's scan can see it.
# Usage: next_id.sh PREFIX [repo-path]
set -u
prefix="${1:-}"
[[ "$prefix" =~ ^[A-Z][A-Z0-9]*$ ]] || { echo "usage: next_id.sh PREFIX [repo-path]   (PREFIX like BUG, FEAT, ARCH)" >&2; exit 64; }
cd "${2:-.}" 2>/dev/null || { echo "bad path: ${2:-.}" >&2; exit 1; }
git rev-parse --is-inside-work-tree >/dev/null 2>&1 || { echo "not a git repo" >&2; exit 2; }

# File names and contents come from the repo, so they are untrusted: "--" keeps a name like "-e..." from being read as
# a grep option, and only plain digits reach the arithmetic below, because bash would run a command hidden in $(( )).
pat="\\b${prefix}-[0-9]+\\b"
refs=$(git for-each-ref --format='%(refname)' refs/heads refs/remotes | grep -v '/HEAD$')
{
  git ls-files -z -co --exclude-standard -- '*TASKS.md' | while IFS= read -r -d '' f; do grep -ohE -e "$pat" -- "$f"; done
  # shellcheck disable=SC2086  # ref names hold no spaces; one argument each
  [ -n "$refs" ] && git grep -ohE "$pat" $refs -- '*TASKS.md'
} 2>/dev/null | sed "s/^${prefix}-//" | grep -xE '[0-9]+' | sort -n | tail -1 | { read -r n; echo "${prefix}-$(( 10#${n:-0} + 1 ))"; }
