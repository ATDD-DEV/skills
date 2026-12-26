# Architecture

Contents: 1 Layers and folders · 2 UI services · 3 The page handle and `PageUi` · 4 Feature and flow
ports · 5 Implementations · 6 Cubits and blocs · 7 Pages and widgets · 8 Application services and
repositories · 9 Wiring and overriding · 10 Naming and files · 11 Enforcement · 12 Setting up a new
app · 13 Where this differs from the bloc docs · Sources

## 1. Layers and folders

| Folder | Holds | May depend on |
| --- | --- | --- |
| `lib/app/` | Composition root: the container that builds services, the router, boot, app-level listeners, the shared UI-service implementations | everything |
| `lib/applications/<product>/` | Only in apps that ship several products: a product and its module (routes, providers, hooks) | `features`, `shared`, `design_system`, `theme` |
| `lib/features/<feature>/` (or `…/<product>/features/<feature>/`) | One feature, imported by others only through its public file (`documents.dart`) | other features' public files |
| `…/presentation/views/` | Pages and widgets | its `bloc/`, `design_system`, ports |
| `…/presentation/views/dialogs/` | Dialogs and sheets, **and the feature's dialog port implementation** | as views |
| `…/presentation/bloc/` | Cubits, blocs, states, **the feature's ports** | `domain`, interfaces; no widgets |
| `…/router/` | Typed routes, **and the feature's navigation port implementation** | views |
| `…/domain/` | Repository interfaces, domain logic, **flow ports** such as `SigningPrompts` | `shared` models; no Flutter |
| `…/data/` | Repository implementations, API, storage | `domain`, `shared/data` |
| `…/service/abstract/`, `…/service/implementation/` | Application services (flows several features use), prompt implementations | interfaces |
| `lib/shared/` | Models, utilities, generic cubits, shared UI-service interfaces, **the page handle and `PageUi`** | nothing above it |
| `lib/design_system/`, `lib/theme/` | The app's own widget kit (prefixed, e.g. `Dz*`) and tokens | `shared` |

Folder names: `dialogs/` and `widgets/`, never `dialog/`, `widget/` or `views/views/`.

## 2. UI services (`lib/shared/service/abstract/`)

Their methods take no `BuildContext` and no widget types, and take text as ready strings. An
`extension … on BuildContext` getter at the top of each file is for pages
(`context.appRouteService`, `context.toastService`); cubits never use it.

```dart
abstract interface class IAppRouteService {
  /// Pops the top page. For a page's own back or close button only: the page is on top when tapped.
  /// Does nothing when there is nothing below.
  void pop<T>([T? result]);
  bool canPop();
  // goTo… methods for destinations several features use.
}

abstract interface class IDialogService {
  /// True only when the user confirms; cancel and dismiss are false.
  Future<bool> confirm({
    required String title,
    required String message,
    String? confirmLabel,
    String? cancelLabel,
    bool destructive = false,
  });

  Future<void> inform({required String title, required String message});
}

abstract interface class IToastService {
  void success(String message, {ToastAction? action});

  /// Maps [error] to text itself, once. Shows nothing for a TaskCancelledException.
  void error(Object error, {ToastAction? action});
}

final class ToastAction {
  const ToastAction({required this.label, required this.onPressed});
  final String label;
  final void Function() onPressed;
}

/// The blocking loader. Rethrows what [task] throws, with its stack trace. When the user cancels
/// (only with [canCancel]) it throws TaskCancelledException.
abstract interface class ITaskService {
  Future<T> executeTask<T>({
    required Future<T> Function() task,
    String? message,
    bool canCancel = false,
  });
}
```

- Two toast methods, not one per placement: where a toast shows is the implementation's business.
- No `onConfirm` / `onCancel` callbacks on dialogs: they need a context, and the cubit reads the
  answer instead. Decide what a dismissed dialog means (here: no).
- A session-expired prompt, if the app has one, is one more `Future<bool>` method.

## 3. The page handle and `PageUi`

A cubit created by a page must close **that** page, not whatever is on top when its `await` returns:
the user may have pressed back meanwhile, and a global pop would close the page below.

