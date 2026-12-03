"""Comprehensive unit and end-to-end integration tests for AchillesHub."""

from __future__ import annotations

import contextlib
import curses
import gzip
import hashlib
import hmac
import io
import json
import os
import shutil
import stat
import subprocess
import tarfile
import tempfile
import threading
import time
import zipfile
from typing import Any
import unittest
from unittest import mock
import urllib.error
import urllib.parse
import urllib.request

from achilleshub import ah_cli
from achilleshub.auth import SESSION_COOKIE_NAME, generate_pat, hash_password
from achilleshub.git_ops import create_bare_repo, read_blob, repo_disk_path
from achilleshub.github_sync import sync_github_user, sync_repo_bidirectional, sync_repo_pull
from achilleshub.languages import (
    compute_language_stats,
    detect_language,
    explain_achilles_code,
    highlight_code,
    parse_dpl_license,
)
from achilleshub.server import AchillesHubServer


class TestAchillesLanguages(unittest.TestCase):
    def test_aupl_repo_is_primary_not_shell(self) -> None:
        aupl_compiler = "fn compile(src) {\n  emit src\n}\n" * 40
        aupl_tests = "fn test_lexer() {\n  let x = 1\n  return x\n}\n" * 20
        seed_sh = "#!/bin/sh\necho 'bootstrapping'\n"
        ignored_build = "#!/bin/sh\n" + ("echo build\n" * 200)

        stats = compute_language_stats(
            [
                ("compiler/auplc.aupl", len(aupl_compiler), aupl_compiler),
                ("tests/suite.aupl", len(aupl_tests), aupl_tests),
                ("bootstrap/seed.sh", len(seed_sh), seed_sh),
                ("build/generated.sh", len(ignored_build), ignored_build),
                ("node_modules/pkg/index.js", 50000, "console.log(1);"),
                ("package-lock.json", 99999, "{}"),
            ]
        )
        self.assertGreaterEqual(len(stats), 2)
        self.assertEqual(stats[0]["name"], "AUPL")
        self.assertEqual(stats[0]["color"], "#FF6B35")
        self.assertTrue(stats[0]["is_achilles"])
        self.assertGreater(stats[0]["percent"], 90.0)
        self.assertEqual(stats[1]["name"], "Shell")
        self.assertLess(stats[1]["percent"], 10.0)

    def test_saylang_vs_perl_pl_disambiguation(self) -> None:
        say_code = """
        set greeting to "Hello Achilles"
        repeat 3 times
          say greeting
        end
        """
        perl_code = """
        use strict;
        use warnings;
        my $name = "Perl";
        print "Hello $name\\n";
        """
        say_spec = detect_language("examples/hello.pl", say_code)
        perl_spec = detect_language("scripts/legacy.pl", perl_code)
        self.assertIsNotNone(say_spec)
        self.assertIsNotNone(perl_spec)
        self.assertEqual(say_spec.name, "SayLang")
        self.assertEqual(say_spec.color, "#A78BFA")
        self.assertEqual(perl_spec.name, "Perl")

    def test_all_achilles_extensions(self) -> None:
        cases = [
            ("main.aupl", "AUPL", "#FF6B35"),
            ("stage0.bits", "AUPL", "#FF6B35"),
            ("app.kes", "Kestral", "#38BDF8"),
            ("story.say", "SayLang", "#A78BFA"),
            ("script.saylang", "SayLang", "#A78BFA"),
            ("core.ach", "ACH-Cpp", "#F43F5E"),
            ("tool.apy", "AchillesPY", "#FACC15"),
            ("brew.fp", "FirePot", "#FB923C"),
            ("algo.pseudo", "AchillesPseudocode", "#34D399"),
            ("sort.kap", "AchillesPseudocode", "#34D399"),
            ("dpl-6.7.dpl", "DPL", "#C084FC"),
            ("env.ash", "AchSH", "#2DD4BF"),
            ("build.ksh", "KilnSH", "#94A3B8"),
        ]
        for path, expected_name, expected_color in cases:
            spec = detect_language(path, "")
            self.assertIsNotNone(spec, f"Failed to detect {path}")
            self.assertEqual(spec.name, expected_name, f"Wrong lang for {path}")
            self.assertEqual(spec.color, expected_color, f"Wrong color for {path}")
            self.assertTrue(spec.is_achilles)

    def test_dpl_license_parser(self) -> None:
        dpl_text = """
        license "Daniel Publishing License"
        version 6.7
        permit {
          commercial,
          modify,
          distribute
        }
        require {
          attribution,
          license-notice
        }
        forbid {
          liability,
          warranty
        }
        """
        parsed = parse_dpl_license(dpl_text, filename="dpl-6.7.dpl")
        self.assertEqual(parsed["title"], "Daniel Publishing License")
        self.assertEqual(parsed["version"], "6.7")
        self.assertEqual(parsed["permit"], ["commercial", "modify", "distribute"])
        self.assertEqual(parsed["require"], ["attribution", "license-notice"])
        self.assertEqual(parsed["forbid"], ["liability", "warranty"])

    def test_offline_explain_and_highlighter(self) -> None:
        code = 'import std.io\nfn main() {\n  let x = 42\n  emit "ok"\n}\n'
        explained = explain_achilles_code(code, "AUPL", filename="compiler/main.aupl")
        self.assertEqual(explained["language"], "AUPL")
        self.assertIn("main", explained["symbols"])
        self.assertIn("std.io", explained["imports"])
        self.assertGreaterEqual(len(explained["lines"]), 4)

        html_out = highlight_code(code, "AUPL")
        self.assertIn('class="tok-kw"', html_out)
        self.assertIn('class="tok-str"', html_out)
        self.assertIn('class="tok-num"', html_out)
        self.assertIn('id="L1"', html_out)


