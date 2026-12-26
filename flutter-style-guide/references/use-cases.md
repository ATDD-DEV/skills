# Use cases

Each case names its owner, then shows the shape. Code assumes a cubit with `final PageUi ui;`.
Repository methods are examples.

Contents: Navigation 1–7 · Dialogs 8–13 · Feedback and loading 14–16 · Data and state 17–24 ·
Platform 25–27 · Cross-cutting 28–30

## Navigation

### 1. Navigate on a tap, no logic

Owner: **page**, through a port.

```dart
onTap: () => context.read<DocumentsNavigation>().openEditor(document.id),
```

Don't: `EditorRoute(documentId: id).push(context)` in a page.

**What a route carries:** ids and small values (path and query parameters). The next page loads the
rest through its cubit, so it also opens from a link or a notification. An object goes in `extra`
only when it cannot be loaded again (a file just picked, input not yet saved), with a comment saying
why.

### 2. Navigate after an action

Owner: **cubit**.

```dart
Future<void> create(NewDocumentInput input) async {
  final created = await documentRepo.create(input);
  if (isClosed) return;
  await navigation.openEditor(created.id);
}
```

Don't: emit `Done`, then navigate from a page `BlocListener`.

### 3. Open a page for a result, and refresh on return

Owner: whoever opened it. The port returns the result; the opener decides.

```dart
final changed = await navigation.openEditor(documentId);
if (changed == true) await load();
```

A page that must reload whenever it is visible again (any page above may have changed its data)
uses a `RouteObserver` and calls `cubit.refresh()` in `didPopNext`. That is presentation, so it stays
in the page.

### 4. Back, close, return a value

- A page's own back or close button: `context.appRouteService.pop()`.
- A cubit ending a flow: `ui.page.close(true)`. Never the global `pop` from a cubit.
- A dialog or sheet closing itself: its own context (architecture.md 5).

See the `delete()` flow in SKILL.md.

### 5. The back button does something else first

Owner: **page** with `PopScope`; the state it checks belongs to whoever owns it (leaving selection,
clearing a filter, unselecting, resetting zoom, moving up a folder, going back a step).

```dart
PopScope(
  canPop: !state.hasSelection,
  onPopInvokedWithResult: (didPop, _) {
    if (!didPop) cubit.clearSelection();
  },
  child: ...,
)
```

`canPop: false` also turns off the iOS swipe back, so compute `canPop` from the state: false only
while there is something to undo.

Unsaved changes: `canPop: !state.isDirty`, and on a blocked pop the page calls
`cubit.confirmLeave()`, which asks `ui.dialogs.confirm` and calls `ui.page.close()` on yes.

### 6. App-level events: push taps, links, 401, inactivity

Owner: **app layer** (or the product module in a multi-product app). Pages never handle these.

- One app-level widget above the router listens once: a link opened from outside, a tapped
  notification, a 401 (asks the session-expired prompt and ends the session).
- Signed in or not: the router's `redirect` reads the auth cubit.
- Inactivity: one guard widget at the app root.
- A product changes behaviour by implementing its module's hooks, not by listening in a page.

### 7. Sign-in, account switching, the page to open after sign-in

Owner: **auth cubits** with the route service. A destination waiting for sign-in (a notification or
link opened while signed out) travels as a typed "next route" value through the sign-in routes; the
cubit that finishes loading the account opens it. Sign-out and account removal clear local data
through one service method, never from a page (engineering.md 4).

## Dialogs

### 8. Confirm before an action

Owner: **cubit**, with `ui.dialogs.confirm` (the `delete()` flow). A confirm that only guards a
navigation with no work (rare) may stay in the page.

### 9. Information message

Owner: whoever has the reason: a cubit after a result, a page for a static help button. Both use
`IDialogService.inform`.

### 10. Ask for input: text, choice, picker

Owner: **cubit** when the input feeds work; **page** when it only changes what is shown (a sort
order kept in the page). The dialog returns the value and does nothing else.

```dart
// port implementation (views/dialogs/)
@override
Future<Folder?> pickFolder() => SelectFolderDialog.show(ctxTracker.context);

// cubit
final folder = await documentDialogs.pickFolder();
if (folder == null || isClosed) return;
```

### 11. Form sheet with its own submit

Owner: **the sheet's own cubit**. Use it when a server error must show under the field while the
sheet stays open with what the user typed (rename, change password, OTP entry).

- The sheet creates its cubit (often a generic update or submit cubit) with `ui: context.pageUi()`,
  in `BlocProvider(create:)` or `initState`. Inside the sheet, `ui.page` is the sheet.
- The cubit closes the sheet on success through `closeOnDone`, so the sheet needs no listener. It
  closes with `true` unless the cubit overrides `doneResult`.
- The port method opening the sheet returns that result (`Future<bool>` for rename); the caller only
  hands it on.

### 12. Menus, popup menus, action lists

Owner: **page**. Showing a menu is presentation; each entry calls a cubit method or a port.

```dart
MenuEntry(
  icon: Icons.drive_file_move,
  title: context.loc.common.actions.move,
  onTap: cubit.moveToFolder,
),
```

A `PopupMenuButton` is typed with an enum of the menu's actions, never `dynamic`.

### 13. Multi-step flows shared by features: signing, OTP, passkeys, OAuth, remote approval

Owner: an **application or domain service** with a **flow port**, called by a cubit. Every question
and message of the flow is one port method returning a value; an implementation shows the dialogs;
tests use a scripted fake.

```dart
Future<void> sign() async {
  final signed = await signService.sign(documentId); // asks through SigningPrompts
  if (signed && !isClosed) await load();
}
```

A service that opens dialogs itself, or holds a context, gets a port when touched.

## Feedback and loading

### 14. Toasts

