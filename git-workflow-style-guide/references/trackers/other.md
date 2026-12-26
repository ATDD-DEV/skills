# Adapter: any other tracker or code host

The workflow needs seven things from a tracker and three from a code host. Find how this project does each, then write
the answers into the project's `CLAUDE.md` or `AGENTS.md`, so it is worked out once.

| Tracker | Question |
|---|---|
| Search | How do I look for an existing task? |
| Create | How, with which required fields, and in which project? |
| ID | What does it look like in a branch and in a commit? (Jira and Linear: `PROJ-42`) |
| Read | How do I read a task and its comments? |
| Take | How is it assigned, and which status means "in progress"? |
| Close | Does merging close it (with what text, and is the integration on?), or is it moved by hand? |
| Release | What groups tasks into a release: milestone, fix version, cycle, label? |

| Code host | Question |
|---|---|
| Request | How is one opened: a CLI, an API, or the link `git push` prints? |
| Checks | Where do the results show? |
| Protection | Can `main` refuse direct pushes? If so, turn it on. |

**How to reach it, in order:** a connected tool or integration for that product, then its official CLI, then its API
with credentials the user has already set up. Check the product's current documentation for the exact commands; do not
guess them. Never ask for a token in the chat.

**If you cannot reach it:** ask the user for the ID, prepare the task text or request body for them to paste, and carry
on. Everything on the Git side works without access.

**If merging does not close tasks:** closing is a step in "Finishing", after the merge. Say it is still to do.
