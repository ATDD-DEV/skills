#!/usr/bin/env bash
# Copy skills into a project's .claude/skills, to commit there, or take them out again. A teammate gets them with the clone.
# The plugin's commands run this script, with the steps in SETUP.md.
# It only installs into a project, never into ~/.claude: a personal skill hides the project's one with the same name.
#
#   ./install.sh --project DIR SKILL...      Copy these skills, or bring their copies up to date.
#   ./install.sh --project DIR --hook [SKILL...]
#                                            Also add the hook that makes Claude open the guides the project names.
#   ./install.sh --project DIR               Bring every skill copied before up to date, and the hook.
#   ./install.sh --project DIR --check       Only compare. Exit 1 when a copy is behind, edited or missing.
#   ./install.sh --project DIR --list        Show every skill there is, and which ones this project has.
#   ./install.sh --project DIR --remove SKILL...
#                                            Delete these copies.
#   ./install.sh --project DIR --uninstall   Delete every copy, and the hook with its settings.
#
# A copy is the committed version in this clone, without evals/ and tests/. Its .copied-from file records which one.
# It stops, and changes nothing, when a copy was edited in the project, is newer than this clone, was not made by this
# script, or would be ignored by the project's Git. It deletes only copies that nobody edited. It never commits.
set -eu
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_PREFIX
repo="$(cd "$(dirname "$0")" && pwd)"
personal="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills"

die() { echo "error: $*" >&2; exit 2; }

# One hash for the names and contents of a folder's files. Line endings don't count: Git may change them on checkout.
content_hash() {
  (cd "$1" && find . ! -type d ! -name .copied-from ! -name .DS_Store ! -path '*/__pycache__/*' | LC_ALL=C sort |
    while IFS= read -r f; do
      printf '%s %s\n' "$f" "$(LC_ALL=C tr -d '\r' < "$f" | git -C "$repo" hash-object --stdin)"
    done | git -C "$repo" hash-object --stdin)
}

field() { sed -n "s/^$2: //p" "$1/.copied-from" | tr -d '\r'; }

# Put the committed version of a skill in $stage, once. Fails when this clone has no such skill.
stage_skill() {
  [ ! -d "$stage/$1" ] || return 0
  git -C "$repo" cat-file -e "HEAD:$1/SKILL.md" 2>/dev/null || return 1
  git -C "$repo" archive HEAD -- "$1" | tar -x -C "$stage"
  rm -rf "${stage:?}/$1/evals" "${stage:?}/$1/tests"
}

# absent, link, foreign, removed, current, edited, newer or behind
state_of() {
  local copy="$skills/$1" now source commit
  if [ -L "$copy" ]; then echo link; return; fi
  if [ ! -e "$copy" ]; then echo absent; return; fi
  if [ ! -f "$copy/.copied-from" ]; then echo foreign; return; fi
  if [ ! -d "$stage/$1" ]; then echo removed; return; fi
  now="$(content_hash "$copy")"; source="$(content_hash "$stage/$1")"
  if [ "$now" = "$source" ]; then echo current; return; fi
  if [ "$now" != "$(field "$copy" content)" ]; then echo edited; return; fi
  commit="$(field "$copy" commit)"
  if git -C "$repo" merge-base --is-ancestor "$commit" HEAD 2>/dev/null; then echo behind; else echo newer; fi
}

explain() {
  case "$2" in
    absent)  echo "MISSING   $1: not in this project" ;;
    link)    echo "LINK      $1: .claude/skills/$1 is a link, which means nothing on another computer. Remove it, then copy again" ;;
    foreign) echo "NOT OURS  $1: .claude/skills/$1 was not made by this script. Move it away first" ;;
    removed) echo "GONE      $1: this clone has no such skill (renamed or removed?)" ;;
    edited)  echo "EDITED    $1: changed inside the project. Move the change to the skills repository, then delete the folder and copy again" ;;
    newer)   echo "NEWER     $1: copied from a version this clone doesn't have. Update the clone first: git -C '$repo' pull" ;;
    behind)  echo "BEHIND    $1: a newer version exists (copied: $(field "$skills/$1" commit | cut -c1-7))" ;;
    current) echo "ok        $1" ;;
  esac
}

