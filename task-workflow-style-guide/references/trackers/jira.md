# Adapter: Jira

Jira holds the tasks; the code host is separate, so read its adapter too (GitHub, GitLab or other) for requests. IDs
are Jira keys, always in capitals: `PROJ-42`. The project declares its key and site:

```markdown
- Tasks: jira, project PROJ at example.atlassian.net
```

## Reaching it

Use the first that works, and say which one you used:

1. **A connected Atlassian tool or integration** in this session.
2. **An official CLI**, already signed in. Atlassian recommends `twg` (Teamwork Graph CLI) and plans to retire `acli`.
   `twg` command names still change between versions: check `twg jira workitem --help` before using one.
3. **Neither:** ask the user for the key, and prepare the summary and description for them to paste. Never invent a
   key, never ask for a token in the chat, and carry on with the Git side.

Both CLIs are documented for Jira Cloud. For a self-hosted Jira (Data Center), ask how the team reaches it.

| Step | `acli` |
|---|---|
| Search first | `acli jira workitem search --jql 'project = PROJ AND text ~ "<words>"'` |
| Log | `acli jira workitem create --project PROJ --type Bug --summary "<problem>" --description-file <file>` |
| Read | `acli jira workitem view PROJ-42 --fields "*navigable,comment"` |
| What is open | `acli jira workitem search --jql 'project = PROJ AND statusCategory != Done' --paginate` |
| Take it | `acli jira workitem assign --key PROJ-42 --assignee "@me"` |
| Change status | `acli jira workitem transition --key PROJ-42 --status "<status>"` |

- **Types, statuses and required fields differ per project.** Look them up; don't assume "Done" or "In Progress" exist.
- `acli` descriptions are plain text or Atlassian Document Format, not Markdown.
- `assign`, `edit` and `transition` also accept `--jql`, which changes **every** match. Use `--key` instead.

## Linking Git to Jira

This needs the code host connected to Jira, which an administrator does once. Then the key is the link:

- **Branch:** `fix/PROJ-42-export-timeout`. **Commit:** `Refs: PROJ-42`.
- **Request:** put the key at the end of the title: `fix(export): stop big exports timing out (PROJ-42)`.

## Closing

**Merging does not close a Jira task by itself.** `Closes PROJ-42` means nothing to GitHub or GitLab. Find out which of
these the project uses, and write it next to `Tasks:` in the workflow block:

- **An automation rule** in Jira with the "Pull request merged" trigger moves the task. Check that it ignores a request
  merged into a branch other than `main`, or a stacked request closes its task early.
- **No rule:** after the merge, propose the status change as the last step of "Finishing". Until then, say it is open.

Don't put smart-commit commands such as `PROJ-42 #close` in commits: they act on the commit, not on the merge.

## Releases and shared projects

- A release is a **fix version** (Releases in the project). Set it in Jira if your tool cannot.
- Other teams, managers and clients may read the project, and changes notify people. Show the text before creating a
  task. Never change workflows, boards, sprints or other people's tasks unless asked.
