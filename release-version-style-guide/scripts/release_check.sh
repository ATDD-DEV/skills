#!/usr/bin/env bash
# Is this commit ready to be tagged as VERSION? Read-only: changes nothing, creates no tag.
# Usage: release_check.sh VERSION [--in FILE]... [--changelog FILE] [--not-pushed] [--repo PATH]
#   VERSION        1.5.0 or 1.5.0-rc.1, with or without a leading v
#   --in FILE      a file that must contain VERSION (the project's one version file); repeatable
#   --changelog F  default CHANGELOG.md
#   --not-pushed   don't require the commit to be on the remote yet (a release branch before its first push)
# Exit 0 = ready, 1 = something blocks it, 2 = not a git repo, 64 = usage.
set -u
usage() { echo "usage: release_check.sh VERSION [--in FILE]... [--changelog FILE] [--not-pushed] [--repo PATH]" >&2; exit 64; }
version=""; files=(); log="CHANGELOG.md"; pushed=1; repo="."
while [ $# -gt 0 ]; do
  case "$1" in
    --in|--changelog|--repo) [ $# -ge 2 ] || usage
      case "$1" in --in) files+=("$2") ;; --changelog) log="$2" ;; --repo) repo="$2" ;; esac; shift ;;
    --not-pushed) pushed=0 ;;
    -*) usage ;;
    *) [ -z "$version" ] || usage; version="${1#v}" ;;
  esac
  shift
done
n='(0|[1-9][0-9]{0,8})'
[[ "$version" =~ ^$n\.$n\.$n(-[0-9A-Za-z.-]+)?$ ]] || { echo "not a version like 1.5.0 or 1.5.0-rc.1: '$version'" >&2; exit 64; }
major=${BASH_REMATCH[1]} minor=${BASH_REMATCH[2]} patch=${BASH_REMATCH[3]} pre=${BASH_REMATCH[4]}
cd "$repo" 2>/dev/null && git rev-parse --is-inside-work-tree >/dev/null 2>&1 || { echo "not a git repo: $repo" >&2; exit 2; }

errors=0
err()  { echo "ERROR: $*"; errors=$((errors + 1)); }
warn() { echo "warn:  $*"; }
cmp() {  # cmp A B, both X.Y.Z: prints -1, 0 or 1
  local a b i; IFS=. read -r -a a <<<"$1"; IFS=. read -r -a b <<<"$2"
  for i in 0 1 2; do [ "${a[i]}" -lt "${b[i]}" ] && { echo -1; return; }; [ "${a[i]}" -gt "${b[i]}" ] && { echo 1; return; }; done; echo 0
}

# --- the number, against the tags ---
prefix="v"; latest=""; line=""
while IFS= read -r t; do
  [[ "$t" =~ ^(v?)($n\.$n\.$n)$ ]] || continue                  # final releases only
  p="${BASH_REMATCH[1]}"; v="${BASH_REMATCH[2]}"
  if [ -z "$latest" ] || [ "$(cmp "$v" "$latest")" = 1 ]; then latest="$v"; prefix="$p"; fi
  if [ "${v%.*}" = "$major.$minor" ] && { [ -z "$line" ] || [ "$(cmp "$v" "$line")" = 1 ]; }; then line="$v"; fi
done < <(git tag)
core="$major.$minor.$patch"; tag="$prefix$version"
echo "release $tag   last release: ${latest:-none}${line:+   last on $major.$minor: $line}"
exists=0
if git rev-parse -q --verify "refs/tags/$tag" >/dev/null; then exists=1; err "tag $tag already exists: numbers are never reused"
elif [ -n "$line" ] && [ "$(cmp "$core" "$line")" != 1 ]; then err "$version is not after $line"
elif [ -z "$line" ] && [ -n "$latest" ] && [ "$(cmp "$core" "$latest")" != 1 ]; then err "$version is not after $latest"
elif [ -n "$latest" ]; then
  from="${line:-$latest}"; IFS=. read -r a b c <<<"$from"
  case "$core" in
    "$a.$b.$((c + 1))"|"$a.$((b + 1)).0"|"$((a + 1)).0.0") ;;
    *) warn "$version skips numbers after $from: fine if meant, and worth a line in the changelog" ;;
  esac
fi
if git remote get-url origin >/dev/null 2>&1; then
  if remote=$(GIT_TERMINAL_PROMPT=0 git ls-remote --tags origin "refs/tags/$tag" 2>/dev/null); then
    [ -n "$remote" ] && ! git rev-parse -q --verify "refs/tags/$tag" >/dev/null && err "tag $tag is already on origin (git fetch --tags)"
  else warn "could not reach origin: its tags were not checked"; fi
  if [ "$pushed" = 1 ] && [ -z "$(git branch -r --contains HEAD 2>/dev/null)" ]; then
    err "HEAD is not on the remote: merge and pull first (or --not-pushed on a release branch)"; fi
fi

# --- the tree and the version file ---
[ -z "$(git status --porcelain)" ] || err "the working tree is not clean"
for f in ${files[@]+"${files[@]}"}; do
  if [ ! -f "$f" ]; then err "$f does not exist"
  elif ! grep -qE "(^|[^0-9.])$(printf '%s' "$version" | sed 's/\./\\./g')([^0-9A-Za-z.-]|\.?$)" "$f"; then
    if [ -n "$pre" ]; then warn "$f does not contain $version: check that it holds this ecosystem's spelling of it"
    else err "$f does not contain $version"; fi
  fi
done
[ ${#files[@]} -gt 0 ] || warn "no version file given (--in): not checked that the software will report $version"

# --- the changelog ---
if [ ! -f "$log" ]; then warn "no $log"
else
  entry=$(awk -v v="$version" '
    /^## / { h = substr($0, 4); sub(/^\[/, "", h); sub(/^v/, "", h); sub(/[] \t].*$/, "", h); on = (h == v); if (on) { print "found"; next } }
    on { print }' "$log")
  if [ -z "$entry" ]; then
    [ -n "$pre" ] && warn "$log has no entry for $version" || err "$log has no \"## $tag\" entry"
  elif ! printf '%s\n' "$entry" | grep -qE '^[-*] '; then err "the $log entry for $version lists no change"; fi
  if printf '%s\n' "$entry" | grep -qiE '^### Breaking|^[-*] \*\*Breaking' && [ -n "$latest" ] && [ "$exists" = 0 ]; then
    if [ "$major" -gt 0 ] && [ "$patch$minor" != 00 ] && [ "${latest%%.*}" != 0 ]; then err "the entry has breaking changes, so this is a MAJOR release"
    elif [ "$major" = 0 ] && [ "$patch" != 0 ]; then err "the entry has breaking changes: below 1.0.0 that is a MINOR release"; fi
  fi
  if awk '/^## /{on = (tolower($0) ~ /unreleased/)} on && /^[-*] /{f = 1} END{exit !f}' "$log"; then
    warn "$log still has changes under Unreleased: do they belong to $version?"; fi
fi

if [ "$errors" -gt 0 ]; then echo "NOT READY: $errors problem(s)"; exit 1; fi
echo "READY: run the project's tests, then with the user's yes: git tag -a $tag -m \"$version\" && git push origin $tag"
