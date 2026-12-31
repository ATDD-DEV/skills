#!/usr/bin/env bash
# Check a changelog against changelog-style-guide. Read-only.
# Usage: changelog_check.sh [FILE] [--all] [--max-words N]
#   FILE          default CHANGELOG.md
#   --all         check every entry, not only the newest (older entries are history: read, don't rewrite).
#                 Secrets are looked for in the whole file either way. Known token formats only: silence is not proof.
#   --max-words   longest bullet that passes without a warning (default 60; the style aims for 40)
# Prints "ERROR line: ..." and "warn line: ...". Exit 0 = no errors, 1 = errors, 2 = no file or no entries, 64 = usage.
set -u
file="CHANGELOG.md"; all=0; max=60
while [ $# -gt 0 ]; do
  case "$1" in
    --all) all=1 ;;
    --max-words) max="${2:-}"; [[ "$max" =~ ^[0-9]+$ ]] || { echo "--max-words needs a number" >&2; exit 64; }; shift ;;
    -*) echo "usage: changelog_check.sh [FILE] [--all] [--max-words N]" >&2; exit 64 ;;
    *) file="$1" ;;
  esac
  shift
done
[ -f "$file" ] || { echo "no such file: $file" >&2; exit 2; }

# plain awk only (no gawk extensions, no {n} in patterns): macOS and older Debian ship other awks
awk -v all="$all" -v max="$max" '
function say(kind, line, text) { printf "%-5s %d: %s\n", kind, line, text; if (kind == "ERROR") errors++; else warns++ }
function end_bullet(   n, w) {
  if (!bline) return
  n = split(btext, w)                           # default splitting ignores spaces at the ends
  if (checked && n > max) say("warn", bline, n " words in one bullet (over " max "): keep the first sentence, move the rest to the docs")
  if (checked && btext ~ /^\*\*Breaking/ && tolower(section) !~ /^breaking/)
    say("ERROR", bline, "a breaking change under \"" section "\": move it to \"Breaking changes\"")
  if (checked) { bullets++; words += n }
  bline = 0; btext = ""
}
function end_section() {
  end_bullet()
  if (checked && sline && !content) say("warn", sline, "empty section \"" section "\"")
  sline = 0; section = ""; content = 0
}
function number(h,   v) {                      # "[v1.2.3] - date" -> "1.2.3"; "" when the heading is not a version
  v = h; sub(/^\[/, "", v); sub(/^v/, "", v)
  if (v !~ /^[0-9]+\.[0-9]+/) return ""
  match(v, /^[0-9]+(\.[0-9]+)+/); return substr(v, 1, RLENGTH)
}
function below(a, b,   x, y, i, n, m) {         # a < b, by number
  n = split(a, x, "."); m = split(b, y, "."); if (m > n) n = m
  for (i = 1; i <= n; i++) { if (x[i] + 0 < y[i] + 0) return 1; if (x[i] + 0 > y[i] + 0) return 0 }
  return 0
}
{ sub(/\r$/, "") }
# These two come before every rule that skips a line, so code blocks and headings are scanned too. A secret is reported
# in any entry, old ones included: it is just as public there.
/(AKIA[0-9A-Z][0-9A-Z][0-9A-Z][0-9A-Z]|gh[pousr]_[A-Za-z0-9][A-Za-z0-9][A-Za-z0-9][A-Za-z0-9][A-Za-z0-9][A-Za-z0-9]|glpat-[A-Za-z0-9][A-Za-z0-9][A-Za-z0-9][A-Za-z0-9][A-Za-z0-9][A-Za-z0-9]|-----BEGIN [A-Z ]*PRIVATE KEY)/ { say("ERROR", NR, "looks like a secret") }
entries && checked && /[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z][A-Za-z]+/ && !/@example\.(com|org|net)/ { say("warn", NR, "looks like an email address") }
{ t = $0; sub(/^[ \t]+/, "", t) }
t ~ /^(```|~~~)/ {                             # a code block ends only at the same marker, at least as long
  c = substr(t, 1, 1); n = 0; while (substr(t, n + 1, 1) == c) n++
  rest = substr(t, n + 1)
  if (!fence && !(c == "`" && index(rest, "`"))) { fence = NR; fchar = c; flen = n; content = 1; next }
  if (fence && c == fchar && n >= flen && rest ~ /^[ \t]*$/) { fence = 0; next }
}
fence { if (bline) btext = btext " " $0; content = 1; next }
/^## / {
  end_section(); entries++; checked = (all || entries == 1)
  title = substr($0, 4); v = number(title)
  if (v == "" && tolower(title) !~ /unreleased/ && checked) say("warn", NR, "heading \"" title "\" is neither a version nor Unreleased")
  if (tolower(title) ~ /unreleased/ && entries > 1) say("ERROR", NR, "Unreleased must be the first entry")
  id = title; sub(/^\[/, "", id); sub(/[] \t].*$/, "", id)
  if (v != "") {
    if (id in seen) say("ERROR", NR, id " has two entries (also line " seen[id] ")")
    else if (prev != "" && below(prev, v)) say("ERROR", NR, id " is below an older version: newest goes first")
    seen[id] = NR; prev = v
  }
  split("", insection); sections = 0; next
}
/^### / {
  end_section(); section = substr($0, 5); sline = NR
  if (checked && (tolower(section) in insection)) say("warn", NR, "section \"" section "\" appears twice in this entry")
  if (checked && tolower(section) ~ /^breaking/ && sections > 0) say("warn", NR, "\"Breaking changes\" goes first")
  insection[tolower(section)] = 1; sections++; next
}
/^[-*] / { end_bullet(); bline = NR; btext = substr($0, 3); content = 1; next }
/^[ \t]*$/ { next }
/^[ \t]/ { if (bline) { t = $0; sub(/^[ \t]+/, "", t); btext = btext " " t }; content = 1; next }
{ if (bline) btext = btext " " $0; content = 1 }
END {
  end_section()
  if (fence) say("ERROR", fence, "this code block is never closed, so what follows was not checked")
  if (!entries) { print "no \"## \" entries found"; exit 2 }
  printf "%s: %d bullets, %d words, %d errors, %d warnings\n", (all ? entries " entries" : "newest entry"), bullets, words, errors, warns
  exit (errors > 0)
}' "$file"
