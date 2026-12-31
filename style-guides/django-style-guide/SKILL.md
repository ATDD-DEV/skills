---
name: django-style-guide
description: ATDD-DEV house style for Django code — thin models and forms, business logic in a per-app services.py, thin views, and reusable template components (navbar, footer, product card, form fields…) split into partial files pulled in with {% include %}. Use this whenever writing or changing Django code — adding a model, form, view, feature, page or template — and whenever the user asks to refactor, clean up, restructure, "make it cleaner", "split this template", slim down a fat model/view/form, move logic out of views, or split up a big template, even if they don't mention services or partials by name. Not for who may see or change what, secrets and other security rules, which are in security-style-guide.
license: MIT, Copyright (c) 2026 ATDD-DEV
metadata:
  covers-files: "*.py, *.html"
---

# ATDD-DEV Django style

Four rules, one goal: every file has one job, so each piece can be read, tested and
reused on its own.

1. **Models and forms stay small.** They describe data and validate input. They don't run the business.
2. **Logic lives in services.** Anything that *does* something — creates records across models, sends mail, enqueues tasks, applies business rules, talks to external APIs — goes in `apps/<app>/services.py`.
3. **UI components live in their own template files** and pages assemble them with `{% include %}`.
4. **Settings are split into four files**: `base.py` holds all shared config, and `dev.py`, `staging.py` and `production.py` each only import from it and override what differs (see section 0).

Views are the glue: read the request, run the form, call a service, render or redirect.

If the project has written rules of its own (in its `CLAUDE.md`, `AGENTS.md` or a style document), they win. Say where you
deviate. Old code that does it another way is not a rule: see "Refactoring existing code".

Apply this both when writing new code and when refactoring existing code. For new code,
just write it this way. For refactors, see "Refactoring existing code" below.

---

## 0. Settings: one base, three environments

```
<project>/settings/
├── __init__.py     # empty (never picks an environment for you)
├── base.py         # ALL shared config: INSTALLED_APPS, MIDDLEWARE, TEMPLATES, validators, i18n, ROOT_URLCONF...
├── dev.py          # from .base import *   DEBUG on, local DB, console email
├── staging.py      # from .base import *   production-like, but its own DB, domain, secrets and email
└── production.py   # from .base import *   DEBUG off, secure cookies/HTTPS, real DB and email
```

- `base.py` is the only place a setting is defined once. If dev, staging and production all need it, it goes in
  `base.py`, not copied three times.
- Each environment file starts with `from .base import *` and contains **only the differences**. If a value is the
  same in all three, it belongs in `base.py`.
- Environment files never import each other (`staging.py` must not import `production.py`). To share something
  between staging and production, move it up to `base.py` and let each override what differs.
- `base.py` must be safe by default: `DEBUG = False`, and no `SECRET_KEY`, database password or `ALLOWED_HOSTS`
  hardcoded. Secrets come from the environment (`.env`) with no default, so a missing value fails loudly.
- The environment is chosen outside the code: `manage.py` defaults to `settings.dev`; `passenger_wsgi.py`/`wsgi.py`
  and the server's environment set `settings.production` (or `settings.staging`). Never let a server default to `dev`.
- Tests: set `DJANGO_SETTINGS_MODULE` to `dev` in CI/`manage.py test`, or add a small `test.py` that imports `dev`
  (a fourth file for speed overrides only, not a new environment).
- Refactoring a single `settings.py`: move everything to `base.py` first, run the tests, then peel the differences
  into the three files. Check with `python manage.py diffsettings --settings=<project>.settings.<env>` per environment.

---

## 1. Models: data, not behavior

A model holds fields, `Meta`, `__str__`, choices, and small derived properties computed
from its **own** fields (`full_name`, `is_discounted`, `get_absolute_url`). That's it.

Move out of the model:
- `save()` overrides that do more than fill a default from the model's own fields
  (generating unique numbers with retries, copying data from related objects, sending
  notifications) → a service function that builds and saves the object.
- Methods that query other models, change other objects, or have side effects → services.
- Admin/presentation helpers that return HTML (`format_html`) → the admin class or a template tag.

Reusable, chainable *read* filters are fine on a custom `QuerySet`
(`Product.objects.available()`), because they are data access, not business rules. Keep
them one-liners-ish; if a query needs real decisions, it's a service.

Signals: avoid them for business logic. A service that calls the next step explicitly is
easier to follow than a `post_save` receiver that fires from anywhere.

## 2. Forms: validate input, don't run the business

A form declares fields, widgets, labels and error messages, and validates the **shape**
of the input: normalize a phone number, check a field format, check two fields agree
with each other (`commune` belongs to `wilaya`). Pure helper functions are fine to call
from `clean_*`.

Move out of the form:
- `form.save()` logic that creates several objects or triggers side effects → service.
  (A `ModelForm.save()` that just saves its one instance is fine.)
- Business decisions that depend on database state — rate limits, blacklists, duplicate
  detection, stock checks, pricing → service. The service raises an error; the view
  turns it into a form error with `form.add_error(None, str(exc))` (or on a field).
- Stashing results on the form for the view to pick up later (`form.duplicate = ...`)
  is a sign the logic belongs in a service that returns them.

## 3. Services: where the work happens

One `services.py` per app. When it grows past a few hundred lines, turn it into a
`services/` package with modules by topic, re-exported from `services/__init__.py` so
imports don't change.

How to write a service function:
- **Plain functions**, named as verbs for the use case: `place_order(...)`,
  `subscribe(...)`, `mark_shipped(order)`. No service classes unless there's real state.
