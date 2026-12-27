#!/usr/bin/env python3
"""Film the real app on Android, from the steps in VIDEO/scenes.py.

    film.py VIDEO --look                   what is on the screen now, by name: for writing the steps
    film.py VIDEO --rehearse               go through every step without filming; stops at the first problem
    film.py VIDEO                          film everything
    film.py VIDEO --only pay,receipt       film these scenes; the steps before them are done quickly, not filmed
    film.py VIDEO --from pay [--rehearse]  go on from the screen as it is now, after a problem
    film.py VIDEO --to pay                 stop after this scene
    film.py VIDEO --clean                  run clean_up() of scenes.py: remove what the filming made in the app
    film.py VIDEO --restore                put the device's screen size and status bar back, after a stop

It uses the running emulator. For a real phone, name it with --device SERIAL, after its owner agreed.
Every tap finds its target by the name on the screen, and is logged with its place and time, so that build_page.py can
draw a circle exactly there. Needs adb, and Python's uiautomator2, which puts a small helper app on the device.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import runpy
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path

SIZE, DENSITY = (1080, 2400), 420               # an emulator films at this size: sharp, and the shape of today's phones
REMOTE, LIMIT = "/sdcard/tutorial.mp4", 175     # screenrecord stops by itself at 180 s
SCENES, APPS, CLEAN = [], {}, []
state = {"filming": False, "device": None, "reader": None}


# --- for scenes.py ---

def app(who, package, ready):
    """One installed copy of the app per person in the story. [ready]: a name its first page shows."""
    APPS[who] = (package, ready)


def scene(part, opens=None):
    """A step of the path. The scenes of one part share a recording. [opens]: whose app the part starts by opening."""
    def add(f):
        SCENES.append((part, opens, f))
        return f
    return add


def clean_up(f):
    CLEAN.append(f)
    return f


def rest(s):
    """A pause for the viewer. Skipped when nobody watches."""
    if state["filming"]:
        time.sleep(s)


def env(name):
    """A value from the environment, or from the .env beside the videos. Never print it."""
    if name in os.environ:
        return os.environ[name]
    for folder in (state["video"], state["video"].parent):
        if (folder / ".env").is_file():
            for line in (folder / ".env").read_text(encoding="utf-8-sig").splitlines():
                key, _, value = line.partition("=")
                if key.strip() == name and value.strip():
                    return value.strip().strip("\"'")
    raise SystemExit(f"{name} is not set: put it in {state['video'].parent / '.env'}")


# --- the device ---

def adb(*args):
    return subprocess.run([state["adb"], "-s", state["device"], *args], capture_output=True).stdout


def shell(command):
    return adb("shell", command).decode("utf-8", "replace")


def uptime():
    return float(shell("cat /proc/uptime").split()[0])


def find_adb():
    exe = "adb.exe" if os.name == "nt" else "adb"
    homes = [os.environ.get("ANDROID_HOME"), os.environ.get("ANDROID_SDK_ROOT"), "~/Library/Android/sdk", "~/Android/Sdk"]
    if os.environ.get("LOCALAPPDATA"):
        homes.append(os.environ["LOCALAPPDATA"] + "/Android/Sdk")
    places = [Path(h).expanduser() / "platform-tools" / exe for h in homes if h]
    found = shutil.which("adb") or next((str(p) for p in places if p.is_file()), None)
    return found or sys.exit("adb was not found: install Android's platform tools, or set ANDROID_HOME")


def choose_device(listed, wanted=None):
    """The device to use, from what "adb devices" prints. Never a real phone that nobody named."""
    ready = [line.split()[0] for line in listed.splitlines()[1:] if line.split()[1:2] == ["device"]]
    there = f"Connected: {', '.join(ready) or 'nothing'}"
    if wanted:
        if wanted not in ready:
            raise SystemExit(f"{wanted} is not connected. {there}")
        return wanted
    emulators = [d for d in ready if d.startswith("emulator-")]
    if len(emulators) != 1:
        raise SystemExit(f"{len(emulators)} emulators are running. Start one, or name the device with --device. {there}")
    return emulators[0]


def dress(on):
    """A quiet status bar, and on an emulator a sharp screen. [on]=False puts everything back."""
    demo = "am broadcast -a com.android.systemui.demo -e command "
    emulator = state["device"].startswith("emulator-")
    if not on:
        shell(f"{demo}exit; settings delete global sysui_demo_allowed" + ("; wm size reset; wm density reset" if emulator else ""))
        return
    if emulator and (screen_size() != list(SIZE) or not shell("wm density").strip().endswith(f" {DENSITY}")):
        shell(f"wm size {SIZE[0]}x{SIZE[1]}; wm density {DENSITY}")
        time.sleep(4)  # Android draws a new status bar now, which would not know that it has to be quiet
    shell("settings put global sysui_demo_allowed 1")
    for _ in range(5):  # Android ignores this while its status bar is still starting, and doesn't say so
        time.sleep(1)
        for c in ("enter", "clock -e hhmm 0930", "battery -e level 100 -e plugged false", "notifications -e visible false",
                  "network -e wifi show -e level 4 -e fully true -e mobile hide"):
            shell(demo + c)
        time.sleep(1)
        if any(re.match(r"0?9:30\b", name) for name in phone.names()):
            return
    print("look at this: the status bar may still show the real time and notifications")


def screen_size():
    return [int(v) for v in re.findall(r"(\d+)x(\d+)", shell("wm size"))[-1]]


def parse_nodes(xml):
    """[(name, (left, top, right, bottom), kind)] of everything on the screen. Line breaks in a name become |."""
    found = []
    for node in re.findall(r"<node[^>]*>", xml):
        def get(key):
            m = re.search(rf' {key}="([^"]*)"', node)
            return html.unescape(m[1]).replace("\n", "|") if m else ""
        box = tuple(int(v) for v in re.findall(r"\d+", get("bounds")))
        if len(box) == 4:
            name = get("content-desc") or get("tooltip-text") or get("text") or get("hint")
            found.append((name, box, get("class").split(".")[-1]))
    return found


def frame_times(data):
    """When each frame was shown, in seconds since the device started: Android's screenrecord saves it in the file."""
    at = data.find(b"#VV1NSC0PET1ME2#")
    if at < 0:
        raise SystemExit("the recording holds no frame times, so the taps can't be placed. Film on a newer Android")
    count = struct.unpack_from("<I", data, at + 28)[0]
    return [v / 1e9 for v in struct.unpack_from(f"<{count}Q", data, at + 32)]


