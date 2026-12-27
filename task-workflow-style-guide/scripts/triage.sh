#!/usr/bin/env bash
# Read-only snapshot of git state for deciding how to organize in-flight work.
# Usage: triage.sh [repo-path]   (never modifies anything and does not fetch: run `git fetch --prune` first)
set -u
cd "${1:-.}" 2>/dev/null || { echo "bad path"; exit 1; }
git rev-parse --is-inside-work-tree >/dev/null 2>&1 || { echo "NOT A GIT REPO — suggest: git init"; exit 2; }

base=$(git symbolic-ref --quiet --short refs/remotes/origin/HEAD 2>/dev/null | sed 's#^origin/##')
[ -z "$base" ] && for b in main master; do git show-ref --verify --quiet "refs/heads/$b" && base=$b && break; done
[ -z "$base" ] && base="(unknown)"
# "merged" is measured against the remote's copy when there is one: local main may be stale, or ahead by mistake
ref="$base"; git show-ref --verify --quiet "refs/remotes/origin/$base" && ref="origin/$base"

cur=$(git branch --show-current)
[ -z "$cur" ] && cur="DETACHED@$(git rev-parse --short HEAD 2>/dev/null)"
echo "== branch:  $cur   base: $ref"
# host name only: a remote URL can carry a token
url=$(git remote get-url origin 2>/dev/null)
case "$url" in
  "") host="(no remote)" ;;
  *://*|*@*:*) host=$(printf '%s' "$url" | sed -E 's#^[a-z+]+://##; s#^[^/]*@##; s#[:/].*##') ;;
  *) host="(local path)" ;;
esac
top=$(git rev-parse --show-toplevel)
tracker=$(grep -hsiE '^[-*] *tasks:' "$top/CLAUDE.md" "$top/AGENTS.md" | head -1 | sed -E 's/^[-*] *[Tt]asks: *//' | cut -c1-120)
echo "== remote host: $host   tasks: ${tracker:-not declared (SKILL.md, \"Where tasks live\")}"
list=$(git ls-files --full-name -- ':/TASKS.md' ':/**/TASKS.md' | head -1); long=0
[ -n "$list" ] && [ -f "$top/$list" ] && long=$(wc -l < "$top/$list" | tr -d ' ')
if [ -z "$tracker" ]; then [ -n "$list" ] && echo "   $list exists ($long lines): references/moving-from-tasks-md.md"
elif printf '%s' "$tracker" | grep -qi '^`*TASKS\.md' && [ "$long" -gt 50 ]; then
  echo "!! $list has $long lines; it is for open tasks, one line each (references/moving-from-tasks-md.md)"
fi
git rev-parse --verify HEAD >/dev/null 2>&1 || { echo "(no commits yet)"; git status -s; exit 0; }

for s in MERGE_HEAD REBASE_HEAD CHERRY_PICK_HEAD; do
  git rev-parse -q --verify "$s" >/dev/null && echo "!! operation in progress: $s"
done
[ -d "$(git rev-parse --git-path rebase-merge)" ] || [ -d "$(git rev-parse --git-path rebase-apply)" ] && echo "!! rebase in progress"

echo; echo "== $base vs origin/$base"
if [ "$ref" = "origin/$base" ] && git show-ref --verify --quiet "refs/heads/$base"; then
  read -r ahead behind < <(git rev-list --left-right --count "$base...origin/$base")
  echo "ahead $ahead, behind $behind"
  [ "$ahead" -gt 0 ] && echo "!! local $base has $ahead commit(s) that origin/$base lacks: move them to a task branch (references/git.md, \"Committed on main\")"
  [ "$behind" -gt 0 ] && echo "   behind is fine: git switch $base && git pull --ff-only"
elif [ "$ref" = "origin/$base" ]; then echo "no local $base (fine: branch from origin/$base)"
else echo "no origin/$base: a local-only repo (references/git.md, \"No remote\")"; fi

hooks="$(git rev-parse --git-path hooks)"
if grep -qs 'dz-protect-main' "$hooks/reference-transaction"; then echo "hooks: protect-main installed"
elif grep -qs 'dz-protect-main' "$hooks/pre-commit"; then echo "hooks: protect-main OUTDATED, misses cherry-pick and fast-forward merges (offer: bash <skill-dir>/scripts/install_hooks.sh)"
else echo "hooks: protect-main NOT installed (offer: bash <skill-dir>/scripts/install_hooks.sh)"; fi

echo; echo "== working tree"
n=$(git status --porcelain | wc -l)
if [ "$n" -eq 0 ]; then echo "clean"; else
  echo "$n changed paths (M modified, A added, ?? untracked, etc.):"
  git status -s | head -40
  [ "$n" -gt 40 ] && echo "... ($((n-40)) more)"
  echo; echo "by top-level area (a spread across areas = likely several concerns):"
  git status --porcelain | cut -c4- | awk -F/ '{ if (NF>1) print $1"/"; else print "(root)" }' | sort | uniq -c | sort -rn
  echo; git diff --shortstat HEAD 2>/dev/null
fi

echo; echo "== worktrees"; git worktree list
echo; echo "== stashes";   git stash list | head -10; [ -z "$(git stash list)" ] && echo "none"

echo; echo "== local branches not merged into $ref"
if [ "$base" != "(unknown)" ]; then
  now=$(date +%s); live=0; merged=0
  # Tab: Git refuses it in a branch name. A commit without a date still shifts the fields, so ts can be any text.
  while IFS=$'\t' read -r b ts when subj; do
    [ "$b" = "$base" ] && continue
    if git merge-base --is-ancestor "$b" "$ref" 2>/dev/null; then
      [ "$b" != "$cur" ] && merged=$((merged + 1))
      continue
    fi
    live=$((live + 1))
    ahead=$(git rev-list --count "$ref..$b")
    # Only digits may reach $(( )): it runs commands hidden in anything else
    age=""; case "$ts" in ''|*[!0-9]*) ;; *) [ $(( (now - 10#$ts) / 86400 )) -ge 7 ] && age="   !! older than a week" ;; esac
    printf '%-40s +%-3s %-14s %s%s\n' "$b" "$ahead" "$when" "$subj" "$age"
  done < <(git for-each-ref --format='%(refname:short)%09%(committerdate:unix)%09%(committerdate:relative)%09%(subject)' refs/heads)
  [ "$live" -eq 0 ] && echo "none"
  [ "$live" -gt 3 ] && echo "!! $live live branches (limit about 3): finish, split or delete some"
  [ "$merged" -gt 0 ] && echo "$merged merged branch(es) not deleted: git branch --merged $ref"
fi
echo; echo "== last tag: $(git describe --tags --abbrev=0 2>/dev/null || echo none)"
