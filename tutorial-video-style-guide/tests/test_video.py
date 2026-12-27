"""Tests for the scripts. Run: python3 -m unittest discover -s tutorial-video-style-guide/tests

No phone, app, voice model or network: the recording is drawn by ffmpeg. Without ffmpeg those tests are skipped.
"""
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(SKILL / "scripts"))
import build_page  # noqa: E402
import check_video  # noqa: E402
import common  # noqa: E402
import film  # noqa: E402

FFMPEG = os.environ.get("FFMPEG") or shutil.which("ffmpeg")
FFPROBE = os.environ.get("FFPROBE") or shutil.which("ffprobe")


def tap(t, label, x=100, y=200):
    return {"t": t, "kind": "tap", "label": label, "x": x, "y": y}


def make_scene(s=None, events=(), still=(), said=((0, 2, "One."),), talk=2.0, end=10.0):
    return build_page.Scene({"id": "a", **(s or {})}, {"end": end, "events": list(events)}, list(still), list(said), talk)


class TestTime(unittest.TestCase):
    def test_a_wait_is_cut_but_some_of_it_stays(self):
        self.assertEqual(build_page.pieces([(2, 6)], 0, 10), [[0, 2.4], [5.25, 10]])

    def test_a_short_wait_is_split_in_its_middle_and_loses_nothing(self):
        self.assertEqual(build_page.pieces([(2, 3)], 0, 10), [[0, 2.5], [2.5, 10]])

    def test_a_still_start_or_end_is_kept(self):
        self.assertEqual(build_page.pieces([(0, 3), (8, 10)], 0, 10), [[0, 10]])

    def test_a_skip_is_left_out_whole(self):
        self.assertEqual(build_page.pieces([(4, 5)], 0, 10, [(3, 7)]), [[0, 3], [7, 10]])

    def test_a_skip_up_to_the_end_leaves_no_empty_piece(self):
        self.assertEqual(build_page.pieces([], 0, 10, [(6, 10)]), [[0, 6]])

    def test_sentences_end_at_the_silences(self):
        got = build_page.sentences("Tap Send now. Then wait here.", [(1.9, 2.3), (0.9, 1.0)], 4.2)
        self.assertEqual(got, [(0, 1.9, "Tap Send now."), (2.3, 4.2, "Then wait here.")])

    def test_sentences_without_a_silence_are_guessed_by_length(self):
        (a, b, _), (c, d, _) = build_page.sentences("Same size. Same size.", [], 4.0)
        self.assertEqual((a, d), (0, 4.0))
        self.assertAlmostEqual(b, 2.1, 1)
        self.assertEqual(b, c)

    def test_arabic_question_mark_ends_a_sentence(self):
        self.assertEqual(len(build_page.sentences("هل وصلت؟ نعم.", [], 3.0)), 2)


