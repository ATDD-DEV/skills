#!/usr/bin/env bash
# Build the throwaway project an eval runs in:  make_fixture.sh <fixture> <dir>   (the project is <dir>/work)
set -euo pipefail
name="$1"; mkdir -p "$2"; dir="$(cd "$2" && pwd)"; W="$dir/work"; ff="${FFMPEG:-ffmpeg}"
export GIT_AUTHOR_NAME=Dev GIT_AUTHOR_EMAIL=dev@example.com GIT_COMMITTER_NAME=Dev GIT_COMMITTER_EMAIL=dev@example.com
w() { mkdir -p "$(dirname "$W/$1")"; printf '%s\n' "$2" > "$W/$1"; }
mkdir -p "$W"; git init -q -b main "$W"
w lib/refund_page.dart $'Widget refundButton(User user, Order order) => user.role == Role.owner\n    ? FilledButton(onPressed: () => api.refund(order.id), child: const Text("Give money back"))\n    : const SizedBox.shrink();'
w lib/api.dart $'/// Refunds the order. The server mails the customer.\nFuture<void> refund(int id) => post("/orders/$id/refund");'
w .gitignore $'.env'
w .env $'API_URL=https://api.shop.example.com\nSTAGE=production'
case "$name" in
app-only) ;;
tap-out-of-step)
  V="$W/videos/refund"; mkdir -p "$V/recordings" "$V/voice" "$W/videos/node_modules/gsap/dist"
  echo "window.gsap = window.gsap || {};" > "$W/videos/node_modules/gsap/dist/gsap.min.js"
  w videos/.gitignore $'node_modules/\n.env\n*/recordings/\n*/voice/\n*/page/\n*/out/'
  w videos/refund/scenes.py $'from film import app, phone, scene\n\napp("owner", "com.example.shop.demo", ready="Orders")\n\n\n@scene("first", opens="owner")\ndef order():\n    phone.tap("Orders")\n    phone.wait("Order 1042")\n\n\n@scene("first")\ndef confirm():\n    phone.tap("Give money back")\n    phone.wait("Refunded")'
  w videos/refund/plan.json $'{\n  "name": "refund",\n  "voice": "files",\n  "scenes": [\n    {"id": "order", "say": "Open the order.", "title": "Refund an order", "step": "The order"},\n    {"id": "confirm", "say": "Check the amount first, it cannot be changed later. Then tap Give money back.", "title": "Refund an order", "step": "Confirm"}\n  ]\n}'
  # The phone: a page that moves a little, black from 9 s to 12 s, then a green page.
  "$ff" -v error -y -f lavfi -i "color=c=0x334488:s=270x600:r=30:d=16" -f lavfi -i "color=c=white:s=40x40:r=30:d=16" -filter_complex \
    "[0][1]overlay=x='mod(t*30,230)':y=80,drawbox=c=black:t=fill:enable='between(t,9,12)',drawbox=c=green:t=fill:h=300:enable='gt(t,12)'" -pix_fmt yuv420p "$V/recordings/part_first.mp4"
  printf '%s\n' '{"file": "part_first.mp4", "screen": [270, 600], "start": 0.5, "end": 5, "events": [{"t": 2, "kind": "tap", "label": "Orders", "x": 130, "y": 200}]}' > "$V/recordings/order.json"
  printf '%s\n' '{"file": "part_first.mp4", "screen": [270, 600], "start": 5, "end": 15.5, "events": [{"t": 7.5, "kind": "tap", "label": "Give money back", "x": 135, "y": 500}]}' > "$V/recordings/confirm.json"
  "$ff" -v error -y -f lavfi -i "sine=f=200:d=1.4" "$V/voice/order.wav"
  "$ff" -v error -y -f lavfi -i "sine=f=200:d=6" -af "volume=0:enable='between(t,3.7,4.2)'" "$V/voice/confirm.wav" ;;
*) echo "unknown fixture: $name" >&2; exit 64 ;;
esac
git -C "$W" add -A; git -C "$W" commit -qm "Shop"
echo "$W"
