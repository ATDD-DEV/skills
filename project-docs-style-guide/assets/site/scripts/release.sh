#!/usr/bin/env bash
# Build one guide, then package or upload it. Works on the docs folder it lives in.
#
#   scripts/release.sh user                             build the user guide -> zip
#   scripts/release.sh developer                        build the developer guide -> zip
#   scripts/release.sh user --rsync user@host:/home/user/docs.example.com [--dry-run]
#                                                       build, then upload over SSH
#
# There is no default: name the guide. One that says `internal: true` in its .vitepress/config.ts needs a password
# to be uploaded: deploy/htaccess-internal on Apache or LiteSpeed, or --host-protected when it is set on the server
# (nginx, cPanel Directory Privacy); the server's own .htaccess is then left alone, and --netrc FILE gives a login
# to check with, in curl's format:
#   machine docs.example.com login USER password PASSWORD        (chmod 600, outside the repository)
# Before any page of it is sent, the live address must ask for the password and prove that it serves this very
# folder. The address is the guide's `url` and `base`; --check-url gives another one.
#
# The upload makes the remote folder an exact copy of the build, so it DELETES everything else in it. It
# therefore refuses a folder that is neither empty nor an earlier upload of the same guide (docs-release.txt says so).
# --dry-run lists what would be sent and deleted, and changes nothing on the host.
set -euo pipefail

die() { echo "error: $*" >&2; exit 1; }

start="$PWD"
site="$(cd "$(dirname "$0")/.." && pwd)"

guide=""; target=""; dry=0; host_protected=0; check_url=""; netrc=""
while [ $# -gt 0 ]; do
  case "$1" in
    --rsync) target="${2:-}"; [ -n "$target" ] || die "--rsync needs user@host:/path"; shift ;;
    --dry-run) dry=1 ;;
    --host-protected) host_protected=1 ;;
    --check-url) check_url="${2:-}"; [ -n "$check_url" ] || die "--check-url needs https://address/"; shift ;;
    --netrc) netrc="${2:-}"; [ -f "$netrc" ] || die "--netrc needs a file that exists"; netrc="$(cd "$start" && realpath "$netrc")"; shift ;;
    -h|--help) sed -n '2,21p' "$0"; exit 0 ;;
    -*) die "unknown option: $1" ;;
    *) [ -z "$guide" ] || die "one guide at a time"; guide="$1" ;;
  esac
  shift
done
cd "$site"
[[ "$guide" =~ ^[a-z0-9_-]+$ ]] || die "name the guide: user or developer"
config="${guide}_guide/.vitepress/config.ts"; out="build/${guide}_guide"
[ -f "$config" ] || die "there is no ${guide}_guide here"
setting() { sed -nE "s/^ *$1: '?([^',]*)'?,.*/\1/p" "$config" | head -1; }
# Never guessed: a guide that doesn't say who it is for is not released.
case "$(setting internal)" in
  true) kind=internal ;;
  false) kind=public ;;
  *) die "$config must say who can read the guide: internal: true, or internal: false," ;;
esac
base="$(setting base)"; base="${base:-/}"
name="$(node -p "require('./package.json').name")-$guide"
[ $dry -eq 0 ] || [ -n "$target" ] || die "--dry-run goes with --rsync"

if [ "$kind" = internal ] && [ ! -f deploy/htaccess-internal ] && [ $host_protected -eq 0 ]; then
  [ -z "$target" ] || die "the $guide guide is internal and would be readable by anyone. Create deploy/htaccess-internal (see
       htaccess-internal.example), or add --host-protected if the password is set on the server itself"
  echo "WARNING: this zip holds an internal guide and no password rule. Don't extract it on a public host." >&2
fi

