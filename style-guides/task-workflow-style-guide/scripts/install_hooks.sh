#!/usr/bin/env bash
# Install the two hooks that keep local main a copy of the remote's main: reference-transaction (nothing local lands on
# main) and pre-push (nothing is pushed to it). main, master and the remote's default branch are covered.
# ALLOW_MAIN=1 lets one command through (for a release script that must commit there; then move the commit off main).
# Usage: install_hooks.sh [repo-path] [--force] [--shared]
# Installs into the repo's own hooks directory (core.hooksPath is respected), once per clone: hooks are not versioned.
# Re-running updates hooks it installed before, and removes the pre-commit and pre-merge-commit hooks that older
# versions installed. A different existing hook is left alone unless --force, which keeps a .bak copy. Exit 1 when a
# hook was skipped.
# core.hooksPath can name one folder for many repositories, and a hook there works in all of them. Then nothing is
# installed (exit 4) unless --shared says that the person agreed to that.
set -eu
src="$(cd "$(dirname "${BASH_SOURCE[0]}")/../assets/hooks" && pwd)"
repo="."; force=0; shared=0
for a in "$@"; do case "$a" in --force) force=1 ;; --shared) shared=1 ;; *) repo="$a" ;; esac; done
cd "$repo"
git rev-parse --is-inside-work-tree >/dev/null 2>&1 || { echo "not a git repo" >&2; exit 2; }
v="$(git version | grep -oE '[0-9]+\.[0-9]+' | head -1)"
if [ "${v%%.*}" -lt 2 ] || { [ "${v%%.*}" -eq 2 ] && [ "${v#*.}" -lt 28 ]; }; then
  echo "git $v is too old: the reference-transaction hook needs git 2.28 or later" >&2; exit 3
fi
dir="$(git rev-parse --git-path hooks)"

real() {   # the full path of a folder that may not exist yet
  local p="$1" rest=""
  while [ ! -d "$p" ]; do rest="/$(basename "$p")$rest"; p="$(dirname "$p")"; done
  echo "$(cd "$p" && pwd -P)$rest"
}
is_shared() {   # may other repositories use this hooks folder too?
  local set scope path
  set="$(git config --show-scope --type=path --get core.hooksPath)" || return 1   # not set: the repo's own .git/hooks
  IFS=$'\t' read -r scope path <<<"$set"
  case "$scope" in local|worktree) ;; *)
    case "$path" in /*|\\*|[A-Za-z]:*) return 0 ;; esac ;;   # one full path for all repositories, even if it is in this one
  esac
  case "$(real "$dir")/" in
    "$(real "$(git rev-parse --git-common-dir)")"/*|"$(real "$(git rev-parse --show-toplevel)")"/*) return 1 ;;
  esac
}
if [ "$shared" -eq 0 ] && is_shared; then
  own="$(real "$(git rev-parse --git-common-dir)")/hooks"
  if command -v cygpath >/dev/null; then own="$(cygpath -m "$own")"; fi
  cat >&2 <<EOT
Nothing installed. Git takes its hooks from $dir (core.hooksPath), and other repositories may use that folder too:
the hooks would refuse commits on main in all of them. Ask the person which one they want:
  only this repository, which then no longer runs the hooks in that folder: run this again after
    git config core.hooksPath "$own"
  every repository that uses the folder: run this again with --shared
EOT
  exit 4
fi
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
