---
name: project-docs-style-guide
description: House style for a project's documentation on any stack and with any docs tool (a README, a folder of Markdown, VitePress, MkDocs) - written from the code, kept apart for users and developers, each page listing the files it describes so a checker can say which pages the code has outgrown. Comes with a ready VitePress setup that builds a user guide and a developer guide as separate sites (English, French and Arabic right-to-left, search, a Makefile) and a safe upload script. Use it whenever the user wants to document a project or feature, write or update a user guide, manual, onboarding, architecture, configuration or deployment docs, split a README that has outgrown itself, translate the docs, set up or deploy a docs site, or asks "is this documented" or "are the docs still right", even if they name no tool. Not for docstrings and code comments, changelogs (changelog-style-guide), tickets (issue-report-style-guide) or a one-off document to share.
license: MIT, Copyright (c) 2026 ATDD-DEV
metadata:
  covers-files: "README.md, docs/*.md"
---

# Project docs style

One goal: **docs that are true about the code today, and that say so when they stop being true.**

Docs rarely fail by being missing. They fail by rotting: a setup command that changed, a menu that was renamed, a
setting nobody removed from the table. So every page is a claim about certain files. It lists them, and
`check_docs.py` names the page when one of them changes.

If the project has its own docs, tool or conventions, they win. Say where you deviate.

## Pick the smallest thing that works

| The project | Use | Read |
|---|---|---|
| Small, or read only by its developers | the README | `references/plain-markdown.md` |
| Developers need several pages | a `docs/` folder of Markdown, read on the code host | `references/plain-markdown.md` |
| Read by end users, or needs search, languages or its own address | the guides: one VitePress setup, a separate site per kind of reader | `references/site/setup.md` |
| Already has MkDocs, Sphinx, Docusaurus, a wiki... | what it has | its own documentation, and the rules on this page |

**Ask before building, and wait for the answers:** who reads it, one guide or two, in which folder, in which languages. Say
what it costs in the same message: about 105 MB of packages on the machine that builds, upgrades to follow, and somewhere to
host it. A README that is true beats a site that is not. When the user already answered one of these, don't ask it again.

**The docs stand on their own.** Reading or building them never needs the application, its database or its containers; they
have their own packages and commands, and stay out of the application's image.

Record the choice in the project's `CLAUDE.md` or `AGENTS.md`:

```markdown
## Docs
- Tool: markdown                <!-- readme | markdown | vitepress: cd docs && make | other: how to build it -->
- Folder: docs/
- Readers: developers           <!-- users, developers, or both; and which guide is public -->
```

## Rules for every page

1. **Every fact comes from a file you read or a command you ran.** Copy the names of settings, commands, addresses,
   menus and buttons; never write them from memory. A guessed button name is worse than a missing page: the reader looks
   for a button that isn't there. A command nobody ran is marked "not run".
2. **What the code can't tell you, ask.** Why something was decided, who the users are, a rule that lives in someone's
   head. Collect the questions, ask them together, and leave the paragraph out until there is an answer.
3. **One reader per page.** A user guide speaks in the application's own labels, with no file paths. Developer docs point
   at code. Keep them in separate folders: `user_guide/` and `developer_guide/`.
4. **One question per page:** do a task, look something up, or understand something (`references/writing.md`).
5. **Point at code, don't copy it.** A path and a short excerpt outlive a pasted function.
6. **List the sources:** the files that would have to change for the page to become false. Specific ones, not the whole
   repository. A page about no code, such as a welcome page, has an empty list.
7. **Never in the docs:** passwords, keys, tokens, customer names or data, in text or in screenshots. Name the variable,
   not its value.

```markdown
---
title: Refund an order
sources:
  - apps/orders/views.py
  - apps/orders/templates/orders/*.html
---
```

Where that block would show, as in a README, a comment does the same: `<!-- sources: Makefile, .env.example -->`.

## Writing

1. **Read before planning:** README, settings, routes, screens, translation files, deploy scripts, CI. What to read on
   each stack is in `references/writing.md`.
2. **Show the plan and get a yes:** a table of page, reader, type, sources and open questions, and what you will leave
   out. Start with what a new user or developer needs in the first hour. Twenty pages on the wrong subjects cost far more
   than five minutes on a plan. One page that the user asked for needs no plan.
