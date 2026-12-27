# The plan

`plan.json` holds everything about the video that isn't filmed. After a change, `build_page.py` is enough; after a changed
`say`, run `voice.py` first. A setting it doesn't know is refused, with the scene's name.

```json
{
  "name": "send-a-document",
  "voice": "am_michael",
  "language": "en",
  "look": {"background": "#f1f1f1", "ink": "#1d1f25", "fonts": {"400": "../fonts/Brand-Regular.ttf", "600": "../fonts/Brand-SemiBold.ttf"}},
  "scenes": [
    {"id": "intro", "say": "Send a document, and get it back signed.", "title": "Send a document", "record": "add", "to": 0.4},
    {"id": "add", "say": "Tap Add, and choose your file.", "title": "1. Prepare", "step": "Document",
     "zoom": [{"when": ["Add", -1.4], "scale": 1.55, "at": "Add"}, {"when": ["Add", 0.6], "scale": 1}],
     "beats": {"Add": "1+0.3"}}
  ]
}
```

## A scene

| Setting | What it does |
|---|---|
| `id` | the scene's name: the function in `scenes.py`, `voice/<id>.wav`. Letters, digits and `_` |
| `say` | the voice line. Its sentences become the captions, one at a time |
| `title`, `step` | the big line, and the smaller one under it. A title that stays the same doesn't move again |
| `record` | which recording to show, when it isn't the one named like the scene. An intro can stand on the first picture of the next scene |
| `from`, `to` | the part of the recording to use |
| `skip` | parts to leave out: `[[["file", 0.7], ["file", 5.2]]]` |
| `beats` | taps that wait for the voice: `{"Send": "2+0.3"}` is 0.3 s into the second sentence; a number is seconds into the scene. The picture holds still before the tap |
| `zoom` | moves of the camera, see below |
| `fastest` | how much faster a scene may play when it is much longer than its words. 1.6; 2.2 suits typing |
| `hold` | seconds to keep the last picture, for a result worth looking at |
| `pause` | silence after the voice, 0.5 |

**A moment** (`from`, `to`, `skip`, `when`) is a number, seconds into the scene's recording, or `["name of a tap", seconds
after it]`. Use names: they still fit after the scene is filmed again. A wrong name lists the right ones.

## Time

The voice leads. Waits, where nothing on the screen moves, are cut by themselves, and a scene shorter than its words holds
its still moments longer. So first build without `beats`, look at the sheet, and correct only what is out of step.

- `build_page.py` prints **"look at this"** when a tap comes well after its words. Say it later in the sentence, raise
  `fastest`, or `skip` something before it.
- A black or loading moment still counts as movement: `skip` it. For a black one, `build_page.py` prints the `skip` to use.

## Zoom

`scale` 1 is the whole phone, and 1.5 to 1.7 makes small text readable. The camera stays where it is until the next move, in
the next scene too, so go back to 1 when the place of things matters. `at` is what to look at: the name of a tap, or
`[x, y]` in the phone's own pixels. `time` is how long the move takes, 0.9 s.

Move a second before the tap, never during it. One or two moves a scene; more makes the viewer seasick. Above about 2 the
phone covers the text, and the script says so.

## Look

`look` sets `background`, `ink`, `muted`, `caption`, `caption_text` and `fonts`, by weight: 400 for captions, 500 for steps,
600 for titles. Take the project's own colours and font files; without fonts the text looks different on each computer.
Font paths start at the video's folder.
