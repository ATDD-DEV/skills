# Engineering practices

What keeps an app shippable for years: how a change reaches the main branch, what may enter the app
as a dependency, and what every screen owes the people using it.

Contents: 1 Workflow and checks · 2 Versions and releases · 3 Dependencies · 4 Security and
privacy · 5 Language and layout direction · 6 Accessibility · 7 Performance · 8 Configuration,
global state and platform code · 9 Documentation

## 1. Workflow and checks

Branch names, commit messages, task ids and tags follow the project's convention (the
`task-workflow-style-guide` skill when the project uses it). What this style adds:

- **One task per pull request**, small; a move or rename never shares one with a change of behaviour.
  Past about 400 hand-written lines, split it, unless it is mechanical.
- **Mechanical commits stand alone:** `dart fix`, formatting, renames, regenerated code
  (`build_runner`), golden updates.
- **One command runs every check CI runs.** A `make verify` target (or a script) runs formatting,
  generated code up to date, translations complete, the layer and style checks, the analyzer, and
  every test except goldens. CI calls the **same targets**, so the list lives in one place: a new
  check is a target added to `verify` and to the CI workflow together. Checks that compare generated
  files with git need the change committed or staged first. A quicker `make check` (analyze `lib`,
  unit tests) is fine while working.
- **CI on pull requests** to the integration and release branches runs the verify job; costlier jobs
  (store builds, iOS on macOS) can wait for the merge.
- **Review** each pull request against the checklist in SKILL.md before merging, also when working
  alone: read the diff as a reviewer would.
- **Done** means:
  - tests for the change: done, cancel and failure for a flow; a failing test first for a bug;
  - texts in every language;
  - goldens updated when the look changed;
  - a run on a real device for changes to native code, plugins, start-up or sign-in;
  - documents changed with the behaviour (9), and a changelog line for what users notice (2).

## 2. Versions and releases

- `version:` in `pubspec.yaml` is `major.minor.patch+build`. Raise the patch for fixes, the minor for
  features, the major for a change users or clients must act on (an option removed, a higher minimum
  OS). The build number goes up with every store upload and is never reused: both stores refuse a
  repeat.
- A release is a tag `vX.Y.Z` on the release branch, built only from that tag, after the release test
  script passed.
