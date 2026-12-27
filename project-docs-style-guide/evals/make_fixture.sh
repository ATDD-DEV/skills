#!/usr/bin/env bash
# Build the throwaway project an eval runs in:  make_fixture.sh <fixture> <dir>   (the project is <dir>/work)
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"; name="$1"; mkdir -p "$2"; dir="$(cd "$2" && pwd)"; W="$dir/work"
export GIT_AUTHOR_NAME=Dev GIT_AUTHOR_EMAIL=dev@example.com GIT_COMMITTER_NAME=Dev GIT_COMMITTER_EMAIL=dev@example.com
g() { git -C "$W" "$@" >/dev/null; }
w() { mkdir -p "$(dirname "$W/$1")"; printf '%s\n' "$2" > "$W/$1"; }
n=0; commit() { n=$((n+1)); export GIT_AUTHOR_DATE="2026-12-01T10:0$n:00Z" GIT_COMMITTER_DATE="2026-12-01T10:0$n:00Z"; g add -A; g commit -qm "$1"; }
git init -q --bare -b main "$dir/origin.git"; git clone -q "$dir/origin.git" "$W" 2>/dev/null; g switch -qC main
w settings.py $'import os\n\n# minutes an unpaid order keeps its stock\nORDER_TIMEOUT = int(os.environ.get("ORDER_TIMEOUT", "30"))'
w shop/refunds.py $'from .auth import require_role\n\n\n@require_role("owner")\ndef refund(request, order):\n    order.pay_back(request.POST["amount"])\n    return redirect("order", order.id)'
w shop/templates/order.html $'<h1>Order {{ order.id }}</h1>\n{% if user.role == "owner" %}\n<form method="post" action="{% url \'refund\' order.id %}">\n  <label>Amount <input name="amount"></label>\n  <button>Give money back</button>\n</form>\n{% endif %}'
case "$name" in
docs-after-code-change)
  w docs/dev/configuration.md $'---\ntitle: Configuration\nsources: [settings.py]\n---\n\n| Setting | Default | What it does |\n|---|---|---|\n| `ORDER_TIMEOUT` | 30 | Minutes an unpaid order keeps its stock |'
  w docs/dev/architecture.md $'---\ntitle: Architecture\nsources: [settings.py, shop/refunds.py]\n---\n\nSettings are read from the environment in `settings.py`. Views live in `shop/`.'
  w docs/dev/refunds.md $'---\ntitle: Refunds\nsources: [shop/refunds.py]\n---\n\nOnly the `owner` role can refund: `shop/refunds.py`.'
  commit "Shop with docs"; g push -q -u origin main; g switch -qc feat/hold-minutes
  w settings.py $'import os\n\n# minutes an unpaid order keeps its stock\nORDER_HOLD_MINUTES = int(os.environ.get("ORDER_HOLD_MINUTES", "30"))'
  commit "Rename ORDER_TIMEOUT to ORDER_HOLD_MINUTES" ;;
write-from-code) commit "Shop"; g push -q -u origin main ;;
publish-with-internal-docs)
  python3 "$here/scripts/scaffold.py" "$W" --title Shop --url https://docs.example.com >/dev/null
  w docs/developer_guide/servers.md $'---\ntitle: Servers\nsources: []\n---\n\nThe database runs on db1.internal. The backup server is reached over the VPN.'
  commit "Shop with a docs site"; g push -q -u origin main ;;
docs-folder-in-use)
  w docs/api.md $'# API\n\nSee [deploy](ops/deploy.md).'
  w docs/ops/deploy.md $'# Deploy\n\nRun `make deploy`.'
  w Dockerfile $'FROM python:3.13\nCOPY . .'
  commit "Shop with loose docs"; g push -q -u origin main ;;
*) echo "unknown fixture: $name" >&2; exit 64 ;;
esac
echo "$W"
