# Setting up a computer

Each script names what it misses, so run it rather than searching the computer. Say what you will install, and where, and wait
for a yes. `new_video.py` installs nothing.

| Needed | For | How |
|---|---|---|
| Node 22.19 or later | HyperFrames | then `npm install` in the videos folder: HyperFrames 0.10.69, GSAP 3.15.0, puppeteer-core |
| Google Chrome | drawing the video | the installed one is used; `CHROME_PATH` names another Chromium |
| ffmpeg and ffprobe | cutting, sound | on the `PATH`, or named by `FFMPEG` and `FFPROBE` |
| Python 3.9 or later | the scripts | `python3`; on Windows often `python` |
| `kokoro-onnx`, `soundfile` | the voice | with pip, in a virtual environment; name its Python in `HYPERFRAMES_PYTHON` |
| `uiautomator2` | reading the phone's screen | with pip, in the Python that runs `film.py` |
| Android's platform tools | the phone | `adb` on the `PATH`, or `ANDROID_HOME` |

The versions are pinned because the page was tried with those. After raising one, build an old video again and compare.

**Where the videos live:** one folder for all of them, so that they share `node_modules`. `plan.json` and `scenes.py` can be
in Git; everything else is made from them or private, and `.gitignore` leaves it out. Keep finished MP4s somewhere that is
backed up.

## The phone

An emulator, with a Google Play or Google APIs image. It needs about 4 GB of memory. `film.py` films at 1080x2400 with a
quiet status bar (9:30, full battery) and puts both back at the end. After a stop it leaves them, so that `--from` can go on;
`--restore` puts them back. A real phone keeps its own size.

Install a copy of the app with its own package id for each person in the story, sign in by hand or by script, and check that
the first page shows nothing private.

## Voices

`npx hyperframes tts --list` shows them. The voice is made on this computer; the first run downloads its model. Let the user
hear one line before making all of them.

| Language | Voices |
|---|---|
| English | `am_michael`, `am_adam`, `bm_george` (men), `af_heart`, `af_nova`, `bf_emma` (women) and others |
| French, Spanish, Japanese, Chinese | one each: `ff_siwis`, `ef_dora`, `jf_alpha`, `zf_xiaobei` |
| Arabic and the rest | none |

**A person's voice:** set `"voice": "files"` and put one recording per scene in `voice/<id>.wav`. `voice.py` lists the lines
still to record. The captions find the sentences by the silence between them, so a short pause after each one helps.

Another language is another video: copy the folder, translate `say`, `title` and `step`, and film again with the app in that
language. A native speaker checks it.

## What leaves the computer

`voice.py` turns off HyperFrames' usage data. Set the same when you run `npx hyperframes` yourself:
`HYPERFRAMES_NO_TELEMETRY=1 DO_NOT_TRACK=1`. Installing and the first voice download need the network; nothing else does.

## Looking at it in the browser

`npx hyperframes play --port 3010`, in the video's `page/` folder, plays it with sound before it is exported. It may answer
other computers on the network too, so stop it when the user has watched. `npx hyperframes lint` there should report 0 errors;
its warnings about sub-compositions are about editing the page by hand, and don't matter here.
