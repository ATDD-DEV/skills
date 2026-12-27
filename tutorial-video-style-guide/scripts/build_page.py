#!/usr/bin/env python3
"""Build the HyperFrames page of a video from its plan, its recordings and its voice: build_page.py VIDEO_FOLDER

Writes page/index.html, page/assets/ and out/<name>.srt. The circles are drawn from the recording's log, so one can only
appear where and when the script really tapped. Only scenes that changed are made again. references/plan.md explains the plan.
"""
from __future__ import annotations

import functools
import hashlib
import html
import json
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # "python3 -I" leaves it out
from common import load_plan, output, seconds, tool  # noqa: E402

W, H, FADE = 1920, 1080, 0.25
PHONE_H, PAD, CENTER = 960, 12, 1446    # the phone's screen, its dark edge, and where its middle is
TEXT_LEFT, TEXT_WIDTH = 130, 840
LEAD = 0.2                              # the voice starts this long after its scene
LOOK = {"background": "#f1f1f1", "ink": "#1d1f25", "muted": "#5c606b", "caption": "#1d1f25", "caption_text": "#ffffff", "fonts": {}}


# --- time ---

def pieces(still, a, b, skips=(), after=0.4, before=0.75):
    """[a, b] as [[from, to], ...] without its waits and without the parts to skip.

    A wait is a stretch where nothing on the screen moves. A little of it stays, so that the viewer can read.
    """
    breaks = [(s, e, False) for s, e in still]
    for x, y in skips:
        breaks = [(s, e, k) for s, e, k in breaks if e <= x or s >= y] + [(x, y, True)]
    out, start = [], a
    for s, e, skip in sorted(breaks):
        if e <= a or s >= b:
            continue
        s, e = max(s, a), min(e, b)
        if not skip:
            if e >= b or s <= a:
                continue
            s, e = (s + after, e - before) if e - s > after + before else ((s + e) / 2,) * 2
        if s > start:
            out.append([start, s])
        start = max(e, start)
    return out + [[start, b]] if b > start or not out else out


def sentences(text, gaps, talk):
    """[(start, end, sentence)] in a voice line, from its silences."""
    parts = [p for p in re.split(r"(?<=[.?!؟])\s+|(?<=[。！？])", text.strip()) if p]
    gaps = [g for g in gaps if g[0] > 0.3 and g[1] < talk - 0.2]
    ends, done = [], 0
    longest = sorted(sorted(gaps, key=lambda g: g[0] - g[1])[:len(parts) - 1])
    guesses = []
    for part in parts[:-1]:
        done += len(part) + 1
        guesses.append(talk * done / len(text))
    if len(longest) == len(guesses) and all(abs(g[0] - x) < talk * .2 for g, x in zip(longest, guesses)):
        ends = longest
    else:  # the longest silence near where each sentence should end
        for x in guesses:
            near = [g for g in gaps if abs(g[0] - x) < talk * .16 and (not ends or g[0] > ends[-1][1])]
            ends.append(max(near, key=lambda g: g[1] - g[0] - .25 * abs(g[0] - x)) if near else (x, x))
    return list(zip([0] + [e for _, e in ends], [s for s, _ in ends] + [talk], parts))


