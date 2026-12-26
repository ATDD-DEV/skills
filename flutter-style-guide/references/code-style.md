# Code style

What the code itself looks like, so that it is easy to read, debug, test and change.

New code follows it. In code you change for another reason, apply it to what you change, not the
whole file. Mechanical fixes (`dart fix`, renames, moves, formatting) go in commits of their own,
never mixed with a change of behaviour, so reviews and `git blame` stay readable.

Contents: 1 Size and structure · 2 Naming · 3 Models, types and null safety · 4 Async ·
5 Errors and logging · 6 Widgets · 7 Comments · 8 Lints

## 1. Size and structure

- **Files:** aim under 300 lines; over 500 fails the size check unless allow-listed. A file holds one
  public class and its private helpers; a cubit and its state may share one.
- **`build`:** aim under 60 lines; over 100 fails the size check. Split into private widget classes in
  the same file (`class _DocumentHeader extends StatelessWidget`), or public ones in `widgets/` when
  reused. Widget classes, not `_buildX` methods: they can be `const`, rebuild on their own, and show
  up in the widget inspector and in `find.byType`.
- **Methods:** aim under 40 lines. A method with a comment over each block is several methods.
- **Nesting:** return early instead of nesting; at most three levels of `if` and loops.
- **Parameters:** past four, or with two of the same type side by side, use named parameters or an
  input class (`RenameDocumentInput`). No positional `bool` parameters.
- **Response models:** one file per object the API returns, in a folder named after the main model
  (`workflow/workflow_model.dart`, `workflow/workflow_document.dart`).
- **Folders:** `dialogs/` and `widgets/`, never `dialog/`, `widget/` or `views/views/`. Rename a
  feature's folders in one commit with nothing else in it.

## 2. Naming

- Classes are nouns, methods are verbs (`loadDocuments`), booleans read as yes/no questions
  (`isSigned`, `hasSelection`, `canDelete`).
- A name says what a thing is for, not its type: `selectedDocuments`, not `documentSet`; `onRenamed`,
  not `callback`.
- No abbreviations except common ones (`id`, `url`, `otp`, `pdf`, `ui`). Short names (`e`, `s`,
  `ctx`) only in a one-line lambda or a `catch`.
- Constants and enum values in `lowerCamelCase`, as Effective Dart says, never `SCREAMING_CASE`.
- Files in `snake_case`, named after their main class: `document_list_cubit.dart` holds
  `DocumentListCubit`.
- Private by default: a `_` name for anything not used outside its file.

## 3. Models, types and null safety

Parse and decide at the edge, so the rest of the app can trust its data.

- **Non-null when the API always sends it.** Non-null types and `required`;
  `@JsonKey(defaultValue: [])` for lists, `defaultValue: false` for flags. A field stays nullable
  only when its absence means something, and its doc comment says what.
- **Enums for closed sets of server values**, never string constants compared by hand, with fallbacks
  so neither a value added by a newer server nor a missing field breaks parsing:

  ```dart
  @JsonEnum(valueField: 'value')
  enum WorkflowType {
    individual('INDIVIDUAL'),
    serial('SERIAL'),
    parallel('PARALLEL'),
    unknown('');

    const WorkflowType(this.value);
    final String value;
  }

  // in the model
  @JsonKey(
    name: 'workflow_type',
    unknownEnumValue: WorkflowType.unknown, // a value the app does not know
    defaultValue: WorkflowType.unknown,     // a missing or null field
  )
  final WorkflowType workflowType;
  ```

  Checked with json_serializable 6.15: a known value, a new value, `null` and a missing key all parse.
  Then `switch (workflow.workflowType)` must handle every value, and adding one shows every place to
  change. A model sent back to the server must not carry `unknown`: it would be written as an empty
  string.
- **No `!` in presentation code.** When a value can be missing, the model (a getter) or the cubit
  decides once what that means; the page shows what it gets. Elsewhere, `!` only right after a check
  the compiler cannot see, with a comment.
