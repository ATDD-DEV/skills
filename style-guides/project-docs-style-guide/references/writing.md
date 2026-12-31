# Planning and writing pages

## Contents
1. Page types
2. The plan you show the user
3. Developer docs: the default set
4. User guide: the default set
5. Where the facts are, per stack
6. Reference tables built from code
7. Screenshots
8. Style
9. Running the commands you document

## 1. Page types

One page, one type. Mixing them makes a page that answers no question well.

| Type | Answers | Audience | Shape |
| --- | --- | --- | --- |
| **Task** | "How do I refund an order?" | user | goal title, when to use it, what you need, numbered steps, result |
| **How-to** | "How do I add a payment method / deploy / restore a backup?" | developer | same shape, with commands and paths |
| **Reference** | "What does `ORDER_TIMEOUT` do? Which commands exist?" | both | a table or list, complete and dry, built from the code |
| **Explanation** | "How do orders flow from checkout to delivery, and why this way?" | developer (sometimes user) | prose and a diagram |

## 2. The plan you show the user

Before writing, one table, then wait for a yes:

| Page | Audience | Type | Sources | Open questions |
| --- | --- | --- | --- | --- |
| `developer_guide/getting-started.md` | dev | how-to | `requirements/*.txt`, `.env.example`, `Makefile` | Which database version does production run? |
| `user_guide/orders/refund.md` | user | task | `apps/orders/views.py`, `apps/orders/templates/orders/detail.html`, `locale/*/LC_MESSAGES/django.po` | Can a shop manager refund, or only the owner? |

Also say what you will **not** document and why (generated code, a feature behind a flag that's
off, an admin screen only the developer uses). Start small: the pages a new developer or a new user
needs in their first hour, then grow with the code.

## 3. Developer docs: the default set

| Page | Contents | Usual sources |
| --- | --- | --- |
| `index.md` Overview | what the project does, for whom, the stack with versions, a map of the top-level folders (one line each), links | `README`, dependency files, top-level tree |
| `getting-started.md` | prerequisites with versions, clone, environment file, database, run, run the tests: every command run by you (section 9), or marked "not run" | dependency files, `.env.example`, `Makefile`, `manage.py`, `pubspec.yaml`, CI config |
| `architecture.md` | one diagram of the parts; what each app or feature module owns; one or two key flows end to end; where new code goes | app/feature folders, `urls.py` or router, `services.py` or cubits |
| `configuration.md` | every setting and environment variable: name, required, default, what it does, where it is read (`path:line`) | settings files, `.env.example`, `AppConfig`/flavors |
| `deployment.md` | the runbook: build, upload, migrate, restart, verify, roll back | deploy scripts, CI, host notes |
| `operations.md` | scheduled jobs, logs, backups and restore, health checks, common errors and their fix | crontab, management commands, logging config |
| `conventions.md` | a link to the house style the project follows and to where its tasks live; only what this project does differently | style guide, `CLAUDE.md` |
| `decisions/*.md` | one short record per decision: context, decision, consequences, date | the user's answers, commit messages, PR descriptions; never an invented rationale |

Skip what doesn't apply. Grow with folders (`developer_guide/apps/orders.md`) only when a page passes about 300 lines.

## 4. User guide: the default set

- `index.md`: what the application is for, who uses it, the first three tasks to read.
- `getting-started.md`: signing in, the first screen, finding your way (menus, search, language).
- **One task page per thing a user does**, grouped in folders that follow the application's own menu
  (`user_guide/orders/`, `user_guide/catalogue/`), so the guide's structure matches what users see.
- `roles.md` when the application has roles: who can do what (from permission checks and groups).
- `troubleshooting.md`: the error messages users actually see (from form validation and message
  strings), what each means and what to do.
- Wagtail sites: an **editor guide** for this site's own page types and blocks (their admin labels,
  which fields show where on the page). For general Wagtail admin use, link to the official
  editor guide instead of rewriting it.

A task page:

```md
---
title: Refund an order
sources:
  - apps/orders/views.py
  - apps/orders/templates/orders/detail.html
---

Refund an order when the customer returns the goods or the order cannot be delivered.

**You need:** the *Shop manager* role, and an order with the status **Paid**.

1. Open **Orders** and select the order.
2. Select **Refund**.
3. Enter the amount and select **Confirm refund**.

The order status changes to **Refunded** and the customer receives an email.

**Related:** [Cancel an order](./cancel.md)
```

