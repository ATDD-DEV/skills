#!/usr/bin/env bash
# Install the hooks that keep local main a copy of origin/main. They refuse a commit on main, a merge commit on main
# and a push that updates main (main, master and the remote's default branch are all covered).
# ALLOW_MAIN=1 lets one command through (for a release script that must commit there; then move the commit off main).
# Usage: install_hooks.sh [repo-path] [--force]
# Installs into the repo's own hooks directory (core.hooksPath is respected), once per clone: hooks are not versioned.
# Re-running updates hooks it installed before. A different existing hook is left alone unless --force, which keeps a
# .bak copy. Exit 1 when a hook was skipped.
set -eu
src="$(cd "$(dirname "${BASH_SOURCE[0]}")/../assets/hooks" && pwd)"
repo="."; force=0
for a in "$@"; do case "$a" in --force) force=1 ;; *) repo="$a" ;; esac; done
cd "$repo"
git rev-parse --is-inside-work-tree >/dev/null 2>&1 || { echo "not a git repo" >&2; exit 2; }
dir="$(git rev-parse --git-path hooks)"
mkdir -p "$dir"
skipped=0
for h in pre-commit pre-merge-commit pre-push; do
  t="$dir/$h"
  if [ -e "$t" ] && ! grep -q 'dz-protect-main' "$t"; then
    if [ "$force" -eq 1 ]; then cp "$t" "$t.bak-$(date +%s)"
    else echo "SKIPPED   $h: $t exists and is not ours (call ours from it, or --force to replace it, keeping a .bak)"; skipped=1; continue; fi
  fi
  cp "$src/$h" "$t" && chmod +x "$t" && echo "installed $t"
done
exit "$skipped"
