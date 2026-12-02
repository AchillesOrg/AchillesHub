"""ah — GitHub-CLI-style terminal client for AchillesHub (zero external dependencies)."""

from __future__ import annotations

import argparse
import curses
import getpass
import gzip
import json
import locale
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from typing import Any

from . import __version__

DEFAULT_HOST = "https://hub.mandrusia.tech"


def config_path() -> str:
    override = os.environ.get("ACHILLESHUB_CONFIG")
    if override:
        return os.path.expanduser(override)
    return os.path.join(os.path.expanduser("~"), ".config", "achilleshub", "cli.json")


def load_config() -> dict[str, str]:
    path = config_path()
    data: dict[str, str] = {}
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            if isinstance(raw, dict):
                data = {k: str(v) for k, v in raw.items() if v is not None}
        except Exception:
            data = {}
    return data


def save_config(cfg: dict[str, str]) -> str:
    path = config_path()
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, mode=0o700, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
        f.write("\n")
    os.chmod(path, 0o600)
    return path


def resolve_host(cli_host: str | None, cfg: dict[str, str]) -> str:
    host = cli_host or os.environ.get("ACHILLESHUB_HOST") or cfg.get("host") or DEFAULT_HOST
    return host.rstrip("/")


def resolve_token(cfg: dict[str, str]) -> str:
    return (os.environ.get("ACHILLESHUB_TOKEN") or cfg.get("token") or "").strip()


def _api_request(
    host: str,
    path: str,
    method: str = "GET",
    payload: dict[str, Any] | None = None,
    token: str = "",
) -> tuple[int, Any]:
    url = f"{host.rstrip('/')}{path}"
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {
        "Accept": "application/json",
        "Accept-Encoding": "gzip",
        "User-Agent": f"ah/{__version__}",
    }
    if data is not None:
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    parsed = urllib.parse.urlparse(url)
    is_local = parsed.hostname in ("127.0.0.1", "localhost", "::1")
    opener = (
        urllib.request.build_opener(urllib.request.ProxyHandler({}))
        if is_local
        else urllib.request.build_opener()
    )

    def _decode_resp(resp_obj: Any) -> str:
        raw_bytes = resp_obj.read()
        if (resp_obj.headers.get("Content-Encoding") or "").lower() == "gzip":
            try:
                raw_bytes = gzip.decompress(raw_bytes)
            except OSError:
                pass
        return raw_bytes.decode("utf-8", errors="replace")

    try:
        with opener.open(req, timeout=20) as resp:
            raw = _decode_resp(resp)
            try:
                return resp.status, json.loads(raw) if raw else {}
            except json.JSONDecodeError:
                return resp.status, {"raw": raw}
    except urllib.error.HTTPError as exc:
        with exc:
            raw = _decode_resp(exc)
            try:
                return exc.code, json.loads(raw) if raw else {"error": exc.reason}
            except json.JSONDecodeError:
                return exc.code, {"error": raw or str(exc.reason)}
    except urllib.error.URLError as exc:
        return 0, {"error": f"Could not reach {host}: {exc.reason}"}


def _split_repo_slug(slug: str, default_owner: str = "") -> tuple[str, str]:
    clean = slug.strip().strip("/")
    if clean.endswith(".git"):
        clean = clean[:-4]
    if "/" in clean:
        owner, name = clean.split("/", 1)
        if not owner or not name:
            raise ValueError(f"Invalid repository '{slug}'. Expected <owner>/<repo>.")
        return owner, name
    if default_owner:
        return default_owner, clean
    raise ValueError(f"Repository '{slug}' must be in <owner>/<repo> format.")


def _fmt_bytes(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.1f} KB"
    return f"{n / (1024 * 1024):.1f} MB"


def _hex_to_ansi(hex_color: str) -> str:
    h = hex_color.lstrip("#")
    if len(h) != 6:
        return ""
    try:
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        return f"\033[38;2;{r};{g};{b}m"
    except ValueError:
        return ""


def _render_lang_bar(langs: list[dict[str, Any]], width: int = 44, use_color: bool = False) -> str:
    if not langs:
        return "No recognized source files."
    bar_parts: list[str] = []
    remaining = width
    for idx, lang in enumerate(langs):
        pct = float(lang.get("percent", 0.0))
        if idx == len(langs) - 1:
            seg_w = max(1, remaining) if remaining > 0 else 0
        else:
            seg_w = max(1, round((pct / 100.0) * width)) if pct > 0 and remaining > 0 else 0
            seg_w = min(seg_w, remaining)
        remaining -= seg_w
        if seg_w <= 0:
            continue
        block = "█" * seg_w
        if use_color:
            ansi = _hex_to_ansi(str(lang.get("color", "")))
            bar_parts.append(f"{ansi}{block}\033[0m" if ansi else block)
        else:
            bar_parts.append(block)

    lines = ["".join(bar_parts), ""]
    name_w = max(len(str(l.get("name", ""))) for l in langs)
    for lang in langs:
        name = str(lang.get("name", ""))
        pct = float(lang.get("percent", 0.0))
        b = int(lang.get("bytes", 0))
        dot = "●"
        if use_color:
            ansi = _hex_to_ansi(str(lang.get("color", "")))
            dot = f"{ansi}●\033[0m" if ansi else "●"
        lines.append(f"  {dot} {name:<{name_w}}  {pct:5.1f}%  ({_fmt_bytes(b)})")
    return "\n".join(lines)


# ---- Subcommand handlers ----


