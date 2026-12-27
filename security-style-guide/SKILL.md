---
name: security-style-guide
description: The security basics every project needs, on any stack - secrets, who may see or change what, outside input, passwords, error messages and logs, and dependencies. Use it whenever code handles a login, a permission, a password, key or token, a form, an upload, an API route or personal data, when a secret may have leaked, and when the user asks "is this safe" or "is this secure", even if they don't mention a guide. Not for a full security audit, and not for wording a report, which is issue-report-style-guide.
---

# Security basics

Six habits for every project, whatever its size or stack. They prevent the common mistakes; they don't replace a security
review. If the project has its own security rules, follow those.

1. **Keep secrets out of the code.** Passwords, keys and tokens come from the environment or a secret store, never from Git.
   Commit a `.env.example` with empty values, and ignore the real `.env`.
2. **Check permission on the server, every time.** Being logged in is not enough: check that this person may see or change
   *this* item. Hiding a button protects nothing.
3. **Don't trust what comes from outside.** Forms, URLs, uploads and other systems' answers can hold anything. Check them on
   the server, and let the framework build queries and pages: never paste input into SQL, HTML or a shell command.
4. **Use the framework's login and password tools.** Don't write your own password storage, sessions or encryption.
5. **Say little when something fails.** Users get a simple message; the details go to the log. Never log passwords, tokens or
   more personal data than you need. Debug mode is off in production, and the site uses HTTPS.
6. **Keep dependencies up to date.** Add only packages you need, from a source you know, and install security updates soon.

## Before you open a pull request

- Is there a secret in the diff?
- What happens when someone opens another person's item by changing the ID in the address? Try it, or write a test for it.
- What happens with input that is empty, very long or the wrong type?

## If a secret leaks

**Replace it first**, then clean up. Deleting it from the code is not enough: it stays in the Git history and in every clone.

## For agents

- Never print a secret or put a real one in an example, a test or a commit.
- Found a security hole? Tell the user privately, not in a tracker or pull request others can read. Don't fix it unasked.
- Don't turn off a protection (a permission check, CSRF, certificate checks) to make something work. Say what blocks you.
- Say what you checked and what you didn't. Never call code "secure" because these six points pass.
