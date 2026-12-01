"""HTTP server for AchillesHub: Git Smart HTTP, web UI, and JSON REST API."""

from __future__ import annotations

import json
import mimetypes
import os
import re
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import parse_qs, quote, unquote, urlparse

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
from .db import Database
from .git_ops import (
    compare_branches,
    compute_repo_languages,
    create_bare_repo,
    find_dpl_license,
    find_readme,
    get_commit_detail,
    get_default_branch,
    import_from_url,
    is_empty_repo,
    list_branches,
    list_commits,
    list_tags,
    list_tree,
    merge_pr_branches,
    read_blob,
    repo_disk_path,
    resolve_ref,
    run_git_http_backend,
    validate_slug,
)
from .languages import ACHILLES_LANG_NAMES, detect_language, explain_achilles_code, highlight_code
from .templates import (
    render_blob_view,
    render_commit_detail,
    render_commits_list,
    render_home,
    render_import_page,
    render_issue_detail,
    render_issues_list,
    render_login_page,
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

HIGHLIGHT_COOKIE_NAME = "ach_highlight_langs"

GIT_HTTP_RE = re.compile(
    r"^/([^/]+)/([^/]+)\.git/(info/refs|git-upload-pack|git-receive-pack|HEAD|objects/.+)$"
)


class AchillesHubApp:
    """Shared application state attached to the ThreadingHTTPServer."""

    def __init__(self, data_dir: str) -> None:
        self.data_dir = os.path.abspath(data_dir)
        os.makedirs(self.data_dir, exist_ok=True)
        self.db = Database(os.path.join(self.data_dir, "achilleshub.db"))

    def repo_languages(self, repo: dict[str, Any]) -> list[dict[str, Any]]:
        rpath = repo_disk_path(self.data_dir, repo["owner"], repo["name"])
        if is_empty_repo(rpath):
            return []
        ref = get_default_branch(rpath)
        return compute_repo_languages(rpath, ref)


class AchillesHubServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, server_address: tuple[str, int], data_dir: str, quiet: bool = False) -> None:
        self.app = AchillesHubApp(data_dir)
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
                    # consume trailing CRLF / trailers
                    while True:
                        trailer = self.rfile.readline()
                        if not trailer or trailer in (b"\r\n", b"\n"):
                            break
                    break
                chunks.append(self.rfile.read(size))
                self.rfile.readline()  # trailing CRLF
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

    def _send_bytes(
        self,
        status: int,
        data: bytes,
        content_type: str = "text/html; charset=utf-8",
        extra_headers: list[tuple[str, str]] | None = None,
    ) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Connection", "close")
        if extra_headers:
            for k, v in extra_headers:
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

    def _send_401_basic(self, message: str = "Authentication required") -> None:
        self._send_bytes(
            HTTPStatus.UNAUTHORIZED,
            message.encode("utf-8"),
            "text/plain; charset=utf-8",
            [("WWW-Authenticate", 'Basic realm="AchillesHub"')],
        )

    def _send_404(self, msg: str = "Not found") -> None:
        user = get_current_user(self.db, self.headers)
        body = f'<div class="card empty-state"><h2 style="margin:0 0 8px;">404 — Not Found</h2><p>{msg}</p><a class="btn" href="/">Back to Explore</a></div>'
        self._send_html(render_page("Not Found", body, user=user), status=404)

    def _can_read_repo(self, repo: dict[str, Any], user: dict[str, Any] | None) -> bool:
        if not repo["is_private"]:
            return True
        return user is not None

    def _highlight_achilles(self) -> bool:
        cookie_header = self.headers.get("Cookie")
        if not cookie_header:
            return False
        cookie = SimpleCookie()
        try:
            cookie.load(cookie_header)
        except Exception:
            return False
        morsel = cookie.get(HIGHLIGHT_COOKIE_NAME)
        return bool(morsel and morsel.value == "1")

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

        if path == "/api/repos":
            user = get_current_user(self.db, self.headers)
            q = (qs.get("q") or [""])[0]
            repos = self.db.list_repos(include_private=user is not None, query=q)
            enriched = []
            for r in repos:
                item = dict(r)
                item["languages"] = self.app.repo_languages(r)
                item["clone_url"] = f"{self._external_base_url()}/{r['owner']}/{r['name']}.git"
                enriched.append(item)
            self._send_json({"repos": enriched})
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

        # 3. Core Web UI routes
        user = get_current_user(self.db, self.headers)
        highlight_achilles = self._highlight_achilles()

        if path == "/":
            q = (qs.get("q") or [""])[0].strip()
            repos = self.db.list_repos(include_private=user is not None, query=q)
            for r in repos:
                r["languages"] = self.app.repo_languages(r)
            orgs = self.db.list_orgs()
            self._send_html(render_home(repos, orgs, user=user, query=q, highlight_achilles=highlight_achilles))
            return

        if path == "/settings":
            saved = (qs.get("saved") or [""])[0] == "1"
            self._send_html(render_settings_page(user=user, highlight_achilles=highlight_achilles, saved=saved))
            return

        if path == "/login":
            self._send_html(render_login_page())
            return

        if path == "/register":
            self._send_html(render_register_page())
            return

        if path == "/new":
            if not user:
                self._redirect("/login")
                return
            self._send_html(render_new_repo_page(self.db.list_orgs(), user))
            return

        if path == "/import":
            self._send_html(render_import_page(self.db.list_orgs(), user))
            return

        if path == "/settings/tokens":
            if not user:
                self._redirect("/login")
                return
            tokens = self.db.list_tokens(user["id"])
            self._send_html(render_tokens_page(user, tokens))
            return

        # 4. Repository & Owner routes
        parts = [p for p in path.strip("/").split("/") if p]
        if len(parts) == 1:
            self._handle_owner_page(parts[0], user, highlight_achilles=highlight_achilles)
            return

        if len(parts) >= 2:
            owner, repo_name = parts[0], parts[1]
            if repo_name.endswith(".git"):
                repo_name = repo_name[:-4]
            repo = self.db.get_repo(owner, repo_name)
            if not repo:
                self._send_404(f"Repository {owner}/{repo_name} not found.")
                return
            if not self._can_read_repo(repo, user):
                self._send_401_basic("Private repository")
                return
            self._handle_repo_get(repo, parts[2:], qs, user, highlight_achilles=highlight_achilles)
            return

        self._send_404()

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        # 1. Git Smart HTTP POST
        m_git = GIT_HTTP_RE.match(path)
        if m_git:
            self._handle_git_smart_http(m_git, parsed.query)
            return

        # 2. JSON API POST routes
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

        # 3. Auth routes
        if path == "/login":
            form = self._parse_form()
            username = form.get("username", "").strip()
            password = form.get("password", "")
            u = self.db.get_user_by_username(username)
            if not u or not verify_password(password, u["password_hash"]):
                self._send_html(render_login_page("Invalid username or password."), status=401)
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
                self._send_html(render_register_page(str(exc)), status=400)
                return
            if len(password) < 4:
                self._send_html(render_register_page("Password must be at least 4 characters."), status=400)
                return
            if self.db.get_user_by_username(username) or self.db.get_org(username):
                self._send_html(render_register_page("Username is already taken."), status=409)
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

        if path == "/settings":
            form = self._parse_form()
            hl_val = "1" if form.get("highlight_achilles") == "1" else "0"
            self._redirect(
                "/settings?saved=1",
                [("Set-Cookie", f"{HIGHLIGHT_COOKIE_NAME}={hl_val}; Path=/; Max-Age=31536000; SameSite=Lax")],
            )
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
            self._send_html(render_tokens_page(user, tokens, newly_created=raw))
            return

        m_del_tok = re.match(r"^/settings/tokens/(\d+)/delete$", path)
        if m_del_tok:
            if not user:
                self._redirect("/login")
                return
            self.db.delete_token(user["id"], int(m_del_tok.group(1)))
            self._redirect("/settings/tokens")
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
            try:
                owner = validate_slug(owner, "owner")
                name = validate_slug(name, "repository name")
                if self.db.get_repo(owner, name):
                    raise ValueError(f"Repository {owner}/{name} already exists.")
                create_bare_repo(self.app.data_dir, owner, name)
                self.db.create_repo(owner, name, description=description, is_private=is_private)
            except Exception as exc:
                self._send_html(render_new_repo_page(self.db.list_orgs(), user, error=str(exc)), status=400)
                return
            self._redirect(f"/{quote(owner)}/{quote(name)}")
            return

        if path == "/import":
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
                self._send_html(render_import_page(self.db.list_orgs(), user, error=str(exc)), status=400)
                return
            self._redirect(f"/{quote(owner)}/{quote(name)}")
            return

        # 4. Repo POST routes (issues, comments, PRs, merge)
        parts = [p for p in path.strip("/").split("/") if p]
        if len(parts) >= 3:
            owner, repo_name = parts[0], parts[1]
            repo = self.db.get_repo(owner, repo_name)
            if not repo:
                self._send_404()
                return
            if not user:
                self._redirect("/login")
                return
            self._handle_repo_post(repo, parts[2:], user)
            return

        self._send_404()

    # ---- Handlers ----

    def _infer_repo_name(self, url: str) -> str:
        clean = url.rstrip("/")
        if clean.endswith(".git"):
            clean = clean[:-4]
        return clean.rsplit("/", 1)[-1] if "/" in clean else clean

    def _handle_git_smart_http(self, match: re.Match, query_string: str) -> None:
        owner, repo_name, subpath = match.group(1), match.group(2), match.group(3)
        repo = self.db.get_repo(owner, repo_name)
        if not repo:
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
        # Use canonical owner/name from DB so disk lookup matches case-insensitively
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

        # After a push, sync default branch if repo was previously empty
        if is_write and status == 200:
            rpath = repo_disk_path(self.app.data_dir, repo["owner"], repo["name"])
            detected = get_default_branch(rpath)
            if detected and detected != repo["default_branch"]:
                self.db.update_repo_default_branch(repo["id"], detected)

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

    def _handle_owner_page(self, owner: str, user: dict[str, Any] | None, highlight_achilles: bool = False) -> None:
        org = self.db.get_org(owner)
        acct = self.db.get_user_by_username(owner)
        if not org and not acct:
            self._send_404(f"Account '{owner}' not found.")
            return
        canonical = org["name"] if org else acct["username"]
        desc = org["description"] if org else acct["bio"]
        repos = self.db.list_repos(owner=canonical, include_private=user is not None)
        for r in repos:
            r["languages"] = self.app.repo_languages(r)
        self._send_html(
            render_owner_profile(
                canonical,
                desc,
                is_org=org is not None,
                repos=repos,
                user=user,
                highlight_achilles=highlight_achilles,
            )
        )

    def _handle_repo_get(
        self,
        repo: dict[str, Any],
        rest: list[str],
        qs: dict[str, list[str]],
        user: dict[str, Any] | None,
        highlight_achilles: bool = False,
    ) -> None:
        rpath = repo_disk_path(self.app.data_dir, repo["owner"], repo["name"])
        empty = is_empty_repo(rpath)
        branches = list_branches(rpath)
        tags = list_tags(rpath)
        default_ref = get_default_branch(rpath) if not empty else repo["default_branch"]
        issue_count = len(self.db.list_issues(repo["id"], state="open"))
        pr_count = len(self.db.list_prs(repo["id"], state="open"))
        clone_url = f"{self._external_base_url()}/{repo['owner']}/{repo['name']}.git"

        # Root repo view: /<owner>/<repo>
        if not rest:
            entries = [] if empty else list_tree(rpath, default_ref, "")
            langs = [] if empty else compute_repo_languages(rpath, default_ref)
            dpl = None if empty else find_dpl_license(rpath, default_ref)
            readme = None if empty else find_readme(rpath, default_ref, "")
            commits = [] if empty else list_commits(rpath, default_ref, limit=1)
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
                    latest_commit=commits[0] if commits else None,
                    is_empty=empty,
                    issue_count=issue_count,
                    pr_count=pr_count,
                    user=user,
                    highlight_achilles=highlight_achilles,
                )
            )
            return

        section = rest[0]

        if section == "tree" and len(rest) >= 2:
            ref = rest[1]
            subpath = "/".join(rest[2:])
            if not resolve_ref(rpath, ref):
                self._send_404(f"Ref '{ref}' not found.")
                return
            entries = list_tree(rpath, ref, subpath)
            langs = compute_repo_languages(rpath, ref)
            dpl = find_dpl_license(rpath, ref)
            readme = find_readme(rpath, ref, subpath)
            commits = list_commits(rpath, ref, limit=1)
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
                    latest_commit=commits[0] if commits else None,
                    is_empty=False,
                    issue_count=issue_count,
                    pr_count=pr_count,
                    user=user,
                    highlight_achilles=highlight_achilles,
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
            self._send_bytes(200, raw, ctype or "text/plain; charset=utf-8")
            return

        if section == "commits":
            ref = rest[1] if len(rest) >= 2 else default_ref
            commits = [] if empty else list_commits(rpath, ref, limit=50)
            self._send_html(render_commits_list(repo, ref, commits, issue_count, pr_count, user))
            return

        if section == "commit" and len(rest) >= 2:
            sha = rest[1]
            detail = get_commit_detail(rpath, sha)
            if not detail:
                self._send_404(f"Commit '{sha}' not found.")
                return
            self._send_html(render_commit_detail(repo, detail, default_ref, issue_count, pr_count, user))
            return

        if section == "issues":
            if len(rest) == 1:
                state_filter = (qs.get("state") or ["open"])[0]
                issues = self.db.list_issues(repo["id"], state=None if state_filter == "all" else state_filter)
                self._send_html(render_issues_list(repo, issues, state_filter, default_ref, issue_count, pr_count, user))
                return
            if len(rest) == 2 and rest[1].isdigit():
                issue = self.db.get_issue(repo["id"], int(rest[1]))
                if not issue:
                    self._send_404("Issue not found.")
                    return
                comments = self.db.list_issue_comments(issue["id"])
                self._send_html(render_issue_detail(repo, issue, comments, default_ref, issue_count, pr_count, user))
                return

        if section == "pulls":
            if len(rest) == 1:
                prs = self.db.list_prs(repo["id"])
                self._send_html(render_prs_list(repo, prs, branches, default_ref, issue_count, pr_count, user))
                return
            if len(rest) == 2 and rest[1].isdigit():
                pr = self.db.get_pr(repo["id"], int(rest[1]))
                if not pr:
                    self._send_404("Pull request not found.")
                    return
                comp = compare_branches(rpath, pr["base_branch"], pr["head_branch"])
                flash = (qs.get("flash") or [""])[0]
                self._send_html(render_pr_detail(repo, pr, comp, default_ref, issue_count, pr_count, user, flash=flash))
                return

        self._send_404()

    def _handle_repo_post(self, repo: dict[str, Any], rest: list[str], user: dict[str, Any]) -> None:
        base = f"/{quote(repo['owner'])}/{quote(repo['name'])}"
        form = self._parse_form()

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

        if rest == ["pulls"]:
            title = form.get("title", "").strip()
            body = form.get("body", "").strip()
            head = form.get("head_branch", "").strip()
            base_br = form.get("base_branch", repo["default_branch"]).strip()
            if title and head and base_br:
                pr = self.db.create_pr(repo["id"], title, body, head, base_br, user["username"])
                self._redirect(f"{base}/pulls/{pr['number']}")
                return
            self._redirect(f"{base}/pulls")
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
            self._redirect(f"{base}/pulls/{pr['number']}?flash={quote(msg)}")
            return

        self._send_404()


def serve(host: str = "0.0.0.0", port: int = 3000, data_dir: str = "./data") -> None:
    httpd = AchillesHubServer((host, port), data_dir=data_dir)
    print(f"AchillesHub v{__version__} listening on http://{host}:{port}")
    print(f"Data directory: {os.path.abspath(data_dir)}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down AchillesHub…")
    finally:
        httpd.server_close()