- **Immutable:** `final` fields, `copyWith` when a cubit derives a new value, lists exposed
  unmodifiable.
- **`dynamic` only for JSON** (`Map<String, dynamic>` and the parsing next to it). A type argument
  gets the real type (`showModalBottomSheet<bool>`, a `PopupMenuItem` of an enum of the menu's
  actions); a value of any type is `Object?`, which the analyzer makes you check before use.
- **`late` only when the compiler cannot see an assignment the code guarantees:** a field set in
  `initState`, or a `late final` computed on first use. Anything else is set in the constructor or is
  nullable. A `late` field read too early fails at run time with no hint of why.
- **Time is injected where it matters.** A cubit or service that stamps or compares times takes
  `DateTime Function() now` (default `DateTime.now`), so a test can fix the clock. A state never reads
  the clock in its constructor: the cubit passes the time in.
- **Request and response models are separate classes.**
- **Value equality** where models are compared (states, `buildWhen`, tests): `Equatable` or records.
- **A fixture test for each response model you change:** a real server answer, anonymised, in
  `test/_fixtures/`, parsed and checked. It is what makes turning a field non-null safe.

## 4. Async

- Return `Future<void>`, never `void … async` (lint `avoid_void_async`; `dart fix` converts them). A
  future deliberately not awaited is wrapped in `unawaited(…)` with a comment saying why it may run on.
- After an `await`: `isClosed` in cubits, `mounted` or `context.mounted` in widgets.
- Every `StreamSubscription`, `Timer` and `StreamController` is cancelled or closed in `close()` or
  `dispose()` (lints `cancel_subscriptions`, `close_sinks`).
- Tuning numbers have names: `Duration` constants in one file (`lib/constants/time.dart`:
  `searchDebounce`, `statusPollInterval`), not `Duration(milliseconds: 500)` in place.
- Independent calls run together with `Future.wait`:

  ```dart
  final accountFuture = loadAccount();
  final settingsFuture = loadSettings();
  await Future.wait([accountFuture, settingsFuture]); // the first error, as thrown
  final account = await accountFuture;
  final settings = await settingsFuture;
  ```

  Not record `.wait`: it throws a `ParallelWaitError`, which hides the real error from `on X`
  catches and from the error-to-text mapper.

## 5. Errors and logging

So that a log line, a crash report or a failing test says what went wrong, and where.

- **Log a message that names the action and the ids**, then the error:

  ```dart
  } catch (error, stackTrace) {
    logger.e(
      'Moving document $documentId to folder ${folder.id} failed',
      error: error,
      stackTrace: stackTrace,
    );
    ui.toasts.error(error);
  }
  ```

  Not `logger.e(error, stackTrace: stackTrace)`.
- **Messages in words.** Store builds should be obfuscated (`--obfuscate --split-debug-info`): stack
  traces can be read back with the symbols (keep them for every release), but a class name printed
  into a message cannot. The bloc observer logs the cubit's type, readable in debug builds.
- **Never log personal data or secrets:** no emails, names, file or folder names, tokens, passwords,
  OTPs, document content, or server answers holding them. Ids are fine.
- **Log once,** where the error is handled (usually the cubit). A layer that rethrows does not log.
  Errors generic cubits catch reach the bloc observer through `addError` and are logged there.
- **Levels:** `e` a failure the user saw, or a bug (sent to the crash reporter unless it is a network
  failure); `w` an expected failure worth seeing (a retry, a fallback); `i` a milestone (signed in,
  config loaded); `d` detail while developing.
- **Catch what you handle.** Catch a type (`on AuthFailedException`) where the code reacts to it.
  Catch everything only at the edge of a flow (a cubit method, a service entry point), and log there
  or rethrow. Never an empty `catch`; `catch (_)` only with a comment.
- **Throw the app's exceptions** (one `exceptions.dart`), never strings or maps. Repositories throw on
  failure; they don't return `null`.