def save_logs(file, frames, events, scenes, screen):
    """One log for each scene of a recording, with its times counted from the first frame."""
    zero, end = frames[0], frames[-1] - frames[0]
    events = [{**e, "t": round(e["t"] - zero, 3)} for e in events]
    for name, (a, b) in scenes.items():
        a, b = round(max(a - zero, 0), 3), round(b - zero, 3)
        if a > end or any(end < e["t"] <= b for e in events):
            raise SystemExit(f"{file.name} ends before {name} does: a part can be {LIMIT} s long. Split it into two parts")
        log = {"file": file.name, "screen": screen, "start": a, "end": round(min(b, end), 3),
               "events": [e for e in events if a <= e["t"] <= b]}
        (file.parent / f"{name}.json").write_text(json.dumps(log, indent=1), encoding="utf-8")


class Phone:
    def __init__(self):
        self.events, self.scenes, self._rec = [], {}, None

    # Looking
    def nodes(self):
        """A reader that stays running answers in 0.1 s; starting Android's own for every look takes over 2 s."""
        if state["reader"] is None:
            try:
                import uiautomator2
            except ImportError:
                raise SystemExit("uiautomator2 is missing: python3 -m pip install uiautomator2")
            state["reader"] = uiautomator2.connect(state["device"])
        for _ in range(3):
            try:
                return parse_nodes(state["reader"].dump_hierarchy())
            except Exception as e:
                problem = e
                time.sleep(.5)
        raise SystemExit(f"the screen cannot be read: {problem}")

    def names(self):
        return [d for d, _, _ in self.nodes() if d]

    def boxes(self, name, kind=None):
        """Every box with this name or, when there is none, whose name starts with it."""
        found = [n for n in self.nodes() if kind in (None, n[2])]
        return [b for d, b, _ in found if d == name] or [b for d, b, _ in found if d.startswith(name)]

    def field(self, n=0):
        """The box of the n-th text field on the screen."""
        return [b for _, b, c in self.nodes() if c == "EditText"][n]

    def wait(self, name, timeout=60):
        """The box of [name], once the screen shows it."""
        end = time.time() + timeout
        while time.time() < end:
            found = self.boxes(name)
            if found:
                return found[0]
            time.sleep(.1)
        raise SystemExit(f'"{name}" did not show within {timeout} s')

    def gone(self, name, timeout=60):
        end = time.time() + timeout
        while name in self.names():
            if time.time() > end:
                raise SystemExit(f'"{name}" is still there after {timeout} s')
            time.sleep(.1)

    def settle(self, quiet=.6, timeout=12):
        """Waits until nothing changes for [quiet] seconds."""
        last, since, end = None, time.time(), time.time() + timeout
        while time.time() < end and time.time() - since < quiet:
            now = self.nodes()
            if now != last:
                last, since = now, time.time()
            time.sleep(.05)

    # Touching
    def tap(self, name, timeout=60):
        """Taps [name] once it stands still: a page that slides in moves its buttons under the finger."""
        box, same = self.wait(name, timeout), 0
        while same < 3:
            time.sleep(.08)
            last, box = box, self.wait(name, timeout)
            same = same + 1 if box == last else 0
        self.tap_box(box, name)

    def tap_box(self, box, label):
        x, y = (box[0] + box[2]) // 2, (box[1] + box[3]) // 2
        done = float(shell(f"input tap {x} {y}; cat /proc/uptime").split()[0])
        self.events.append({"t": done - .05, "kind": "tap", "label": label, "x": x, "y": y})

    def drag(self, start, end, ms, label):
        """The first pixels only start a drag, so the thing lands a little short: see references/filming.md."""
        done = float(shell(f"input swipe {start[0]} {start[1]} {end[0]} {end[1]} {ms}; cat /proc/uptime").split()[0])
        self.events.append({"t": done - ms / 1000, "kind": "drag", "label": label})

    def draw(self, points, label, step=.012):
        """One stroke of the finger through [points]."""
        self.nodes()
        start = uptime()
        state["reader"].swipe_points(points, step)
        self.events.append({"t": start, "kind": "draw", "label": label})

    def type(self, text, label):
        """Types letter by letter, as someone would. The log keeps [label], never the text."""
        if not text.isascii():
            raise SystemExit(f"{label}: Android's input command types plain letters, digits and signs only")
        start = uptime()
        shell("".join("input text " + ("%s" if c == " " else "'" + c.replace("'", "'\\''") + "'") + "; " for c in text))
        self.events.append({"t": start, "kind": "type", "label": label})

    def back(self):
        shell("input keyevent 4")

    # Recording
    def record(self):
        self.events, self.scenes = [], {}
        shell(f"rm -f {REMOTE}")
        command = f"screenrecord --bit-rate 20000000 --time-limit {LIMIT} {REMOTE}"
        self._rec = subprocess.Popen([state["adb"], "-s", state["device"], "shell", command])
        time.sleep(1.2)

    def stop(self, file):
        time.sleep(.6)
        shell("pkill -INT screenrecord")
        self._rec.wait(20)
        adb("pull", REMOTE, str(file))
        shell(f"rm -f {REMOTE}")
        save_logs(file, frame_times(file.read_bytes()), self.events, self.scenes, screen_size())