```dart
/// The page or sheet a cubit belongs to.
abstract interface class IPageHandle {
  /// Closes the page with [result] if it is still the top route and has a route below it.
  /// Otherwise does nothing and logs a warning.
  void close<T>([T? result]);
  bool get isOpen;
}

/// The UI of the page or sheet a cubit belongs to: everything the cubit may do to it, in one
/// constructor argument. Not `final`: the test fake extends it (testing.md).
class PageUi {
  const PageUi({
    required this.toasts,
    required this.dialogs,
    required this.tasks,
    required this.page,
    required this.localizations,
  });

  final IToastService toasts;
  final IDialogService dialogs;
  final ITaskService tasks;
  final IPageHandle page;
  final ILocalizationsTracker localizations;

  /// The texts in the current language: `ui.loc.common.messages.saved`.
  Translations get loc => localizations.loc;
}
```

`ILocalizationsTracker` gives the current translations without a context (`Translations get loc`).
With slang, `Translations` is the generated class; with gen-l10n, use `AppLocalizations` and have the
tracker hold the instance for the current locale.

The implementation and the extension live in `lib/shared/` (features may not import `lib/app/`):

```dart
class RoutePageHandle implements IPageHandle {
  /// [context] is the context the cubit is created with. The route is looked up only when needed:
  /// `ModalRoute.of` throws inside `BlocProvider.create` and asserts inside `initState`.
  RoutePageHandle(this._context);
  final BuildContext _context;

  ModalRoute<Object?>? get _route => _context.mounted ? ModalRoute.of(_context) : null;

  @override
  bool get isOpen => _route?.isActive ?? false;

  @override
  void close<T>([T? result]) {
    final route = _route;
    final navigator = route?.navigator;
    if (route == null || navigator == null || !route.isCurrent || !navigator.canPop()) {
      logger.w('Page handle: the page is gone, not on top, or alone; not closed');
      return;
    }
    navigator.pop<T>(result);
  }
}

extension PageUiContext on BuildContext {
  /// For a page or sheet creating its cubit: `ui: context.pageUi()`.
  PageUi pageUi() => PageUi(
    toasts: read<IToastService>(),
    dialogs: read<IDialogService>(),
    tasks: read<ITaskService>(),
    localizations: read<ILocalizationsTracker>(),
    page: RoutePageHandle(this),
  );
}
```

What it does, checked with widget tests against go_router 18:

- closes its own page and hands the result to whoever pushed it (`Navigator.pop` completes the
  `push` future);
- closes its sheet and hands the result to `showModalBottomSheet`;
- closes after the loader dialog has closed itself;
- does nothing once the user has gone back, while another page is on top, or on a page opened with
  `go` that has nothing below. There the cubit navigates with a port instead.

Rules:

- The page builds `PageUi` where it creates the cubit, in `BlocProvider(create:)` or `initState`.
- Inside a sheet or dialog the handle is the sheet. A cubit created by a widget inside a page (a list
  item) gets the page.
- App-level cubits (auth, account, settings) have no page: they take the services they need
  (`IToastService`, `IDialogService`) directly, not `PageUi`.
- Feature ports stay separate constructor arguments: they say what the cubit needs.

## 4. Feature and flow ports

A feature's own destinations and dialogs get a small interface next to its cubits, in
`presentation/bloc/<feature>_ports.dart`:

```dart
abstract interface class DocumentsNavigation {
  /// Opens the editor. True when the document changed there.
  Future<bool?> openEditor(int documentId);
}

abstract interface class DocumentDialogs {
  /// The rename sheet, which saves on its own. True when renamed.
  Future<bool> rename(int documentId, {String? currentName});
  Future<Folder?> pickFolder();
}
```

- Name them `<Feature>Navigation` and `<Feature>Dialogs`. Methods say what the user does or gets
  (`pickFolder`), not how (`showSheet`). Past about ten methods, split the port.
- Implementations: navigation in the feature's `router/`, using the typed routes; dialogs in
  `presentation/views/dialogs/`.
- Export the ports **and** their implementations from the feature's public file, so other code
  imports nothing else from the feature.
- Bind the implementations where the app wires repositories (the product module's providers, or the
  container). Destinations several features use stay on the app's route service.
- **Flow ports** belong to a multi-step flow several features share (signing, OTP, passkeys, OAuth):
  every question and message of the flow is one method returning a value, declared in
  `domain/<flow>/` (`SigningPrompts`), implemented over dialogs (`DialogSigningPrompts`), faked in
  tests (`FakeSigningPrompts`).