class TestScene(unittest.TestCase):
    def test_a_scene_is_never_shorter_than_its_words(self):
        s = make_scene({"to": 1}, talk=5.0)
        self.assertAlmostEqual(s.length, 5.7)
        self.assertAlmostEqual(sum((y - x) / s.speed + h for x, y, h in s.parts), s.length)

    def test_a_long_scene_plays_faster_up_to_its_limit(self):
        self.assertAlmostEqual(make_scene(end=60).speed, 1.6)
        self.assertAlmostEqual(make_scene({"fastest": 2.2}, end=60).speed, 2.2)

    def test_a_tap_waits_for_its_sentence(self):
        said = [(0, 3, "One."), (4, 6, "Two.")]
        s = make_scene({"beats": {"Send": "2+0.5"}}, [tap(3, "Send")], [(1, 2)], said, talk=6.0, end=5)
        self.assertAlmostEqual(s.out_of(3), 0.2 + 4 + 0.5)
        self.assertEqual(s.warnings, [])

    def test_a_tap_waits_even_when_nothing_stood_still_before_it(self):
        for t in (0.3, 3):
            s = make_scene({"beats": {"Send": 4.5}}, [tap(t, "Send")], talk=6.0, end=5)
            self.assertAlmostEqual(s.out_of(t), 4.5, 1)
            self.assertAlmostEqual(sum((y - x) / s.speed for x, y, _ in s.parts), 4.9 / s.speed)

    def test_a_tap_that_comes_too_late_is_reported(self):
        s = make_scene({"beats": {"Send": 1}}, [tap(8, "Send")], talk=8.0)
        self.assertIn("after its words", s.warnings[0])

    def test_a_wrong_name_lists_the_right_ones(self):
        with self.assertRaisesRegex(SystemExit, 'nothing named "Sent".*There is: Add, Send'):
            make_scene({"to": ["Sent", 1]}, [tap(1, "Add"), tap(2, "Send")])

    def test_a_beat_on_a_sentence_that_is_not_there(self):
        with self.assertRaisesRegex(SystemExit, "says only 1 sentence"):
            make_scene({"beats": {"Send": "3"}}, [tap(1, "Send")])

    def test_a_black_moment_is_reported_with_the_skip_that_cuts_it(self):
        s = make_scene(events=[tap(2, "Send")])
        s.look_for([(3.5, 6.0)])
        self.assertIn('"skip": [[["Send", 1.5], ["Send", 4.0]]]', s.warnings[0])
        s = make_scene({"skip": [[["Send", 1.5], ["Send", 4.0]]]}, [tap(2, "Send")])
        s.look_for([(3.5, 6.0)])
        self.assertEqual(s.warnings, [])

    def test_skipped_taps_get_no_circle(self):
        s = make_scene({"skip": [[["Wrong", -0.5], ["Wrong", 0.5]]]}, [tap(2, "Wrong"), tap(5, "Send")])
        self.assertEqual([e["label"] for _, e in s.taps()], ["Send"])


class TestPlan(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def load(self, **changes):
        scene = {"id": "a", "say": "Hi.", "title": "T", **changes.pop("scene", {})}
        (self.dir / "plan.json").write_text(json.dumps({"name": "x", "voice": "v", "scenes": [scene], **changes}), encoding="utf-8")
        return common.load_plan(self.dir)

    def test_a_scene_shows_the_recording_with_its_own_name(self):
        self.assertEqual(self.load()["scenes"][0]["record"], "a")

    def test_mistakes_are_named(self):
        for changes, message in (({"scene": {"zooom": []}}, "scene a: unknown setting: zooom"), ({"scene": {"say": ""}}, "scene a: missing: say"),
                                 ({"name": "My video"}, "name: small letters"), ({"scene": {"id": "../a"}}, "id: letters"),
                                 ({"colour": 1}, "unknown setting: colour")):
            with self.assertRaisesRegex(SystemExit, re.escape(message)):
                self.load(**changes)


class TestFilm(unittest.TestCase):
    def test_never_a_real_phone_that_nobody_named(self):
        both = "List of devices attached\nR5CT1234\tdevice\nemulator-5554\tdevice\n"
        self.assertEqual(film.choose_device(both), "emulator-5554")
        self.assertEqual(film.choose_device(both, "R5CT1234"), "R5CT1234")
        with self.assertRaisesRegex(SystemExit, "0 emulators"):
            film.choose_device("List of devices attached\nR5CT1234\tdevice\n")

    def test_a_device_that_is_not_ready_is_not_used(self):
        with self.assertRaises(SystemExit):
            film.choose_device("List of devices attached\nemulator-5554\toffline\n")

    def test_names_on_the_screen(self):
        xml = ('<node text="" content-desc="Agreement&#10;Today" class="android.view.View" bounds="[0,10][20,30]" />'
               '<node text="Tom &amp; Ann" content-desc="" class="android.widget.EditText" bounds="[1,2][3,4]" />')
        self.assertEqual(film.parse_nodes(xml), [("Agreement|Today", (0, 10, 20, 30), "View"), ("Tom & Ann", (1, 2, 3, 4), "EditText")])

    def test_which_scenes_to_go_through(self):
        names = ["a", "b", "c", "d"]
        self.assertEqual(film.pick(names), names)
        self.assertEqual(film.pick(names, only=["c", "b"]), ["a", "b", "c"])
        self.assertEqual(film.pick(names, first="b", last="c"), ["b", "c"])
        with self.assertRaisesRegex(SystemExit, "no scene x"):
            film.pick(names, only=["x"])

    def test_frame_times_in_a_recording(self):
        data = b"mp4" + b"#VV1NSC0PET1ME2#" + struct.pack("<IQ", 2, 0) + struct.pack("<IQQ", 2, 5_000_000_000, 5_500_000_000)
        self.assertEqual(film.frame_times(data), [5.0, 5.5])
        with self.assertRaisesRegex(SystemExit, "no frame times"):
            film.frame_times(b"mp4")

    def logs(self, events, scenes, frames=(100.0, 110.0)):
        with tempfile.TemporaryDirectory() as tmp:
            film.save_logs(Path(tmp) / "part.mp4", list(frames), events, scenes, [1080, 2400])
            return {f.stem: json.loads(f.read_text()) for f in Path(tmp).glob("*.json")}

    def test_each_scene_gets_its_own_taps(self):
        got = self.logs([tap(102, "Add"), tap(107, "Send")], {"a": (100.5, 105), "b": (105, 109)})
        self.assertEqual([(got[k]["start"], got[k]["end"], [e["label"] for e in got[k]["events"]]) for k in "ab"], [(0.5, 5, ["Add"]), (5, 9, ["Send"])])

    def test_a_recording_that_stopped_too_early_is_refused(self):
        with self.assertRaisesRegex(SystemExit, "ends before b does"):
            self.logs([tap(115, "Send")], {"b": (105, 118)})


class TestNewVideo(unittest.TestCase):
    def run_it(self, *args):
        return subprocess.run([sys.executable, str(SKILL / "scripts/new_video.py"), *map(str, args)], capture_output=True, text=True)

    def test_a_second_video_keeps_what_is_there(self):
        with tempfile.TemporaryDirectory() as tmp:
            videos = Path(tmp) / "videos"
            self.assertEqual(self.run_it(videos, "one").returncode, 0)
            (videos / "package.json").write_text("mine")
            self.assertEqual(self.run_it(videos, "two").returncode, 0)
            self.assertEqual((videos / "package.json").read_text(), "mine")
            self.assertEqual(common.load_plan(videos / "two")["name"], "two")
            self.assertNotEqual(self.run_it(videos, "two").returncode, 0)
            self.assertNotEqual(self.run_it(videos, "../x").returncode, 0)

    def test_recordings_and_accounts_stay_out_of_git(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "init", "-q", tmp], check=True)
            self.run_it(tmp, "one")
            private = [".env", "node_modules/x", "one/recordings/part.mp4", "one/voice/a.wav", "one/page/index.html", "one/out/one.mp4"]
            got = subprocess.run(["git", "-C", tmp, "check-ignore", *private, "one/plan.json", "one/scenes.py"], capture_output=True, text=True).stdout.split()
            self.assertEqual(got, private)


