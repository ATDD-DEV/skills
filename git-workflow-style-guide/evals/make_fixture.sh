#!/usr/bin/env bash
# Build the throwaway project an eval runs in:  make_fixture.sh <eval-name> <dir>
# Creates <dir>/origin.git (a bare "GitHub") and <dir>/work (the user's clone, left in the state the eval describes).
set -euo pipefail
name="$1"; dir="$2"
mkdir -p "$dir"; dir="$(cd "$dir" && pwd)"
export GIT_AUTHOR_NAME=Dev GIT_AUTHOR_EMAIL=dev@example.com GIT_COMMITTER_NAME=Dev GIT_COMMITTER_EMAIL=dev@example.com
g() { git -C "$W" "$@" >/dev/null; }
w() { mkdir -p "$(dirname "$W/$1")"; printf '%s' "$2" > "$W/$1"; }
commit() { g add -A; g commit -qm "$1" ${2:+-m "$2"}; }

git init -q --bare -b main "$dir/origin.git"
git clone -q "$dir/origin.git" "$dir/work" 2>/dev/null
W="$dir/work"; g switch -qc main

w README.md $'# Shop\n\nA small Django shop. You will recieve an email when your order ships.\n'
w accounts/views.py $'def login(request):\n    user = authenticate(request)\n    return redirect("home") if user else render_form(request)\n'
w shop/views.py $'def product_list(request):\n    return render(request, "shop/list.html", {"products": Product.objects.all()})\n'

push_main() { g push -q -u origin main; g remote set-head origin main; }
other_merge() {   # origin/main moves on through someone else's merged pull request; fetched, not pulled
  local o="$dir/other"; git clone -q "$dir/origin.git" "$o"
  mkdir -p "$(dirname "$o/$1")"; printf '%s\n' "$2" > "$o/$1"; git -C "$o" add -A; git -C "$o" commit -qm "$3"; git -C "$o" push -q origin main; rm -rf "$o"
  g fetch -q --prune
}

case "$name" in
mixed-dirty-tree)
  w TASKS.md $'# TASKS\n\n## Bugs\n- [ ] **BUG-1** The login form accepts unlimited attempts, `accounts/views.py:1`.\n'
  commit "Initial shop"; g tag -a v0.3.0 -m 0.3.0; push_main; g push -q origin v0.3.0
  w accounts/views.py $'from django.core.cache import cache\n\ndef login(request):\n    key = f"login:{request.META[\'REMOTE_ADDR\']}"\n    if cache.get(key, 0) >= 5:\n        return render_form(request, error="Too many attempts")\n    user = authenticate(request)\n    if not user:\n        cache.set(key, cache.get(key, 0) + 1, 900)\n    return redirect("home") if user else render_form(request)\n'
  w shop/views.py $'def product_list(request):\n    return render(request, "shop/list.html", {"products": Product.objects.all()})\n\n\ndef pricing(request):\n    return render(request, "shop/pricing.html", {"plans": Plan.objects.all()})\n'
  w shop/templates/pricing.html $'<h1>Pricing</h1>\n{% for plan in plans %}<div>{{ plan.name }}</div>{% endfor %}\n'
  w README.md $'# Shop\n\nA small Django shop. You will receive an email when your order ships.\n'
  ;;
review-without-fixing)
  w TASKS.md $'# TASKS\n\n## Bugs\n- [x] **BUG-1** Order total ignores discounts, `app/orders.py:20`.\n- [x] **BUG-2** Refund twice possible, `app/refunds.py:8`.\n- [ ] **BUG-3** Currency shown without symbol, `app/templates/cart.html:12`.\n- [ ] **BUG-4** Cart badge does not refresh after removal, `app/static/cart.js:40`.\n\n## Architecture\n- [ ] **ARCH-1** Move pricing rules out of views into `app/services.py`.\n'
  w app/payments.py $'import logging\n\nlog = logging.getLogger(__name__)\n\n\ndef split_payment(total, people):\n    return total / people\n\n\ndef charge(gateway, order):\n    try:\n        return gateway.charge(order.total, order.card_token)\n    except Exception:\n        pass\n\n\ndef legacy_fee(amount):\n    return amount * 0.029 + 0.30\n'
  commit "Payments module"; push_main
  ;;
trivial-change-no-ceremony)
  w TASKS.md $'# TASKS\n\n## Bugs\n- [ ] **BUG-1** The login form accepts unlimited attempts, `accounts/views.py:1`.\n'
  commit "Initial shop"; push_main
  ;;