class Scene:
    """Where each moment of a recording lands in its scene. [log] is recordings/<name>.json."""

    def __init__(self, s, log, still, said, talk):
        self.s, self.log, self.events = s, log, [e for e in log["events"] if e["t"] >= 0]
        self.warnings = []
        begin, end = log.get("start", 0), log["end"]
        self.skips = [(self.when(x), min(self.when(y), end - .2)) for x, y in s.get("skip", [])]
        a, b = self.when(s.get("from", 0)), min(self.when(s.get("to", end - begin)), end - .1)
        if b <= a:
            raise SystemExit(f"scene {s['id']}: \"to\" comes before \"from\"")
        self.parts = [[x, y, 0.0] for x, y in pieces(still, a, b, self.skips)]
        # A scene much longer than its words plays a little faster.
        self.speed = min(max(sum(y - x for x, y, _ in self.parts) / (talk + 1.2), 1), s.get("fastest", 1.6))
        self._wait_for_words(said)
        shown = self._shown()
        self.length = max(shown + s.get("hold", 0), LEAD + talk + s.get("pause", 0.5))
        if not s.get("beats") and self.length > shown:
            for p in self.parts[:-1]:  # spread the spare time over the still moments
                p[2] += min((self.length - shown) / len(self.parts), 1.2)
        self.parts[-1][2] += self.length - self._shown()

    def when(self, point):
        """A time in the recording: seconds in the scene, or ["name of a tap", seconds after it]."""
        if isinstance(point, (int, float)):
            return self.log.get("start", 0) + point
        return self.event(point[0])["t"] + point[1]

    def event(self, label):
        for e in self.events:
            if e["label"] == label:
                return e
        raise SystemExit(f"scene {self.s['id']}: nothing named \"{label}\" was tapped. There is: {', '.join(dict.fromkeys(e['label'] for e in self.events))}")

    def out_of(self, t):
        done = 0
        for x, y, hold in self.parts:
            if t < y:
                return done + max(t - x, 0) / self.speed
            done += (y - x) / self.speed + hold
        return done

    def _shown(self):
        return sum((y - x) / self.speed + hold for x, y, hold in self.parts)

    def _wait_for_words(self, said):
        """A tap named in "beats" waits for its moment in the voice: seconds, or "2+0.3" for sentence 2."""
        for label, beat in self.s.get("beats", {}).items():
            if isinstance(beat, str):
                n, _, plus = beat.partition("+")
                if not 1 <= int(n) <= len(said):
                    raise SystemExit(f"scene {self.s['id']}: beat \"{beat}\": it says only {len(said)} sentence(s)")
                beat = LEAD + said[int(n) - 1][0] + float(plus or 0)
            t = self.event(label)["t"]
            late = beat - self.out_of(t)
            if late > 0:
                if not any(p[1] <= t for p in self.parts):  # no still moment to hold: stop the picture just before the tap
                    x, y, hold = self.parts[0]
                    stop = max(t - .4, x + .04)
                    if stop >= y:
                        continue
                    self.parts[:1] = [[x, stop, 0.0], [stop, y, hold]]
                [p for p in self.parts if p[1] <= max(t, self.parts[0][1])][-1][2] += late
            elif late < -0.4:
                self.warnings.append(f"\"{label}\" comes {-late:.1f} s after its words")

    def look_for(self, darks):
        """Warns about black moments that are still in the scene, in the words of a "skip"."""
        for a, b in darks:
            if any(max(a, x) + .1 < min(b, y) for x, y, _ in self.parts):
                start = self.log.get("start", 0)
                near = [e for e in self.events if start <= e["t"] <= a]
                one, two = ([near[-1]["label"], round(v - near[-1]["t"], 2)] if near else round(max(v - start, 0), 2) for v in (a, b))
                self.warnings.append(f'the recording is black there. To cut it: "skip": {json.dumps([[one, two]], ensure_ascii=False)}')

    def taps(self):
        a, b = self.parts[0][0], self.parts[-1][1]
        return [(n, e) for n, e in enumerate(self.log["events"])
                if e["kind"] == "tap" and a <= e["t"] <= b and not any(x <= e["t"] <= y for x, y in self.skips)]


# --- files ---

def silences(path):
    log = output("ffmpeg", "-hide_banner", "-i", path, "-af", "silencedetect=n=-38dB:d=0.12", "-f", "null", "-", errors=True)
    return list(zip([float(v) for v in re.findall(r"silence_start: (-?[0-9.]+)", log)], [float(v) for v in re.findall(r"silence_end: ([0-9.]+)", log)]))


@functools.lru_cache(None)
def stills(path):
    """The stretches where nothing moves. Kept beside the recording, because finding them is slow."""
    kept = Path(f"{path}.stills.json")
    if kept.is_file() and kept.stat().st_mtime > path.stat().st_mtime:
        return json.loads(kept.read_text())
    log = output("ffmpeg", "-hide_banner", "-i", path, "-vf", "fps=30,freezedetect=n=0.0005:d=0.5", "-an", "-f", "null", "-", errors=True)
    found = list(zip(*([float(v) for v in re.findall(f"freeze_{k}: ([0-9.]+)", log)] for k in ("start", "end"))))
    kept.write_text(json.dumps(found))
    return found