Owner: **cubit** for the result of an action; **page** only for local events (copied to clipboard).

```dart
ui.toasts.success(ui.loc.common.messages.saved);
ui.toasts.error(error);
ui.toasts.error(error, action: ToastAction(label: ui.loc.common.actions.reload, onPressed: load));
```

Don't: a page `BlocListener` turning a done state into a toast. Don't: map an error to text in a page
to toast it.

### 15. Inline error or toast?

| Situation | Show |
| --- | --- |
| The page has nothing to show without its data (first load failed) | Inline error state with a retry button |
| An action failed and the page still has its data | `ui.toasts.error` |
| A form or field the user is editing was refused | Inline, under the field or form (11) |
| Loading more rows failed | Keep the rows; toast the error |
| The user cancelled (`TaskCancelledException`, a dialog closed) | Nothing |

### 16. Loading: in the page or blocking?

| Situation | Use |
| --- | --- |
| The page's own data | The cubit's loading state; the page shows a skeleton or spinner |
| A short action the user must not interrupt (move, delete) | `ui.tasks.executeTask` |
| A long action with progress or cancel (signing, download) | Progress in the cubit's state, or `executeTask(canCancel: true)` |
| Pull to refresh | `RefreshIndicator(onRefresh: cubit.refresh)`, no other spinner |

Never both a blocking loader and an in-page spinner for the same action. `executeTask` rethrows the
task's error with its stack trace, so catch around it. With `canCancel: true` it throws
`TaskCancelledException` when the user cancels; `ui.toasts.error` shows nothing for it, but code after
the catch must not assume the task ran.

## Data and state

### 17. Retry

The same cubit method again: the inline error's button calls `cubit.load()`, a toast's action calls
the failed method. No separate retry logic in pages.

### 18. Lists

Owner: **cubit** (a generic list cubit, or a custom one with a list state).

- `load()` drops answers to older loads; `loadMore()` runs only from a done state, stops after an
  empty page, and keeps the rows on failure.
- `refresh()` keeps the rows visible while reloading.
- Empty is drawn by the page from a done state with no rows.
- Filters and search live in the cubit's state, so they survive rebuilds and can be tested. Debounce
  search with a `Timer` in the cubit, restarted on each query and cancelled in `close()`.
- A page never changes a cubit's fields: `cubit.filter.advanced = null` becomes
  `cubit.clearAdvancedFilter()`.

### 19. Forms

- Field rules (required, format, length) live in the page with form validators and shared text
  helpers.
- Rules that need data or the server live in the cubit.
- The page reads the values and calls `cubit.submit(input)` with a typed input
  (`RenameDocumentInput`). The cubit's state disables the button while submitting and holds the
  error.

### 20. UI-only state

Selection, zoom, the open tab, expanded tiles, text, scroll and animation controllers live in the
widget's `State`. Cubits never hold controllers, `FocusNode`s or `GlobalKey`s.

Move a piece of UI state into the cubit when an action or the back button reads it: a list's
selection that drives bulk actions and the back button belongs in the list cubit.

### 21. Multi-select and bulk actions

Selection in the cubit's state (20); bulk actions are cubit methods over the selection, following
4 to 16; the bar of bulk actions is drawn by the page from the state.

### 22. Work that outlives the page

Downloads, bulk operations or anything that must finish after the user leaves runs in an application
service or repository owned by the app or module, which exposes a `Stream`. Page cubits subscribe and
cancel in `close()`. Completion feedback is a local notification or a toast from the service, not
from a page that may be gone.

### 23. Cubits that depend on each other

Never inject a cubit into another cubit. Either share a repository stream both listen to (preferred
for the account, settings, session), or connect them in the page with a `BlocListener` that calls the
second cubit. That is the one listener allowed to act, and it calls a cubit, not the UI.

### 24. App-wide state: account, settings, language, guest mode

Held by app-level cubits provided above the router. Pages read them with `context.select` or
`BlocSelector`. Feature cubits get the repository or a value, never the app cubit.

## Platform

### 25. Files, URLs, share, images, permissions, biometrics, clipboard

Owner: **cubit** when the result is used, through a service interface whose implementation wraps
the plugin. Permission prompts are asked by the service that needs the permission. A page may call
such a service directly for presentation-only use (opening the privacy policy link).

### 26. Web views (OAuth, sign-in pages)

The web view page is UI. Opening it and waiting for the code is one port method returning a value
(`SigningPrompts.oauthCode`), so the cubit or service only awaits it. Security rules for web views:
engineering.md 4.

### 27. Timers, polling, streams, lifecycle

- A cubit that starts a timer, a poll or a subscription cancels it in `close()`.
- Polling uses one shared helper.
- App lifecycle and inactivity are handled once at the app root (6), and reach features as
  repository streams or app-level state.

## Cross-cutting

### 28. Text and localization

- Cubits and services get texts from `ILocalizationsTracker`: `ui.loc.…` in a cubit,
  `locTracker.loc.…` in a service. Never a global translations object: it is a hidden global, and
  the tracker can be faked.
- Pages use `context.loc` (or `AppLocalizations.of(context)`). Both give the same texts, in the
  current language.
- Product and client names come from `AppConfig`, not literals.

### 29. Errors, logging, crash reports

- Repositories throw typed exceptions and don't catch, except to translate.
- The cubit catches and logs (code-style.md 5), then shows an error state (15) or
  `ui.toasts.error(e)`. Generic cubits report through `addError`, which the bloc observer logs.
- The error-to-text mapper runs only in UI-service implementations and in pages drawing an error
  state.

### 30. Permissions and features switched off

The user's role and the client's enabled features decide what is offered. Compute it in the cubit or
a policy in `domain/permissions/`, expose it in state (`canDelete`), and let the page show or hide.
Pages don't read raw settings (`userSetting?.x`).