class TestAchillesHubEndToEnd(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory(prefix="achilleshub-test-")
        self.data_dir = os.path.join(self.tmpdir.name, "data")
        self.server = AchillesHubServer(("127.0.0.1", 0), data_dir=self.data_dir, quiet=True)
        self.port = self.server.server_port
        self.base_url = f"http://127.0.0.1:{self.port}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

        # Seed user + PAT
        db = self.server.app.db
        self.user = db.create_user("alice", hash_password("secret123"), email="alice@achilles.org", is_admin=True)
        self.pat, pat_hash, pat_prefix = generate_pat()
        db.create_token(self.user["id"], "test-pat", pat_hash, pat_prefix)

        # Create public AUPL repo and private Kestral repo
        create_bare_repo(self.data_dir, "AchillesOrg", "AUPL")
        self.aupl_repo = db.create_repo(
            "AchillesOrg", "AUPL", description="Achilles Universal Programming Language", is_private=False
        )
        create_bare_repo(self.data_dir, "AchillesOrg", "KestralPrivate")
        self.priv_repo = db.create_repo(
            "AchillesOrg", "KestralPrivate", description="Private Kestral compiler", is_private=True
        )

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
        self.tmpdir.cleanup()

    def _git_env(self) -> dict[str, str]:
        env = os.environ.copy()
        for k in ("http_proxy", "HTTP_PROXY", "https_proxy", "HTTPS_PROXY", "all_proxy", "ALL_PROXY"):
            env.pop(k, None)
        env.update(
            {
                "NO_PROXY": "127.0.0.1,localhost",
                "no_proxy": "127.0.0.1,localhost",
                "GIT_AUTHOR_NAME": "Alice",
                "GIT_AUTHOR_EMAIL": "alice@achilles.org",
                "GIT_COMMITTER_NAME": "Alice",
                "GIT_COMMITTER_EMAIL": "alice@achilles.org",
                "GIT_TERMINAL_PROMPT": "0",
            }
        )
        return env

    def _git(self, cwd: str, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, env=self._git_env())

    def _http(
        self,
        path: str,
        method: str = "GET",
        data: bytes | None = None,
        headers: dict[str, str] | None = None,
        follow_redirects: bool = True,
    ) -> tuple[int, dict[str, str], str]:
        req = urllib.request.Request(f"{self.base_url}{path}", data=data, method=method)
        for k, v in (headers or {}).items():
            req.add_header(k, v)

        class _NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None

        handlers: list[Any] = [urllib.request.ProxyHandler({})]
        if not follow_redirects:
            handlers.append(_NoRedirect())
        opener = urllib.request.build_opener(*handlers)
        try:
            with opener.open(req, timeout=10) as resp:
                return resp.status, dict(resp.headers.items()), resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            with e:
                return e.code, dict(e.headers.items()), e.read().decode("utf-8", errors="replace")

    def _populate_aupl_via_smart_http(self) -> None:
        work = os.path.join(self.tmpdir.name, "work_aupl")
        os.makedirs(work)
        self._git(work, "init", "-b", "main")
        os.makedirs(os.path.join(work, "compiler"))
        os.makedirs(os.path.join(work, "tests"))
        os.makedirs(os.path.join(work, "bootstrap"))

        with open(os.path.join(work, "README.md"), "w", encoding="utf-8") as f:
            f.write("# AUPL\n\nAchilles Universal Programming Language.\n")
        with open(os.path.join(work, "dpl-6.7.dpl"), "w", encoding="utf-8") as f:
            f.write('license "DPL 6.7"\nversion 6.7\npermit { commercial, modify }\nrequire { attribution }\nforbid { warranty }\n')
        with open(os.path.join(work, "compiler", "auplc.aupl"), "w", encoding="utf-8") as f:
            f.write("import std.ast\n" + ("fn parse_node(x) {\n  let v = x\n  emit v\n}\n" * 35))
        with open(os.path.join(work, "tests", "suite.aupl"), "w", encoding="utf-8") as f:
            f.write("fn test_all() {\n  return true\n}\n" * 15)
        with open(os.path.join(work, "bootstrap", "seed.sh"), "w", encoding="utf-8") as f:
            f.write("#!/bin/sh\necho seed\n")

        self._git(work, "add", ".")
        res_c = self._git(work, "commit", "-m", "Initial AUPL compiler and DPL license")
        self.assertEqual(res_c.returncode, 0, res_c.stderr)

        # Unauthenticated push MUST fail (401)
        unauth_url = f"http://127.0.0.1:{self.port}/AchillesOrg/AUPL.git"
        res_unauth = self._git(work, "push", unauth_url, "main")
        self.assertNotEqual(res_unauth.returncode, 0, "Unauthenticated push should be rejected")

        # Authenticated push with Personal Access Token MUST succeed
        auth_url = f"http://alice:{self.pat}@127.0.0.1:{self.port}/AchillesOrg/AUPL.git"
        res_push = self._git(work, "push", auth_url, "main")
        self.assertEqual(res_push.returncode, 0, f"PAT push failed: {res_push.stderr}")

        # Push a feature branch for PR testing
        self._git(work, "checkout", "-b", "feat/explain")
        with open(os.path.join(work, "compiler", "hello.pl"), "w", encoding="utf-8") as f:
            f.write('set msg to "hello from saylang"\nsay msg\n')
        self._git(work, "add", ".")
        self._git(work, "commit", "-m", "Add SayLang sample")
        res_br = self._git(work, "push", auth_url, "feat/explain")
        self.assertEqual(res_br.returncode, 0, res_br.stderr)

    def test_smart_http_clone_push_and_private_401(self) -> None:
        self._populate_aupl_via_smart_http()

        # Public clone without credentials succeeds
        clone_dir = os.path.join(self.tmpdir.name, "cloned_aupl")
        proc = subprocess.run(
            ["git", "clone", f"http://127.0.0.1:{self.port}/AchillesOrg/AUPL.git", clone_dir],
            capture_output=True,
            text=True,
            env=self._git_env(),
        )
        self.assertEqual(proc.returncode, 0, f"Public clone failed: {proc.stderr}")
        self.assertTrue(os.path.isfile(os.path.join(clone_dir, "compiler", "auplc.aupl")))

        # Private repo: unauthenticated info/refs returns 401 WWW-Authenticate
        status, hdrs, _ = self._http("/AchillesOrg/KestralPrivate.git/info/refs?service=git-upload-pack")
        self.assertEqual(status, 401)
        self.assertIn("Basic", hdrs.get("WWW-Authenticate", ""))

        # Private repo: push & clone with PAT succeed
        priv_work = os.path.join(self.tmpdir.name, "priv_work")
        os.makedirs(priv_work)
        self._git(priv_work, "init", "-b", "main")
        with open(os.path.join(priv_work, "main.kes"), "w", encoding="utf-8") as f:
            f.write("fn main() { return 0 }\n")
        self._git(priv_work, "add", ".")
        self._git(priv_work, "commit", "-m", "Add Kestral entry")
        priv_auth_url = f"http://alice:{self.pat}@127.0.0.1:{self.port}/AchillesOrg/KestralPrivate.git"
        self.assertEqual(self._git(priv_work, "push", priv_auth_url, "main").returncode, 0)

        priv_clone = os.path.join(self.tmpdir.name, "priv_clone")
        res_priv_clone = subprocess.run(
            ["git", "clone", priv_auth_url, priv_clone],
            capture_output=True,
            text=True,
            env=self._git_env(),
        )
        self.assertEqual(res_priv_clone.returncode, 0, res_priv_clone.stderr)
        self.assertTrue(os.path.isfile(os.path.join(priv_clone, "main.kes")))

    def test_web_ui_language_bar_dpl_explain_issues_prs_and_tunnel_headers(self) -> None:
        self._populate_aupl_via_smart_http()

        # Health & Languages API
        st, _, body = self._http("/api/health")
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(body)["status"], "ok")

        st, _, body = self._http("/api/repos/AchillesOrg/AUPL/languages")
        self.assertEqual(st, 200)
        langs = json.loads(body)["languages"]
        self.assertEqual(langs[0]["name"], "AUPL")
        self.assertGreater(langs[0]["percent"], 90.0)

        # Home page
        st, _, home_html = self._http("/")
        self.assertEqual(st, 200)
        self.assertIn("AchillesOrg / AUPL", home_html)
        self.assertIn("AUPL", home_html)

        # Repo Code page with Cloudflare Tunnel X-Forwarded-* headers
        st, _, repo_html = self._http(
            "/AchillesOrg/AUPL",
            headers={
                "X-Forwarded-Proto": "https",
                "X-Forwarded-Host": "git.achilles.dev",
            },
        )
        self.assertEqual(st, 200)
        self.assertIn("https://git.achilles.dev/AchillesOrg/AUPL.git", repo_html)
        self.assertIn("DPL 6.7", repo_html)
        self.assertIn("commercial", repo_html)
        self.assertIn("attribution", repo_html)
        self.assertIn("Achilles Universal Programming Language.", repo_html)

        # Blob viewer with syntax highlighting, History & Blame (Explain drawer removed from web chrome)
        st, _, blob_html = self._http("/AchillesOrg/AUPL/blob/main/compiler/auplc.aupl")
        self.assertEqual(st, 200)
        self.assertNotIn("explain-drawer", blob_html)
        self.assertIn("History", blob_html)
        self.assertIn("Blame", blob_html)
        self.assertIn('class="tok-kw"', blob_html)

        # Commits page
        st, _, commits_html = self._http("/AchillesOrg/AUPL/commits/main")
        self.assertEqual(st, 200)
        self.assertIn("Initial AUPL compiler and DPL license", commits_html)

        # Issues & PRs via DB + Web UI
        db = self.server.app.db
        iss = db.create_issue(self.aupl_repo["id"], "Add Kestral backend", "Track **Kestral** codegen", "alice", "enhancement")
        st, _, iss_html = self._http(f"/AchillesOrg/AUPL/issues/{iss['number']}")
        self.assertEqual(st, 200)
        self.assertIn("Add Kestral backend", iss_html)
        self.assertIn("<strong>Kestral</strong>", iss_html)

        pr = db.create_pr(self.aupl_repo["id"], "Add SayLang sample", "Includes `.pl` SayLang file", "feat/explain", "main", "alice")
        st, _, pr_html = self._http(f"/AchillesOrg/AUPL/pulls/{pr['number']}")
        self.assertEqual(st, 200)
        self.assertIn("Add SayLang sample", pr_html)
        self.assertIn("hello from saylang", pr_html)

    def test_settings_toggle_and_default_no_achilles_badges(self) -> None:
        self._populate_aupl_via_smart_http()

        # Default (no cookie): AUPL is detected, but NO ach-badge is rendered anywhere
        for url in ("/", "/AchillesOrg/AUPL", "/AchillesOrg/AUPL/blob/main/compiler/auplc.aupl"):
            st, _, html_body = self._http(url)
            self.assertEqual(st, 200)
            self.assertIn("AUPL", html_body)
            self.assertNotIn('<span class="ach-badge">Achilles</span>', html_body)

        # GET /settings is accessible to guests and shows checkbox unchecked by default
        st, _, settings_html = self._http("/settings")
        self.assertEqual(st, 200)
        self.assertIn("Highlight Achilles languages", settings_html)
        self.assertNotIn('id="highlight_achilles" type="checkbox" name="highlight_achilles" value="1" checked', settings_html)

        # POST /settings with highlight_achilles=1 sets cookie ach_highlight_langs=1
        st, hdrs, _ = self._http(
            "/settings",
            method="POST",
            data=b"highlight_achilles=1",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            follow_redirects=False,
        )
        self.assertEqual(st, 303)
        set_cookie = hdrs.get("Set-Cookie", "")
        self.assertIn("ach_highlight_langs=1", set_cookie)

        # With cookie ach_highlight_langs=1, subtle monochrome Achilles badge appears
        cookie_hdr = {"Cookie": "ach_highlight_langs=1"}
        for url in ("/", "/AchillesOrg/AUPL", "/AchillesOrg/AUPL/blob/main/compiler/auplc.aupl"):
            st, _, html_body = self._http(url, headers=cookie_hdr)
            self.assertEqual(st, 200)
            self.assertIn('<span class="ach-badge">Achilles</span>', html_body)

        # POST /settings with highlight_achilles=0 turns it back off
        st, hdrs, _ = self._http(
            "/settings",
            method="POST",
            data=b"highlight_achilles=0",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            follow_redirects=False,
        )
        self.assertEqual(st, 303)
        self.assertIn("ach_highlight_langs=0", hdrs.get("Set-Cookie", ""))

        st, _, repo_html_off = self._http("/AchillesOrg/AUPL", headers={"Cookie": "ach_highlight_langs=0"})
        self.assertEqual(st, 200)
        self.assertNotIn('<span class="ach-badge">Achilles</span>', repo_html_off)

    def _run_ah(self, argv: list[str], cfg_path: str) -> tuple[int, str, str]:
        old_cfg = os.environ.get("ACHILLESHUB_CONFIG")
        os.environ["ACHILLESHUB_CONFIG"] = cfg_path
        out = io.StringIO()
        err = io.StringIO()
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = ah_cli.main(argv)
        finally:
            if old_cfg is None:
                os.environ.pop("ACHILLESHUB_CONFIG", None)
            else:
                os.environ["ACHILLESHUB_CONFIG"] = old_cfg
        return rc, out.getvalue(), err.getvalue()

    def test_ah_cli_end_to_end(self) -> None:
        self._populate_aupl_via_smart_http()
        cfg_path = os.path.join(self.tmpdir.name, "cli.json")

        # 1. ah auth login (non-interactive) + verify mode 600
        rc, out, err = self._run_ah(
            ["auth", "login", "--host", self.base_url, "--username", "alice", "--token", self.pat],
            cfg_path,
        )
        self.assertEqual(rc, 0, err)
        self.assertTrue(os.path.isfile(cfg_path))
        self.assertEqual(stat.S_IMODE(os.stat(cfg_path).st_mode), 0o600)

        # 2. ah auth status
        rc, out, err = self._run_ah(["auth", "status"], cfg_path)
        self.assertEqual(rc, 0, err)
        self.assertIn("Authenticated as alice", out)

        # 3. ah repo list
        rc, out, err = self._run_ah(["repo", "list"], cfg_path)
        self.assertEqual(rc, 0, err)
        self.assertIn("AchillesOrg/AUPL", out)
        self.assertIn("AUPL", out)

        # 4. ah repo langs
        rc, out, err = self._run_ah(["repo", "langs", "AchillesOrg/AUPL"], cfg_path)
        self.assertEqual(rc, 0, err)
        self.assertIn("AUPL", out)
        self.assertIn("█", out)

        # 5. ah repo clone (including private repo using Bearer extraheader)
        clone_dest = os.path.join(self.tmpdir.name, "ah_cloned_aupl")
        rc, out, err = self._run_ah(["repo", "clone", "AchillesOrg/AUPL", clone_dest], cfg_path)
        self.assertEqual(rc, 0, err)
        self.assertTrue(os.path.isfile(os.path.join(clone_dest, "compiler", "auplc.aupl")))
        # Token must NOT leak into .git/config
        with open(os.path.join(clone_dest, ".git", "config"), "r", encoding="utf-8") as f:
            self.assertNotIn(self.pat, f.read())

        # 6. ah repo create
        rc, out, err = self._run_ah(
            ["repo", "create", "AchillesOrg/CliCreated", "--desc", "Created via ah CLI", "--private"],
            cfg_path,
        )
        self.assertEqual(rc, 0, err)
        self.assertIn("Created AchillesOrg/CliCreated", out)
        self.assertIsNotNone(self.server.app.db.get_repo("AchillesOrg", "CliCreated"))

        # 7. ah issue create & list
        rc, out, err = self._run_ah(
            ["issue", "create", "AchillesOrg/AUPL", "--title", "CLI issue test", "--body", "Body text"],
            cfg_path,
        )
        self.assertEqual(rc, 0, err)
        self.assertIn("Created issue #1", out)

        rc, out, err = self._run_ah(["issue", "list", "AchillesOrg/AUPL"], cfg_path)
        self.assertEqual(rc, 0, err)
        self.assertIn("CLI issue test", out)

        # 8. ah org list & ah search
        rc, out, err = self._run_ah(["org", "list"], cfg_path)
        self.assertEqual(rc, 0, err)
        self.assertIn("AchillesOrg", out)
        self.assertIn("kilnorg", out)

        rc, out, err = self._run_ah(["search", "parse_node"], cfg_path)
        self.assertEqual(rc, 0, err)
        self.assertIn("compiler/auplc.aupl", out)

    def _auth_header(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self.pat}"}

    def test_orgs_seeded_and_crud(self) -> None:
        st, _, orgs_html = self._http("/orgs")
        self.assertEqual(st, 200)
        self.assertIn("AchillesOrg", orgs_html)
        self.assertIn("kilnorg", orgs_html)

        st, _, kiln_html = self._http("/kilnorg", headers=self._auth_header())
        self.assertEqual(st, 200)
        self.assertIn("Kiln GNU/Linux", kiln_html)
        self.assertIn("Sync from GitHub", kiln_html)

        # Create a new org (requires authentication)
        st, hdrs, _ = self._http(
            "/orgs/new",
            method="POST",
            data=urllib.parse.urlencode(
                {
                    "name": "glaze-lab",
                    "display_name": "Glaze Lab",
                    "description": "Desktop experiments",
                    "website": "https://glaze.example.org",
                    "github_org": "glaze-lab",
                    "sync_mode": "pull",
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/x-www-form-urlencoded", **self._auth_header()},
            follow_redirects=False,
        )
        self.assertEqual(st, 303)
        self.assertEqual(hdrs.get("Location"), "/glaze-lab")
        org = self.server.app.db.get_org("glaze-lab")
        self.assertIsNotNone(org)
        self.assertEqual(org["github_org"], "glaze-lab")
        # Creator auto-follows the newly created org
        self.assertTrue(self.server.app.db.is_following_org(self.user["id"], org["id"]))

    def test_expanded_settings_and_secret_safety(self) -> None:
        # POST expanded preferences
        form_data = urllib.parse.urlencode(
            {
                "theme": "light",
                "code_font_size": "15",
                "tab_width": "2",
                "wrap_lines": "1",
                "show_line_numbers": "0",
                "compact_mode": "1",
                "readme_mode": "raw",
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/settings",
            data=form_data,
            method="POST",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        )

        class _NoRedir(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                return None

        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedir())
        try:
            opener.open(req, timeout=10)
            self.fail("Expected 303 redirect")
        except urllib.error.HTTPError as e:
            with e:
                self.assertEqual(e.code, 303)
                cookies = e.headers.get_all("Set-Cookie") or []
        prefs_cookie = next((c for c in cookies if c.startswith("ach_prefs=")), "")
        self.assertTrue(prefs_cookie, f"Missing ach_prefs cookie in {cookies}")
        cookie_pair = prefs_cookie.split(";", 1)[0]

        st, _, html_light = self._http("/", headers={"Cookie": cookie_pair})
        self.assertEqual(st, 200)
        self.assertIn('data-theme="light"', html_light)
        self.assertIn("--code-font-size:15px;--tab-size:2;", html_light)
        self.assertIn("wrap-lines", html_light)
        self.assertIn("hide-line-numbers", html_light)
        self.assertIn("compact-mode", html_light)
        self.assertNotIn('<span class="ach-badge">Achilles</span>', html_light)

        # Save GitHub token, webhook secret & OAuth secret and ensure none ever appear in HTML
        secret_tok = "ghp_super_secret_token_value_12345"
        secret_wh = "whsec_super_secret_98765"
        secret_oauth = "ghoauth_super_secret_54321"
        st, _, _ = self._http(
            "/settings/github",
            method="POST",
            data=urllib.parse.urlencode(
                {
                    "github_token": secret_tok,
                    "github_webhook_secret": secret_wh,
                    "github_oauth_client_id": "Ov23liTestClientId",
                    "github_oauth_client_secret": secret_oauth,
                    "sync_interval_minutes": "10",
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/x-www-form-urlencoded", **self._auth_header()},
            follow_redirects=False,
        )
        self.assertEqual(st, 303)
        st, _, gh_html = self._http("/settings/github", headers=self._auth_header())
        self.assertEqual(st, 200)
        self.assertNotIn(secret_tok, gh_html)
        self.assertNotIn(secret_wh, gh_html)
        self.assertNotIn(secret_oauth, gh_html)
        self.assertIn("Configured", gh_html)
        self.assertIn("Ov23liTestClientId", gh_html)

    def test_repo_settings_and_delete(self) -> None:
        create_bare_repo(self.data_dir, "AchillesOrg", "TempRepo")
        self.server.app.db.create_repo("AchillesOrg", "TempRepo", description="Old desc", is_private=False)

        # Update settings
        st, _, _ = self._http(
            "/AchillesOrg/TempRepo/settings",
            method="POST",
            data=urllib.parse.urlencode(
                {
                    "description": "Updated desc",
                    "visibility": "private",
                    "default_branch": "main",
                    "github_url": "https://github.com/AchillesOrg/TempRepo.git",
                    "sync_mode": "bidirectional",
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/x-www-form-urlencoded", **self._auth_header()},
            follow_redirects=False,
        )
        self.assertEqual(st, 303)
        updated = self.server.app.db.get_repo("AchillesOrg", "TempRepo")
        self.assertEqual(updated["description"], "Updated desc")
        self.assertEqual(updated["is_private"], 1)
        self.assertEqual(updated["sync_mode"], "bidirectional")

        # Delete repo
        st, _, _ = self._http(
            "/AchillesOrg/TempRepo/delete",
            method="POST",
            data=urllib.parse.urlencode({"confirm_name": "TempRepo"}).encode("utf-8"),
            headers={"Content-Type": "application/x-www-form-urlencoded", **self._auth_header()},
            follow_redirects=False,
        )
        self.assertEqual(st, 303)
        self.assertIsNone(self.server.app.db.get_repo("AchillesOrg", "TempRepo"))
        self.assertFalse(os.path.isdir(repo_disk_path(self.data_dir, "AchillesOrg", "TempRepo")))

    def test_bidirectional_sync_and_webhook(self) -> None:
        # 1. Create a local bare "upstream GitHub" repo
        upstream_bare = os.path.join(self.tmpdir.name, "upstream.git")
        subprocess.run(["git", "init", "--bare", "-b", "main", upstream_bare], check=True, capture_output=True)
        upstream_url = f"file://{upstream_bare}"

        # Populate upstream with an initial commit
        up_work = os.path.join(self.tmpdir.name, "up_work")
        os.makedirs(up_work)
        self._git(up_work, "init", "-b", "main")
        with open(os.path.join(up_work, "README.md"), "w", encoding="utf-8") as f:
            f.write("# Upstream v1\n")
        self._git(up_work, "add", ".")
        self._git(up_work, "commit", "-m", "Upstream commit 1")
        self.assertEqual(self._git(up_work, "push", upstream_url, "main").returncode, 0)

        # Link AchillesHub repo to upstream in bidirectional mode
        create_bare_repo(self.data_dir, "kilnorg", "SyncDemo")
        db = self.server.app.db
        db.create_repo("kilnorg", "SyncDemo", github_url=upstream_url, sync_mode="bidirectional")

        # 2. Pull from upstream into AchillesHub
        res = sync_repo_pull(db, self.data_dir, "kilnorg", "SyncDemo", token="")
        self.assertTrue(res["ok"], res)
        local_rpath = repo_disk_path(self.data_dir, "kilnorg", "SyncDemo")
        self.assertEqual(read_blob(local_rpath, "main", "README.md"), b"# Upstream v1\n")

        # 3. Push a new commit to AchillesHub over Smart HTTP -> MUST auto-push back to upstream!
        dev_work = os.path.join(self.tmpdir.name, "dev_work")
        auth_hub_url = f"http://alice:{self.pat}@127.0.0.1:{self.port}/kilnorg/SyncDemo.git"
        res_cl = subprocess.run(["git", "clone", auth_hub_url, dev_work], capture_output=True, text=True, env=self._git_env())
        self.assertEqual(res_cl.returncode, 0, res_cl.stderr)
        with open(os.path.join(dev_work, "LOCAL.txt"), "w", encoding="utf-8") as f:
            f.write("pushed from achilleshub\n")
        self._git(dev_work, "add", ".")
        self._git(dev_work, "commit", "-m", "Local push-back commit")
        res_push = self._git(dev_work, "push", "origin", "main")
        self.assertEqual(res_push.returncode, 0, res_push.stderr)

        # Wait briefly for background push-back thread to finish
        deadline = time.time() + 5.0
        pushed_blob = None
        while time.time() < deadline:
            pushed_blob = read_blob(upstream_bare, "main", "LOCAL.txt")
            if pushed_blob is not None:
                break
            time.sleep(0.1)
        self.assertEqual(pushed_blob, b"pushed from achilleshub\n")

        # 4. Webhook HMAC-SHA256 verification triggers pull
        self._git(up_work, "pull", upstream_url, "main")
        with open(os.path.join(up_work, "WEBHOOK.txt"), "w", encoding="utf-8") as f:
            f.write("pulled via webhook\n")
        self._git(up_work, "add", ".")
        self._git(up_work, "commit", "-m", "Upstream commit for webhook")
        self.assertEqual(self._git(up_work, "push", upstream_url, "main").returncode, 0)

        wh_secret = "test-webhook-secret"
        db.set_setting("github_webhook_secret", wh_secret)
        payload = json.dumps({"repository": {"full_name": "kilnorg/SyncDemo", "clone_url": upstream_url}}).encode("utf-8")

        # Invalid signature -> 403
        st_bad, _, _ = self._http(
            "/api/webhooks/github",
            method="POST",
            data=payload,
            headers={"Content-Type": "application/json", "X-Hub-Signature-256": "sha256=deadbeef"},
        )
        self.assertEqual(st_bad, 403)

        # Valid signature -> 200 & pulls WEBHOOK.txt
        good_sig = "sha256=" + hmac.new(wh_secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()
        st_ok, _, body_ok = self._http(
            "/api/webhooks/github",
            method="POST",
            data=payload,
            headers={"Content-Type": "application/json", "X-Hub-Signature-256": good_sig},
        )
        self.assertEqual(st_ok, 200, body_ok)
        self.assertEqual(read_blob(local_rpath, "main", "WEBHOOK.txt"), b"pulled via webhook\n")

    def test_archives_releases_search_and_md_builder(self) -> None:
        self._populate_aupl_via_smart_http()

        # Tag v1.0.0 in AUPL bare repo
        rpath = repo_disk_path(self.data_dir, "AchillesOrg", "AUPL")
        subprocess.run(
            ["git", "--git-dir", rpath, "tag", "-a", "v1.0.0", "-m", "First AUPL release", "main"],
            check=True,
            capture_output=True,
            env=self._git_env(),
        )

        # Releases page
        st, _, rel_html = self._http("/AchillesOrg/AUPL/releases")
        self.assertEqual(st, 200)
        self.assertIn("v1.0.0", rel_html)
        self.assertIn(".tar.gz", rel_html)
        self.assertIn(".zip", rel_html)

        # Archive .tar.gz and .zip
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f"{self.base_url}/AchillesOrg/AUPL/archive/v1.0.0.tar.gz", timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            tgz_bytes = resp.read()
        with tarfile.open(fileobj=io.BytesIO(tgz_bytes), mode="r:gz") as tf:
            names = tf.getnames()
            self.assertTrue(any(n.endswith("compiler/auplc.aupl") for n in names), names)

        with opener.open(f"{self.base_url}/AchillesOrg/AUPL/archive/main.zip", timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            zip_bytes = resp.read()
        with zipfile.ZipFile(io.BytesIO(zip_bytes), mode="r") as zf:
            znames = zf.namelist()
            self.assertTrue(any(n.endswith("README.md") for n in znames), znames)

        # Code search (web + API)
        st, _, search_html = self._http("/search?q=parse_node")
        self.assertEqual(st, 200)
        self.assertIn("compiler/auplc.aupl", search_html)
        self.assertIn("#L2", search_html)

        st, _, api_search = self._http("/api/search?q=parse_node")
        self.assertEqual(st, 200)
        data = json.loads(api_search)
        self.assertGreaterEqual(len(data["code"]), 1)

        # Live .md Builder: POST /api/render-markdown
        st, _, md_resp = self._http(
            "/api/render-markdown",
            method="POST",
            data=json.dumps({"markdown": "# Hello **Builder**\n\n- item 1"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(st, 200)
        rendered_html = json.loads(md_resp)["html"]
        self.assertIn("<strong>Builder</strong>", rendered_html)

        # Edit README.md via web editor commit endpoint
        st, hdrs, _ = self._http(
            "/AchillesOrg/AUPL/commit-file/main",
            method="POST",
            data=urllib.parse.urlencode(
                {
                    "filepath": "README.md",
                    "content": "# AUPL Updated\n\nEdited in live .md builder.\n",
                    "message": "Update README via web editor",
                }
            ).encode("utf-8"),
            headers={"Content-Type": "application/x-www-form-urlencoded", **self._auth_header()},
            follow_redirects=False,
        )
        self.assertEqual(st, 303)
        self.assertEqual(read_blob(rpath, "main", "README.md"), b"# AUPL Updated\n\nEdited in live .md builder.\n")

    def test_stars_forks_monthly_voting_and_nav_cleanup(self) -> None:
        self._populate_aupl_via_smart_http()

        # Topbar logged-out: only Sign in (no separate Sign up button), /login has Create an account
        st, _, home_html = self._http("/")
        self.assertEqual(st, 200)
        self.assertIn("app-sidebar", home_html)
        self.assertNotIn("Repo of the Month", home_html)
        self.assertIn("Sign in", home_html)
        self.assertNotIn(">Sign up<", home_html)

        st, _, login_html = self._http("/login")
        self.assertEqual(st, 200)
        self.assertIn("New here?", login_html)
        self.assertIn("Create an account", login_html)

        # Star toggle
        st, _, _ = self._http(
            "/AchillesOrg/AUPL/star",
            method="POST",
            headers=self._auth_header(),
            follow_redirects=False,
        )
        self.assertEqual(st, 303)
        self.assertEqual(self.server.app.db.count_stars(self.aupl_repo["id"]), 1)

        # Fork into alice/AUPL
        st, hdrs, _ = self._http(
            "/AchillesOrg/AUPL/fork",
            method="POST",
            headers=self._auth_header(),
            follow_redirects=False,
        )
        self.assertEqual(st, 303)
        self.assertEqual(hdrs.get("Location"), "/alice/AUPL")
        forked = self.server.app.db.get_repo("alice", "AUPL")
        self.assertIsNotNone(forked)
        self.assertEqual(forked["forked_from"], "AchillesOrg/AUPL")
        parent = self.server.app.db.get_repo("AchillesOrg", "AUPL")
        self.assertEqual(parent["fork_count"], 1)

        # Community-voted Repo of the Month
        st, _, _ = self._http(
            "/monthly/vote",
            method="POST",
            data=urllib.parse.urlencode({"repo_id": str(self.aupl_repo["id"])}).encode("utf-8"),
            headers={"Content-Type": "application/x-www-form-urlencoded", **self._auth_header()},
            follow_redirects=False,
        )
        self.assertEqual(st, 303)
        st, _, monthly_html = self._http("/monthly", headers=self._auth_header())
        self.assertEqual(st, 200)
        self.assertIn("Current Leader", monthly_html)
        self.assertIn("AchillesOrg / AUPL", monthly_html)
        self.assertIn("Voted", monthly_html)

    def test_auth_guards_and_logged_out_homepage(self) -> None:
        self._populate_aupl_via_smart_http()

        # Logged-out access to org/import/sync settings redirects to /login
        for protected in ("/orgs/new", "/import", "/settings/github", "/kilnorg/settings"):
            st, hdrs, _ = self._http(protected, follow_redirects=False)
            self.assertIn(st, (302, 303), f"{protected} should redirect when logged out, got {st}")
            self.assertEqual(hdrs.get("Location"), "/login", f"{protected} redirected to {hdrs.get('Location')}")

        # Logged-out homepage does NOT render All Repositories dump or Organizations sidebar list
        st, _, guest_home = self._http("/")
        self.assertEqual(st, 200)
        self.assertIn("Public Repositories", guest_home)
        self.assertNotIn("All Repositories", guest_home)
        self.assertNotIn("Your &amp; Followed Organizations", guest_home)
        self.assertNotIn("Browse all organizations", guest_home)
        self.assertNotIn("/settings/github", guest_home)

    def test_org_and_user_following_and_github_profile(self) -> None:
        self._populate_aupl_via_smart_http()

        # Signed-in homepage before following kilnorg: kilnorg not in followed sidebar
        st, _, home_before = self._http("/", headers=self._auth_header())
        self.assertEqual(st, 200)
        self.assertIn("Your Repositories", home_before)
        self.assertIn("Your &amp; Followed Organizations", home_before)
        self.assertNotIn('href="/kilnorg"', home_before)

        # Follow kilnorg via POST /kilnorg/follow
        st, hdrs, _ = self._http(
            "/kilnorg/follow",
            method="POST",
            headers=self._auth_header(),
            follow_redirects=False,
        )
        self.assertIn(st, (302, 303))
        self.assertEqual(hdrs.get("Location"), "/kilnorg")

        # Now kilnorg appears in signed-in homepage sidebar
        st, _, home_after = self._http("/", headers=self._auth_header())
        self.assertEqual(st, 200)
        self.assertIn('href="/kilnorg"', home_after)

        # Toggle again to unfollow
        st, _, _ = self._http(
            "/kilnorg/follow",
            method="POST",
            headers=self._auth_header(),
            follow_redirects=False,
        )
        self.assertIn(st, (302, 303))
        st, _, home_unfollowed = self._http("/", headers=self._auth_header())
        self.assertNotIn('href="/kilnorg"', home_unfollowed)

        # User profile layout (/alice) with Overview (Pinned + Contributions) and Repositories tab
        create_bare_repo(self.data_dir, "alice", "my-tool")
        self.server.app.db.create_repo("alice", "my-tool", description="Alice CLI tool", is_private=False)
        bob = self.server.app.db.create_user("bob", hash_password("bobpass123"))
        bob_pat, bob_hash, bob_prefix = generate_pat()
        self.server.app.db.create_token(bob["id"], "bob-pat", bob_hash, bob_prefix)
        bob_hdr = {"Authorization": f"Bearer {bob_pat}"}

        st, _, prof_html = self._http("/alice", headers=bob_hdr)
        self.assertEqual(st, 200)
        self.assertIn("profile-layout", prof_html)
        self.assertIn("Pinned", prof_html)
        self.assertIn("my-tool", prof_html)
        self.assertIn("contrib-grid", prof_html)
        self.assertRegex(prof_html, r"contributions? in the last year")
        self.assertIn(">Follow<", prof_html)

        # Bob follows Alice
        st, hdrs, _ = self._http("/alice/follow", method="POST", headers=bob_hdr, follow_redirects=False)
        self.assertIn(st, (302, 303))
        self.assertEqual(self.server.app.db.count_user_followers(self.user["id"]), 1)

        # Repositories tab
        st, _, repos_tab_html = self._http("/alice?tab=repositories", headers=bob_hdr)
        self.assertEqual(st, 200)
        self.assertIn("my-tool", repos_tab_html)
        self.assertNotIn('class="contrib-grid"', repos_tab_html)

    def test_github_token_signin_and_oauth_login_ui(self) -> None:
        # Login page NEVER asks users to paste a raw GitHub token; OAuth button appears once configured
        st, _, login_html = self._http("/login")
        self.assertEqual(st, 200)
        self.assertNotIn("Sign in with GitHub token", login_html)
        self.assertNotIn("Continue with GitHub", login_html)

        # Configure OAuth client ID -> Continue with GitHub button appears
        self.server.app.db.set_setting("github_oauth_client_id", "Ov23liDemo")
        st, _, login_oauth_html = self._http("/login")
        self.assertEqual(st, 200)
        self.assertIn("Continue with GitHub", login_oauth_html)
        self.assertIn('href="/auth/github"', login_oauth_html)

        # POST /auth/github-token with mocked github_whoami auto-creates & logs in user
        fake_who = {
            "ok": True,
            "login": "OctoDev",
            "name": "Octo Dev",
            "avatar_url": "https://avatars.example/octo.png",
            "bio": "Systems & compilers",
        }
        with mock.patch("achilleshub.server.github_whoami", return_value=fake_who):
            st, hdrs, _ = self._http(
                "/auth/github-token",
                method="POST",
                data=urllib.parse.urlencode({"github_token": "ghp_mock_token_abc"}).encode("utf-8"),
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                follow_redirects=False,
            )
        self.assertIn(st, (302, 303))
        self.assertEqual(hdrs.get("Location"), "/")
        set_cookie = hdrs.get("Set-Cookie", "")
        self.assertIn(f"{SESSION_COOKIE_NAME}=", set_cookie)

        created = self.server.app.db.get_user_by_username("OctoDev")
        self.assertIsNotNone(created)
        self.assertEqual(created["display_name"], "Octo Dev")
        self.assertEqual(created["avatar_url"], "https://avatars.example/octo.png")

        # Profile page renders GitHub avatar & display name
        st, _, octo_html = self._http("/OctoDev")
        self.assertEqual(st, 200)
        self.assertIn("https://avatars.example/octo.png", octo_html)
        self.assertIn("Octo Dev", octo_html)

    def test_sync_github_user_and_token_safety(self) -> None:
        db = self.server.app.db
        secret_user_tok = "gho_super_secret_user_token_777"
        dev = db.create_user(
            "devuser",
            hash_password("devpass123"),
            is_admin=False,
            github_login="DevUserGH",
            github_token=secret_user_tok,
        )
        dev_pat, dev_hash, dev_prefix = generate_pat()
        db.create_token(dev["id"], "dev-pat", dev_hash, dev_prefix)
        dev_hdr = {"Authorization": f"Bearer {dev_pat}"}

        # Create two local bare upstream repos: one active public, one archived private
        def _make_bare(name: str, readme_text: str) -> str:
            bare = os.path.join(self.tmpdir.name, f"{name}.git")
            subprocess.run(["git", "init", "--bare", "-b", "main", bare], check=True, capture_output=True)
            work = os.path.join(self.tmpdir.name, f"work_{name}")
            os.makedirs(work)
            self._git(work, "init", "-b", "main")
            with open(os.path.join(work, "README.md"), "w", encoding="utf-8") as f:
                f.write(readme_text)
            self._git(work, "add", ".")
            self._git(work, "commit", "-m", f"Init {name}")
            self.assertEqual(self._git(work, "push", f"file://{bare}", "main").returncode, 0)
            return f"file://{bare}"

        active_url = _make_bare("active-repo", "# Active Repo\n")
        archived_url = _make_bare("legacy-repo", "# Legacy Archived Repo\n")

        def _fake_api_get(path_or_url: str, token: str = "", timeout: int = 20):
            if path_or_url == "/user":
                self.assertEqual(token, secret_user_tok)
                return 200, {"login": "DevUserGH", "name": "Dev User"}, {}
            if "/user/repos" in path_or_url:
                self.assertEqual(token, secret_user_tok)
                return (
                    200,
                    [
                        {
                            "name": "active-repo",
                            "description": "Active personal tool",
                            "private": False,
                            "archived": False,
                            "default_branch": "main",
                            "clone_url": active_url,
                        },
                        {
                            "name": "legacy-repo",
                            "description": "Old archived repo",
                            "private": True,
                            "archived": True,
                            "default_branch": "main",
                            "clone_url": archived_url,
                        },
                    ],
                    {},
                )
            return 404, {"message": "Not Found"}, {}

        with mock.patch("achilleshub.github_sync.github_api_get", side_effect=_fake_api_get):
            res = sync_github_user(db, self.data_dir, "devuser")

        self.assertTrue(res["ok"], res)
        self.assertEqual(res["total"], 2)
        self.assertEqual(res["created"], 2)

        active = db.get_repo("devuser", "active-repo")
        self.assertIsNotNone(active)
        self.assertEqual(active["sync_mode"], "bidirectional")
        self.assertEqual(active["is_private"], 0)
        self.assertEqual(
            read_blob(repo_disk_path(self.data_dir, "devuser", "active-repo"), "main", "README.md"),
            b"# Active Repo\n",
        )

        legacy = db.get_repo("devuser", "legacy-repo")
        self.assertIsNotNone(legacy)
        self.assertEqual(legacy["sync_mode"], "pull")
        self.assertEqual(legacy["is_private"], 1)
        self.assertEqual(
            read_blob(repo_disk_path(self.data_dir, "devuser", "legacy-repo"), "main", "README.md"),
            b"# Legacy Archived Repo\n",
        )

        # Verify github_token NEVER leaks in HTML or /api/me, and non-admin sees personal sync UI (not admin settings)
        st, _, settings_html = self._http("/settings", headers=dev_hdr)
        self.assertEqual(st, 200)
        self.assertIn("Your GitHub Repositories", settings_html)
        self.assertIn("Sync my GitHub repos", settings_html)
        self.assertNotIn("/settings/github", settings_html)
        self.assertNotIn(secret_user_tok, settings_html)

        st, _, prof_html = self._http("/devuser", headers=dev_hdr)
        self.assertEqual(st, 200)
        self.assertIn("Sync GitHub repos", prof_html)
        self.assertNotIn(secret_user_tok, prof_html)

        st, _, me_json = self._http("/api/me", headers=dev_hdr)
        self.assertEqual(st, 200)
        self.assertNotIn(secret_user_tok, me_json)

        # Verify GET /auth/github requests read:user + repo scope
        db.set_setting("github_oauth_client_id", "Ov23liScopeCheck")
        st, hdrs, _ = self._http("/auth/github", follow_redirects=False)
        self.assertIn(st, (302, 303))
        self.assertIn("scope=read%3Auser%20repo", hdrs.get("Location", ""))

        # Verify POST /settings/sync-my-github kicks off sync and redirects to user profile with flash
        with mock.patch("achilleshub.server.sync_github_user", return_value={"ok": True}):
            st, hdrs, _ = self._http(
                "/settings/sync-my-github",
                method="POST",
                headers=dev_hdr,
                follow_redirects=False,
            )
        self.assertEqual(st, 303)
        self.assertTrue(hdrs.get("Location", "").startswith("/devuser?flash="), hdrs.get("Location"))

    def test_profile_editing_pins_stars_dropdown_and_heatmap(self) -> None:
        db = self.server.app.db
        hdr = self._auth_header()

        # 1. GET /settings/profile & POST /settings/profile
        st, _, prof_form = self._http("/settings/profile", headers=hdr)
        self.assertEqual(st, 200)
        self.assertIn("Public Profile", prof_form)
        self.assertIn("avatar-preview-box", prof_form)

        form_bytes = urllib.parse.urlencode(
            {
                "display_name": "Alice Builder",
                "bio": "Systems programmer & compiler author",
                "pronouns": "she/her",
                "status_text": "Building AchillesHub",
                "website": "https://alice.dev",
                "company": "Achilles Labs",
                "location": "Brisbane, AU",
                "social_links": "https://github.com/alice\nhttps://x.com/alice",
                "avatar_url": "https://example.com/alice.png",
            }
        ).encode("utf-8")
        st, hdrs, _ = self._http(
            "/settings/profile",
            method="POST",
            headers={**hdr, "Content-Type": "application/x-www-form-urlencoded"},
            data=form_bytes,
            follow_redirects=False,
        )
        self.assertEqual(st, 303)
        self.assertIn("/settings/profile?flash=", hdrs.get("Location", ""))

        # Verify profile page renders all fields, Edit profile button, avatar dropdown, and heatmap
        st, _, prof_html = self._http("/alice", headers=hdr)
        self.assertEqual(st, 200)
        self.assertIn("Alice Builder", prof_html)
        self.assertIn("Systems programmer &amp; compiler author", prof_html)
        self.assertIn("she/her", prof_html)
        self.assertIn("Building AchillesHub", prof_html)
        self.assertIn("alice.dev", prof_html)
        self.assertIn("Achilles Labs", prof_html)
        self.assertIn("Brisbane, AU", prof_html)
        self.assertIn("github.com/alice", prof_html)
        self.assertIn("Edit profile", prof_html)
        self.assertIn("Customize your pins", prof_html)
        # Avatar dropdown menu in topbar
        self.assertIn("avatar-menu", prof_html)
        self.assertIn("avatar-popover", prof_html)
        self.assertIn("/settings/pins", prof_html)
        # Contribution heatmap CSS & structure (column flow in static CSS, month labels, weekday labels, tooltips)
        st_css, _, css_txt = self._http("/static/app.css")
        self.assertEqual(st_css, 200)
        self.assertIn("grid-auto-flow: column;", css_txt)
        self.assertIn("contrib-months", prof_html)
        self.assertIn("contrib-weekdays", prof_html)
        self.assertIn("<span>Mon</span>", prof_html)
        self.assertIn("<span>Wed</span>", prof_html)
        self.assertIn("<span>Fri</span>", prof_html)
        self.assertIn("No contributions on ", prof_html)

        # 2. Customize Pinned Repositories (including cross-org repo)
        org_repo = db.create_repo("kilnorg", "Glaze-mobile", description="Mobile shell for Kiln")
        create_bare_repo(self.data_dir, "kilnorg", "Glaze-mobile")
        own_repo = db.create_repo("alice", "alice-kernel", description="Personal microkernel")
        create_bare_repo(self.data_dir, "alice", "alice-kernel")

        # Add a commit by alice inside kilnorg/Glaze-mobile and verify org-repo commit shows in alice's heatmap
        from achilleshub.git_ops import commit_file_to_bare_repo

        ok, _ = commit_file_to_bare_repo(
            repo_disk_path(self.data_dir, "kilnorg", "Glaze-mobile"),
            "main",
            "README.md",
            b"# Glaze Mobile\n",
            "Initial commit",
            "Alice Builder",
            "alice@example.com",
        )
        self.assertTrue(ok)

        st, _, pins_page = self._http("/settings/pins", headers=hdr)
        self.assertEqual(st, 200)
        self.assertIn("kilnorg", pins_page)
        self.assertIn("Glaze-mobile", pins_page)
        self.assertIn("0 / 6 selected", pins_page)

        # POST multi-value repo_id form (own repo + cross-org repo)
        body = f"repo_id={org_repo['id']}&repo_id={own_repo['id']}".encode("utf-8")
        st, hdrs, _ = self._http(
            "/settings/pins",
            method="POST",
            headers={**hdr, "Content-Type": "application/x-www-form-urlencoded"},
            data=body,
            follow_redirects=False,
        )
        self.assertEqual(st, 303)
        self.assertIn("/settings/pins?flash=", hdrs.get("Location", ""))

        st, _, prof_after = self._http("/alice", headers=hdr)
        self.assertEqual(st, 200)
        self.assertIn("Glaze-mobile", prof_after)
        self.assertIn("kilnorg/", prof_after)
        self.assertIn("alice-kernel", prof_after)
        # Org commit authored by Alice Builder is counted in heatmap
        self.assertIn("1 contribution in the last year", prof_after)

        # 3. Stars tab (/<username>?tab=stars)
        alice_user = db.get_user_by_username("alice")
        db.toggle_star(alice_user["id"], org_repo["id"])
        st, _, stars_html = self._http("/alice?tab=stars", headers=hdr)
        self.assertEqual(st, 200)
        self.assertIn("Glaze-mobile", stars_html)
        self.assertNotIn('class="contrib-grid"', stars_html)

    def test_gzip_compression_raw_cache_and_commit_cache(self) -> None:
        from achilleshub.git_ops import commit_file_to_bare_repo

        # Seed a commit & PNG image into AchillesOrg/AUPL
        rpath = repo_disk_path(self.data_dir, "AchillesOrg", "AUPL")
        ok, _ = commit_file_to_bare_repo(
            rpath,
            "main",
            "logo.png",
            b"\x89PNG\r\n\x1a\n" + b"\x00" * 32,
            "Add logo",
            "Alice",
            "alice@achilles.org",
        )
        self.assertTrue(ok)

        # 1. Gzip on HTML homepage (> 512 bytes)
        req = urllib.request.Request(
            f"{self.base_url}/",
            headers={"Accept-Encoding": "gzip, deflate"},
        )
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            self.assertEqual((resp.headers.get("Content-Encoding") or "").lower(), "gzip")
            self.assertIn("Accept-Encoding", resp.headers.get("Vary") or "")
            raw = resp.read()
        decompressed = gzip.decompress(raw).decode("utf-8")
        self.assertIn("AchillesHub", decompressed)
        self.assertIn("AchillesOrg", decompressed)

        # 2. Gzip on JSON /api/repos (> 512 bytes)
        req_json = urllib.request.Request(
            f"{self.base_url}/api/repos",
            headers={"Accept-Encoding": "gzip"},
        )
        with opener.open(req_json, timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            self.assertEqual((resp.headers.get("Content-Encoding") or "").lower(), "gzip")
            data = json.loads(gzip.decompress(resp.read()).decode("utf-8"))
        self.assertIn("repos", data)

        # 3. Cache-Control on /raw/ image asset
        req_img = urllib.request.Request(
            f"{self.base_url}/AchillesOrg/AUPL/raw/main/logo.png",
            headers={"Accept-Encoding": "gzip"},
        )
        with opener.open(req_img, timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            self.assertEqual(resp.headers.get("Cache-Control"), "public, max-age=300")
            self.assertIsNone(resp.headers.get("Content-Encoding"))

        # 4. repo_latest_commit caching
        c1 = self.server.app.repo_latest_commit(self.aupl_repo)
        self.assertIsNotNone(c1)
        self.assertEqual(c1["subject"], "Add logo")
        with mock.patch("achilleshub.server.list_commits", side_effect=AssertionError("should be cached")):
            c2 = self.server.app.repo_latest_commit(self.aupl_repo)
        self.assertEqual(c2, c1)

    def test_gh_class_ah_cli_and_json_api(self) -> None:
        from achilleshub.git_ops import commit_file_to_bare_repo

        # Seed AUPL with a commit and a feature branch for PR testing
        rpath = repo_disk_path(self.data_dir, "AchillesOrg", "AUPL")
        ok, _ = commit_file_to_bare_repo(
            rpath,
            "main",
            "main.aupl",
            b"fn main() {\n  emit 1\n}\n",
            "Initial AUPL commit",
            "Alice",
            "alice@achilles.org",
        )
        self.assertTrue(ok)
        # Create a feature branch with a new commit
        work_dir = os.path.join(self.tmpdir.name, "pr_work")
        self.assertEqual(
            subprocess.run(["git", "clone", rpath, work_dir], capture_output=True, text=True, env=self._git_env()).returncode,
            0,
        )
        self.assertEqual(self._git(work_dir, "checkout", "-b", "feat-cli").returncode, 0)
        with open(os.path.join(work_dir, "cli.aupl"), "w", encoding="utf-8") as f:
            f.write("fn cli() {\n  emit \"hi\"\n}\n")
        self.assertEqual(self._git(work_dir, "add", "cli.aupl").returncode, 0)
        self.assertEqual(self._git(work_dir, "commit", "-m", "Add cli.aupl").returncode, 0)
        self.assertEqual(self._git(work_dir, "push", "origin", "feat-cli").returncode, 0)

        cfg_path = os.path.join(self.tmpdir.name, "ah_cli_full.json")

        def run_ah(argv: list[str]) -> tuple[int, str, str]:
            out = io.StringIO()
            err = io.StringIO()
            with mock.patch.dict(os.environ, {"ACHILLESHUB_CONFIG": cfg_path}, clear=False):
                os.environ.pop("ACHILLESHUB_TOKEN", None)
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    rc = ah_cli.main(argv)
            return rc, out.getvalue(), err.getvalue()

        # 1. Bad credentials to POST /api/auth/token -> 401
        rc, _, err_s = run_ah(["auth", "login", "--host", self.base_url, "--username", "alice", "--password", "wrongpass"])
        self.assertEqual(rc, 1)
        self.assertIn("Invalid username or password", err_s)

        # 2. Good credentials -> mints PAT & saves
        rc, out_s, err_s = run_ah(["auth", "login", "--host", self.base_url, "--username", "alice", "--password", "secret123"])
        self.assertEqual(rc, 0, err_s)
        self.assertIn("Saved credentials for alice", out_s)

        # 3. ah auth token & ah auth status
        rc, tok_out, err_s = run_ah(["auth", "token"])
        self.assertEqual(rc, 0, err_s)
        minted_pat = tok_out.strip()
        self.assertTrue(minted_pat.startswith("ach_"), minted_pat)

        rc, status_out, err_s = run_ah(["auth", "status"])
        self.assertEqual(rc, 0, err_s)
        self.assertIn("Authenticated as alice", status_out)

        # 4. ah repo view / star / fork / delete
        rc, view_out, err_s = run_ah(["repo", "view", "AchillesOrg/AUPL"])
        self.assertEqual(rc, 0, err_s)
        self.assertIn("AchillesOrg/AUPL", view_out)
        self.assertIn("Initial AUPL commit", view_out)

        rc, star_out, err_s = run_ah(["repo", "star", "AchillesOrg/AUPL"])
        self.assertEqual(rc, 0, err_s)
        self.assertIn("Starred AchillesOrg/AUPL (stars: 1)", star_out)

        rc, fork_out, err_s = run_ah(["repo", "fork", "AchillesOrg/AUPL"])
        self.assertEqual(rc, 0, err_s)
        self.assertIn("Forked AchillesOrg/AUPL -> alice/AUPL", fork_out)

        rc, list_alice, err_s = run_ah(["repo", "list", "alice"])
        self.assertEqual(rc, 0, err_s)
        self.assertIn("alice/AUPL", list_alice)

        rc, del_out, err_s = run_ah(["repo", "delete", "alice/AUPL", "--yes"])
        self.assertEqual(rc, 0, err_s)
        self.assertIn("Deleted alice/AUPL", del_out)
        self.assertIsNone(self.server.app.db.get_repo("alice", "AUPL"))

        # 5. ah issue create / view / comment / close / reopen
        rc, ic_out, err_s = run_ah(["issue", "create", "AchillesOrg/AUPL", "--title", "CLI bug", "--body", "Details here"])
        self.assertEqual(rc, 0, err_s)
        self.assertIn("#1", ic_out)

        rc, icom_out, err_s = run_ah(["issue", "comment", "AchillesOrg/AUPL", "1", "--body", "Working on a fix"])
        self.assertEqual(rc, 0, err_s)
        self.assertIn("Added comment", icom_out)

        rc, iv_out, err_s = run_ah(["issue", "view", "AchillesOrg/AUPL", "1"])
        self.assertEqual(rc, 0, err_s)
        self.assertIn("CLI bug", iv_out)
        self.assertIn("Working on a fix", iv_out)

        rc, icl_out, err_s = run_ah(["issue", "close", "AchillesOrg/AUPL", "1"])
        self.assertEqual(rc, 0, err_s)
        self.assertIn("Closed issue #1", icl_out)

        rc, iv_closed, err_s = run_ah(["issue", "view", "AchillesOrg/AUPL", "1"])
        self.assertEqual(rc, 0, err_s)
        self.assertIn("[closed]", iv_closed)

        rc, ire_out, err_s = run_ah(["issue", "reopen", "AchillesOrg/AUPL", "1"])
        self.assertEqual(rc, 0, err_s)
        self.assertIn("Reopened issue #1", ire_out)

        # 6. ah pr create / list / view / merge
        rc, prc_out, err_s = run_ah([
            "pr", "create", "AchillesOrg/AUPL",
            "--title", "Add CLI support",
            "--head", "feat-cli",
            "--base", "main",
            "--body", "Adds cli.aupl",
        ])
        self.assertEqual(rc, 0, err_s)
        self.assertIn("Created pull request #1", prc_out)

        rc, prl_out, err_s = run_ah(["pr", "list", "AchillesOrg/AUPL"])
        self.assertEqual(rc, 0, err_s)
        self.assertIn("#1", prl_out)
        self.assertIn("Add CLI support", prl_out)

        rc, prv_out, err_s = run_ah(["pr", "view", "AchillesOrg/AUPL", "1"])
        self.assertEqual(rc, 0, err_s)
        self.assertIn("feat-cli -> main", prv_out)

        rc, prm_out, err_s = run_ah(["pr", "merge", "AchillesOrg/AUPL", "1"])
        self.assertEqual(rc, 0, err_s)
        self.assertIn("Merged pull request #1", prm_out)

        # 7. ah monthly & ah monthly vote
        rc, mv_out, err_s = run_ah(["monthly", "vote", "AchillesOrg/AUPL"])
        self.assertEqual(rc, 0, err_s)
        self.assertIn("Voted for AchillesOrg/AUPL", mv_out)

        rc, ml_out, err_s = run_ah(["monthly"])
        self.assertEqual(rc, 0, err_s)
        self.assertIn("Monthly Leaderboard", ml_out)
        self.assertIn("AchillesOrg/AUPL", ml_out)
        self.assertIn("1 votes", ml_out)

        # 8. ah api
        rc, api_out, err_s = run_ah(["api", "/api/health"])
        self.assertEqual(rc, 0, err_s)
        self.assertEqual(json.loads(api_out)["status"], "ok")

        rc, api_post_out, err_s = run_ah([
            "api", "/api/repos/AchillesOrg/AUPL/issues",
            "-X", "POST",
            "-f", "title=From api cmd",
            "-f", "body=Hello",
        ])
        self.assertEqual(rc, 0, err_s)
        self.assertEqual(json.loads(api_post_out)["issue"]["title"], "From api cmd")

        # 9. ah auth logout
        rc, lo_out, err_s = run_ah(["auth", "logout"])
        self.assertEqual(rc, 0, err_s)
        self.assertIn("Logged out", lo_out)
        rc, _, _ = run_ah(["auth", "token"])
        self.assertEqual(rc, 1)

    def test_repo_inspection_and_org_follow_json_apis(self) -> None:
        self._populate_aupl_via_smart_http()

        # Mint a PAT for authenticated checks
        st, _, tok_data = self._http(
            "/api/auth/token",
            method="POST",
            data=json.dumps({"username": "alice", "password": "secret123"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(st, 201, tok_data)
        token = json.loads(tok_data)["token"]
        auth_hdr = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}

        # Create a private repo to verify 401 guard
        st, _, c_body = self._http(
            "/api/repos",
            method="POST",
            data=json.dumps({"owner": "alice", "name": "SecretInspect", "is_private": True}).encode("utf-8"),
            headers=auth_hdr,
        )
        self.assertEqual(st, 201, c_body)

        # 1. GET /api/repos/<o>/<r>/tree (root + readme + subdir)
        st, _, body = self._http("/api/repos/AchillesOrg/AUPL/tree")
        self.assertEqual(st, 200, body)
        tree = json.loads(body)
        self.assertEqual(tree["path"], "")
        names = [e["name"] for e in tree["entries"]]
        self.assertIn("compiler", names)
        self.assertIn("README.md", names)
        self.assertIsNotNone(tree["readme"])
        self.assertEqual(tree["readme"]["name"], "README.md")
        self.assertIn("AUPL", tree["readme"]["content"])

        st, _, body = self._http("/api/repos/AchillesOrg/AUPL/tree?path=compiler")
        self.assertEqual(st, 200, body)
        sub_tree = json.loads(body)
        self.assertEqual(sub_tree["path"], "compiler")
        self.assertEqual([e["name"] for e in sub_tree["entries"]], ["auplc.aupl"])

        # Private repo tree requires auth
        st, _, _ = self._http("/api/repos/alice/SecretInspect/tree")
        self.assertEqual(st, 401)
        st, _, body = self._http("/api/repos/alice/SecretInspect/tree", headers=auth_hdr)
        self.assertEqual(st, 200, body)
        self.assertEqual(json.loads(body)["entries"], [])

        # 2. GET /api/repos/<o>/<r>/blob with offline explain
        st, _, body = self._http("/api/repos/AchillesOrg/AUPL/blob?path=compiler/auplc.aupl")
        self.assertEqual(st, 200, body)
        blob = json.loads(body)
        self.assertEqual(blob["path"], "compiler/auplc.aupl")
        self.assertEqual(blob["language"], "AUPL")
        self.assertFalse(blob["is_binary"])
        self.assertIn("fn parse_node", blob["content"])
        self.assertIsInstance(blob["explain"], dict)
        self.assertIn("parse_node", blob["explain"]["symbols"])
        self.assertGreater(len(blob["explain"]["lines"]), 0)

        st, _, _ = self._http("/api/repos/AchillesOrg/AUPL/blob?path=does-not-exist.aupl")
        self.assertEqual(st, 404)
        st, _, _ = self._http("/api/repos/alice/SecretInspect/blob?path=secret.txt")
        self.assertEqual(st, 401)

        # 3. GET /api/repos/<o>/<r>/commits & /commits/<sha>
        st, _, body = self._http("/api/repos/AchillesOrg/AUPL/commits?limit=10")
        self.assertEqual(st, 200, body)
        commits = json.loads(body)["commits"]
        self.assertGreaterEqual(len(commits), 1)
        sha = commits[0]["sha"]

        st, _, body = self._http(f"/api/repos/AchillesOrg/AUPL/commits/{sha}")
        self.assertEqual(st, 200, body)
        cdetail = json.loads(body)
        self.assertEqual(cdetail["commit"]["sha"], sha)
        self.assertIn("compiler/auplc.aupl", cdetail["diff"])
        self.assertIn("+fn parse_node", cdetail["diff"])

        st, _, _ = self._http("/api/repos/alice/SecretInspect/commits")
        self.assertEqual(st, 401)

        # 4. POST /api/orgs/<org>/follow
        st, _, _ = self._http("/api/orgs/AchillesOrg/follow", method="POST", data=b"{}")
        self.assertEqual(st, 401)

        st, _, body = self._http("/api/orgs/AchillesOrg/follow", method="POST", data=b"{}", headers=auth_hdr)
        self.assertEqual(st, 200, body)
        f1 = json.loads(body)
        self.assertTrue(f1["following"])
        self.assertGreaterEqual(f1["follower_count"], 1)

        # Toggle again -> unfollow
        st, _, body = self._http("/api/orgs/AchillesOrg/follow", method="POST", data=b"{}", headers=auth_hdr)
        self.assertEqual(st, 200, body)
        f2 = json.loads(body)
        self.assertFalse(f2["following"])
        self.assertEqual(f2["follower_count"], f1["follower_count"] - 1)

    def test_static_assets_cache_headers_and_js_syntax(self) -> None:
        # 1. Verify /static/app.css and /static/app.js serve 200 with immutable cache headers
        st, hdrs, css_body = self._http("/static/app.css")
        self.assertEqual(st, 200)
        self.assertIn("text/css", hdrs.get("Content-Type", ""))
        self.assertIn("immutable", hdrs.get("Cache-Control", ""))
        self.assertIn(":root", css_body)

        st, hdrs, js_body = self._http("/static/app.js")
        self.assertEqual(st, 200)
        self.assertIn("application/javascript", hdrs.get("Content-Type", ""))
        self.assertIn("immutable", hdrs.get("Cache-Control", ""))
        self.assertIn("copyCloneUrl", js_body)

        # 2. Verify HTML pages link static assets instead of inlining ~60KB CSS
        st, _, home_html = self._http("/")
        self.assertEqual(st, 200)
        self.assertIn('/static/app.css?v=', home_html)
        self.assertIn('/static/app.js?v=', home_html)
        self.assertNotIn("<style>\n:root", home_html)

        # 3. Run `node --check achilleshub/static/app.js` if node is on PATH
        node_bin = shutil.which("node")
        if node_bin:
            js_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "achilleshub", "static", "app.js")
            proc = subprocess.run([node_bin, "--check", js_path], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_about_deslop_file_workflows_and_inline_about(self) -> None:
        self._populate_aupl_via_smart_http()

        # 1. /about has no fake mockup or AI spec triad, shows real live repos & orgs
        st, _, about_html = self._http("/about")
        self.assertEqual(st, 200)
        self.assertNotIn("about-app-frame", about_html)
        self.assertNotIn("about-spec-list", about_html)
        self.assertNotIn("Repo of the Month", about_html)
        self.assertIn("GitHub, debloated", about_html)
        self.assertIn("AchillesOrg", about_html)
        self.assertIn("AUPL", about_html)

        # 2. Repo tree has "Add file" (not ".md Builder") and inline About edit for writers
        st, _, repo_html = self._http("/AchillesOrg/AUPL", headers=self._auth_header())
        self.assertEqual(st, 200)
        self.assertIn("Add file", repo_html)
        self.assertNotIn(".md Builder", repo_html)
        self.assertIn("about-edit-form", repo_html)

        # 3. Inline About edit updates description
        st, _, _ = self._http(
            "/AchillesOrg/AUPL/about",
            method="POST",
            data=urllib.parse.urlencode({"description": "Updated AUPL compiler repo"}).encode("utf-8"),
            headers={"Content-Type": "application/x-www-form-urlencoded", **self._auth_header()},
            follow_redirects=False,
        )
        self.assertEqual(st, 303)
        self.assertEqual(self.server.app.db.get_repo("AchillesOrg", "AUPL")["description"], "Updated AUPL compiler repo")

        # 4. ?template=license pre-fills license selector and ?name=README.md pre-fills filename
        st, _, lic_html = self._http("/AchillesOrg/AUPL/new-file/main?template=license", headers=self._auth_header())
        self.assertEqual(st, 200)
        self.assertIn("license-template-select", lic_html)
        self.assertIn("LICENSE.dpl", lic_html)

        st, _, rm_html = self._http("/AchillesOrg/AUPL/new-file/main?name=NOTES.md", headers=self._auth_header())
        self.assertEqual(st, 200)
        self.assertIn('value="NOTES.md"', rm_html)
        self.assertIn("/api/markdown/preview", rm_html)

        # 5. Commit a temporary file, then delete it via POST /delete-file/...
        st, _, _ = self._http(
            "/AchillesOrg/AUPL/commit-file/main",
            method="POST",
            data=urllib.parse.urlencode({
                "filepath": "temp_notes.txt",
                "content": "temporary note\n",
                "message": "Add temp_notes.txt",
            }).encode("utf-8"),
            headers={"Content-Type": "application/x-www-form-urlencoded", **self._auth_header()},
            follow_redirects=False,
        )
        self.assertEqual(st, 303)
        rpath = repo_disk_path(self.data_dir, "AchillesOrg", "AUPL")
        self.assertEqual(read_blob(rpath, "main", "temp_notes.txt"), b"temporary note\n")

        st, _, _ = self._http(
            "/AchillesOrg/AUPL/delete-file/main/temp_notes.txt",
            method="POST",
            data=urllib.parse.urlencode({"message": "Remove temp_notes.txt"}).encode("utf-8"),
            headers={"Content-Type": "application/x-www-form-urlencoded", **self._auth_header()},
            follow_redirects=False,
        )
        self.assertEqual(st, 303)
        self.assertIsNone(read_blob(rpath, "main", "temp_notes.txt"))

    def test_branches_history_blame_labels_compare_and_inline_pr_comments(self) -> None:
        self._populate_aupl_via_smart_http()
        rpath = repo_disk_path(self.data_dir, "AchillesOrg", "AUPL")

        # 1. Create a new branch via POST /branches
        st, hdrs, _ = self._http(
            "/AchillesOrg/AUPL/branches",
            method="POST",
            data=urllib.parse.urlencode({"name": "feature-dev", "source_ref": "main"}).encode("utf-8"),
            headers={"Content-Type": "application/x-www-form-urlencoded", **self._auth_header()},
            follow_redirects=False,
        )
        self.assertEqual(st, 303)
        self.assertEqual(hdrs.get("Location"), "/AchillesOrg/AUPL/tree/feature-dev")

        # Branch switcher renders both main and feature-dev
        st, _, tree_html = self._http("/AchillesOrg/AUPL/tree/feature-dev", headers=self._auth_header())
        self.assertEqual(st, 200)
        self.assertIn("ref-popover", tree_html)
        self.assertIn("feature-dev", tree_html)

        # Commit a change on feature-dev
        st, _, _ = self._http(
            "/AchillesOrg/AUPL/commit-file/feature-dev",
            method="POST",
            data=urllib.parse.urlencode({
                "filepath": "compiler/auplc.aupl",
                "content": "fn main() {\n  print(\"hello feature\")\n}\n",
                "message": "Update auplc on feature-dev",
            }).encode("utf-8"),
            headers={"Content-Type": "application/x-www-form-urlencoded", **self._auth_header()},
            follow_redirects=False,
        )
        self.assertEqual(st, 303)

        # 2. File history & Blame
        st, _, hist_html = self._http("/AchillesOrg/AUPL/commits/feature-dev/compiler/auplc.aupl")
        self.assertEqual(st, 200)
        self.assertIn("Update auplc on feature-dev", hist_html)
        self.assertIn("compiler/auplc.aupl", hist_html)

        st, _, blame_html = self._http("/AchillesOrg/AUPL/blame/feature-dev/compiler/auplc.aupl")
        self.assertEqual(st, 200)
        self.assertIn("blame-table", blame_html)
        self.assertIn("hello feature", blame_html)

        # 3. PR Compare endpoint (JSON & HTML) + /pulls/new
        st, _, cmp_json_raw = self._http("/AchillesOrg/AUPL/compare?base=main&head=feature-dev&format=json")
        self.assertEqual(st, 200)
        cmp_data = json.loads(cmp_json_raw)
        self.assertEqual(cmp_data["commit_count"], 1)
        self.assertEqual(cmp_data["merge_status"], "clean")
        self.assertIn("hello feature", cmp_data["diff_html"])

        st, _, new_pr_html = self._http("/AchillesOrg/AUPL/pulls/new", headers=self._auth_header())
        self.assertEqual(st, 200)
        self.assertIn("pr-compare-diff", new_pr_html)

        # 4. Issue & PR labels + filtering
        st, _, _ = self._http(
            "/AchillesOrg/AUPL/issues",
            method="POST",
            data=urllib.parse.urlencode({"title": "Bug in parser", "labels": "bug, parser", "body": "Details"}).encode("utf-8"),
            headers={"Content-Type": "application/x-www-form-urlencoded", **self._auth_header()},
            follow_redirects=False,
        )
        self.assertEqual(st, 303)
        st, _, iss_filtered = self._http("/AchillesOrg/AUPL/issues?state=open&label=bug")
        self.assertEqual(st, 200)
        self.assertIn("Bug in parser", iss_filtered)
        st, _, iss_other = self._http("/AchillesOrg/AUPL/issues?state=open&label=nonexistent")
        self.assertEqual(st, 200)
        self.assertNotIn("Bug in parser", iss_other)

        # Update issue labels
        st, _, _ = self._http(
            "/AchillesOrg/AUPL/issues/1/labels",
            method="POST",
            data=urllib.parse.urlencode({"labels": "bug, urgent"}).encode("utf-8"),
            headers={"Content-Type": "application/x-www-form-urlencoded", **self._auth_header()},
            follow_redirects=False,
        )
        self.assertEqual(st, 303)
        st, _, iss_det = self._http("/AchillesOrg/AUPL/issues/1", headers=self._auth_header())
        self.assertIn("urgent", iss_det)

        # 5. Create PR with labels + update PR labels + post inline diff comment
        st, hdrs, _ = self._http(
            "/AchillesOrg/AUPL/pulls",
            method="POST",
            data=urllib.parse.urlencode({
                "title": "Feature dev PR",
                "head_branch": "feature-dev",
                "base_branch": "main",
                "labels": "feature",
                "body": "Adds feature",
            }).encode("utf-8"),
            headers={"Content-Type": "application/x-www-form-urlencoded", **self._auth_header()},
            follow_redirects=False,
        )
        self.assertEqual(st, 303)
        pr_loc = hdrs.get("Location", "")
        self.assertTrue(pr_loc.startswith("/AchillesOrg/AUPL/pulls/"))

        st, _, _ = self._http(
            f"{pr_loc}/line-comment",
            method="POST",
            data=urllib.parse.urlencode({
                "filepath": "compiler/auplc.aupl",
                "line_num": "2",
                "body": "Nice greeting message!",
            }).encode("utf-8"),
            headers={"Content-Type": "application/x-www-form-urlencoded", **self._auth_header()},
            follow_redirects=False,
        )
        self.assertEqual(st, 303)

        st, _, pr_html = self._http(pr_loc, headers=self._auth_header())
        self.assertEqual(st, 200)
        self.assertIn("feature", pr_html)
        self.assertIn("inline-comment-box", pr_html)
        self.assertIn("Nice greeting message!", pr_html)

    def test_org_rename_redirects_git_clone_and_github_sync(self) -> None:
        from unittest import mock
        from achilleshub.git_ops import commit_file_to_bare_repo
        from achilleshub.github_sync import sync_github_org

        # 1. Create an org and a repo with a commit inside it
        self.server.app.db.create_org("OldOrg", display_name="OldOrg", github_org="OldOrg", sync_mode="pull")
        self.server.app.db.create_repo("OldOrg", "DemoRepo", description="test repo")
        rpath = create_bare_repo(self.data_dir, "OldOrg", "DemoRepo")
        ok, err = commit_file_to_bare_repo(
            rpath,
            branch="main",
            filepath="README.md",
            content_bytes=b"# DemoRepo\n",
            message="init",
            author_name="alice",
            author_email="alice@achilleshub.local",
        )
        self.assertTrue(ok, err)

        # 2. Rename OldOrg -> MidOrg via POST /OldOrg/rename (admin)
        st, hdrs, _ = self._http(
            "/OldOrg/rename",
            method="POST",
            data=urllib.parse.urlencode({"new_name": "MidOrg"}).encode("utf-8"),
            headers={"Content-Type": "application/x-www-form-urlencoded", **self._auth_header()},
            follow_redirects=False,
        )
        self.assertEqual(st, 303)
        self.assertIn("/MidOrg/settings", hdrs.get("Location", ""))

        # Disk directory moved and DB updated
        self.assertTrue(os.path.isdir(os.path.join(self.data_dir, "repos", "MidOrg", "DemoRepo.git")))
        self.assertFalse(os.path.exists(os.path.join(self.data_dir, "repos", "OldOrg")))
        self.assertIsNotNone(self.server.app.db.get_repo("MidOrg", "DemoRepo"))

        # 3. Chain another rename MidOrg -> FinalOrg and verify flattened 301 redirects
        st, _, _ = self._http(
            "/MidOrg/rename",
            method="POST",
            data=urllib.parse.urlencode({"new_name": "FinalOrg"}).encode("utf-8"),
            headers={"Content-Type": "application/x-www-form-urlencoded", **self._auth_header()},
            follow_redirects=False,
        )
        self.assertEqual(st, 303)

        # Old org page, settings, and repo URLs all 301 redirect straight to FinalOrg
        st, hdrs, _ = self._http("/OldOrg", follow_redirects=False)
        self.assertEqual(st, 301)
        self.assertEqual(hdrs.get("Location"), "/FinalOrg")

        st, hdrs, _ = self._http("/OldOrg/settings", follow_redirects=False)
        self.assertEqual(st, 301)
        self.assertEqual(hdrs.get("Location"), "/FinalOrg/settings")

        st, hdrs, _ = self._http("/OldOrg/DemoRepo/blob/main/README.md", follow_redirects=False)
        self.assertEqual(st, 301)
        self.assertEqual(hdrs.get("Location"), "/FinalOrg/DemoRepo/blob/main/README.md")

        # 4. Git clone against the OLD org URL automatically follows HTTP 301!
        clone_dst = os.path.join(self.data_dir, "cloned_via_old_org")
        cp = subprocess.run(
            ["git", "clone", f"http://127.0.0.1:{self.port}/OldOrg/DemoRepo.git", clone_dst],
            capture_output=True,
            text=True,
            env=self._git_env(),
        )
        self.assertEqual(cp.returncode, 0, cp.stderr)
        self.assertTrue(os.path.isfile(os.path.join(clone_dst, "README.md")))

        # 5. GitHub org rename auto-detection during sync_github_org
        def fake_gh_get(url: str, token: str | None = None):
            if url.endswith("/orgs/FinalOrg"):
                return 200, {"id": 998877, "login": "RenamedOnGH"}, {}
            if "/orgs/RenamedOnGH/repos" in url:
                return 200, [], {}
            return 404, {"message": "Not Found"}, {}

        with mock.patch("achilleshub.github_sync.github_api_get", side_effect=fake_gh_get):
            res = sync_github_org(self.server.app.db, self.data_dir, "FinalOrg", sync_mode="pull", token="fake")
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["org"], "RenamedOnGH")
        self.assertEqual(res["renamed_from"], "FinalOrg")
        self.assertEqual(self.server.app.db.resolve_org_redirect("OldOrg"), "RenamedOnGH")
        self.assertEqual(self.server.app.db.resolve_org_redirect("FinalOrg"), "RenamedOnGH")
        self.assertTrue(os.path.isdir(os.path.join(self.data_dir, "repos", "RenamedOnGH", "DemoRepo.git")))


class TestAhTUIAndNonTTY(unittest.TestCase):
    def test_tui_state_navigation_filter_and_modes(self) -> None:
        repos = [
            {
                "owner": "AchillesOrg",
                "name": "AUPL",
                "description": "Universal language",
                "is_private": False,
                "default_branch": "main",
                "languages": [{"name": "AUPL", "percent": 95.0, "bytes": 1024, "color": "#FF6B35"}],
            },
            {
                "owner": "AchillesOrg",
                "name": "Kestral",
                "description": "Fast compiler",
                "is_private": True,
                "default_branch": "main",
                "languages": [{"name": "Kestral", "percent": 100.0, "bytes": 512, "color": "#38BDF8"}],
            },
        ]
        state = ah_cli.TUIState("https://hub.mandrusia.tech", repos=repos)
        self.assertEqual(state.selected_repo()["name"], "AUPL")

        # Navigate down / up with j / k
        self.assertIsNone(state.handle_key(ord("j")))
        self.assertEqual(state.selected_repo()["name"], "Kestral")
        self.assertIsNone(state.handle_key(ord("k")))
        self.assertEqual(state.selected_repo()["name"], "AUPL")

        # Filter with /
        self.assertIsNone(state.handle_key(ord("/")))
        self.assertEqual(state.mode, "filter")
        for ch in "kestral":
            state.handle_key(ord(ch))
        state.handle_key(10)  # Enter
        self.assertEqual(state.mode, "repos")
        self.assertEqual(len(state.filtered_repos()), 1)
        self.assertEqual(state.selected_repo()["name"], "Kestral")

        # Toggle issues view with i, exit issues with q (returns to repos, doesn't quit)
        self.assertEqual(state.handle_key(ord("i")), "load_issues")
        self.assertEqual(state.mode, "issues")
        self.assertIsNone(state.handle_key(ord("q")))
        self.assertEqual(state.mode, "repos")

        # Actions: clone, open, refresh, quit
        self.assertEqual(state.handle_key(ord("c")), "clone")
        self.assertEqual(state.handle_key(ord("o")), "open")
        self.assertEqual(state.handle_key(ord("r")), "refresh")
        self.assertEqual(state.handle_key(ord("q")), "quit")

        # Clear filter with Esc
        self.assertIsNone(state.handle_key(27))
        self.assertEqual(state.filter_text, "")
        self.assertEqual(len(state.filtered_repos()), 2)

    def test_ah_non_tty_prints_help_without_crashing(self) -> None:
        # Running ah_cli with no args when stdout/stdin are not a TTY prints help and exits 0
        proc = subprocess.run(
            ["python3", "-m", "achilleshub.ah_cli"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("usage: ah", proc.stdout)
        self.assertIn("repo", proc.stdout)
        self.assertIn("issue", proc.stdout)

    def test_keyboard_interrupt_exits_cleanly(self) -> None:
        with mock.patch("curses.wrapper", side_effect=KeyboardInterrupt):
            self.assertEqual(ah_cli._run_curses_tui("http://127.0.0.1:1", ""), 0)
            from achilleshub import ah_tui
            self.assertEqual(ah_tui.run_tui("http://127.0.0.1:1", ""), 0)
        with mock.patch("achilleshub.ah_cli.cmd_repo_list", side_effect=KeyboardInterrupt):
            # Patch parser's func via build_parser or direct KeyboardInterrupt inside main
            with mock.patch("achilleshub.ah_cli.load_config", side_effect=KeyboardInterrupt):
                self.assertEqual(ah_cli.main(["repo", "list"]), 130)

    def test_full_tui_tabs_repo_view_explain_and_help(self) -> None:
        from achilleshub import ah_tui

        repos = [
            {"id": 1, "owner": "AchillesOrg", "name": "AUPL", "default_branch": "main", "description": "Lang"},
            {"id": 2, "owner": "alice", "name": "demo", "default_branch": "main", "description": "Mine"},
        ]
        state = ah_tui.TUIState("https://hub.mandrusia.tech", token="ahp_test123456", repos=repos, username="alice")

        # 1. Top-level tab switching 1-5 and Tab
        self.assertEqual(state.active_tab, "repos")
        self.assertEqual(state.handle_key(ord("2")), "ensure_orgs")
        self.assertEqual(state.active_tab, "orgs")
        self.assertEqual(state.handle_key(ord("3")), "ensure_monthly")
        self.assertEqual(state.active_tab, "monthly")
        self.assertEqual(state.handle_key(ord("4")), "ensure_search")
        self.assertEqual(state.active_tab, "search")
        self.assertEqual(state.handle_key(ord("5")), "ensure_account")
        self.assertEqual(state.active_tab, "account")
        self.assertEqual(state.handle_key(9), "ensure_repos")  # Tab wraps back to repos
        self.assertEqual(state.active_tab, "repos")

        # 2. Mine vs All toggle (m) and quick actions (s, F, S, N)
        self.assertIsNone(state.handle_key(ord("m")))
        self.assertTrue(state.mine_only)
        self.assertEqual(len(state.filtered_repos()), 1)
        self.assertEqual(state.selected_repo()["name"], "demo")
        self.assertIsNone(state.handle_key(ord("m")))
        self.assertFalse(state.mine_only)
        self.assertEqual(state.handle_key(ord("s")), "star_repo")
        self.assertEqual(state.handle_key(ord("F")), "fork_repo")
        self.assertEqual(state.handle_key(ord("S")), "sync_repo")
        self.assertEqual(state.handle_key(ord("N")), "create_repo")

        # 3. Enter Full Repo View -> Files -> Subdir -> File Viewer -> Explain toggle
        self.assertEqual(state.handle_key(10), "load_repo_files")
        self.assertEqual(state.mode, "repo_view")
        self.assertEqual(state.repo_subtab, "files")

        state.tree_entries = [
            {"name": "src", "path": "src", "type": "tree", "size": 0},
            {"name": "main.aupl", "path": "main.aupl", "type": "blob", "size": 120},
        ]
        # Enter subdir
        self.assertEqual(state.handle_key(10), "load_repo_files")
        self.assertEqual(state.tree_path, "src")
        # Backspace goes up
        self.assertEqual(state.handle_key(127), "load_repo_files")
        self.assertEqual(state.tree_path, "")

        # Select file and open blob viewer
        state.tree_entries = [
            {"name": "src", "path": "src", "type": "tree", "size": 0},
            {"name": "main.aupl", "path": "main.aupl", "type": "blob", "size": 120},
        ]
        state.handle_key(ord("j"))
        self.assertEqual(state.handle_key(10), "load_repo_blob")
        self.assertEqual(state.repo_view_detail, "blob")
        self.assertFalse(state.explain_mode)
        # Toggle Offline Explain Mode with 'e'
        self.assertIsNone(state.handle_key(ord("e")))
        self.assertTrue(state.explain_mode)
        self.assertIsNone(state.handle_key(ord("e")))
        self.assertFalse(state.explain_mode)
        # Esc closes blob viewer back to files list
        self.assertIsNone(state.handle_key(27))
        self.assertIsNone(state.repo_view_detail)

        # 4. Repo sub-tabs: R (README), C (Commits + Diff), i (Issues), p (PRs), t (Releases)
        self.assertEqual(state.handle_key(ord("R")), "load_repo_readme")
        self.assertEqual(state.repo_subtab, "readme")

        self.assertEqual(state.handle_key(ord("C")), "load_repo_commits")
        self.assertEqual(state.repo_subtab, "commits")
        state.repo_commits = [{"sha": "abc1234", "subject": "Init"}]
        self.assertEqual(state.handle_key(10), "load_commit_diff")
        self.assertEqual(state.repo_view_detail, "diff")
        self.assertIsNone(state.handle_key(ord("b")))
        self.assertIsNone(state.repo_view_detail)

        self.assertEqual(state.handle_key(ord("i")), "load_repo_issues")
        self.assertEqual(state.repo_subtab, "issues")
        state.repo_issues = [{"number": 1, "title": "Bug", "state": "open"}]
        self.assertEqual(state.handle_key(ord("n")), "create_issue")
        self.assertEqual(state.handle_key(ord("a")), "comment_issue")
        self.assertEqual(state.handle_key(ord("x")), "toggle_issue_state")
        self.assertEqual(state.handle_key(10), "load_issue_detail")
        self.assertEqual(state.repo_view_detail, "issue_detail")
        self.assertIsNone(state.handle_key(27))

        self.assertEqual(state.handle_key(ord("p")), "load_repo_prs")
        self.assertEqual(state.repo_subtab, "prs")
        state.repo_prs = [{"number": 1, "title": "Feature", "state": "open"}]
        self.assertEqual(state.handle_key(ord("M")), "merge_pr")
        self.assertEqual(state.handle_key(10), "load_pr_detail")
        self.assertEqual(state.repo_view_detail, "pr_detail")
        self.assertIsNone(state.handle_key(27))

        self.assertEqual(state.handle_key(ord("t")), "load_repo_releases")
        self.assertEqual(state.repo_subtab, "releases")

        # Exit repo view back to repos list
        self.assertIsNone(state.handle_key(ord("b")))
        self.assertEqual(state.mode, "repos")

        # 5. Orgs tab: follow, sync, Enter filters repos
        state.handle_key(ord("2"))
        state.orgs = [{"name": "AchillesOrg", "repo_count": 3}]
        self.assertEqual(state.handle_key(ord("f")), "follow_org")
        self.assertEqual(state.handle_key(ord("S")), "sync_org")
        self.assertEqual(state.handle_key(10), "ensure_repos")
        self.assertEqual(state.active_tab, "repos")
        self.assertEqual(state.owner_filter, "AchillesOrg")

        # 6. Monthly tab: vote
        state.handle_key(ord("3"))
        state.monthly_repos = [{"id": 1, "owner": "AchillesOrg", "name": "AUPL", "votes": 2}]
        self.assertEqual(state.handle_key(ord("v")), "vote_monthly")

        # 7. Search tab: prompt and open code match directly in blob viewer
        state.handle_key(ord("4"))
        self.assertEqual(state.handle_key(ord("/")), "prompt_search")
        state.search_code = [{"owner": "AchillesOrg", "repo": "AUPL", "branch": "main", "path": "src/main.aupl", "line": 2, "text": "fn greet"}]
        self.assertEqual(state.handle_key(10), "load_repo_blob")
        self.assertEqual(state.mode, "repo_view")
        self.assertEqual(state.repo_view_detail, "blob")
        self.assertEqual(state.blob_path, "src/main.aupl")

        # 8. Account tab: login & logout + auth update
        state.handle_key(ord("5"))
        self.assertEqual(state.handle_key(ord("L")), "login")
        self.assertEqual(state.handle_key(ord("X")), "logout")
        state.set_auth("ahp_newtoken", "bob", is_admin=True)
        self.assertEqual(state.username, "bob")
        self.assertTrue(state.is_admin)

        # 9. Help overlay (?) opens and any key dismisses
        self.assertFalse(state.show_help)
        self.assertIsNone(state.handle_key(ord("?")))
        self.assertTrue(state.show_help)
        self.assertIsNone(state.handle_key(ord("x")))
        self.assertFalse(state.show_help)


if __name__ == "__main__":
    unittest.main()
