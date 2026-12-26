---
name: project-docs-style-guide
description: House style for a project's documentation on any stack and with any docs tool (a README, a folder of Markdown, Docusaurus, MkDocs) - written from the code, kept apart for users and developers, each page listing the files it describes so a checker can say which pages the code has outgrown. Comes with a ready Docusaurus site (English, French and Arabic right-to-left, search, a public build without the developer docs) and safe upload scripts. Use it whenever the user wants to document a project or feature, write or update a user guide, manual, onboarding, architecture, configuration or deployment docs, split a README that has outgrown itself, translate the docs, set up or deploy a docs site, or asks whether the docs are still right after a change, even if they name no tool. Not for docstrings and code comments, changelogs (changelog-style-guide), tickets (issue-report-style-guide) or a one-off document to share.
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
| Read by end users, or needs search, languages or its own address | a site: Docusaurus | `references/docusaurus/setup.md` |
| Already has MkDocs, Sphinx, VitePress, a wiki... | what it has | its own documentation, and the rules on this page |

**Propose, then wait for a yes** before adding a docs site: it brings about 450 MB of packages on the machine that
builds it, upgrades to follow, and somewhere to host it. A README that is true beats a site that is not. Record the
choice in the project's `CLAUDE.md` or `AGENTS.md`:

```markdown
## Docs
- Tool: markdown                <!-- readme | markdown | docusaurus | other: how to build it -->
- Folder: docs/
- Readers: developers           <!-- users, developers, or both; and which build is public -->
```

## Rules for every page

1. **Every fact comes from a file you read or a command you ran.** Copy the names of settings, commands, addresses,
   menus and buttons; never write them from memory. A guessed button name is worse than a missing page: the reader looks
   for a button that isn't there. A command nobody ran is marked "not run".
2. **What the code can't tell you, ask.** Why something was decided, who the users are, a rule that lives in someone's
   head. Collect the questions, ask them together, and leave the paragraph out until there is an answer.
3. **One reader per page.** A user guide speaks in the application's own labels, with no file paths. Developer docs point
   at code. Keep them in separate folders.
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
4. **Check:** build the site if there is one, then run `check_docs.py`. Report what you wrote, what you did not run,
   and what is still open.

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
- **`broken-path`:** the page names a file that isn't there. Fix it, unless a plan or a history page means it.
- **`outdated`:** a translation older than its English page. Update it, or tell the user.

Without `--since` it checks everything. Run it **before merging**: a squash merge puts code and page into one commit, and
afterwards nobody can tell which came last. In CI it needs the full history, and says so when it doesn't have it.

It compares history, not meaning. A page it calls clean can still be wrong, if its sources are incomplete or someone
edited it without rereading them.

## Public and internal

**Decide who can read it before anything is uploaded.** Developer docs name servers, settings and weak spots. They stay
off public hosts unless the user, told what they contain, says otherwise. GitHub Pages is public even for most private
repositories.

In the Docusaurus template a plain `npm run build` is the public site without the developer docs, and only
`build:internal` adds them. With another tool, check the output itself: search the built files for a sentence from an
internal page.

## Rails for agents

- **Never deploy, upload or publish on your own initiative.** Show the command, and what it deletes, and wait for a yes.
  Building on this machine is fine.
- **Never move, delete or overwrite existing docs** without showing the list first. An existing `docs/` folder may
  hold something else.
- Don't rewrite pages the task didn't touch. Name the wrong ones you noticed.
- Write a translation only when asked, and mark it `reviewed: false` until a native speaker has read it.
- Don't add a tool, package or CI job the user didn't ask for.
- Commits, branches and requests follow `task-to-merge-style-guide`, if installed.

## Reference files

| File | Read it when |
|---|---|
| `references/writing.md` | Planning or writing pages: page sets, page shapes, where facts are per stack, screenshots, style |
| `references/plain-markdown.md` | The docs are a README or a Markdown folder, or another tool builds them |
| `references/docusaurus/setup.md` | Creating or configuring the site, page syntax, known vulnerabilities, upgrading |
| `references/docusaurus/translation.md` | Translating the guide or the labels, Arabic, French |
| `references/docusaurus/deploy.md` | Uploading to shared hosting, a server or GitHub Pages, passwords, going back |
