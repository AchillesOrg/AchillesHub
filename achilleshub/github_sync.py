"""Zero-dependency bidirectional GitHub sync engine and periodic scheduler for AchillesHub."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from . import __version__, git_ops as _default_git_ops
from .db import Database, utcnow_iso

GITHUB_API_BASE = "https://api.github.com"
TOKEN_FILE_PATH = os.path.join(os.path.expanduser("~"), ".config", "achilleshub", "github.token")


def resolve_github_token(db: Database | None = None) -> str:
    """Resolve GitHub token in priority order:
    1. ACHILLESHUB_GH_TOKEN env var
    2. ~/.config/achilleshub/github.token
    3. app_settings['github_token']
    """
    env_tok = os.environ.get("ACHILLESHUB_GH_TOKEN", "").strip()
    if env_tok:
        return env_tok
    if os.path.isfile(TOKEN_FILE_PATH):
        try:
            with open(TOKEN_FILE_PATH, "r", encoding="utf-8") as f:
                file_tok = f.read().strip()
            if file_tok:
                return file_tok
        except OSError:
            pass
    if db is not None:
        db_tok = db.get_setting("github_token", "").strip()
        if db_tok:
            return db_tok
    return ""


def token_source_label(db: Database | None = None) -> str:
    """Return a human-readable source label without exposing the secret."""
    if os.environ.get("ACHILLESHUB_GH_TOKEN", "").strip():
        return "environment (ACHILLESHUB_GH_TOKEN)"
    if os.path.isfile(TOKEN_FILE_PATH):
        try:
            with open(TOKEN_FILE_PATH, "r", encoding="utf-8") as f:
                if f.read().strip():
                    return "~/.config/achilleshub/github.token"
        except OSError:
            pass
    if db is not None and db.get_setting("github_token", "").strip():
        return "database (Settings)"
    return ""


def _resolve_data_dir(db: Database, git_ops_or_data_dir: Any) -> str:
    if isinstance(git_ops_or_data_dir, str):
        return os.path.abspath(git_ops_or_data_dir)
    return os.path.dirname(os.path.abspath(db.db_path))


def _git_auth_args(url: str, token: str) -> list[str]:
    """Return per-command `-c` extraheader args for GitHub HTTPS URLs without touching .git/config."""
    if not token:
        return []
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme == "https" and (parsed.hostname or "").lower() == "github.com":
        b64 = base64.b64encode(f"x-access-token:{token}".encode("utf-8")).decode("ascii")
        return ["-c", f"http.https://github.com/.extraheader=AUTHORIZATION: basic {b64}"]
    return []


def _sanitize_error(text: str, token: str = "") -> str:
    msg = (text or "").strip()
    if token:
        msg = msg.replace(token, "***")
        b64 = base64.b64encode(f"x-access-token:{token}".encode("utf-8")).decode("ascii")
        msg = msg.replace(b64, "***")
    msg = re.sub(r"AUTHORIZATION:\s*basic\s+\S+", "AUTHORIZATION: basic ***", msg, flags=re.IGNORECASE)
    return msg[:500]


def _run_git_sync(repo_path: str, args: list[str], url: str, token: str = "", timeout: int = 120) -> subprocess.CompletedProcess:
    cmd = ["git", "--git-dir", repo_path, *_git_auth_args(url, token), *args]
    env = os.environ.copy()
    env["GIT_TERMINAL_PROMPT"] = "0"
    return subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=timeout)


def github_api_get(path_or_url: str, token: str = "", timeout: int = 20) -> tuple[int, Any, dict[str, str]]:
    """Perform a GET request against the GitHub REST API using stdlib urllib."""
    url = path_or_url if path_or_url.startswith("http") else f"{GITHUB_API_BASE}{path_or_url}"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"AchillesHub/{__version__}",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            hdrs = {k.lower(): v for k, v in resp.headers.items()}
            return resp.status, json.loads(raw) if raw else {}, hdrs
    except urllib.error.HTTPError as exc:
        with exc:
            raw = exc.read().decode("utf-8", errors="replace")
            hdrs = {k.lower(): v for k, v in exc.headers.items()}
            try:
                body = json.loads(raw) if raw else {"message": str(exc.reason)}
            except json.JSONDecodeError:
                body = {"message": raw or str(exc.reason)}
            return exc.code, body, hdrs
    except Exception as exc:
        return 0, {"message": str(exc)}, {}


def github_whoami(token: str) -> dict[str, Any]:
    """Test a GitHub token against GET /user and return login metadata."""
    if not token:
        return {"ok": False, "error": "No GitHub token configured."}
    status, data, _ = github_api_get("/user", token=token, timeout=10)
    if status == 200 and isinstance(data, dict) and data.get("login"):
        return {
            "ok": True,
            "login": str(data["login"]),
            "name": str(data.get("name") or data["login"]),
            "avatar_url": str(data.get("avatar_url") or ""),
            "bio": str(data.get("bio") or ""),
        }
    err = data.get("message", f"HTTP {status}") if isinstance(data, dict) else f"HTTP {status}"
    return {"ok": False, "error": _sanitize_error(str(err), token)}


def _ensure_bare_repo(data_dir: str, owner: str, repo_name: str, default_branch: str = "main") -> str:
    rpath = _default_git_ops.repo_disk_path(data_dir, owner, repo_name)
    if not os.path.isdir(rpath):
        rpath = _default_git_ops.create_bare_repo(data_dir, owner, repo_name, default_branch=default_branch)
    return rpath


def _resolve_repo_token(db: Database, owner: str, token: str | None = None) -> str:
    """Resolve GitHub token for a repo: explicit token -> owner's stored github_token -> server token."""
    if token is not None:
        return token
    owner_user = db.get_user_by_username(owner)
    if owner_user:
        user_tok = (owner_user.get("github_token") or "").strip()
        if user_tok:
            return user_tok
    return resolve_github_token(db)