- One big app-wide dialog service with dozens of methods is a smell: split it into feature and flow
  ports as features are touched.

## 5. Implementations

- **Where:** `lib/app/service/` for the shared services, `…/service/implementation/` for flow
  prompts, the feature's `router/` and `views/dialogs/` for its ports, `lib/shared/` for the page
  handle.
- **Context:** from an `IContextTracker` that returns the root navigator's context (a
  `GlobalKey<NavigatorState>` given to the router). That navigator sits inside the app's
  `Localizations` and `Theme`, so dialogs get the user's language and branding. Only implementations
  and the composition root use `IContextTracker`.
- **Navigation** through the typed routes (`XRoute(...).go(context)`, `.push(context)`) or the
  `GoRouter` the container provides. With shell routes, dialogs and sheets use the root navigator.
- **Keyboard:** before showing a dialog or navigating, the implementation removes the focus
  (`FocusManager.instance.primaryFocus?.unfocus()`), so pages don't have to.
- **Dialogs get their data as arguments.** They are built under the root navigator and see app-wide
  providers only, not the page's cubits.
- **A dialog or sheet closes itself** with its own context, through a helper that checks `mounted`
  and `canPop` (`popPage(context, value: x)`). It is on top: the user just tapped it. That is the
  only direct navigator call allowed outside implementations.

## 6. Cubits and blocs

- **Cubit by default.** `Bloc` only when events need a transformer such as `droppable` or
  `restartable` from `bloc_concurrency`.
- **Constructor injection only.** No `context.read` and no globals inside a cubit, except `logger`.
- **Imports:** no `flutter/material.dart`, `flutter/widgets.dart`, `flutter/cupertino.dart`, the
  design system, `views/`, or the generated translations file (where a global `t` lives). Allowed:
  `dart:ui` (`Locale`, `Offset`) and `flutter/foundation.dart`. Texts come through `ui.loc`.
- **Public methods are intents named as verbs** (`load`, `refresh`, `submit`, `moveToFolder`,
  `delete`) returning `Future<void>` or a value, never `void … async`: callers and tests must be
  able to await them. Bloc events are past tense (`DocumentMoveRequested`).
- **After every `await`, check `isClosed`** before asking the user anything, navigating or closing the
  page. A `SafeEmit` mixin (below) makes late `emit`s harmless, but not late dialogs.
- **States:**
  - Generic families (read, list, update, submit, delete, action) when they fit.
  - Custom: a **sealed class** when each state has its own data (loading has none, done has rows,
    error has the error); **one class with a status enum and `copyWith`** when data must stay while
    the status changes (rows visible while refreshing, a form keeping its values while submitting).
  - Immutable; lists are unmodifiable copies; a readable `toString` (or `Equatable` with `stringify`).
  - Nothing UI-specific: no `showToast` flags, widgets, colours or text.
- **Several cubits per page are fine** when they own different data. Two cubits never own the same
  data. A cubit for one item of a list is fine; it gets the page's handle.

```dart
/// Drops states emitted after the cubit was closed, instead of throwing a StateError.
mixin SafeEmit<S> on BlocBase<S> {
  @override
  void emit(S state) {
    if (isClosed) return;
    super.emit(state);
  }
}
```

### Generic cubits and feedback

If the app has generic submit or update cubits, give them an optional `PageUi` and four hooks, so
pages need no listener for "Saved", errors or closing:

```dart
abstract class AbstractUpdateCubit<T, I> extends Cubit<BlocUpdateState<T>>
    with SafeEmit<BlocUpdateState<T>> {
  AbstractUpdateCubit({this.ui}) : super(BlocUpdateInitState());
  final PageUi? ui;

  /// Shown after a successful submit. Null shows nothing.
  String? get doneMessage => null;

  /// Closes the page or sheet after a successful submit, with [doneResult].
  bool get closeOnDone => false;

  /// What the page or sheet closes with: `true` unless overridden.
  Object? doneResult(T saved) => true;

  /// Shows a failed submit as a toast. False when the page shows it inline.
  bool get toastSubmitError => false;
}
```

A generic list cubit should: drop answers to older loads; run `loadMore()` only from a done state,
stop after an empty page, keep the rows on failure; offer `refresh()` that keeps the rows visible.

## 7. Pages and widgets

