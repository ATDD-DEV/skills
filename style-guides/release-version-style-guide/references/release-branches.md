# Release branches

Use them when a released version must get fixes while `main` already holds other work: customers who upgrade on their own
schedule, self-hosted installs, a support promise. If everyone runs the newest version, tag on `main` instead: every
release branch is a second place where a fix can be forgotten.

```
main ──●──●──●──●──●──●──►            development, through requests
             │
             └─► release/1.5 ──●──●──►  the version commit, then only fixes
                               │  │
                          v1.5.0  v1.5.1
```

- **The lines never merge.** A release branch gets two kinds of commit: "Release X.Y.Z", and fixes cherry-picked from
  `main`. Never a feature.
- **Fix on `main` first,** then `git cherry-pick -x <commit>` onto the release branch. The other way round, the next
  release brings the bug back. A fix that cannot apply to `main` is made on the release branch only; say why.
- **Keep dates out of changelog headings,** so the entry is the same on both lines and doesn't conflict.

## Cutting 1.5.0

1. On an up-to-date, clean `main`, with the changelog entry in place and the tests passing:
   `git switch -c release/1.5 origin/main --no-track`.
2. Set the version, commit "Release 1.5.0", run `release_check.sh 1.5.0 --in <version file> --not-pushed`, tag.
3. Problems found now are fixed on `main` and cherry-picked. The tag may move until it is pushed, never after.
4. Push the branch and the tag. Send `main`'s next development version (`1.6.0-dev`) as a normal request.

## Patching 1.5.1, or an old version that has no branch yet

1. No branch: `git switch -c release/1.5 v1.5.0`. **Start from the tag,** not from `main`.
2. Cherry-pick the fix. Add the `v1.5.1` entry to the changelog on both lines.
3. Test, set the version, commit, check, tag and push as above.
4. Check whether other supported versions need the same fix. Write down which versions are supported; an unwritten
   promise tends to mean all of them.

A script for these steps is worth writing once they have been done by hand twice. It should refuse to run on a dirty
tree, run the tests before it changes anything, and never push.