def sync_repo_pull(
    db: Database,
    git_ops: Any,
    owner: str,
    repo_name: str,
    token: str | None = None,
) -> dict[str, Any]:
    """Fetch all heads and tags from `github_url` into the local bare repo."""
    repo = db.get_repo(owner, repo_name)
    if not repo:
        return {"ok": False, "error": f"Repository {owner}/{repo_name} not found."}
    url = (repo.get("github_url") or "").strip()
    if not url:
        return {"ok": False, "error": f"Repository {owner}/{repo_name} has no GitHub URL configured."}

    data_dir = _resolve_data_dir(db, git_ops)
    rpath = _ensure_bare_repo(data_dir, repo["owner"], repo["name"], repo.get("default_branch") or "main")
    tok = _resolve_repo_token(db, repo["owner"], token)

    try:
        proc = _run_git_sync(
            rpath,
            ["fetch", "--prune", url, "+refs/heads/*:refs/heads/*", "+refs/tags/*:refs/tags/*"],
            url=url,
            token=tok,
        )
    except Exception as exc:
        err = _sanitize_error(str(exc), tok)
        db.update_repo_sync_status(repo["id"], "error", err)
        return {"ok": False, "owner": repo["owner"], "repo": repo["name"], "error": err}

    if proc.returncode != 0:
        err = _sanitize_error(proc.stderr or proc.stdout or f"git fetch exited {proc.returncode}", tok)
        db.update_repo_sync_status(repo["id"], "error", err)
        return {"ok": False, "owner": repo["owner"], "repo": repo["name"], "error": err}

    detected = _default_git_ops.get_default_branch(rpath)
    if detected and detected != repo["default_branch"]:
        db.update_repo_default_branch(repo["id"], detected)

    now = utcnow_iso()
    db.update_repo_sync_status(repo["id"], "ok", "", synced_at=now)
    return {"ok": True, "owner": repo["owner"], "repo": repo["name"], "action": "pull", "synced_at": now}