@functools.lru_cache(None)
def darks(path):
    """The stretches where the recording is black: something loads, or the app protects the page."""
    kept = Path(f"{path}.darks.json")
    if not (kept.is_file() and kept.stat().st_mtime > path.stat().st_mtime):
        log = output("ffmpeg", "-hide_banner", "-i", path, "-vf", "blackdetect=d=0.2:pix_th=0.05", "-an", "-f", "null", "-", errors=True)
        kept.write_text(json.dumps([[float(a), float(b)] for a, b in re.findall(r"black_start:([0-9.]+) black_end:([0-9.]+)", log)]))
    return json.loads(kept.read_text())


class Jobs:
    """ffmpeg commands to run together, leaving out those whose command and input did not change."""

    def __init__(self):
        self.todo = []

    def add(self, out, source, *args):
        stat = source.stat()
        key = hashlib.sha1(json.dumps([args, stat.st_mtime, stat.st_size]).encode()).hexdigest()
        mark = Path(f"{out}.key")
        if not (out.is_file() and mark.is_file() and mark.read_text() == key):
            self.todo.append((out, mark, key, [tool("ffmpeg"), "-v", "error", "-y", "-i", str(source), *args, str(out)]))

    def run(self):
        def one(job):
            out, mark, key, command = job
            mark.unlink(missing_ok=True)
            subprocess.run(command, check=True)
            mark.write_text(key)
        with ThreadPoolExecutor(4) as pool:
            list(pool.map(one, self.todo))
        return len(self.todo)


def cut(scene):
    """The ffmpeg graph that joins a scene's pieces at an even 30 frames a second, holding the last picture of each."""
    n = len(scene.parts)
    holds = [h for _, _, h in scene.parts]
    holds[-1] += FADE + .3  # it stays under the next scene while that one fades in
    graph = f"[0:v]fps=30,split={n}" + "".join(f"[i{k}]" for k in range(n)) + ";"
    for k, (x, y, _) in enumerate(scene.parts):
        graph += f"[i{k}]trim={x:.3f}:{y:.3f},setpts=(PTS-STARTPTS)/{scene.speed:.3f},fps=30,tpad=stop_mode=clone:stop_duration={holds[k]:.3f}[o{k}];"
    return graph + "".join(f"[o{k}]" for k in range(n)) + f"concat=n={n}:v=1,fps=30[v]"


def clock(s):
    ms = round(s * 1000)
    return f"{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02},{ms % 1000:03}"


def node_module(video, name):
    for folder in (video, *video.parents):
        if (folder / "node_modules" / name).is_dir():
            return folder / "node_modules" / name
    raise SystemExit(f"{name} is not installed: run npm install in the videos folder")


# --- the page ---

