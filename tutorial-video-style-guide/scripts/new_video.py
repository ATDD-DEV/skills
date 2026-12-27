#!/usr/bin/env python3
"""Start a video: new_video.py VIDEOS_FOLDER NAME

Makes VIDEOS_FOLDER with its package.json and .gitignore if they are not there yet, and VIDEOS_FOLDER/NAME with a plan.json
and a scenes.py to fill in. It never replaces a file and installs nothing.
"""
import re
import shutil
import sys
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "videos"


def main(videos, name):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name):
        raise SystemExit("the name: small letters, digits and hyphens only")
    videos = Path(videos).resolve()
    video = videos / name
    if video.exists():
        raise SystemExit(f"{video} is already there")
    video.mkdir(parents=True)
    for file, to in (("package.json", videos / "package.json"), ("gitignore", videos / ".gitignore"),
                     ("plan.json", video / "plan.json"), ("scenes.py", video / "scenes.py")):
        if to.exists():
            print(f"kept      {to}")
            continue
        shutil.copyfile(TEMPLATE / file, to)
        if file == "plan.json":
            to.write_text(to.read_text(encoding="utf-8").replace("NAME", name), encoding="utf-8")
        print(f"made      {to}")
    if not (videos / "node_modules").is_dir():
        print(f"\nstill to install: npm install, in {videos}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
