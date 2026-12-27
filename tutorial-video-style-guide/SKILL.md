---
name: tutorial-video-style-guide
description: House style and working scripts for narrated tutorial videos of an app, made with HyperFrames - the real app filmed by a script, a local voice, titles, captions, zooms and tap circles, up to a checked MP4 with subtitles. Use it whenever someone wants a tutorial, how-to, demo, walkthrough, screencast or onboarding video of an app or of one feature ("make a video that shows how to send a document", "record the app for the client", "explain this screen in a video"), wants to change one (another voice, a shorter scene, film it again after the app changed, a new language), or export, check or share it, even if they don't name HyperFrames. Not for launch films, motion graphics, talking heads or editing footage that has nothing to do with an app, which HyperFrames' own skills cover, and not for written guides, which is project-docs-style-guide.
---

# Tutorial video style

One goal: **someone who never saw the app can do the task after watching once, and the next version of the video costs
minutes.**

So nothing is filmed by hand. The path through the app is a script, the words are a file, and the video is built from both.
When the app changes, film the changed scene again; when a sentence changes, nothing is filmed again.

```
plan.json (words, titles, zooms) ----> voice.py ----+
                                                    +--> build_page.py --> page --> export_mp4.mjs --> MP4 + SRT
scenes.py (the path in the app) -----> film.py -----+
```

If the project has its own video rules or brand, they win. Say where you deviate.

## Agree on the story first

Ask what is missing, all in one message: which task, for whom, in which language and voice, and which **test** account and
server. Then show the scenes as a table (what is said, what is on the screen, about how long) and get a yes. Say in the
same message what will be installed, and what the filming creates and deletes in the app: a request really sent can mail a
real person.

- **One task per video, one step per scene.** Start with what the viewer will be able to do, end on the finished result.
- **About a minute and a half at most.** Longer is two videos. Every extra option shown makes the task look harder.
- **Say what to do, with the app's own words.** Read the labels off the screen. Check in the app or its code what an option
  really does before the voice claims it.
- **One or two short sentences a scene,** written for the ear: "And the signature, right on the line."
- **Invented people and documents**, with `example.com` addresses. Never a customer's name, file or account.

## The steps

Run them from anywhere. `<skill-dir>` is the folder holding this file; `VIDEO` is the video's folder.

| | Command | Then |
|---|---|---|
| 1 | `python3 <skill-dir>/scripts/new_video.py VIDEOS NAME` | makes the folder; `references/setup.md` for the tools |
| 2 | `python3 <skill-dir>/scripts/film.py VIDEO --look` | walk the path once by hand, and write `scenes.py` from the names it prints: `references/filming.md` |
| 3 | write the words in `plan.json`, then `python3 <skill-dir>/scripts/voice.py VIDEO` | `references/plan.md`; the voice can be made while the app is rehearsed |
| 4 | `python3 <skill-dir>/scripts/film.py VIDEO --rehearse` | correct `scenes.py` until the whole path passes, then `--clean` |
| 5 | `python3 <skill-dir>/scripts/film.py VIDEO` | one take of everything, then `--clean` again |
| 6 | `python3 <skill-dir>/scripts/build_page.py VIDEO` | only what changed is made again |
| 7 | `node <skill-dir>/scripts/export_mp4.mjs VIDEO --sheet` | **look at every sheet**, see below. Back to 6 until it is right |
| 8 | `node <skill-dir>/scripts/export_mp4.mjs VIDEO` and `python3 <skill-dir>/scripts/check_video.py VIDEO` | about a minute for each 45 seconds of video |

**Rehearse before filming.** It is what saves the most time: the first video, filmed scene by scene and corrected on the
way, took an hour; the second, rehearsed first and filmed in one take, 22 minutes.

**A problem in one scene never means starting again.** `--from <scene>` goes on from the screen as it is; `--only <scene>`
films that scene and hurries through the ones before it.

## Look at the sheets

The scripts can't see. On every sheet, and at full size (`--at=SECONDS`) where the text is small:

1. **Private:** names, email addresses, phone numbers, other documents in a list, notifications, a suggestion under a text
   field. Details pages and forms that the app fills in by itself are where they hide. Look at the zoomed-out pictures too.
2. **Readable:** a phone screen is small in a wide picture. Zoom in on whatever the voice is talking about.
3. **In step:** the picture shows what the caption says, and each tap comes with its words, not before. A circle marks it.
4. **Whole:** no black or loading moments, no phone pushed off the edge, no text under it.

Then say plainly what you could not judge. You can't hear the voice: ask the user to listen once, names and app words above
all.

## Rails for agents

- **Only a test server and test accounts.** Not sure that it is one? Ask before the first tap that sends or deletes.
- **Never print a password,** or put one in a plan, a script or a commit: `env("NAME")` reads it from `.env`. Sign-in is
  never filmed.
- **Never film on a real phone without its owner's yes,** for this time. It is their phone: `film.py` refuses one that isn't
  named. Install a separate copy of the app for the video, and never replace or sign out the one they use.
- **Delete only what the filming made:** the exact name, today's date, no more than expected. Otherwise stop and ask. Look
  for what the app adds by itself, such as a contact, a draft or a download.
- **Share the MP4 and the SRT, never the folder.** Recordings show more than the video does. `.gitignore` keeps them out of
  Git; check it when the videos live in another place.
- **Never upload, publish or send** the video on your own initiative. HyperFrames' `share`, `publish` and `cloud` commands
  upload it.
- **A blocked file stays blocked.** If an antivirus removes a part of HyperFrames, tell the user and don't put it back.
  Nothing here needs HyperFrames' own renderer, which is the part that was blocked.
- Stop the emulators and players you started, and no others.
- Commits, branches and requests follow `task-workflow-style-guide`, if installed.

## What it can't do yet

- **Android only.** The page is built from a recording and a log of its taps (`references/filming.md`, "The log"). Another
  recorder, for iOS or a website, fits if it writes the same log; none is written, and the layout is for an upright phone.
- **No Arabic voice** in HyperFrames 0.10.69. A person can record the lines (`references/setup.md`, "Voices").
- Look, format and length are for a 16:9 tutorial. For anything else, use HyperFrames' own skills.

## Reference files

| File | Read it when |
|---|---|
| `references/setup.md` | Starting on a computer: tools, versions, emulator, voices and languages, what leaves the computer |
| `references/filming.md` | Writing or repairing `scenes.py`, two people in one story, dragging and drawing, cleaning up, the log |
| `references/plan.md` | Writing `plan.json`: every setting, timing words and taps, zooms, cutting waits, the look |
