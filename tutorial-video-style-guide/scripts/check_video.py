#!/usr/bin/env python3
"""Check a finished MP4 against its page: check_video.py VIDEO

Decodes it to the end, and compares its size, frame rate, length and sound with what the page asks for. It can't see or
hear: whether the picture is right and private is for the sheets (export_mp4.mjs --sheet), and the voice for a person.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # "python3 -I" leaves it out
from common import load_plan, output  # noqa: E402


def problems_of(info, length, loudest, black):
    kinds, found = {s["codec_type"]: s for s in info["streams"]}, []
    picture, long = kinds.get("video"), float(info["format"]["duration"])
    if not picture:
        return ["there is no picture"]
    if (picture["width"], picture["height"]) != (1920, 1080):
        found.append(f"it is {picture['width']}x{picture['height']}, not 1920x1080")
    a, b = map(int, picture["avg_frame_rate"].split("/"))
    if not b or abs(a / b - 30) > 0.1:
        found.append(f"it plays {a / b if b else 0:.1f} frames a second, not 30")
    if abs(long - length) > 0.2:
        found.append(f"it is {long:.1f} s long, the page {length:.1f} s: export it again")
    if "audio" not in kinds:
        found.append("there is no sound")
    elif loudest is None or loudest < -20:
        found.append(f"the voice is missing or very quiet (loudest: {loudest} dB)")
    return found + [f"black from {a} s to {b} s" for a, b in black]


def main(video):
    video = Path(video).resolve()
    file, page = video / "out" / f"{load_plan(video)['name']}.mp4", video / "page" / "index.html"
    if not file.is_file():
        raise SystemExit(f"no {file}: run export_mp4.mjs first")
    length = float(re.search(r'id="root"[^>]*data-duration="([0-9.]+)"', page.read_text(encoding="utf-8"))[1])
    info = json.loads(output("ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", file))
    sound = ["-af", "volumedetect"] if any(s["codec_type"] == "audio" for s in info["streams"]) else []
    log = output("ffmpeg", "-hide_banner", "-xerror", "-i", file, "-vf", "blackdetect=d=0.3:pix_th=0.05", *sound, "-f", "null", "-", errors=True)
    loud = re.search(r"max_volume: (-?[0-9.]+) dB", log)
    black = re.findall(r"black_start:([0-9.]+) black_end:([0-9.]+)", log)
    found = problems_of(info, length, float(loud[1]) if loud else None, black)
    if page.stat().st_mtime > file.stat().st_mtime:
        found.append("the page is newer than the MP4: export it again")
    for f in found:
        print("problem:", f)
    print(f"{file}: {length:.0f} s, {file.stat().st_size / 1048576:.1f} MB, " +
          (f"{len(found)} problem(s)" if found else "decodes to the end, with sound"))
    return 1 if found else 0


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] in ("-h", "--help"):
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1]))
