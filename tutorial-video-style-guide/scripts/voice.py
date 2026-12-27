#!/usr/bin/env python3
"""Speak every line of a plan: voice.py VIDEO_FOLDER

Makes voice/<scene id>.wav with HyperFrames' local voice (Kokoro). The text is not sent anywhere; the first run downloads
the voice model. Only new or changed lines are made again. With "voice": "files" in the plan it makes nothing, and checks
that a person's recordings are there.
"""
import hashlib
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # "python3 -I" leaves it out
from common import QUIET, load_plan, seconds, tool  # noqa: E402


def main(video):
    video = Path(video).resolve()
    plan, folder, total, missing = load_plan(video), video / "voice", 0, []
    folder.mkdir(exist_ok=True)
    for s in plan["scenes"]:
        wav, mark = folder / f"{s['id']}.wav", folder / f"{s['id']}.wav.key"
        key = hashlib.sha1((plan["voice"] + s["say"]).encode()).hexdigest()
        if plan["voice"] == "files":
            if not wav.is_file():
                missing.append(f"{wav.name}: {s['say']}")
                continue
        elif not (wav.is_file() and mark.is_file() and mark.read_text() == key):
            text = folder / "line.txt"  # a file, so that no shell reads the quotes in a sentence
            text.write_text(s["say"], encoding="utf-8")
            done = subprocess.run([tool("npx"), "hyperframes", "tts", "--text-file", str(text), "--voice", plan["voice"], "--output", str(wav)],
                                  cwd=video, env={**os.environ, **QUIET}, capture_output=True, text=True, encoding="utf-8", errors="replace")
            text.unlink()
            if done.returncode or not wav.is_file():
                raise SystemExit(f"no voice for {s['id']}:\n{(done.stdout + done.stderr).strip()[-800:]}")
            mark.write_text(key)
        long = seconds(wav)
        total += long
        print(f"{s['id']:16}{long:5.1f} s")
    if missing:
        raise SystemExit("still to record, in voice/:\n  " + "\n  ".join(missing))
    print(f"{'all':16}{total:5.1f} s of talking")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] in ("-h", "--help"):
        sys.exit(__doc__)
    main(sys.argv[1])
