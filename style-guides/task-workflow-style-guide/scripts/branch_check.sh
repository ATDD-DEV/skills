#!/usr/bin/env bash
# Check a branch against task-workflow-style-guide before its request: its name, its commits and the request's title. Read-only.
# Usage: branch_check.sh [--base REF] [--branch NAME] [--title TEXT] [repo-path]
#   --base     what the request goes into. Default: the remote's default branch, as last fetched
#   --branch   the branch's name, where Git doesn't know it: in CI, a request is often checked out without its branch
#   --title    the request's title
# A project can have its own forms, as extended regular expressions in its CLAUDE.md or AGENTS.md, or "any" for no check:
#   - Branches: `^[a-z]+/PROJ-[0-9]+-`
#   - Titles: `any`                       (for commits and requests)
# Prints "ERROR ..." for what has to be fixed and "warn ..." for what to look at.
# Exit 0 = nothing to fix, 1 = errors, 2 = could not check, 64 = usage.
set -u
base=""; branch=""; title=""; titled=0; repo="."
usage() { echo "usage: branch_check.sh [--base REF] [--branch NAME] [--title TEXT] [repo-path]" >&2; exit 64; }
while [ $# -gt 0 ]; do
  case "$1" in
    --base|--branch|--title)
      [ $# -gt 1 ] || usage
      case "$1" in --base) base=$2 ;; --branch) branch=$2 ;; *) title=$2; titled=1 ;; esac
      shift ;;
    -*) usage ;;
    *) repo=$1 ;;
  esac
  shift
done
case "$base" in -*) usage ;; esac
stop() { echo "$1" >&2; exit 2; }
cd "$repo" 2>/dev/null || stop "no such folder: $repo"
top=$(git rev-parse --show-toplevel 2>/dev/null) || stop "not a Git repository"

errors=0; warns=0
# Names and messages can come from anyone: they are only ever compared and printed, without characters that steer a terminal
error() { printf 'ERROR %s\n' "${1//[[:cntrl:]]/?}"; errors=$((errors + 1)); }
warn() { printf 'warn  %s\n' "${1//[[:cntrl:]]/?}"; warns=$((warns + 1)); }

if [ -z "$base" ]; then
  base=$(git symbolic-ref --quiet --short refs/remotes/origin/HEAD 2>/dev/null)
  for b in origin/main origin/master main master; do
    [ -n "$base" ] && break
    git rev-parse --verify --quiet "$b^{commit}" >/dev/null && base=$b
  done
fi
[ -n "$base" ] && git rev-parse --verify --quiet "$base^{commit}" >/dev/null || stop "can't find the branch to compare with${base:+: $base}. Fetch it, or name it with --base"
git merge-base "$base" HEAD >/dev/null 2>&1 || stop "$base and this branch have no commit in common. In CI, check out the whole history"
[ -n "$branch" ] || branch=$(git branch --show-current)
[ -n "$branch" ] || stop "no branch is checked out: name it with --branch"

