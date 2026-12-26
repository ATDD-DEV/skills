#!/usr/bin/env bash
# Link every skill folder in this repo (any dir containing SKILL.md) into ~/.claude/skills.
# Usage: ./install.sh [--force]    Re-run after adding a skill. Safe: never overwrites a real
# directory unless --force (which moves it to <name>.bak-<timestamp> first).
set -eu
repo="$(cd "$(dirname "$0")" && pwd)"
dest="${CLAUDE_SKILLS_DIR:-$HOME/.claude/skills}"
force=0; [ "${1:-}" = "--force" ] && force=1
mkdir -p "$dest"
for d in "$repo"/*/; do
  [ -f "$d/SKILL.md" ] || continue
  name="$(basename "$d")"; target="$dest/$name"
  if [ -L "$target" ]; then ln -sfn "${d%/}" "$target"; echo "relinked  $name"
  elif [ -e "$target" ]; then
    if [ $force -eq 1 ]; then mv "$target" "$target.bak-$(date +%s)"; ln -s "${d%/}" "$target"; echo "replaced  $name (backup kept)"
    else echo "SKIPPED   $name (real dir exists; use --force to back it up and link)"; fi
  else ln -s "${d%/}" "$target"; echo "linked    $name"; fi
done