def cmd_auth_login(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = args.host
    if not host:
        default_h = resolve_host(None, cfg)
        entered = input(f"Host [{default_h}]: ").strip()
        host = entered or default_h
    host = host.rstrip("/")

    username = args.username or ""
    token = (args.token or "").strip()
    password = args.password

    if not token:
        if not username:
            default_u = cfg.get("username", "")
            prompt = f"Username [{default_u}]: " if default_u else "Username: "
            entered = input(prompt).strip()
            username = entered or default_u

        if password is None:
            password = getpass.getpass("Password (leave blank to paste an existing PAT): ")

        if password:
            if not username:
                print("Error: username is required for password login.", file=sys.stderr)
                return 1
            status, data = _api_request(
                host,
                "/api/auth/token",
                method="POST",
                payload={"username": username, "password": password, "label": "ah-cli"},
            )
            if status not in (200, 201) or not isinstance(data, dict) or not data.get("token"):
                err = data.get("error", f"HTTP {status}") if isinstance(data, dict) else f"HTTP {status}"
                print(f"Error: login failed ({err}).", file=sys.stderr)
                return 1
            token = str(data["token"]).strip()
            username = str(data.get("username") or username).strip()
        else:
            token = getpass.getpass("Personal Access Token: ").strip()

    if not token:
        print("Error: token cannot be empty.", file=sys.stderr)
        return 1

    if not username:
        st, me = _api_request(host, "/api/me", token=token)
        if st == 200 and isinstance(me, dict) and isinstance(me.get("user"), dict):
            username = str(me["user"].get("username") or "")

    new_cfg = {"host": host, "username": username, "token": token}
    path = save_config(new_cfg)
    print(f"Saved credentials for {username or '(token)'} @ {host} to {path} (mode 600).")
    return 0


def cmd_auth_token(args: argparse.Namespace) -> int:
    cfg = load_config()
    token = resolve_token(cfg)
    if not token:
        print("Error: no token configured. Run `ah auth login` first.", file=sys.stderr)
        return 1
    print(token)
    return 0


def cmd_auth_logout(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(getattr(args, "host", None), cfg)
    if not cfg.get("token"):
        print("Already logged out (no stored token).")
        return 0
    cfg.pop("token", None)
    save_config(cfg)
    print(f"Logged out from {host} (removed stored token).")
    return 0


def cmd_auth_setup_git(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    key = f"credential.{host}.helper"
    helper_val = "!ah auth git-credential"
    try:
        proc = subprocess.run(
            ["git", "config", "--global", key, helper_val],
            capture_output=True,
            text=True,
        )
        if proc.returncode == 0:
            print(f"Configured Git credential helper for {host}:")
            print(f"  git config --global {key} '{helper_val}'")
            return 0
        err = (proc.stderr or proc.stdout or "").strip()
        print(f"Warning: could not update global git config ({err}).", file=sys.stderr)
    except FileNotFoundError:
        print("Warning: `git` was not found in PATH.", file=sys.stderr)
    print("Run this command manually to configure Git:")
    print(f"  git config --global {key} '{helper_val}'")
    return 1


def cmd_auth_git_credential(args: argparse.Namespace) -> int:
    if args.operation != "get":
        return 0
    cfg = load_config()
    token = resolve_token(cfg)
    if not token:
        return 1
    req_lines: dict[str, str] = {}
    for line in sys.stdin:
        line = line.strip()
        if not line:
            break
        if "=" in line:
            k, v = line.split("=", 1)
            req_lines[k.strip()] = v.strip()
    cfg_host = resolve_host(None, cfg)
    cfg_parsed = urllib.parse.urlparse(cfg_host)
    req_host = req_lines.get("host", "")
    if req_host and cfg_parsed.netloc and req_host.lower() != cfg_parsed.netloc.lower():
        return 0
    username = cfg.get("username") or "x-access-token"
    print(f"username={username}")
    print(f"password={token}")
    return 0


def cmd_auth_status(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    username = cfg.get("username", "")

    print(f"Host:     {host}")
    print(f"Config:   {config_path()}")
    if not token:
        print("Status:   Not logged in (no token configured)")
        return 1

    masked = f"{token[:8]}..." if len(token) > 8 else "***"
    print(f"Token:    {masked}")
    if username:
        print(f"Username: {username}")

    status, data = _api_request(host, "/api/me", token=token)
    if status == 200 and isinstance(data, dict) and data.get("user"):
        u = data["user"]
        print(f"Status:   Authenticated as {u['username']}")
        return 0
    if status == 401:
        print("Status:   Token rejected (401 Unauthorized)", file=sys.stderr)
        return 1
    if status == 0:
        print(f"Status:   Configured locally ({data.get('error', 'server unreachable')})")
        return 0
    print(f"Status:   HTTP {status} ({data.get('error', 'unknown error')})", file=sys.stderr)
    return 1


def cmd_repo_list(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    path = "/api/repos"
    owner_arg = (getattr(args, "owner", None) or "").strip()
    if owner_arg:
        path = f"/api/repos?{urllib.parse.urlencode({'owner': owner_arg})}"
    status, data = _api_request(host, path, token=token)
    if status != 200:
        print(f"Error: {data.get('error', f'HTTP {status}')}", file=sys.stderr)
        return 1

    repos = data.get("repos") or []
    if not repos:
        print("No repositories found.")
        return 0

    slug_w = max(len(f"{r['owner']}/{r['name']}") for r in repos)
    for r in repos:
        slug = f"{r['owner']}/{r['name']}"
        vis = "private" if r.get("is_private") else "public"
        langs = r.get("languages") or []
        lang_str = f"{langs[0]['name']} {langs[0]['percent']}%" if langs else "-"
        desc = (r.get("description") or "").strip()
        if len(desc) > 56:
            desc = desc[:53] + "..."
        print(f"{slug:<{slug_w}}  {vis:<7}  {lang_str:<18}  {desc}")
    return 0


def cmd_repo_view(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    try:
        owner, name = _split_repo_slug(args.repo, cfg.get("username", ""))
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    path = f"/api/repos/{urllib.parse.quote(owner)}/{urllib.parse.quote(name)}"
    status, data = _api_request(host, path, token=token)
    if status != 200:
        print(f"Error: {data.get('error', f'HTTP {status}')}", file=sys.stderr)
        return 1

    vis = "private" if data.get("is_private") else "public"
    print(f"{data.get('owner', owner)}/{data.get('name', name)}  [{vis}]")
    desc = (data.get("description") or "").strip()
    if desc:
        print(desc)
    print(f"Stars:    {data.get('star_count', 0)}   Forks: {data.get('fork_count', 0)}")
    print(f"Default:  {data.get('default_branch', 'main')}")
    branches = data.get("branches") or []
    tags = data.get("tags") or []
    print(f"Branches: {', '.join(branches) if branches else '-'}")
    if tags:
        print(f"Tags:     {', '.join(tags[:10])}{' ...' if len(tags) > 10 else ''}")
    lc = data.get("latest_commit")
    if isinstance(lc, dict) and lc.get("short_sha"):
        print(f"Latest:   {lc.get('short_sha')} {lc.get('subject', '')} ({lc.get('author', '')})")
    print(f"Clone:    {data.get('clone_url') or f'{host}/{owner}/{name}.git'}")
    langs = data.get("languages") or []
    if langs:
        print("")
        print(_render_lang_bar(langs, use_color=sys.stdout.isatty()))
    return 0


def _clone_repo_url(host: str, owner: str, name: str, token: str = "", dest: str | None = None) -> int:
    clone_url = f"{host}/{urllib.parse.quote(owner)}/{urllib.parse.quote(name)}.git"
    cmd = ["git"]
    if token:
        # Inject Authorization header via -c http.extraheader without writing token to .git/config or stdout
        cmd.extend(["-c", f"http.extraheader=Authorization: Bearer {token}"])
    cmd.extend(["clone", clone_url])
    if dest:
        cmd.append(dest)

    env = os.environ.copy()
    parsed = urllib.parse.urlparse(host)
    if parsed.hostname in ("127.0.0.1", "localhost", "::1"):
        for k in ("http_proxy", "HTTP_PROXY", "https_proxy", "HTTPS_PROXY", "all_proxy", "ALL_PROXY"):
            env.pop(k, None)
        env["NO_PROXY"] = "127.0.0.1,localhost"
        env["no_proxy"] = "127.0.0.1,localhost"

    proc = subprocess.run(cmd, env=env)
    return proc.returncode


def cmd_repo_clone(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    try:
        owner, name = _split_repo_slug(args.repo, cfg.get("username", ""))
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return _clone_repo_url(host, owner, name, token=token, dest=args.dest)


def cmd_repo_create(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    if not token:
        print("Error: authentication required. Run `ah auth login` or set ACHILLESHUB_TOKEN.", file=sys.stderr)
        return 1
    try:
        owner, name = _split_repo_slug(args.repo, cfg.get("username", ""))
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    status, data = _api_request(
        host,
        "/api/repos",
        method="POST",
        payload={
            "owner": owner,
            "name": name,
            "description": args.desc or "",
            "is_private": bool(args.private),
        },
        token=token,
    )
    if status not in (200, 201):
        print(f"Error: {data.get('error', f'HTTP {status}')}", file=sys.stderr)
        return 1

    repo = data.get("repo") or {}
    created_owner = repo.get("owner", owner)
    created_name = repo.get("name", name)
    clone_url = data.get("clone_url") or f"{host}/{created_owner}/{created_name}.git"
    print(f"Created {created_owner}/{created_name}")
    print(f"Clone URL: {clone_url}")
    if getattr(args, "clone", False):
        return _clone_repo_url(host, created_owner, created_name, token=token)
    return 0


def cmd_repo_fork(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    if not token:
        print("Error: authentication required. Run `ah auth login` or set ACHILLESHUB_TOKEN.", file=sys.stderr)
        return 1
    try:
        owner, name = _split_repo_slug(args.repo, cfg.get("username", ""))
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    path = f"/api/repos/{urllib.parse.quote(owner)}/{urllib.parse.quote(name)}/fork"
    status, data = _api_request(host, path, method="POST", payload={}, token=token)
    if status not in (200, 201):
        print(f"Error: {data.get('error', f'HTTP {status}')}", file=sys.stderr)
        return 1

    f_owner = data.get("owner", "")
    f_name = data.get("name", "")
    clone_url = data.get("clone_url") or f"{host}/{f_owner}/{f_name}.git"
    print(f"Forked {owner}/{name} -> {f_owner}/{f_name}")
    print(f"Clone URL: {clone_url}")
    if getattr(args, "clone", False):
        return _clone_repo_url(host, f_owner, f_name, token=token)
    return 0


def cmd_repo_star(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    if not token:
        print("Error: authentication required. Run `ah auth login` or set ACHILLESHUB_TOKEN.", file=sys.stderr)
        return 1
    try:
        owner, name = _split_repo_slug(args.repo, cfg.get("username", ""))
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    path = f"/api/repos/{urllib.parse.quote(owner)}/{urllib.parse.quote(name)}/star"
    status, data = _api_request(host, path, method="POST", payload={}, token=token)
    if status != 200:
        print(f"Error: {data.get('error', f'HTTP {status}')}", file=sys.stderr)
        return 1

    action = "Starred" if data.get("starred") else "Unstarred"
    print(f"{action} {owner}/{name} (stars: {data.get('star_count', 0)})")
    return 0


def cmd_repo_delete(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    if not token:
        print("Error: authentication required. Run `ah auth login` or set ACHILLESHUB_TOKEN.", file=sys.stderr)
        return 1
    try:
        owner, name = _split_repo_slug(args.repo, cfg.get("username", ""))
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    slug = f"{owner}/{name}"
    if not getattr(args, "yes", False):
        confirm = input(f"Type '{slug}' to confirm permanent deletion: ").strip()
        if confirm != slug:
            print("Aborted.", file=sys.stderr)
            return 1

    path = f"/api/repos/{urllib.parse.quote(owner)}/{urllib.parse.quote(name)}"
    status, data = _api_request(host, path, method="DELETE", token=token)
    if status != 200:
        print(f"Error: {data.get('error', f'HTTP {status}')}", file=sys.stderr)
        return 1

    print(f"Deleted {data.get('deleted', slug)}")
    return 0


def cmd_repo_import(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    status, data = _api_request(
        host,
        "/api/import",
        method="POST",
        payload={
            "url": args.git_url,
            "owner": args.owner,
            "name": args.name,
            "description": args.desc or "",
        },
        token=token,
    )
    if status not in (200, 201):
        print(f"Error: {data.get('error', f'HTTP {status}')}", file=sys.stderr)
        return 1

    repo = data.get("repo") or {}
    clone_url = data.get("clone_url") or f"{host}/{args.owner}/{args.name}.git"
    print(f"Imported {repo.get('owner', args.owner)}/{repo.get('name', args.name)}")
    print(f"Clone URL: {clone_url}")
    return 0


def cmd_repo_langs(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    try:
        owner, name = _split_repo_slug(args.repo, cfg.get("username", ""))
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    path = f"/api/repos/{urllib.parse.quote(owner)}/{urllib.parse.quote(name)}/languages"
    status, data = _api_request(host, path, token=token)
    if status != 200:
        print(f"Error: {data.get('error', f'HTTP {status}')}", file=sys.stderr)
        return 1

    langs = data.get("languages") or []
    print(f"{data.get('owner', owner)}/{data.get('repo', name)}")
    print(_render_lang_bar(langs, use_color=sys.stdout.isatty()))
    return 0


def cmd_issue_list(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    try:
        owner, name = _split_repo_slug(args.repo, cfg.get("username", ""))
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    state_q = urllib.parse.urlencode({"state": args.state})
    path = f"/api/repos/{urllib.parse.quote(owner)}/{urllib.parse.quote(name)}/issues?{state_q}"
    status, data = _api_request(host, path, token=token)
    if status != 200:
        print(f"Error: {data.get('error', f'HTTP {status}')}", file=sys.stderr)
        return 1

    issues = data.get("issues") or []
    if not issues:
        print("No issues found.")
        return 0

    for iss in issues:
        labels = f" [{iss['labels']}]" if iss.get("labels") else ""
        print(f"#{iss['number']}  [{iss['state']}]  {iss['title']}{labels}  (@{iss['author']})")
    return 0


def cmd_issue_create(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    if not token:
        print("Error: authentication required. Run `ah auth login` or set ACHILLESHUB_TOKEN.", file=sys.stderr)
        return 1
    try:
        owner, name = _split_repo_slug(args.repo, cfg.get("username", ""))
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    path = f"/api/repos/{urllib.parse.quote(owner)}/{urllib.parse.quote(name)}/issues"
    status, data = _api_request(
        host,
        path,
        method="POST",
        payload={"title": args.title, "body": args.body or "", "labels": args.labels or ""},
        token=token,
    )
    if status not in (200, 201):
        print(f"Error: {data.get('error', f'HTTP {status}')}", file=sys.stderr)
        return 1

    iss = data.get("issue") or {}
    num = iss.get("number")
    print(f"Created issue #{num}: {iss.get('title', args.title)}")
    print(f"{host}/{owner}/{name}/issues/{num}")
    return 0


def cmd_issue_view(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    try:
        owner, name = _split_repo_slug(args.repo, cfg.get("username", ""))
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    path = f"/api/repos/{urllib.parse.quote(owner)}/{urllib.parse.quote(name)}/issues/{int(args.number)}"
    status, data = _api_request(host, path, token=token)
    if status != 200:
        print(f"Error: {data.get('error', f'HTTP {status}')}", file=sys.stderr)
        return 1

    iss = data.get("issue") or {}
    comments = data.get("comments") or []
    print(f"#{iss.get('number')} {iss.get('title')}  [{iss.get('state')}]")
    meta = f"Author: @{iss.get('author', '')}  Created: {iss.get('created_at', '')}"
    if iss.get("labels"):
        meta += f"  Labels: {iss['labels']}"
    print(meta)
    if iss.get("body"):
        print("")
        print(iss["body"])
    if comments:
        print(f"\nComments ({len(comments)}):")
        for c in comments:
            print(f"  @{c.get('author', '')} ({c.get('created_at', '')}):")
            print(f"    {c.get('body', '')}")
    return 0


def cmd_issue_comment(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    if not token:
        print("Error: authentication required. Run `ah auth login` or set ACHILLESHUB_TOKEN.", file=sys.stderr)
        return 1
    try:
        owner, name = _split_repo_slug(args.repo, cfg.get("username", ""))
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    path = f"/api/repos/{urllib.parse.quote(owner)}/{urllib.parse.quote(name)}/issues/{int(args.number)}/comments"
    status, data = _api_request(host, path, method="POST", payload={"body": args.body}, token=token)
    if status not in (200, 201):
        print(f"Error: {data.get('error', f'HTTP {status}')}", file=sys.stderr)
        return 1

    print(f"Added comment to {owner}/{name}#{args.number}")
    return 0


def _cmd_issue_set_state(args: argparse.Namespace, new_state: str) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    if not token:
        print("Error: authentication required. Run `ah auth login` or set ACHILLESHUB_TOKEN.", file=sys.stderr)
        return 1
    try:
        owner, name = _split_repo_slug(args.repo, cfg.get("username", ""))
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    path = f"/api/repos/{urllib.parse.quote(owner)}/{urllib.parse.quote(name)}/issues/{int(args.number)}/state"
    status, data = _api_request(host, path, method="POST", payload={"state": new_state}, token=token)
    if status != 200:
        print(f"Error: {data.get('error', f'HTTP {status}')}", file=sys.stderr)
        return 1

    verb = "Closed" if new_state == "closed" else "Reopened"
    print(f"{verb} issue #{args.number} in {owner}/{name}")
    return 0


def cmd_issue_close(args: argparse.Namespace) -> int:
    return _cmd_issue_set_state(args, "closed")


def cmd_issue_reopen(args: argparse.Namespace) -> int:
    return _cmd_issue_set_state(args, "open")


def cmd_pr_list(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    try:
        owner, name = _split_repo_slug(args.repo, cfg.get("username", ""))
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    state_q = urllib.parse.urlencode({"state": args.state})
    path = f"/api/repos/{urllib.parse.quote(owner)}/{urllib.parse.quote(name)}/pulls?{state_q}"
    status, data = _api_request(host, path, token=token)
    if status != 200:
        print(f"Error: {data.get('error', f'HTTP {status}')}", file=sys.stderr)
        return 1

    pulls = data.get("pulls") or []
    if not pulls:
        print("No pull requests found.")
        return 0

    for pr in pulls:
        print(
            f"#{pr['number']}  [{pr['state']}]  {pr['title']}  "
            f"({pr['head_branch']} -> {pr['base_branch']})  (@{pr['author']})"
        )
    return 0


def cmd_pr_view(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    try:
        owner, name = _split_repo_slug(args.repo, cfg.get("username", ""))
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    path = f"/api/repos/{urllib.parse.quote(owner)}/{urllib.parse.quote(name)}/pulls/{int(args.number)}"
    status, data = _api_request(host, path, token=token)
    if status != 200:
        print(f"Error: {data.get('error', f'HTTP {status}')}", file=sys.stderr)
        return 1

    pr = data.get("pull") or {}
    comp = data.get("comparison") or {}
    print(f"#{pr.get('number')} {pr.get('title')}  [{pr.get('state')}]")
    print(f"Branches: {pr.get('head_branch')} -> {pr.get('base_branch')}  Author: @{pr.get('author', '')}")
    if pr.get("body"):
        print("")
        print(pr["body"])
    commits = comp.get("commits") or []
    if commits:
        print(f"\nCommits ({len(commits)}):")
        for c in commits[:15]:
            print(f"  {c.get('short_sha', '')}  {c.get('subject', '')} ({c.get('author', '')})")
    return 0


def cmd_pr_create(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    if not token:
        print("Error: authentication required. Run `ah auth login` or set ACHILLESHUB_TOKEN.", file=sys.stderr)
        return 1
    try:
        owner, name = _split_repo_slug(args.repo, cfg.get("username", ""))
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    path = f"/api/repos/{urllib.parse.quote(owner)}/{urllib.parse.quote(name)}/pulls"
    status, data = _api_request(
        host,
        path,
        method="POST",
        payload={
            "title": args.title,
            "head": args.head,
            "base": args.base or "main",
            "body": args.body or "",
        },
        token=token,
    )
    if status not in (200, 201):
        print(f"Error: {data.get('error', f'HTTP {status}')}", file=sys.stderr)
        return 1

    pr = data.get("pull") or {}
    num = pr.get("number")
    print(f"Created pull request #{num}: {pr.get('title', args.title)}")
    print(f"{host}/{owner}/{name}/pulls/{num}")
    return 0


def cmd_pr_merge(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    if not token:
        print("Error: authentication required. Run `ah auth login` or set ACHILLESHUB_TOKEN.", file=sys.stderr)
        return 1
    try:
        owner, name = _split_repo_slug(args.repo, cfg.get("username", ""))
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    path = f"/api/repos/{urllib.parse.quote(owner)}/{urllib.parse.quote(name)}/pulls/{int(args.number)}/merge"
    status, data = _api_request(host, path, method="POST", payload={}, token=token)
    if status != 200 or not data.get("ok"):
        print(f"Error: {data.get('error', f'HTTP {status}')}", file=sys.stderr)
        return 1

    print(f"Merged pull request #{args.number} in {owner}/{name}: {data.get('message', 'merged')}")
    return 0


def cmd_release_list(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    try:
        owner, name = _split_repo_slug(args.repo, cfg.get("username", ""))
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    path = f"/api/repos/{urllib.parse.quote(owner)}/{urllib.parse.quote(name)}/releases"
    status, data = _api_request(host, path, token=token)
    if status != 200:
        print(f"Error: {data.get('error', f'HTTP {status}')}", file=sys.stderr)
        return 1

    releases = data.get("releases") or []
    if not releases:
        print("No releases or tags found.")
        return 0

    for rel in releases:
        date_s = rel.get("date") or ""
        subj = (rel.get("subject") or "").strip()
        print(f"{rel.get('name', '')}  {date_s}  {subj}")
        if rel.get("tarball_url"):
            print(f"  tar.gz: {rel['tarball_url']}")
        if rel.get("zipball_url"):
            print(f"  zip:    {rel['zipball_url']}")
    return 0


def cmd_monthly_list(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    status, data = _api_request(host, "/api/monthly", token=token)
    if status != 200:
        print(f"Error: {data.get('error', f'HTTP {status}')}", file=sys.stderr)
        return 1

    month = data.get("month", "")
    total = data.get("total_votes", 0)
    repos = data.get("repos") or []
    print(f"Monthly Leaderboard — {month} ({total} total vote(s))")
    if not repos:
        print("No public repositories yet.")
        return 0
    for idx, r in enumerate(repos[:20], start=1):
        slug = f"{r['owner']}/{r['name']}"
        votes = int(r.get("votes", 0))
        stars = int(r.get("star_count", 0))
        marker = " *" if data.get("user_vote_repo_id") == r.get("id") else ""
        print(f"  {idx:>2}. {slug:<32}  {votes:>3} votes  {stars:>3} stars{marker}")
    return 0


def cmd_monthly_vote(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    if not token:
        print("Error: authentication required. Run `ah auth login` or set ACHILLESHUB_TOKEN.", file=sys.stderr)
        return 1
    try:
        owner, name = _split_repo_slug(args.repo, cfg.get("username", ""))
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    status, data = _api_request(
        host,
        "/api/monthly/vote",
        method="POST",
        payload={"owner": owner, "name": name},
        token=token,
    )
    if status != 200 or not data.get("ok"):
        print(f"Error: {data.get('error', f'HTTP {status}')}", file=sys.stderr)
        return 1

    print(f"Voted for {data.get('voted', f'{owner}/{name}')} ({data.get('month', '')}).")
    return 0


def cmd_api(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    path = args.path if args.path.startswith("/") else f"/{args.path}"

    payload: dict[str, Any] | None = None
    if args.field:
        payload = {}
        for item in args.field:
            if "=" not in item:
                print(f"Error: invalid field '{item}'. Expected key=value.", file=sys.stderr)
                return 1
            k, v = item.split("=", 1)
            payload[k] = v

    method = (args.method or ("POST" if payload is not None else "GET")).upper()
    status, data = _api_request(host, path, method=method, payload=payload, token=token)
    print(json.dumps(data, indent=2))
    return 0 if 200 <= status < 300 else 1


def cmd_open(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    if args.repo:
        try:
            owner, name = _split_repo_slug(args.repo, cfg.get("username", ""))
            url = f"{host}/{urllib.parse.quote(owner)}/{urllib.parse.quote(name)}"
        except ValueError:
            url = f"{host}/{urllib.parse.quote(args.repo.strip('/'))}"
    else:
        url = host
    print(f"Opening {url}")
    webbrowser.open(url)
    return 0


def cmd_org_list(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    status, data = _api_request(host, "/api/orgs", token=token)
    if status != 200:
        print(f"Error: {data.get('error', f'HTTP {status}')}", file=sys.stderr)
        return 1
    orgs = data.get("orgs") or []
    if not orgs:
        print("No organizations found.")
        return 0
    w = max(len(o["name"]) for o in orgs)
    for o in orgs:
        gh = f"gh:{o['github_org']}" if o.get("github_org") else "-"
        cnt = int(o.get("repo_count", 0))
        desc = (o.get("description") or "").strip()
        if len(desc) > 54:
            desc = desc[:51] + "..."
        print(f"{o['name']:<{w}}  {cnt:>3} repos  {gh:<18}  {desc}")
    return 0


def cmd_org_sync(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    path = f"/api/orgs/{urllib.parse.quote(args.org)}/sync"
    status, data = _api_request(host, path, method="POST", payload={"sync_mode": args.mode}, token=token)
    if status != 200 or not data.get("ok"):
        print(f"Error: {data.get('error', f'HTTP {status}')}", file=sys.stderr)
        return 1
    print(
        f"Synced {data.get('org', args.org)}: {data.get('total', 0)} repos "
        f"(created={data.get('created', 0)}, updated={data.get('updated', 0)})."
    )
    return 0


def cmd_repo_sync(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    try:
        owner, name = _split_repo_slug(args.repo, cfg.get("username", ""))
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    path = f"/api/repos/{urllib.parse.quote(owner)}/{urllib.parse.quote(name)}/sync"
    status, data = _api_request(host, path, method="POST", payload={}, token=token)
    if status != 200 or not data.get("ok"):
        print(f"Error: {data.get('error', f'HTTP {status}')}", file=sys.stderr)
        return 1
    print(f"Synced {owner}/{name} ({data.get('action', 'sync')}).")
    return 0


def cmd_search(args: argparse.Namespace) -> int:
    cfg = load_config()
    host = resolve_host(args.host, cfg)
    token = resolve_token(cfg)
    q = urllib.parse.urlencode({"q": args.query})
    status, data = _api_request(host, f"/api/search?{q}", token=token)
    if status != 200:
        print(f"Error: {data.get('error', f'HTTP {status}')}", file=sys.stderr)
        return 1
    repos = data.get("repos") or []
    code = data.get("code") or []
    if repos:
        print(f"Repositories ({len(repos)}):")
        for r in repos:
            print(f"  {r['owner']}/{r['name']}  {r.get('description') or ''}")
    if code:
        print(f"Code matches ({len(code)}):")
        for m in code:
            print(f"  {m['owner']}/{m['repo']}:{m['path']}:{m['line']}: {m['text'].strip()}")
    if not repos and not code:
        print("No matches found.")
    return 0


# ---- Interactive Curses TUI ----


class TUIState:
    """Testable state machine for the interactive `ah` terminal UI."""

    def __init__(self, host: str, token: str = "", repos: list[dict[str, Any]] | None = None) -> None:
        self.host = host.rstrip("/")
        self.token = token
        self.repos: list[dict[str, Any]] = list(repos or [])
        self.filter_text: str = ""
        self.selected: int = 0
        self.mode: str = "repos"  # "repos" | "filter" | "issues"
        self.issues_cache: dict[str, list[dict[str, Any]]] = {}
        self.status_msg: str = ""

    def filtered_repos(self) -> list[dict[str, Any]]:
        q = self.filter_text.strip().lower()
        if not q:
            return self.repos
        out: list[dict[str, Any]] = []
        for r in self.repos:
            slug = f"{r.get('owner', '')}/{r.get('name', '')}".lower()
            desc = (r.get("description") or "").lower()
            langs = " ".join(str(l.get("name", "")).lower() for l in (r.get("languages") or []))
            if q in slug or q in desc or q in langs:
                out.append(r)
        return out

    def clamp_selection(self) -> None:
        items = self.filtered_repos()
        if not items:
            self.selected = 0
        else:
            self.selected = max(0, min(self.selected, len(items) - 1))

    def selected_repo(self) -> dict[str, Any] | None:
        items = self.filtered_repos()
        if not items:
            return None
        self.clamp_selection()
        return items[self.selected]

    def move(self, delta: int) -> None:
        items = self.filtered_repos()
        if not items:
            self.selected = 0
            return
        self.selected = max(0, min(self.selected + delta, len(items) - 1))

    def handle_key(self, ch: int) -> str | None:
        """Process a curses key code and return an action name or None."""
        if self.mode == "filter":
            if ch in (10, 13):  # Enter
                self.mode = "repos"
                self.clamp_selection()
                return None
            if ch == 27:  # Esc
                self.filter_text = ""
                self.mode = "repos"
                self.clamp_selection()
                return None
            if ch in (curses.KEY_BACKSPACE, 127, 8):
                self.filter_text = self.filter_text[:-1]
                self.clamp_selection()
                return None
            if 32 <= ch <= 126:
                self.filter_text += chr(ch)
                self.clamp_selection()
                return None
            return None

        if ch in (ord("q"), ord("Q")):
            if self.mode == "issues":
                self.mode = "repos"
                return None
            return "quit"
        if ch == 27:  # Esc
            if self.mode == "issues":
                self.mode = "repos"
            elif self.filter_text:
                self.filter_text = ""
                self.clamp_selection()
            return None
        if ch in (ord("j"), curses.KEY_DOWN):
            self.move(1)
            if self.mode == "issues":
                return "load_issues"
            return None
        if ch in (ord("k"), curses.KEY_UP):
            self.move(-1)
            if self.mode == "issues":
                return "load_issues"
            return None
        if ch == ord("/"):
            self.mode = "filter"
            return None
        if ch == ord("r"):
            return "refresh"
        if ch == ord("c"):
            return "clone"
        if ch == ord("o"):
            return "open"
        if ch == ord("i"):
            if self.mode == "issues":
                self.mode = "repos"
                return None
            self.mode = "issues"
            return "load_issues"
        return None


def _safe_addstr(win: Any, y: int, x: int, text: str, attr: int = 0) -> None:
    max_y, max_x = win.getmaxyx()
    if y < 0 or y >= max_y or x < 0 or x >= max_x:
        return
    clipped = text[: max(0, max_x - x - 1)]
    if not clipped:
        return
    try:
        win.addstr(y, x, clipped, attr)
    except curses.error:
        pass


def _hex_to_xterm256(hex_color: str) -> int:
    h = hex_color.lstrip("#")
    if len(h) != 6:
        return -1
    try:
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except ValueError:
        return -1
    ri = round(r / 255 * 5)
    gi = round(g / 255 * 5)
    bi = round(b / 255 * 5)
    return 16 + 36 * ri + 6 * gi + bi


def _draw_tui_lang_bar(
    stdscr: Any,
    y: int,
    x: int,
    max_w: int,
    max_y: int,
    langs: list[dict[str, Any]],
    color_cache: dict[str, tuple[int, int]],
) -> int:
    if not langs:
        _safe_addstr(stdscr, y, x, "No recognized source files.", curses.A_DIM)
        return y + 1

    has_colors = curses.has_colors() and getattr(curses, "COLORS", 0) >= 256
    bar_w = max(12, min(42, max_w - 2))
    col = x
    remaining = bar_w

    def _pair_for(hex_col: str) -> tuple[int, int]:
        if not has_colors:
            return (0, 0)
        if hex_col in color_cache:
            return color_cache[hex_col]
        c256 = _hex_to_xterm256(hex_col)
        if c256 < 0:
            return (0, 0)
        base_id = 10 + len(color_cache) * 2
        if base_id + 1 >= getattr(curses, "COLOR_PAIRS", 64):
            return (0, 0)
        try:
            curses.init_pair(base_id, c256, -1)       # colored foreground (for dot)
            curses.init_pair(base_id + 1, -1, c256)   # colored background (for solid bar segment)
            color_cache[hex_col] = (curses.color_pair(base_id), curses.color_pair(base_id + 1))
        except curses.error:
            color_cache[hex_col] = (0, 0)
        return color_cache[hex_col]

    for idx, lang in enumerate(langs):
        pct = float(lang.get("percent", 0.0))
        if idx == len(langs) - 1:
            seg_w = max(1, remaining) if remaining > 0 else 0
        else:
            seg_w = max(1, round((pct / 100.0) * bar_w)) if pct > 0 and remaining > 0 else 0
            seg_w = min(seg_w, remaining)
        remaining -= seg_w
        if seg_w <= 0:
            continue
        _, bg_attr = _pair_for(str(lang.get("color", "")))
        if bg_attr:
            _safe_addstr(stdscr, y, col, " " * seg_w, bg_attr)
        else:
            _safe_addstr(stdscr, y, col, "#" * seg_w, curses.A_REVERSE if idx % 2 == 0 else curses.A_DIM)
        col += seg_w

    y += 2
    name_w = max(len(str(l.get("name", ""))) for l in langs)
    for lang in langs:
        if y >= max_y:
            break
        name = str(lang.get("name", ""))
        pct = float(lang.get("percent", 0.0))
        b = int(lang.get("bytes", 0))
        fg_attr, _ = _pair_for(str(lang.get("color", "")))
        _safe_addstr(stdscr, y, x + 2, "*", fg_attr | curses.A_BOLD if fg_attr else curses.A_BOLD)
        rest = f" {name:<{name_w}}  {pct:5.1f}%  ({_fmt_bytes(b)})"
        _safe_addstr(stdscr, y, x + 3, rest[: max(0, max_w - 3)])
        y += 1
    return y


def _draw_tui(stdscr: Any, state: TUIState, color_cache: dict[str, tuple[int, int]] | None = None) -> None:
    stdscr.erase()
    h, w = stdscr.getmaxyx()
    if h < 6 or w < 30:
        _safe_addstr(stdscr, 0, 0, "Terminal too small (need >= 30x6). Press q to quit.")
        stdscr.refresh()
        return

    items = state.filtered_repos()
    state.clamp_selection()

    # Header
    header = f" AchillesHub · {state.host} ({len(items)} repos) "
    _safe_addstr(stdscr, 0, 0, header.ljust(w - 1), curses.A_REVERSE | curses.A_BOLD)

    # Filter bar if active
    list_top = 2
    if state.mode == "filter" or state.filter_text:
        prompt = f"/{state.filter_text}" + ("_" if state.mode == "filter" else "")
        _safe_addstr(stdscr, 1, 1, f"Filter: {prompt}", curses.A_BOLD if state.mode == "filter" else 0)
        list_top = 3

    content_h = max(1, h - list_top - 2)
    split_x = max(24, min(42, w // 3))

    # Vertical divider
    for row in range(list_top, list_top + content_h):
        _safe_addstr(stdscr, row, split_x, "│", curses.A_DIM)

    # Left pane: repo list
    scroll = 0
    if state.selected >= content_h:
        scroll = state.selected - content_h + 1
    visible = items[scroll : scroll + content_h]
    if not visible:
        _safe_addstr(stdscr, list_top, 2, "No matching repositories.", curses.A_DIM)
    else:
        for idx, r in enumerate(visible):
            real_idx = scroll + idx
            slug = f"{r['owner']}/{r['name']}"
            prefix = "▸ " if real_idx == state.selected else "  "
            line = f"{prefix}{slug}"
            padded = line[: split_x - 2].ljust(split_x - 2)
            attr = curses.A_REVERSE | curses.A_BOLD if real_idx == state.selected else 0
            _safe_addstr(stdscr, list_top + idx, 1, padded, attr)

    # Right pane: detail or issues
    detail_x = split_x + 2
    detail_w = max(10, w - detail_x - 1)
    repo = state.selected_repo()
    if repo:
        slug = f"{repo['owner']}/{repo['name']}"
        vis = "private" if repo.get("is_private") else "public"
        y = list_top
        _safe_addstr(stdscr, y, detail_x, f"{slug}  [{vis}]", curses.A_BOLD)
        y += 1
        desc = (repo.get("description") or "No description provided.").strip()
        _safe_addstr(stdscr, y, detail_x, desc[:detail_w], curses.A_DIM)
        y += 2

        clone_url = repo.get("clone_url") or f"{state.host}/{slug}.git"
        _safe_addstr(stdscr, y, detail_x, f"Clone:  {clone_url}")
        y += 1
        _safe_addstr(stdscr, y, detail_x, f"Branch: {repo.get('default_branch', 'main')}")
        y += 2

        if state.mode == "issues":
            _safe_addstr(stdscr, y, detail_x, "Issues (press i or Esc to return)", curses.A_BOLD)
            y += 1
            issues = state.issues_cache.get(slug, [])
            if not issues:
                _safe_addstr(stdscr, y, detail_x, "No open issues.", curses.A_DIM)
            else:
                for iss in issues:
                    if y >= h - 2:
                        break
                    line = f"#{iss['number']} [{iss['state']}] {iss['title']} (@{iss['author']})"
                    _safe_addstr(stdscr, y, detail_x, line[:detail_w])
                    y += 1
        else:
            _safe_addstr(stdscr, y, detail_x, "Languages", curses.A_BOLD)
            y += 1
            langs = repo.get("languages") or []
            _draw_tui_lang_bar(stdscr, y, detail_x, detail_w, h - 2, langs, color_cache if color_cache is not None else {})

    # Status + Footer
    if state.status_msg:
        _safe_addstr(stdscr, h - 2, 1, state.status_msg[: w - 2], curses.A_DIM)
    footer = " j/k move · / filter · i issues · c clone · o open · r refresh · q quit "
    _safe_addstr(stdscr, h - 1, 0, footer.ljust(w - 1), curses.A_REVERSE)
    stdscr.refresh()


def _run_curses_tui(host: str, token: str) -> int:
    result_box: dict[str, Any] = {"done": False, "status": 0, "data": {}}

    def _bg_fetch() -> None:
        st, d = _api_request(host, "/api/repos", token=token)
        result_box["status"] = st
        result_box["data"] = d
        result_box["done"] = True

    loader = threading.Thread(target=_bg_fetch, daemon=True)
    loader.start()

    def _loop(stdscr: Any) -> int:
        try:
            curses.curs_set(0)
        except curses.error:
            pass
        try:
            curses.start_color()
            curses.use_default_colors()
        except curses.error:
            pass
        stdscr.keypad(True)

        # Instant loading animation while fetching /api/repos
        spinner = "|/-\\"
        frame = 0
        stdscr.timeout(80)
        while not result_box["done"]:
            stdscr.erase()
            h, w = stdscr.getmaxyx()
            header = f" AchillesHub · {host} "
            _safe_addstr(stdscr, 0, 0, header.ljust(max(0, w - 1)), curses.A_REVERSE | curses.A_BOLD)
            msg = f"{spinner[frame % len(spinner)]} Loading repositories from {host}..."
            _safe_addstr(stdscr, max(2, h // 2), max(1, (w - len(msg)) // 2), msg[: max(0, w - 2)], curses.A_BOLD)
            _safe_addstr(stdscr, h - 1, 0, " q quit ".ljust(max(0, w - 1)), curses.A_REVERSE)
            stdscr.refresh()
            ch = stdscr.getch()
            if ch in (ord("q"), ord("Q"), 27):
                return 0
            frame += 1

        stdscr.timeout(-1)
        if result_box["status"] != 200:
            err = (result_box["data"] or {}).get("error", f"HTTP {result_box['status']}")
            curses.endwin()
            print(f"Error connecting to {host}: {err}", file=sys.stderr)
            return 1

        state = TUIState(host=host, token=token, repos=(result_box["data"] or {}).get("repos") or [])
        color_cache: dict[str, tuple[int, int]] = {}

        while True:
            _draw_tui(stdscr, state, color_cache)
            ch = stdscr.getch()
            action = state.handle_key(ch)

            if action == "quit":
                return 0
            if action == "refresh":
                st, d = _api_request(state.host, "/api/repos", token=state.token)
                if st == 200:
                    state.repos = d.get("repos") or []
                    state.issues_cache.clear()
                    state.clamp_selection()
                    state.status_msg = f"Refreshed ({len(state.repos)} repos)."
                else:
                    state.status_msg = f"Refresh failed: {d.get('error', f'HTTP {st}')}"
            elif action == "load_issues":
                repo = state.selected_repo()
                if repo:
                    slug = f"{repo['owner']}/{repo['name']}"
                    path = f"/api/repos/{urllib.parse.quote(repo['owner'])}/{urllib.parse.quote(repo['name'])}/issues?state=open"
                    st, d = _api_request(state.host, path, token=state.token)
                    if st == 200:
                        state.issues_cache[slug] = d.get("issues") or []
                        state.status_msg = f"Loaded {len(state.issues_cache[slug])} open issue(s) for {slug}."
                    else:
                        state.status_msg = f"Failed to load issues: {d.get('error', f'HTTP {st}')}"
            elif action == "open":
                repo = state.selected_repo()
                if repo:
                    url = f"{state.host}/{urllib.parse.quote(repo['owner'])}/{urllib.parse.quote(repo['name'])}"
                    webbrowser.open(url)
                    state.status_msg = f"Opened {url}"
            elif action == "clone":
                repo = state.selected_repo()
                if repo:
                    curses.def_prog_mode()
                    curses.endwin()
                    rc = _clone_repo_url(state.host, repo["owner"], repo["name"], token=state.token)
                    curses.reset_prog_mode()
                    stdscr.refresh()
                    if rc == 0:
                        state.status_msg = f"Cloned {repo['owner']}/{repo['name']}."
                    else:
                        state.status_msg = f"Clone failed (exit {rc})."

    try:
        locale.setlocale(locale.LC_ALL, "")
    except locale.Error:
        pass
    try:
        return int(curses.wrapper(_loop))
    except KeyboardInterrupt:
        return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ah",
        description="AchillesHub terminal CLI & interactive TUI (run `ah` with no args in a TTY for TUI)",
    )
    parser.add_argument("--version", action="version", version=f"ah {__version__}")
    parser.add_argument("--host", default=None, help=f"Override AchillesHub host URL (default: {DEFAULT_HOST})")
    sub = parser.add_subparsers(dest="command", required=False)

    def _add_host(p: argparse.ArgumentParser) -> None:
        p.add_argument("--host", default=argparse.SUPPRESS, help="Override AchillesHub host URL")

    # ah auth ...
    p_auth = sub.add_parser("auth", help="Manage AchillesHub authentication")
    auth_sub = p_auth.add_subparsers(dest="auth_cmd", required=True)

    p_login = auth_sub.add_parser("login", help="Log in with username/password or Personal Access Token")
    _add_host(p_login)
    p_login.add_argument("--username", help="Username")
    p_login.add_argument("--password", default=None, help="Password (mints a PAT automatically)")
    p_login.add_argument("--token", help="Existing Personal Access Token")
    p_login.set_defaults(func=cmd_auth_login)

    p_status = auth_sub.add_parser("status", help="Show current authentication status")
    _add_host(p_status)
    p_status.set_defaults(func=cmd_auth_status)

    p_token = auth_sub.add_parser("token", help="Print the stored Personal Access Token")
    p_token.set_defaults(func=cmd_auth_token)

    p_logout = auth_sub.add_parser("logout", help="Remove stored credentials")
    _add_host(p_logout)
    p_logout.set_defaults(func=cmd_auth_logout)

    p_setup_git = auth_sub.add_parser("setup-git", help="Configure Git to use ah as a credential helper")
    _add_host(p_setup_git)
    p_setup_git.set_defaults(func=cmd_auth_setup_git)

    p_git_cred = auth_sub.add_parser("git-credential", help=argparse.SUPPRESS)
    p_git_cred.add_argument("operation", nargs="?", default="get")
    p_git_cred.set_defaults(func=cmd_auth_git_credential)

    # ah repo ...
    p_repo = sub.add_parser("repo", help="Manage repositories")
    repo_sub = p_repo.add_subparsers(dest="repo_cmd", required=True)

    p_rlist = repo_sub.add_parser("list", help="List visible repositories")
    p_rlist.add_argument("owner", nargs="?", help="Optional owner or organization filter")
    _add_host(p_rlist)
    p_rlist.set_defaults(func=cmd_repo_list)

    p_rview = repo_sub.add_parser("view", help="View repository details")
    p_rview.add_argument("repo", help="Repository in <owner>/<repo> format")
    _add_host(p_rview)
    p_rview.set_defaults(func=cmd_repo_view)

    p_rclone = repo_sub.add_parser("clone", help="Clone a repository")
    p_rclone.add_argument("repo", help="Repository in <owner>/<repo> format")
    p_rclone.add_argument("dest", nargs="?", help="Optional target directory")
    _add_host(p_rclone)
    p_rclone.set_defaults(func=cmd_repo_clone)

    p_rcreate = repo_sub.add_parser("create", help="Create a new repository")
    p_rcreate.add_argument("repo", help="Repository in <owner>/<repo> format")
    p_rcreate.add_argument("--private", action="store_true", help="Make repository private")
    p_rcreate.add_argument("--desc", default="", help="Repository description")
    p_rcreate.add_argument("--clone", action="store_true", help="Clone the repository after creation")
    _add_host(p_rcreate)
    p_rcreate.set_defaults(func=cmd_repo_create)

    p_rfork = repo_sub.add_parser("fork", help="Fork a repository into your account")
    p_rfork.add_argument("repo", help="Repository in <owner>/<repo> format")
    p_rfork.add_argument("--clone", action="store_true", help="Clone the forked repository")
    _add_host(p_rfork)
    p_rfork.set_defaults(func=cmd_repo_fork)

    p_rstar = repo_sub.add_parser("star", help="Toggle star on a repository")
    p_rstar.add_argument("repo", help="Repository in <owner>/<repo> format")
    _add_host(p_rstar)
    p_rstar.set_defaults(func=cmd_repo_star)

    p_rdelete = repo_sub.add_parser("delete", help="Delete a repository")
    p_rdelete.add_argument("repo", help="Repository in <owner>/<repo> format")
    p_rdelete.add_argument("--yes", "-y", action="store_true", help="Skip confirmation prompt")
    _add_host(p_rdelete)
    p_rdelete.set_defaults(func=cmd_repo_delete)

    p_rimport = repo_sub.add_parser("import", help="Import a repository from a Git URL")
    p_rimport.add_argument("git_url", help="Source Git URL")
    p_rimport.add_argument("--owner", required=True, help="Target owner or organization")
    p_rimport.add_argument("--name", required=True, help="Target repository name")
    p_rimport.add_argument("--desc", default="", help="Repository description")
    _add_host(p_rimport)
    p_rimport.set_defaults(func=cmd_repo_import)

    p_rlangs = repo_sub.add_parser("langs", help="Show repository language breakdown")
    p_rlangs.add_argument("repo", help="Repository in <owner>/<repo> format")
    _add_host(p_rlangs)
    p_rlangs.set_defaults(func=cmd_repo_langs)

    p_rsync = repo_sub.add_parser("sync", help="Trigger GitHub sync for a repository")
    p_rsync.add_argument("repo", help="Repository in <owner>/<repo> format")
    _add_host(p_rsync)
    p_rsync.set_defaults(func=cmd_repo_sync)

    # ah org ...
    p_org = sub.add_parser("org", help="Manage organizations")
    org_sub = p_org.add_subparsers(dest="org_cmd", required=True)

    p_olist = org_sub.add_parser("list", help="List organizations")
    _add_host(p_olist)
    p_olist.set_defaults(func=cmd_org_list)

    p_osync = org_sub.add_parser("sync", help="Sync a GitHub organization")
    p_osync.add_argument("org", help="Organization name")
    p_osync.add_argument("--mode", choices=("bidirectional", "pull"), default="bidirectional", help="Sync mode")
    _add_host(p_osync)
    p_osync.set_defaults(func=cmd_org_sync)

    # ah search ...
    p_search = sub.add_parser("search", help="Search repositories and code")
    p_search.add_argument("query", help="Search query")
    _add_host(p_search)
    p_search.set_defaults(func=cmd_search)

    # ah issue ...
    p_issue = sub.add_parser("issue", help="Manage repository issues")
    issue_sub = p_issue.add_subparsers(dest="issue_cmd", required=True)

    p_ilist = issue_sub.add_parser("list", help="List issues in a repository")
    p_ilist.add_argument("repo", help="Repository in <owner>/<repo> format")
    p_ilist.add_argument("--state", choices=("open", "closed", "all"), default="open", help="Filter by state")
    _add_host(p_ilist)
    p_ilist.set_defaults(func=cmd_issue_list)

    p_iview = issue_sub.add_parser("view", help="View an issue and its comments")
    p_iview.add_argument("repo", help="Repository in <owner>/<repo> format")
    p_iview.add_argument("number", type=int, help="Issue number")
    _add_host(p_iview)
    p_iview.set_defaults(func=cmd_issue_view)

    p_icreate = issue_sub.add_parser("create", help="Create a new issue")
    p_icreate.add_argument("repo", help="Repository in <owner>/<repo> format")
    p_icreate.add_argument("--title", required=True, help="Issue title")
    p_icreate.add_argument("--body", default="", help="Issue body (Markdown)")
    p_icreate.add_argument("--labels", default="", help="Comma-separated labels")
    _add_host(p_icreate)
    p_icreate.set_defaults(func=cmd_issue_create)

    p_icomment = issue_sub.add_parser("comment", help="Add a comment to an issue")
    p_icomment.add_argument("repo", help="Repository in <owner>/<repo> format")
    p_icomment.add_argument("number", type=int, help="Issue number")
    p_icomment.add_argument("--body", required=True, help="Comment body (Markdown)")
    _add_host(p_icomment)
    p_icomment.set_defaults(func=cmd_issue_comment)

    p_iclose = issue_sub.add_parser("close", help="Close an issue")
    p_iclose.add_argument("repo", help="Repository in <owner>/<repo> format")
    p_iclose.add_argument("number", type=int, help="Issue number")
    _add_host(p_iclose)
    p_iclose.set_defaults(func=cmd_issue_close)

    p_ireopen = issue_sub.add_parser("reopen", help="Reopen an issue")
    p_ireopen.add_argument("repo", help="Repository in <owner>/<repo> format")
    p_ireopen.add_argument("number", type=int, help="Issue number")
    _add_host(p_ireopen)
    p_ireopen.set_defaults(func=cmd_issue_reopen)

    # ah pr ...
    p_pr = sub.add_parser("pr", help="Manage pull requests")
    pr_sub = p_pr.add_subparsers(dest="pr_cmd", required=True)

    p_plist = pr_sub.add_parser("list", help="List pull requests in a repository")
    p_plist.add_argument("repo", help="Repository in <owner>/<repo> format")
    p_plist.add_argument("--state", choices=("open", "closed", "merged", "all"), default="all", help="Filter by state")
    _add_host(p_plist)
    p_plist.set_defaults(func=cmd_pr_list)

    p_pview = pr_sub.add_parser("view", help="View a pull request")
    p_pview.add_argument("repo", help="Repository in <owner>/<repo> format")
    p_pview.add_argument("number", type=int, help="Pull request number")
    _add_host(p_pview)
    p_pview.set_defaults(func=cmd_pr_view)

    p_pcreate = pr_sub.add_parser("create", help="Create a pull request")
    p_pcreate.add_argument("repo", help="Repository in <owner>/<repo> format")
    p_pcreate.add_argument("--title", required=True, help="Pull request title")
    p_pcreate.add_argument("--head", required=True, help="Head branch")
    p_pcreate.add_argument("--base", default="main", help="Base branch (default: main)")
    p_pcreate.add_argument("--body", default="", help="Pull request description")
    _add_host(p_pcreate)
    p_pcreate.set_defaults(func=cmd_pr_create)

    p_pmerge = pr_sub.add_parser("merge", help="Merge a pull request")
    p_pmerge.add_argument("repo", help="Repository in <owner>/<repo> format")
    p_pmerge.add_argument("number", type=int, help="Pull request number")
    _add_host(p_pmerge)
    p_pmerge.set_defaults(func=cmd_pr_merge)

    # ah release ...
    p_release = sub.add_parser("release", help="Manage releases and tags")
    rel_sub = p_release.add_subparsers(dest="release_cmd", required=True)

    p_rellist = rel_sub.add_parser("list", help="List releases/tags for a repository")
    p_rellist.add_argument("repo", help="Repository in <owner>/<repo> format")
    _add_host(p_rellist)
    p_rellist.set_defaults(func=cmd_release_list)

    # ah monthly ...
    p_monthly = sub.add_parser("monthly", help="View or vote in the monthly repository leaderboard")
    _add_host(p_monthly)
    p_monthly.set_defaults(func=cmd_monthly_list)
    monthly_sub = p_monthly.add_subparsers(dest="monthly_cmd", required=False)

    p_mvote = monthly_sub.add_parser("vote", help="Vote for a public repository this month")
    p_mvote.add_argument("repo", help="Repository in <owner>/<repo> format")
    _add_host(p_mvote)
    p_mvote.set_defaults(func=cmd_monthly_vote)

    # ah api ...
    p_api = sub.add_parser("api", help="Make an authenticated JSON API request")
    p_api.add_argument("path", help="API path (e.g. /api/repos)")
    p_api.add_argument("-X", "--method", default=None, help="HTTP method (GET, POST, PATCH, DELETE)")
    p_api.add_argument("-f", "--field", action="append", default=[], help="JSON body field as key=value (repeatable)")
    _add_host(p_api)
    p_api.set_defaults(func=cmd_api)

    # ah open
    p_open = sub.add_parser("open", help="Open AchillesHub or a repository in your browser")
    p_open.add_argument("repo", nargs="?", help="Optional <owner>/<repo> to open")
    _add_host(p_open)
    p_open.set_defaults(func=cmd_open)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    try:
        args = parser.parse_args(argv)
        if args.command is None:
            if sys.stdin.isatty() and sys.stdout.isatty():
                cfg = load_config()
                host = resolve_host(args.host, cfg)
                token = resolve_token(cfg)
                return _run_curses_tui(host, token)
            parser.print_help()
            return 0
        return int(args.func(args))
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
