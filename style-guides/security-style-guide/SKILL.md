---
name: security-style-guide
description: House style for building security in from the start, for every team - mobile, backend, web, desktop, scripts. Covers secrets and keys, who may see or change what, input from outside, sign-in, personal data, error messages and logs, and packages and builds, with a page for mobile apps and one for servers and websites. Use it whenever code touches a login, a permission, a password, key or token, a form, a file, a link that opens the app, data stored on a device, an API call or personal data, when a secret may have leaked, when a feature is reviewed for safety, and when the user asks "is this safe", "where do I store this token" or "can someone abuse this", even if they don't mention a guide. Not for a full audit or penetration test, and not for wording a report, which is issue-report-style-guide.
license: MIT, Copyright (c) 2026 ATDD-DEV
metadata:
  covers-files: "*.py, *.js, *.jsx, *.mjs, *.cjs, *.ts, *.tsx, *.vue, *.svelte, *.html, *.php, *.rb, *.go, *.rs, *.java, *.kt, *.kts, *.swift, *.m, *.dart, *.cs, *.c, *.cc, *.cpp, *.h, *.sh, *.ps1, *.sql, *.tf, *.gradle, .env*, */.env*, *.yml, *.yaml, Dockerfile*, */Dockerfile*, *package.json, *requirements*.txt, *pyproject.toml, *AndroidManifest.xml, *Info.plist"
---

# Security style

Most holes are not clever attacks. They are a key left in the code, a check done in the wrong place, or data kept for no
reason. This page is about those, and it holds for any product. The project's own security rules win over it.

**One idea explains most of it: whatever leaves your hands can be read and changed.** An app on a phone, a script in a
browser, a program on a customer's computer: its owner can open it, change it, and send whatever they like. So the part
you control decides, and the part they hold only asks.

| You are working on | Read as well |
|---|---|
| A mobile app | `references/mobile.md` |
| A server, an API or a website | `references/server-and-web.md` |
| Both sides of one feature | Both: the holes are usually in between |
| A desktop program, a script, a tool | This page is enough |

## Before writing the code

Three questions, two minutes. Write the answers in the task when one of them is not obvious.

1. **What here is worth stealing or breaking?** Accounts, money, personal data, a key, the service itself.
2. **Who could try?** A stranger, a signed-in user curious about others, a lost phone, a former colleague.
3. **Where does something you don't control come in?** Each of those places needs a check.

## Secrets and keys

A secret is anything that gives access: a password, an API key, a token, a signing key, a database address with a login.

| Instead of | Do |
|---|---|
| A key in the code, "just for now" | Read it from outside the code: the environment, a secret store, the build system |
| A real `.env` or key file in Git | Commit an example with empty values, and ignore the real one |
| A secret inside an app or a web page | Keep it on a server you control, and let the app ask that server |
| One key for everything | One per purpose and per environment, so that replacing one breaks one thing |
| A key that can do everything | The fewest rights that work |

- A missing secret stops the program with a clear message. It never falls back to a default one.
- Some keys are made to be public, such as a map key in an app. Restrict them at the provider, and note in the code that
  they are public, so that nobody has to guess.

## Who may do what

**Signed in is not the same as allowed.** For each action, ask two things: may this person do this, and may they do it to
*this* item?

- The check happens in the part you control. Hiding a button is good design, not protection.
- Start from "no" and open what is needed. A new screen, route or role that nobody thought about must be closed.
- Put the rule in one place that every path goes through. A rule copied five times is missing in the sixth.
- Test the refusal: a test signs in as the wrong person and expects a "no". A test of the right person proves nothing here.

## What comes from outside

Outside means anything you did not just make yourself: what people type, files, links, notifications, another system's
answer, and data that an older version of your own product saved.

- **Say what is allowed, and refuse the rest.** A list of forbidden things is never complete.
- Check the type, the length and the range where it enters, before using it. Measure a size; don't believe a stated one.
- **Never build a command by gluing text together:** not for a database, a shell, a page or a file path. Pass values
  separately, with the tool made for it.
- Checking in the app helps the user. Checking on the server protects the data. Do both when there are both.

## Signing in

- **Don't invent it.** Use what the platform or framework offers for passwords, sessions and encryption.
- Passwords are stored only as a slow, salted hash (Argon2, bcrypt), so that nobody can read them, you included.
- A session ends: after a time, on sign-out, and everywhere when the password changes.
- Ask again before something serious: changing the email, the password or the second factor, or deleting the account.
- "Wrong email or password", not which of the two. The same goes for "forgot password".

## Personal data

- **The safest data is what you never collected.** For each field: what breaks if we don't ask for it? If nothing, don't.
- Decide how long it is kept when you add it, and what deletes it.
- Encrypted on the way, always. Encrypted where it is stored when losing the device or the copy would hurt someone.
- No real customer data in tests, demos, screenshots or a developer's computer. Invent it.

## Errors and logs

- The person sees what happened and what to do next. The details go to a log that only the team can read.
- When a check fails or cannot run, the answer is "no". An error must never open the door.
- Never log passwords, tokens, whole requests or personal data. Log *who did what, when*, with an ID instead of a name.

| Instead of | Log |
|---|---|
| `login failed for sara@example.com with pass1234` | `login failed, user 4821, wrong password` |
| `request: {…everything…}` | `order 991 refused: not the owner, user 4821` |

## Packages and builds

- Each package runs with your rights. Before adding one: do we need it, is it maintained, is the name spelled right?
- Commit the lock file, so that everyone builds the same thing. Install security updates within days, not at the next release.
- What you ship is built without debug tools, test accounts and test addresses.

## How strict

Most of this is advice, and a project may have a reason to do otherwise. Write the reason next to the code. Five things
have no good exception:

1. No secret in Git, in an app or in a log.
2. The part you control checks every permission.
3. Input is never glued into a command.
4. No home-made password storage or encryption.
5. No protection is switched off to make something work, not even "only in test", when that code can ship.

## When a secret leaks

1. **Replace it now**, before anything else. Deleting it from the code doesn't help: it stays in the history, in every
   clone and in every installed app.
2. Look at what it was used for since it leaked.
3. Tell the person responsible, even when nothing seems to have happened. If personal data was reachable, there may be a
   legal deadline to report it.
4. Then remove it, and fix how it got there.

## Before you finish

Check the result. Fix what fails, then check again.

1. Read the diff once for secrets only.
2. Try to do it as the wrong person, and with input that is empty, huge and of the wrong kind.
3. Turn off the network, or let the other system fail: does it stay closed?
4. Go through the five of "How strict": does the diff break none of them?

Say in the request what you tried and what you didn't.

## Rails for agents

- Never print a secret, and never put a real one in an example, a test, a commit or a message. Say where it is instead.
- **Found a hole?** Tell the user, privately. Not in a tracker, commit or pull request that others can read.
- When a protection blocks you, stop and say which one. Don't switch it off, and don't go around it.
- Never test against a live system or a real person's account.
- Say what you checked and what you didn't. "No problem found in these files" is honest; "it is secure" is not.