if [ "$kind" = internal ] && [ -n "$target" ]; then
  if [ -z "$check_url" ]; then
    check_url="$(setting url)$base"
  fi
  [[ "$check_url" =~ ^https://[A-Za-z0-9._:-]+(/[A-Za-z0-9._/-]*)?$ ]] ||
    die "an internal guide needs an https:// address, or the password travels in the clear (its url in $config,
       or --check-url). Got: $check_url"
  check_url="${check_url%/}"
  [ $host_protected -eq 0 ] || [ $dry -eq 1 ] || [ -n "$netrc" ] ||
    die "--host-protected needs --netrc FILE with a login, to prove that $check_url serves the folder you upload to"
fi

# Stops unless the live address asks for a password AND serves the folder we upload to. A 401 alone could come
# from another folder. The proof is a random code sent just now: in a header of our own .htaccess, which comes
# with the 401 itself, or, when the server's rules are not ours, in a file read back with the login.
prove_password() {
  local first=("$out/docs-release.txt") answer code seen plain status=0
  if [ $host_protected -eq 0 ]; then first+=("$out/.htaccess"); fi
  rsync -az --ignore-times "${first[@]}" "$host:$path/"

  local file="docs-release.txt?check=$nonce" none="No page was sent."
  answer="$(curl -q -s -m 20 -o /dev/null -D - "$check_url/$file" | tr -d '\r' |
    awk '/^HTTP\//{c=$2; h="-"} tolower($1)=="x-docs-release:"{h=$2} END{print c, h}')" || true
  read -r code seen <<< "$answer" || true
  [ "$code" = 401 ] || die "$check_url does not ask for a password (answer: ${code:-none}, expected 401).
       Is the address right and already serving this folder? nginx ignores .htaccess files. $none"
  if [ $host_protected -eq 1 ]; then
    seen="$(curl -q -s -m 20 --netrc-file "$netrc" "$check_url/$file" | sed -n 's/^check: //p')" || true
  fi
  [ "$seen" = "$nonce" ] || die "$check_url asks for a password, but nothing shows that it serves $host:$path.
       Check the address, the folder$([ $host_protected -eq 0 ] || echo " and the login in $netrc"). $none"

  # Port 80, whatever port https uses. Only a move to https, or nothing listening there (curl's code 7), is safe.
  plain="$(sed -E 's#^https://([^/:]+)(:[0-9]+)?#http://\1#' <<< "$check_url")"
  answer="$(curl -q -s -m 20 -o /dev/null -w '%{http_code} %{redirect_url}' "$plain/$file")" || status=$?
  [ $status -ne 7 ] || return 0
  [[ $status -eq 0 && "$answer" =~ ^30[1278]\ https:// ]] ||
    die "$plain must lead to https, or the password could travel in the clear (answer: ${answer:-none}, curl code $status).
       Force HTTPS for this address on the server. $none"
}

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
  state="$(ssh "$host" "if [ -f '$path/docs-release.txt' ]; then
      if head -n 1 '$path/docs-release.txt' | grep -q '^$name '; then echo ours; else echo another; fi
    elif [ ! -e '$path' ]; then echo new
    elif [ ! -d '$path' ] || ! ls -A '$path' >/dev/null 2>&1; then echo unreadable
    elif [ -z \"\$(ls -A '$path' | grep -vxE '$keep')\" ]; then echo new
    else echo other; fi")" || die "could not look at $path on $host"
  case "$state" in
    ours|new) ;;
    another) die "$path on $host holds another guide or project's docs, and the upload would delete them.
       Give each guide a folder of its own" ;;
    other) die "$path on $host already holds files that did not come from this script, and the upload would delete
       them. Look first:  ssh $host ls -la $path
       If it can all go, empty the folder yourself, then run this again" ;;
    *) die "could not read $path on $host (answer: ${state:-none})" ;;
  esac
fi

version="$(git describe --tags --always --dirty 2>/dev/null || echo dev)"

rm -rf "$out"
make --no-print-directory "build-$guide"
[ -f "$out/index.html" ] || die "the build made no index.html; nothing was uploaded"
# Every page of an internal guide carries this mark (guide.config.ts). The build has to agree with the setting read above.
marked=no; if grep -rqE 'name="docs-audience" content="internal"' "$out" --include=*.html; then marked=yes; fi
case "$kind $marked" in
  "public yes") die "pages marked internal found in the $guide guide, which is public; nothing was uploaded" ;;
  "internal no") die "the $guide guide is internal, but its pages don't carry the mark; nothing was uploaded" ;;
esac

if [ -f deploy/htaccess ]; then sed "s#@BASE@#$base#g" deploy/htaccess > "$out/.htaccess"; fi
if [ "$kind" = internal ] && [ -f deploy/htaccess-internal ]; then
  { echo; cat deploy/htaccess-internal; } >> "$out/.htaccess"
fi
# Answers "which docs are live?", and marks the folder as one this script may replace.
nonce="$(od -An -N16 -tx1 /dev/urandom | tr -d ' \n')"
printf '%s\ncheck: %s\n' "$name $version" "$nonce" > "$out/docs-release.txt"
if [ "$kind" = internal ] && [ -f deploy/htaccess-internal ]; then
  printf '\n# Lets release.sh see that the address serves this folder.\nHeader always set X-Docs-Release "%s"\n' "$nonce" >> "$out/.htaccess"
fi

if [ -n "$target" ]; then
  # .well-known (certificate checks) and cgi-bin (made by cPanel) are left alone.
  opts=(-az --delete-after --exclude=/.well-known --exclude=/cgi-bin)
  [ $host_protected -eq 0 ] || opts+=(--exclude=/.htaccess)
  if [ $dry -eq 1 ]; then
    rsync "${opts[@]}" --dry-run --itemize-changes "$out/" "$host:$path/"
    echo "dry run: nothing was changed on $host"
  else
    if [ "$kind" = internal ]; then
      prove_password
    fi
    rsync "${opts[@]}" "$out/" "$host:$path/"
    echo "uploaded $name $version to $host:$path"
  fi
else
  zip_name="$name-$version.zip"
  rm -f "$zip_name"
  (cd "$out" && zip -qr "$site/$zip_name" .)
  echo "packaged $name $version -> $site/$zip_name"
fi