# A personal skill wins over the project's one with the same name, so its owner may follow other rules than the team.
# Older versions of this script linked them there.
note_personal() {
  [ -f "$personal/$1/SKILL.md" ] && [ -f "$skills/$1/SKILL.md" ] || return 0
  echo "note      $1: on this computer Claude uses $personal/$1 instead of the project's copy. Remove it (see SETUP.md)"
}

# The committed hook, in $stage. A copy that matches no committed version was edited in the project.
hook_file=".claude/hooks/require_guides.py"
hook_hash() { LC_ALL=C tr -d '\r' < "$1" | git -C "$repo" hash-object --stdin; }
hook_state() {
  local copy="$project/$hook_file" now
  [ -f "$copy" ] || { echo absent; return; }
  now="$(hook_hash "$copy")"
  if [ "$now" = "$(hook_hash "$stage/require_guides.py")" ]; then echo current
  elif git -C "$repo" rev-list --objects HEAD -- hooks/require_guides.py | grep -q "^$now "; then echo behind
  else echo edited; fi
}

# The skills this clone has.
all_skills() {
  git -C "$repo" ls-tree -d --name-only HEAD | while read -r name; do
    if git -C "$repo" cat-file -e "HEAD:$name/SKILL.md" 2>/dev/null; then echo "$name"; fi
  done
}

# Set $project, $skills and $stage, or stop when this isn't a project to work in.
open_project() {
  [ -d "$project" ] || die "no such folder: $project"
  project="$(cd "$project" && pwd -P)"
  [ "$(git -C "$project" rev-parse --is-inside-work-tree 2>/dev/null)" = true ] || die "$project is not a Git repository, so there is no team to share with"
  [ -z "$(git -C "$project" rev-parse --show-prefix)" ] || die "use the top folder of the repository: $(git -C "$project" rev-parse --show-toplevel)"
  [ "$project" != "$(cd "$repo" && pwd -P)" ] || die "that is the skills repository itself"
  git -C "$repo" rev-parse -q --verify HEAD >/dev/null 2>&1 && [ -z "$(git -C "$repo" rev-parse --show-prefix)" ] ||
    die "$repo is not a clone of the skills repository, so a copy could not be traced"
  skills="$project/.claude/skills"
  if [ -L "$project/.claude" ] || [ -L "$skills" ]; then die ".claude/skills is a link in this project: it would not reach the team"; fi
  stage="$(mktemp -d)"; new=""
  trap 'rm -rf "$stage" ${new:+"$new"}' EXIT
}

check_name() { case "$1" in ''|*[!A-Za-z0-9_-]*) die "not a skill name: $1" ;; esac; }
stage_hook() { git -C "$repo" show HEAD:hooks/require_guides.py > "$stage/require_guides.py" 2>/dev/null || die "this clone has no hook"; }

