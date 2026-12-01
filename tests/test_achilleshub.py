"""Comprehensive unit and end-to-end integration tests for AchillesHub."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request

from achilleshub.auth import generate_pat, hash_password
from achilleshub.git_ops import create_bare_repo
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
    ) -> tuple[int, dict[str, str], str]:
        req = urllib.request.Request(f"{self.base_url}{path}", data=data, method=method)
        for k, v in (headers or {}).items():
            req.add_header(k, v)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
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

        # Blob viewer with syntax highlighting and offline Explain button
        st, _, blob_html = self._http("/AchillesOrg/AUPL/blob/main/compiler/auplc.aupl")
        self.assertEqual(st, 200)
        self.assertIn("Offline Explain", blob_html)
        self.assertIn("toggleExplain", blob_html)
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


if __name__ == "__main__":
    unittest.main()
