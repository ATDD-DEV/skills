# Moving existing code to this style

Contents: 1 Measure · 2 Order of work · 3 Rules while moving · 4 Worked example: move a document to a
folder

## 1. Measure

Run the audit from the project root before planning, and again to report progress:

```bash
bash <skill-dir>/scripts/audit.sh .            # lib/ by default
bash <skill-dir>/scripts/audit.sh . lib/features/documents   # one feature
```

It prints counts for what this style changes, each with the reference that explains the rule. The
counts are grep-based approximations: good for planning and trends, not proof. Read a sample of each
before quoting it, and write the date and branch next to any number you put in a plan.

Also look, by hand, at what a script cannot count well:

- one big dialog service or route service that every feature calls;
- services that hold a `BuildContext` or a context tracker and open dialogs themselves;
- flows split between a cubit and a page listener (find a `BlocListener` that toasts or navigates,
  then the cubit it listens to);
- which flows have no test at all.

## 2. Order of work

Each step is one or more small pull requests. Nothing changes behaviour except where a step says so.

1. **Shared services.**
   - Context-free methods on the UI services next to the old ones (the old ones delegate to them).
   - `IPageHandle`, `RoutePageHandle` with its widget tests, `PageUi` and `context.pageUi()`, in
     `lib/shared/` (architecture.md 3).
   - Implementations remove the keyboard focus.
   - Sealed state families where a family is still `abstract`.
2. **Tests and checks.**
   - `test/_helper/ui_fakes.dart` (testing.md 2).
   - The checks of architecture.md 11, each with an allow-list or baseline of today's offenders.
   - The lints of code-style.md 8, each turned on in the commit that fixes all its warnings.
   - A readable `toString` on the generic states; the bloc observer names the failing cubit.
3. **Pilot: one feature** with a few flows. Write its ports, move its flows into cubits with tests,
   delete the service methods that only forwarded to a dialog. Review the result with the team before
   going on: the pilot is where the rules get adjusted.
4. **Generic cubits.** The feedback hooks (`doneMessage`, `closeOnDone`, `doneResult`,
   `toastSubmitError`) and a list `refresh()`; remove page listeners that only toast or close.
5. **Feature by feature,** when a feature is touched anyway: split the big dialog service into feature
   and flow ports; move flows from pages and widgets into cubits; move UI state an action reads into
   the cubit.
6. **Clean up:** old method names, global pops in pages, `removeFocus` calls before dialogs, context
   trackers outside implementations. Lower each baseline as its count falls.

The riskiest flows (signing, payment, sign-in) go last, and only with characterisation tests green:
tests written against today's behaviour before anything moves.

## 3. Rules while moving

- **Run the tests first** to know the baseline, and again after each step.
- **Move, don't rewrite.** Lift the logic as it is, keep texts and error messages identical, then
  improve in a later commit. Note any behaviour you had to decide (a dismissed dialog that meant
  "yes" before and "no" now) in the pull request.
- **Update every caller:** search for the old name across `lib/`, `test/` and `integration_test/`.
- **One concern per pull request.** A rename or move never shares one with a change of behaviour.
- **Fix what you touch.** When working on something else, don't move the whole feature uninvited;
  list the places that break the style so the user can plan them.
- **Report what moved where** in a short list (`DocumentView.changeFolder → DocumentCubit.moveToFolder`).

## 4. Worked example: move a document to a folder

**Before.** The page reads the toast service and calls a shared action service, which opens the
folder picker through the app's big dialog service, moves behind the loader, and returns `true`. The
page then reloads the cubit; on an error it logs, checks `mounted`, maps the error to text and toasts
it. A second widget (the document card) does the same with its own copy. None of it is unit-tested.

```dart
// document_view.dart (before)
Future<void> _changeFolder() async {
  try {
    final moved = await context.documentActionService.actionMoveDocument(widget.documentId);
    if (moved == true) context.read<DocumentCubit>().load();
  } catch (e, s) {
    logger.e(e, stackTrace: s);
    if (!mounted) return;
    context.toastService.showErrorToast(errorTextMapper(context, e));
  }
}
```

**After.**

```dart
// documents/presentation/bloc/documents_ports.dart
abstract interface class DocumentDialogs {
  Future<Folder?> pickFolder();
  Future<bool> rename(int documentId, {String? currentName});
}

// documents/presentation/views/dialogs/sheet_document_dialogs.dart
class SheetDocumentDialogs implements DocumentDialogs {
  SheetDocumentDialogs(this.ctxTracker);
  final IContextTracker ctxTracker;

  @override
  Future<Folder?> pickFolder() {
    FocusManager.instance.primaryFocus?.unfocus();
    return SelectFolderDialog.show(ctxTracker.context);
  }

  @override
  Future<bool> rename(int documentId, {String? currentName}) async {
    FocusManager.instance.primaryFocus?.unfocus();
    final renamed = await RenameDocumentSheet.show(
      ctxTracker.context,
      documentId,
      initialName: currentName,
    );
    return renamed == true;
  }
}

// documents/documents.dart (public file)
export 'presentation/bloc/documents_ports.dart';
export 'presentation/views/dialogs/sheet_document_dialogs.dart';

// where the app wires its dependencies
RepositoryProvider<DocumentDialogs>.value(value: SheetDocumentDialogs(ctxTracker)),

// documents/presentation/bloc/document_cubit.dart
class DocumentCubit extends Cubit<DocumentState> with SafeEmit<DocumentState> {
  DocumentCubit({
    required this.documentId,
    required this.documentRepo,
    required this.documentDialogs,
    required this.ui,
  }) : super(const DocumentLoading());

  final int documentId;
  final IDocumentRepo documentRepo;
  final DocumentDialogs documentDialogs;
  final PageUi ui;

  Future<void> load() async { /* emits loading, then done or error */ }

  Future<void> moveToFolder() async {
    final folder = await documentDialogs.pickFolder();
    if (folder == null || isClosed) return;
    try {
      await ui.tasks.executeTask(task: () => documentRepo.move(documentId, folder.id));
    } catch (error, stackTrace) {
      logger.e(
        'Moving document $documentId to folder ${folder.id} failed',
        error: error,
        stackTrace: stackTrace,
      );
      ui.toasts.error(error);
      return;
    }
    if (isClosed) return;
    await load();
  }
}

// document_view.dart: _changeFolder goes away
onPressed: context.read<DocumentCubit>().moveToFolder,

// the page creating the cubit
BlocProvider(
  create: (context) => DocumentCubit(
    documentId: documentId,
    documentRepo: context.read<IDocumentRepo>(),
    documentDialogs: context.read<DocumentDialogs>(),
    ui: context.pageUi(),
  )..load(),
  child: const DocumentView(),
),
```

The action service's `actionMoveDocument` is deleted (its work moved to the cubit); the card's copy
becomes `DocumentListCubit.moveToFolder(documentId)` the same way. The tests are in testing.md 3:
moved and reloaded, nothing picked, move failed.
