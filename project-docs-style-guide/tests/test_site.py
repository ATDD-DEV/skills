"""Tests for scaffold.py and the site's release.sh, with a fake server. No Node and no network needed."""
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
        out = subprocess.run([sys.executable, str(SKILL / "scripts/scaffold.py"), ".", *args], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(out.returncode, code, out.stdout + out.stderr)
        return out.stdout + out.stderr


class TestScaffold(Base):
    def test_fills_every_placeholder(self):
        self.scaffold(*URL, "--locales", "en,fr,ar", "--repo-url", "https://github.com/org/shop", "--branch", "develop", "--github-pages")
        config = (self.site / "docusaurus.config.ts").read_text()
        self.assertIn("title: 'Shop\\'s docs'", config)
        self.assertIn("const LOCALES: string[] = ['en', 'fr', 'ar'];", config)
        self.assertIn("https://github.com/org/shop/edit/develop/docs/", config)
        workflow = (self.root / ".github/workflows/docs.yml").read_text()
        self.assertIn("branches: [develop]", workflow)
        for p in [*self.root.rglob("*")]:
            if p.is_file():
                self.assertIsNone(re.search(r"__[A-Z_]+__", p.read_text(errors="ignore")), p)

    def test_refuses_a_folder_that_holds_something(self):
        self.site.mkdir()
        (self.site / "notes.md").write_text("old\n")
        self.assertIn("notes.md", self.scaffold(*URL, code=1))
        self.assertEqual([p.name for p in self.site.iterdir()], ["notes.md"])

    def test_rejects_bad_options(self):
        for bad in (["--url", "https://docs.example.com/sub"], ["--base-url", "docs"], ["--locales", "ar,en"]):
            with self.subTest(bad):
                self.scaffold(*URL, *bad, code=1)
                self.assertFalse(self.site.exists())

    def test_other_folder_in_the_workflow(self):
        self.scaffold(*URL, "--dir", "website", "--github-pages")
        workflow = (self.root / ".github/workflows/docs.yml").read_text()
        self.assertIn("working-directory: website", workflow)
        self.assertNotIn("docs/", workflow)

    def test_a_plain_build_is_public(self):
        self.scaffold(*URL, "--github-pages")
        scripts = json.loads((self.site / "package.json").read_text())["scripts"]
        self.assertEqual(scripts["build"], "docusaurus build")
        self.assertIn("DOCS_INTERNAL=1", scripts["build:internal"])
        self.assertIn("process.env.DOCS_INTERNAL !== '1'", (self.site / "docusaurus.config.ts").read_text())
        self.assertNotIn("internal", (self.root / ".github/workflows/docs.yml").read_text())


STUBS = {
    "node": "echo shop-docs\n",
    # as the real build: developer pages only in the internal one
    "npm": 'echo "npm $*" >> "$LOG"; rm -rf build; mkdir -p build; echo home > build/index.html\n'
           '[ "$2" != build:internal ] && [ -z "${LEAK:-}" ] || { mkdir -p build/dev; echo secret > build/dev/index.html; }\n',
    "ssh": '[ -z "${SSH_FAILS:-}" ] || exit 255\nshift; sh -c "$(printf %s "$*" | sed "s#/home/user#$SERVER#g")"\n',
    # serves $SERVED (the upload folder unless a test says otherwise); any login is accepted
    "curl": 'for u in "$@"; do :; done; echo "curl $u" >> "$LOG"; d="${SERVED:-$SERVER/docs.example.com}"\ncase "$u" in\n'
            'http:*) [ -z "${HTTP_EXIT:-}" ] || exit "$HTTP_EXIT"; printf %s "${HTTP_ANSWER-301 https://docs.example.com/}" ;;\n'
            '*) case "$*" in *--netrc-file*) cat "$d/docs-release.txt" ;;\n'
            '   *) printf "HTTP/2 %s\\r\\n" "${HTTPS_CODE:-401}"; sed -nE "s/^Header always set (X-Docs-Release) .(.*)./\\1: \\2/p" "$d/.htaccess" ;; esac ;; esac\n',
    "rsync": 'echo "rsync $*" >> "$LOG"; a=(); for x in "$@"; do a+=("$(printf %s "$x" | sed "s#^[^ ]*:/home/user#$SERVER#")"); done\nexec "$RSYNC" "${a[@]}"\n',
}


@unittest.skipUnless(shutil.which("rsync") and shutil.which("zip"), "needs rsync and zip")
class TestRelease(Base):
    def setUp(self):
        super().setUp()
        self.scaffold(*URL)
        (self.site / "node_modules").mkdir()
        self.server, self.log, bin_ = self.tmp / "server", self.tmp / "log", self.tmp / "bin"
        self.server.mkdir(); bin_.mkdir(); self.log.touch()
        for name, body in STUBS.items():
            (bin_ / name).write_text("#!/usr/bin/env bash\n" + body)
            (bin_ / name).chmod(0o755)
        self.env = {**os.environ, "PATH": f"{bin_}:{os.environ['PATH']}", "SERVER": str(self.server), "LOG": str(self.log),
                    "RSYNC": shutil.which("rsync")}
        self.env.pop("DOCS_INTERNAL", None)
        self.live = self.server / "docs.example.com"
        self.login = self.tmp / "login"
        self.login.write_text("machine docs.example.com login u password p\n")
        self.protected = ["--host-protected", "--netrc", str(self.login)]

    def release(self, *args, code=0, **env):
        out = subprocess.run(["bash", str(self.site / "scripts/release.sh"), *args], capture_output=True, text=True, env={**self.env, **env})
        self.assertEqual(out.returncode, code, out.stdout + out.stderr)
        return out.stdout + out.stderr

    def upload(self, *args, kind="--public", path="/home/user/docs.example.com", **kw):
        return self.release(kind, "--rsync", f"me@host:{path}", *args, **kw)

    def test_no_default(self):
        self.assertIn("say who will read it", self.release(code=1))
        self.release("--public", "--internal", code=1)
        self.assertEqual(self.log.read_text(), "")

    def test_zip(self):
        self.release("--public")
        self.assertEqual(len(list(self.site.glob("shop-docs-public-*.zip"))), 1)
        self.assertIn("WARNING", self.release("--internal"))

    def test_first_upload_then_update_removes_old_pages(self):
        self.upload()
        self.assertTrue((self.live / "docs-release.txt").read_text().startswith("shop-docs public"))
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
        self.release("--public", "--rsync", "-oProxyCommand=x:/home/user/docs", code=1)
        self.release("--public", "--rsync", "/home/user/docs", code=1)
        self.assertEqual(self.log.read_text(), "")

    def test_stops_when_the_host_cannot_be_read(self):
        self.upload(code=1, SSH_FAILS="1")
        self.assertEqual(self.log.read_text(), "")

    def test_internal_upload_needs_a_password(self):
        self.assertIn("readable by anyone", self.upload(kind="--internal", code=1))
        self.assertFalse(self.live.exists())
        shutil.copy(self.site / "deploy/htaccess-internal.example", self.site / "deploy/htaccess-internal")
        self.upload(kind="--internal")
        self.assertIn("Require valid-user", (self.live / ".htaccess").read_text())
        self.upload()  # back to public: no password rule, no developer pages
        self.assertNotIn("Require valid-user", (self.live / ".htaccess").read_text())
        self.assertFalse((self.live / "dev").exists())

    def test_password_set_on_the_server_survives(self):
        self.live.mkdir()
        (self.live / ".htaccess").write_text("AuthType Basic")  # written by cPanel
        self.assertIn("would delete", self.upload(code=1))
        for _ in range(2):
            self.upload(*self.protected, kind="--internal")
            self.assertEqual((self.live / ".htaccess").read_text(), "AuthType Basic")
        self.assertTrue((self.live / "dev").exists())

    def test_developer_pages_wait_until_the_address_asks_for_a_password(self):
        shutil.copy(self.site / "deploy/htaccess-internal.example", self.site / "deploy/htaccess-internal")
        other = self.tmp / "other"  # another protected folder, left by an earlier upload
        other.mkdir()
        (other / ".htaccess").write_text('Header always set X-Docs-Release "0123"\n')
        (other / "docs-release.txt").write_text("shop-docs internal v1\ncheck: 0123\n")
        bad = [{"HTTPS_CODE": c} for c in ("200", "301", "403", "404", "000")]
        bad += [{"HTTP_ANSWER": a} for a in ("401 ", "200 ", "403 ", "404 ", "500 ", "301 http://docs.example.com/x", "301 ", "")]
        bad += [{"HTTP_EXIT": c} for c in ("6", "28", "35", "52")] + [{"SERVED": str(other)}]
        for env in bad:
            for flags in ([], self.protected):
                with self.subTest(env=env, flags=flags):
                    self.assertIn("No developer page was sent", self.upload(*flags, kind="--internal", code=1, **env))
                    self.assertFalse((self.live / "dev").exists())
                    self.assertFalse((self.live / "index.html").exists())
        self.upload(kind="--internal")
        self.assertTrue((self.live / "dev").exists())
        self.upload(kind="--internal", HTTP_EXIT="7")  # nothing listens on port 80

    def test_host_protected_needs_a_login(self):
        self.assertIn("needs --netrc", self.upload("--host-protected", kind="--internal", code=1))
        self.upload("--host-protected", "--netrc", str(self.tmp / "missing"), kind="--internal", code=1)
        self.assertEqual(self.log.read_text(), "")

    def test_which_address_is_asked(self):
        self.upload(*self.protected, kind="--internal")
        self.assertIn("curl https://docs.example.com/docs-release.txt?", self.log.read_text())
        self.upload(*self.protected, "--check-url", "https://team.example.com/x/", kind="--internal")
        self.assertIn("curl https://team.example.com/x/docs-release.txt?", self.log.read_text())
        self.upload(*self.protected, "--check-url", "https://team.example.com:8443", kind="--internal")
        self.assertIn("curl http://team.example.com/docs-release.txt?", self.log.read_text())
        self.assertIn("in the clear", self.upload(*self.protected, "--check-url", "http://team.example.com", kind="--internal", code=1))
        self.log.write_text("")
        self.upload()  # the public site has nothing to protect
        self.assertNotIn("curl", self.log.read_text())

    def test_leaking_public_build_is_not_uploaded(self):
        self.assertIn("developer docs found", self.upload(code=1, LEAK="1"))
        self.assertFalse(self.live.exists())


if __name__ == "__main__":
    unittest.main()
