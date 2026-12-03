"""HTTP server for AchillesHub: Git Smart HTTP, web UI, bidirectional GitHub sync, and JSON REST API."""

from __future__ import annotations

import gzip
import json
import mimetypes
import os
import re
import secrets
import threading
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, quote, unquote, urlencode, urlparse

from . import __version__
from .auth import (
    SESSION_COOKIE_NAME,
    authenticate_basic_or_bearer,
    create_user_session,
    generate_pat,
    get_current_user,
    get_session_token_from_headers,
    hash_password,
    verify_password,
)
from .db import Database, current_month_str
from .git_ops import (
    archive_repo,
    blame_file,
    collect_commit_dates,
    commit_file_to_bare_repo,
    compare_branches,
    compute_repo_languages,
    create_bare_repo,
    create_branch_in_bare_repo,
    delete_bare_repo,
    delete_file_from_bare_repo,
    find_dpl_license,
    find_readme,
    fork_bare_repo,
    get_commit_detail,
    get_default_branch,
    grep_repo,
    import_from_url,
    is_empty_repo,
    list_branches,
    list_commits,
    list_tags,
    list_tags_detailed,
    list_tree,
    merge_pr_branches,
    read_blob,
    rename_owner_repos_dir,
    repo_disk_path,
    resolve_ref,
    run_git_http_backend,
    sanitize_repo_filepath,
    set_default_branch,
    validate_slug,
)
from .github_sync import (
    SyncScheduler,
    fetch_github_contributions,
    github_whoami,
    resolve_github_token,
    sync_all_repos,
    sync_github_org,
    sync_github_user,
    sync_repo_bidirectional,
    sync_repo_pull,
    sync_repo_push,
    token_source_label,
    verify_github_webhook_signature,
)
from .languages import ACHILLES_LANG_NAMES, detect_language, explain_achilles_code, highlight_code
from .markdown_render import render_markdown
from .templates import (
    CSS,
    JS,
    normalize_prefs,
    render_blame_view,
    render_blob_view,
    render_commit_detail,
    render_commits_list,
    render_diff_html,
    render_home,
    render_import_page,
    render_issue_detail,
    render_issues_list,
    render_login_page,
    render_new_pr_page,
    render_new_repo_page,
    render_owner_profile,
    render_page,
    render_pr_detail,
    render_prs_list,
    render_register_page,
    render_repo_tree,
    render_settings_page,
    render_tokens_page,
)
from .templates_extra import (
    render_file_editor_page,
    render_github_settings_page,
    render_monthly_page,
    render_new_org_page,
    render_org_settings_page,
    render_orgs_list,
    render_pins_settings_page,
    render_profile_settings_page,
    render_releases_page,
    render_repo_settings_page,
    render_search_page,
)

HIGHLIGHT_COOKIE_NAME = "ach_highlight_langs"
PREFS_COOKIE_NAME = "ach_prefs"

GIT_HTTP_RE = re.compile(
    r"^/([^/]+)/([^/]+)\.git/(info/refs|git-upload-pack|git-receive-pack|HEAD|objects/.+)$"
)


class AchillesHubApp:
    """Shared application state attached to the ThreadingHTTPServer."""

    def __init__(self, data_dir: str) -> None:
        self.data_dir = os.path.abspath(data_dir)
        os.makedirs(self.data_dir, exist_ok=True)
        self.db = Database(os.path.join(self.data_dir, "achilleshub.db"))
        self._lang_cache: dict[str, tuple[tuple[float, float, float], list[dict[str, Any]]]] = {}
        self._commit_cache: dict[tuple[str, str], tuple[tuple[float, float, float], dict[str, Any] | None]] = {}
        self.warm_caches_async()

    def warm_caches_async(self) -> None:
        def _warm() -> None:
            try:
                repos = self.db.list_repos(include_private=True)
            except Exception:
                return
            for r in repos:
                try:
                    self.repo_languages(r)
                    self.repo_latest_commit(r)
                except Exception:
                    continue

        t = threading.Thread(target=_warm, name="cache-warmer", daemon=True)
        t.start()

    def _repo_stat_sig(self, rpath: str) -> tuple[float, float, float]:
        def _mt(p: str) -> float:
            try:
                return os.stat(p).st_mtime
            except OSError:
                return 0.0
        return (
            _mt(os.path.join(rpath, "HEAD")),
            _mt(os.path.join(rpath, "refs", "heads")),
            _mt(os.path.join(rpath, "packed-refs")),
        )

    def repo_languages(self, repo: dict[str, Any]) -> list[dict[str, Any]]:
        rpath = repo_disk_path(self.data_dir, repo["owner"], repo["name"])
        sig = self._repo_stat_sig(rpath)
        cached = self._lang_cache.get(rpath)
        if cached is not None and cached[0] == sig:
            return cached[1]
        if is_empty_repo(rpath):
            res: list[dict[str, Any]] = []
        else:
            ref = get_default_branch(rpath)
            res = compute_repo_languages(rpath, ref)
        self._lang_cache[rpath] = (sig, res)
        return res

    def repo_latest_commit(self, repo: dict[str, Any], ref: str | None = None) -> dict[str, Any] | None:
        rpath = repo_disk_path(self.data_dir, repo["owner"], repo["name"])
        sig = self._repo_stat_sig(rpath)
        key = (rpath, ref or "")
        cached = self._commit_cache.get(key)
        if cached is not None and cached[0] == sig:
            return cached[1]
        if is_empty_repo(rpath):
            res: dict[str, Any] | None = None
        else:
            target_ref = ref or get_default_branch(rpath)
            commits = list_commits(rpath, target_ref, limit=1)
            res = commits[0] if commits else None
        self._commit_cache[key] = (sig, res)
        return res

    def trigger_bidirectional_push_async(self, repo: dict[str, Any]) -> None:
        if repo.get("sync_mode") == "bidirectional" and (repo.get("github_url") or "").strip():
            owner, name = repo["owner"], repo["name"]
            t = threading.Thread(
                target=sync_repo_push,
                args=(self.db, self.data_dir, owner, name),
                name=f"gh-push-{owner}-{name}",
                daemon=True,
            )
            t.start()

    def trigger_user_github_sync_async(
        self,
        username: str,
        github_username: str | None = None,
        sync_mode: str = "bidirectional",
        token: str | None = None,
    ) -> None:
        t = threading.Thread(
            target=sync_github_user,
            kwargs={
                "db": self.db,
                "git_ops": self.data_dir,
                "username": username,
                "github_username": github_username,
                "sync_mode": sync_mode,
                "token": token,
            },
            name=f"gh-sync-user-{username}",
            daemon=True,
        )
        t.start()

    def search_code_across_repos(self, query: str, include_private: bool = False, max_total: int = 80) -> list[dict[str, Any]]:
        q = query.strip()
        if not q:
            return []
        repos = self.db.list_repos(include_private=include_private)
        results: list[dict[str, Any]] = []
        for r in repos:
            if len(results) >= max_total:
                break
            rpath = repo_disk_path(self.data_dir, r["owner"], r["name"])
            if is_empty_repo(rpath):
                continue
            branch = get_default_branch(rpath)
            matches = grep_repo(rpath, branch, q, max_matches=min(15, max_total - len(results)))
            for m in matches:
                results.append(
                    {
                        "owner": r["owner"],
                        "repo": r["name"],
                        "branch": branch,
                        "path": m["path"],
                        "line": m["line"],
                        "text": m["text"],
                    }
                )
        return results


class AchillesHubServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, server_address: tuple[str, int], data_dir: str, quiet: bool = False) -> None:
        self.app = AchillesHubApp(data_dir)
        self.scheduler = SyncScheduler(self.app.db, self.app.data_dir)
        self.quiet = quiet
        super().__init__(server_address, AchillesHubHandler)


class AchillesHubHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:
        if getattr(self.server, "quiet", False):
            return
        super().log_message(format, *args)

    @property
    def app(self) -> AchillesHubApp:
        return self.server.app  # type: ignore[attr-defined]

    @property
    def db(self) -> Database:
        return self.app.db

    def _external_base_url(self) -> str:
        proto = self.headers.get("X-Forwarded-Proto", "http").split(",")[0].strip() or "http"
        host = (
            self.headers.get("X-Forwarded-Host", "").split(",")[0].strip()
            or self.headers.get("Host", "").strip()
            or f"localhost:{self.server.server_port}"
        )
        return f"{proto}://{host}"

    def _read_body(self) -> bytes:
        te = (self.headers.get("Transfer-Encoding") or "").lower()
        if "chunked" in te:
            chunks: list[bytes] = []
            while True:
                line = self.rfile.readline()
                if not line:
                    break
                size_str = line.split(b";", 1)[0].strip()
                if not size_str:
                    break
                size = int(size_str, 16)
                if size == 0:
                    while True:
                        trailer = self.rfile.readline()
                        if not trailer or trailer in (b"\r\n", b"\n"):
                            break
                    break
                chunks.append(self.rfile.read(size))
                self.rfile.readline()
            return b"".join(chunks)

        length_hdr = self.headers.get("Content-Length")
        if not length_hdr:
            return b""
        try:
            length = int(length_hdr)
        except ValueError:
            return b""
        if length <= 0:
            return b""
        return self.rfile.read(length)

    def _parse_form(self) -> dict[str, str]:
        raw = self._read_body().decode("utf-8", errors="replace")
        parsed = parse_qs(raw, keep_blank_values=True)
        return {k: v[0] if v else "" for k, v in parsed.items()}

    def _parse_form_multi(self) -> dict[str, list[str]]:
        raw = self._read_body().decode("utf-8", errors="replace")
        return parse_qs(raw, keep_blank_values=True)

    def _send_bytes(
        self,
        status: int,
        data: bytes,
        content_type: str = "text/html; charset=utf-8",
        extra_headers: list[tuple[str, str]] | None = None,
    ) -> None:
        headers_out = list(extra_headers) if extra_headers else []
        has_ce = any(k.lower() == "content-encoding" for k, _ in headers_out)
        accept_enc = (self.headers.get("Accept-Encoding") or "").lower()
        ctype_lower = content_type.lower()
        if (
            not has_ce
            and int(status) == 200
            and len(data) >= 512
            and "gzip" in accept_enc
            and (
                ctype_lower.startswith("text/")
                or ctype_lower.startswith("application/json")
                or ctype_lower.startswith("application/javascript")
            )
        ):
            data = gzip.compress(data, compresslevel=5)
            headers_out.append(("Content-Encoding", "gzip"))
            headers_out.append(("Vary", "Accept-Encoding"))

        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Connection", "close")
        for k, v in headers_out:
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _send_html(self, html_str: str, status: int = 200, extra_headers: list[tuple[str, str]] | None = None) -> None:
        self._send_bytes(status, html_str.encode("utf-8"), "text/html; charset=utf-8", extra_headers)

    def _send_json(self, payload: Any, status: int = 200) -> None:
        body = json.dumps(payload, indent=2).encode("utf-8")
        self._send_bytes(status, body, "application/json; charset=utf-8")

    def _redirect(self, location: str, extra_headers: list[tuple[str, str]] | None = None) -> None:
        headers = [("Location", location)]
        if extra_headers:
            headers.extend(extra_headers)
        self._send_bytes(HTTPStatus.SEE_OTHER, b"", "text/plain; charset=utf-8", headers)

    def _redirect_permanent(self, location: str) -> None:
        self._send_bytes(
            HTTPStatus.MOVED_PERMANENTLY,
            b"",
            "text/plain; charset=utf-8",
            [("Location", location)],
        )

    def _send_401_basic(self, message: str = "Authentication required") -> None:
        self._send_bytes(
            HTTPStatus.UNAUTHORIZED,
            message.encode("utf-8"),
            "text/plain; charset=utf-8",
            [("WWW-Authenticate", 'Basic realm="AchillesHub"')],
        )

    def _send_404(self, msg: str = "Not found") -> None:
        user = get_current_user(self.db, self.headers)
        prefs = self._get_prefs()
        body = f'<div class="card empty-state"><h2 style="margin:0 0 8px;">404 — Not Found</h2><p>{msg}</p><a class="btn" href="/">Back to Explore</a></div>'
        self._send_html(render_page("Not Found", body, user=user, prefs=prefs), status=404)

    def _can_read_repo(self, repo: dict[str, Any], user: dict[str, Any] | None) -> bool:
        if not repo["is_private"]:
            return True
        return user is not None

    def _can_write_repo(self, repo: dict[str, Any], user: dict[str, Any] | None) -> bool:
        if not user:
            return False
        if user.get("is_admin"):
            return True
        if user["username"].lower() == repo["owner"].lower():
            return True
        if self.db.get_org(repo["owner"]) is not None:
            return True
        return False

    def _get_prefs(self) -> dict[str, Any]:
        cookie_header = self.headers.get("Cookie")
        if not cookie_header:
            return normalize_prefs(None)
        cookie = SimpleCookie()
        try:
            cookie.load(cookie_header)
        except Exception:
            return normalize_prefs(None)
        raw: dict[str, Any] = {}
        prefs_morsel = cookie.get(PREFS_COOKIE_NAME)
        if prefs_morsel and prefs_morsel.value:
            try:
                decoded = json.loads(unquote(prefs_morsel.value))
                if isinstance(decoded, dict):
                    raw.update(decoded)
            except Exception:
                pass
        hl_morsel = cookie.get(HIGHLIGHT_COOKIE_NAME)
        if hl_morsel is not None and PREFS_COOKIE_NAME not in cookie:
            raw["highlight_achilles"] = hl_morsel.value == "1"
        elif hl_morsel is not None and "highlight_achilles" not in raw:
            raw["highlight_achilles"] = hl_morsel.value == "1"
        return normalize_prefs(raw)

    def _enrich_repos(self, repos: list[dict[str, Any]]) -> list[dict[str, Any]]:
        stars_map = self.db.star_counts_map()
        for r in repos:
            r["languages"] = self.app.repo_languages(r)
            r["star_count"] = stars_map.get(int(r["id"]), 0)
        return repos

    # ---- HTTP Methods ----

    def do_HEAD(self) -> None:
        self.do_GET()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        qs = parse_qs(parsed.query)

        # 1. Git Smart HTTP GET
        m_git = GIT_HTTP_RE.match(path)
        if m_git:
            self._handle_git_smart_http(m_git, parsed.query)
            return

        # 1b. Static cached assets
        if path == "/static/app.css":
            self._send_bytes(
                200,
                CSS.encode("utf-8"),
                "text/css; charset=utf-8",
                extra_headers=[("Cache-Control", "public, max-age=31536000, immutable")],
            )
            return
        if path == "/static/app.js":
            self._send_bytes(
                200,
                JS.encode("utf-8"),
                "application/javascript; charset=utf-8",
                extra_headers=[("Cache-Control", "public, max-age=31536000, immutable")],
            )
            return

        # 2. JSON API
        if path == "/api/health":
            self._send_json({"status": "ok", "service": "achilleshub", "version": __version__})
            return

        if path == "/api/me":
            user = get_current_user(self.db, self.headers)
            if not user:
                self._send_json({"error": "Authentication required"}, status=401)
                return
            self._send_json(
                {
                    "user": {
                        "username": user["username"],
                        "email": user.get("email", ""),
                        "is_admin": bool(user.get("is_admin")),
                    }
                }
            )
            return

        if path == "/api/orgs":
            user = get_current_user(self.db, self.headers)
            orgs = self.db.list_orgs(include_private_counts=user is not None)
            enriched_orgs = []
            for o in orgs:
                item = dict(o)
                item["follower_count"] = self.db.count_org_followers(int(o["id"]))
                item["is_following"] = self.db.is_following_org(user["id"] if user else None, int(o["id"]))
                enriched_orgs.append(item)
            self._send_json({"orgs": enriched_orgs})
            return

        if path == "/api/search":
            user = get_current_user(self.db, self.headers)
            q = (qs.get("q") or [""])[0].strip()
            repos = self.db.list_repos(include_private=user is not None, query=q) if q else []
            code = self.app.search_code_across_repos(q, include_private=user is not None) if q else []
            self._send_json({"query": q, "repos": repos, "code": code})
            return

        if path == "/api/monthly":
            user = get_current_user(self.db, self.headers)
            month = current_month_str()
            pub_repos = self._enrich_repos(self.db.list_repos(include_private=False))
            vote_counts = self.db.get_monthly_vote_counts(month)
            total_votes = sum(vote_counts.values())
            for r in pub_repos:
                r["votes"] = vote_counts.get(int(r["id"]), 0)
            pub_repos.sort(
                key=lambda r: (int(r["votes"]), int(r.get("star_count") or 0), int(r.get("fork_count") or 0)),
                reverse=True,
            )
            user_vote = self.db.get_user_monthly_vote(month, user["id"] if user else None)
            past_winners = self.db.get_past_monthly_winners(month)
            self._send_json(
                {
                    "month": month,
                    "total_votes": total_votes,
                    "user_vote_repo_id": user_vote,
                    "repos": pub_repos,
                    "past_winners": past_winners,
                }
            )
            return

        if path == "/api/repos":
            user = get_current_user(self.db, self.headers)
            q = (qs.get("q") or [""])[0]
            owner_filter = (qs.get("owner") or [""])[0].strip() or None
            repos = self.db.list_repos(owner=owner_filter, include_private=user is not None, query=q)
            stars_map = self.db.star_counts_map()
            enriched = []
            for r in repos:
                item = dict(r)
                item["languages"] = self.app.repo_languages(r)
                item["star_count"] = stars_map.get(int(r["id"]), 0)
                item["clone_url"] = f"{self._external_base_url()}/{r['owner']}/{r['name']}.git"
                enriched.append(item)
            self._send_json({"repos": enriched})
            return

        m_api_repo = re.match(r"^/api/repos/([^/]+)/([^/]+)$", path)
        if m_api_repo:
            owner, name = m_api_repo.group(1), m_api_repo.group(2)
            repo = self.db.get_repo(owner, name)
            user = get_current_user(self.db, self.headers)
            if not repo:
                self._send_json({"error": "Repository not found"}, status=404)
                return
            if not self._can_read_repo(repo, user):
                self._send_json({"error": "Authentication required"}, status=401)
                return
            rpath = repo_disk_path(self.app.data_dir, repo["owner"], repo["name"])
            empty = is_empty_repo(rpath)
            item = dict(repo)
            item["languages"] = self.app.repo_languages(repo)
            item["star_count"] = self.db.count_stars(repo["id"])
            item["is_starred"] = self.db.is_starred(user["id"] if user else None, repo["id"])
            item["fork_count"] = int(repo.get("fork_count") or 0)
            item["branches"] = [] if empty else list_branches(rpath)
            item["tags"] = [] if empty else list_tags(rpath)
            item["latest_commit"] = None if empty else self.app.repo_latest_commit(repo)
            item["clone_url"] = f"{self._external_base_url()}/{repo['owner']}/{repo['name']}.git"
            item["open_issues_count"] = len(self.db.list_issues(repo["id"], state="open"))
            item["open_prs_count"] = len(self.db.list_prs(repo["id"], state="open"))
            self._send_json(item)
            return

        m_api_lang = re.match(r"^/api/repos/([^/]+)/([^/]+)/languages$", path)
        if m_api_lang:
            owner, name = m_api_lang.group(1), m_api_lang.group(2)
            repo = self.db.get_repo(owner, name)
            user = get_current_user(self.db, self.headers)
            if not repo:
                self._send_json({"error": "Repository not found"}, status=404)
                return
            if not self._can_read_repo(repo, user):
                self._send_401_basic()
                return
            langs = self.app.repo_languages(repo)
            self._send_json({"owner": repo["owner"], "repo": repo["name"], "languages": langs})
            return

        m_api_issues = re.match(r"^/api/repos/([^/]+)/([^/]+)/issues$", path)
        if m_api_issues:
            owner, name = m_api_issues.group(1), m_api_issues.group(2)
            repo = self.db.get_repo(owner, name)
            user = get_current_user(self.db, self.headers)
            if not repo:
                self._send_json({"error": "Repository not found"}, status=404)
                return
            if not self._can_read_repo(repo, user):
                self._send_json({"error": "Authentication required"}, status=401)
                return
            state_filter = (qs.get("state") or ["open"])[0]
            issues = self.db.list_issues(repo["id"], state=None if state_filter == "all" else state_filter)
            self._send_json({"owner": repo["owner"], "repo": repo["name"], "issues": issues})
            return

        m_api_issue_detail = re.match(r"^/api/repos/([^/]+)/([^/]+)/issues/(\d+)$", path)
        if m_api_issue_detail:
            owner, name, num_s = m_api_issue_detail.group(1), m_api_issue_detail.group(2), m_api_issue_detail.group(3)
            repo = self.db.get_repo(owner, name)
            user = get_current_user(self.db, self.headers)
            if not repo:
                self._send_json({"error": "Repository not found"}, status=404)
                return
            if not self._can_read_repo(repo, user):
                self._send_json({"error": "Authentication required"}, status=401)
                return
            issue = self.db.get_issue(repo["id"], int(num_s))
            if not issue:
                self._send_json({"error": "Issue not found"}, status=404)
                return
            comments = self.db.list_issue_comments(issue["id"])
            self._send_json({"owner": repo["owner"], "repo": repo["name"], "issue": issue, "comments": comments})
            return

        m_api_pulls = re.match(r"^/api/repos/([^/]+)/([^/]+)/pulls$", path)
        if m_api_pulls:
            owner, name = m_api_pulls.group(1), m_api_pulls.group(2)
            repo = self.db.get_repo(owner, name)
            user = get_current_user(self.db, self.headers)
            if not repo:
                self._send_json({"error": "Repository not found"}, status=404)
                return
            if not self._can_read_repo(repo, user):
                self._send_json({"error": "Authentication required"}, status=401)
                return
            state_filter = (qs.get("state") or ["all"])[0]
            prs = self.db.list_prs(repo["id"], state=None if state_filter == "all" else state_filter)
            self._send_json({"owner": repo["owner"], "repo": repo["name"], "pulls": prs})
            return

        m_api_pull_detail = re.match(r"^/api/repos/([^/]+)/([^/]+)/pulls/(\d+)$", path)
        if m_api_pull_detail:
            owner, name, num_s = m_api_pull_detail.group(1), m_api_pull_detail.group(2), m_api_pull_detail.group(3)
            repo = self.db.get_repo(owner, name)
            user = get_current_user(self.db, self.headers)
            if not repo:
                self._send_json({"error": "Repository not found"}, status=404)
                return
            if not self._can_read_repo(repo, user):
                self._send_json({"error": "Authentication required"}, status=401)
                return
            pr = self.db.get_pr(repo["id"], int(num_s))
            if not pr:
                self._send_json({"error": "Pull request not found"}, status=404)
                return
            rpath = repo_disk_path(self.app.data_dir, repo["owner"], repo["name"])
            comp = compare_branches(rpath, pr["base_branch"], pr["head_branch"])
            self._send_json({"owner": repo["owner"], "repo": repo["name"], "pull": pr, "comparison": comp})
            return

        m_api_releases = re.match(r"^/api/repos/([^/]+)/([^/]+)/releases$", path)
        if m_api_releases:
            owner, name = m_api_releases.group(1), m_api_releases.group(2)
            repo = self.db.get_repo(owner, name)
            user = get_current_user(self.db, self.headers)
            if not repo:
                self._send_json({"error": "Repository not found"}, status=404)
                return
            if not self._can_read_repo(repo, user):
                self._send_json({"error": "Authentication required"}, status=401)
                return
            rpath = repo_disk_path(self.app.data_dir, repo["owner"], repo["name"])
            detailed_tags = [] if is_empty_repo(rpath) else list_tags_detailed(rpath)
            base_url = self._external_base_url()
            releases = []
            for t in detailed_tags:
                t_item = dict(t)
                t_name = t["name"]
                t_item["tarball_url"] = f"{base_url}/{quote(repo['owner'])}/{quote(repo['name'])}/archive/{quote(t_name)}.tar.gz"
                t_item["zipball_url"] = f"{base_url}/{quote(repo['owner'])}/{quote(repo['name'])}/archive/{quote(t_name)}.zip"
                releases.append(t_item)
            self._send_json({"owner": repo["owner"], "repo": repo["name"], "releases": releases})
            return

        m_api_tree = re.match(r"^/api/repos/([^/]+)/([^/]+)/tree$", path)
        if m_api_tree:
            owner, name = m_api_tree.group(1), m_api_tree.group(2)
            repo = self.db.get_repo(owner, name)
            user = get_current_user(self.db, self.headers)
            if not repo:
                self._send_json({"error": "Repository not found"}, status=404)
                return
            if not self._can_read_repo(repo, user):
                self._send_json({"error": "Authentication required"}, status=401)
                return
            rpath = repo_disk_path(self.app.data_dir, repo["owner"], repo["name"])
            default_ref = repo.get("default_branch") or "main"
            ref = (qs.get("ref") or [default_ref])[0].strip() or default_ref
            subpath = (qs.get("path") or [""])[0].strip("/")
            if is_empty_repo(rpath):
                self._send_json({"ref": ref, "path": subpath, "entries": [], "readme": None})
                return
            if not resolve_ref(rpath, ref):
                self._send_json({"error": f"Ref '{ref}' not found"}, status=404)
                return
            entries = list_tree(rpath, ref, subpath)
            readme_tuple = find_readme(rpath, ref, subpath)
            readme_obj = {"name": readme_tuple[0], "content": readme_tuple[1]} if readme_tuple else None
            self._send_json({"ref": ref, "path": subpath, "entries": entries, "readme": readme_obj})
            return

        m_api_blob = re.match(r"^/api/repos/([^/]+)/([^/]+)/blob$", path)
        if m_api_blob:
            owner, name = m_api_blob.group(1), m_api_blob.group(2)
            repo = self.db.get_repo(owner, name)
            user = get_current_user(self.db, self.headers)
            if not repo:
                self._send_json({"error": "Repository not found"}, status=404)
                return
            if not self._can_read_repo(repo, user):
                self._send_json({"error": "Authentication required"}, status=401)
                return
            rpath = repo_disk_path(self.app.data_dir, repo["owner"], repo["name"])
            default_ref = repo.get("default_branch") or "main"
            ref = (qs.get("ref") or [default_ref])[0].strip() or default_ref
            filepath = (qs.get("path") or [""])[0].strip("/")
            if not filepath:
                self._send_json({"error": "Query parameter 'path' is required"}, status=400)
                return
            raw = read_blob(rpath, ref, filepath)
            if raw is None:
                self._send_json({"error": f"File '{filepath}' not found at '{ref}'"}, status=404)
                return
            is_binary = b"\x00" in raw[:4096]
            lang = detect_language(filepath, raw)
            lang_name = lang.name if lang else "Text"
            content: str | None = None
            explain_data: dict[str, Any] | None = None
            if not is_binary:
                content = raw.decode("utf-8", errors="replace")
                explain_data = explain_achilles_code(content, lang_name, filename=filepath)
            self._send_json(
                {
                    "ref": ref,
                    "path": filepath,
                    "language": lang_name,
                    "size": len(raw),
                    "is_binary": is_binary,
                    "content": content,
                    "explain": explain_data,
                }
            )
            return

        m_api_commits = re.match(r"^/api/repos/([^/]+)/([^/]+)/commits$", path)
        if m_api_commits:
            owner, name = m_api_commits.group(1), m_api_commits.group(2)
            repo = self.db.get_repo(owner, name)
            user = get_current_user(self.db, self.headers)
            if not repo:
                self._send_json({"error": "Repository not found"}, status=404)
                return
            if not self._can_read_repo(repo, user):
                self._send_json({"error": "Authentication required"}, status=401)
                return
            rpath = repo_disk_path(self.app.data_dir, repo["owner"], repo["name"])
            default_ref = repo.get("default_branch") or "main"
            ref = (qs.get("ref") or [default_ref])[0].strip() or default_ref
            try:
                limit = int((qs.get("limit") or ["30"])[0])
            except ValueError:
                limit = 30
            limit = max(1, min(limit, 200))
            commits = [] if is_empty_repo(rpath) else list_commits(rpath, ref, limit=limit)
            self._send_json({"ref": ref, "commits": commits})
            return

        m_api_commit_detail = re.match(r"^/api/repos/([^/]+)/([^/]+)/commits/([^/]+)$", path)
        if m_api_commit_detail:
            owner, name, sha = m_api_commit_detail.group(1), m_api_commit_detail.group(2), m_api_commit_detail.group(3)
            repo = self.db.get_repo(owner, name)
            user = get_current_user(self.db, self.headers)
            if not repo:
                self._send_json({"error": "Repository not found"}, status=404)
                return
            if not self._can_read_repo(repo, user):
                self._send_json({"error": "Authentication required"}, status=401)
                return
            rpath = repo_disk_path(self.app.data_dir, repo["owner"], repo["name"])
            detail = get_commit_detail(rpath, sha)
            if not detail:
                self._send_json({"error": f"Commit '{sha}' not found"}, status=404)
                return
            diff_text = str(detail.get("diff") or "")
            commit_meta = {k: v for k, v in detail.items() if k != "diff"}
            self._send_json({"commit": commit_meta, "diff": diff_text})
            return

        # 3. Core Web UI routes
        user = get_current_user(self.db, self.headers)
        prefs = self._get_prefs()
        highlight_achilles = bool(prefs["highlight_achilles"])

        if path == "/":
            q = (qs.get("q") or [""])[0].strip()
            repos = self._enrich_repos(self.db.list_repos(include_private=user is not None, query=q))
            orgs = (
                self.db.list_followed_orgs(user["id"], include_private_counts=True)
                if user is not None
                else []
            )
            # Current month leader (if any votes exist)
            month = current_month_str()
            vote_counts = self.db.get_monthly_vote_counts(month)
            monthly_leader = None
            if vote_counts:
                pub_repos = [r for r in repos if not r["is_private"] and int(r["id"]) in vote_counts]
                if pub_repos:
                    pub_repos.sort(key=lambda r: (vote_counts.get(int(r["id"]), 0), int(r.get("star_count") or 0)), reverse=True)
                    top = dict(pub_repos[0])
                    top["votes"] = vote_counts[int(top["id"])]
                    monthly_leader = top
            self._send_html(
                render_home(
                    repos,
                    orgs,
                    user=user,
                    query=q,
                    highlight_achilles=highlight_achilles,
                    prefs=prefs,
                    monthly_leader=monthly_leader,
                )
            )
            return

        if path == "/home":
            self._redirect("/about")
            return

        if path == "/about":
            all_repos = self._enrich_repos(self.db.list_repos(include_private=False))
            month = current_month_str()
            vote_counts = self.db.get_monthly_vote_counts(month)
            monthly_leader = None
            if vote_counts:
                pub_repos = [r for r in all_repos if int(r["id"]) in vote_counts]
                if pub_repos:
                    pub_repos.sort(key=lambda r: (vote_counts.get(int(r["id"]), 0), int(r.get("star_count") or 0)), reverse=True)
                    top = dict(pub_repos[0])
                    top["votes"] = vote_counts[int(top["id"])]
                    monthly_leader = top
            self._send_html(
                render_home(
                    all_repos,
                    [],
                    user=user,
                    highlight_achilles=highlight_achilles,
                    prefs=prefs,
                    monthly_leader=monthly_leader,
                    about_mode=True,
                )
            )
            return

        if path == "/feed":
            if not user:
                self._redirect("/login")
                return
            all_repos = self._enrich_repos(self.db.list_repos(include_private=True))
            orgs = self.db.list_followed_orgs(user["id"], include_private_counts=True)
            followed_owners = {user["username"].lower()} | {o["name"].lower() for o in orgs}
            feed_items: list[dict[str, Any]] = []
            # Recent repositories & latest commits from followed orgs/users (or top public repos if none followed)
            candidate_repos = [r for r in all_repos if r["owner"].lower() in followed_owners] or all_repos[:15]
            for r in candidate_repos[:18]:
                c = self.app.repo_latest_commit(r)
                if c:
                    feed_items.append(
                        {
                            "kind": "commit",
                            "repo": r,
                            "actor": c.get("author") or r["owner"],
                            "title": c.get("subject") or "Updated repository",
                            "sha": c.get("short_sha") or "",
                            "timestamp": c.get("date") or r.get("created_at") or "",
                            "is_starred": self.db.is_starred(user["id"], r["id"]),
                        }
                    )
                else:
                    feed_items.append(
                        {
                            "kind": "repo",
                            "repo": r,
                            "actor": r["owner"],
                            "title": f"created {r['owner']}/{r['name']}",
                            "sha": "",
                            "timestamp": r.get("created_at") or "",
                            "is_starred": self.db.is_starred(user["id"], r["id"]),
                        }
                    )
            feed_items.sort(key=lambda x: str(x.get("timestamp") or ""), reverse=True)
            month = current_month_str()
            vote_counts = self.db.get_monthly_vote_counts(month)
            monthly_leader = None
            if vote_counts:
                pub_repos = [r for r in all_repos if not r["is_private"] and int(r["id"]) in vote_counts]
                if pub_repos:
                    pub_repos.sort(key=lambda r: (vote_counts.get(int(r["id"]), 0), int(r.get("star_count") or 0)), reverse=True)
                    top = dict(pub_repos[0])
                    top["votes"] = vote_counts[int(top["id"])]
                    monthly_leader = top
            self._send_html(
                render_home(
                    all_repos,
                    orgs,
                    user=user,
                    highlight_achilles=highlight_achilles,
                    prefs=prefs,
                    monthly_leader=monthly_leader,
                    feed_mode=True,
                    feed_items=feed_items[:20],
                )
            )
            return

        if path == "/search":
            q = (qs.get("q") or [""])[0].strip()
            repos = self._enrich_repos(self.db.list_repos(include_private=user is not None, query=q)) if q else []
            code_matches = self.app.search_code_across_repos(q, include_private=user is not None) if q else []
            self._send_html(
                render_search_page(
                    q,
                    repos,
                    code_matches,
                    user=user,
                    highlight_achilles=highlight_achilles,
                    prefs=prefs,
                )
            )
            return

        if path == "/monthly":
            month = current_month_str()
            pub_repos = self._enrich_repos(self.db.list_repos(include_private=False))
            vote_counts = self.db.get_monthly_vote_counts(month)
            total_votes = sum(vote_counts.values())
            for r in pub_repos:
                r["votes"] = vote_counts.get(int(r["id"]), 0)
            pub_repos.sort(
                key=lambda r: (int(r["votes"]), int(r.get("star_count") or 0), int(r.get("fork_count") or 0)),
                reverse=True,
            )
            user_vote = self.db.get_user_monthly_vote(month, user["id"] if user else None)
            past_winners = self.db.get_past_monthly_winners(month)
            flash = (qs.get("flash") or [""])[0]
            self._send_html(
                render_monthly_page(
                    month,
                    pub_repos,
                    total_votes,
                    user_vote,
                    past_winners,
                    user=user,
                    flash=flash,
                    prefs=prefs,
                )
            )
            return

        if path == "/orgs":
            orgs = self.db.list_orgs(include_private_counts=user is not None)
            self._send_html(render_orgs_list(orgs, user=user, prefs=prefs))
            return

        if path == "/orgs/new":
            if not user:
                self._redirect("/login")
                return
            self._send_html(render_new_org_page(user=user, prefs=prefs))
            return

        if path == "/settings":
            saved = (qs.get("saved") or [""])[0] == "1"
            self._send_html(render_settings_page(user=user, highlight_achilles=highlight_achilles, saved=saved, prefs=prefs))
            return

        if path == "/settings/profile":
            if not user:
                self._redirect("/login")
                return
            self._send_html(
                render_profile_settings_page(
                    user=user,
                    flash=(qs.get("flash") or [""])[0],
                    error=(qs.get("error") or [""])[0],
                    prefs=prefs,
                )
            )
            return

        if path == "/settings/pins":
            if not user:
                self._redirect("/login")
                return
            candidates: list[dict[str, Any]] = []
            seen_ids: set[int] = set()
            for r in self.db.list_repos(owner=user["username"], include_private=True):
                rid = int(r["id"])
                if rid not in seen_ids:
                    seen_ids.add(rid)
                    candidates.append(r)
            # Include public repos from organizations (followed orgs first, then remaining orgs)
            followed = self.db.list_followed_orgs(user["id"])
            all_orgs = self.db.list_orgs()
            org_names_ordered: list[str] = []
            seen_orgs: set[str] = set()
            for o in [*followed, *all_orgs]:
                key = o["name"].lower()
                if key not in seen_orgs:
                    seen_orgs.add(key)
                    org_names_ordered.append(o["name"])
            for oname in org_names_ordered:
                for r in self.db.list_repos(owner=oname, include_private=False):
                    rid = int(r["id"])
                    if rid not in seen_ids:
                        seen_ids.add(rid)
                        candidates.append(r)
            pinned_ids = [int(r["id"]) for r in self.db.list_pinned_repos(user["id"], include_private=True)]
            self._send_html(
                render_pins_settings_page(
                    user=user,
                    candidate_repos=candidates,
                    pinned_ids=pinned_ids,
                    flash=(qs.get("flash") or [""])[0],
                    error=(qs.get("error") or [""])[0],
                    prefs=prefs,
                )
            )
            return

        if path == "/settings/github":
            if not user:
                self._redirect("/login")
                return
            if not user.get("is_admin"):
                self._send_html(render_error_page(403, "Forbidden", "Only site administrators can manage GitHub Sync settings.", user=user, prefs=prefs), status=403)
                return
            self._render_github_settings(user, prefs, flash=(qs.get("flash") or [""])[0], error=(qs.get("error") or [""])[0])
            return

        if path == "/login":
            oauth_enabled = bool(self._github_oauth_creds()[0])
            self._send_html(render_login_page(prefs=prefs, github_oauth_enabled=oauth_enabled))
            return

        if path == "/auth/github":
            client_id, _ = self._github_oauth_creds()
            if not client_id:
                self._send_html(
                    render_login_page(
                        "GitHub OAuth is not configured on this server yet. Use 'Sign in with GitHub token' below or set ACHILLESHUB_GH_CLIENT_ID / ACHILLESHUB_GH_CLIENT_SECRET.",
                        prefs=prefs,
                        github_oauth_enabled=False,
                    ),
                    status=400,
                )
                return
            state = secrets.token_hex(16)
            cb = f"{self._external_base_url()}/auth/github/callback"
            gh_url = (
                "https://github.com/login/oauth/authorize?"
                f"client_id={quote(client_id)}&redirect_uri={quote(cb)}&scope=read%3Auser%20repo&state={state}"
            )
            self._redirect(
                gh_url,
                extra_headers=[("Set-Cookie", f"ach_oauth_state={state}; Path=/; HttpOnly; Max-Age=600; SameSite=Lax")],
            )
            return

        if path == "/auth/github/callback":
            self._handle_github_oauth_callback(qs, prefs)
            return

        if path == "/register":
            self._send_html(render_register_page(prefs=prefs))
            return

        if path == "/new":
            if not user:
                self._redirect("/login")
                return
            self._send_html(render_new_repo_page(self.db.list_orgs(), user, prefs=prefs))
            return

        if path == "/import":
            if not user:
                self._redirect("/login")
                return
            self._send_html(render_import_page(self.db.list_orgs(), user, prefs=prefs))
            return

        if path == "/settings/tokens":
            if not user:
                self._redirect("/login")
                return
            tokens = self.db.list_tokens(user["id"])
            self._send_html(render_tokens_page(user, tokens, prefs=prefs))
            return

        # 4. Organization settings & Owner / Repository routes
        parts = [p for p in path.strip("/").split("/") if p]
        if len(parts) == 1:
            self._handle_owner_page(
                parts[0],
                user,
                highlight_achilles=highlight_achilles,
                flash=(qs.get("flash") or [""])[0],
                prefs=prefs,
                tab=(qs.get("tab") or ["overview"])[0],
            )
            return

        if len(parts) == 2 and parts[1] == "settings":
            org = self.db.get_org(parts[0])
            if not org:
                redir_org = self.db.resolve_org_redirect(parts[0])
                if redir_org:
                    self._redirect_permanent(f"/{quote(redir_org)}/settings")
                    return
            if org and not self.db.get_repo(parts[0], "settings"):
                if not user:
                    self._redirect("/login")
                    return
                if not user.get("is_admin"):
                    self._send_html(render_error_page(403, "Forbidden", "Only administrators can manage organization settings.", user=user, prefs=prefs), status=403)
                    return
                self._send_html(
                    render_org_settings_page(
                        org,
                        user=user,
                        flash=(qs.get("flash") or [""])[0],
                        error=(qs.get("error") or [""])[0],
                        prefs=prefs,
                        redirects=self.db.list_org_redirects(org["name"]),
                    )
                )
                return

        if len(parts) >= 2:
            owner, repo_name = parts[0], parts[1]
            if repo_name.endswith(".git"):
                repo_name = repo_name[:-4]
            repo = self.db.get_repo(owner, repo_name)
            if not repo:
                redir_org = self.db.resolve_org_redirect(owner)
                if redir_org and self.db.get_repo(redir_org, repo_name):
                    tail = "/".join(quote(p, safe="") for p in parts[1:])
                    q_suffix = f"?{parsed.query}" if parsed.query else ""
                    self._redirect_permanent(f"/{quote(redir_org)}/{tail}{q_suffix}")
                    return
                self._send_404(f"Repository {owner}/{repo_name} not found.")
                return
            if not self._can_read_repo(repo, user):
                self._send_401_basic("Private repository")
                return
            self._handle_repo_get(repo, parts[2:], qs, user, highlight_achilles=highlight_achilles, prefs=prefs)
            return

        self._send_404()

    def _github_oauth_creds(self) -> tuple[str, str]:
        cid = os.environ.get("ACHILLESHUB_GH_CLIENT_ID", "").strip() or self.db.get_setting("github_oauth_client_id", "").strip()
        csec = os.environ.get("ACHILLESHUB_GH_CLIENT_SECRET", "").strip() or self.db.get_setting("github_oauth_client_secret", "").strip()
        return cid, csec

    def _login_or_create_github_user(
        self,
        gh_login: str,
        display_name: str = "",
        avatar_url: str = "",
        bio: str = "",
        clear_oauth_state: bool = False,
        github_token: str | None = None,
        trigger_sync: bool = False,
    ) -> None:
        raw_login = (gh_login or "").strip()
        try:
            username = validate_slug(raw_login, "username")
        except ValueError:
            cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", raw_login).strip(".-") or "gh-user"
            username = validate_slug(cleaned[:39], "username")
        u = self.db.get_user_by_username(username)
        if not u:
            if self.db.get_org(username):
                suffix = 1
                while self.db.get_user_by_username(f"{username}-gh{suffix}") or self.db.get_org(f"{username}-gh{suffix}"):
                    suffix += 1
                username = f"{username}-gh{suffix}"
            is_admin = self.db.count_users() == 0
            u = self.db.create_user(
                username,
                hash_password(secrets.token_urlsafe(32)),
                email="",
                is_admin=is_admin,
                bio=bio,
                display_name=display_name or username,
                avatar_url=avatar_url,
                github_login=raw_login,
                github_token=github_token or "",
            )
        else:
            self.db.update_user_github(
                u["id"],
                raw_login,
                github_token=github_token,
                display_name=display_name if (display_name and not (u.get("display_name") or "").strip()) else None,
                avatar_url=avatar_url if (avatar_url and not (u.get("avatar_url") or "").strip()) else None,
                bio=bio if (bio and not (u.get("bio") or "").strip()) else None,
            )
        if trigger_sync:
            self.app.trigger_user_github_sync_async(
                u["username"],
                github_username=raw_login,
                sync_mode="bidirectional",
                token=github_token,
            )
        sess = create_user_session(self.db, u["id"])
        extra_hdrs: list[tuple[str, str]] = []
        if clear_oauth_state:
            extra_hdrs.append(("Set-Cookie", "ach_oauth_state=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax"))
        extra_hdrs.append(("Set-Cookie", f"{SESSION_COOKIE_NAME}={sess}; Path=/; HttpOnly; SameSite=Lax"))
        self._redirect("/", extra_hdrs)

    def _handle_github_oauth_callback(self, qs: dict[str, list[str]], prefs: dict[str, Any]) -> None:
        client_id, client_secret = self._github_oauth_creds()
        oauth_enabled = bool(client_id)
        if not client_id or not client_secret:
            self._send_html(
                render_login_page("GitHub OAuth is not configured on this server.", prefs=prefs, github_oauth_enabled=False),
                status=400,
            )
            return

        if qs.get("error"):
            err_desc = (qs.get("error_description") or qs.get("error") or ["OAuth cancelled"])[0]
            self._send_html(
                render_login_page(f"GitHub sign-in failed: {err_desc}", prefs=prefs, github_oauth_enabled=oauth_enabled),
                status=400,
            )
            return

        state = (qs.get("state") or [""])[0].strip()
        code = (qs.get("code") or [""])[0].strip()
        cookie_state = ""
        cookie_hdr = self.headers.get("Cookie")
        if cookie_hdr:
            c = SimpleCookie()
            try:
                c.load(cookie_hdr)
                m = c.get("ach_oauth_state")
                if m:
                    cookie_state = m.value.strip()
            except Exception:
                pass
        if not state or not cookie_state or not secrets.compare_digest(state, cookie_state):
            self._send_html(
                render_login_page("Invalid or expired OAuth state. Please try signing in again.", prefs=prefs, github_oauth_enabled=oauth_enabled),
                status=400,
            )
            return
        if not code:
            self._send_html(
                render_login_page("Missing authorization code from GitHub.", prefs=prefs, github_oauth_enabled=oauth_enabled),
                status=400,
            )
            return

        cb = f"{self._external_base_url()}/auth/github/callback"
        form_bytes = urlencode(
            {
                "client_id": client_id,
                "client_secret": client_secret,
                "code": code,
                "redirect_uri": cb,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            "https://github.com/login/oauth/access_token",
            data=form_bytes,
            headers={
                "Accept": "application/json",
                "Content-Type": "application/x-www-form-urlencoded",
                "User-Agent": f"AchillesHub/{__version__}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                tok_data = json.loads(resp.read().decode("utf-8", errors="replace"))
        except Exception as exc:
            self._send_html(
                render_login_page(f"Failed to exchange GitHub OAuth code: {exc}", prefs=prefs, github_oauth_enabled=oauth_enabled),
                status=502,
            )
            return

        access_token = str(tok_data.get("access_token") or "").strip() if isinstance(tok_data, dict) else ""
        if not access_token:
            err_msg = str(tok_data.get("error_description") or tok_data.get("error") or "no access token returned") if isinstance(tok_data, dict) else "unauthorized"
            self._send_html(
                render_login_page(f"GitHub OAuth error: {err_msg}", prefs=prefs, github_oauth_enabled=oauth_enabled),
                status=401,
            )
            return

        who = github_whoami(access_token)
        if not who.get("ok") or not who.get("login"):
            self._send_html(
                render_login_page(
                    f"GitHub profile lookup failed: {who.get('error', 'unauthorized')}",
                    prefs=prefs,
                    github_oauth_enabled=oauth_enabled,
                ),
                status=401,
            )
            return

        self._login_or_create_github_user(
            who["login"],
            who.get("name", ""),
            avatar_url=who.get("avatar_url", ""),
            bio=who.get("bio", ""),
            clear_oauth_state=True,
            github_token=access_token,
            trigger_sync=True,
        )

    def _render_github_settings(
        self,
        user: dict[str, Any] | None,
        prefs: dict[str, Any],
        flash: str = "",
        error: str = "",
        token_user: str = "",
    ) -> None:
        tok = resolve_github_token(self.db)
        src = token_source_label(self.db)
        wh_secret = self.db.get_setting("github_webhook_secret", "")
        interval = self.db.get_setting("sync_interval_minutes", "5")
        webhook_url = f"{self._external_base_url()}/api/webhooks/github"
        oauth_client_id = self.db.get_setting("github_oauth_client_id", "")
        oauth_secret_set = bool(os.environ.get("ACHILLESHUB_GH_CLIENT_SECRET", "").strip() or self.db.get_setting("github_oauth_client_secret", "").strip())
        oauth_callback_url = f"{self._external_base_url()}/auth/github/callback"
        orgs = self.db.list_orgs()
        synced_count = len(self.db.list_synced_repos())
        self._send_html(
            render_github_settings_page(
                user,
                token_configured=bool(tok),
                token_source=src,
                token_user=token_user,
                webhook_secret_set=bool(wh_secret),
                sync_interval=interval,
                webhook_url=webhook_url,
                orgs=orgs,
                synced_count=synced_count,
                oauth_client_id=oauth_client_id,
                oauth_secret_set=oauth_secret_set,
                oauth_callback_url=oauth_callback_url,
                flash=flash,
                error=error,
                prefs=prefs,
            )
        )

    def _handle_api_issue_state(self, owner: str, name: str, num: int) -> None:
        repo = self.db.get_repo(owner, name)
        if not repo:
            self._send_json({"error": "Repository not found"}, status=404)
            return
        user = get_current_user(self.db, self.headers)
        if not user:
            self._send_json({"error": "Authentication required"}, status=401)
            return
        issue = self.db.get_issue(repo["id"], num)
        if not issue:
            self._send_json({"error": "Issue not found"}, status=404)
            return
        try:
            payload = json.loads(self._read_body().decode("utf-8"))
        except Exception:
            self._send_json({"error": "Invalid JSON body"}, status=400)
            return
        new_state = (payload.get("state") or "").strip().lower()
        if new_state not in ("open", "closed"):
            self._send_json({"error": "State must be 'open' or 'closed'"}, status=400)
            return
        self.db.set_issue_state(issue["id"], new_state)
        updated = self.db.get_issue(repo["id"], num)
        self._send_json({"issue": updated})

    def do_PATCH(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        m_api_issue_state = re.match(r"^/api/repos/([^/]+)/([^/]+)/issues/(\d+)(?:/state)?$", path)
        if m_api_issue_state:
            self._handle_api_issue_state(
                m_api_issue_state.group(1),
                m_api_issue_state.group(2),
                int(m_api_issue_state.group(3)),
            )
            return

        self._send_json({"error": "Not found"}, status=404)

    def do_DELETE(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        m_api_repo = re.match(r"^/api/repos/([^/]+)/([^/]+)$", path)
        if m_api_repo:
            owner, name = m_api_repo.group(1), m_api_repo.group(2)
            user = get_current_user(self.db, self.headers)
            if not user:
                self._send_json({"error": "Authentication required"}, status=401)
                return
            repo = self.db.get_repo(owner, name)
            if not repo:
                self._send_json({"error": "Repository not found"}, status=404)
                return
            if repo["owner"].lower() != user["username"].lower() and not user.get("is_admin"):
                self._send_json({"error": "Forbidden: only the repository owner or an admin can delete this repository"}, status=403)
                return
            delete_bare_repo(self.app.data_dir, repo["owner"], repo["name"])
            self.db.delete_repo(repo["id"])
            self._send_json({"ok": True, "deleted": f"{repo['owner']}/{repo['name']}"})
            return

        self._send_json({"error": "Not found"}, status=404)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        # 1. Git Smart HTTP POST
        m_git = GIT_HTTP_RE.match(path)
        if m_git:
            self._handle_git_smart_http(m_git, parsed.query)
            return

        # 2. JSON API POST routes
        if path == "/api/auth/token":
            try:
                payload = json.loads(self._read_body().decode("utf-8"))
            except Exception:
                self._send_json({"error": "Invalid JSON body"}, status=400)
                return
            if not isinstance(payload, dict):
                self._send_json({"error": "Invalid JSON body"}, status=400)
                return
            username = str(payload.get("username") or "").strip()
            password = str(payload.get("password") or "")
            label = str(payload.get("label") or "ah-cli").strip() or "ah-cli"
            if not username or not password:
                self._send_json({"error": "Username and password are required"}, status=400)
                return
            u = self.db.get_user_by_username(username)
            if not u or not verify_password(password, u["password_hash"]):
                self._send_json({"error": "Invalid username or password"}, status=401)
                return
            raw, tok_hash, prefix = generate_pat()
            self.db.create_token(u["id"], label, tok_hash, prefix)
            self._send_json({"token": raw, "username": u["username"]}, status=201)
            return

        if path == "/api/monthly/vote":
            user = get_current_user(self.db, self.headers)
            if not user:
                self._send_json({"error": "Authentication required"}, status=401)
                return
            try:
                payload = json.loads(self._read_body().decode("utf-8"))
            except Exception:
                self._send_json({"error": "Invalid JSON body"}, status=400)
                return
            repo = None
            if isinstance(payload, dict):
                if payload.get("owner") and payload.get("name"):
                    repo = self.db.get_repo(str(payload["owner"]).strip(), str(payload["name"]).strip())
                elif payload.get("repo_id") is not None:
                    try:
                        repo = self.db.get_repo_by_id(int(payload["repo_id"]))
                    except (TypeError, ValueError):
                        repo = None
            if not repo:
                self._send_json({"error": "Repository not found"}, status=404)
                return
            if repo.get("is_private"):
                self._send_json({"error": "Cannot vote for a private repository"}, status=400)
                return
            month = current_month_str()
            self.db.cast_monthly_vote(month, user["id"], repo["id"])
            self._send_json(
                {
                    "ok": True,
                    "month": month,
                    "voted": f"{repo['owner']}/{repo['name']}",
                    "repo_id": repo["id"],
                }
            )
            return

        if path in ("/api/render-markdown", "/api/markdown/preview"):
            raw_body = self._read_body().decode("utf-8", errors="replace")
            md_text = ""
            try:
                payload = json.loads(raw_body)
                if isinstance(payload, dict):
                    md_text = str(payload.get("markdown") or "")
            except Exception:
                md_text = raw_body
            self._send_json({"html": render_markdown(md_text)})
            return

        if path == "/api/webhooks/github":
            raw_body = self._read_body()
            secret = self.db.get_setting("github_webhook_secret", "").strip()
            sig_hdr = self.headers.get("X-Hub-Signature-256", "")
            if secret and not verify_github_webhook_signature(raw_body, sig_hdr, secret):
                self._send_json({"error": "Invalid webhook signature"}, status=403)
                return
            try:
                payload = json.loads(raw_body.decode("utf-8", errors="replace")) if raw_body else {}
            except Exception:
                self._send_json({"error": "Invalid JSON payload"}, status=400)
                return
            repo_obj = payload.get("repository") if isinstance(payload, dict) else {}
            if not isinstance(repo_obj, dict):
                repo_obj = {}
            full_name = str(repo_obj.get("full_name") or "")
            clone_url = str(repo_obj.get("clone_url") or "")
            matches = self.db.find_repos_by_github(full_name=full_name, clone_url=clone_url)
            synced = []
            for r in matches:
                res = sync_repo_pull(self.db, self.app.data_dir, r["owner"], r["name"])
                synced.append(res)
            self._send_json({"ok": True, "matched": len(matches), "synced": synced})
            return

        m_api_org_sync = re.match(r"^/api/orgs/([^/]+)/sync$", path)
        if m_api_org_sync:
            org_name = m_api_org_sync.group(1)
            raw_body = self._read_body().decode("utf-8", errors="replace").strip()
            mode = "bidirectional"
            if raw_body:
                try:
                    data = json.loads(raw_body)
                    if isinstance(data, dict) and data.get("sync_mode") in ("off", "pull", "bidirectional"):
                        mode = data["sync_mode"]
                except Exception:
                    pass
            res = sync_github_org(self.db, self.app.data_dir, org_name, sync_mode=mode)
            self._send_json(res, status=200 if res.get("ok") else 400)
            return

        m_api_org_follow = re.match(r"^/api/orgs/([^/]+)/follow$", path)
        if m_api_org_follow:
            user = get_current_user(self.db, self.headers)
            if not user:
                self._send_json({"error": "Authentication required"}, status=401)
                return
            org_name = m_api_org_follow.group(1)
            org = self.db.get_org(org_name)
            if not org:
                self._send_json({"error": "Organization not found"}, status=404)
                return
            following, follower_count = self.db.toggle_org_follow(int(user["id"]), int(org["id"]))
            self._send_json({"org": org["name"], "following": following, "follower_count": follower_count})
            return

        m_api_repo_sync = re.match(r"^/api/repos/([^/]+)/([^/]+)/sync$", path)
        if m_api_repo_sync:
            owner, name = m_api_repo_sync.group(1), m_api_repo_sync.group(2)
            repo = self.db.get_repo(owner, name)
            if not repo:
                self._send_json({"error": "Repository not found"}, status=404)
                return
            if repo.get("sync_mode") == "bidirectional":
                res = sync_repo_bidirectional(self.db, self.app.data_dir, repo["owner"], repo["name"])
            else:
                res = sync_repo_pull(self.db, self.app.data_dir, repo["owner"], repo["name"])
            self._send_json(res, status=200 if res.get("ok") else 400)
            return

        if path == "/api/repos":
            user = get_current_user(self.db, self.headers)
            if not user:
                self._send_json({"error": "Authentication required"}, status=401)
                return
            try:
                payload = json.loads(self._read_body().decode("utf-8"))
            except Exception:
                self._send_json({"error": "Invalid JSON body"}, status=400)
                return
            owner = (payload.get("owner") or user["username"]).strip()
            name = (payload.get("name") or "").strip()
            description = (payload.get("description") or "").strip()
            is_private = bool(payload.get("is_private", False))
            try:
                owner = validate_slug(owner, "owner")
                name = validate_slug(name, "repository name")
                if self.db.get_repo(owner, name):
                    self._send_json({"error": f"Repository {owner}/{name} already exists."}, status=409)
                    return
                create_bare_repo(self.app.data_dir, owner, name)
                repo = self.db.create_repo(owner, name, description=description, is_private=is_private)
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)
                return
            self._send_json(
                {"repo": repo, "clone_url": f"{self._external_base_url()}/{owner}/{name}.git"},
                status=201,
            )
            return

        m_api_issues_post = re.match(r"^/api/repos/([^/]+)/([^/]+)/issues$", path)
        if m_api_issues_post:
            owner, name = m_api_issues_post.group(1), m_api_issues_post.group(2)
            repo = self.db.get_repo(owner, name)
            if not repo:
                self._send_json({"error": "Repository not found"}, status=404)
                return
            user = get_current_user(self.db, self.headers)
            if not user:
                self._send_json({"error": "Authentication required"}, status=401)
                return
            try:
                payload = json.loads(self._read_body().decode("utf-8"))
            except Exception:
                self._send_json({"error": "Invalid JSON body"}, status=400)
                return
            title = (payload.get("title") or "").strip()
            body_text = (payload.get("body") or "").strip()
            labels = (payload.get("labels") or "").strip()
            if not title:
                self._send_json({"error": "Issue title is required"}, status=400)
                return
            iss = self.db.create_issue(repo["id"], title, body_text, user["username"], labels=labels)
            self._send_json({"issue": iss}, status=201)
            return

        m_api_star = re.match(r"^/api/repos/([^/]+)/([^/]+)/star$", path)
        if m_api_star:
            owner, name = m_api_star.group(1), m_api_star.group(2)
            user = get_current_user(self.db, self.headers)
            if not user:
                self._send_json({"error": "Authentication required"}, status=401)
                return
            repo = self.db.get_repo(owner, name)
            if not repo:
                self._send_json({"error": "Repository not found"}, status=404)
                return
            if not self._can_read_repo(repo, user):
                self._send_json({"error": "Authentication required"}, status=401)
                return
            starred, count = self.db.toggle_star(user["id"], repo["id"])
            self._send_json({"starred": starred, "star_count": count})
            return

        m_api_fork = re.match(r"^/api/repos/([^/]+)/([^/]+)/fork$", path)
        if m_api_fork:
            owner, name = m_api_fork.group(1), m_api_fork.group(2)
            user = get_current_user(self.db, self.headers)
            if not user:
                self._send_json({"error": "Authentication required"}, status=401)
                return
            repo = self.db.get_repo(owner, name)
            if not repo:
                self._send_json({"error": "Repository not found"}, status=404)
                return
            if not self._can_read_repo(repo, user):
                self._send_json({"error": "Authentication required"}, status=401)
                return
            raw_body = self._read_body().decode("utf-8", errors="replace").strip()
            dst_owner = user["username"]
            if raw_body:
                try:
                    payload = json.loads(raw_body)
                    if isinstance(payload, dict) and payload.get("owner"):
                        dst_owner = validate_slug(str(payload["owner"]).strip(), "owner")
                except Exception:
                    pass
            dst_name = repo["name"]
            if self.db.get_repo(dst_owner, dst_name):
                suffix = 1
                while self.db.get_repo(dst_owner, f"{dst_name}-fork-{suffix}"):
                    suffix += 1
                dst_name = f"{dst_name}-fork-{suffix}"
            try:
                _, def_br = fork_bare_repo(self.app.data_dir, repo["owner"], repo["name"], dst_owner, dst_name)
                created = self.db.create_repo(
                    dst_owner,
                    dst_name,
                    description=repo.get("description") or "",
                    is_private=bool(repo["is_private"]),
                    default_branch=def_br,
                    forked_from=f"{repo['owner']}/{repo['name']}",
                )
                self.db.increment_fork_count(repo["id"])
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)
                return
            self._send_json(
                {
                    "owner": dst_owner,
                    "name": dst_name,
                    "repo": created,
                    "clone_url": f"{self._external_base_url()}/{dst_owner}/{dst_name}.git",
                },
                status=201,
            )
            return

        m_api_issue_comment = re.match(r"^/api/repos/([^/]+)/([^/]+)/issues/(\d+)/comments$", path)
        if m_api_issue_comment:
            owner, name, num_s = m_api_issue_comment.group(1), m_api_issue_comment.group(2), m_api_issue_comment.group(3)
            repo = self.db.get_repo(owner, name)
            if not repo:
                self._send_json({"error": "Repository not found"}, status=404)
                return
            user = get_current_user(self.db, self.headers)
            if not user:
                self._send_json({"error": "Authentication required"}, status=401)
                return
            issue = self.db.get_issue(repo["id"], int(num_s))
            if not issue:
                self._send_json({"error": "Issue not found"}, status=404)
                return
            try:
                payload = json.loads(self._read_body().decode("utf-8"))
            except Exception:
                self._send_json({"error": "Invalid JSON body"}, status=400)
                return
            body_text = (payload.get("body") or "").strip() if isinstance(payload, dict) else ""
            if not body_text:
                self._send_json({"error": "Comment body is required"}, status=400)
                return
            comment = self.db.add_issue_comment(issue["id"], user["username"], body_text)
            self._send_json({"comment": comment}, status=201)
            return

        m_api_issue_state_post = re.match(r"^/api/repos/([^/]+)/([^/]+)/issues/(\d+)/state$", path)
        if m_api_issue_state_post:
            self._handle_api_issue_state(
                m_api_issue_state_post.group(1),
                m_api_issue_state_post.group(2),
                int(m_api_issue_state_post.group(3)),
            )
            return

        m_api_pulls_post = re.match(r"^/api/repos/([^/]+)/([^/]+)/pulls$", path)
        if m_api_pulls_post:
            owner, name = m_api_pulls_post.group(1), m_api_pulls_post.group(2)
            repo = self.db.get_repo(owner, name)
            if not repo:
                self._send_json({"error": "Repository not found"}, status=404)
                return
            user = get_current_user(self.db, self.headers)
            if not user:
                self._send_json({"error": "Authentication required"}, status=401)
                return
            try:
                payload = json.loads(self._read_body().decode("utf-8"))
            except Exception:
                self._send_json({"error": "Invalid JSON body"}, status=400)
                return
            title = (payload.get("title") or "").strip() if isinstance(payload, dict) else ""
            body_text = (payload.get("body") or "").strip() if isinstance(payload, dict) else ""
            head = (payload.get("head") or payload.get("head_branch") or "").strip() if isinstance(payload, dict) else ""
            base_br = (
                (payload.get("base") or payload.get("base_branch") or repo["default_branch"]).strip()
                if isinstance(payload, dict)
                else repo["default_branch"]
            )
            if not title or not head:
                self._send_json({"error": "Pull request title and head branch are required"}, status=400)
                return
            pr = self.db.create_pr(repo["id"], title, body_text, head, base_br or repo["default_branch"], user["username"])
            self._send_json({"pull": pr}, status=201)
            return

        m_api_pull_merge = re.match(r"^/api/repos/([^/]+)/([^/]+)/pulls/(\d+)/merge$", path)
        if m_api_pull_merge:
            owner, name, num_s = m_api_pull_merge.group(1), m_api_pull_merge.group(2), m_api_pull_merge.group(3)
            repo = self.db.get_repo(owner, name)
            if not repo:
                self._send_json({"error": "Repository not found"}, status=404)
                return
            user = get_current_user(self.db, self.headers)
            if not user:
                self._send_json({"error": "Authentication required"}, status=401)
                return
            pr = self.db.get_pr(repo["id"], int(num_s))
            if not pr:
                self._send_json({"error": "Pull request not found"}, status=404)
                return
            rpath = repo_disk_path(self.app.data_dir, repo["owner"], repo["name"])
            ok, msg = merge_pr_branches(
                rpath,
                pr["base_branch"],
                pr["head_branch"],
                author_name=user["username"],
                author_email=user["email"] or f"{user['username']}@achilleshub.local",
                message=f"Merge pull request #{pr['number']}: {pr['title']}",
            )
            if not ok:
                self._send_json({"ok": False, "error": msg}, status=409)
                return
            self.db.set_pr_state(pr["id"], "merged")
            latest_repo = self.db.get_repo(repo["owner"], repo["name"]) or repo
            self.app.trigger_bidirectional_push_async(latest_repo)
            updated_pr = self.db.get_pr(repo["id"], int(num_s))
            self._send_json({"ok": True, "message": msg, "pull": updated_pr})
            return

        if path == "/api/import":
            try:
                payload = json.loads(self._read_body().decode("utf-8"))
            except Exception:
                self._send_json({"error": "Invalid JSON body"}, status=400)
                return
            url = (payload.get("url") or "").strip()
            owner = (payload.get("owner") or "AchillesOrg").strip()
            name = (payload.get("name") or "").strip() or self._infer_repo_name(url)
            desc = (payload.get("description") or "").strip()
            try:
                _, default_branch = import_from_url(self.app.data_dir, owner, name, url)
                repo = self.db.create_repo(owner, name, description=desc, default_branch=default_branch)
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)
                return
            self._send_json({"repo": repo, "clone_url": f"{self._external_base_url()}/{owner}/{name}.git"}, status=201)
            return

        user = get_current_user(self.db, self.headers)
        prefs = self._get_prefs()

        # 3. Auth routes
        if path == "/login":
            form = self._parse_form()
            username = form.get("username", "").strip()
            password = form.get("password", "")
            u = self.db.get_user_by_username(username)
            if not u or not verify_password(password, u["password_hash"]):
                oauth_enabled = bool(self._github_oauth_creds()[0])
                self._send_html(
                    render_login_page("Invalid username or password.", prefs=prefs, github_oauth_enabled=oauth_enabled),
                    status=401,
                )
                return
            sess = create_user_session(self.db, u["id"])
            self._redirect("/", [("Set-Cookie", f"{SESSION_COOKIE_NAME}={sess}; Path=/; HttpOnly; SameSite=Lax")])
            return

        if path == "/register":
            form = self._parse_form()
            username = form.get("username", "").strip()
            email = form.get("email", "").strip()
            password = form.get("password", "")
            try:
                username = validate_slug(username, "username")
            except ValueError as exc:
                self._send_html(render_register_page(str(exc), prefs=prefs), status=400)
                return
            if len(password) < 4:
                self._send_html(render_register_page("Password must be at least 4 characters.", prefs=prefs), status=400)
                return
            if self.db.get_user_by_username(username) or self.db.get_org(username):
                self._send_html(render_register_page("Username is already taken.", prefs=prefs), status=409)
                return
            is_admin = self.db.count_users() == 0
            u = self.db.create_user(username, hash_password(password), email=email, is_admin=is_admin)
            sess = create_user_session(self.db, u["id"])
            self._redirect("/", [("Set-Cookie", f"{SESSION_COOKIE_NAME}={sess}; Path=/; HttpOnly; SameSite=Lax")])
            return

        if path == "/logout":
            tok = get_session_token_from_headers(self.headers)
            if tok:
                self.db.delete_session(tok)
            self._redirect("/", [("Set-Cookie", f"{SESSION_COOKIE_NAME}=; Path=/; Max-Age=0; HttpOnly")])
            return

        # 4. Monthly voting
        if path == "/monthly/vote":
            if not user:
                self._redirect("/login")
                return
            form = self._parse_form()
            repo_id_s = form.get("repo_id", "").strip()
            if not repo_id_s.isdigit():
                self._redirect("/monthly")
                return
            repo_id = int(repo_id_s)
            month = current_month_str()
            self.db.cast_monthly_vote(month, user["id"], repo_id)
            self._redirect("/monthly?flash=" + quote("Your vote has been recorded."))
            return

        # 5. Settings routes
        if path == "/settings":
            form = self._parse_form()
            new_prefs = normalize_prefs(
                {
                    "theme": form.get("theme", prefs["theme"]),
                    "code_font_size": form.get("code_font_size", prefs["code_font_size"]),
                    "tab_width": form.get("tab_width", prefs["tab_width"]),
                    "wrap_lines": form.get("wrap_lines") == "1",
                    "show_line_numbers": form.get("show_line_numbers") == "1" if "theme" in form or "show_line_numbers" in form else prefs["show_line_numbers"],
                    "compact_mode": form.get("compact_mode") == "1",
                    "highlight_achilles": form.get("highlight_achilles") == "1",
                    "readme_mode": form.get("readme_mode", prefs["readme_mode"]),
                }
            )
            hl_val = "1" if new_prefs["highlight_achilles"] else "0"
            prefs_cookie_val = quote(json.dumps(new_prefs, separators=(",", ":")))
            self._redirect(
                "/settings?saved=1",
                [
                    ("Set-Cookie", f"{PREFS_COOKIE_NAME}={prefs_cookie_val}; Path=/; Max-Age=31536000; SameSite=Lax"),
                    ("Set-Cookie", f"{HIGHLIGHT_COOKIE_NAME}={hl_val}; Path=/; Max-Age=31536000; SameSite=Lax"),
                ],
            )
            return

        if path == "/settings/profile":
            if not user:
                self._redirect("/login")
                return
            form = self._parse_form()
            display_name = form.get("display_name", "").strip()[:120]
            bio = form.get("bio", "").strip()[:500]
            avatar_url = form.get("avatar_url", "").strip()[:500]
            if avatar_url.lower().startswith(("javascript:", "data:", "vbscript:")):
                avatar_url = ""
            pronouns = form.get("pronouns", "").strip()[:40]
            website = form.get("website", "").strip()[:240]
            if website.lower().startswith(("javascript:", "data:", "vbscript:")):
                website = ""
            company = form.get("company", "").strip()[:100]
            location = form.get("location", "").strip()[:100]
            raw_social = form.get("social_links", "")
            clean_social = "\n".join(
                ln.strip()
                for ln in raw_social.splitlines()
                if ln.strip() and not ln.strip().lower().startswith(("javascript:", "data:", "vbscript:"))
            )[:1200]
            status_text = form.get("status_text", "").strip()[:100]
            self.db.update_user_profile(
                user["id"],
                display_name=display_name,
                bio=bio,
                avatar_url=avatar_url,
                pronouns=pronouns,
                website=website,
                company=company,
                location=location,
                social_links=clean_social,
                status_text=status_text,
            )
            self._redirect("/settings/profile?flash=" + quote("Profile updated."))
            return

        if path == "/settings/pins":
            if not user:
                self._redirect("/login")
                return
            form_multi = self._parse_form_multi()
            raw_ids: list[str] = list(form_multi.get("repo_id", []))
            for csv_val in form_multi.get("repo_ids", []):
                raw_ids.extend([p.strip() for p in csv_val.split(",") if p.strip()])
            valid_ids: list[int] = []
            seen: set[int] = set()
            for raw_id in raw_ids:
                try:
                    rid = int(raw_id)
                except ValueError:
                    continue
                if rid in seen:
                    continue
                repo_row = self.db.get_repo_by_id(rid)
                if not repo_row:
                    continue
                if repo_row["is_private"] and repo_row["owner"].lower() != user["username"].lower() and not user.get("is_admin"):
                    continue
                seen.add(rid)
                valid_ids.append(rid)
                if len(valid_ids) >= 6:
                    break
            self.db.set_pinned_repos(user["id"], valid_ids)
            self._redirect("/settings/pins?flash=" + quote("Pinned repositories updated."))
            return

        if path == "/auth/github-token":
            form = self._parse_form()
            gh_tok = form.get("github_token", "").strip()
            oauth_enabled = bool(self._github_oauth_creds()[0])
            if not gh_tok:
                self._send_html(
                    render_login_page("Please paste a valid GitHub token.", prefs=prefs, github_oauth_enabled=oauth_enabled),
                    status=400,
                )
                return
            who = github_whoami(gh_tok)
            if not who.get("ok") or not who.get("login"):
                self._send_html(
                    render_login_page(
                        f"GitHub token verification failed: {who.get('error', 'unauthorized')}",
                        prefs=prefs,
                        github_oauth_enabled=oauth_enabled,
                    ),
                    status=401,
                )
                return
            self._login_or_create_github_user(
                who["login"],
                who.get("name", ""),
                avatar_url=who.get("avatar_url", ""),
                bio=who.get("bio", ""),
                github_token=gh_tok,
            )
            return

        if path == "/settings/sync-my-github":
            if not user:
                self._redirect("/login")
                return
            gh_login = (user.get("github_login") or "").strip()
            if not gh_login and not user.get("is_admin"):
                body = '<div class="card empty-state"><h2 style="margin:0 0 8px;">403 — Forbidden</h2><p>Link your GitHub account by signing in with GitHub first.</p><a class="btn" href="/settings">Back to Settings</a></div>'
                self._send_html(render_page("Forbidden", body, user=user, prefs=prefs), status=403)
                return
            target_gh = gh_login or user["username"]
            self.app.trigger_user_github_sync_async(
                user["username"],
                github_username=target_gh,
                sync_mode="bidirectional",
            )
            msg = f"Syncing GitHub repositories for @{target_gh} in the background. Refresh in a moment."
            self._redirect(f"/{quote(user['username'])}?flash=" + quote(msg))
            return

        if path == "/settings/github":
            if not user:
                self._redirect("/login")
                return
            if not user.get("is_admin"):
                self._send_html(render_error_page(403, "Forbidden", "Only site administrators can manage GitHub Sync settings.", user=user, prefs=prefs), status=403)
                return
            form = self._parse_form()
            if form.get("clear_github_token") == "1":
                self.db.delete_setting("github_token")
            elif form.get("github_token", "").strip():
                self.db.set_setting("github_token", form["github_token"].strip())

            if form.get("clear_webhook_secret") == "1":
                self.db.delete_setting("github_webhook_secret")
            elif form.get("github_webhook_secret", "").strip():
                self.db.set_setting("github_webhook_secret", form["github_webhook_secret"].strip())

            if "github_oauth_client_id" in form:
                cid_val = form.get("github_oauth_client_id", "").strip()
                if cid_val:
                    self.db.set_setting("github_oauth_client_id", cid_val)
                else:
                    self.db.delete_setting("github_oauth_client_id")
            if form.get("clear_oauth_secret") == "1":
                self.db.delete_setting("github_oauth_client_secret")
            elif form.get("github_oauth_client_secret", "").strip():
                self.db.set_setting("github_oauth_client_secret", form["github_oauth_client_secret"].strip())

            interval_raw = form.get("sync_interval_minutes", "").strip()
            if interval_raw:
                try:
                    iv = max(0, int(interval_raw))
                    self.db.set_setting("sync_interval_minutes", str(iv))
                except ValueError:
                    pass

            if form.get("test_token") == "1":
                tok = resolve_github_token(self.db)
                who = github_whoami(tok)
                if who.get("ok"):
                    self._render_github_settings(user, prefs, flash=f"Connected to GitHub as @{who['login']}.", token_user=who["login"])
                else:
                    self._render_github_settings(user, prefs, error=who.get("error", "Token check failed."))
                return

            self._redirect("/settings/github?flash=" + quote("GitHub sync settings saved."))
            return

        if path == "/settings/github/sync-all":
            if not user:
                self._redirect("/login")
                return
            if not user.get("is_admin"):
                self._send_html(render_error_page(403, "Forbidden", "Only site administrators can trigger global sync.", user=user, prefs=prefs), status=403)
                return
            res = sync_all_repos(self.db, self.app.data_dir)
            if res.get("ok"):
                msg = f"Synced {res['count']} repository(s)."
                self._redirect("/settings/github?flash=" + quote(msg))
            else:
                err = "; ".join(res.get("errors") or ["Sync failed"])[:240]
                self._redirect("/settings/github?error=" + quote(err))
            return

        if path == "/settings/tokens":
            if not user:
                self._redirect("/login")
                return
            form = self._parse_form()
            label = form.get("label", "").strip() or "default"
            raw, tok_hash, prefix = generate_pat()
            self.db.create_token(user["id"], label, tok_hash, prefix)
            tokens = self.db.list_tokens(user["id"])
            self._send_html(render_tokens_page(user, tokens, newly_created=raw, prefs=prefs))
            return

        m_del_tok = re.match(r"^/settings/tokens/(\d+)/delete$", path)
        if m_del_tok:
            if not user:
                self._redirect("/login")
                return
            self.db.delete_token(user["id"], int(m_del_tok.group(1)))
            self._redirect("/settings/tokens")
            return

        # 6. Organization POST routes
        if path == "/orgs/new":
            if not user:
                self._redirect("/login")
                return
            form = self._parse_form()
            name = form.get("name", "").strip()
            display_name = form.get("display_name", "").strip()
            description = form.get("description", "").strip()
            website = form.get("website", "").strip()
            github_org = form.get("github_org", "").strip()
            sync_mode = form.get("sync_mode", "off").strip()
            try:
                name = validate_slug(name, "organization name")
                if self.db.get_org(name) or self.db.get_user_by_username(name):
                    raise ValueError(f"Account or organization '{name}' already exists.")
                created_org = self.db.create_org(
                    name,
                    display_name=display_name or name,
                    description=description,
                    website=website,
                    github_org=github_org,
                    sync_mode=sync_mode,
                )
                self.db.follow_org(user["id"], created_org["id"])
            except Exception as exc:
                self._send_html(render_new_org_page(user, error=str(exc), prefs=prefs), status=400)
                return
            self._redirect(f"/{quote(name)}")
            return

        if path == "/new":
            if not user:
                self._redirect("/login")
                return
            form = self._parse_form()
            owner = form.get("owner", user["username"]).strip()
            name = form.get("name", "").strip()
            description = form.get("description", "").strip()
            is_private = form.get("is_private") == "1"
            lic_choice = form.get("license", "").strip()
            custom_lic = form.get("custom_license_text", "").strip()
            try:
                owner = validate_slug(owner, "owner")
                name = validate_slug(name, "repository name")
                if self.db.get_repo(owner, name):
                    raise ValueError(f"Repository {owner}/{name} already exists.")
                rpath = create_bare_repo(self.app.data_dir, owner, name)
                self.db.create_repo(owner, name, description=description, is_private=is_private)
                lic_file, lic_body = self._build_initial_license(lic_choice, owner, custom_lic)
                if lic_file and lic_body:
                    ok_lic, err_lic = commit_file_to_bare_repo(
                        rpath,
                        branch="main",
                        filepath=lic_file,
                        content_bytes=lic_body.encode("utf-8"),
                        message=f"Add {lic_file}",
                        author_name=user["username"],
                        author_email=user.get("email") or f"{user['username']}@achilleshub.local",
                    )
                    if not ok_lic:
                        raise ValueError(f"Repository created, but failed to add license: {err_lic}")
            except Exception as exc:
                self._send_html(render_new_repo_page(self.db.list_orgs(), user, error=str(exc), prefs=prefs), status=400)
                return
            self._redirect(f"/{quote(owner)}/{quote(name)}")
            return

        if path == "/import":
            if not user:
                self._redirect("/login")
                return
            form = self._parse_form()
            url = form.get("url", "").strip()
            owner = form.get("owner", "AchillesOrg").strip()
            name = form.get("name", "").strip() or self._infer_repo_name(url)
            description = form.get("description", "").strip()
            try:
                owner = validate_slug(owner, "owner")
                name = validate_slug(name, "repository name")
                if self.db.get_repo(owner, name):
                    raise ValueError(f"Repository {owner}/{name} already exists.")
                _, default_branch = import_from_url(self.app.data_dir, owner, name, url)
                self.db.create_repo(owner, name, description=description, default_branch=default_branch)
            except Exception as exc:
                self._send_html(render_import_page(self.db.list_orgs(), user, error=str(exc), prefs=prefs), status=400)
                return
            self._redirect(f"/{quote(owner)}/{quote(name)}")
            return

        # 7. Org/User follow, Org settings/sync and Repo POST routes
        parts = [p for p in path.strip("/").split("/") if p]
        if len(parts) == 2 and parts[1] == "follow":
            if not self.db.get_repo(parts[0], "follow"):
                if not user:
                    self._redirect("/login")
                    return
                org = self.db.get_org(parts[0])
                if org:
                    self.db.toggle_org_follow(user["id"], org["id"])
                    self._redirect(f"/{quote(org['name'])}")
                    return
                acct = self.db.get_user_by_username(parts[0])
                if acct:
                    if acct["id"] != user["id"]:
                        self.db.toggle_user_follow(user["id"], acct["id"])
                    self._redirect(f"/{quote(acct['username'])}")
                    return
                self._send_404()
                return

        if len(parts) == 2 and parts[1] in ("settings", "sync", "rename"):
            org = self.db.get_org(parts[0])
            if org and not self.db.get_repo(parts[0], parts[1]):
                if not user:
                    self._redirect("/login")
                    return
                if not user.get("is_admin"):
                    self._send_html(render_error_page(403, "Forbidden", "Only administrators can modify or sync organizations.", user=user, prefs=prefs), status=403)
                    return
                form = self._parse_form()
                if parts[1] == "settings":
                    self.db.update_org(
                        org["name"],
                        display_name=form.get("display_name", org["display_name"]).strip() or org["name"],
                        description=form.get("description", "").strip(),
                        website=form.get("website", "").strip(),
                        github_org=form.get("github_org", "").strip(),
                        sync_mode=form.get("sync_mode", "off").strip(),
                    )
                    self._redirect(f"/{quote(org['name'])}/settings?flash=" + quote("Organization settings saved."))
                    return
                if parts[1] == "rename":
                    raw_new = form.get("new_name", "").strip()
                    try:
                        new_slug = validate_slug(raw_new, "organization name")
                        old_name = org["name"]
                        if new_slug == old_name:
                            self._redirect(f"/{quote(old_name)}/settings?flash=" + quote("Organization name unchanged."))
                            return
                        renamed = self.db.rename_org(old_name, new_slug)
                        rename_owner_repos_dir(self.app.data_dir, old_name, renamed["name"])
                        self.app._lang_cache.clear()
                        self.app._commit_cache.clear()
                    except Exception as exc:
                        self._redirect(f"/{quote(org['name'])}/settings?error=" + quote(str(exc)[:240]))
                        return
                    self._redirect(
                        f"/{quote(renamed['name'])}/settings?flash="
                        + quote(f"Renamed organization '{old_name}' to '{renamed['name']}'. Old URLs and Git remotes now redirect automatically.")
                    )
                    return
                if parts[1] == "sync":
                    mode = org.get("sync_mode") if org.get("sync_mode") in ("pull", "bidirectional") else "bidirectional"
                    res = sync_github_org(self.db, self.app.data_dir, org["name"], sync_mode=mode)
                    target_org = res.get("org") or org["name"]
                    ret = form.get("return_to", "").strip() or f"/{quote(target_org)}"
                    if res.get("renamed_from") and ret.startswith(f"/{quote(org['name'])}"):
                        ret = ret.replace(f"/{quote(org['name'])}", f"/{quote(target_org)}", 1)
                    if res.get("ok"):
                        prefix = f"Renamed '{res['renamed_from']}' to '{target_org}' and synced " if res.get("renamed_from") else "Synced "
                        msg = f"{prefix}{res.get('total', 0)} repos from GitHub ({res.get('created', 0)} created, {res.get('updated', 0)} updated)."
                        self._redirect(f"{ret}?flash=" + quote(msg))
                    else:
                        err = res.get("error") or "; ".join(res.get("errors") or ["Sync failed"])
                        self._redirect(f"{ret}?error=" + quote(err[:240]))
                    return

        if len(parts) >= 3:
            owner, repo_name = parts[0], parts[1]
            repo = self.db.get_repo(owner, repo_name)
            if not repo:
                self._send_404()
                return
            if not user:
                self._redirect("/login")
                return
            self._handle_repo_post(repo, parts[2:], user, prefs=prefs)
            return

        self._send_404()

    # ---- Handlers ----

    def _build_initial_license(self, choice: str, owner: str, custom_text: str) -> tuple[str, str]:
        year = datetime.now(timezone.utc).year
        if choice in ("dpl-0.6", "dpl", "dpl-6.7"):
            body = (
                'license "Daniel Public License" {\n'
                "    version 0.6\n"
                f'    author "{owner}"\n\n'
                "    permit {\n"
                "        use\n"
                "        modify\n"
                "        distribute\n"
                "    }\n\n"
                "    require {\n"
                "        attribution\n"
                "        source_disclosure\n"
                "    }\n\n"
                "    forbid {\n"
                "        proprietary_derivatives\n"
                "    }\n"
                "}\n"
            )
            return ("LICENSE.dpl", body)
        if choice == "mit":
            body = (
                f"MIT License\n\nCopyright (c) {year} {owner}\n\n"
                "Permission is hereby granted, free of charge, to any person obtaining a copy "
                "of this software and associated documentation files (the \"Software\"), to deal "
                "in the Software without restriction, including without limitation the rights "
                "to use, copy, modify, merge, publish, distribute, sublicense, and/or sell "
                "copies of the Software, subject to including the above copyright notice.\n"
            )
            return ("LICENSE", body)
        if choice == "apache-2.0":
            body = (
                f"Apache License\nVersion 2.0, January 2004\nhttp://www.apache.org/licenses/\n\n"
                f"Copyright {year} {owner}\n\n"
                "Licensed under the Apache License, Version 2.0.\n"
            )
            return ("LICENSE", body)
        if choice == "gpl-3.0":
            body = (
                "GNU GENERAL PUBLIC LICENSE\nVersion 3, 29 June 2007\n\n"
                f"Copyright (C) {year} {owner}\n\n"
                "This program is free software: you can redistribute it and/or modify it "
                "under the terms of the GNU General Public License as published by the Free Software Foundation, version 3.\n"
            )
            return ("LICENSE", body)
        if choice == "unlicense":
            body = (
                "This is free and unencumbered software released into the public domain.\n\n"
                "Anyone is free to copy, modify, publish, use, compile, sell, or distribute this software.\n"
            )
            return ("LICENSE", body)
        if choice == "custom" and custom_text:
            return ("LICENSE", custom_text.rstrip() + "\n")
        return ("", "")

    def _infer_repo_name(self, url: str) -> str:
        clean = url.rstrip("/")
        if clean.endswith(".git"):
            clean = clean[:-4]
        return clean.rsplit("/", 1)[-1] if "/" in clean else clean

    def _handle_git_smart_http(self, match: re.Match, query_string: str) -> None:
        owner, repo_name, subpath = match.group(1), match.group(2), match.group(3)
        repo = self.db.get_repo(owner, repo_name)
        if not repo:
            redir_org = self.db.resolve_org_redirect(owner)
            if redir_org and self.db.get_repo(redir_org, repo_name):
                q_suffix = f"?{query_string}" if query_string else ""
                self._redirect_permanent(f"/{quote(redir_org)}/{quote(repo_name)}.git/{subpath}{q_suffix}")
                return
            self._send_bytes(404, b"Repository not found", "text/plain")
            return

        qs = parse_qs(query_string)
        service = (qs.get("service") or [""])[0]
        is_write = subpath == "git-receive-pack" or service == "git-receive-pack"

        auth_user = authenticate_basic_or_bearer(self.db, self.headers.get("Authorization"))

        if is_write or repo["is_private"]:
            if auth_user is None:
                self._send_401_basic("Authentication required for Git operation")
                return

        body = self._read_body() if self.command == "POST" else b""
        path_info = f"/{repo['owner']}/{repo['name']}.git/{subpath}"
        status, headers, resp_body = run_git_http_backend(
            self.app.data_dir,
            self.command,
            path_info,
            query_string,
            self.headers.get("Content-Type", ""),
            body,
            remote_user=auth_user["username"] if auth_user else "",
        )

        # After a push, sync default branch and trigger bidirectional push-back if configured
        if is_write and status == 200:
            rpath = repo_disk_path(self.app.data_dir, repo["owner"], repo["name"])
            detected = get_default_branch(rpath)
            if detected and detected != repo["default_branch"]:
                self.db.update_repo_default_branch(repo["id"], detected)
            if subpath == "git-receive-pack":
                latest_repo = self.db.get_repo(repo["owner"], repo["name"]) or repo
                self.app.trigger_bidirectional_push_async(latest_repo)

        self.send_response(status)
        has_cl = False
        for k, v in headers:
            if k.lower() == "content-length":
                has_cl = True
            self.send_header(k, v)
        if not has_cl:
            self.send_header("Content-Length", str(len(resp_body)))
        self.send_header("Connection", "close")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(resp_body)

    def _handle_owner_page(
        self,
        owner: str,
        user: dict[str, Any] | None,
        highlight_achilles: bool = False,
        flash: str = "",
        prefs: dict[str, Any] | None = None,
        tab: str = "overview",
    ) -> None:
        org = self.db.get_org(owner)
        acct = self.db.get_user_by_username(owner)
        if not org and not acct:
            redir_org = self.db.resolve_org_redirect(owner)
            if redir_org:
                q_suffix = f"?tab={quote(tab)}" if tab and tab != "overview" else ""
                self._redirect_permanent(f"/{quote(redir_org)}{q_suffix}")
                return
            self._send_404(f"Account '{owner}' not found.")
            return
        canonical = org["name"] if org else acct["username"]
        desc = org["description"] if org else acct["bio"]
        repos = self._enrich_repos(self.db.list_repos(owner=canonical, include_private=user is not None))
        profile_readme: dict[str, str] | None = None
        profile_repo_name = ".github" if org is not None else canonical
        profile_repo = self.db.get_repo(canonical, profile_repo_name)
        if profile_repo and (not profile_repo["is_private"] or user is not None):
            prpath = repo_disk_path(self.app.data_dir, canonical, profile_repo_name)
            if not is_empty_repo(prpath):
                pref = get_default_branch(prpath) or profile_repo["default_branch"]
                candidates = ["profile/README.md", "README.md"] if org is not None else ["README.md"]
                for cand in candidates:
                    blob = read_blob(prpath, pref, cand)
                    if blob is not None:
                        try:
                            md_text = blob.decode("utf-8", errors="replace")
                            cand_dir = cand.rsplit("/", 1)[0] if "/" in cand else ""
                            raw_prefix = f"/{quote(canonical)}/{quote(profile_repo_name)}/raw/{quote(pref)}"
                            if cand_dir:
                                raw_prefix = f"{raw_prefix}/{cand_dir}"
                            # Rewrite relative image paths (./foo.png or foo.png) in HTML img/source tags & Markdown
                            md_text = re.sub(
                                r'(<(?:img|source)\b[^>]*?\b(?:src|srcset)=["\'])(?:\./)?(?!(?:https?:|data:|/))([^"\']+)(["\'])',
                                rf"\1{raw_prefix}/\2\3",
                                md_text,
                                flags=re.IGNORECASE,
                            )
                            md_text = re.sub(
                                r'(!\[[^\]]*\]\()(?:\./)?(?!(?:https?:|data:|/))([^)]+)(\))',
                                rf"\1{raw_prefix}/\2\3",
                                md_text,
                            )
                            profile_readme = {
                                "repo": profile_repo_name,
                                "ref": pref,
                                "path": cand,
                                "content": md_text,
                            }
                            break
                        except Exception:
                            pass

        is_org = org is not None
        pinned_repos: list[dict[str, Any]] = []
        starred_repos: list[dict[str, Any]] = []
        if is_org:
            is_following = self.db.is_following_org(user["id"] if user else None, org["id"])
            follower_count = self.db.count_org_followers(org["id"])
            following_count = 0
            followed_orgs: list[dict[str, Any]] = []
            contributions: dict[str, int] = {}
        else:
            is_following = self.db.is_following_user(user["id"] if user else None, acct["id"])
            follower_count = self.db.count_user_followers(acct["id"])
            following_count = self.db.count_user_following(acct["id"])
            followed_orgs = self.db.list_followed_orgs(acct["id"], include_private_counts=user is not None)
            pinned_repos = self._enrich_repos(self.db.list_pinned_repos(acct["id"], include_private=user is not None))
            starred_repos = self._enrich_repos(self.db.list_starred_repos(acct["id"], include_private=user is not None))
            contributions = {}
            if tab not in ("repositories", "stars"):
                gh_login = (acct.get("github_login") or "").strip()
                gh_cal: dict[str, int] | None = None
                if gh_login:
                    gh_tok = (acct.get("github_token") or "").strip() or resolve_github_token(self.db)
                    if gh_tok:
                        gh_cal = fetch_github_contributions(gh_login, gh_tok)
                if gh_cal is not None:
                    contributions = gh_cal
                else:
                    since_dt = (datetime.now(timezone.utc) - timedelta(days=372)).strftime("%Y-%m-%d")
                    seen_shas: set[str] = set()
                    author_patterns = [
                        p
                        for p in (
                            acct.get("username"),
                            acct.get("display_name"),
                            acct.get("email"),
                            acct.get("github_login"),
                        )
                        if p and str(p).strip()
                    ]
                    for r in repos:
                        rpath = repo_disk_path(self.app.data_dir, r["owner"], r["name"])
                        for d, cnt in collect_commit_dates(rpath, since_dt, seen_shas=seen_shas).items():
                            contributions[d] = contributions.get(d, 0) + cnt
                    if author_patterns:
                        for o in self.db.list_orgs():
                            for orp in self.db.list_repos(owner=o["name"], include_private=user is not None):
                                rpath = repo_disk_path(self.app.data_dir, orp["owner"], orp["name"])
                                for d, cnt in collect_commit_dates(
                                    rpath,
                                    since_dt,
                                    author_patterns=author_patterns,
                                    seen_shas=seen_shas,
                                ).items():
                                    contributions[d] = contributions.get(d, 0) + cnt

        self._send_html(
            render_owner_profile(
                canonical,
                desc,
                is_org=is_org,
                repos=repos,
                user=user,
                highlight_achilles=highlight_achilles,
                org_data=org,
                user_data=acct,
                flash=flash,
                prefs=prefs,
                profile_readme=profile_readme,
                is_following=is_following,
                follower_count=follower_count,
                following_count=following_count,
                followed_orgs=followed_orgs,
                contributions=contributions,
                active_tab=tab,
                pinned_repos=pinned_repos,
                starred_repos=starred_repos,
            )
        )

    def _handle_repo_get(
        self,
        repo: dict[str, Any],
        rest: list[str],
        qs: dict[str, list[str]],
        user: dict[str, Any] | None,
        highlight_achilles: bool = False,
        prefs: dict[str, Any] | None = None,
    ) -> None:
        rpath = repo_disk_path(self.app.data_dir, repo["owner"], repo["name"])
        empty = is_empty_repo(rpath)
        branches = list_branches(rpath)
        tags = list_tags(rpath)
        default_ref = get_default_branch(rpath) if not empty else repo["default_branch"]
        issue_count = len(self.db.list_issues(repo["id"], state="open"))
        pr_count = len(self.db.list_prs(repo["id"], state="open"))
        tag_count = len(tags)
        star_count = self.db.count_stars(repo["id"])
        is_starred = self.db.is_starred(user["id"] if user else None, repo["id"])
        clone_url = f"{self._external_base_url()}/{repo['owner']}/{repo['name']}.git"

        # Root repo view: /<owner>/<repo>
        if not rest:
            entries = [] if empty else list_tree(rpath, default_ref, "")
            langs = [] if empty else self.app.repo_languages(repo)
            dpl = None if empty else find_dpl_license(rpath, default_ref)
            readme = None if empty else find_readme(rpath, default_ref, "")
            if readme:
                raw_prefix = f"/{quote(repo['owner'])}/{quote(repo['name'])}/raw/{quote(default_ref, safe='')}"
                md_text = re.sub(
                    r'(<(?:img|source)\b[^>]*?\b(?:src|srcset)=["\'])(?:\./)?(?!(?:https?:|data:|/))([^"\']+)(["\'])',
                    rf"\1{raw_prefix}/\2\3",
                    readme[1],
                    flags=re.IGNORECASE,
                )
                md_text = re.sub(
                    r'(!\[[^\]]*\]\()(?:\./)?(?!(?:https?:|data:|/))([^)]+)(\))',
                    rf"\1{raw_prefix}/\2\3",
                    md_text,
                )
                readme = (readme[0], md_text)
            latest_commit = None if empty else self.app.repo_latest_commit(repo)
            self._send_html(
                render_repo_tree(
                    repo=repo,
                    ref=default_ref,
                    subpath="",
                    branches=branches,
                    tags=tags,
                    entries=entries,
                    languages=langs,
                    dpl=dpl,
                    readme=readme,
                    clone_url=clone_url,
                    latest_commit=latest_commit,
                    is_empty=empty,
                    issue_count=issue_count,
                    pr_count=pr_count,
                    user=user,
                    highlight_achilles=highlight_achilles,
                    star_count=star_count,
                    is_starred=is_starred,
                    prefs=prefs,
                    can_write=self._can_write_repo(repo, user),
                )
            )
            return

        section = rest[0]

        if section == "archive" and len(rest) >= 2:
            raw_target = "/".join(rest[1:])
            if raw_target.endswith(".tar.gz"):
                fmt = "tar.gz"
                ref = raw_target[:-7]
                ctype = "application/gzip"
                ext = "tar.gz"
            elif raw_target.endswith(".zip"):
                fmt = "zip"
                ref = raw_target[:-4]
                ctype = "application/zip"
                ext = "zip"
            else:
                self._send_404("Unsupported archive format. Use .tar.gz or .zip.")
                return
            safe_ref = re.sub(r"[^A-Za-z0-9._-]+", "-", ref).strip("-") or "archive"
            prefix = f"{repo['name']}-{safe_ref}"
            data = archive_repo(rpath, ref, fmt=fmt, prefix=prefix)
            if data is None:
                self._send_404(f"Ref '{ref}' not found for archive.")
                return
            self._send_bytes(
                200,
                data,
                ctype,
                [("Content-Disposition", f'attachment; filename="{prefix}.{ext}"')],
            )
            return

        if section == "releases":
            detailed_tags = [] if empty else list_tags_detailed(rpath)
            self._send_html(
                render_releases_page(
                    repo,
                    detailed_tags,
                    default_ref,
                    issue_count,
                    pr_count,
                    star_count,
                    is_starred,
                    user,
                    prefs=prefs,
                )
            )
            return

        if section == "settings":
            flash = (qs.get("flash") or [""])[0]
            error = (qs.get("error") or [""])[0]
            self._send_html(
                render_repo_settings_page(
                    repo,
                    branches,
                    default_ref,
                    issue_count,
                    pr_count,
                    tag_count,
                    star_count,
                    is_starred,
                    user,
                    flash=flash,
                    error=error,
                    prefs=prefs,
                )
            )
            return

        if section == "new-file":
            ref = rest[1] if len(rest) >= 2 else default_ref
            force_md = (qs.get("md") or [""])[0] == "1"
            template_mode = (qs.get("template") or [""])[0].strip().lower()
            req_name = (qs.get("name") or [""])[0].strip()
            default_path = req_name or ("README.md" if force_md else "")
            initial_content = ""
            lic_templates: dict[str, dict[str, str]] | None = None
            if template_mode == "license":
                lic_choices = [
                    ("dpl-0.6", "Daniel Public License (DPL v0.6)"),
                    ("mit", "MIT License"),
                    ("apache-2.0", "Apache License 2.0"),
                    ("gpl-3.0", "GNU GPL v3.0"),
                    ("unlicense", "The Unlicense"),
                    ("custom", "Custom license"),
                ]
                lic_templates = {}
                for k, lbl in lic_choices:
                    if k == "custom":
                        lic_templates[k] = {"label": lbl, "filename": "LICENSE", "body": ""}
                    else:
                        fn, txt = self._build_initial_license(k, repo["owner"], "")
                        lic_templates[k] = {"label": lbl, "filename": fn, "body": txt}
                if not default_path:
                    default_path = lic_templates["dpl-0.6"]["filename"]
                    initial_content = lic_templates["dpl-0.6"]["body"]
            self._send_html(
                render_file_editor_page(
                    repo,
                    ref,
                    default_path,
                    initial_content,
                    is_new=True,
                    issue_count=issue_count,
                    pr_count=pr_count,
                    tag_count=tag_count,
                    star_count=star_count,
                    is_starred=is_starred,
                    user=user,
                    error=(qs.get("error") or [""])[0],
                    prefs=prefs,
                    force_md=force_md or default_path.lower().endswith((".md", ".markdown")),
                    template_mode=template_mode,
                    license_templates=lic_templates,
                )
            )
            return

        if section == "edit" and len(rest) >= 3:
            ref = rest[1]
            filepath = "/".join(rest[2:])
            raw = read_blob(rpath, ref, filepath)
            if raw is None:
                self._send_404(f"File '{filepath}' not found at '{ref}'.")
                return
            if b"\x00" in raw[:4096]:
                self._send_404("Binary files cannot be edited in the browser.")
                return
            text = raw.decode("utf-8", errors="replace")
            self._send_html(
                render_file_editor_page(
                    repo,
                    ref,
                    filepath,
                    text,
                    is_new=False,
                    issue_count=issue_count,
                    pr_count=pr_count,
                    tag_count=tag_count,
                    star_count=star_count,
                    is_starred=is_starred,
                    user=user,
                    prefs=prefs,
                )
            )
            return

        if section == "tree" and len(rest) >= 2:
            ref = rest[1]
            subpath = "/".join(rest[2:])
            if not resolve_ref(rpath, ref):
                self._send_404(f"Ref '{ref}' not found.")
                return
            entries = list_tree(rpath, ref, subpath)
            langs = self.app.repo_languages(repo) if ref == default_ref else compute_repo_languages(rpath, ref)
            dpl = find_dpl_license(rpath, ref)
            readme = find_readme(rpath, ref, subpath)
            if readme:
                raw_prefix = f"/{quote(repo['owner'])}/{quote(repo['name'])}/raw/{quote(ref, safe='')}"
                if subpath:
                    raw_prefix = f"{raw_prefix}/{quote(subpath, safe='/')}"
                md_text = re.sub(
                    r'(<(?:img|source)\b[^>]*?\b(?:src|srcset)=["\'])(?:\./)?(?!(?:https?:|data:|/))([^"\']+)(["\'])',
                    rf"\1{raw_prefix}/\2\3",
                    readme[1],
                    flags=re.IGNORECASE,
                )
                md_text = re.sub(
                    r'(!\[[^\]]*\]\()(?:\./)?(?!(?:https?:|data:|/))([^)]+)(\))',
                    rf"\1{raw_prefix}/\2\3",
                    md_text,
                )
                readme = (readme[0], md_text)
            latest_commit = self.app.repo_latest_commit(repo, ref)
            self._send_html(
                render_repo_tree(
                    repo=repo,
                    ref=ref,
                    subpath=subpath,
                    branches=branches,
                    tags=tags,
                    entries=entries,
                    languages=langs,
                    dpl=dpl,
                    readme=readme,
                    clone_url=clone_url,
                    latest_commit=latest_commit,
                    is_empty=False,
                    issue_count=issue_count,
                    pr_count=pr_count,
                    user=user,
                    highlight_achilles=highlight_achilles,
                    star_count=star_count,
                    is_starred=is_starred,
                    prefs=prefs,
                    can_write=self._can_write_repo(repo, user),
                )
            )
            return

        if section == "blob" and len(rest) >= 3:
            ref = rest[1]
            filepath = "/".join(rest[2:])
            raw = read_blob(rpath, ref, filepath)
            if raw is None:
                self._send_404(f"File '{filepath}' not found at '{ref}'.")
                return
            is_binary = b"\x00" in raw[:4096]
            lang = detect_language(filepath, raw)
            highlighted = None
            explain_data = None
            if not is_binary:
                text = raw.decode("utf-8", errors="replace")
                highlighted = highlight_code(text, lang)
                if lang and lang.name in ACHILLES_LANG_NAMES:
                    explain_data = explain_achilles_code(text, lang.name, filename=filepath)
            self._send_html(
                render_blob_view(
                    repo=repo,
                    ref=ref,
                    filepath=filepath,
                    size_bytes=len(raw),
                    lang=lang,
                    highlighted_html=highlighted,
                    is_binary=is_binary,
                    explain_data=explain_data,
                    issue_count=issue_count,
                    pr_count=pr_count,
                    user=user,
                    highlight_achilles=highlight_achilles,
                    tag_count=tag_count,
                    star_count=star_count,
                    is_starred=is_starred,
                    prefs=prefs,
                    can_write=self._can_write_repo(repo, user),
                )
            )
            return

        if section == "raw" and len(rest) >= 3:
            ref = rest[1]
            filepath = "/".join(rest[2:])
            raw = read_blob(rpath, ref, filepath)
            if raw is None:
                self._send_bytes(404, b"Not found", "text/plain")
                return
            ctype, _ = mimetypes.guess_type(filepath)
            final_ctype = ctype or "text/plain; charset=utf-8"
            extra = [("Cache-Control", "public, max-age=300")] if final_ctype.startswith("image/") else None
            self._send_bytes(200, raw, final_ctype, extra)
            return

        if section == "blame" and len(rest) >= 3:
            ref = rest[1]
            filepath = "/".join(rest[2:])
            rows = blame_file(rpath, ref, filepath)
            if rows is None:
                self._send_404(f"Blame not available for '{filepath}' at '{ref}'.")
                return
            lang = detect_language(filepath, "\n".join(r["code"] for r in rows).encode("utf-8"))
            hl_lines: list[str] | None = None
            if rows:
                full_text = "\n".join(r["code"] for r in rows)
                hl_table = highlight_code(full_text, lang)
                hl_lines = re.findall(r'<td class="code-line">(.*?)</td>', hl_table, flags=re.S)
                if len(hl_lines) != len(rows):
                    hl_lines = None
            self._send_html(
                render_blame_view(
                    repo=repo,
                    ref=ref,
                    filepath=filepath,
                    blame_rows=rows,
                    highlighted_lines=hl_lines,
                    issue_count=issue_count,
                    pr_count=pr_count,
                    user=user,
                    tag_count=tag_count,
                    star_count=star_count,
                    is_starred=is_starred,
                    prefs=prefs,
                )
            )
            return

        if section == "commits":
            ref = rest[1] if len(rest) >= 2 else default_ref
            filepath = "/".join(rest[2:]) if len(rest) >= 3 else (qs.get("path") or [""])[0].strip()
            commits = [] if empty else list_commits(rpath, ref, limit=50, filepath=filepath)
            self._send_html(
                render_commits_list(
                    repo,
                    ref,
                    commits,
                    issue_count,
                    pr_count,
                    user,
                    filepath=filepath,
                    prefs=prefs,
                )
            )
            return

        if section == "commit" and len(rest) >= 2:
            sha = rest[1]
            detail = get_commit_detail(rpath, sha)
            if not detail:
                self._send_404(f"Commit '{sha}' not found.")
                return
            self._send_html(render_commit_detail(repo, detail, default_ref, issue_count, pr_count, user))
            return

        if section == "compare":
            base_ref = (qs.get("base") or [default_ref])[0].strip() or default_ref
            head_ref = (qs.get("head") or [default_ref])[0].strip() or default_ref
            comp = compare_branches(rpath, base_ref, head_ref)
            diff_html = render_diff_html(comp.get("diff", ""))
            want_json = (qs.get("format") or [""])[0].lower() == "json" or "application/json" in (self.headers.get("Accept") or "").lower()
            if want_json:
                self._send_json(
                    {
                        "base": base_ref,
                        "head": head_ref,
                        "commit_count": len(comp.get("commits", [])),
                        "commits": comp.get("commits", []),
                        "mergeable": comp.get("mergeable"),
                        "merge_status": comp.get("merge_status", "unknown"),
                        "diff_html": diff_html,
                    }
                )
                return
            st = comp.get("merge_status", "unknown")
            st_html = (
                '<span class="compare-status-clean">✓ Able to merge cleanly</span>'
                if st == "clean"
                else ('<span class="compare-status-conflict">✕ Merge conflict detected</span>' if st == "conflict" else "")
            )
            body = (
                f'<div class="page-toolbar"><div class="page-title-row">'
                f'<h1>Compare <code>{base_ref}</code> ... <code>{head_ref}</code></h1>'
                f'<span class="count-badge">{len(comp.get("commits", []))} commit(s)</span> {st_html}'
                f'</div></div><div class="card">{diff_html}</div>'
            )
            self._send_html(render_page(f"Compare {base_ref}...{head_ref}", body, user=user, prefs=prefs))
            return

        if section == "issues":
            if len(rest) == 1:
                state_filter = (qs.get("state") or ["open"])[0]
                label_filter = (qs.get("label") or [""])[0].strip()
                all_repo_issues = self.db.list_issues(repo["id"], state=None)
                all_labels = sorted({
                    lbl.strip()
                    for item in all_repo_issues
                    for lbl in (item.get("labels") or "").split(",")
                    if lbl.strip()
                }, key=str.lower)
                issues = self.db.list_issues(
                    repo["id"],
                    state=None if state_filter == "all" else state_filter,
                    label=label_filter,
                )
                self._send_html(
                    render_issues_list(
                        repo,
                        issues,
                        state_filter,
                        default_ref,
                        issue_count,
                        pr_count,
                        user,
                        label_filter=label_filter,
                        all_labels=all_labels,
                        prefs=prefs,
                    )
                )
                return
            if len(rest) == 2 and rest[1].isdigit():
                issue = self.db.get_issue(repo["id"], int(rest[1]))
                if not issue:
                    self._send_404("Issue not found.")
                    return
                comments = self.db.list_issue_comments(issue["id"])
                self._send_html(
                    render_issue_detail(repo, issue, comments, default_ref, issue_count, pr_count, user, prefs=prefs)
                )
                return

        if section == "pulls":
            if len(rest) == 1:
                label_filter = (qs.get("label") or [""])[0].strip()
                all_repo_prs = self.db.list_prs(repo["id"])
                all_labels = sorted({
                    lbl.strip()
                    for item in all_repo_prs
                    for lbl in (item.get("labels") or "").split(",")
                    if lbl.strip()
                }, key=str.lower)
                prs = self.db.list_prs(repo["id"], label=label_filter)
                self._send_html(
                    render_prs_list(
                        repo,
                        prs,
                        branches,
                        default_ref,
                        issue_count,
                        pr_count,
                        user,
                        label_filter=label_filter,
                        all_labels=all_labels,
                        prefs=prefs,
                    )
                )
                return
            if len(rest) == 2 and rest[1] == "new":
                if not user:
                    self._redirect("/login")
                    return
                base_br = (qs.get("base") or [default_ref])[0].strip()
                head_br = (qs.get("head") or [""])[0].strip()
                self._send_html(
                    render_new_pr_page(
                        repo,
                        branches,
                        default_ref,
                        issue_count,
                        pr_count,
                        user,
                        base_branch=base_br,
                        head_branch=head_br,
                        prefs=prefs,
                    )
                )
                return
            if len(rest) == 2 and rest[1].isdigit():
                pr = self.db.get_pr(repo["id"], int(rest[1]))
                if not pr:
                    self._send_404("Pull request not found.")
                    return
                comp = compare_branches(rpath, pr["base_branch"], pr["head_branch"])
                line_comments = self.db.list_pr_line_comments(pr["id"])
                flash = (qs.get("flash") or [""])[0]
                self._send_html(
                    render_pr_detail(
                        repo,
                        pr,
                        comp,
                        default_ref,
                        issue_count,
                        pr_count,
                        user,
                        flash=flash,
                        line_comments=line_comments,
                        prefs=prefs,
                    )
                )
                return

        self._send_404()

    def _handle_repo_post(
        self,
        repo: dict[str, Any],
        rest: list[str],
        user: dict[str, Any],
        prefs: dict[str, Any] | None = None,
    ) -> None:
        base = f"/{quote(repo['owner'])}/{quote(repo['name'])}"
        form = self._parse_form()

        if rest == ["star"]:
            self.db.toggle_star(user["id"], repo["id"])
            referer = self.headers.get("Referer", "")
            target = referer if referer.startswith(self._external_base_url()) else base
            self._redirect(target)
            return

        if rest == ["fork"]:
            dst_owner = form.get("owner", "").strip() or user["username"]
            dst_name = repo["name"]
            # Avoid collision if user already has a repo with the same name
            if self.db.get_repo(dst_owner, dst_name):
                suffix = 1
                while self.db.get_repo(dst_owner, f"{dst_name}-fork-{suffix}"):
                    suffix += 1
                dst_name = f"{dst_name}-fork-{suffix}"
            try:
                _, def_br = fork_bare_repo(self.app.data_dir, repo["owner"], repo["name"], dst_owner, dst_name)
                self.db.create_repo(
                    dst_owner,
                    dst_name,
                    description=repo.get("description") or "",
                    is_private=bool(repo["is_private"]),
                    default_branch=def_br,
                    forked_from=f"{repo['owner']}/{repo['name']}",
                )
                self.db.increment_fork_count(repo["id"])
            except Exception as exc:
                self._redirect(f"{base}?error=" + quote(str(exc)))
                return
            self._redirect(f"/{quote(dst_owner)}/{quote(dst_name)}")
            return

        if rest == ["settings"]:
            desc = form.get("description", "").strip()
            is_private = form.get("visibility", "public") == "private"
            def_br = form.get("default_branch", repo["default_branch"]).strip() or repo["default_branch"]
            gh_url = form.get("github_url", "").strip()
            sync_mode = form.get("sync_mode", "off").strip()
            if sync_mode not in ("off", "pull", "bidirectional"):
                sync_mode = "off"
            self.db.update_repo(
                repo["id"],
                description=desc,
                is_private=is_private,
                default_branch=def_br,
                github_url=gh_url,
                sync_mode=sync_mode,
            )
            rpath = repo_disk_path(self.app.data_dir, repo["owner"], repo["name"])
            if def_br in list_branches(rpath):
                set_default_branch(rpath, def_br)
            self._redirect(f"{base}/settings?flash=" + quote("Repository settings saved."))
            return

        if rest == ["sync"]:
            if repo.get("sync_mode") == "bidirectional":
                res = sync_repo_bidirectional(self.db, self.app.data_dir, repo["owner"], repo["name"])
            else:
                res = sync_repo_pull(self.db, self.app.data_dir, repo["owner"], repo["name"])
            if res.get("ok"):
                self._redirect(f"{base}/settings?flash=" + quote(f"Sync succeeded ({res.get('action', 'sync')})."))
            else:
                self._redirect(f"{base}/settings?error=" + quote(res.get("error", "Sync failed.")[:240]))
            return

        if rest == ["delete"]:
            confirm = form.get("confirm_name", "").strip()
            if confirm != repo["name"]:
                self._redirect(f"{base}/settings?error=" + quote("Confirmation name did not match repository name."))
                return
            delete_bare_repo(self.app.data_dir, repo["owner"], repo["name"])
            self.db.delete_repo(repo["id"])
            self._redirect("/")
            return

        if rest == ["branches"]:
            if not self._can_write_repo(repo, user):
                self._send_bytes(403, b"Forbidden", "text/plain")
                return
            new_branch = form.get("name", "").strip()
            source_ref = form.get("source_ref", repo["default_branch"]).strip() or repo["default_branch"]
            rpath = repo_disk_path(self.app.data_dir, repo["owner"], repo["name"])
            ok, res_msg = create_branch_in_bare_repo(rpath, new_branch, source_ref)
            if not ok:
                self._redirect(f"{base}/tree/{quote(source_ref, safe='')}?error=" + quote(res_msg[:240]))
                return
            self._redirect(f"{base}/tree/{quote(new_branch, safe='')}")
            return

        if rest == ["about"]:
            if not self._can_write_repo(repo, user):
                self._send_bytes(403, b"Forbidden", "text/plain")
                return
            desc = form.get("description", "").strip()
            self.db.update_repo(repo["id"], description=desc)
            self._redirect(base)
            return

        if len(rest) >= 3 and rest[0] == "delete-file":
            if not self._can_write_repo(repo, user):
                self._send_bytes(403, b"Forbidden", "text/plain")
                return
            ref = rest[1]
            filepath = "/".join(rest[2:])
            message = form.get("message", "").strip()
            rpath = repo_disk_path(self.app.data_dir, repo["owner"], repo["name"])
            ok, res_msg = delete_file_from_bare_repo(
                rpath,
                ref,
                filepath,
                message or f"Delete {filepath}",
                author_name=user["username"],
                author_email=user["email"] or f"{user['username']}@achilleshub.local",
            )
            if not ok:
                self._redirect(f"{base}/blob/{quote(ref, safe='')}/{quote(filepath, safe='/')}?error=" + quote(res_msg[:240]))
                return
            latest_repo = self.db.get_repo(repo["owner"], repo["name"]) or repo
            self.app.trigger_bidirectional_push_async(latest_repo)
            self._redirect(f"{base}/tree/{quote(ref, safe='')}")
            return

        if len(rest) == 2 and rest[0] == "commit-file":
            ref = rest[1]
            filepath = form.get("filepath", "").strip()
            content = form.get("content", "")
            message = form.get("message", "").strip()
            rpath = repo_disk_path(self.app.data_dir, repo["owner"], repo["name"])
            try:
                clean_path = sanitize_repo_filepath(filepath)
            except ValueError as exc:
                self._redirect(f"{base}/new-file/{quote(ref, safe='')}?error=" + quote(str(exc)))
                return
            ok, res_msg = commit_file_to_bare_repo(
                rpath,
                ref,
                clean_path,
                content.encode("utf-8"),
                message or f"Update {clean_path}",
                author_name=user["username"],
                author_email=user["email"] or f"{user['username']}@achilleshub.local",
            )
            if not ok:
                self._redirect(f"{base}/settings?error=" + quote(res_msg[:240]))
                return
            latest_repo = self.db.get_repo(repo["owner"], repo["name"]) or repo
            self.app.trigger_bidirectional_push_async(latest_repo)
            self._redirect(f"{base}/blob/{quote(ref, safe='')}/{quote(clean_path, safe='/')}")
            return

        if rest == ["issues"]:
            title = form.get("title", "").strip()
            body = form.get("body", "").strip()
            labels = form.get("labels", "").strip()
            if not title:
                self._redirect(f"{base}/issues")
                return
            iss = self.db.create_issue(repo["id"], title, body, user["username"], labels=labels)
            self._redirect(f"{base}/issues/{iss['number']}")
            return

        if len(rest) == 3 and rest[0] == "issues" and rest[1].isdigit() and rest[2] == "comment":
            issue = self.db.get_issue(repo["id"], int(rest[1]))
            if issue and form.get("body", "").strip():
                self.db.add_issue_comment(issue["id"], user["username"], form["body"].strip())
            self._redirect(f"{base}/issues/{rest[1]}")
            return

        if len(rest) == 3 and rest[0] == "issues" and rest[1].isdigit() and rest[2] == "state":
            issue = self.db.get_issue(repo["id"], int(rest[1]))
            new_state = form.get("state", "closed")
            if issue and new_state in ("open", "closed"):
                self.db.set_issue_state(issue["id"], new_state)
            self._redirect(f"{base}/issues/{rest[1]}")
            return

        if len(rest) == 3 and rest[0] == "issues" and rest[1].isdigit() and rest[2] == "labels":
            issue = self.db.get_issue(repo["id"], int(rest[1]))
            if issue:
                self.db.set_issue_labels(issue["id"], form.get("labels", ""))
            self._redirect(f"{base}/issues/{rest[1]}")
            return

        if rest == ["pulls"]:
            title = form.get("title", "").strip()
            body = form.get("body", "").strip()
            head = form.get("head_branch", "").strip()
            base_br = form.get("base_branch", repo["default_branch"]).strip()
            labels = form.get("labels", "").strip()
            if title and head and base_br:
                pr = self.db.create_pr(repo["id"], title, body, head, base_br, user["username"], labels=labels)
                self._redirect(f"{base}/pulls/{pr['number']}")
                return
            self._redirect(f"{base}/pulls")
            return

        if len(rest) == 3 and rest[0] == "pulls" and rest[1].isdigit() and rest[2] == "labels":
            pr = self.db.get_pr(repo["id"], int(rest[1]))
            if pr:
                self.db.set_pr_labels(pr["id"], form.get("labels", ""))
            self._redirect(f"{base}/pulls/{rest[1]}")
            return

        if len(rest) == 3 and rest[0] == "pulls" and rest[1].isdigit() and rest[2] == "line-comment":
            pr = self.db.get_pr(repo["id"], int(rest[1]))
            filepath = form.get("filepath", "").strip()
            body_txt = form.get("body", "").strip()
            try:
                line_num = int(form.get("line_num", "0"))
            except ValueError:
                line_num = 0
            if pr and filepath and line_num > 0 and body_txt:
                self.db.add_pr_line_comment(
                    pr["id"],
                    user.get("id"),
                    user["username"],
                    filepath,
                    line_num,
                    body_txt,
                )
            self._redirect(f"{base}/pulls/{rest[1]}")
            return

        if len(rest) == 3 and rest[0] == "pulls" and rest[1].isdigit() and rest[2] == "merge":
            pr = self.db.get_pr(repo["id"], int(rest[1]))
            if not pr:
                self._send_404()
                return
            rpath = repo_disk_path(self.app.data_dir, repo["owner"], repo["name"])
            ok, msg = merge_pr_branches(
                rpath,
                pr["base_branch"],
                pr["head_branch"],
                author_name=user["username"],
                author_email=user["email"] or f"{user['username']}@achilleshub.local",
                message=f"Merge pull request #{pr['number']}: {pr['title']}",
            )
            if ok:
                self.db.set_pr_state(pr["id"], "merged")
                latest_repo = self.db.get_repo(repo["owner"], repo["name"]) or repo
                self.app.trigger_bidirectional_push_async(latest_repo)
            self._redirect(f"{base}/pulls/{pr['number']}?flash={quote(msg)}")
            return

        self._send_404()


def serve(host: str = "0.0.0.0", port: int = 3000, data_dir: str = "./data") -> None:
    httpd = AchillesHubServer((host, port), data_dir=data_dir)
    httpd.scheduler.start()
    print(f"AchillesHub v{__version__} listening on http://{host}:{port}")
    print(f"Data directory: {os.path.abspath(data_dir)}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down AchillesHub…")
    finally:
        httpd.scheduler.stop()
        httpd.server_close()