- Switch on sealed states with `switch`, so a missing state is a compile error.
- `context.read` in callbacks; `context.watch`, `context.select` or `BlocSelector` in `build`, only
  for what the widget shows.
- Shared services through their getters (`context.appRouteService`); ports and cubits through
  `context.read<X>()`, in callbacks, not into fields.
- `BlocListener` only to connect two cubits, or for a purely visual reaction (scroll to top when a
  new filter loads). Generic body widgets may turn generic states into feedback, written once.
- After an `await` in widget code, check `context.mounted` before using the context.
- Build with the design-system widgets and tokens: no raw colours, sizes or text styles.
- Split a big `build` into widget classes, not `_buildX` methods (code-style.md).

## 8. Application services and repositories

- **Repositories** fetch and store. Interface in `domain/`, implementation in `data/`. No UI services.
  They throw typed exceptions; they don't return `null` for a failure.
- **Application services** run flows several cubits share. They depend on repositories, flow ports
  and UI-service interfaces, never on `IContextTracker` or `BuildContext`.
- **Platform services** wrap plugins behind an interface (files, URLs, share, biometrics, push).
- A service method that only forwards to a dialog is deleted; callers use the port. One that also
  does work moves into the cubits that use it.

## 9. Wiring and overriding

- A plain Dart container built in `bootstrap()` creates the shared services and exposes them through
  providers above the router; feature or product modules provide their repositories, services and
  port implementations. A missing dependency is then a compile error, not a runtime lookup failure.
- Pages create cubits in `BlocProvider(create:)` or `initState`, with `context.read` and
  `context.pageUi()`.
- **To change behaviour, bind another implementation.** Never branch on the client or platform in a
  page:
  - Cupertino dialogs on iOS: another `IDialogService`.
  - End-to-end tests: an `IDialogService` answering by script, so tests aren't stuck on prompts.
  - Logging every navigation: a decorator around the route service or a navigation port.
  - A client that wants another flow: its own port implementation, chosen from `AppConfig`.

## 10. Naming and files

| Thing | Name | File |
| --- | --- | --- |
| Page | `DocumentListPage` | `views/document_list_page.dart` |
| Cubit and state | `DocumentListCubit`, `DocumentListState` | `bloc/document_list_cubit.dart` (state in the same file unless large) |
| Input to a submit | `RenameDocumentInput` | with its cubit |
| Feature ports | `DocumentsNavigation`, `DocumentDialogs` | `bloc/documents_ports.dart` |
| Their implementations | `GoDocumentsNavigation`, `SheetDocumentDialogs` | `router/`, `views/dialogs/` |
| Flow ports | `SigningPrompts`, `OtpPrompts` | `domain/<flow>/` |
| Shared UI services | `IAppRouteService`, `IDialogService`, `IToastService`, `ITaskService` | `shared/service/abstract/` |
| Page handle and `PageUi` | `IPageHandle`, `RoutePageHandle`, `PageUi` | `lib/shared/` |
| Fakes | `FakeDocumentDialogs`, `FakePageUi` | `test/_helper/` when shared |

## 11. Enforcement

Rules nobody checks erode. Two kinds of check, each run in CI and in the local `make verify`:

- **File rules with an allow-list** (a shell script over imports and patterns): a listed file is let
  off, a new file is not, and a stale entry fails so the list only shrinks.
- **Count ratchets:** count lines matching a pattern against a baseline file; above fails, and below
  fails too until the baseline is lowered in the same change, so it only goes down.

| Rule | Kind | Checks |
| --- | --- | --- |
| `cubit-ui` | file | Files in `presentation/bloc/`, and files declaring a class that extends `Cubit`, `Bloc` or a generic cubit: none of the banned imports (6), no `BuildContext` |
| `port-ui` | file | Interface files (`service/abstract/`, `*_ports.dart`, flow ports) have no `BuildContext`, `Widget` or `EdgeInsets` outside the `on BuildContext` getter |
| `context-tracker` | file | Only `lib/app/`, modules and implementations (`*dialog_service.dart`, `*_prompts.dart`, `dialogs/`, `router/`) use `IContextTracker` |
| `layers` | file | The "may depend on" column of section 1; features import each other only through public files |
| `view-direct-ui` | count | In `presentation/views/` and `widgets/`, outside `dialogs/`: `XDialog.show(`, `showDialog(`, `showModalBottomSheet(`, `Route(…).go(` or `.push(`, `popPage(` |
| `raw-style` | count | Outside the design system: `Colors.`, `Color(0x`, `TextStyle(`, `fontSize:`, numeric `EdgeInsets` |
| `size` | allow-list | Files over 500 lines and `build` methods over 100; listed ones may shrink, not grow |
| analyzer | count | Warnings and infos over `lib`, `test`, `integration_test` against a baseline (ideally 0) |

