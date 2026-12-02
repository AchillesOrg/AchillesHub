"""Command-line interface for AchillesHub."""

from __future__ import annotations

import argparse
import os
import sys

from . import __version__
from .auth import generate_pat, hash_password
from .db import Database
from .git_ops import import_from_url, validate_slug
from .github_sync import sync_all_repos, sync_github_org, sync_github_user
from .server import serve


def _db_for(data_dir: str) -> Database:
    return Database(os.path.join(os.path.abspath(data_dir), "achilleshub.db"))


def cmd_serve(args: argparse.Namespace) -> int:
    serve(host=args.host, port=args.port, data_dir=args.data)
    return 0


def cmd_import(args: argparse.Namespace) -> int:
    db = _db_for(args.data)
    owner = validate_slug(args.owner, "owner")
    name = args.name.strip() if args.name else args.url.rstrip("/").removesuffix(".git").rsplit("/", 1)[-1]
    name = validate_slug(name, "repository name")
    if db.get_repo(owner, name):
        print(f"Error: repository {owner}/{name} already exists.", file=sys.stderr)
        return 1
    if not db.get_org(owner) and not db.get_user_by_username(owner):
        db.create_org(owner)
    print(f"Importing {args.url} into {owner}/{name}…")
    _, default_branch = import_from_url(args.data, owner, name, args.url)
    db.create_repo(owner, name, description=args.description or "", default_branch=default_branch)
    print(f"Imported {owner}/{name} (default branch: {default_branch}).")
    return 0


def cmd_create_user(args: argparse.Namespace) -> int:
    db = _db_for(args.data)
    username = validate_slug(args.username, "username")
    if db.get_user_by_username(username):
        print(f"Error: user '{username}' already exists.", file=sys.stderr)
        return 1
    is_admin = bool(getattr(args, "admin", False) or args.command == "init-admin")
    u = db.create_user(username, hash_password(args.password), email=args.email or "", is_admin=is_admin)
    role = "admin" if u["is_admin"] else "user"
    print(f"Created {role} '{u['username']}' (id={u['id']}).")
    return 0


def cmd_create_token(args: argparse.Namespace) -> int:
    db = _db_for(args.data)
    u = db.get_user_by_username(args.username)
    if not u:
        print(f"Error: user '{args.username}' not found.", file=sys.stderr)
        return 1
    raw, tok_hash, prefix = generate_pat()
    db.create_token(u["id"], args.label, tok_hash, prefix)
    print(f"Personal Access Token for {u['username']} ({args.label}):")
    print(raw)
    return 0


def cmd_sync_org(args: argparse.Namespace) -> int:
    db = _db_for(args.data)
    org_name = args.org.strip()
    if not db.get_org(org_name):
        db.create_org(org_name, github_org=org_name, sync_mode=args.mode)
    print(f"Syncing GitHub organization '{org_name}' (mode={args.mode})…")
    res = sync_github_org(db, args.data, org_name, sync_mode=args.mode)
    if res.get("ok"):
        print(
            f"Synced {res.get('total', 0)} repos for {res.get('org')} "
            f"(created={res.get('created', 0)}, updated={res.get('updated', 0)})."
        )
        return 0
    print(f"Error: {res.get('error') or '; '.join(res.get('errors') or ['sync failed'])}", file=sys.stderr)
    return 1


def cmd_sync_user(args: argparse.Namespace) -> int:
    db = _db_for(args.data)
    username = args.username.strip()
    gh_user = (args.github_user or "").strip() or None
    print(f"Syncing GitHub repositories for user '{username}' (mode={args.mode})…")
    res = sync_github_user(db, args.data, username, github_username=gh_user, sync_mode=args.mode)
    if res.get("ok"):
        print(
            f"Synced {res.get('total', 0)} repos for {res.get('username')} "
            f"(github=@{res.get('github_user')}, created={res.get('created', 0)}, updated={res.get('updated', 0)})."
        )
        return 0
    print(f"Error: {res.get('error') or '; '.join(res.get('errors') or ['sync failed'])}", file=sys.stderr)
    return 1