phone = Phone()


def open_app(who):
    if who not in APPS:
        raise SystemExit(f'scenes.py names no app("{who}", ...)')
    package, ready = APPS[who]
    if f"package:{package}" not in shell(f"pm list packages {package}").split():
        raise SystemExit(f"{package} is not installed on {state['device']}")
    shell(f"am force-stop {package}")
    shell(f"monkey -p {package} -c android.intent.category.LAUNCHER 1")
    phone.wait(ready)
    phone.settle(1.5)


# --- the run ---

def pick(names, only=(), first=None, last=None):
    """The scenes to go through: from [first], up to [last] or the last one to film."""
    for n in [*only, *filter(None, (first, last))]:
        if n not in names:
            raise SystemExit(f"no scene {n}. There is: {', '.join(names)}")
    stop = last or (max(only, key=names.index) if only else names[-1])
    return names[names.index(first) if first else 0:names.index(stop) + 1]


def run(video, args):
    started, only = time.time(), [n for n in args.only.split(",") if n]
    steps = {f.__name__: (part, opens, f) for part, opens, f in SCENES}
    todo, part = pick(list(steps), only, args.first, args.to), None
    (video / "recordings").mkdir(exist_ok=True)

    def finish():
        if state["filming"]:
            rest(1.2)
            state["filming"] = False
            phone.stop(video / "recordings" / ("_".join(["part", part, *(phone.scenes if only else [])]) + ".mp4"))

    for name in todo:
        this, opens, f = steps[name]
        want = not args.rehearse and (not only or name in only)
        t = time.time()
        try:
            if this != part or want != state["filming"]:
                finish()
                if this != part and opens and not (part is None and args.first):
                    open_app(opens)
                part = this
                if want:
                    phone.record()
                    state["filming"] = True
            t, up = time.time(), uptime()
            f()
        except BaseException as problem:
            if state["filming"]:
                shell("pkill -INT screenrecord")
            print(f"STOPPED in {name}: {type(problem).__name__}: {problem}\non the screen: {phone.names()[:40]}\n"
                  f"The screen is left as it was. Correct scenes.py and go on with --from {name}, or put it back with --restore.")
            return 1
        rest(.8)
        if state["filming"]:
            phone.scenes[name] = (up, uptime())
        print(f"{name:16}{time.time() - t:5.1f} s" + ("  filmed" if state["filming"] else ""), flush=True)
    finish()
    print(f"all {time.time() - started:.0f} s")
    return 0


