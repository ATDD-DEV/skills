#!/usr/bin/env bash
# Build the throwaway project an eval runs in:  make_fixture.sh <eval-name> <dir>   (the project is <dir>/work)
set -euo pipefail
name="$1"; mkdir -p "$2"; dir="$(cd "$2" && pwd)"; W="$dir/work"
export GIT_AUTHOR_NAME=Dev GIT_AUTHOR_EMAIL=dev@example.com GIT_COMMITTER_NAME=Dev GIT_COMMITTER_EMAIL=dev@example.com
g() { git -C "$W" "$@" >/dev/null; }
w() { mkdir -p "$(dirname "$W/$1")"; printf '%s\n' "$2" > "$W/$1"; }
commit() { g add -A; g commit -qm "$1"; }
git init -q --bare -b main "$dir/origin.git"; git clone -q "$dir/origin.git" "$W" 2>/dev/null; g switch -qC main
w CHANGELOG.md $'# Changelog\n\n## v1.4.0 - 2026-11-20\n\n### Added\n\n- Orders can be exported as CSV (#31).'
w settings.py $'PAGE_SIZE = 50'
w api.py $'def create_order(items):\n    return save(items)'
commit "Release 1.4.0"; g tag -a v1.4.0 -m 1.4.0
case "$name" in
since-last-release|client-notes)
  w settings.py $'import os\nPAGE_SIZE = 50\nMAIL_HOST = os.environ["MAIL_HOST"]  # refuses to start without it'
  w api.py $'def create_order(items):\n    if not items:\n        raise ApiError(422, "items is empty")\n    return save(items)'
  commit "Order mails, tidy settings"
  w tests/test_api.py $'def test_empty():\n    ...'; commit "More tests"
  w helpers.py $'def chunks(rows):\n    yield from rows'; commit "Refactor export helpers" ;;
shorten-entry)
  w CHANGELOG.md $'# Changelog\n\n## Unreleased\n\n### API\n\n- We are excited to announce that the export service was refactored to use a streaming generator based approach instead of loading all of the rows into a list, which was a limitation of the original implementation from the first version, and as a consequence of this work the export of a very large report, which earlier could time out after thirty seconds when there were more than about one hundred thousand rows, now completes (#42).\n- **Breaking:** `GET /orders` no longer returns `total_price`; use `total` (#45). Reported by jo@acme.io.\n\n## v1.4.0 - 2026-11-20\n\n### Added\n\n- Orders can be exported as CSV (#31).'
  commit "Changelog" ;;
*) echo "unknown fixture: $name" >&2; exit 64 ;;
esac
g push -q -u origin main --tags
echo "$W"