def cmd_sync_all(args: argparse.Namespace) -> int:
    db = _db_for(args.data)
    res = sync_all_repos(db, args.data)
    print(f"Synced {res.get('count', 0)} linked repository(s).")
    if not res.get("ok"):
        for err in res.get("errors") or []:
            print(f"  Error: {err}", file=sys.stderr)
        return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="achilleshub", description="AchillesHub self-hostable Git forge")
    p.add_argument("--version", action="version", version=f"achilleshub {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    p_serve = sub.add_parser("serve", help="Start the AchillesHub HTTP server")
    p_serve.add_argument("--host", default="0.0.0.0", help="Bind address (default: 0.0.0.0)")
    p_serve.add_argument("--port", type=int, default=3000, help="Port number (default: 3000)")
    p_serve.add_argument("--data", default="./data", help="Data directory (default: ./data)")
    p_serve.set_defaults(func=cmd_serve)

    p_imp = sub.add_parser("import", help="Import an existing Git repository from URL")
    p_imp.add_argument("url", help="Source Git URL (e.g. https://github.com/AchillesOrg/AUPL)")
    p_imp.add_argument("--owner", default="AchillesOrg", help="Owner org or username (default: AchillesOrg)")
    p_imp.add_argument("--name", default="", help="Repository name (inferred from URL if omitted)")
    p_imp.add_argument("--description", default="", help="Optional repository description")
    p_imp.add_argument("--data", default="./data", help="Data directory (default: ./data)")
    p_imp.set_defaults(func=cmd_import)

    for cmd_name, help_text in (
        ("create-user", "Create a user account"),
        ("init-admin", "Create an administrator account"),
    ):
        p_u = sub.add_parser(cmd_name, help=help_text)
        p_u.add_argument("username", help="Username")
        p_u.add_argument("--password", required=True, help="Account password")
        p_u.add_argument("--email", default="", help="Optional email address")
        if cmd_name == "create-user":
            p_u.add_argument("--admin", action="store_true", help="Grant admin privileges")
        p_u.add_argument("--data", default="./data", help="Data directory (default: ./data)")
        p_u.set_defaults(func=cmd_create_user)

    p_tok = sub.add_parser("create-token", help="Create a Personal Access Token for git push & API")
    p_tok.add_argument("username", help="Username")
    p_tok.add_argument("--label", default="cli", help="Token label")
    p_tok.add_argument("--data", default="./data", help="Data directory (default: ./data)")
    p_tok.set_defaults(func=cmd_create_token)

    p_sorg = sub.add_parser("sync-org", help="Sync all repositories for a GitHub organization")
    p_sorg.add_argument("org", help="Organization name (e.g. AchillesOrg or kilnorg)")
    p_sorg.add_argument("--mode", choices=("bidirectional", "pull"), default="bidirectional", help="Sync mode")
    p_sorg.add_argument("--data", default="./data", help="Data directory (default: ./data)")
    p_sorg.set_defaults(func=cmd_sync_org)

    p_susr = sub.add_parser("sync-user", help="Sync all personal GitHub repositories for a user")
    p_susr.add_argument("username", help="AchillesHub username")
    p_susr.add_argument("--github-user", default="", help="GitHub username (defaults to user's github_login or username)")
    p_susr.add_argument("--mode", choices=("bidirectional", "pull"), default="bidirectional", help="Sync mode")
    p_susr.add_argument("--data", default="./data", help="Data directory (default: ./data)")
    p_susr.set_defaults(func=cmd_sync_user)

    p_sall = sub.add_parser("sync-all", help="Sync all GitHub-linked repositories")
    p_sall.add_argument("--data", default="./data", help="Data directory (default: ./data)")
    p_sall.set_defaults(func=cmd_sync_all)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
