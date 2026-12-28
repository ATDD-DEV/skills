# Set up the skills in a project

To let Claude do it, use the commands or the prompt in the [README](README.md#install-in-a-project). To do it yourself, go to
[Do it yourself](#do-it-yourself).

## Steps for Claude

Someone asked you to do one of the jobs below in their project. If they only asked to install or update the skills, that is
"Set up a project". Do "Before you start", that one job, then "Finish". The rest of this page is background.

"The clone" is the copy of this repository that you are reading. "The script" is the clone's `install.sh`: always give it
`--project` with the project's top folder. Always call a guide by its full name,
such as `django-style-guide`, never only `django`.

In every job:

- **If the script refuses, show its message and stop.** Don't copy, change or delete the files yourself. If a guide was edited
  in the project, ask what to do with the edit. Delete that folder only if the person says so.
- **Don't install anything in `~/.claude`, and don't commit.** The person reviews the changes first.
- **To let the person choose guides**, show a list they can tick, if you have a tool for that. If it takes fewer options than
  there are guides, split them over several questions. Say in a few words what each guide does, from the table in the README.
  Wait for the answer.

### Before you start

1. The clone must be outside the project: if it isn't, move it to a temporary folder. It needs its whole history: if
   `git rev-parse --is-shallow-repository` prints `true` there, run `git fetch --unshallow`. If it was there before you
   started, run `git pull` in it.
2. If `.claude`, `CLAUDE.md` or `AGENTS.md` has uncommitted changes in the project, show them and stop. "List the guides"
   changes nothing, so skip this step for it.

### Set up a project

1. Prepare the project. If it isn't a Git repository, ask whether to run `git init`. If its `.gitignore` ignores `.claude`,
   show the lines that would let `.claude/skills/`, `.claude/hooks/` and `.claude/settings.json` through, and ask before you
   change it.
2. Run the script with `--list`. If the project already has guides, say which ones, and that this brings them up to date.
3. Look at the project and let the person choose from all the guides. Put the ones that fit first and mark them as
   recommended, with one reason for each. If they already named the guides they want, don't ask.
4. Run the script with `--hook` and the guides they chose, plus the ones the project already has.
5. Update the [line that names the guides](#the-line-that-names-the-guides).

### Add a guide

1. Run the script with `--list`. If the project has no guide yet, do "Set up a project" instead.
2. If the person didn't name a guide, let them choose from the ones that are not installed.
3. Run the script with the names of the new guides.
4. Update the [line that names the guides](#the-line-that-names-the-guides).

### Remove a guide

1. Run the script with `--list`. If the person didn't name a guide, let them choose from the ones the project has.
2. Run the script with `--remove` and the names of those guides.
3. Update the [line that names the guides](#the-line-that-names-the-guides). If no guide is left, ask whether to do "Uninstall"
   too, which takes out the hook.

### List the guides

Run the script with `--list`. Show every guide in a table: its name, what it does in a few words, and whether this project has
it. Say below the table whether the hook is installed. If anything is outdated, say that `/atdd-skills:update` fixes it.

### Update the guides

1. Run the script with `--check`, and say what is behind. If nothing is, say so and go to "Finish". For a guide reported as
   `GONE`, see [Older skills](#older-skills).
2. Run the script without any names. It updates every copy, and the hook.

### Uninstall

1. Run the script with `--list`, show what will be removed, and ask the person to confirm.
2. Run the script with `--uninstall`.
3. Delete the [line that names the guides](#the-line-that-names-the-guides). If that leaves the file empty, delete the file.

### The line that names the guides

It is in the project's `CLAUDE.md`, or in `AGENTS.md` if that is what the project uses. Name every guide the project has,
by its full name. If the line has short names, such as `django`, replace them. If the project has no such file, create
`CLAUDE.md`. If no guide is left, delete the line. For example:

```markdown
- Style guides: django-style-guide, task-workflow-style-guide
```

### Finish

1. Unless you listed or uninstalled, run the script with `--check`. Skip this if no guide is left.
2. If anything changed, show what changed in Git, and repeat any note the script printed that still applies. Tell the person to
   review and commit it, then restart Claude Code.
3. Delete the clone if you made it for this.

## Do it yourself

Clone this repository once, anywhere outside your projects:

```bash
git clone https://github.com/ATDD-DEV/skills.git ~/atdd-skills
cd ~/atdd-skills
```

Copy the skills a project needs into its `.claude/skills` folder, then commit them there:

```bash
./install.sh --project ~/my-project task-workflow-style-guide django-style-guide
./install.sh --project ~/my-project --check     # is any copy behind, edited or missing? changes nothing
./install.sh --project ~/my-project             # bring the copies up to date
./install.sh --project ~/my-project --list      # every skill there is, and which ones the project has
./install.sh --project ~/my-project --remove django-style-guide
./install.sh --project ~/my-project --uninstall # delete every copy, and the hook with its settings
```

Run `git pull` in the clone first. The script never commits, and stops without changing anything when a copy was edited in
the project, is newer than your clone, or would be ignored by the project's `.gitignore`. The project doesn't need the clone
afterwards: only the person who updates the copies does.

After you remove a skill, take its name out of the `Style guides` line in `CLAUDE.md` too.

- **Everyone who can read the project can read the copies**, clients included.
- **Change a skill here, not in the project.** Then update the copies, through a pull request in each project.
- **A skill in `~/.claude/skills` hides the project's copy** with the same name, so you would follow other rules than your
  team. The script says when you have one. [Remove it](#remove-an-install-on-your-computer).
- If the project formats or lints every file, leave out `.claude/skills`: a reformatted copy counts as edited.

## Make Claude open the guides

Claude decides by itself when to load a skill, and sometimes doesn't. Say in the project's `CLAUDE.md` or `AGENTS.md` which
ones apply. This line is often enough:

```markdown
- Style guides: django-style-guide, task-workflow-style-guide
```

To make sure Claude opens them, put the hook in the project. Everyone who clones it then has it, with nothing to install:

```bash
./install.sh --project ~/my-project --hook task-workflow-style-guide django-style-guide
```

That adds two files next to the copied skills, `.claude/hooks/require_guides.py` and `.claude/settings.json`. The first edit,
commit or pull request that a guide covers is refused until Claude has loaded the guide, once per session. Later,
`--project` updates the hook with the skills, and `--check` compares it.

- It makes Claude open the guide. It can't make sure that every rule is followed.
- **Start Claude Code in the project's top folder.** It doesn't read a project's settings from a folder above or below it.
- It needs Python 3.9 or later. Without it nothing is blocked, and Claude Code says at the start that the check is off.
- Claude Code asks each person once whether they trust the folder. The hook runs only after that.
- Files changed by a shell command are checked at the commit, not before, and only if the command names them.

## Remove an install on your computer

Before 28 December 2026, `install.sh` could also link the skills into `~/.claude/skills`, and the hook could go into your own
settings. First copy the skills into each project that needs them. Then, in the clone you installed from:

```bash
find ~/.claude/skills -maxdepth 1 -type l -lname "$PWD/*" -print -delete    # only links into this clone
python3 hooks/require_guides.py uninstall                                   # keeps a backup of your settings
```

Restart Claude Code afterwards.

## Older skills

If you have the older `dz-django-style-guide` or `dz-git-workflow` skills, remove them from
`~/.claude/skills` first. They cover the same work, so Claude could load either copy.

`task-to-merge-style-guide` is now called `task-workflow-style-guide`. In a project that has a copy, delete
`.claude/skills/task-to-merge-style-guide`, run `./install.sh --project DIR task-workflow-style-guide`, and use the new name
in its `CLAUDE.md`. Until then the hook accepts the old name.

`flutter-style-guide` is off `main` for now. In a project that has a copy, delete `.claude/skills/flutter-style-guide`.