- **`CHANGELOG.md`** ([Keep a Changelog](https://keepachangelog.com/en/1.1.0/)): newest first, one
  heading per version with its date, lines under *Added*, *Changed*, *Fixed* and *Security*, written
  for the people who use the app rather than copied from commit titles. A pull request adds its line
  under *Unreleased*; the release moves them under the version.
- **Store builds are obfuscated** (`--obfuscate --split-debug-info=build/symbols`). Keep the symbols
  and the Android R8 mapping of every release for as long as that version is installed anywhere:
  attach them to the release of the tag (a CI artifact expires), and upload them to the crash
  reporter. Without them an obfuscated stack trace cannot be read.
- Minimum OS versions rise only in a minor or major release, with a changelog line.

## 3. Dependencies

Every package is code that runs with the app's rights, ships in its size, and must be kept up to date
for as long as the app lives.

- **Before adding one,** say in the pull request why it is needed, and check that it:
  - does something we would not write and test in a day;
  - is maintained: a release in the last year, a verified publisher where there is one, no open
    security issue;
  - supports the app's platforms, on iOS as a **Swift package** (Flutter is moving off CocoaPods);
  - has a licence that allows the app's distribution (BSD, MIT, Apache 2.0), credited when the licence
    asks for it;
  - brings no Android permission or iOS required-reason API we cannot explain; those it brings go into
    `PrivacyInfo.xcprivacy` and the store privacy answers (4).
- **Behind an interface** when it touches the platform or the network, so replacing it touches one
  file.
- **For one widget, a design-system component** rather than a package: the kit owns the look, and a
  package used in one file is the first to fall behind.
- **Constraints:** caret ranges (`^1.2.3`), never `any`. `pubspec.lock` is committed for an app, so
  every machine and CI build the same thing.
- **Upgrades:** `flutter pub outdated` once a month. Minor and patch updates together in one pull
  request; each major in its own, after reading its changelog, with the screens it serves checked.
  Pin the Flutter version in CI; everyone builds with it, and an upgrade is its own pull request with
  the goldens regenerated.
- **Forks** live in `packages/`, each patch written down in a README there. On each upgrade check
  whether upstream has the fix, and drop the fork when it does.
- **Remove** a package in the pull request that removes its last use, with no commented-out entry
  left behind. `dev_dependencies` hold only tools and test packages.

## 4. Security and privacy

Following [OWASP MASVS](https://mas.owasp.org/MASVS/):

- **Where data goes on the device:**

  | Data | Store |
  | --- | --- |
  | Tokens, keys, PINs | `flutter_secure_storage`, through its service. iOS keychain: tokens `first_unlock_this_device` (background refresh works), signing keys `unlocked_this_device` |
  | Settings that say nothing about the user | `shared_preferences` |
  | Cached server data, downloaded documents | The database and the app's own folders, never shared storage unless the user exports |

- **The keychain survives an uninstall on iOS:** clear stored secrets on the first run after an
  install (a flag in `shared_preferences`, which an uninstall does remove).
- **Sign-out removes everything of the user.** Data a change starts storing per user is removed by the
  one sign-out cleanup method (or a repository it calls) in the same pull request, with a test.
- **No secret in the app.** Anything in the binary can be read; obfuscating it (envied) slows that
  down, it does not prevent it. Client ids and addresses are not secrets; client secrets are, and
  belong on a server.
- **Incoming data is untrusted:** deep links, push payloads, web view addresses, server text shown as
  HTML. Parse them into a typed route or model, check the ids, ignore what is not recognised, and open
  a URL from them only when its host is one the config names.
- **Web views** load what they are for. JavaScript only where the page needs it. The OAuth redirect
  is caught in `onNavigationRequest`, which returns `NavigationDecision.prevent`, so the code is read
  before the redirect page loads; any other link opens outside the app.
- **Network:** HTTPS only, and never a `badCertificateCallback` that returns true. Certificate pinning,
  where used, is configuration with a backup pin.
- **Sensitive screens** (documents, keys) are protected from screenshots and the app switcher, and a
  release check refuses store builds with that protection switched off.
- **Store answers follow the code:** a new plugin, a new piece of data sent, or a new permission
  updates `ios/Runner/PrivacyInfo.xcprivacy`, the Play data safety form and the App Store privacy
  answers in the same release.
- A security finding gets a task id, a test where one can show it, and a *Security* changelog line.

## 5. Language and layout direction

If the app ships a right-to-left language, every screen is also drawn right to left; build every
screen as if it does, since adding one later is then free.

- **Directional geometry:** `EdgeInsetsDirectional`, `AlignmentDirectional`, `PositionedDirectional`,
  `BorderRadiusDirectional`, `TextAlign.start` and `.end`. `EdgeInsets.fromLTRB`, `left:` and
  `right:` only with equal sides, or for coordinates that must not mirror (a position on a PDF page),
  with a comment saying which.
- **Icons:** Material icons that point (`chevron_right`, `arrow_back`) mirror by themselves. An image
  of an arrow does not: give it `matchTextDirection: true`.
- **Texts** from `context.loc` or `ui.loc`. Literals only for brand names and debug-only screens.
- **One key per sentence,** with parameters for the values in it; never pieces joined with `+` or
  interpolation, because word order differs between languages. Counts use plural forms (slang's
  `one`/`other`, ICU `{count, plural, …}`), not `n == 1 ? a : b`.
- **Dates, numbers and sizes** formatted with `intl` in the app's language; a fixed format only for
  what goes to the server.
- Translation keys are grouped by feature and named after meaning (`documents.deleteDialog.title`),
  not after the English text.
- A check in CI fails when a language misses a key.

## 6. Accessibility

- **Tap targets** of at least 48 × 48 dp, even around a smaller icon. `IconButton` does it; a custom
  `InkWell` must.
- **Labels:** a tappable with no text (an `InkWell` around an icon or an image) gets a `tooltip` or
  `Semantics(button: true, label: …)`. An image that carries meaning gets `semanticLabel`; a decorative
  one, `excludeFromSemantics: true`.
- **Text scale:** layouts work at 2.0×. No fixed heights around text and no cap on `textScaler`. Long
  labels wrap or end in an ellipsis; they never overflow.
- **Colour:** text contrast of at least 4.5:1, 3:1 for large text and icons, with every brand's
  colours. A state is never shown by colour alone: an invalid field also shows its error text.
- **Tests:** the guideline checks in testing.md 5.
- Before a release, one pass with TalkBack and VoiceOver over the main flows.

## 7. Performance

Measure before changing anything: a profile build (`flutter run --profile`) on a real mid-range
Android phone, with DevTools. Debug builds and simulators are slow in other ways. A frame has 16 ms.

- **Rebuild only what changed:** `context.select` and `BlocSelector`; `MediaQuery.sizeOf`,
  `paddingOf` and `viewInsetsOf` rather than `MediaQuery.of(context)`, which rebuilds on any change,
  the keyboard included; `const` widgets.
- **Lists:** `ListView.builder` or `.separated` for anything from the server or longer than a screen;
  `ListView(children:)` only for short fixed lists such as menus. No `shrinkWrap: true` list inside
  another scroll view: it lays out every row at once. Use a `CustomScrollView` with slivers.
- **Costly widgets** stay out of lists and animations: `Opacity` (use the colour's alpha or a
  `FadeTransition`), `IntrinsicHeight` and `IntrinsicWidth`, clips and shadows on every row.
- **Heavy work off the UI thread:** decoding a large answer, image and PDF work, key generation, with
  `Isolate.run`. Measure first: a small answer decodes faster on the main isolate than it travels to
  another.
- **Images:** `cacheWidth` or `cacheHeight` on thumbnails, so a full page is not decoded for a small
  preview.
- **Loading** starts in `BlocProvider(create:)` or `initState`. `addPostFrameCallback` is for work
  that needs the layout (scroll to an item, measure one).
- **Start-up:** `main`/`bootstrap` does only what must come before the first frame; everything else
  runs after, with progress on the splash. A failure there is reported and falls back, so the app
  never sits on the launch screen.
- **Size:** `flutter build apk --analyze-size` when adding a package or an asset. Bundle only the font
  weights the theme uses.

## 8. Configuration, global state and platform code

- **Where values come from:** build-time choices (flavor, client, feature switches) through
  `--dart-define-from-file`, secrets-free keys and server defaults from `.env` (envied). Both end in
  one `AppConfig`, which code receives by injection. Only the config folder reads `.env` or calls
  `fromEnvironment`, and nothing reads `Platform.environment`: a test configures what it needs
  instead of the code detecting tests.
- **Behaviour per client or flavor** comes from a config option or a bound implementation, never
  `if (clientId == 'acme')`. In a white-label app, client names, packages and hosts stay out of
  shared code (a check can grep for them).
- **Debug-only code** sits behind `kDebugMode`, which release builds remove.
- **No mutable globals.** State lives in objects the container builds and passes down, so tests can
  replace it. Top-level and static fields are `final` or `const`. The usual exceptions: `logger`, set
  up once at start-up, and the root navigator key.
- **Platform checks** belong in implementations and adaptive design-system widgets, not in pages or
  cubits. In widget code, `defaultTargetPlatform` (a test can override it), not `dart:io`'s
  `Platform`.
- **Native code** only when no plugin does it, kept small, with its Dart side behind an interface.
  On iOS keep the UIScene lifecycle (required from iOS 27). A native change runs on a device of each
  platform before it is merged.

## 9. Documentation

| Document | Holds | Changes when |
| --- | --- | --- |
| `README.md` | What the app is, setup on a new machine, the main `make` targets, where the rest is | A setup step changes |
| `CLAUDE.md` | Building and running, per-machine setup, the state of current work | A command or a machine step changes |
| `doc/style-guide.md` | The project's own rules, where it differs from this skill | A rule is agreed or dropped |
| Roadmap or `TASKS.md` | Plan, findings, decisions | A decision is made |
| `CHANGELOG.md` | What changed for users, by version | Every change users notice |
| `packages/README.md` | The patches in each fork | A fork changes |

- **Documents change in the same pull request** as the behaviour they describe, never after.
- **Decisions** get a row in a decisions table (decision, choice, reason); one that needs more gets
  an ADR, `doc/adr/NNNN-title.md`, with context, decision and consequences.
- One place to look: no second documentation site that drifts.
- Each script in `tool/` starts with what it does and how to run it.

Sources: [Flutter performance best practices](https://docs.flutter.dev/perf/best-practices),
[isolates](https://docs.flutter.dev/perf/isolates),
[accessibility](https://docs.flutter.dev/ui/accessibility-and-internationalization/accessibility),
[internationalization](https://docs.flutter.dev/ui/accessibility-and-internationalization/internationalization),
[pub dependencies](https://dart.dev/tools/pub/dependencies),
[OWASP MASVS](https://mas.owasp.org/MASVS/), [Semantic Versioning](https://semver.org/),
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
