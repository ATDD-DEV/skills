"""What the scripts share: the plan, the tools, and measuring a file. Standard library only."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

SCENE_KEYS = {"id", "say", "title", "step", "record", "from", "to", "zoom", "skip", "beats", "fastest", "hold", "pause"}
PLAN_KEYS = {"name", "voice", "language", "look", "scenes"}
# No usage data leaves this computer.
QUIET = {"HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1", "HYPERFRAMES_SKIP_SKILLS": "1"}


def tool(name):
    """ffmpeg, ffprobe or npx: from FFMPEG, FFPROBE or NPX if set, else from the PATH."""
    found = os.environ.get(name.upper()) or shutil.which(name)
    if not found:
        raise SystemExit(f"{name} is not installed, or not on the PATH (or set {name.upper()} to its full path)")
    return found


def output(name, *args, errors=False):
    """What a tool prints. ffmpeg writes what it finds to the error stream: errors=True reads that one."""
    done = subprocess.run([tool(name), *map(str, args)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode:
        raise SystemExit(f"{name} failed: {done.stderr.strip()[-600:]}")
    return done.stderr if errors else done.stdout


def seconds(path):
    return float(output("ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path))


def load_plan(video):
    """The checked plan of a video's folder. A mistake in it stops here, with its scene's name."""
    file = Path(video) / "plan.json"
    if not file.is_file():
        raise SystemExit(f"no plan.json in {video}")
    try:
        plan = json.loads(file.read_text(encoding="utf-8"))
    except ValueError as e:
        raise SystemExit(f"{file}: {e}")
    problems = [f"unknown setting: {k}" for k in plan.keys() - PLAN_KEYS]
    problems += [f"missing: {k}" for k in ("name", "voice", "scenes") if not plan.get(k)]
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", str(plan.get("name", ""))):
        problems.append("name: small letters, digits and hyphens only, it becomes a file name")
    seen = set()
    for n, s in enumerate(plan.get("scenes") or [], 1):
        where = f"scene {s.get('id', n)}"
        problems += [f"{where}: unknown setting: {k}" for k in s.keys() - SCENE_KEYS]
        problems += [f"{where}: missing: {k}" for k in ("id", "say", "title") if not s.get(k)]
        if not re.fullmatch(r"\w+", str(s.get("id", ""))):
            problems.append(f"{where}: id: letters, digits and _ only")
        if s.get("id") in seen:
            problems.append(f"{where}: this id is used twice")
        seen.add(s.get("id"))
        s.setdefault("record", s.get("id"))
    if problems:
        raise SystemExit(f"{file}:\n  " + "\n  ".join(problems))
    return plan