The analyzer check must use the exit status and count both output styles: `flutter analyze` prints
`info • …`, `dart analyze` prints `info - …`. A check that greps only one of them counts nothing and
passes even on errors.

```bash
status=0
flutter analyze lib test integration_test --no-fatal-infos --no-fatal-warnings | tee "$report" ||
  status=$?
count=$(grep -cE '^\s*(info|warning) (•|-) ' "$report" || true)
[ "$status" -eq 0 ] || { echo "The analyzer found errors or did not run"; exit 1; }
[ "$count" -le "$(cat .github/analyze_baseline.txt)" ] || { echo "New warnings"; exit 1; }
```

## 12. Setting up a new app

1. Folders as in section 1; one public file per feature.
2. `lib/shared/`: the UI-service interfaces (2), `IPageHandle`, `RoutePageHandle`, `PageUi`,
   `context.pageUi()` (3), `ILocalizationsTracker`, `IContextTracker`, `SafeEmit`, the typed
   exceptions and the error-to-text mapper.
3. `lib/app/`: the container, the implementations (5), the router with typed routes and a root
   navigator key, app-level listeners for links, push taps and 401.
4. `test/_helper/ui_fakes.dart`: the fakes in testing.md.
5. `analysis_options.yaml` and the formatter width from code-style.md, every lint on from day one.
6. Checks (11) as scripts, a `make verify` target that runs them all, and a CI job on pull requests
   that calls the same targets.
7. Translations with at least two languages from the start (one right-to-left if the app ships one),
   so no literal text slips in.

## 13. Where this differs from the bloc docs

The bloc docs and the bloc maintainer want blocs to know nothing of the UI, with navigation and
snackbars in a `BlocListener` reacting to state. Flutter's guide is similar (logic in the view
model, simple routing in the view); Android's guide models one-off events as state.

This style keeps their core (no Flutter in cubits, no UI flags in state, no bloc-to-bloc, pages
navigate on plain taps) but cubits call **interfaces** for dialogs, toasts, the loader and their
own page, as Stacked's view models and the coordinator pattern do. Reasons:

- A flow such as confirm → act → toast → close is one piece of logic. Split between a cubit and a
  listener, half of it is untested.
- Behaviour is replaced in one place (client, platform, end-to-end tests), not in every listener.
- Flows built this way (signing over a `SigningPrompts` port) end up the best-tested part of an app.

What it accepts: a cubit awaiting a dialog depends on UI it does not own. The page handle and the
`isClosed` rule keep that safe: a cubit never touches another page, and does nothing once its page
is gone. If a team prefers to stay closer to the bloc docs, the documented alternative is
`bloc_presentation` (one-off events on a side stream, shown by the page).

## Sources

- Flutter: [architecture recommendations](https://docs.flutter.dev/app-architecture/recommendations),
  [UI layer case study](https://docs.flutter.dev/app-architecture/case-study/ui-layer),
  [design patterns](https://docs.flutter.dev/app-architecture/design-patterns),
  [testing](https://docs.flutter.dev/app-architecture/case-study/testing).
- bloc: [architecture](https://bloclibrary.dev/architecture/),
  [naming conventions](https://bloclibrary.dev/naming-conventions/),
  [modeling state](https://bloclibrary.dev/modeling-state/),
  [Flutter bloc concepts](https://bloclibrary.dev/flutter-bloc-concepts/),
  [maintainer on navigation and side effects](https://github.com/felangel/bloc/issues/812).
- One-off UI events: [Android UI events](https://developer.android.com/topic/architecture/ui-layer/events),
  [bloc_presentation](https://pub.dev/packages/bloc_presentation),
  [stacked_services](https://pub.dev/packages/stacked_services).
- Layers: [Very Good Ventures, Flutter architecture](https://verygood.ventures/blog/very-good-flutter-architecture).