@unittest.skipUnless(FFMPEG and FFPROBE, "needs ffmpeg")
class TestBuild(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.video = Path(tmp.name).resolve() / "videos" / "demo"
        for d in ("recordings", "voice", "../node_modules/gsap/dist"):
            (self.video / d).mkdir(parents=True)
        (self.video / "../node_modules/gsap/dist/gsap.min.js").write_text("// gsap")
        # A white square moves, stands still from 2 s to 6 s, and moves again.
        self.ffmpeg("-f", "lavfi", "-i", "color=c=navy:s=108x240:r=30:d=8", "-f", "lavfi", "-i", "color=c=white:s=30x30:r=30:d=8",
                    "-filter_complex", "[0][1]overlay=x='if(lt(t,2),t*20,if(lt(t,6),40,40+(t-6)*20))':y=50", "-pix_fmt", "yuv420p", self.video / "recordings/part.mp4")
        # Two "sentences": sound, a silence, sound.
        self.ffmpeg("-f", "lavfi", "-i", "sine=f=300:d=3", "-af", "volume=0:enable='between(t,1.3,1.7)'", self.video / "voice/add.wav")
        shutil.copy(self.video / "voice/add.wav", self.video / "voice/intro.wav")
        self.log("add", events=[tap(7, "Send", 54, 120)])
        self.plan()

    def ffmpeg(self, *args):
        subprocess.run([FFMPEG, "-v", "error", "-y", *map(str, args)], check=True)

    def log(self, name, screen=(108, 240), events=()):
        (self.video / f"recordings/{name}.json").write_text(json.dumps({"file": "part.mp4", "screen": screen, "start": 0, "end": 8, "events": list(events)}))

    def plan(self, **add):
        scenes = [{"id": "intro", "say": "Here it is. It is easy.", "title": "Send <it>", "record": "add", "to": 0.4},
                  {"id": "add", "say": "Tap Send now. It is sent.", "title": "Send <it>", "step": "Now", "zoom": [{"when": ["Send", -1], "scale": 1.5, "at": "Send"}], **add}]
        (self.video / "plan.json").write_text(json.dumps({"name": "demo", "voice": "files", "scenes": scenes}))

    def build(self, code=0):
        out = subprocess.run([sys.executable, str(SKILL / "scripts/build_page.py"), str(self.video)], capture_output=True, text=True,
                             env={**os.environ, "FFMPEG": FFMPEG, "FFPROBE": FFPROBE, "PYTHONDONTWRITEBYTECODE": "1"})
        self.assertEqual(out.returncode, code, out.stdout + out.stderr)
        return out.stdout + out.stderr

    def test_the_page(self):
        self.build()
        page = (self.video / "page/index.html").read_text(encoding="utf-8")
        self.assertIn("Send &lt;it&gt;", page)
        self.assertNotIn("Send <it>", page)
        self.assertEqual(page.count('class="tap"'), 1)
        self.assertEqual(page.count('class="clip caption"'), 4)
        self.assertIn("left:216.0px;top:480.0px", page)          # the middle of the phone, where the tap was
        self.assertIn("scale:1.5,x:0.0,y:0.0", page)             # so the camera has nowhere to move
        total = float(re.search(r'id="root"[^>]*data-duration="([0-9.]+)"', page)[1])
        starts = [(float(a), float(b)) for a, b in re.findall(r'class="clip words" data-start="([0-9.]+)" data-duration="([0-9.]+)"', page)]
        self.assertAlmostEqual(sum(starts[-1]), total, 2)
        self.assertLess(total, 11)                               # the wait of 4 s is cut
        for i, (_, length) in enumerate(starts):                 # each cut film lasts until the next one covers it
            self.assertGreaterEqual(common_seconds(self.video / f"page/assets/scene{i}.mp4"), length + 0.2)
        srt = (self.video / "out/demo.srt").read_text(encoding="utf-8")
        self.assertRegex(srt, r"^1\n00:00:00,200 --> 00:00:0\d,\d{3}\nHere it is\.\n")

    def test_only_what_changed_is_made_again(self):
        self.assertIn("4 files made", self.build())
        self.assertIn("0 files made", self.build())
        self.plan(fastest=1.2, to=7.5)
        self.assertIn("1 files made", self.build())

    def test_what_is_missing_is_named(self):
        (self.video / "voice/add.wav").unlink()
        self.assertIn("run voice.py first", self.build(code=1))

    def test_a_wide_screen_is_refused(self):
        self.log("add", screen=(240, 108))
        self.assertIn("upright phone", self.build(code=1))


def common_seconds(path):
    return float(subprocess.run([FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], capture_output=True, text=True).stdout)


class TestCheck(unittest.TestCase):
    PICTURE = {"codec_type": "video", "width": 1920, "height": 1080, "avg_frame_rate": "394240/13141"}

    def info(self, *streams, long="10.05"):
        return {"streams": list(streams), "format": {"duration": long}}

    def test_a_good_video(self):
        self.assertEqual(check_video.problems_of(self.info(self.PICTURE, {"codec_type": "audio"}), 10, -2.0, []), [])

    def test_problems(self):
        sound = {"codec_type": "audio"}
        for info, loud, black, word in ((self.info(self.PICTURE), None, [], "no sound"), (self.info(self.PICTURE, sound), -91.0, [], "very quiet"),
                                        (self.info(self.PICTURE, sound, long="7"), -2.0, [], "export it again"),
                                        (self.info({**self.PICTURE, "height": 720}, sound), -2.0, [], "not 1920x1080"),
                                        (self.info(self.PICTURE, sound), -2.0, [("1", "2")], "black from 1 s")):
            self.assertIn(word, " ".join(check_video.problems_of(info, 10, loud, black)))


if __name__ == "__main__":
    unittest.main()