Labels are **bold** and copied exactly from the template or translation file, including case.
Steps start with the verb. The result says what the user sees, so they know it worked.

## 5. Where the facts are, per stack

**Django / Wagtail**

| Fact | Read |
| --- | --- |
| Versions, dependencies | `requirements/*.txt`, `pyproject.toml`, `.python-version`, `package.json` (Tailwind) |
| Settings, environment variables | `*/settings/*.py`, `.env.example`; `grep -rn "env(\|environ\|getenv" --include=*.py` |
| Screens and URLs | every `urls.py`; views; `templates/` |
| UI labels, in each language | templates (`{% trans %}`, `{% translate %}`), `locale/<lang>/LC_MESSAGES/django.po` |
| Business rules | `services.py`, model `clean()`, form `clean_*()`, validation messages |
| Roles and permissions | `permission_required`, `has_perm`, groups created in migrations or commands |
| Editor screens (Wagtail) | page models' `content_panels`, block classes' `label`, `wagtail_hooks.py` (menus, snippets) |
| Jobs, operations | `management/commands/`, `deploy/crontab*`, `deploy/*.sh`, logging config |

**Flutter**

| Fact | Read |
| --- | --- |
| Versions, dependencies | `pubspec.yaml` (`environment`, dependencies), `.fvmrc`, CI config |
| Screens | the router (`go_router` routes), `presentation/views/` |
| UI labels, in each language | ARB files (`lib/l10n/*.arb`) or the i18n source files (`slang` YAML/JSON) |
| Flows a user goes through | cubits' public methods (each is an intent), their dialogs and toasts |
| Configuration, flavors | `AppConfig`, `lib/main_*.dart`, `--dart-define` in CI or launch configs |
| Permissions a user is asked for | `AndroidManifest.xml`, `Info.plist` usage strings |

**Anything else:** the dependency manifest, the entry point, the routes, the config loader, the
translation files, the CI file. The question is always the same: which file would have to change for
this sentence to become false? That file goes in `sources:`.

**An API:** the route definitions or the OpenAPI file, serializers or schemas, the authentication code, and the tests, which
show real requests. Link to a generated reference if there is one; write only what it can't say: how to get a key, a first
call that works, the order of calls, limits, and what each error means to the caller.

## 6. Reference tables built from code

A hand-typed list of 40 settings is wrong within a month. For reference pages:

- Build the table by reading or grepping the code, and put the command used in a comment at the top
  (`<!-- Built from: grep -rn "env(" core/settings/ -->`), so the next
  update repeats it.
- Give each row its `path:line`, so a reader can check it and `check_docs.py` can catch a moved file.
- List the files read in `sources:`; a new setting then makes the page stale.

## 7. Screenshots

Optional. The steps must work without them. When the user wants them:

- Capture the **running application** (the Playwright browser tools, or ask the user), with demo
  data, never real customer data. Crop to the part the step is about.
- One per task at most, unless a screen is confusing. Save next to the page (`user_guide/orders/img/refund.png`),
  link it relatively, with alt text that says what it shows.
- Arabic UI is mirrored: take Arabic screenshots for the Arabic guide, or none.
- Add the template or screen the picture shows to `sources:`, so a UI change makes the page stale.

## 8. Style

- Second person, present tense, active voice: "Select **Save**", not "The Save button should be clicked".
- Short sentences, one idea each. They read better and translate into Arabic and French far better.
- No "simply", "just", "easy": the reader who is stuck feels worse and learns nothing.
- One word per thing, everywhere. If the application says "client", the guide never says "customer".
- Headings are goals or nouns, not questions. Titles of task pages are verbs: "Refund an order".
- Say the limits: what the feature does not do is often what the user came to find out.

## 9. Running the commands you document

A setup page is only true if somebody followed it. Following it often finds a real fault in the project too.

- **Say first what you will run and why.** The user sees containers and databases start for "just documentation".
- **Work in a throwaway copy**, never in the user's checkout, database or containers: `git worktree` or `git archive` into a
  temporary folder, its own database name, its own ports. Remove what you started, and only that.
- Follow the page literally, from nothing, in its order. The first run is the one a new developer gets.
- **Never run** a command that reaches production, sends messages or spends money. Mark it "not run" on the page.
- A fault you find is reported to the user, not hidden behind an extra step. The page may describe the way around it.
