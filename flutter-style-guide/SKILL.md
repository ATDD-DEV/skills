---
name: flutter-style-guide
description: ATDD-DEV house style for Flutter apps built with bloc/cubit. Pages show state and forward intents; cubits own every flow (confirm, act, report, move on) and reach the UI only through interfaces (PageUi with a page handle, feature navigation and dialog ports, flow ports), so flows are unit-tested with fakes and swapped per client. Also code style (file and build sizes, enums for server values, no `!` in pages, Future<void> not void async, logs that name the action and ids) and engineering practice (dependencies, security, translations and right-to-left, accessibility, performance, configuration, releases). Use it whenever writing, changing, reviewing or refactoring Flutter or Dart app code (a page, widget, cubit, bloc, dialog, bottom sheet, route, repository, model or test), setting up or auditing a Flutter app, or answering where logic, navigation, a dialog, a toast or a loader should go, even if the user doesn't mention a style guide.
---

# ATDD-DEV Flutter style

One goal: **each flow lives in one place, is tested without widgets, and is replaced in one place.**
A page shows state and forwards what the user does. A cubit decides what happens next. Everything
shown or navigated (dialogs, toasts, the blocking loader, routes, closing the page) goes through an
interface, so a test can fake it and a client or platform can swap it.

It keeps the usual Flutter stack: bloc and cubit, go_router typed routes, a plain Dart composition
root for dependency injection, generated translations. What it adds is **who decides** after a
user action, and **interfaces** in front of all UI.

If the project has its own style guide (often `doc/style-guide.md`) or rules in `CLAUDE.md`, those
win where they differ: this skill is the default. Apply it to new code, and to code you change
where you change it. Don't restyle a whole file or feature uninvited: fix what you touch, and name
other places that break the style so the user can decide.

## Words

| Word | Meaning |
| --- | --- |
| **UI service** | An interface for something shown or navigated: `IAppRouteService`, `IDialogService`, `IToastService`, `ITaskService` (the blocking loader). |
| **Port** | A small interface a cubit or service uses to reach the UI, named after what it is for. A **feature port** belongs to one feature (`DocumentsNavigation`, `DocumentDialogs`). A **flow port** asks the questions of a flow several features share (`SigningPrompts`, `OtpPrompts`). |
| **Implementation** | The class behind an interface. Only implementations call `showDialog`, `XDialog.show`, a typed route or the router. |
| **Page handle** | `IPageHandle`: the page or sheet a cubit belongs to, so the cubit closes exactly that page. |
| **`PageUi`** | The UI of the page a cubit belongs to, in one constructor argument: toasts, dialogs, loader, page handle and texts. `ui.page.close()` closes that page and nothing else. |
| **Flow** | What follows one user action: ask, act, report, move on. |
| **Intent** | A user action the page forwards to a cubit by calling one of its methods: one gesture, one method, named as a verb after the user's goal (`moveToFolder`, `clearFilter`), returning `Future<void>`. |

## Principles

1. **A page shows state and forwards intents.** It may hold presentation logic (layout, animation,
   focus, which widget to show, UI-only state) and nothing else.
2. **A cubit decides.** It owns every flow that needs a decision (rule below), and depends only on
   interfaces.
3. **The UI is behind interfaces.** Only implementations call `showDialog`, `XDialog.show`,
   `XRoute(...).go`, a snackbar or toast package, or the router.
4. **No `BuildContext` below the page.** Cubits, services, repositories and the methods of UI-service
   interfaces never take or store one. Implementations and the page handle keep one inside: that is
   their job.
5. **Dialogs collect input; cubits do the work.** The exception is a form sheet with its own submit,
   which has its own cubit.
6. **One decision, one place.** A flow is in the page or in the cubit, never split between a cubit
   that acts and a page `BlocListener` that decides what follows.
7. **A cubit only touches its own page.** It closes its page through its page handle, never with a
   global "pop whatever is on top", and stops after an `await` if `isClosed`.

## Who does what

| Concern | Page | Cubit | Application service | Repository | UI-service implementation |
| --- | --- | --- | --- | --- | --- |
| Render state, layout, animation | ✅ | | | | |
| Focus, keyboard, scroll, UI-only state | ✅ | | | | |
| Field validation (required, format) | ✅ | | | | |
| Forward a user intent | ✅ calls a cubit | | | | |
| Navigation with no logic (tap a tile, back button) | ✅ through a port | | | | |
| Flow: confirm → act → feedback → navigate | | ✅ | | | |
| Business rules, permissions, branching on results | | ✅ (or domain) | | | |
| Flow shared by several cubits (signing, OTP, passkeys) | | calls it | ✅ | | |
| Server, cache, storage | | | | ✅ | |
| Show the dialog, toast, loader; push the route | | | | | ✅ |