# The project's own form for $1, from a line such as "- Titles: `^[A-Z]`". Without backticks it is a sentence, not a form.
form() {
  local line
  line=$(grep -hsiE "^[-*] *$1: *(\`[^\`]+\`|any *(<!--.*)?\$)" "$top/CLAUDE.md" "$top/AGENTS.md" | tr -d '\r' | head -1)
  case "$line" in *\`*) line=${line#*\`}; printf '%s' "${line%%\`*}" ;; ?*) printf any ;; esac
}
own_branch=$(form branches); own_title=$(form titles)
[ "$own_branch" != any ] || own_branch='.*'
[ "$own_title" != any ] || own_title='.*'
for f in "${own_branch:-x}" "${own_title:-x}"; do
  [[ x =~ $f ]] 2>/dev/null; [ $? -ne 2 ] || stop "not a regular expression, in CLAUDE.md or AGENTS.md: $f"
done

# --- the branch ---
id=""; type=${branch%%/*}
id_form='(^|/)([0-9]+|[A-Z][A-Z0-9_]*-[0-9]+)(-|$)'
[[ $branch =~ $id_form ]] && id=${BASH_REMATCH[2]}
branch_form='^((feat|fix|refactor|perf|docs|test)/[A-Za-z0-9][A-Za-z0-9._-]*|chore/[a-z0-9][a-z0-9._-]*|release/[0-9A-Za-z._-]+)$'
if [ "$branch" = "${base#origin/}" ]; then
  error "you are on $branch: put the work on a branch of its own"
elif [ -n "$own_branch" ]; then
  [[ $branch =~ $own_branch ]] || error "branch $branch: the project's form is $own_branch"
elif ! [[ $branch =~ $branch_form ]]; then
  error "branch $branch: name it <type>/<ID>-<slug>, with feat, fix, refactor, perf, docs or test, or chore/<slug>"
elif [ -z "$id" ] && [[ $type == feat || $type == fix || $type == perf || $type == refactor ]]; then
  warn "branch $branch has no task ID. Work that changes behaviour has a task; if this is a small change, chore/<slug> says so"
fi

# --- the commits and the title ---
title_form='^(feat|fix|refactor|perf|docs|test|chore|ci|build|style|revert)(\([^()]+\))?!?: [^ ]'
check_title() { # WHAT TEXT
  if [ -n "$own_title" ]; then
    [[ $2 =~ $own_title ]] || error "$1: \"$2\" doesn't have the project's form, $own_title"
  elif ! [[ $2 =~ $title_form || $2 == 'Revert "'* ]]; then
    error "$1: \"$2\" has no type in front, such as fix(export): stop big exports timing out"
  elif [ ${#2} -gt 72 ]; then
    warn "$1: the title has ${#2} characters, over 72"
  fi
}
commits=0; nl=$'\n'
refs_form="${nl}[Rr]efs:? +([^$nl]*)"
closes_form="$nl((Fixes|Closes|Resolves|fixes|closes|resolves):? +[^$nl]*)"
while IFS= read -r -d $'\x1e' record; do
  record=${record#"$nl"}; hash=${record%%$'\x1f'*}; rest=${record#*$'\x1f'}
  subject=${rest%%$'\x1f'*}; body="$nl${rest#*$'\x1f'}"
  commits=$((commits + 1))
  check_title "commit $hash" "$subject"
  [ -n "$id" ] || continue
  if [[ $body =~ $refs_form ]]; then
    refs=" ${BASH_REMATCH[1]//[^A-Za-z0-9_-]/ } "
    [[ $refs == *" $id "* ]] || warn "commit $hash: its Refs don't name $id, the task of this branch"
  elif [[ $body =~ $closes_form ]]; then
    warn "commit $hash: it says \"${BASH_REMATCH[1]}\". Write Refs: <ID> in a commit; the request closes the task"
  else
    error "commit $hash: no Refs: line, and the branch is for $id"
  fi
done < <(git log --no-merges --no-show-signature --format='%h%x1f%s%x1f%b%x1e' "$base..HEAD" --)
[ "$titled" = 0 ] || check_title "request" "$title"

# --- the changelog ---
case "$type" in chore|docs|test|refactor|release) ;; *)
  if git -C "$top" ls-files -- ':(top,icase)CHANGELOG*' | grep -qv /; then  # a file, not a folder such as changelog-tools/
    code=0; log=0
    while IFS= read -r file; do
      case "$file" in
        [Cc][Hh][Aa][Nn][Gg][Ee][Ll][Oo][Gg]*/*) code=1 ;;
        [Cc][Hh][Aa][Nn][Gg][Ee][Ll][Oo][Gg]*) log=1 ;;
        *.md|*.txt|docs/*|.github/*|tests/*|test/*|*/tests/*|*/test/*|*/test_*|test_*|*_test.*|*.test.*|*.spec.*) ;;
        *) code=1 ;;
      esac
    done < <(git -c core.quotepath=off diff --no-ext-diff --name-only "$base...HEAD" --)
    [ "$code" = 0 ] || [ "$log" = 1 ] || warn "code changed and the changelog did not. Fine if nobody who uses this would notice"
  fi ;;
esac

echo "$branch: $commits commits since $base, $errors errors, $warns warnings"
[ "$errors" = 0 ]