list_skills() {
  local name state copy
  for name in $(all_skills); do
    stage_skill "$name"; state="$(state_of "$name")"
    case "$state" in absent) state="not installed" ;; current) state=installed ;; behind) state=outdated ;; foreign) state="not ours" ;; esac
    printf '%-14s %s\n' "$state" "$name"
  done
  for copy in "$skills"/*/; do
    name="$(basename "$copy")"
    if [ -f "$copy/.copied-from" ] && [ ! -d "$stage/$name" ]; then printf '%-14s %s\n' gone "$name"; fi
  done
  stage_hook; state="$(hook_state)"
  case "$state" in absent) state="not installed" ;; current) state=installed ;; behind) state=outdated ;; esac
  printf '%-14s %s\n' "$state" "the hook"
}

# Look at everything first, so that it deletes all of them or none.
remove_skills() {
  local name copy bad=0 state=absent
  if [ $uninstall -eq 1 ]; then
    for copy in "$skills"/*/; do
      if [ -f "$copy/.copied-from" ]; then set -- "$@" "$(basename "$copy")"; fi
    done
    stage_hook; state="$(hook_state)"
    if [ "$state" = edited ]; then echo "EDITED    the hook, or newer than this clone: $hook_file" >&2; bad=1; fi
  fi
  for name in "$@"; do
    check_name "$name"; copy="$skills/$name"
    if [ -L "$copy" ] || { [ -e "$copy" ] && [ ! -f "$copy/.copied-from" ]; }; then
      echo "NOT OURS  $name: .claude/skills/$name was not made by this script" >&2; bad=1
    elif [ ! -e "$copy" ]; then echo "MISSING   $name: not in this project" >&2; bad=1
    elif [ "$(content_hash "$copy")" != "$(field "$copy" content)" ]; then
      echo "EDITED    $name: changed inside the project. Move the change to the skills repository, or delete .claude/skills/$name yourself" >&2; bad=1
    fi
  done
  [ $bad -eq 0 ] || die "nothing was removed"

  if [ $uninstall -eq 1 ]; then
    if [ "$state" != absent ] || grep -qs require_guides.py "$project/.claude/settings.json"; then
      command -v python3 >/dev/null || die "taking out the hook needs python3. Nothing was removed"
      python3 -I "$stage/require_guides.py" uninstall "$project" || die "the hook was not removed, and neither was anything else"
      if [ "$(tr -d '[:space:]' < "$project/.claude/settings.json" 2>/dev/null)" = '{}' ]; then rm "$project/.claude/settings.json"; fi
      echo "removed   the hook"
    elif [ $# -eq 0 ]; then echo "Nothing to remove: this project has no copy from this repository"; return 0; fi
  fi
  for name in "$@"; do rm -rf "${skills:?}/$name"; echo "removed   $name"; done
  rmdir "$skills" "$project/.claude/hooks" "$project/.claude" 2>/dev/null || true
  echo "Not committed. If CLAUDE.md or AGENTS.md has a 'Style guides' line, update it too."
}