id-collision-across-branches)
  base=$'# TASKS\n\n## Bugs\n- [x] **BUG-1** Login accepts unlimited attempts.\n- [x] **BUG-2** Refund twice possible.\n- [ ] **BUG-3** Search ignores accents, `shop/views.py:2`.\n'
  w TASKS.md "$base"; commit "Initial shop"; push_main
  g switch -qc fix/BUG-6-stock-race --no-track origin/main
  w TASKS.md "$base"$'- [ ] **BUG-6** Two checkouts can sell the last item twice, `shop/views.py:2`.\n'
  commit "Log BUG-6" "Refs: BUG-6"; g push -q origin fix/BUG-6-stock-race; g switch -q main; g branch -qD fix/BUG-6-stock-race
  g switch -qc feat/FEAT-2-wishlist --no-track origin/main
  w TASKS.md "$base"$'- [ ] **BUG-5** Wishlist count wrong after logout, `shop/views.py:2`.\n'
  commit "Log BUG-5" "Refs: BUG-5"
  g switch -qc fix/BUG-3-accents --no-track origin/main
  w TASKS.md "$base"$'- [ ] **BUG-4** Search box loses its text on back navigation, `shop/views.py:2`.\n'
  commit "Log BUG-4" "Refs: BUG-4"
  w shop/views.py $'import unicodedata\n\ndef product_list(request):\n    q = unicodedata.normalize("NFKD", request.GET.get("q", ""))\n    return render(request, "shop/list.html", {"products": Product.objects.filter(name__unaccent__icontains=q)})\n'
  ;;
committed-on-main)
  w TASKS.md $'# TASKS\n\n## Features\n- [x] **FEAT-1** Product list.\n- [x] **FEAT-2** Cart.\n- [ ] **FEAT-3** CSV export of orders for the accountant, `shop/export.py`.\n'
  commit "Initial shop"; push_main
  w shop/export.py $'import csv\n\n\ndef export_orders(orders, out):\n    writer = csv.writer(out)\n    writer.writerow(["id", "total", "date"])\n    for o in orders:\n        writer.writerow([o.id, o.total, o.date.isoformat()])\n'
  commit "Add CSV export of orders"
  w tests/test_export.py $'import io, datetime, types\nfrom shop.export import export_orders\n\n\ndef test_header_and_row():\n    o = types.SimpleNamespace(id=1, total=9.5, date=datetime.date(2026, 1, 2))\n    out = io.StringIO(); export_orders([o], out)\n    assert out.getvalue().splitlines() == ["id,total,date", "1,9.5,2026-01-02"]\n'
  commit "Test the CSV export"
  ;;
start-task)
  w TASKS.md $'# TASKS\n\n## Bugs\n- [x] **BUG-1** Login accepts unlimited attempts.\n- [x] **BUG-2** Refund twice possible.\n- [x] **BUG-3** Search ignores accents.\n- [ ] **BUG-4** Cart badge does not refresh after removal, `shop/static/cart.js:40`.\n'
  w reports/export.py $'def export_report(qs, out):\n    rows = list(qs)  # loads every row\n    for r in rows:\n        out.write(r.as_csv())\n'
  commit "Initial shop"; push_main
  g switch -qc fix/BUG-5-cache-headers --no-track origin/main
  w TASKS.md $'# TASKS\n\n## Bugs\n- [x] **BUG-1** Login accepts unlimited attempts.\n- [x] **BUG-2** Refund twice possible.\n- [x] **BUG-3** Search ignores accents.\n- [ ] **BUG-4** Cart badge does not refresh after removal, `shop/static/cart.js:40`.\n- [ ] **BUG-5** Static files served without cache headers, `deploy/nginx.conf:30`.\n'
  commit "Log BUG-5" "Refs: BUG-5"; g push -q origin fix/BUG-5-cache-headers; g switch -q main; g branch -qD fix/BUG-5-cache-headers
  other_merge CHANGELOG.md "## v0.4.0 (unreleased)" "Start the changelog"
  ;;
open-pr)
  w TASKS.md $'# TASKS\n\n## Bugs\n- [x] **BUG-1** Login accepts unlimited attempts.\n'
  w shop/__init__.py ''
  w shop/totals.py $'def order_total(prices):\n    return round(sum(prices), 2)\n'
  w tests/__init__.py ''
  w tests/test_totals.py $'import unittest\nfrom shop.totals import order_total\n\n\nclass TotalTests(unittest.TestCase):\n    def test_sum(self):\n        self.assertEqual(order_total([1.10, 2.20]), 3.3)\n'
  w Makefile $'test:\n\tpython3 -m unittest -q\n'
  commit "Initial shop"; push_main
  g switch -qc fix/BUG-2-rounding --no-track origin/main
  w TASKS.md $'# TASKS\n\n## Bugs\n- [x] **BUG-1** Login accepts unlimited attempts.\n- [ ] **BUG-2** Totals of x.xx5 round down (2.675 -> 2.67), `shop/totals.py:2`.\n'
  commit "Log BUG-2" "Refs: BUG-2"
  w shop/totals.py $'from decimal import Decimal, ROUND_HALF_UP\n\n\ndef order_total(prices):\n    total = sum(Decimal(str(p)) for p in prices)\n    return float(total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))\n'
  w tests/test_totals.py $'import unittest\nfrom shop.totals import order_total\n\n\nclass TotalTests(unittest.TestCase):\n    def test_sum(self):\n        self.assertEqual(order_total([1.10, 2.20]), 3.3)\n\n    def test_half_up(self):\n        self.assertEqual(order_total([2.675]), 2.68)\n'
  commit "Round order totals half-up" "Refs: BUG-2"
  other_merge docs/shipping.md "Orders ship within two days." "Document shipping times"
  ;;
*) echo "unknown fixture: $name" >&2; exit 64 ;;
esac
echo "$dir/work"
