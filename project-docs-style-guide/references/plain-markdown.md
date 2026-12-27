# Docs without a site

## The README

It answers, in this order: what is this, who is it for, how do I run it, how do I test it, where is the rest. Someone
new should have it running from the README alone. When it passes about 300 lines, or two kinds of reader need it, move
parts into `docs/` and leave links behind.

List its sources in a comment, since front matter would show at the top on some code hosts:

```markdown
<!-- sources: Makefile, .env.example, pyproject.toml -->
<!-- checked: 2026-12-27 14:05 -->
```

## A `docs/` folder

```
docs/
├── index.md             what is here, one line per page
├── user_guide/          for the people who use it (only if there are any)
└── developer_guide/     for the people who change it
```

- Links are relative (`[Deploy](../developer_guide/deployment.md)`), so they work on the code host, in an editor, and on every branch.
- Diagrams as Mermaid code blocks: GitHub and GitLab draw them, and they show up in reviews. Check that yours does.
- One page per question. A folder with one page in it is a page.
- The folder is as public as the repository. Internal pages in a public repository are public.

## Checking

```bash
python3 <skill-dir>/scripts/check_docs.py docs README.md
```

It finds links and images that lead to no file. It does not open web addresses or check the `#heading` part of a link: follow
those yourself. After moving or renaming pages, `--links` checks only the links, in every folder you name.

To run it in CI, copy the script into the project, fetch the full history (`fetch-depth: 0` on GitHub, `GIT_DEPTH: 0`
on GitLab, `clone: depth: full` on Bitbucket), and start without `--strict`, so warnings don't block people while the first
pages are still missing their sources.

## Another tool (MkDocs, Sphinx, Docusaurus, a wiki)

- `check_docs.py` works on any folder of `.md` files: pass that folder. It does not read reStructuredText.
- Tools with front matter usually ignore keys they don't know, but some are strict. Build once after adding `sources:`, and
  use the comment form if it complains.
- Turn on the tool's strict mode, so that a broken link fails the build.
- Look up how it leaves pages out of a build, then prove it: build, and search the output for a sentence from an internal
  page.
- A wiki outside the repository can't change in the same request as the code. Say so; suggest it for things that are not
  about the code.