def sync_repo_push(
    db: Database,
    git_ops: Any,
    owner: str,
    repo_name: str,
    token: str | None = None,
) -> dict[str, Any]:
    """Push all local branches and tags back to `github_url`."""
    repo = db.get_repo(owner, repo_name)
    if not repo:
        return {"ok": False, "error": f"Repository {owner}/{repo_name} not found."}
    url = (repo.get("github_url") or "").strip()
    if not url:
        return {"ok": False, "error": f"Repository {owner}/{repo_name} has no GitHub URL configured."}

    data_dir = _resolve_data_dir(db, git_ops)
    rpath = _default_git_ops.repo_disk_path(data_dir, repo["owner"], repo["name"])
    if _default_git_ops.is_empty_repo(rpath):
        now = utcnow_iso()
        db.update_repo_sync_status(repo["id"], "ok", "", synced_at=now)
        return {"ok": True, "owner": repo["owner"], "repo": repo["name"], "action": "push", "synced_at": now}

    tok = _resolve_repo_token(db, repo["owner"], token)
    try:
        p_all = _run_git_sync(rpath, ["push", url, "--all"], url=url, token=tok)
        if p_all.returncode != 0:
            err = _sanitize_error(p_all.stderr or p_all.stdout or f"git push --all exited {p_all.returncode}", tok)
            db.update_repo_sync_status(repo["id"], "error", err)
            return {"ok": False, "owner": repo["owner"], "repo": repo["name"], "error": err}

        tags = _default_git_ops.list_tags(rpath)
        if tags:
            p_tags = _run_git_sync(rpath, ["push", url, "--tags"], url=url, token=tok)
            if p_tags.returncode != 0:
                err = _sanitize_error(p_tags.stderr or p_tags.stdout or f"git push --tags exited {p_tags.returncode}", tok)
                db.update_repo_sync_status(repo["id"], "error", err)
                return {"ok": False, "owner": repo["owner"], "repo": repo["name"], "error": err}
    except Exception as exc:
        err = _sanitize_error(str(exc), tok)
        db.update_repo_sync_status(repo["id"], "error", err)
        return {"ok": False, "owner": repo["owner"], "repo": repo["name"], "error": err}

    now = utcnow_iso()
    db.update_repo_sync_status(repo["id"], "ok", "", synced_at=now)
    return {"ok": True, "owner": repo["owner"], "repo": repo["name"], "action": "push", "synced_at": now}


