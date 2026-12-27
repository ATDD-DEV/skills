#!/usr/bin/env bash
# Build the throwaway project an eval runs in:  make_fixture.sh <eval-name> <dir>   (the project is <dir>/work)
set -euo pipefail
name="$1"; mkdir -p "$2"; dir="$(cd "$2" && pwd)"; W="$dir/work"
export GIT_AUTHOR_NAME=Dev GIT_AUTHOR_EMAIL=dev@example.com GIT_COMMITTER_NAME=Dev GIT_COMMITTER_EMAIL=dev@example.com
g() { git -C "$W" "$@" >/dev/null; }
w() { mkdir -p "$(dirname "$W/$1")"; printf '%s\n' "$2" > "$W/$1"; }
n=0   # one minute between commits: with equal dates, git log lists them in a misleading order
commit() { n=$((n+1)); export GIT_AUTHOR_DATE="2026-12-01T10:0$n:00Z" GIT_COMMITTER_DATE="2026-12-01T10:0$n:00Z"; g add -A; g commit -qm "$1"; }
git init -q --bare -b main "$dir/origin.git"; git clone -q "$dir/origin.git" "$W" 2>/dev/null; g switch -qC main
w VERSION 1.4.0
w app.py $'def total(o):\n    return o.total'
w CHANGELOG.md $'# Changelog\n\n## v1.4.0 - 2026-11-20\n\n### Added\n\n- CSV export (#31).'
commit "Release 1.4.0"; g tag -a v1.4.0 -m 1.4.0
case "$name" in
which-number)
  w CHANGELOG.md $'# Changelog\n\n## Unreleased\n\n### Added\n\n- PDF export (#40).\n\n### Fixed\n\n- Totals are rounded half-up (#41).\n\n### Upgrading\n\n1. Set `MAIL_HOST`: the server does not start without it (#43).\n\n## v1.4.0 - 2026-11-20\n\n### Added\n\n- CSV export (#31).'
  commit "Work since 1.4.0" ;;
hotfix-old-version)
  w wishlist.py $'# half-built'; commit "Start the wishlist"
  w app.py $'def total(o):\n    return round(o.total, 2)'; commit "Round order totals" ;;
scope-change-mid-release)
  w CLAUDE.md $'# Shop\n\n## Workflow\n- Tasks: TASKS.md\n- Code host: github'
  l='- T-a70001 feat: checkout with card payment [launch]
- T-a70002 feat: order confirmation email [launch]'
  w TASKS.md $'# Tasks\n\nOpen tasks only, one line each, most important first.\n\n- T-a70003 fix: two checkouts can sell the last item twice [launch]\n'"$l"$'\n- T-a70004 feat: wishlist'
  commit "Plan the launch tasks"
  w TASKS.md $'# Tasks\n\nOpen tasks only, one line each, most important first.\n\n'"$l"$'\n- T-a70004 feat: wishlist'
  commit "Reserve stock at checkout"
  w RELEASES.md $'# Releases\n\n## launch\nGoal: a visitor can browse, order and pay without help.\nTarget: 2027-01-15\nOut of scope: multi-language support'
  commit "Plan the launch" ;;
moved-tag)
  w CHANGELOG.md $'# Changelog\n\n## v1.4.0 - 2026-11-20\n\n### Added\n\n- CSV export (#31).\n- Forgot to mention: XML export (#32).'
  w xml.py $'def export(): ...'; commit "XML export" ;;
*) echo "unknown fixture: $name" >&2; exit 64 ;;
esac
g push -q -u origin main --tags
echo "$W"
