---
name: <TODO topic>-style-guide
description: House style for <TODO what it is about> - <TODO the main things it decides>. Use it whenever <TODO the work that needs it> ("<TODO what people type>", "<TODO another way they say it>"), even if the user does not mention a style. Not for <TODO the work next to it>, which is <TODO other guide>.
license: MIT, Copyright (c) 2026 ATDD-DEV
metadata:
  covers-files: "<TODO *.ext, folder/*, or delete this line>"
  covers-commands: <TODO commit, request, or delete this line>
---

<!-- TODO Replace each TODO in angle brackets, follow each comment like this one, then delete the comment.

The description is all that Claude sees before it loads the guide, so it decides whether the guide is used at all:
- What it covers, then "Use it whenever", then "Not for". At most 1,024 characters.
- Between quotes, the words people really type: "make it cleaner", not "refactoring requests".
- No colon followed by a space: that breaks the frontmatter.

"metadata" is for the hook: before Claude changes these files or runs these commands, it has to load the guide. Delete the line that
you don't need, and keep at least one.
- covers-files: paths from the project's top folder, with commas between them. A * stands for anything, folders too: "*.py" is every
  Python file, "api/*" is everything in api. Keep the quotes: without them, a * at the start breaks the frontmatter.
- covers-commands: any of branch, commit, request (a pull or merge request), tag and issue.
Cover the work that the guide is about, and no more: each file that it doesn't help with costs a guide that is loaded for nothing.

Write for Claude, which knows the subject already. Leave out what it would do right without you. Keep what is your choice, what it
gets wrong, and why: with the reason, it also decides well in a case that you didn't think of. -->

# <TODO Topic> style

<TODO What good work is here, in one or two sentences.> **<TODO The one idea behind most of the rules.>**

If the project has its own rules for this, they win. Say where you deviate.

<!-- TODO Two to eight sections with the rules, most important first. After a long conversation Claude Code keeps only the start of a
guide, so the whole file stays under 16,000 characters. Name a section after the reader's question or the thing it is about. -->

## <TODO The first thing to get right>

**<TODO The rule, as something to do.>** <TODO Why: what goes wrong otherwise.>

- <TODO A rule that somebody can check. "At most 40 words", not "keep it short".>
- <TODO What to do in the usual exception, so that Claude doesn't have to guess.>

<!-- TODO An example teaches more than a paragraph. Take a real one, not an invented one. -->

| Instead of | Write |
|---|---|
| <TODO what Claude or people write now> | <TODO the same thing, done right> |

## <TODO The next thing>

<!-- TODO Steps get numbers, when their order matters. Give the exact command where a mistake is expensive, and leave room where several
ways are good.

Something needed only sometimes goes into references/, and a table here says when to read it. Never send Claude from one reference
file to another: it may read only the start. A check that a program can do goes into scripts/, with how to do it by hand without that
program. -->

- <TODO A rule>

## Before you finish

<!-- TODO Three to six checks on the result. This is what makes Claude notice a rule that it skipped, so check the rules above that
matter most or are forgotten most. Each one has a clear yes or no: a command and what it prints, or a question about the result. Not
"make sure that the quality is good". -->

Check the result. Fix what fails, then check again.

1. <TODO A command, and what it prints when all is well>
2. <TODO A question about the result that is answered with yes or no>
3. <TODO The rule that is forgotten most>

Say what you checked and what you didn't.

## Rails for agents

<!-- TODO What Claude must not do by itself: what can't be undone, what other people see, and what it would have to invent. Only for
this kind of work. -->

- **Never <TODO what can't be undone, or what others see> on your own initiative.** <TODO What to do instead: show the command and wait.>
- **Never invent <TODO the fact that is often missing>.** <TODO What to write instead, or whom to ask.>
