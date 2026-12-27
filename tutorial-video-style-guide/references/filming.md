# Filming the app

`scenes.py` is the path through the app. Every function is a scene, named like its `id` in `plan.json`:

```python
from film import app, clean_up, env, phone, rest, scene

app("sender", "com.example.sign.demo", ready="Recent documents")
app("signer", "com.example.sign.demob", ready="Recent documents")

@scene("send", opens="sender")
def add():
    phone.tap("Add"); phone.wait("Choose a file"); rest(.5)
    phone.tap("Agreement.pdf"); phone.wait("Documents (1)")

@scene("sign", opens="signer")
def open_it():
    phone.tap("Agreement|"); phone.wait("Sign"); rest(1)
```

- **A part** (`"send"`) is one recording. `opens` starts that person's app afresh. Android stops a recording after three
  minutes, so split a long part.
- **Two people** means two copies of the app, each with its own package id and already signed in. Nobody signs in and out
  between scenes.
- **`rest()`** is time for the viewer, skipped in a rehearsal. It is the only fixed pause.

## What the phone can do

| | |
|---|---|
| `tap(name)` | waits until the name shows and stands still, then taps its middle |
| `wait(name)`, `gone(name)` | until it shows, until it is gone; 60 s at most |
| `settle()` | until nothing on the screen changes |
| `type(text, label)` | letter by letter; the log keeps only the label. Plain letters and digits |
| `field(n)`, `boxes(name, kind)` | where the n-th text field is; every box with this name, `kind="Button"` for buttons only |
| `tap_box(box, label)` | when a name is not enough: `phone.tap_box(phone.boxes("Download", "Button")[-1], "Download now")` |
| `drag(start, end, ms, label)`, `draw(points, label)`, `back()` | |

A name is the exact text, or else the beginning of it. A line break in it shows as `|`, so `"Agreement|"` finds a card that
begins with that line. `--look` prints them all, with email addresses hidden.

## What goes wrong

- **The tap missed.** The page was still moving, or the name is on the screen twice. End every step by waiting for something
  that only shows when it worked: it fails there, and not three scenes later.
- **The text went into the wrong field.** Tap the field, `settle()`, then type. The keyboard moves the page.
- **Clear a field first** when the app fills it in: `from film import shell`, then `shell("input keyevent 123 67 67 67")`
  goes to the end and deletes three letters.
- **A drag lands short.** The first pixels only start it. Go about 20 further, then check where the thing is.
- **The file isn't in the file chooser.** Open its folder once by hand; Android remembers it.
- **The recording is black.** The app protects that page, often sign-in. Leave it out of the story; don't remove the
  protection from the app.
- **The rehearsal left something behind.** Run `--clean` before filming, or the film shows two of them.

## Cleaning up

`@clean_up` functions run with `--clean`. Find what the filming made by its exact name and today's date, and stop when there
is more than expected:

```python
@clean_up
def remove_agreements():
    phone.tap("See all"); phone.settle()
    ours = [d for d in phone.names() if d.startswith("Agreement|") and "Today" in d]
    assert len(ours) <= 2, "more than the filming made: not touching any"
```

Something sent may have to be recalled before it can be deleted, once for each person. Look at what is left afterwards.

## The log

`recordings/<scene>.json` is all that `build_page.py` knows about a scene. Another recorder only has to write the same:

```json
{"file": "part_send.mp4", "screen": [1080, 2400], "start": 0.8, "end": 10.9,
 "events": [{"t": 4.7, "kind": "tap", "label": "Add", "x": 392, "y": 2047}]}
```

Times are seconds from the first frame of the file. `x` and `y` are pixels of the recording. Only `tap` draws a circle;
every label can be used in the plan.
