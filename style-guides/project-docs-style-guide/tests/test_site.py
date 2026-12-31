"""Tests for scaffold.py and the guides' release.sh, with a fake server. No Node and no network needed."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
# On Windows, plain "bash" starts the one of WSL. The scripts are for Git Bash, which comes with Git.
BASH = "bash" if os.name != "nt" else str(Path(subprocess.check_output(["git", "--exec-path"], text=True).strip()).parents[2] / "bin/bash.exe")
URL = ["--title", "Shop's docs", "--url", "https://docs.example.com"]


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.root = self.tmp / "shop"
        self.root.mkdir()
        self.site = self.root / "docs"

    def scaffold(self, *args, code=0):
        out = subprocess.run([sys.executable, str(SKILL / "scripts/scaffold.py"), ".", *args], cwd=self.root, capture_output=True, encoding="utf-8")
        self.assertEqual(out.returncode, code, out.stdout + out.stderr)
        return out.stdout + out.stderr


class TestScaffold(Base):
    def config(self, guide="user"):
        return (self.site / f"{guide}_guide/.vitepress/config.ts").read_text(encoding="utf-8")

    def test_fills_every_placeholder(self):
        self.scaffold(*URL, "--locales", "en,fr,ar", "--repo-url", "https://github.com/org/shop", "--branch", "develop", "--github-pages")
        self.assertIn("const PRODUCT = 'Shop\\'s docs';", (self.site / "guide.config.ts").read_text(encoding="utf-8"))
        self.assertIn("https://github.com/org/shop/edit/develop/docs/developer_guide/:path", self.config("developer"))
        self.assertIn("fr: {name: 'Guide utilisateur', description: 'Comment utiliser Shop\\'s docs,", self.config())
        self.assertIn("reviewed: false", (self.site / "user_guide/ar/index.md").read_text(encoding="utf-8"))
        self.assertIn("branches: [develop]", (self.root / ".github/workflows/docs.yml").read_text())
        self.assertTrue(os.access(self.site / "scripts/release.sh", os.X_OK))
        for p in [*self.root.rglob("*")]:
            if p.is_file():
                self.assertIsNone(re.search(r"__[A-Z_]+__", p.read_text(encoding="utf-8", errors="ignore")), p)

    def test_git_ignores_what_vitepress_makes(self):
        self.scaffold(*URL)
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        made = [f"docs/{g}_guide/.vitepress/cache/deps/vue.js" for g in ("user", "developer")] + ["docs/build/user_guide/index.html", "docs/node_modules/x.js"]
        out = subprocess.run(["git", "check-ignore", *made], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(out.stdout.split(), made)

    def test_leaves_existing_docs_alone(self):
        (self.site / "ops").mkdir(parents=True)
        (self.site / "notes.md").write_text("old\n")
        (self.site / "الطلب.md").touch()
        (self.site / "ops/deploy.md").write_text("old\n")
        self.assertIn("left as it was: notes.md, ops, الطلب.md", self.scaffold(*URL))
        self.assertEqual((self.site / "notes.md").read_text() + (self.site / "ops/deploy.md").read_text(), "old\nold\n")

    def test_changes_nothing_when_a_name_is_taken(self):
        for taken in ("Makefile", "user_guide/index.md", "theme", "../.github/workflows/docs.yml"):
            with self.subTest(taken):
                shutil.rmtree(self.root); self.root.mkdir()
                path = self.site / taken
                path.parent.mkdir(parents=True, exist_ok=True)
                self.site.mkdir(exist_ok=True)
                path.resolve().parent.mkdir(parents=True, exist_ok=True)
                path.resolve().write_text("mine")
                before = sorted(self.root.rglob("*"))
                self.assertIn(Path(taken).name, self.scaffold(*URL, "--github-pages", code=1))
                self.assertEqual(sorted(self.root.rglob("*")), before)
                self.assertEqual(path.resolve().read_text(), "mine")

    def test_rejects_bad_options(self):
        for bad in (["--url", "https://docs.example.com/sub"], ["--base-url", "docs"], ["--locales", "ar,en"], ["--locales", "en,de"],
                    ["--guides", "admin"], ["--guides", "developer", "--github-pages"], ["--url", ""], ["--dev-url", "team"]):
            with self.subTest(bad):
                self.scaffold(*URL, *bad, code=1)
                self.assertFalse(self.site.exists())

    def test_one_guide(self):
        self.scaffold("--title", "Shop", "--guides", "developer")
        self.assertFalse((self.site / "user_guide").exists())
        self.assertIn("internal: true,", self.config("developer"))

    def test_other_folder_in_the_workflow(self):
        self.scaffold(*URL, "--dir", "website", "--github-pages")
        workflow = (self.root / ".github/workflows/docs.yml").read_text()
        self.assertIn("working-directory: website", workflow)
        self.assertNotIn("docs/", workflow)

    def test_only_the_user_guide_is_public(self):
        self.scaffold(*URL, "--github-pages")
        self.assertIn("internal: false,", self.config())
        self.assertIn("internal: true,", self.config("developer"))
        self.assertIn("path: docs/build/user_guide\n", (self.root / ".github/workflows/docs.yml").read_text())

    @unittest.skipUnless(shutil.which("make"), "needs make")
    def test_makefile_follows_the_folders(self):
        self.scaffold(*URL)
        (self.site / "admin_guide/.vitepress").mkdir(parents=True)
        (self.site / "admin_guide/.vitepress/config.ts").touch()
        out = subprocess.run(["make", "-C", str(self.site)], capture_output=True, text=True).stdout
        for name in ("make user", "make developer", "make build-admin"):
            self.assertIn(name, out)


STUBS = {
    "node": "echo shop-docs\n",
    # as the real build: every page of an internal guide carries the mark
    "npx": 'echo "npx $*" >> "$LOG"; d="build/$3"; mkdir -p "$d"; echo home > "$d/index.html"\n'
           'case "$3${LEAK:-}" in developer_guide|user_guide1) echo \'<meta name="docs-audience" content="internal">\' > "$d/servers.html" ;; esac\n',
    "ssh": '[ -z "${SSH_FAILS:-}" ] || exit 255\nshift; sh -c "$(printf %s "$*" | sed "s#/home/user#$SERVER#g")"\n',
    # serves $SERVED (the upload folder unless a test says otherwise); any login is accepted
    "curl": 'for u in "$@"; do :; done; echo "curl $u" >> "$LOG"; d="${SERVED:-$SERVER/docs.example.com}"\ncase "$u" in\n'
            'http:*) [ -z "${HTTP_EXIT:-}" ] || exit "$HTTP_EXIT"; printf %s "${HTTP_ANSWER-301 https://docs.example.com/}" ;;\n'
            '*) case "$*" in *--netrc-file*) cat "$d/docs-release.txt" ;;\n'
            '   *) printf "HTTP/2 %s\\r\\n" "${HTTPS_CODE:-401}"; sed -nE "s/^Header always set (X-Docs-Release) .(.*)./\\1: \\2/p" "$d/.htaccess" ;; esac ;; esac\n',
    "rsync": 'echo "rsync $*" >> "$LOG"; a=(); for x in "$@"; do a+=("$(printf %s "$x" | sed "s#^[^ ]*:/home/user#$SERVER#")"); done\nexec "$RSYNC" "${a[@]}"\n',
}


@unittest.skipUnless(shutil.which("rsync") and shutil.which("zip") and shutil.which("make"), "needs rsync, zip and make")
class TestRelease(Base):
    def setUp(self):
        super().setUp()
        self.scaffold(*URL, "--dev-url", "https://docs.example.com")
        (self.site / "node_modules").mkdir()
        self.server, self.log, bin_ = self.tmp / "server", self.tmp / "log", self.tmp / "bin"
        self.server.mkdir(); bin_.mkdir(); self.log.touch()
        for name, body in STUBS.items():
            (bin_ / name).write_text("#!/usr/bin/env bash\n" + body)
            (bin_ / name).chmod(0o755)
        self.env = {**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "SERVER": str(self.server), "LOG": str(self.log),
                    "RSYNC": shutil.which("rsync")}
        self.live = self.server / "docs.example.com"
        self.login = self.tmp / "login"
        self.login.write_text("machine docs.example.com login u password p\n")
        self.protected = ["--host-protected", "--netrc", str(self.login)]

    def release(self, *args, code=0, **env):
        out = subprocess.run([BASH, str(self.site / "scripts/release.sh"), *args], capture_output=True, text=True, env={**self.env, **env})
        self.assertEqual(out.returncode, code, out.stdout + out.stderr)
        return out.stdout + out.stderr

    def upload(self, *args, kind="user", path="/home/user/docs.example.com", **kw):
        return self.release(kind, "--rsync", f"me@host:{path}", *args, **kw)

    def test_no_default(self):
        self.assertIn("name the guide", self.release(code=1))
        self.release("user", "developer", code=1)
        self.release("admin", code=1)
        self.release("../user", code=1)
        self.assertEqual(self.log.read_text(), "")

    def test_zip(self):
        self.assertNotIn("WARNING", self.release("user"))
        self.assertEqual(len(list(self.site.glob("shop-docs-user-*.zip"))), 1)
        self.assertIn("WARNING", self.release("developer"))

    def test_first_upload_then_update_removes_old_pages(self):
        self.upload()
        self.assertTrue((self.live / "docs-release.txt").read_text().startswith("shop-docs-user "))
        (self.live / "old.html").write_text("old")
        (self.live / ".well-known").mkdir()
        self.assertIn("old.html", self.upload("--dry-run"))
        self.assertTrue((self.live / "old.html").exists())
        self.upload()
        self.assertFalse((self.live / "old.html").exists())
        self.assertTrue((self.live / ".well-known").exists())

    def test_never_replaces_someone_elses_files(self):
        self.live.mkdir()
        (self.live / ".htaccess").write_text("mine")
        self.assertIn("would delete", self.upload(code=1))
        self.assertEqual((self.live / ".htaccess").read_text(), "mine")
        self.assertEqual(self.log.read_text(), "")

    def test_new_cpanel_folder_counts_as_empty(self):
        (self.live / ".well-known").mkdir(parents=True)
        (self.live / "cgi-bin").mkdir()
        self.upload()
        self.assertTrue((self.live / "index.html").exists())

    def test_refuses_dangerous_targets(self):
        for path in ("/", "/home/user", "/home/user/", "/home/user/public_html", "/home/user/public_html/", "/var/www/html", "/etc/nginx",
                     "/home/user/../x/y", "/home/user/a b", "/home/user/x;id", "relative", "/home/user/$(id)", "/home/user/x'y"):
            with self.subTest(path):
                self.upload(path=path, code=1)
        self.release("user", "--rsync", "-oProxyCommand=x:/home/user/docs", code=1)
        self.release("user", "--rsync", "/home/user/docs", code=1)
        self.assertEqual(self.log.read_text(), "")

    def test_stops_when_the_host_cannot_be_read(self):
        self.upload(code=1, SSH_FAILS="1")
        self.assertEqual(self.log.read_text(), "")

    def test_internal_upload_needs_a_password(self):
        self.assertIn("readable by anyone", self.upload(kind="developer", code=1))
        self.assertFalse(self.live.exists())
        shutil.copy(self.site / "deploy/htaccess-internal.example", self.site / "deploy/htaccess-internal")
        self.upload(kind="developer")
        self.assertIn("Require valid-user", (self.live / ".htaccess").read_text())
        self.upload(path="/home/user/help.example.com")  # the user guide next to it has no password rule
        self.assertNotIn("Require valid-user", (self.server / "help.example.com/.htaccess").read_text())

    def test_one_guide_never_replaces_the_other(self):
        self.upload()
        self.assertIn("another guide", self.upload(*self.protected, kind="developer", code=1))
        self.assertFalse((self.live / "servers.html").exists())

    def test_a_guide_says_who_reads_it(self):
        config = self.site / "user_guide/.vitepress/config.ts"
        config.write_text(config.read_text().replace("  internal: false,\n", ""))
        self.assertIn("must say who can read", self.upload(code=1))
        self.assertEqual(self.log.read_text(), "")

    def test_the_server_rules_know_the_path(self):
        config = self.site / "user_guide/.vitepress/config.ts"
        config.write_text(config.read_text().replace("base: '/'", "base: '/help/'"))
        self.upload()
        rules = (self.live / ".htaccess").read_text()
        self.assertIn("ErrorDocument 404 /help/404.html", rules)
        self.assertNotIn("@BASE@", rules)

    def test_password_set_on_the_server_survives(self):
        self.live.mkdir()
        (self.live / ".htaccess").write_text("AuthType Basic")  # written by cPanel
        self.assertIn("would delete", self.upload(code=1))
        for _ in range(2):
            self.upload(*self.protected, kind="developer")
            self.assertEqual((self.live / ".htaccess").read_text(), "AuthType Basic")
        self.assertTrue((self.live / "servers.html").exists())

    def test_internal_pages_wait_until_the_address_asks_for_a_password(self):
        shutil.copy(self.site / "deploy/htaccess-internal.example", self.site / "deploy/htaccess-internal")
        other = self.tmp / "other"  # another protected folder, left by an earlier upload
        other.mkdir()
        (other / ".htaccess").write_text('Header always set X-Docs-Release "0123"\n')
        (other / "docs-release.txt").write_text("shop-docs-developer v1\ncheck: 0123\n")
        bad = [{"HTTPS_CODE": c} for c in ("200", "301", "403", "404", "000")]
        bad += [{"HTTP_ANSWER": a} for a in ("401 ", "200 ", "403 ", "404 ", "500 ", "301 http://docs.example.com/x", "301 ", "")]
        bad += [{"HTTP_EXIT": c} for c in ("6", "28", "35", "52")] + [{"SERVED": str(other)}]
        for env in bad:
            for flags in ([], self.protected):
                with self.subTest(env=env, flags=flags):
                    self.assertIn("No page was sent", self.upload(*flags, kind="developer", code=1, **env))
                    self.assertFalse((self.live / "servers.html").exists())
                    self.assertFalse((self.live / "index.html").exists())
        self.upload(kind="developer")
        self.assertTrue((self.live / "servers.html").exists())
        self.upload(kind="developer", HTTP_EXIT="7")  # nothing listens on port 80

    def test_host_protected_needs_a_login(self):
        self.assertIn("needs --netrc", self.upload("--host-protected", kind="developer", code=1))
        self.upload("--host-protected", "--netrc", str(self.tmp / "missing"), kind="developer", code=1)
        self.assertEqual(self.log.read_text(), "")

    def test_which_address_is_asked(self):
        self.upload(*self.protected, kind="developer")
        self.assertIn("curl https://docs.example.com/docs-release.txt?", self.log.read_text())
        self.upload(*self.protected, "--check-url", "https://team.example.com/x/", kind="developer")
        self.assertIn("curl https://team.example.com/x/docs-release.txt?", self.log.read_text())
        self.upload(*self.protected, "--check-url", "https://team.example.com:8443", kind="developer")
        self.assertIn("curl http://team.example.com/docs-release.txt?", self.log.read_text())
        self.assertIn("in the clear", self.upload(*self.protected, "--check-url", "http://team.example.com", kind="developer", code=1))
        self.log.write_text("")
        self.upload(path="/home/user/help.example.com")  # the user guide has nothing to protect
        self.assertNotIn("curl", self.log.read_text())

    def test_leaking_public_build_is_not_uploaded(self):
        self.assertIn("pages marked internal", self.upload(code=1, LEAK="1"))
        self.assertFalse(self.live.exists())


if __name__ == "__main__":
    unittest.main()
