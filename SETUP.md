# Set up the skills in a project

Use the commands in the [README](README.md#install-in-a-project). This page has the steps that Claude follows for each one.

## Steps for Claude

Someone ran a command that sent you to one of the jobs below. Do "Before you start", that one job, then "Finish". The rest of
this page is background.

The steps use only Git and your own file tools, so they work the same on Linux, macOS and Windows, in Bash and in PowerShell.
In the commands, replace these words, and put quotes around a path that has spaces:

- `CLONE`: the full path of the copy of this repository that you are reading.
- `PROJECT`: the full path of the project's top folder.
- `GUIDE`: the full name of a guide, such as `django-style-guide`. Never call a guide only `django`.
- `COMMIT`: the commit in the guide's `.copied-from` file, in the project.
- `COPIED`: where the guides are in that commit. [See what the project has](#see-what-the-project-has) says how to find it.

In every job:

- **Never lose a change that somebody made to a guide in the project.** If a guide is edited, show the change and ask what to
  do with it. Until the person answers, change nothing at all, also not the other guides.
- **Leave a guide that is "not ours" alone**, and say so.
- **Don't install anything in `~/.claude`, and don't commit.** The person reviews the changes first.
- **To let the person choose guides**, show a list they can tick, if you have a tool for that. If it takes fewer options than
  there are guides, split them over several questions. Say in a few words what each guide does and what it needs, from the
  table in the README. Wait for the answer.

### Before you start

1. The clone must be outside the project: if it isn't, move it to a temporary folder. It needs its whole history: if
   `git rev-parse --is-shallow-repository` prints `true` there, run `git fetch --unshallow`.
2. If `.claude`, `.claude/skills`, `.claude/hooks` or `.claude/settings.json` is a link in the project, say so and stop: a
   teammate would not get what it points to.
3. If this prints anything, show it and stop. Skip this step for "List the guides", which changes nothing, and for a project
   that isn't a Git repository yet.

   ```bash
   git -C PROJECT status --short -- .claude CLAUDE.md AGENTS.md ":(exclude).claude/settings.local.json"
   ```

### Set up a project

1. Prepare the project. If it isn't a Git repository, ask whether to run `git init`. If the next command prints anything, the
   team would not get those files: show the lines that would let `.claude/skills/`, `.claude/hooks/` and
   `.claude/settings.json` through, and ask before you change `.gitignore`.

   ```bash
   git -C PROJECT check-ignore .claude/skills/GUIDE/SKILL.md .claude/hooks/require_guides.py .claude/settings.json
   ```

2. [See what the project has](#see-what-the-project-has). If it already has guides, say which ones, and that this brings them
   up to date.
3. Look at the project and let the person choose from all the guides. Put the ones that fit first and mark them as
   recommended, with one reason for each. If they already named the guides they want, don't ask.
4. [Copy](#copy-a-guide) the guides they chose, and the ones that are outdated.
5. [Copy the hook](#copy-the-hook).
6. Update the [line that names the guides](#the-line-that-names-the-guides).

### Add a guide

1. [See what the project has](#see-what-the-project-has). If it has no guide yet, do "Set up a project" instead.
2. If the person didn't name a guide, let them choose from the ones that are not installed.
3. [Copy](#copy-a-guide) the new guides.
4. Update the [line that names the guides](#the-line-that-names-the-guides).

### Remove a guide

1. [See what the project has](#see-what-the-project-has). If the person didn't name a guide, let them choose from the ones the
   project has.
2. [Delete](#delete-a-guide) those guides.
3. Update the [line that names the guides](#the-line-that-names-the-guides). If no guide is left, ask whether to do "Uninstall"
   too, which takes out the hook.

### List the guides

[See what the project has](#see-what-the-project-has). Show every guide in a table: its name, what it does in a few words, what
it needs, and whether this project has it. Say below the table whether the hook is installed. If anything is outdated, say that
`/atdd-skills:update` fixes it.

### Update the guides

1. [See what the project has](#see-what-the-project-has), and say what is outdated. If nothing is, say so and go to "Finish".
   For a guide that is gone, see [Older skills](#older-skills).
2. [Copy](#copy-a-guide) every guide that is outdated.
3. If the project has the hook, [copy it](#copy-the-hook) again.

### Uninstall

1. [See what the project has](#see-what-the-project-has), show what will be removed, and ask the person to confirm.
2. [Delete](#delete-a-guide) every guide, except the ones that are not ours.
3. Delete `.claude/hooks/require_guides.py`. In `.claude/settings.json`, delete every hook whose command has
   `require_guides.py` in it, and what is empty after that. Keep everything else. If only `{}` is left, delete the file.
4. Delete the [line that names the guides](#the-line-that-names-the-guides). If that leaves the file empty, delete the file.

### Finish

1. If you changed anything, [see what the project has](#see-what-the-project-has) again, to check the result.
2. If anything changed, show what changed in Git. If this prints a line with `!!`, the project's `.gitignore` hides that file
   from the team: say so.

   ```bash
   git -C PROJECT status --short --ignored -- .claude/skills .claude/hooks
   ```

3. If anything changed, tell the person to review and commit it, then restart Claude Code.
4. Delete the clone if you made it for this.

## Parts of the steps

### See what the project has

The guides are the folders in the clone's `style-guides` folder. In the project they are in `.claude/skills`.

Up to v0.2.0, the guides were in the clone's top folder. So first find `COPIED`, for each guide that has a `.copied-from`
file. It is `COMMIT:style-guides` if this prints `style-guides`, and only `COMMIT` if it prints nothing:

```bash
git -C CLONE ls-tree --name-only COMMIT style-guides
```

Then compare the guide. The table counts the commands below it:

| In the project | The guide is |
|---|---|
| There is no folder `GUIDE` | not installed |
| The folder is a link, or has no `.copied-from` file | not ours |
| Command 2 prints anything, or command 3 prints another file than `.copied-from` | edited |
| The clone has no folder `style-guides/GUIDE` | gone: renamed or removed here |
| Command 4 prints anything | outdated |
| None of these | installed |

```bash
git -C CLONE read-tree COPIED
git -C CLONE --work-tree=PROJECT/.claude/skills diff --stat -- GUIDE ":(exclude)GUIDE/evals" ":(exclude)GUIDE/tests"
git -C CLONE --work-tree=PROJECT/.claude/skills ls-files --others -- GUIDE
git -C CLONE diff --stat COPIED HEAD:style-guides -- GUIDE ":(exclude)GUIDE/evals" ":(exclude)GUIDE/tests"
```

If the clone doesn't know `COMMIT`, treat the guide as edited.

The hook is `.claude/hooks/require_guides.py`. It is installed if the first number below is the same as the second, outdated if
it is somewhere in the list, and edited if it is not in the list:

```bash
git -C CLONE hash-object --path=hooks/require_guides.py PROJECT/.claude/hooks/require_guides.py
git -C CLONE rev-parse HEAD:hooks/require_guides.py
git -C CLONE rev-list --objects HEAD -- hooks/require_guides.py
```

If the two numbers are the same, compare the settings too: the hook is outdated if a command in the clone's `hooks/settings.json`
is not in the project's `.claude/settings.json`, word for word.

If the person has a folder with the name of a guide in `~/.claude/skills`, tell them: on this computer Claude uses that one
instead of the project's. See [Remove an install on your computer](#remove-an-install-on-your-computer).

### Copy a guide

Only for a guide that is not installed, or outdated.

1. If the guide is outdated, note which files it no longer has. This prints them, as paths inside `.claude/skills`:

   ```bash
   git -C CLONE diff --name-only --no-renames --diff-filter=D COPIED HEAD:style-guides -- GUIDE
   ```

2. Write `.claude/skills/GUIDE/.copied-from`, with these two lines and the commit that `git -C CLONE rev-parse HEAD` prints:

   ```text
   Copied from ATDD-DEV/skills. Don't edit these files here: change the guide there, then run /atdd-skills:update.
   commit: 0123456789abcdef0123456789abcdef01234567
   ```

   Do this before you copy anything. Claude Code protects `.claude`, so it may ask the person first. If you may not write this
   file, stop the whole job: nothing has changed yet. Tell them to run the command again and allow changes in `.claude` for
   this session.
3. Copy the guide. Use these commands, and don't copy files in another way: they take only what belongs in a project. The
   first one makes Git write every file again, also one that differs only in its line endings.

   ```bash
   git -C CLONE read-tree HEAD:style-guides
   git -C CLONE --work-tree=PROJECT/.claude/skills checkout HEAD:style-guides -- GUIDE ":(exclude)GUIDE/evals" ":(exclude)GUIDE/tests"
   ```

4. Delete the files from step 1.

### Delete a guide

Only for a guide that is installed, outdated or gone. This also stops when somebody changed a file and didn't commit it:

```bash
git -C PROJECT rm -r -q -- .claude/skills/GUIDE
```

### Copy the hook

1. If the hook is edited, show the change and ask first. Then run these two, the first one for the same reason as for a guide:

   ```bash
   git -C CLONE read-tree HEAD
   git -C CLONE --work-tree=PROJECT/.claude checkout HEAD -- hooks/require_guides.py
   ```

2. The clone's `hooks/settings.json` has the settings that run it. If the project has no `.claude/settings.json`, copy that
   file there with `cp`. Otherwise, delete every hook in the project's file whose command has `require_guides.py` in it, and
   add the ones from the clone's file. Keep everything else, and copy the commands exactly.

### The line that names the guides

It is in the project's `CLAUDE.md`, or in `AGENTS.md` if that is what the project uses. Name every guide the project has,
by its full name. If the line has short names, such as `django`, replace them. If the project has no such file, create
`CLAUDE.md`. If no guide is left, delete the line. For example:

```markdown
- Style guides: django-style-guide, task-workflow-style-guide
```

A folder can have a [line of its own](#other-guides-for-one-folder). Never add one unless the person asks for it. When you remove
a guide, take it out of those lines too, and write `none` where no guide is left. For "Uninstall", delete those lines. This lists
the files that can have one:

```bash
git -C PROJECT ls-files --cached --others --exclude-standard -- "*/CLAUDE.md" "*/AGENTS.md"
```

## Good to know

- **Everyone who can read the project can read the guides**, clients included.
- **Change a guide here, not in the project.** Then run `/atdd-skills:update` in each project that uses it.
- **A skill in `~/.claude/skills` hides the project's copy** with the same name, so you would follow other rules than your
  team. The commands say when you have one. [Remove it](#remove-an-install-on-your-computer).
- **A guide with shell scripts has a `.gitattributes` file**, which keeps Linux line endings in it on every computer. Commit it
  with the guide: only Git Bash can run the scripts with Windows line endings.
- If the project formats or lints every file, leave out `.claude/skills`: a reformatted copy counts as edited.

## How Claude is made to open the guides

Claude decides by itself when to load a skill, and sometimes doesn't. So `/atdd-skills:setup` also adds a hook to the project:
`.claude/hooks/require_guides.py` and `.claude/settings.json`. It reads the
[line that names the guides](#the-line-that-names-the-guides). The first edit, commit or pull request that a guide covers is
refused until Claude has loaded the guide, once per session, and again after Claude Code compacts the conversation: the text of
the guide may be gone then.

- It makes Claude open the guide. It can't make sure that every rule is followed. `/atdd-skills:review` checks that, when you run it.
- **Start Claude Code in the project's top folder.** It doesn't read a project's settings from a folder above or below it.
- **Nobody needs Python for the hook.** With Python 3.9 or later, Claude is stopped until it has loaded the guide. Without it,
  or on Windows without Git Bash, nothing is ever blocked: Claude only gets a reminder at the start of a session.
- Claude Code asks each person once whether they trust the folder. The hook runs only after that.
- A shell command that clearly writes a file is refused like an edit: `> file`, `>> file`, `tee file` and `sed -i`.
- Any other command is checked at the commit. The files it named count if they have changed since then, so reading a file asks for
  nothing. A name that the hook can't work out, such as `$DIR/views.py`, counts too. A file that no command named, such as one
  that a script made, does not.
- A commit asks only for the guides of files in the project that is committed.

### What a guide covers

Each guide says it at the top of its `SKILL.md`, also a guide that you wrote for your own project:

```yaml
metadata:
  covers-files: "*.py, templates/*.html"
  covers-commands: commit, request
```

- `covers-files`: paths from the project's top folder, with commas between them. A `*` stands for anything, folders too, so `*.py` is
  every Python file and `api/*` is everything in `api`. **Keep the quotes:** without them, a `*` at the start breaks the top of the
  file, and Claude no longer sees the guide's description either.
- `covers-commands`: any of `branch`, `commit`, `request` (a pull or merge request), `tag` and `issue`.
- A guide that has neither never stops Claude. Copies of our guides from before they said it are still covered as before.

### Other guides for one folder

The nearest line decides. So a folder can ask for other guides than the rest of the project, or for none: give it a `CLAUDE.md`
or `AGENTS.md` with a line of its own. For example, in `scripts/spikes/CLAUDE.md`, for throwaway scripts:

```markdown
- Style guides: security-style-guide
```

- It replaces the project's line for the files in that folder and in the folders below it. `none` stands for no guide.
- Think twice before you leave out `security-style-guide`: a throwaway script can still hold a password or reach real data.
- Commits, branches, requests, tags and issues always follow the line in the project's top folder.

## Remove an install on your computer

Before 28 December 2026, the skills could also be linked into `~/.claude/skills`, and the hook could go into your own
settings. First run `/atdd-skills:setup` in each project that needs them. Then:

1. In `~/.claude/skills`, delete the links whose name ends in `-style-guide`.
2. In `~/.claude/settings.json`, delete every hook whose command has `require_guides.py` in it.

Restart Claude Code afterwards.

## Older skills

If you have the older `dz-django-style-guide` or `dz-git-workflow` skills, remove them from
`~/.claude/skills` first. They cover the same work, so Claude could load either copy.

`task-to-merge-style-guide` is now called `task-workflow-style-guide`. In a project that has a copy, run
`/atdd-skills:remove_style task-to-merge-style-guide`, then `/atdd-skills:add_style task-workflow-style-guide`. Until then the
hook accepts the old name.

`flutter-style-guide` is off `main` for now. In a project that has a copy, run
`/atdd-skills:remove_style flutter-style-guide`.