def sync_repo_bidirectional(
    db: Database,
    git_ops: Any,
    owner: str,
    repo_name: str,
    token: str | None = None,
) -> dict[str, Any]:
    """Pull fast-forwardable upstream changes without clobbering local commits, then push local refs back."""
    repo = db.get_repo(owner, repo_name)
    if not repo:
        return {"ok": False, "error": f"Repository {owner}/{repo_name} not found."}
    url = (repo.get("github_url") or "").strip()
    if not url:
        return {"ok": False, "error": f"Repository {owner}/{repo_name} has no GitHub URL configured."}

    data_dir = _resolve_data_dir(db, git_ops)
    rpath = _ensure_bare_repo(data_dir, repo["owner"], repo["name"], repo.get("default_branch") or "main")
    tok = _resolve_repo_token(db, repo["owner"], token)

    # 1. Fetch upstream branches into isolated tracking namespace refs/remotes/gh-sync/*
    try:
        fetch_proc = _run_git_sync(
            rpath,
            ["fetch", "--prune", url, "+refs/heads/*:refs/remotes/gh-sync/*", "+refs/tags/*:refs/tags/*"],
            url=url,
            token=tok,
        )
    except Exception as exc:
        err = _sanitize_error(str(exc), tok)
        db.update_repo_sync_status(repo["id"], "error", err)
        return {"ok": False, "owner": repo["owner"], "repo": repo["name"], "error": err}

    if fetch_proc.returncode != 0:
        err = _sanitize_error(fetch_proc.stderr or fetch_proc.stdout or f"git fetch exited {fetch_proc.returncode}", tok)
        db.update_repo_sync_status(repo["id"], "error", err)
        return {"ok": False, "owner": repo["owner"], "repo": repo["name"], "error": err}

    # 2. Fast-forward local refs where upstream is ahead or branch is new locally
    diverged: list[str] = []
    list_proc = _default_git_ops._run_git(
        rpath,
        ["for-each-ref", "--format=%(refname:strip=3) %(objectname)", "refs/remotes/gh-sync/"],
    )
    remote_refs: list[tuple[str, str]] = []
    if list_proc.returncode == 0:
        for line in list_proc.stdout.decode("utf-8", errors="replace").splitlines():
            parts = line.strip().split(" ", 1)
            if len(parts) == 2 and parts[0] and parts[1]:
                remote_refs.append((parts[0], parts[1]))

    for branch, remote_sha in remote_refs:
        local_ref = f"refs/heads/{branch}"
        local_proc = _default_git_ops._run_git(rpath, ["rev-parse", "--verify", local_ref])
        if local_proc.returncode != 0:
            # New branch on upstream: create locally
            _default_git_ops._run_git(rpath, ["update-ref", local_ref, remote_sha])
        else:
            local_sha = local_proc.stdout.decode("utf-8", errors="replace").strip()
            if local_sha == remote_sha:
                continue
            # Check if local is ancestor of remote -> fast-forward local
            ff = _default_git_ops._run_git(rpath, ["merge-base", "--is-ancestor", local_sha, remote_sha])
            if ff.returncode == 0:
                _default_git_ops._run_git(rpath, ["update-ref", local_ref, remote_sha, local_sha])
            else:
                # Check if remote is ancestor of local -> local ahead, will be pushed
                ahead = _default_git_ops._run_git(rpath, ["merge-base", "--is-ancestor", remote_sha, local_sha])
                if ahead.returncode != 0:
                    diverged.append(branch)

    # Cleanup temporary tracking refs
    for branch, _ in remote_refs:
        _default_git_ops._run_git(rpath, ["update-ref", "-d", f"refs/remotes/gh-sync/{branch}"])

    detected = _default_git_ops.get_default_branch(rpath)
    if detected and detected != repo["default_branch"]:
        db.update_repo_default_branch(repo["id"], detected)

    if diverged:
        err = f"Diverged branch(es) require manual merge: {', '.join(diverged)}"
        db.update_repo_sync_status(repo["id"], "error", err)
        return {"ok": False, "owner": repo["owner"], "repo": repo["name"], "error": err}

    # 3. Push local refs back to upstream
    push_res = sync_repo_push(db, data_dir, repo["owner"], repo["name"], token=tok)
    if not push_res.get("ok"):
        return push_res
    push_res["action"] = "bidirectional"
    return push_res


def _parse_next_link(link_header: str) -> str:
    if not link_header:
        return ""
    for part in link_header.split(","):
        m = re.search(r'<([^>]+)>\s*;\s*rel="next"', part)
        if m:
            return m.group(1)
    return ""


