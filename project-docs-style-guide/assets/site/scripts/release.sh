#!/usr/bin/env bash
# Build the docs, then package or upload them. Works on the docs folder it lives in.
#
#   scripts/release.sh --public                         user guide only -> zip
#   scripts/release.sh --internal                       user guide + developer docs -> zip
#   scripts/release.sh --public --rsync user@host:/home/user/docs.example.com [--dry-run]
#                                                       build, then upload over SSH
#
# There is no default: say who will read it. An internal upload needs a password: deploy/htaccess-internal on
# Apache or LiteSpeed, or --host-protected when it is set on the server (nginx, cPanel Directory Privacy); the
# server's own .htaccess is then left alone. Either way the live address must ask for the password before any
# developer page is sent. The address comes from docusaurus.config.ts; --check-url gives another one.
#
# The upload makes the remote folder an exact copy of the build, so it DELETES everything else in it. It
# therefore refuses a folder that is neither empty nor an earlier upload (recognised by docs-release.txt).
# --dry-run lists what would be sent and deleted, and changes nothing on the host.
set -euo pipefail

die() { echo "error: $*" >&2; exit 1; }

site="$(cd "$(dirname "$0")/.." && pwd)"
cd "$site"

kind=""; target=""; dry=0; host_protected=0; check_url=""
while [ $# -gt 0 ]; do
  case "$1" in
    --public|--internal)
      [ -z "$kind" ] || [ "$kind" = "${1#--}" ] || die "choose one of --public and --internal"
      kind="${1#--}" ;;
    --rsync) target="${2:-}"; [ -n "$target" ] || die "--rsync needs user@host:/path"; shift ;;
    --dry-run) dry=1 ;;
    --host-protected) host_protected=1 ;;
    --check-url) check_url="${2:-}"; [ -n "$check_url" ] || die "--check-url needs https://address/"; shift ;;
    -h|--help) sed -n '2,18p' "$0"; exit 0 ;;
    *) die "unknown option: $1" ;;
  esac
  shift
done
[ -n "$kind" ] || die "say who will read it: --public (user guide only) or --internal (developer docs too)"
[ $dry -eq 0 ] || [ -n "$target" ] || die "--dry-run goes with --rsync"

if [ "$kind" = internal ] && [ ! -f deploy/htaccess-internal ] && [ $host_protected -eq 0 ]; then
  [ -z "$target" ] || die "the developer docs would be readable by anyone. Create deploy/htaccess-internal (see
       htaccess-internal.example), or add --host-protected if the password is set on the server itself"
  echo "WARNING: this zip holds the developer docs and no password rule. Don't extract it on a public host." >&2
fi

if [ "$kind" = internal ] && [ -n "$target" ]; then
  if [ -z "$check_url" ]; then
    check_url="$(sed -nE "s/^ *url: '([^']+)'.*/\1/p" docusaurus.config.ts | head -1)$(sed -nE "s/^ *baseUrl: '([^']+)'.*/\1/p" docusaurus.config.ts | head -1)"
  fi
  [[ "$check_url" =~ ^https://[A-Za-z0-9._:-]+(/[A-Za-z0-9._/-]*)?$ ]] ||
    die "developer docs need an https:// address, or the password travels in the clear. Got: ${check_url:-nothing}"
  check_url="${check_url%/}"
fi

# With --host-protected the .htaccess on the server may hold the password rule: never send, delete or count it.
keep='\.well-known|cgi-bin'
[ $host_protected -eq 0 ] || keep="$keep|\.htaccess"

if [ -n "$target" ]; then
  # Checked before the build, so a wrong path fails at once.
  [[ "$target" =~ ^([A-Za-z0-9._-]+@)?[A-Za-z0-9._-]+:(/[A-Za-z0-9._/-]+)$ ]] ||
    die "expected user@host:/absolute/path with plain characters, got: $target"
  host="${target%%:*}"; path="${target#*:}"; path="${path%/}"
  case "$host" in -*) die "not a host: $host" ;; esac
  case "/$path/" in */../*|*/./*) die "write the path without . or .. : $path" ;; esac
  case "$path" in
    */public_html|*/www|*/htdocs|*/html|/home*/*/*|/var/www/*|/srv/*|/opt/*) ;;
    *) die "$path is not a folder for one site (expected something like /home/user/docs.example.com)" ;;
  esac
  case "${path##*/}" in
    public_html|www|htdocs|html) die "$path usually holds a whole site. Give the docs a folder of their own" ;;
  esac
  state="$(ssh "$host" "if [ -f '$path/docs-release.txt' ]; then echo ours
    elif [ ! -e '$path' ]; then echo new
    elif [ ! -d '$path' ] || ! ls -A '$path' >/dev/null 2>&1; then echo unreadable
    elif [ -z \"\$(ls -A '$path' | grep -vxE '$keep')\" ]; then echo new
    else echo other; fi")" || die "could not look at $path on $host"
  case "$state" in
    ours|new) ;;
    other) die "$path on $host already holds files that did not come from this script, and the upload would delete
       them. Look first:  ssh $host ls -la $path
       If it can all go, empty the folder yourself, then run this again" ;;
    *) die "could not read $path on $host (answer: ${state:-none})" ;;
  esac