def main():
    arg = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    arg.add_argument("video", type=Path)
    arg.add_argument("--device")
    arg.add_argument("--only", default="")
    arg.add_argument("--from", dest="first")
    arg.add_argument("--to")
    for flag in ("look", "rehearse", "clean", "restore"):
        arg.add_argument(f"--{flag}", action="store_true")
    args = arg.parse_args()
    video = args.video.resolve()
    if not (video / "scenes.py").is_file():
        raise SystemExit(f"no scenes.py in {video}")
    state.update(video=video, adb=find_adb())
    listed = subprocess.run([state["adb"], "devices"], capture_output=True, text=True).stdout
    state["device"] = choose_device(listed, args.device)
    if args.restore:
        return dress(False)
    if args.look:
        for name, box, kind in phone.nodes():
            if name or kind == "EditText":
                print(f"{kind:14}{str(box):28}{re.sub(r'[^ |]+@[^ |]+', '<email>', name)}")
        return 0
    runpy.run_path(str(video / "scenes.py"))
    if args.clean:
        for f in CLEAN:
            f()
        if not CLEAN:
            print("scenes.py has no clean_up: remove by hand what the filming made")
        return 0
    if not SCENES:
        raise SystemExit("scenes.py has no @scene")
    dress(True)
    stopped = run(video, args)
    if not stopped:
        dress(False)
    return stopped


if __name__ == "__main__":
    sys.modules["film"] = sys.modules["__main__"]  # so that scenes.py gets this module, not a second copy
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
