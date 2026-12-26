#!/usr/bin/env bash
# Install the two hooks that keep local main a copy of the remote's main: reference-transaction (nothing local lands on
# main) and pre-push (nothing is pushed to it). main, master and the remote's default branch are covered.
# ALLOW_MAIN=1 lets one command through (for a release script that must commit there; then move the commit off main).
# Usage: install_hooks.sh [repo-path] [--force]
# Installs into the repo's own hooks directory (core.hooksPath is respected), once per clone: hooks are not versioned.
# Re-running updates hooks it installed before, and removes the pre-commit and pre-merge-commit hooks that older
# versions installed. A different existing hook is left alone unless --force, which keeps a .bak copy. Exit 1 when a
# hook was skipped.
set -eu
src="$(cd "$(dirname "${BASH_SOURCE[0]}")/../assets/hooks" && pwd)"
repo="."; force=0
for a in "$@"; do case "$a" in --force) force=1 ;; *) repo="$a" ;; esac; done
cd "$repo"
git rev-parse --is-inside-work-tree >/dev/null 2>&1 || { echo "not a git repo" >&2; exit 2; }
v="$(git version | grep -oE '[0-9]+\.[0-9]+' | head -1)"
if [ "${v%%.*}" -lt 2 ] || { [ "${v%%.*}" -eq 2 ] && [ "${v#*.}" -lt 28 ]; }; then
  echo "git $v is too old: the reference-transaction hook needs git 2.28 or later" >&2; exit 3
fi
dir="$(git rev-parse --git-path hooks)"
mkdir -p "$dir"
skipped=0
for h in reference-transaction pre-push; do
  t="$dir/$h"
  if [ -e "$t" ] && ! grep -q 'dz-protect-main' "$t"; then
    if [ "$force" -eq 1 ]; then cp "$t" "$t.bak-$(date +%s)"
    else echo "SKIPPED   $h: $t exists and is not ours (call ours from it, or --force to replace it, keeping a .bak)"; skipped=1; continue; fi
  fi
  cp "$src/$h" "$t" && chmod +x "$t" && echo "installed $t"
done
if [ "$skipped" -eq 0 ]; then
  for h in pre-commit pre-merge-commit; do
    if grep -qs 'dz-protect-main' "$dir/$h"; then
      rm "${dir:?}/${h:?}"; echo "removed   $dir/$h (replaced by reference-transaction)"
    fi
  done
fi
exit "$skipped"