fi

version="$(git describe --tags --always --dirty 2>/dev/null || echo dev)"
name="$(node -p "require('./package.json').name")"

[ -d node_modules ] || npm ci
if [ "$kind" = public ]; then env -u DOCS_INTERNAL npm run build; else npm run build:internal; fi
[ -f build/index.html ] || die "the build made no index.html; nothing was uploaded"
if [ "$kind" = public ] && [ -e build/dev ]; then die "developer docs found in the public build; nothing was uploaded"; fi

if [ -f deploy/htaccess ]; then cp deploy/htaccess build/.htaccess; fi
if [ "$kind" = internal ] && [ -f deploy/htaccess-internal ]; then
  { echo; cat deploy/htaccess-internal; } >> build/.htaccess
fi
# Answers "which docs are live?", and marks the folder as one this script may replace.
echo "$name $kind $version" > build/docs-release.txt

if [ -n "$target" ]; then
  # .well-known (certificate checks) and cgi-bin (made by cPanel) are left alone.
  opts=(-az --delete-after --exclude=/.well-known --exclude=/cgi-bin)
  [ $host_protected -eq 0 ] || opts+=(--exclude=/.htaccess)
  if [ $dry -eq 1 ]; then
    rsync "${opts[@]}" --dry-run --itemize-changes build/ "$host:$path/"
    echo "dry run: nothing was changed on $host"
  else
    if [ "$kind" = internal ]; then
      # Send the password rule and a harmless file, and ask for that file as a stranger would.
      first=(build/docs-release.txt)
      if [ $host_protected -eq 0 ]; then first+=(build/.htaccess); fi
      rsync -az "${first[@]}" "$host:$path/"
      ask() { curl -s -o /dev/null -m 20 -w '%{http_code}' "$1/docs-release.txt?check=$RANDOM" || true; }
      code="$(ask "$check_url")"
      [ "$code" = 401 ] || die "$check_url does not ask for a password (answer: $code, expected 401), so no developer page
       was sent. Is the address right and already serving this folder? nginx ignores .htaccess files"
      code="$(ask "http://${check_url#https://}")"
      case "$code" in
        401|2*) die "http://${check_url#https://} answers $code without moving to https first, so the password would travel in
       the clear. Force HTTPS for this address on the server. No developer page was sent" ;;
      esac
    fi
    rsync "${opts[@]}" build/ "$host:$path/"
    echo "uploaded $kind $version to $host:$path"
  fi
else
  zip_name="$name-$kind-$version.zip"
  rm -f "$zip_name"
  (cd build && zip -qr "../$zip_name" .)
  echo "packaged $kind $version -> $site/$zip_name"
fi