def sync_github_org(
    db: Database,
    git_ops: Any,
    org_name: str,
    sync_mode: str = "bidirectional",
    token: str | None = None,
) -> dict[str, Any]:
    """Fetch all repositories for a GitHub organization and sync them into AchillesHub."""
    org = db.get_org(org_name)
    if not org:
        return {"ok": False, "error": f"Organization '{org_name}' not found."}

    gh_org = (org.get("github_org") or org["name"]).strip()
    if sync_mode not in ("off", "pull", "bidirectional"):
        sync_mode = "bidirectional"

    data_dir = _resolve_data_dir(db, git_ops)
    tok = resolve_github_token(db) if token is None else token
    renamed_from = ""

    # Detect GitHub organization renames via /orgs/{gh_org}, numeric /organizations/{id}, or repo redirect probe
    meta_status, meta_data, _ = github_api_get(f"{GITHUB_API_BASE}/orgs/{urllib.parse.quote(gh_org)}", token=tok)
    if meta_status == 404 and int(org.get("github_org_id") or 0) > 0:
        meta_status, meta_data, _ = github_api_get(
            f"{GITHUB_API_BASE}/organizations/{int(org['github_org_id'])}",
            token=tok,
        )
    if meta_status == 404:
        # Fallback for orgs renamed before github_org_id was recorded: probe existing repos (GitHub redirects /repos/{old}/{repo})
        for existing_repo in db.list_repos(owner=org["name"], include_private=True)[:5]:
            rname = existing_repo.get("name") or ""
            if not rname:
                continue
            rst, rdata, _ = github_api_get(
                f"{GITHUB_API_BASE}/repos/{urllib.parse.quote(gh_org)}/{urllib.parse.quote(rname)}",
                token=tok,
            )
            if rst == 200 and isinstance(rdata, dict) and isinstance(rdata.get("owner"), dict):
                discovered = str(rdata["owner"].get("login") or "").strip()
                if discovered and discovered.lower() != gh_org.lower():
                    meta_status, meta_data, _ = github_api_get(
                        f"{GITHUB_API_BASE}/orgs/{urllib.parse.quote(discovered)}",
                        token=tok,
                    )
                    break
    if meta_status == 200 and isinstance(meta_data, dict):
        gh_id = int(meta_data.get("id") or 0)
        if gh_id:
            db.set_org_github_id(org["name"], gh_id)
        canonical_login = str(meta_data.get("login") or "").strip()
        if canonical_login and canonical_login.lower() != gh_org.lower():
            old_local_name = org["name"]
            if old_local_name.lower() == gh_org.lower():
                try:
                    from .git_ops import rename_owner_repos_dir
                    rename_owner_repos_dir(data_dir, old_local_name, canonical_login)
                    org = db.rename_org(old_local_name, canonical_login, new_github_org=canonical_login)
                    renamed_from = old_local_name
                except Exception:
                    db.update_org(old_local_name, github_org=canonical_login)
                    org = db.get_org(old_local_name) or org
            else:
                db.update_org(old_local_name, github_org=canonical_login)
                org = db.get_org(old_local_name) or org
            gh_org = canonical_login
        # Keep org profile metadata in sync with GitHub
        gh_disp = str(meta_data.get("name") or "").strip()
        gh_desc = str(meta_data.get("description") or "").strip()
        gh_blog = str(meta_data.get("blog") or "").strip()
        if gh_disp or gh_desc or gh_blog:
            db.update_org(
                org["name"],
                display_name=gh_disp or None,
                description=gh_desc or None,
                website=gh_blog or None,
            )
            org = db.get_org(org["name"]) or org

    all_items: list[dict[str, Any]] = []
    next_url = f"{GITHUB_API_BASE}/orgs/{urllib.parse.quote(gh_org)}/repos?per_page=100&type=all"
    while next_url:
        status, data, hdrs = github_api_get(next_url, token=tok)
        if status != 200 or not isinstance(data, list):
            err_msg = data.get("message", f"HTTP {status}") if isinstance(data, dict) else f"HTTP {status}"
            return {
                "ok": False,
                "org": org["name"],
                "github_org": gh_org,
                "error": _sanitize_error(f"GitHub API error for {gh_org}: {err_msg}", tok),
            }
        all_items.extend(data)
        next_url = _parse_next_link(hdrs.get("link", ""))

    created = 0
    updated = 0
    errors: list[str] = []

    for item in all_items:
        repo_name = (item.get("name") or "").strip()
        if not repo_name:
            continue
        desc = (item.get("description") or "").strip()
        is_private = bool(item.get("private", False))
        is_archived = bool(item.get("archived", False))
        clone_url = (item.get("clone_url") or "").strip()
        default_branch = (item.get("default_branch") or "main").strip() or "main"
        effective_mode = "pull" if is_archived else sync_mode

        existing = db.get_repo(org["name"], repo_name)
        if existing:
            db.update_repo(
                existing["id"],
                description=desc,
                is_private=is_private,
                github_url=clone_url,
                sync_mode=effective_mode,
            )
            updated += 1
        else:
            try:
                _ensure_bare_repo(data_dir, org["name"], repo_name, default_branch=default_branch)
                db.create_repo(
                    org["name"],
                    repo_name,
                    description=desc,
                    is_private=is_private,
                    default_branch=default_branch,
                    github_url=clone_url,
                    sync_mode=effective_mode,
                )
                created += 1
            except Exception as exc:
                errors.append(f"{repo_name}: {_sanitize_error(str(exc), tok)}")
                continue

        if clone_url:
            if effective_mode == "bidirectional" and existing:
                res = sync_repo_bidirectional(db, data_dir, org["name"], repo_name, token=tok)
            else:
                res = sync_repo_pull(db, data_dir, org["name"], repo_name, token=tok)
            if not res.get("ok"):
                errors.append(f"{repo_name}: {res.get('error', 'sync failed')}")

    now = utcnow_iso()
    db.update_org(org["name"], last_synced_at=now, sync_mode=sync_mode)
    return {
        "ok": len(errors) == 0,
        "org": org["name"],
        "github_org": gh_org,
        "renamed_from": renamed_from,
        "total": len(all_items),
        "created": created,
        "updated": updated,
        "synced_at": now,
        "errors": errors,
    }