- **Make cubits debuggable:** the bloc observer logs `'Error in ${bloc.runtimeType}'` with the error
  and stack trace, and in debug builds every state change. States print readably (`toString`, or
  `Equatable` with `stringify`), so a failing test shows `ListDone<Document>(12 items)`, not
  `Instance of …`.

## 6. Widgets

- `build` only builds. No service calls, and no sorting or filtering of lists: the cubit does that
  once and puts the result in its state.
- Read only what you show: `BlocSelector` or `context.select` for a widget that shows one field;
  `buildWhen` where a builder stays.
- Spacing, colours, radii and text styles from tokens and the design-system widgets; text from
  `context.loc`.
- Controllers are created in `initState` and disposed in `dispose`, never in `build`.
- List items that move or can be removed get a `ValueKey(id)`, so their state follows them.
- Icon-only buttons get a `tooltip`: screen readers read it, and end-to-end tests find buttons by it.
  A custom tappable widget gets `Semantics(button: true, label: …)` (engineering.md 6).

## 7. Comments

- Doc comments (`///`) on public classes, and on members whose name does not say everything: units,
  what `null` means, side effects, what it throws.
- Comments say why, not what. A comment that repeats the code is removed.
- No commented-out code: git keeps it.
- No banners (`// ====`, `// MARK:`) and no labels over import groups (`// Package`, `// Core`):
  `directives_ordering` sorts the imports, so a label ends up over the wrong group, and a file that
  needs banners is several files.
- A `TODO` names an issue: `// TODO(#123): drop once the server sends folder ids.`
- An `// ignore:` says why on the same line.
- Wrap at 100 columns, like the code.

## 8. Lints

CI should allow no analyzer warning or info (a baseline of 0, architecture.md 11). In an existing
app, turn each lint on in the commit that fixes all its warnings, with `dart fix --apply` and by hand.
In a new app, start with all of them:

```yaml
include: package:flutter_lints/flutter.yaml

formatter:
  page_width: 100
  trailing_commas: preserve

analyzer:
  language:
    strict-casts: true
    strict-inference: true
    strict-raw-types: true
  exclude:
    - "**/*.g.dart"
    - "**/*.freezed.dart"
    - "**/*.mocks.dart"

linter:
  rules:
    always_declare_return_types: true
    always_use_package_imports: true
    avoid_dynamic_calls: true
    avoid_equals_and_hash_code_on_mutable_classes: true
    avoid_positional_boolean_parameters: true
    avoid_print: true
    avoid_redundant_argument_values: true
    avoid_unused_constructor_parameters: true
    avoid_void_async: true
    cancel_subscriptions: true
    close_sinks: true
    comment_references: true
    directives_ordering: true
    discarded_futures: true
    only_throw_errors: true
    prefer_const_constructors: true
    prefer_const_declarations: true
    prefer_final_in_for_each: true
    prefer_final_locals: true
    unawaited_futures: true
    unnecessary_lambdas: true
    unnecessary_null_checks: true
    use_colored_box: true
    use_decorated_box: true
    use_enums: true
    use_named_constants: true
```

`exhaustive_cases` and `use_super_parameters` come with `flutter_lints`.

Considered and not adopted (a large diff for taste, or against a rule here):
`prefer_expression_function_bodies`, `sort_constructors_first`,
`use_if_null_to_convert_nulls_to_bools`, `unnecessary_await_in_return`, and
`avoid_catches_without_on_clauses` (a catch-all at the edge of a flow is intended, 5).

Size has no lint: a small script reports files over 500 lines and `build` methods over 100, with an
allow-list of today's offenders that may shrink but not grow.

Format with the project's formatting script if it has one: generated files (`*.g.dart`,
`*.mocks.dart`) must stay as the generator wrote them, so `dart format .` over everything can break a
CI check on generated code.

Sources: [Effective Dart](https://dart.dev/effective-dart),
[linter rules](https://dart.dev/tools/linter-rules),
[json_serializable](https://pub.dev/packages/json_serializable),
[widgets rather than helper methods](https://docs.flutter.dev/perf/best-practices#control-build-cost).
