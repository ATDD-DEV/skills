"""The path of this video through the app, run by the skill's film.py. Each function name is a scene id in plan.json."""
from film import app, clean_up, env, phone, rest, scene

# One installed copy of the app per person in the story, already signed in. ready: a name its first page shows.
app("customer", "com.example.coffee.demo", ready="New order")


@scene("first", opens="customer")
def choose():
    rest(1)                       # a pause for the viewer, skipped in a rehearsal
    phone.tap("New order")        # finds it by name, and waits until it stands still
    phone.wait("Choose a drink")  # never a fixed pause: wait for what shows that the step worked


@clean_up
def remove_orders():
    """Remove only what the filming made: check the exact name and today's date, and stop if there is more than expected."""
    raise SystemExit("clean_up is not written yet")