def main(video):
    video = Path(video).resolve()
    plan = load_plan(video)
    look = {**LOOK, **plan.get("look", {})}
    if look.keys() - LOOK.keys():
        raise SystemExit(f"look: unknown setting: {', '.join(look.keys() - LOOK.keys())}")
    assets = video / "page" / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    shutil.copy(node_module(video, "gsap") / "dist" / "gsap.min.js", assets)
    jobs, moves, captions, at, screen = Jobs(), [], [], 0.0, None
    shots, taps, words, lines, voices = [], [], [], [], []

    for i, s in enumerate(plan["scenes"]):
        record, voice = video / "recordings" / f"{s['record']}.json", video / "voice" / f"{s['id']}.wav"
        for file, how in ((record, "film it first (film.py)"), (voice, "run voice.py first")):
            if not file.is_file():
                raise SystemExit(f"scene {s['id']}: no {file.relative_to(video)}: {how}")
        log = json.loads(record.read_text(encoding="utf-8"))
        source, talk = record.parent / log["file"], seconds(voice)
        if screen not in (None, log["screen"]):
            raise SystemExit(f"scene {s['id']}: filmed at {log['screen']}, the others at {screen}. Film it again at the same size")
        screen = log["screen"]
        if screen[0] >= screen[1]:
            raise SystemExit("this layout is for an upright phone screen")
        said = sentences(s["say"], silences(voice), talk)
        scene = Scene(s, log, stills(source), said, talk)
        scene.look_for(darks(source))
        jobs.add(assets / f"scene{i}.mp4", source, "-filter_complex", cut(scene), "-map", "[v]", "-an", "-c:v", "libx264", "-preset", "veryfast",
                 "-crf", "12", "-g", "15", "-pix_fmt", "yuv420p")
        jobs.add(assets / f"voice{i}.wav", voice, "-af", "loudnorm=I=-16:TP=-1.5", "-ar", "48000")

        t, length, last = round(at, 3), scene.length, i + 1 == len(plan["scenes"])
        k = PHONE_H / screen[1]
        phone_w = round(screen[0] * k)
        shots.append(f'<video id="v{i}" class="shot" style="z-index:{i + 1}" data-start="{t}" data-duration="{length + (0 if last else FADE):.3f}" '
                     f'data-track-index="{i % 2}" src="assets/scene{i}.mp4" muted playsinline></video>')
        voices.append(f'<audio id="a{i}" data-start="{t + LEAD:.3f}" data-duration="{talk:.3f}" data-track-index="5" src="assets/voice{i}.wav"></audio>')
        step = f'<p class="step" dir="auto">{html.escape(s["step"])}</p>' if s.get("step") else ""
        words.append(f'<section id="t{i}" class="clip words" data-start="{t}" data-duration="{length:.3f}" data-track-index="3"><h1 dir="auto">{html.escape(s["title"])}</h1>{step}</section>')
        for n, (x, y, text) in enumerate(said):
            stop = said[n + 1][0] if n + 1 < len(said) else min(talk + .3, length - LEAD)
            lines.append(f'<section id="c{i}_{n}" class="clip caption" data-start="{t + LEAD + x:.3f}" data-duration="{stop - x:.3f}" data-track-index="4"><p dir="auto">{html.escape(text)}</p></section>')
            captions.append((t + LEAD + x, t + LEAD + stop, text))
        if i:
            moves.append(f'tl.fromTo("#v{i}",{{opacity:0}},{{opacity:1,duration:{FADE},ease:"none"}},{t});')
        # A title that stays does not move again: only what is new comes in.
        fresh = not i or plan["scenes"][i - 1]["title"] != s["title"]
        if fresh or step:
            moves.append(f'tl.fromTo("#t{i} > {"*" if fresh else ".step"}",{{opacity:0,x:-24}},{{opacity:1,x:0,duration:.45,stagger:.08,ease:"power3.out"}},{t + .05:.3f});')
        for n, e in scene.taps():
            when = t + scene.out_of(e["t"])
            taps.append(f'<i id="p{i}_{n}" class="tap" style="left:{e["x"] * k:.1f}px;top:{e["y"] * k:.1f}px"></i>')
            moves.append(f'tl.fromTo("#p{i}_{n}",{{opacity:0,scale:1.6}},{{opacity:1,scale:1,duration:.3,ease:"power2.out"}},{max(when - .35, 0):.3f})'
                         f'.to("#p{i}_{n}",{{opacity:0,scale:1.9,duration:.35,ease:"power1.out"}},{when + .05:.3f});')
        closest = (CENTER - TEXT_LEFT - TEXT_WIDTH) / (phone_w / 2 + PAD)
        for z in s.get("zoom", []):
            scale, x, y = z["scale"], 0, 0
            if scale > closest:
                scene.warnings.append(f"zoom {scale}: the phone covers the text above {closest:.2f}")
            if scale != 1:
                to = z["at"]
                if isinstance(to, str):
                    to = [scene.event(to)["x"], scene.event(to)["y"]]
                x, y = (phone_w / 2 - to[0] * k) * scale, (PHONE_H / 2 - to[1] * k) * scale
            when = z["when"] if isinstance(z["when"], (int, float)) else scene.out_of(scene.when(z["when"]))
            moves.append(f'tl.to("#phone",{{scale:{scale},x:{x:.1f},y:{y:.1f},duration:{z.get("time", .9)},ease:"power2.inOut"}},{max(t + when, 0):.3f});')
        print(f"{s['id']:16}{length:5.1f} s" + (f", played {scene.speed:.1f}x" if scene.speed > 1.05 else ""))
        for w in scene.warnings:
            print(f"  look at this: {w}")
        at += length

    made = jobs.run()
    faces = ""
    for weight, file in sorted(look["fonts"].items()):
        font = (video / file).resolve()
        if not font.is_file():
            raise SystemExit(f"look: no such font: {font}")
        shutil.copy(font, assets / font.name)
        faces += f'@font-face{{font-family:Video;font-weight:{weight};src:url("assets/{font.name}")}}\n'
    family = "Video,sans-serif" if faces else "sans-serif"
    n = "\n"
    (video / "page" / "index.html").write_text(f"""<!doctype html>
<html lang="{html.escape(plan.get('language', 'en'))}"><head><meta charset="UTF-8"><title>{plan['name']}</title>
<script src="assets/gsap.min.js"></script>
<style>
{faces}*{{margin:0;padding:0;box-sizing:border-box}}
html,body{{width:{W}px;height:{H}px;overflow:hidden;background:{look['background']}}}
#root{{position:relative;width:{W}px;height:{H}px;overflow:hidden;background:{look['background']};color:{look['ink']};font-family:{family}}}
#phone{{position:absolute;left:{CENTER - phone_w // 2 - PAD}px;top:{(H - PHONE_H) // 2 - PAD}px;width:{phone_w + 2 * PAD}px;height:{PHONE_H + 2 * PAD}px;background:#1d1f25;border-radius:44px;box-shadow:0 24px 60px rgba(0,0,0,.18)}}
#screen{{position:absolute;left:{PAD}px;top:{PAD}px;width:{phone_w}px;height:{PHONE_H}px;border-radius:33px;overflow:hidden;background:#fff}}
.shot{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}}
.tap{{position:absolute;z-index:500;width:52px;height:52px;margin:-26px 0 0 -26px;border-radius:50%;background:rgba(29,31,37,.28);border:3px solid #fff;box-shadow:0 0 0 2px rgba(29,31,37,.55);opacity:0}}
.words{{position:absolute;left:{TEXT_LEFT}px;top:300px;width:{TEXT_WIDTH}px;z-index:2}}
h1{{font-size:78px;line-height:1.12;font-weight:600;letter-spacing:-.02em}}
.step{{font-size:44px;font-weight:500;color:{look['muted']};margin-top:18px}}
.caption{{position:absolute;left:{TEXT_LEFT}px;bottom:120px;width:{TEXT_WIDTH}px;z-index:60}}
.caption p{{display:inline-block;background:{look['caption']};color:{look['caption_text']};font-size:34px;line-height:1.4;padding:16px 26px;border-radius:6px}}
</style></head>
<body><div id="root" data-composition-id="main" data-start="0" data-duration="{round(at, 3)}" data-width="{W}" data-height="{H}">
{n.join(words)}
<div id="phone"><div id="screen">
{n.join(shots)}
{n.join(taps)}
</div></div>
{n.join(lines)}
{n.join(voices)}
</div>
<script>
window.__timelines = window.__timelines || {{}};
const tl = gsap.timeline({{paused:true}});
{n.join(moves)}
window.__timelines["main"] = tl;
</script></body></html>
""", encoding="utf-8")
    out = video / "out"
    out.mkdir(exist_ok=True)
    (out / f"{plan['name']}.srt").write_text("".join(f"{n}\n{clock(a)} --> {clock(b)}\n{text}\n\n" for n, (a, b, text) in enumerate(captions, 1)), encoding="utf-8")
    print(f"{plan['name']}: {at:.1f} s, {made} files made, the others were still good")


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] in ("-h", "--help"):
        sys.exit(__doc__)
    main(sys.argv[1])
