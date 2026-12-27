# Servers, APIs and websites

Read `SKILL.md` first. A server is reachable by everyone, all day, and holds everyone's data. The code in the browser is in
the visitor's hands, like an app on a phone.

## Who may see this item

The most common serious hole: `/orders/991` belongs to someone else, and changing the number is enough to read it.

- Fetch the item through its owner ("order 991 *of this user*"), not first the item and then maybe a check.
- Lists, searches, exports, file downloads and admin actions need the same rule as the page.
- Answer "not found" for what exists but isn't theirs, so that numbers can't be guessed.
- Every route is closed unless it is marked public. A test lists the public ones.

## What comes in

| Comes in | Do |
|---|---|
| Values for a query | Parameters or the ORM, never text put together |
| Text shown on a page | Let the template escape it. Mark as safe only what you wrote yourself |
| A file | Measure its real size, check its content and not only its name, give it a new name, and never run it |
| A file name or path | Look it up by ID. Never open a path that someone sent |
| An address to fetch | Allow known hosts only, or your server will fetch internal pages for a stranger |
| An address to go to after sign-in | Only addresses on your own site |
| A call from another system | Check its signature and its time, and accept the same call twice without harm |
| Fields of a form or an API | Name the ones you accept, so nobody can add `is_admin` |

## What goes out

- An API returns the fields that the screen needs, not the whole record.
- Errors carry a short code and a reference number, not a stack trace, a query or a version.

## Sessions and browsers

- Session cookies are `Secure`, `HttpOnly` and `SameSite`. Don't keep session tokens in `localStorage`: any script on the
  page can read it.
- Keep the framework's CSRF protection on for everything that changes data and signs in with a cookie.
- CORS names the sites that may call you. Never "any site" together with cookies.

## Limits

- Limit what can be tried again and again: sign-in, codes, password resets, sending mail, anything slow or paid.
- Slow down the attempts instead of locking the account, or a stranger can lock people out.
- Cap sizes, page lengths and waiting times.

## In production

- Debug mode off, HTTPS everywhere, default passwords changed.
- The database, the cache and the admin pages are not open to the internet.
- The program runs as a user with few rights, and its database login can do only what it needs.
- Backups are encrypted and kept elsewhere, and someone has restored one. Restoring must not bring back access that was
  taken away.

Many frameworks can check their own settings: in Django, `python manage.py check --deploy`.

More depth: [OWASP Top 10](https://owasp.org/Top10/2025/).
