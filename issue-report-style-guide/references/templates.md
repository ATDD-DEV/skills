# Setting up issue templates

Start from `assets/bug.md` and `assets/feature.md`. Two templates are enough for most projects: every extra field is one
more that people fill with "n/a". Make required only what you would otherwise have to ask for: what happens, what should
happen, and where.

If templates already exist, compare them with these and propose the differences. Don't replace them.

| Tracker | Where they go |
|---|---|
| GitHub | `.github/ISSUE_TEMPLATE/bug.md`, starting with a block that has `name:`, `about:` and `labels:`. A form (`bug.yml`) can make fields required |
| GitLab | `.gitlab/issue_templates/Bug.md`, on the default branch |
| Jira | Not a file: fields and any default text are set in the project. Ask its administrator, and keep the text in the repo until then |
| One file per task | Below the header of the task file |
| Anything else | Check its current documentation |

- **Jira has its own fields** for version, environment, severity or priority. Use them, and leave those lines out of the
  description, so there is one place to update.
- **Adapt the words** to the people who report. Non-developers need "which page, and what did you click", not "commit".
- **Say in the template** where security problems go instead, and that passwords and customer data stay out.
- A template that an automated builder reads needs exact *What should happen* lines: they become its tests.