def sync_github_user(
    db: Database,
    git_ops: Any,
    username: str,
    github_username: str | None = None,
    sync_mode: str = "bidirectional",
    token: str | None = None,
) -> dict[str, Any]:
    """Fetch all personal repositories for a GitHub user and sync them into AchillesHub."""
    user = db.get_user_by_username(username)
    if not user:
        return {"ok": False, "error": f"User '{username}' not found."}

    gh_user = (github_username or user.get("github_login") or user["username"]).strip()
    if sync_mode not in ("off", "pull", "bidirectional"):
        sync_mode = "bidirectional"

    data_dir = _resolve_data_dir(db, git_ops)
    if token is not None:
        tok = token
    else:
        user_tok = (user.get("github_token") or "").strip()
        tok = user_tok if user_tok else resolve_github_token(db)

    use_authenticated_user_endpoint = False
    if tok:
        who = github_whoami(tok)
        if who.get("ok") and (who.get("login") or "").lower() == gh_user.lower():
            use_authenticated_user_endpoint = True

    if use_authenticated_user_endpoint:
        next_url = f"{GITHUB_API_BASE}/user/repos?affiliation=owner&per_page=100"
    else:
        next_url = f"{GITHUB_API_BASE}/users/{urllib.parse.quote(gh_user)}/repos?type=owner&per_page=100"

    all_items: list[dict[str, Any]] = []
    while next_url:
        status, data, hdrs = github_api_get(next_url, token=tok)
        if status != 200 or not isinstance(data, list):
            err_msg = data.get("message", f"HTTP {status}") if isinstance(data, dict) else f"HTTP {status}"
            return {
                "ok": False,
                "username": user["username"],
                "github_user": gh_user,
                "error": _sanitize_error(f"GitHub API error for {gh_user}: {err_msg}", tok),
            }
        all_items.extend(data)
        next_url = _parse_next_link(hdrs.get("link", ""))

    created = 0
    updated = 0
    errors: list[str] = []

    for item in all_items:
        repo_name = (item.get("name") or "").strip()
        if not repo_name:
            continue
        desc = (item.get("description") or "").strip()
        is_private = bool(item.get("private", False))
        is_archived = bool(item.get("archived", False))
        clone_url = (item.get("clone_url") or "").strip()
        default_branch = (item.get("default_branch") or "main").strip() or "main"
        effective_mode = "pull" if is_archived else sync_mode

        try:
            existing = db.get_repo(user["username"], repo_name)
            if existing:
                db.update_repo(
                    existing["id"],
                    description=desc,
                    is_private=is_private,
                    default_branch=default_branch,
                    github_url=clone_url,
                    sync_mode=effective_mode,
                )
                updated += 1
            else:
                _ensure_bare_repo(data_dir, user["username"], repo_name, default_branch=default_branch)
                db.create_repo(
                    user["username"],
                    repo_name,
                    description=desc,
                    is_private=is_private,
                    default_branch=default_branch,
                    github_url=clone_url,
                    sync_mode=effective_mode,
                )
                created += 1

            if clone_url:
                if effective_mode == "bidirectional" and existing:
                    res = sync_repo_bidirectional(db, data_dir, user["username"], repo_name, token=tok)
                else:
                    res = sync_repo_pull(db, data_dir, user["username"], repo_name, token=tok)
                if not res.get("ok"):
                    errors.append(f"{repo_name}: {res.get('error', 'sync failed')}")
        except Exception as exc:
            errors.append(f"{repo_name}: {_sanitize_error(str(exc), tok)}")
            continue

    now = utcnow_iso()
    return {
        "ok": len(errors) == 0,
        "username": user["username"],
        "github_user": gh_user,
        "total": len(all_items),
        "created": created,
        "updated": updated,
        "synced_at": now,
        "errors": errors,
    }