**The decision rule.** A flow belongs in the cubit if **any** of these is true:

- it does work (calls a repository or service), not only opening something;
- it chooses what happens next from a result (success or failure, an error code, which button);
- it has more than one step that does something;
- it needs state the page shows (busy, disabled, progress);
- the same flow appears on more than one page.

**Not a decision:** awaiting a port and handing its answer to one cubit method. A page may do that:

```dart
onTap: () async {
  final renamed = await context.read<DocumentDialogs>().rename(document.id);
  if (renamed) await cubit.refresh();
},
```

The shape of a cubit flow (`ui` is the cubit's `PageUi`):

```dart
Future<void> delete() async {
  final confirmed = await ui.dialogs.confirm(
    title: ui.loc.documents.deleteDialog.title,
    message: ui.loc.documents.deleteDialog.message,
    destructive: true,
  );
  if (!confirmed || isClosed) return;
  try {
    await ui.tasks.executeTask(task: () => documentRepo.delete(documentId));
  } catch (error, stackTrace) {
    logger.e('Deleting document $documentId failed', error: error, stackTrace: stackTrace);
    ui.toasts.error(error);
    return;
  }
  ui.toasts.success(ui.loc.documents.deleted);
  if (isClosed) return;
  ui.page.close(true);
}
```

Its tests: done, the user cancels, it fails, each with fakes (`references/testing.md`).

## Quick reference

| I need to… | Do this | Read |
| --- | --- | --- |
| Open a page when a tile is tapped | Page calls a navigation port: `context.read<DocumentsNavigation>().openEditor(id)` | use-cases 1 |
| Pass data to the next page | Ids in the route; the next page loads the rest | use-cases 1 |
| Navigate after an action succeeds | Cubit calls the navigation port | use-cases 2 |
| Close the page after saving | Cubit: `ui.page.close(true)` | use-cases 4 |
| Close the page from its back or close button | Page: `context.appRouteService.pop()` | use-cases 4 |
| Do something on back first (leave selection, reset zoom) | Page uses `PopScope` and calls the cubit | use-cases 5 |
| Ask "are you sure?" before an action | Cubit: `await ui.dialogs.confirm(...)` | use-cases 8 |
| Ask for a value (text, folder, server) | Cubit calls a feature dialog port that returns the value | use-cases 10 |
| A sheet that saves and shows the server error inline | The sheet's own cubit, closed by `closeOnDone` | use-cases 11 |
| Show "Saved" or an error after an action | Cubit: `ui.toasts.success(ui.loc…)` / `ui.toasts.error(e)` | use-cases 14 |
| Block the screen during a short action | Cubit: `ui.tasks.executeTask(...)` | use-cases 16 |
| Show loading, empty, error for the page's data | Cubit state; the page switches on it | use-cases 16, 18 |
| Keep selection, zoom, tab or text field state | The widget's `State`, unless an action or the back button reads it | use-cases 20 |
| Show text from a cubit | `ui.loc.…`, never a global translations object | use-cases 28 |
| Handle an error | Cubit catches and logs; inline state or `ui.toasts.error(e)` | use-cases 15, code-style 5 |
| Call a plugin (files, URL, biometrics) | A service interface injected into the cubit | use-cases 25 |
| React to a push tap, deep link or 401 | Once, at the app root or the product module | use-cases 6 |
| Test a flow | Cubit unit test with `FakePageUi` and fake ports: done, cancelled, failed | testing |
| Log an error | `logger.e('What failed, for which id', error: e, stackTrace: s)`, once, where handled | code-style 5 |
| Handle a value the server may leave out | Decide in the model or the cubit; no `!` in pages | code-style 3 |
| Parse a status or type from the server | An enum with `@JsonEnum`, `unknownEnumValue` and `defaultValue` | code-style 3 |
| A `build` method passes 60 lines | Split it into widget classes before adding more | code-style 1 |
| Type something that holds any value | `Object?`; `dynamic` only for JSON | code-style 3 |
| Add a package | Check the list in engineering 3 and say why in the pull request | engineering 3 |
| Store a token, key or PIN | `flutter_secure_storage`, through its service | engineering 4 |
| Open a URL from a link, a push or a web view | Parse it, check the host against the config, ignore the rest | engineering 4 |
| Pad or align on one side | `EdgeInsetsDirectional`, `AlignmentDirectional` | engineering 5 |
| Put a value inside a sentence | One translation key with a parameter, never joined pieces | engineering 5 |
| Make an icon or image tappable | 48 dp target and a `tooltip` or `Semantics` label | engineering 6 |
| Show a list from the server | `ListView.builder`; no `shrinkWrap` list inside a scroll view | engineering 7 |
| Read the screen size or insets | `MediaQuery.sizeOf(context)`, `paddingOf`, `viewInsetsOf` | engineering 7 |
| Read a client or flavor option | `AppConfig`, injected; never `fromEnvironment` outside the config folder | engineering 8 |

## Writing a feature

Work in this order, so the logic exists and is tested before any widget needs it:

1. **List the flows** the screen has (each button, menu entry, back press, pull to refresh) and give
   each an owner with the decision rule.
2. **Ports first:** `<Feature>Navigation` and `<Feature>Dialogs` in `presentation/bloc/<feature>_ports.dart`,
   methods named after what the user does or gets (`pickFolder`, not `showSheet`).
3. **The cubit** takes its repositories, ports and `PageUi` in the constructor. Public methods are
   intents returning `Future<void>`; `isClosed` is checked after every `await` before asking,
   navigating or closing.
4. **Its tests:** done, cancel and failure for every flow, with fakes, asserting the states **and**
   the UI calls (asked, toasted, closed, navigated).
5. **Port implementations:** navigation in the feature's `router/` (typed routes), dialogs in
   `presentation/views/dialogs/`. Export them from the feature's public file and bind them where
   the app wires its dependencies.
6. **The page** creates the cubit with `ui: context.pageUi()`, switches on its sealed states, and
   forwards intents. No `BlocListener` that toasts or navigates.

An app without `PageUi`, the page handle or the UI-service interfaces needs them first: the code and
a setup checklist are in `references/architecture.md`.

## Review checklist

For every change that touches a page or a cubit:

- [ ] Does the page decide anything after an `await`, beyond handing a port's answer to one cubit
      method? Move it to the cubit.
- [ ] Is there a `BlocListener` that toasts or navigates after an action? Move it to the cubit, or to
      the generic cubit's hooks.
- [ ] Does a dialog do work? Make it return input, unless it is a form sheet with its own cubit.
- [ ] Does the cubit close its page with `ui.page`, and check `isClosed` after each `await`?
- [ ] Do the cubit's tests cover done, cancel and failure?
- [ ] Does every new `logger.e` say what failed and for which id, without personal data?
- [ ] No new `!` in presentation, `void … async`, string constant used as an enum, or commented-out
      code?
- [ ] Are mechanical changes (formatting, `dart fix`, renames, moves) in a commit of their own?
- [ ] Texts in every language, one key per sentence, directional padding and alignment?
- [ ] Is data newly stored for the user cleared on sign-out? Does a new package or permission reach
      the privacy manifest and the store answers?

When asked to review, report findings against these rules with the file and line, the rule broken,
and the fix, most serious first (a flow split between page and cubit, a crash risk, a security or
privacy issue before style).

## Moving an existing app to this style

Measure first: `bash <skill-dir>/scripts/audit.sh <project-root>` counts what this style changes
(page listeners, `void … async`, `!` in presentation, large files and `build` methods, string
constants used as enums, unlabeled error logs, non-directional padding and more). `<skill-dir>` is
the directory holding this file. The script only reads; run it rather than reading it.

Then move in small pull requests, never mixing a move with a change of behaviour: shared services
and `PageUi`, then fakes and checks, then one pilot feature, then the generic cubits, then feature by
feature, then clean up. The steps and a worked before/after are in
`references/moving-existing-code.md`.

## Reference files

Read only what the task needs; most tasks need this page and one reference.

| File | Read it when |
| --- | --- |
| `references/architecture.md` | Setting up the UI services, `PageUi`, page handle and ports; layers and folders; cubit, page and service rules; wiring; naming; enforcing with checks |
| `references/use-cases.md` | Deciding the owner and shape of a specific case: navigation, back, app-level events, dialogs, sheets, menus, shared flows, toasts, loading, lists, forms, UI state, cubits that depend on each other, platform plugins, web views, timers, text, errors, permissions |
| `references/code-style.md` | Writing or reviewing Dart: sizes, naming, models and null safety, enums, async, errors and logging, widgets, comments, lints |
| `references/testing.md` | Writing tests: the fakes (`FakePageUi` and the rest, with code), what to test where, naming, builders, accessibility and right-to-left checks |
| `references/engineering.md` | Workflow and checks before pushing, versions and changelog, adding a dependency, security and privacy, translations and right-to-left, accessibility, performance, configuration and globals, documentation |
| `references/moving-existing-code.md` | Planning or doing a migration of existing code, with a worked example |

Origin: the agreed style guide of the SigningHub application template (2026-12-10), with that app's
measurements and migration plan left out and its examples moved to a neutral "documents" feature.
