#!/usr/bin/env bash
# Read-only audit of a Flutter project against flutter-style-guide. Prints grep-based counts
# (approximations, for planning and trends) with the reference file that explains each rule.
# Usage: bash audit.sh [project-root] [dir-under-root]     (defaults: . and lib)
set -euo pipefail
root=${1:-.}; dir=${2:-lib}
cd "$root"
files=$(find "$dir" -name '*.dart' | grep -vE '\.(g|freezed|mocks|gr|config)\.dart$|/_i18n/|/l10n/|/generated/' | sort)
[ -n "$files" ] || { echo "No Dart files under $root/$dir"; exit 1; }
pres=$(echo "$files" | grep -E '/(presentation|views|widgets|pages|screens|ui)/' || true)
views=$(echo "$pres" | grep -vE '/dialogs?/|/bloc/|/cubit/' || true)
c() { local list=$1 re=$2; [ -n "$list" ] || { echo 0; return; }; echo "$list" | xargs grep -hE -- "$re" 2>/dev/null | wc -l | tr -d ' '; }
row() { printf '%-58s %7s   %s\n' "$1" "$2" "$3"; }

echo "Audit of $root/$dir ($(echo "$files" | wc -l | tr -d ' ') files, generated ones skipped)"
row "Check" "Count" "Read"
row "Files over 300 lines" "$(echo "$files" | xargs wc -l | awk '$2!="total" && $1>300' | wc -l | tr -d ' ')" "code-style 1"
row "Files over 500 lines" "$(echo "$files" | xargs wc -l | awk '$2!="total" && $1>500' | wc -l | tr -d ' ')" "code-style 1"
builds=$(echo "$files" | xargs awk '
  /^ *Widget build\(BuildContext [a-z]+\) *\{/ { match($0, /^ */); ind=RLENGTH; start=FNR; inb=1; next }
  inb && $0 ~ "^ {" ind "}\\}$" { print FNR-start+1; inb=0 }' 2>/dev/null || true)
row "build methods over 60 lines" "$(echo "$builds" | awk '$1>60' | wc -l | tr -d ' ')" "code-style 1"
row "build methods over 100 lines" "$(echo "$builds" | awk '$1>100' | wc -l | tr -d ' ')" "code-style 1"
row "_buildX helper methods" "$(c "$files" 'Widget _build[A-Z][A-Za-z]*\(')" "code-style 1"
row "void ... async" "$(c "$files" '\bvoid [a-zA-Z_]+\([^)]*\)? *async\b')" "code-style 4"
row "Postfix ! in presentation (approx.)" "$(c "$pres" '[]A-Za-z0-9_)]![].;,) ]')" "code-style 3"
row "SCREAMING_CASE string constants" "$(c "$files" 'static const (String )?[A-Z][A-Z0-9]*_[A-Z0-9_]+ *= *['"'"'"]')" "code-style 2, 3"
row "dynamic outside JSON maps" "$(echo "$files" | xargs grep -hE '\bdynamic\b' 2>/dev/null | grep -vc 'String, dynamic>' || true)" "code-style 3"
row "late fields that are not final" "$(c "$files" '^ *late [A-Za-z<]' )" "code-style 3"
row "DateTime.now() calls" "$(c "$files" 'DateTime\.now\(\)')" "code-style 3"
row "logger.e calls" "$(c "$files" 'logger\.e\(')" "code-style 5"
row "  of which start with the error, no message" "$(c "$files" 'logger\.e\((e|error|err|ex|exception)\b')" "code-style 5"
row "catch blocks" "$(c "$files" '\bcatch *\(')" "code-style 5"
row "  of which catch a type (on X)" "$(c "$files" '\bon [A-Z][A-Za-z]* *(catch|\{)')" "code-style 5"
row "// MARK: and ==== banners" "$(c "$files" '^ *// *(MARK:|={4,})')" "code-style 7"
row "TODOs without an issue" "$(c "$files" 'TODO[^(]|TODO$')" "code-style 7"
row "BlocListener in presentation" "$(c "$pres" 'BlocListener<|BlocConsumer<')" "architecture 7"
row "Dialogs/sheets/routes opened in views" "$(c "$views" '\b(showDialog|showModalBottomSheet|showCupertinoDialog)\(|[A-Z][A-Za-z]*(Dialog|Sheet)\.show\(|Route\([^)]*\)\.(go|push)\(|Navigator\.(of|push|pop)')" "use-cases 1-13"
row "BuildContext in cubit/bloc files" "$(c "$(echo "$files" | grep -E '_(cubit|bloc)\.dart$' || true)" 'BuildContext')" "architecture 6"
row "MediaQuery.of(context)" "$(c "$files" 'MediaQuery\.of\(')" "engineering 7"
row "shrinkWrap: true" "$(c "$files" 'shrinkWrap: *true')" "engineering 7"
row "ListView(children:) vs builders" "$(c "$files" '\bListView\(') / $(c "$files" 'ListView\.(builder|separated)\(')" "engineering 7"
row "Opacity widgets" "$(c "$pres" '\bOpacity\(')" "engineering 7"
row "Non-directional left/right padding or align" "$(c "$pres" 'EdgeInsets\.(only\((left|right)|fromLTRB)|Alignment\.(center|top|bottom)?(Left|Right)|TextAlign\.(left|right)')" "engineering 5"
row "IconButton / tooltip:" "$(c "$pres" '\bIconButton\(') / $(c "$pres" 'tooltip:')" "engineering 6"
row "InkWell / Semantics" "$(c "$pres" '\bInkWell\(') / $(c "$pres" '\bSemantics\(')" "engineering 6"
row "fromEnvironment / Platform.environment" "$(c "$files" 'fromEnvironment|Platform\.environment')" "engineering 8"