project_skills() {
  local name bad=0 state n
  if [ $# -eq 0 ]; then
    for name in "$skills"/*/; do
      if [ -f "$name/.copied-from" ]; then set -- "$@" "$(basename "$name")"; fi
    done
    [ $# -gt 0 ] || [ $hook -eq 1 ] || [ -f "$project/$hook_file" ] || die "no skill was copied into this project yet. Name the ones it needs: $(all_skills | paste -sd ' ' -)"
  fi

  for name in "$@"; do
    check_name "$name"
    stage_skill "$name" || [ -e "$skills/$name" ] || die "this clone has no skill called $name"
  done

  local hooked=""
  if [ -e "$project/$hook_file" ] || [ -L "$project/$hook_file" ]; then hook=1; fi
  if [ $hook -eq 1 ]; then
    for name in .claude/hooks .claude/settings.json "$hook_file"; do
      [ ! -L "$project/$name" ] || die "$name is a link in this project: it would not reach the team"
    done
    stage_hook
    hooked="$(hook_state)"
  fi

  n="$(git -C "$repo" rev-list --count 'HEAD..@{upstream}' 2>/dev/null || echo 0)"
  [ "$n" = 0 ] || echo "note      this clone is $n commit(s) behind. For the latest skills: git -C '$repo' pull"
  name="$(git -C "$repo" symbolic-ref -q --short HEAD || echo 'no branch')"
  case "$name" in main|master) ;; *) echo "note      this clone is on $name, not main" ;; esac

  if [ $check -eq 1 ]; then
    for name in "$@"; do
      state="$(state_of "$name")"; explain "$name" "$state"; note_personal "$name"
      [ "$state" = current ] || bad=1
    done
    case "$hooked" in
      '') ;;
      current) echo "ok        the hook" ;;
      absent) echo "MISSING   the hook: not in this project"; bad=1 ;;
      behind) echo "BEHIND    the hook: a newer version exists"; bad=1 ;;
      edited) echo "EDITED    the hook, or newer than this clone: $hook_file"; bad=1 ;;
    esac
    exit $bad
  fi

  # Look at everything first, so that it copies all of them or none.
  for name in "$@"; do
    state="$(state_of "$name")"
    case "$state" in absent|behind|current) ;; *) explain "$name" "$state" >&2; bad=1 ;; esac
  done
  if [ "$hooked" = edited ]; then
    echo "EDITED    the hook: $hook_file is no version this clone knows. Update the clone, or move the change to the skills repository" >&2; bad=1
  fi
  [ $bad -eq 0 ] || die "nothing was copied"
  if [ $hook -eq 1 ]; then command -v python3 >/dev/null || die "the hook needs python3 to set it up. Nothing was copied"; fi
  local ignored
  ignored="$({ for name in "$@"; do (cd "$stage" && find "$name" ! -type d; echo "$name/.copied-from") | sed 's#^#.claude/skills/#'; done
    [ $hook -eq 0 ] || printf '%s\n' "$hook_file" .claude/settings.json; } |
    git -C "$project" check-ignore --stdin || true)"
  if [ -n "$ignored" ]; then
    printf '%s\n' "$ignored" | head -3 | git -C "$project" check-ignore -v --stdin >&2 || true
    die "the project's Git ignores these files, so the team would not get them. Nothing was copied.
       If the rule is '.claude/', write these lines in its place: .claude/*  !.claude/skills/  !.claude/hooks/  !.claude/settings.json"
  fi

  [ $# -eq 0 ] || mkdir -p "$skills"
  for name in "$@"; do
    state="$(state_of "$name")"
    [ -z "$(git -C "$repo" status --porcelain -- "$name")" ] || echo "note      $name has uncommitted changes in this clone; they are not copied"
    if [ "$state" = current ]; then echo "ok        $name"; note_personal "$name"; continue; fi
    new="$skills/.$name.new"; rm -rf "$new"
    cp -R "$stage/$name" "$new"
    {
      echo "Copied from ATDD-DEV/skills by its install.sh. Don't edit these files here: change the skill there, then copy it again."
      echo "commit: $(git -C "$repo" log -1 --format=%H HEAD -- "$name")"
      echo "content: $(content_hash "$new")"
    } > "$new/.copied-from"
    rm -rf "${skills:?}/$name"; mv "$new" "$skills/$name"; new=""
    if [ "$state" = absent ]; then echo "copied    $name"; else echo "updated   $name"; fi
    note_personal "$name"
  done
  if [ $hook -eq 1 ]; then
    python3 -I "$stage/require_guides.py" install "$project" || die "the hook was not added"
    if [ "$hooked" = current ]; then echo "ok        the hook"; elif [ "$hooked" = absent ]; then echo "copied    the hook"; else echo "updated   the hook"; fi
  fi
  if [ -n "$(git -C "$project" status --porcelain -- .claude)" ]; then
    echo "Not committed. Review .claude in $project, then commit it: everyone who can read the project will see it."
  fi
}

check=0; hook=0; list=0; remove=0; uninstall=0; project=""
count=$#
while [ "$count" -gt 0 ]; do
  arg="$1"; shift; count=$((count - 1))
  case "$arg" in
    --check) check=1 ;;
    --hook) hook=1 ;;
    --list) list=1 ;;
    --remove) remove=1 ;;
    --uninstall) uninstall=1 ;;
    --project) [ "$count" -gt 0 ] || die "--project needs the project's folder"; project="$1"; shift; count=$((count - 1))
      [ -n "$project" ] || die "--project needs the project's folder" ;;
    -h|--help) sed -n '2,/^set -eu/p' "$0" | sed '$d; s/^# \{0,1\}//'; exit 0 ;;
    -*) die "unknown option: $arg (see --help)" ;;
    *) set -- "$@" "${arg%/}" ;;   # a skill's name: keep it, after the arguments still to be read
  esac
done

[ -n "$project" ] || die "name the project to install into: ./install.sh --project DIR SKILL... (see --help)"
[ $((check + list + remove + uninstall)) -le 1 ] || die "use one of --check, --list, --remove and --uninstall"
[ $hook -eq 0 ] || [ $((list + remove + uninstall)) -eq 0 ] || die "--hook only goes with installing or --check"
[ $((list + uninstall)) -eq 0 ] || [ $# -eq 0 ] || die "--list and --uninstall take no skill names"
[ $remove -eq 0 ] || [ $# -gt 0 ] || die "name the skills to remove, or use --uninstall for all of them"
open_project
if [ $list -eq 1 ]; then list_skills
elif [ $((remove + uninstall)) -eq 1 ]; then remove_skills "$@"
else project_skills "$@"; fi