3. **Write each page from its sources.**
4. **Run the commands you document,** in a throwaway copy, after saying what you will run and why
   (`references/writing.md`, section 9). Never on the user's own data or containers.
5. **Check:** "Before you finish", below.

## Keeping docs true

Docs change on the same branch as the code, so both reach `main` together. Before opening the request:

```bash
python3 <skill-dir>/scripts/check_docs.py docs --since origin/main   # add README.md if it lists its sources
```

`<skill-dir>` is the folder holding this file. The script only reads.

- **`stale`:** a source changed after the page's last edit. Reread the source and fix the page.
- **Still right as it is?** Add or change the line `checked: 2026-12-27 14:05` in the page's front matter (in a README, a
  comment). Saving the page without a change records nothing. Never do this for a page you did not check.
- **`undocumented`:** changed code that no page lists. Decide: a page for users, one for developers, or neither. Many
  files need no page.
- **`broken-link`:** a link, an image or a line of the menu leads to no file. After moving pages, check every folder that
  may link to them with `--links`.
- **`not-in-menu`:** the page exists, but the guide's menu doesn't show it.
- **`broken-path`:** the page names a file that isn't there. Fix it, unless a plan or a history page means it.
- **`outdated`:** a translation older than its English page. Update it, or tell the user.

Without `--since` it checks everything. Run it **before merging**: a squash merge puts code and page into one commit, and
afterwards nobody can tell which came last. In CI it needs the full history, and says so when it doesn't have it.

It compares history, not meaning. A page it calls clean can still be wrong, if its sources are incomplete or someone
edited it without rereading them.

### Without Python

If `python3` is missing, try `python`, then `py`: on Windows it often has only those names. No Python at all: do it by hand for
the pages this branch touches, and the pages whose sources it changed. Say that you did, and which pages you looked at.

```bash
git diff --name-only origin/main...HEAD              # what this branch changed: which pages list these files?
git log -1 --format=%H -- docs/orders.md             # the page's last edit
git log --oneline COMMIT..HEAD -- "apps/orders/*.py" # its sources since that commit: prints anything, then it is stale
git status --short                                   # a source changed but not committed counts too
```

Also check that every listed source exists, that each relative link and image on the page leads to a file, and that the guide's
menu has the page.

## Public and internal

**Decide who can read it before anything is uploaded.** Developer docs name servers, settings and weak spots. They stay
off public hosts unless the user, told what they contain, says otherwise. GitHub Pages is public even for most private
repositories.

In the template each guide is a site of its own, and `release.sh` uploads one marked `internal: true` only behind a
password. With another tool, check the output itself: search the built files for a sentence from an internal page.

## Before you finish

Check the result. Fix what fails, then check again.

1. The guides build, if there are any.
2. `check_docs.py` names no page that you touched ("Keeping docs true").
3. Does each name of a setting, command, menu or button come from a file you read, and is each command that nobody ran marked
   "not run"?
4. Is there no password, key, customer name or private address on the page or in its screenshots?

Report what you wrote, what you did not run, what is still open, the command that opens the docs, and where a build puts its files.

## Rails for agents

- **Never deploy, upload or publish on your own initiative.** Show the command, and what it deletes, and wait for a yes.
  Building on this machine is fine.
- **Never move, delete or overwrite existing docs** without showing the list first. An existing `docs/` folder may
  hold something else.
- Don't rewrite pages the task didn't touch. Name the wrong ones you noticed.
- Write a translation only when asked, and mark it `reviewed: false` until a native speaker has read it.
- Don't add a tool, package or CI job the user didn't ask for.
- Commits, branches and requests follow `task-workflow-style-guide`, if installed.

## Reference files

| File | Read it when |
|---|---|
| `references/writing.md` | Planning or writing pages: page sets, page shapes, where facts are per stack, screenshots, style, running commands |
| `references/plain-markdown.md` | The docs are a README or a Markdown folder, or another tool builds them |
| `references/site/setup.md` | Creating or configuring the guides, commands, page syntax, why VitePress, upgrading |
| `references/site/translation.md` | Translating the user guide, Arabic and its font, French |
| `references/site/deploy.md` | Uploading to shared hosting, a server or GitHub Pages, passwords, going back |