def sync_all_repos(db: Database, git_ops: Any, token: str | None = None) -> dict[str, Any]:
    """Pull/sync all repositories with sync_mode in ('pull', 'bidirectional') and a github_url."""
    data_dir = _resolve_data_dir(db, git_ops)
    repos = db.list_synced_repos()
    results: list[dict[str, Any]] = []
    errors: list[str] = []
    for r in repos:
        if r.get("sync_mode") == "bidirectional":
            res = sync_repo_bidirectional(db, data_dir, r["owner"], r["name"], token=token)
        else:
            res = sync_repo_pull(db, data_dir, r["owner"], r["name"], token=token)
        results.append(res)
        if not res.get("ok"):
            errors.append(f"{r['owner']}/{r['name']}: {res.get('error', 'failed')}")
    return {"ok": len(errors) == 0, "count": len(repos), "results": results, "errors": errors}


def verify_github_webhook_signature(payload_bytes: bytes, signature_header: str, secret: str) -> bool:
    """Verify GitHub X-Hub-Signature-256 HMAC-SHA256 header."""
    if not secret:
        return True
    sig = (signature_header or "").strip()
    if not sig.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(secret.encode("utf-8"), payload_bytes, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, sig)


class SyncScheduler:
    """Background daemon thread that periodically pulls updates for synced repositories."""

    def __init__(self, db: Database, data_dir: str) -> None:
        self.db = db
        self.data_dir = os.path.abspath(data_dir)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="achilleshub-sync-scheduler", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)

    def _interval_seconds(self) -> int:
        raw = self.db.get_setting("sync_interval_minutes", "5").strip()
        try:
            mins = int(raw)
        except ValueError:
            mins = 5
        return max(0, mins) * 60

    def _run(self) -> None:
        while not self._stop.is_set():
            wait_s = self._interval_seconds()
            if wait_s <= 0:
                # Re-check every 30s in case setting is re-enabled
                if self._stop.wait(30):
                    break
                continue
            if self._stop.wait(wait_s):
                break
            try:
                repos = self.db.list_synced_repos()
                for r in repos:
                    if self._stop.is_set():
                        break
                    sync_repo_pull(self.db, self.data_dir, r["owner"], r["name"])
            except Exception:
                pass


_CONTRIB_CACHE: dict[str, tuple[float, dict[str, int]]] = {}
_CONTRIB_CACHE_TTL = 600.0  # 10 minutes


def fetch_github_contributions(github_login: str, token: str = "") -> dict[str, int] | None:
    """Fetch exact daily contribution counts from GitHub's GraphQL API (10-min cache)."""
    login = (github_login or "").strip()
    tok = (token or "").strip()
    if not login or not tok:
        return None
    cache_key = login.lower()
    now = time.time()
    cached = _CONTRIB_CACHE.get(cache_key)
    if cached and (now - cached[0]) < _CONTRIB_CACHE_TTL:
        return dict(cached[1])

    query = (
        "query($login:String!){"
        "user(login:$login){"
        "contributionsCollection{"
        "contributionCalendar{"
        "weeks{contributionDays{date contributionCount}}"
        "}}}}"
    )
    payload = json.dumps({"query": query, "variables": {"login": login}}).encode("utf-8")
    req = urllib.request.Request(
        f"{GITHUB_API_BASE}/graphql",
        data=payload,
        method="POST",
        headers={
            "Authorization": f"Bearer {tok}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "AchillesHub/0.1",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
    except Exception:
        return None

    weeks = (
        (data.get("data") or {})
        .get("user", {})
        .get("contributionsCollection", {})
        .get("contributionCalendar", {})
        .get("weeks")
    )
    if not isinstance(weeks, list):
        return None

    result: dict[str, int] = {}
    for w in weeks:
        for day in (w.get("contributionDays") or []):
            d = str(day.get("date") or "")
            cnt = int(day.get("contributionCount") or 0)
            if d and cnt > 0:
                result[d] = cnt
    _CONTRIB_CACHE[cache_key] = (now, result)
    return dict(result)
