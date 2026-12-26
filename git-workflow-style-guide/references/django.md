# Django-specific notes

Load only for Django projects.

- **Migrations on merge:** two branches that each add `0012_*` raise no git conflict but split the migration graph.
  Before merging a task branch run `python manage.py makemigrations --check` after the rebase.
- **Switching branches:** migrations the old branch applied to the dev database stay applied. The test runner builds
  its own database, so tests are unaffected, but the dev server on the next branch can trip over the extra schema.
  Before leaving a branch that added a migration, unapply it: `python manage.py migrate <app> <its last migration
  on main>`. If `requirements*.txt` or the Docker files differ between branches, rebuild after switching.
- **Worktrees:** each needs its own `.venv`, `.env`, local database, dev-server port and a distinct session cookie
  name (cookies are not isolated by port). A Compose stack that bind-mounts the checkout cannot run twice
  (`references/git.md`, "Worktrees"). A setup script is worth writing if you use worktrees often.
- **Release gate:** CI uses the same DB engine as production and runs `python manage.py check --deploy`; migrations
  are reviewed; the deployed site exposes a health endpoint (e.g. `/health/`) that reports the release tag.
- **Artifact:** a zip is named with the tag, e.g. `site-v1.4.0.zip`.
