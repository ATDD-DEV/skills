# Testing

Contents: 1 What to test where · 2 The UI fakes · 3 A flow's tests · 4 Rules · 5 Accessibility and
right-to-left checks

## 1. What to test where

| What | How |
| --- | --- |
| Cubit | Unit test with fakes of its repositories and ports and a `FakePageUi`. Assert the states **and** the UI calls: asked, toasted, closed, navigated. |
| Flow service | Unit test with a scripted fake flow port (`FakeSigningPrompts`). |
| Page | Widget test with a real cubit over fake repositories, and fake ports to check what taps call. |
| Port implementation | Widget test that it shows the right dialog and returns the user's answer. |
| Page handle | Widget tests against the real router: closes its own page with a result, closes its sheet, does nothing once the user went back or another page is on top. |
| Response model | Fixture test: a real, anonymised server answer parsed and checked (code-style.md 3). |
| Look | Goldens, tagged `golden`, run apart (they differ between operating systems). |

**Every flow gets at least three tests: done, the user cancels, it fails.**

## 2. The UI fakes

Fakes first (`extends Fake implements X`), as Flutter's guide recommends: they read like the real
thing, record what happened, and need no stubbing per test. Mocks only where a fake would be large
and a single call matters. Shared fakes live in `test/_helper/`, UI ones in `ui_fakes.dart`:

```dart
import 'package:flutter_test/flutter_test.dart'; // Fake

class FakeToasts extends Fake implements IToastService {
  final successes = <String>[];
  final errors = <Object>[];

  @override
  void success(String message, {ToastAction? action}) => successes.add(message);

  @override
  void error(Object error, {ToastAction? action}) => errors.add(error);
}

/// Answers every confirm with [confirms]; records the titles asked.
class FakeDialogs extends Fake implements IDialogService {
  FakeDialogs({this.confirms = true});

  bool confirms;
  final asked = <String>[];

  @override
  Future<bool> confirm({
    required String title,
    required String message,
    String? confirmLabel,
    String? cancelLabel,
    bool destructive = false,
  }) async {
    asked.add(title);
    return confirms;
  }

  @override
  Future<void> inform({required String title, required String message}) async => asked.add(title);
}

/// Runs the task, as the real loader does, and counts the runs.
class FakeTasks extends Fake implements ITaskService {
  int runs = 0;

  @override
  Future<T> executeTask<T>({
    required Future<T> Function() task,
    String? message,
    bool canCancel = false,
  }) {
    runs++;
    return task();
  }
}

class FakePageHandle extends Fake implements IPageHandle {
  final closes = <Object?>[];

  @override
  bool isOpen = true;

  @override
  void close<T>([T? result]) => closes.add(result);
}

/// English texts. With slang: `AppLocale.en.buildSync()`; with gen-l10n:
/// `lookupAppLocalizations(const Locale('en'))`.
class FakeLocalizations extends Fake implements ILocalizationsTracker {
  @override
  final Translations loc = AppLocale.en.buildSync();
}

/// The fakes behind typed getters, so a test reads `ui.toasts.errors`.
class FakePageUi extends PageUi {
  FakePageUi({FakeDialogs? dialogs})
    : super(
        toasts: FakeToasts(),
        dialogs: dialogs ?? FakeDialogs(),
        tasks: FakeTasks(),
        page: FakePageHandle(),
        localizations: FakeLocalizations(),
      );

  @override
  FakeToasts get toasts => super.toasts as FakeToasts;
  @override
  FakeDialogs get dialogs => super.dialogs as FakeDialogs;
  @override
  FakeTasks get tasks => super.tasks as FakeTasks;
  @override
  FakePageHandle get page => super.page as FakePageHandle;
}
```

This needs `PageUi` to be a plain class: a `final class` cannot be extended from `test/`.

A feature port's fake answers by constructor and records calls:

```dart
class FakeDocumentDialogs extends Fake implements DocumentDialogs {
  FakeDocumentDialogs({this.folder});
  final Folder? folder;

  @override
  Future<Folder?> pickFolder() async => folder;
}
```

## 3. A flow's tests

For the cubit method that moves a document (moving-existing-code.md):

```dart
group('moving to a folder', () {
  late FakeDocumentRepo documentRepo;
  late FakePageUi ui;

  setUp(() {
    documentRepo = FakeDocumentRepo();
    ui = FakePageUi();
  });

  DocumentCubit build({Folder? folder}) => DocumentCubit(
    documentId: 7,
    documentRepo: documentRepo,
    documentDialogs: FakeDocumentDialogs(folder: folder),
    ui: ui,
  );

  test('moves the document and reloads', () async {
    final cubit = build(folder: aFolder(id: 3, name: 'A'));
    await cubit.moveToFolder();
    expect(documentRepo.moved, [(7, 3)]);
    expect(documentRepo.loads, 1);
    expect(ui.toasts.errors, isEmpty);
  });

  test('does nothing when no folder is picked', () async {
    final cubit = build(folder: null);
    await cubit.moveToFolder();
    expect(documentRepo.moved, isEmpty);
    expect(ui.tasks.runs, 0);
  });

  test('shows the error and keeps the document when the move fails', () async {
    documentRepo.moveError = const ServerException();
    final cubit = build(folder: aFolder(id: 3, name: 'A'));
    await cubit.moveToFolder();
    expect(ui.toasts.errors, [isA<ServerException>()]);
    expect(documentRepo.loads, 0);
  });
});
```

`blocTest` fits when the emitted states are the point; a plain `test` with the fakes' records fits a
flow whose result is UI calls.

## 4. Rules

- **Mirror `lib/`:** the tests of `lib/a/b/c.dart` are in `test/unit_test/a/b/c_test.dart` (or
  `test/a/b/c_test.dart`, whichever the project uses); widget tests in `test/widget_test/` with the
  same path. Move a test that does not follow this when you touch it.
- **Name tests by behaviour**, as a plain sentence: `'moves the document and reloads'`, not
  `'Verify that moveToFolder works'`. Group by method or situation.
- **One behaviour per test**, in three parts (arrange, act, assert), without `if` or loops.
- **Builders for test data** in `test/_helper/` (`aDocument(id: 7, status: DocumentStatus.signed)`),
  instead of long constructors or JSON copied into each test. JSON only in model tests, from
  `test/_fixtures/`.
- **A bug fix starts with a test** that fails without the fix.
- **Fix the clock** through the injected `now` (code-style.md 3), never by waiting.
- **Goldens** are tagged `golden` and run apart from the main test run.

## 5. Accessibility and right-to-left checks

The widget test of a new page checks the guidelines:

```dart
final semantics = tester.ensureSemantics();
await expectLater(tester, meetsGuideline(androidTapTargetGuideline));
await expectLater(tester, meetsGuideline(iOSTapTargetGuideline));
await expectLater(tester, meetsGuideline(labeledTapTargetGuideline));
await expectLater(tester, meetsGuideline(textContrastGuideline));
semantics.dispose();
```

If the app ships a right-to-left language, a new page also gets one widget test in it (Arabic,
Hebrew): overflow and a layout that did not mirror show there first. A test at text scale 2.0
(`MediaQuery(data: …copyWith(textScaler: TextScaler.linear(2)))`) catches fixed heights around text.

Sources: [Flutter testing case study](https://docs.flutter.dev/app-architecture/case-study/testing),
[bloc testing](https://bloclibrary.dev/testing/),
[accessibility](https://docs.flutter.dev/ui/accessibility-and-internationalization/accessibility).
