#!/usr/bin/env python3
"""Cross-check ROADMAP.md against TASKS.md. Read-only.

Usage: roadmap_check.py [project-dir]
Exit code: 0 = consistent, 1 = errors found, 2 = TASKS.md missing.
"""
import re
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
tasks_f, road_f = root / "TASKS.md", root / "ROADMAP.md"

if not tasks_f.exists():
    print("TASKS.md not found (create it first: see git-workflow-style-guide)")
    sys.exit(2)

ID = r"[A-Z][A-Z0-9]*-\d+"

# --- TASKS.md: id -> done?  Checkbox lines with a bolded ID, plus plain "- ID ..." lines
# under a heading containing "done" (counted as done). Duplicate IDs are errors. ---
tasks = {}
dupes = []
in_done = False
for line in tasks_f.read_text(encoding="utf-8").splitlines():
    if line.startswith("#"):
        in_done = "done" in line.lower()
        continue
    m = re.match(rf"\s*-\s*\[([ xX])\]\s*\*\*({ID})\*\*", line)
    if m:  # a task definition
        if m.group(2) in tasks:
            dupes.append(m.group(2))
        tasks[m.group(2)] = m.group(1).lower() == "x"
        continue
    m = in_done and re.match(rf"\s*-\s*\*{{0,2}}({ID})\*{{0,2}}(\s|$)", line)
    if m:  # a note in a Done section: marks the task done
        tasks[m.group(1)] = True

# --- ROADMAP.md ---
milestones = []   # dicts: name, status, target, scope[list], line
backlog = []
if road_f.exists():
    cur, sub = None, None
    for line in road_f.read_text(encoding="utf-8").splitlines():
        h2 = re.match(r"##\s+(.*)", line)
        h3 = re.match(r"###\s+(.*)", line)
        if h2 and not line.startswith("###"):
            title = h2.group(1).strip()
            sub = None
            if title.lower().startswith("backlog"):
                cur, sub = "BACKLOG", "scope"
            else:
                cur = {"name": title, "status": "planned", "target": "none", "scope": []}
                milestones.append(cur)
            continue
        if h3 and cur:
            sub = "scope" if h3.group(1).strip().lower() == "scope" else "other"
            continue
        if cur is None:
            continue
        if cur != "BACKLOG":
            s = re.match(r"\s*Status:\s*(\w+)", line)
            t = re.match(r"\s*Target:\s*([^<\n]+)", line)
            if s: cur["status"] = s.group(1).lower()
            if t: cur["target"] = t.group(1).strip()
        if sub == "scope" and re.match(r"\s*-\s", line):
            m = re.match(rf"\s*-\s*\**({ID})", line)
            if m:
                (backlog if cur == "BACKLOG" else cur["scope"]).append(m.group(1))

errors, warns = [], []
for d in sorted(set(dupes)):
    errors.append(f"{d} is defined more than once in TASKS.md")
seen = {}
for ms in milestones:
    for i in ms["scope"]:
        seen.setdefault(i, []).append(ms["name"])
for i in backlog:
    seen.setdefault(i, []).append("Backlog")

for i, where in seen.items():
    if i not in tasks:
        errors.append(f"{i} is in ROADMAP ({where[0]}) but not in TASKS.md")
    if len(where) > 1:
        errors.append(f"{i} appears in multiple places: {', '.join(where)}")

if not road_f.exists():
    print("No ROADMAP.md yet.")
else:
    actives = [m for m in milestones if m["status"] == "active"]
    if len(actives) > 1:
        errors.append("more than one active milestone: " + ", ".join(m["name"] for m in actives))
    for m in milestones:
        if m["status"] not in ("planned", "active", "released"):
            errors.append(f"{m['name']}: unknown Status '{m['status']}'")

    print("MILESTONES")
    for m in milestones:
        ids = m["scope"]
        done = [i for i in ids if tasks.get(i)]
        open_ = [i for i in ids if i in tasks and not tasks[i]]
        pct = f"{100 * len(done) // len(ids)}%" if ids else "n/a"
        if m["status"] == "released" and open_:
            errors.append(f"{m['name']} is released but has open tasks: {', '.join(open_)}")
        if m["status"] == "active" and ids and not open_ and all(i in tasks for i in ids):
            verdict = "  >> all tasks done: confirm Goal, then tag"
        else:
            verdict = ""
        if m["status"] != "released" and len(ids) > 10:
            warns.append(f"{m['name']}: {len(ids)} tasks in scope - consider splitting")
        if m["status"] == "active" and not ids:
            warns.append(f"{m['name']} is active with empty scope")
        print(f"  [{m['status']:<8}] {m['name']}  target={m['target']}  "
              f"{len(done)}/{len(ids)} done ({pct}){verdict}")
        if open_ and m["status"] == "active":
            print(f"             open: {', '.join(open_)}")

# --- unscheduled open work ---
unsched = [i for i, d in tasks.items() if not d and i not in seen]
print(f"\nUNSCHEDULED open tasks ({len(unsched)}): "
      f"{', '.join(unsched) if unsched else 'none'}")
if unsched and road_f.exists():
    warns.append("open tasks not in any milestone or Backlog (decide: schedule or backlog)")

for w in warns: print("warn:  " + w)
for e in errors: print("ERROR: " + e)
if not errors and road_f.exists(): print("\nOK: roadmap and tasks are consistent")
sys.exit(1 if errors else 0)
