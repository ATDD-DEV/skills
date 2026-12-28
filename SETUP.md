# Set up the skills in a project

To let Claude do it, paste the prompt from the [README](README.md#install-in-a-project). To do it yourself, go to
[Do it yourself](#do-it-yourself).

## Steps for Claude

Someone asked you to install these skills in their project, or to bring them up to date. Follow these steps in order. The rest
of this page is background. "The clone" is the copy of this repository that you are reading.

1. If `.claude`, `CLAUDE.md` or `AGENTS.md` has uncommitted changes in the project, show them and stop.
2. Check the clone. It must be outside the project: if it isn't, move it to a temporary folder. It needs its whole history: if
   `git rev-parse --is-shallow-repository` prints `true` there, run `git fetch --unshallow`. If it was there before you
   started, run `git pull` in it.
3. If the project already has some of the skills, run the clone's `install.sh` with `--project` and `--check`. For one reported as
   `GONE`, see [Older skills](#older-skills).
4. Look at the project and tell the person which skills fit it, with one reason for each. Wait for their answer.
5. Run the clone's `install.sh` with `--project`, `--hook` and the skills they chose. If it refuses, show its message and stop.
   Don't copy or change the files yourself, and don't install anything in `~/.claude`.
6. In `CLAUDE.md` (or `AGENTS.md` if that is what the project uses), add or update the one line that names the guides, without
   `-style-guide`. For example: `- Style guides: django, task-workflow`
7. Run `install.sh` with `--project` and `--check`, show what changed in Git, and repeat any note the script printed
   that still applies.
8. Delete the clone if you made it for this. Don't commit: the person reviews it first. Tell them to restart Claude Code
   afterwards.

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
```

Run `git pull` in the clone first. The script never commits, and stops without changing anything when a copy was edited in
the project, is newer than your clone, or would be ignored by the project's `.gitignore`. The project doesn't need the clone
afterwards: only the person who updates the copies does.

- **Everyone who can read the project can read the copies**, clients included.
- **Change a skill here, not in the project.** Then update the copies, through a pull request in each project.
- **A skill in `~/.claude/skills` hides the project's copy** with the same name, so you would follow other rules than your
  team. The script says when you have one. [Remove it](#remove-an-install-on-your-computer).
- If the project formats or lints every file, leave out `.claude/skills`: a reformatted copy counts as edited.

## Make Claude open the guides

Claude decides by itself when to load a skill, and sometimes doesn't. Say in the project's `CLAUDE.md` or `AGENTS.md` which
ones apply. This line is often enough:

```markdown
- Style guides: django, task-workflow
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