- **Keyword-only, explicit inputs** (`def place_order(*, product, data, ip, user_agent)`).
  Don't pass `request` in — extract what you need in the view. This keeps services
  callable from views, admin actions, management commands, tasks and tests alike.
- **Wrap multi-step writes in `transaction.atomic()`**, and schedule emails/tasks with
  `transaction.on_commit(...)` so they don't fire for a rolled-back write.
- **Return the result** (the created object, a small dataclass) rather than mutating
  inputs the caller has to inspect.
- **Signal business failures with exceptions** defined in the app
  (`class OrderRejected(Exception)`), not return codes or `None`.
- Read-only query helpers that several views share (`latest_products(limit=18)`) can
  live in `services.py` too, or in a `selectors.py` if the app has many of them.

Tests for business rules should target the service directly — no client, no request.

## 4. Views: thin glue

A view should read top to bottom in a few lines:

```python
@require_POST
def submit(request, product_id):
    product = get_object_or_404(Product.objects.available(), pk=product_id)
    form = OrderForm(request.POST, product=product)
    if form.is_valid():
        try:
            order = services.place_order(
                product=product,
                data=form.cleaned_data,
                ip=client_ip(request),
                user_agent=request.headers.get("User-Agent", ""),
            )
        except services.OrderRejected as exc:
            form.add_error(None, str(exc))
        else:
            return redirect("order:thanks", order.number)
    return render(request, "order/order_form_page.html", {"form": form, "product": product})
```

HTTP-only concerns stay in the view: sessions, cookies, htmx headers, redirects,
choosing a template, permission checks.

## 5. Templates: components in their own files

Pages are assembled from components. A **component** is any self-contained piece of UI:
navbar, footer, product card, price tag, pagination, breadcrumb, form field with its
error, modal, empty state, alert.

Where they go:
- **Site-wide components** (used by several apps, or by `base.html`):
  `templates/_partial/<name>.html` — e.g. `_partial/navbar.html`, `_partial/footer.html`,
  `_partial/product_card.html`.
- **App-only components**: `apps/<app>/templates/<app>/partials/<name>.html` — e.g.
  `order/partials/field_error.html`.
- Name files after what they are (`product_card.html`, not `card2.html` or `snippet.html`).

Extract a component when:
- the markup appears in more than one place, **or**
- it's a distinct UI piece (nav, footer, card, form, modal) even if used once — `base.html`
  should read like an outline, not a wall of markup, **or**
- htmx needs to swap it on its own (the partial doubles as the htmx response template).

Don't extract a two-line snippet used once; that just adds a file to open.

Including components:

```django
{% include "_partial/navbar.html" %}
{% include "_partial/footer.html" %}

{% for product in products %}
    {% include "_partial/product_card.html" with product=product %}
{% endfor %}
```

- Pass what the component needs with `with`, and name its inputs in a comment at the top
  of the partial (`{# expects: product (Product) #}`), so the partial is usable
  without reading its callers. Add `only` when the component should not see the parent
  context — good for cards rendered in loops.
- A partial loads its own template tag libraries (`{% load humanize %}`); it
  doesn't rely on the parent having loaded them.
- Components don't query the database. If a component shown on every page needs data
  (cart count, categories in the nav), provide it through a context processor or an
  inclusion tag that calls a service — not from inside the template.
- Keep layout structure (`<html>`, `<head>`, blocks) in `base.html` with
  `{% extends %}`/`{% block %}`; use `{% include %}` for the pieces inside it.
- **Template comments: one `{# #}` per line.** Django's `{# #}` only works within a single
  line; a comment that wraps onto a second line is not a comment, and its text is printed
  into the page. When a comment needs several lines, open and close every line:

  ```django
  {# Only the regular weight is preloaded: preloading bold too #}
  {# held back the product photo on slow connections. #}
  ```

  Never continue a `{#` onto the next line. Use `{% comment %}…{% endcomment %}` only to
  switch off a block of markup, not for notes.

---

## Refactoring existing code

When asked to clean up code, or when you're already editing a file that breaks these
rules, move things in small, behavior-preserving steps:

1. **Run the existing tests first** (`python manage.py test` or `pytest`) so you know the baseline.
2. **Move, don't rewrite.** Lift logic into the service as-is, then call it from the old
   place. Behavior, error messages, and translations (`_()` strings) stay identical.
3. **Update every caller** — views, admin actions, tasks, management commands,
   tests. `grep` for the old name.
4. **No schema changes.** Moving methods doesn't need a migration; if
   `makemigrations --check` shows one, something other than a move happened.
5. For templates, check every page that rendered the old markup still renders the same
   (same classes, same text) — run the tests and, if possible, load the pages.
6. **Run the tests again**, and add a service-level test for any business rule that
   didn't have one.
7. Tell the user what moved where, in a short list (`Order.save() number generation →
   order/services.py:generate_order_number`).

## Before you finish

Check the result. Fix what fails, then check again.

1. The project's tests pass, and `python manage.py makemigrations --check` shows no migration that you didn't mean to make.
2. Does each business rule you wrote sit in a service, with a test that calls the service directly?
3. Is every model, form and view you touched free of the work of a service: creating several objects, sending mail,
   starting tasks?
4. `grep -rnP '\{#(?!.*#\})' --include=*.html .` prints nothing: it lists each `{#` left open on its line.
5. Is each setting you added in `base.py`, unless it differs per environment, and does no secret have a default?

Say what you ran and what you didn't.

## Rails for agents

- **Don't refactor uninvited.** When fixing something unrelated, fix what you touch, and mention other spots that break the
  style so the user can decide.
- **A refactor changes no behavior and no schema.** If it can't be done without, stop and show what would change.
