"""SQLite3 persistence layer for AchillesHub."""

from __future__ import annotations

import os
import sqlite3
import threading
from datetime import datetime, timezone
from typing import Any


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def current_month_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    display_name TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '',
    password_hash TEXT NOT NULL,
    is_admin INTEGER NOT NULL DEFAULT 0,
    bio TEXT NOT NULL DEFAULT '',
    avatar_url TEXT NOT NULL DEFAULT '',
    pronouns TEXT NOT NULL DEFAULT '',
    website TEXT NOT NULL DEFAULT '',
    company TEXT NOT NULL DEFAULT '',
    location TEXT NOT NULL DEFAULT '',
    social_links TEXT NOT NULL DEFAULT '',
    status_text TEXT NOT NULL DEFAULT '',
    github_login TEXT NOT NULL DEFAULT '',
    github_token TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token TEXT PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tokens (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    label TEXT NOT NULL,
    token_hash TEXT NOT NULL UNIQUE,
    token_prefix TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS orgs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE,
    display_name TEXT NOT NULL DEFAULT '',
    description TEXT NOT NULL DEFAULT '',
    website TEXT NOT NULL DEFAULT '',
    github_org TEXT NOT NULL DEFAULT '',
    github_org_id INTEGER NOT NULL DEFAULT 0,
    sync_mode TEXT NOT NULL DEFAULT 'off',
    last_synced_at TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS org_redirects (
    old_name TEXT PRIMARY KEY COLLATE NOCASE,
    new_name TEXT NOT NULL COLLATE NOCASE,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS repos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner TEXT NOT NULL COLLATE NOCASE,
    name TEXT NOT NULL COLLATE NOCASE,
    description TEXT NOT NULL DEFAULT '',
    is_private INTEGER NOT NULL DEFAULT 0,
    default_branch TEXT NOT NULL DEFAULT 'main',
    github_url TEXT NOT NULL DEFAULT '',
    sync_mode TEXT NOT NULL DEFAULT 'off',
    last_synced_at TEXT NOT NULL DEFAULT '',
    last_sync_status TEXT NOT NULL DEFAULT '',
    last_sync_error TEXT NOT NULL DEFAULT '',
    forked_from TEXT NOT NULL DEFAULT '',
    fork_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    UNIQUE(owner, name)
);

CREATE TABLE IF NOT EXISTS stars (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    repo_id INTEGER NOT NULL REFERENCES repos(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    PRIMARY KEY (user_id, repo_id)
);

CREATE TABLE IF NOT EXISTS monthly_votes (
    month TEXT NOT NULL,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    repo_id INTEGER NOT NULL REFERENCES repos(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    UNIQUE(month, user_id)
);

CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS issues (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    repo_id INTEGER NOT NULL REFERENCES repos(id) ON DELETE CASCADE,
    number INTEGER NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL DEFAULT '',
    state TEXT NOT NULL DEFAULT 'open',
    author TEXT NOT NULL,
    labels TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    UNIQUE(repo_id, number)
);

CREATE TABLE IF NOT EXISTS issue_comments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    issue_id INTEGER NOT NULL REFERENCES issues(id) ON DELETE CASCADE,
    author TEXT NOT NULL,
    body TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pull_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    repo_id INTEGER NOT NULL REFERENCES repos(id) ON DELETE CASCADE,
    number INTEGER NOT NULL,
    title TEXT NOT NULL,
    body TEXT NOT NULL DEFAULT '',
    head_branch TEXT NOT NULL,
    base_branch TEXT NOT NULL DEFAULT 'main',
    state TEXT NOT NULL DEFAULT 'open',
    author TEXT NOT NULL,
    labels TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    UNIQUE(repo_id, number)
);

CREATE TABLE IF NOT EXISTS pr_line_comments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pr_id INTEGER NOT NULL REFERENCES pull_requests(id) ON DELETE CASCADE,
    author_id INTEGER,
    author TEXT NOT NULL DEFAULT '',
    filepath TEXT NOT NULL,
    line_num INTEGER NOT NULL,
    body TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS org_follows (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    org_id INTEGER NOT NULL REFERENCES orgs(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    UNIQUE(user_id, org_id)
);

CREATE TABLE IF NOT EXISTS user_follows (
    follower_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    following_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL,
    UNIQUE(follower_id, following_id)
);

CREATE TABLE IF NOT EXISTS pinned_repos (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    repo_id INTEGER NOT NULL REFERENCES repos(id) ON DELETE CASCADE,
    position INTEGER NOT NULL DEFAULT 0,
    UNIQUE(user_id, repo_id)
);
"""


class Database:
    """Thread-safe SQLite3 store for AchillesHub."""

    def __init__(self, db_path: str) -> None:
        self.db_path = os.path.abspath(db_path)
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._lock = threading.RLock()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=30.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def _ensure_columns(self, conn: sqlite3.Connection, table: str, columns: list[tuple[str, str]]) -> None:
        existing = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        for col_name, col_def in columns:
            if col_name not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_def}")

    def _init_db(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.executescript(SCHEMA_SQL)

                # Idempotent migrations for existing databases
                self._ensure_columns(
                    conn,
                    "users",
                    [
                        ("display_name", "TEXT NOT NULL DEFAULT ''"),
                        ("avatar_url", "TEXT NOT NULL DEFAULT ''"),
                        ("pronouns", "TEXT NOT NULL DEFAULT ''"),
                        ("website", "TEXT NOT NULL DEFAULT ''"),
                        ("company", "TEXT NOT NULL DEFAULT ''"),
                        ("location", "TEXT NOT NULL DEFAULT ''"),
                        ("social_links", "TEXT NOT NULL DEFAULT ''"),
                        ("status_text", "TEXT NOT NULL DEFAULT ''"),
                        ("github_login", "TEXT NOT NULL DEFAULT ''"),
                        ("github_token", "TEXT NOT NULL DEFAULT ''"),
                    ],
                )
                self._ensure_columns(
                    conn,
                    "orgs",
                    [
                        ("website", "TEXT NOT NULL DEFAULT ''"),
                        ("github_org", "TEXT NOT NULL DEFAULT ''"),
                        ("github_org_id", "INTEGER NOT NULL DEFAULT 0"),
                        ("sync_mode", "TEXT NOT NULL DEFAULT 'off'"),
                        ("last_synced_at", "TEXT NOT NULL DEFAULT ''"),
                    ],
                )
                self._ensure_columns(
                    conn,
                    "repos",
                    [
                        ("github_url", "TEXT NOT NULL DEFAULT ''"),
                        ("sync_mode", "TEXT NOT NULL DEFAULT 'off'"),
                        ("last_synced_at", "TEXT NOT NULL DEFAULT ''"),
                        ("last_sync_status", "TEXT NOT NULL DEFAULT ''"),
                        ("last_sync_error", "TEXT NOT NULL DEFAULT ''"),
                        ("forked_from", "TEXT NOT NULL DEFAULT ''"),
                        ("fork_count", "INTEGER NOT NULL DEFAULT 0"),
                    ],
                )
                self._ensure_columns(
                    conn,
                    "issues",
                    [("labels", "TEXT NOT NULL DEFAULT ''")],
                )
                self._ensure_columns(
                    conn,
                    "pull_requests",
                    [("labels", "TEXT NOT NULL DEFAULT ''")],
                )

                now = utcnow_iso()
                # Auto-seed AchillesOrg
                conn.execute(
                    """
                    INSERT OR IGNORE INTO orgs (name, display_name, description, website, github_org, sync_mode, last_synced_at, created_at)
                    VALUES (?, ?, ?, '', ?, 'off', '', ?)
                    """,
                    (
                        "AchillesOrg",
                        "AchillesOrg",
                        "Home of the Achilles programming language ecosystem — AUPL, Kestral, SayLang, ACH-Cpp, AchillesPY, FirePot, DPL, AchSH, and KilnSH.",
                        "AchillesOrg",
                        now,
                    ),
                )
                # Ensure upgraded AchillesOrg has github_org populated if empty
                conn.execute(
                    "UPDATE orgs SET github_org = 'AchillesOrg' WHERE name = 'AchillesOrg' COLLATE NOCASE AND github_org = ''"
                )

                # Auto-seed kilnorg
                conn.execute(
                    """
                    INSERT OR IGNORE INTO orgs (name, display_name, description, website, github_org, sync_mode, last_synced_at, created_at)
                    VALUES (?, ?, ?, '', ?, 'off', '', ?)
                    """,
                    (
                        "kilnorg",
                        "kilnorg",
                        "Kiln GNU/Linux — a Debian-based Linux distribution, GlazeDE desktop and Glaze Mobile.",
                        "kilnorg",
                        now,
                    ),
                )
                conn.execute(
                    "UPDATE orgs SET github_org = 'kilnorg' WHERE name = 'kilnorg' COLLATE NOCASE AND github_org = ''"
                )

                # Default app settings
                conn.execute(
                    "INSERT OR IGNORE INTO app_settings (key, value) VALUES ('sync_interval_minutes', '5')"
                )

                conn.commit()
            finally:
                conn.close()

    def _fetchone(self, sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(sql, params).fetchone()
                return dict(row) if row is not None else None
            finally:
                conn.close()

    def _fetchall(self, sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        with self._lock:
            conn = self._connect()
            try:
                rows = conn.execute(sql, params).fetchall()
                return [dict(r) for r in rows]
            finally:
                conn.close()

    # ---- App Settings ----

    def get_setting(self, key: str, default: str = "") -> str:
        row = self._fetchone("SELECT value FROM app_settings WHERE key = ?", (key,))
        return str(row["value"]) if row is not None else default

    def set_setting(self, key: str, value: str) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "INSERT INTO app_settings (key, value) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (key, value),
                )
                conn.commit()
            finally:
                conn.close()

    def delete_setting(self, key: str) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("DELETE FROM app_settings WHERE key = ?", (key,))
                conn.commit()
            finally:
                conn.close()

    # ---- Users ----

    def create_user(
        self,
        username: str,
        password_hash: str,
        email: str = "",
        is_admin: bool = False,
        bio: str = "",
        display_name: str = "",
        avatar_url: str = "",
        github_login: str = "",
        github_token: str = "",
    ) -> dict[str, Any]:
        now = utcnow_iso()
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(
                    """
                    INSERT INTO users (
                        username, display_name, email, password_hash, is_admin,
                        bio, avatar_url, github_login, github_token, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        username,
                        display_name,
                        email,
                        password_hash,
                        1 if is_admin else 0,
                        bio,
                        avatar_url,
                        github_login,
                        github_token,
                        now,
                    ),
                )
                conn.commit()
                row = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
                return dict(row)
            finally:
                conn.close()

    def update_user_github(
        self,
        user_id: int,
        github_login: str,
        github_token: str | None = None,
        display_name: str | None = None,
        avatar_url: str | None = None,
        bio: str | None = None,
    ) -> dict[str, Any] | None:
        sets: list[str] = ["github_login = ?"]
        params: list[Any] = [github_login]
        if github_token is not None:
            sets.append("github_token = ?")
            params.append(github_token)
        if display_name is not None:
            sets.append("display_name = ?")
            params.append(display_name)
        if avatar_url is not None:
            sets.append("avatar_url = ?")
            params.append(avatar_url)
        if bio is not None:
            sets.append("bio = ?")
            params.append(bio)
        params.append(user_id)
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(f"UPDATE users SET {', '.join(sets)} WHERE id = ?", tuple(params))
                conn.commit()
                row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
                return dict(row) if row else None
            finally:
                conn.close()

    def update_user_profile(
        self,
        user_id: int,
        display_name: str | None = None,
        bio: str | None = None,
        avatar_url: str | None = None,
        pronouns: str | None = None,
        website: str | None = None,
        company: str | None = None,
        location: str | None = None,
        social_links: str | None = None,
        status_text: str | None = None,
    ) -> dict[str, Any] | None:
        sets: list[str] = []
        params: list[Any] = []
        fields = [
            ("display_name", display_name),
            ("bio", bio),
            ("avatar_url", avatar_url),
            ("pronouns", pronouns),
            ("website", website),
            ("company", company),
            ("location", location),
            ("social_links", social_links),
            ("status_text", status_text),
        ]
        for col, val in fields:
            if val is not None:
                sets.append(f"{col} = ?")
                params.append(val)
        if not sets:
            return self.get_user_by_id(user_id)
        params.append(user_id)
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(f"UPDATE users SET {', '.join(sets)} WHERE id = ?", tuple(params))
                conn.commit()
                row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
                return dict(row) if row else None
            finally:
                conn.close()

    def get_user_by_username(self, username: str) -> dict[str, Any] | None:
        return self._fetchone("SELECT * FROM users WHERE username = ? COLLATE NOCASE", (username,))

    def get_user_by_id(self, user_id: int) -> dict[str, Any] | None:
        return self._fetchone("SELECT * FROM users WHERE id = ?", (user_id,))

    def count_users(self) -> int:
        row = self._fetchone("SELECT COUNT(*) AS c FROM users")
        return int(row["c"]) if row else 0

    # ---- Sessions ----

    def create_session(self, token: str, user_id: int, expires_at: str) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "INSERT INTO sessions (token, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
                    (token, user_id, utcnow_iso(), expires_at),
                )
                conn.commit()
            finally:
                conn.close()

    def get_user_by_session(self, token: str) -> dict[str, Any] | None:
        now = utcnow_iso()
        return self._fetchone(
            """
            SELECT u.* FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token = ? AND s.expires_at > ?
            """,
            (token, now),
        )

    def delete_session(self, token: str) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
                conn.commit()
            finally:
                conn.close()

    # ---- Personal Access Tokens ----

    def create_token(self, user_id: int, label: str, token_hash: str, token_prefix: str) -> dict[str, Any]:
        now = utcnow_iso()
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(
                    """
                    INSERT INTO tokens (user_id, label, token_hash, token_prefix, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (user_id, label, token_hash, token_prefix, now),
                )
                conn.commit()
                row = conn.execute("SELECT * FROM tokens WHERE id = ?", (cur.lastrowid,)).fetchone()
                return dict(row)
            finally:
                conn.close()

    def list_tokens(self, user_id: int) -> list[dict[str, Any]]:
        return self._fetchall(
            "SELECT id, label, token_prefix, created_at FROM tokens WHERE user_id = ? ORDER BY id DESC",
            (user_id,),
        )

    def delete_token(self, user_id: int, token_id: int) -> bool:
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute("DELETE FROM tokens WHERE id = ? AND user_id = ?", (token_id, user_id))
                conn.commit()
                return cur.rowcount > 0
            finally:
                conn.close()

    def get_user_by_token_hash(self, token_hash: str) -> dict[str, Any] | None:
        return self._fetchone(
            """
            SELECT u.* FROM tokens t
            JOIN users u ON u.id = t.user_id
            WHERE t.token_hash = ?
            """,
            (token_hash,),
        )

    # ---- Organizations ----

    def get_org(self, name: str) -> dict[str, Any] | None:
        return self._fetchone("SELECT * FROM orgs WHERE name = ? COLLATE NOCASE", (name,))

    def list_orgs(self, include_private_counts: bool = False) -> list[dict[str, Any]]:
        orgs = self._fetchall("SELECT * FROM orgs ORDER BY name ASC")
        for o in orgs:
            o["repo_count"] = self.count_org_repos(o["name"], include_private=include_private_counts)
        return orgs

    def count_org_repos(self, org_name: str, include_private: bool = False) -> int:
        if include_private:
            row = self._fetchone(
                "SELECT COUNT(*) AS c FROM repos WHERE owner = ? COLLATE NOCASE",
                (org_name,),
            )
        else:
            row = self._fetchone(
                "SELECT COUNT(*) AS c FROM repos WHERE owner = ? COLLATE NOCASE AND is_private = 0",
                (org_name,),
            )
        return int(row["c"]) if row else 0

    def create_org(
        self,
        name: str,
        display_name: str = "",
        description: str = "",
        website: str = "",
        github_org: str = "",
        sync_mode: str = "off",
    ) -> dict[str, Any]:
        now = utcnow_iso()
        if sync_mode not in ("off", "pull", "bidirectional"):
            sync_mode = "off"
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(
                    """
                    INSERT INTO orgs (name, display_name, description, website, github_org, sync_mode, last_synced_at, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, '', ?)
                    """,
                    (name, display_name or name, description, website, github_org, sync_mode, now),
                )
                conn.commit()
                row = conn.execute("SELECT * FROM orgs WHERE id = ?", (cur.lastrowid,)).fetchone()
                return dict(row)
            finally:
                conn.close()

    def update_org(
        self,
        name: str,
        *,
        display_name: str | None = None,
        description: str | None = None,
        website: str | None = None,
        github_org: str | None = None,
        sync_mode: str | None = None,
        last_synced_at: str | None = None,
    ) -> dict[str, Any] | None:
        sets: list[str] = []
        params: list[Any] = []
        if display_name is not None:
            sets.append("display_name = ?")
            params.append(display_name)
        if description is not None:
            sets.append("description = ?")
            params.append(description)
        if website is not None:
            sets.append("website = ?")
            params.append(website)
        if github_org is not None:
            sets.append("github_org = ?")
            params.append(github_org)
        if sync_mode is not None and sync_mode in ("off", "pull", "bidirectional"):
            sets.append("sync_mode = ?")
            params.append(sync_mode)
        if last_synced_at is not None:
            sets.append("last_synced_at = ?")
            params.append(last_synced_at)
        if not sets:
            return self.get_org(name)
        params.append(name)
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(f"UPDATE orgs SET {', '.join(sets)} WHERE name = ? COLLATE NOCASE", tuple(params))
                conn.commit()
                row = conn.execute("SELECT * FROM orgs WHERE name = ? COLLATE NOCASE", (name,)).fetchone()
                return dict(row) if row else None
            finally:
                conn.close()

    def set_org_github_id(self, name: str, github_org_id: int) -> None:
        if not github_org_id:
            return
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "UPDATE orgs SET github_org_id = ? WHERE name = ? COLLATE NOCASE",
                    (int(github_org_id), name),
                )
                conn.commit()
            finally:
                conn.close()

    def resolve_org_redirect(self, old_name: str) -> str | None:
        """Follow org_redirects chain to the current canonical org name, or None."""
        cur = old_name.strip()
        if not cur:
            return None
        seen: set[str] = {cur.lower()}
        target: str | None = None
        for _ in range(10):
            row = self._fetchone(
                "SELECT new_name FROM org_redirects WHERE old_name = ? COLLATE NOCASE",
                (cur,),
            )
            if not row:
                break
            nxt = str(row["new_name"]).strip()
            if not nxt or nxt.lower() in seen:
                break
            seen.add(nxt.lower())
            target = nxt
            cur = nxt
        if not target:
            return None
        org = self.get_org(target)
        return str(org["name"]) if org else None

    def list_org_redirects(self, org_name: str) -> list[dict[str, Any]]:
        return self._fetchall(
            "SELECT old_name, new_name, created_at FROM org_redirects WHERE new_name = ? COLLATE NOCASE ORDER BY old_name ASC",
            (org_name,),
        )

    def rename_org(
        self,
        old_name: str,
        new_name: str,
        *,
        new_github_org: str | None = None,
    ) -> dict[str, Any]:
        """Atomically rename an organization, update all owned repos, and record a redirect."""
        old_clean = old_name.strip()
        new_clean = new_name.strip()
        if not old_clean or not new_clean:
            raise ValueError("Organization name cannot be empty.")
        now = utcnow_iso()
        with self._lock:
            conn = self._connect()
            try:
                org_row = conn.execute(
                    "SELECT * FROM orgs WHERE name = ? COLLATE NOCASE",
                    (old_clean,),
                ).fetchone()
                if not org_row:
                    raise ValueError(f"Organization '{old_clean}' not found.")
                canonical_old = str(org_row["name"])
                if canonical_old == new_clean:
                    return dict(org_row)
                # Case-only rename is allowed without conflict check
                if canonical_old.lower() != new_clean.lower():
                    conflict_org = conn.execute(
                        "SELECT id FROM orgs WHERE name = ? COLLATE NOCASE",
                        (new_clean,),
                    ).fetchone()
                    if conflict_org:
                        raise ValueError(f"Organization '{new_clean}' already exists.")
                    conflict_user = conn.execute(
                        "SELECT id FROM users WHERE username = ? COLLATE NOCASE",
                        (new_clean,),
                    ).fetchone()
                    if conflict_user:
                        raise ValueError(f"Username '{new_clean}' is already taken.")

                gh_org_cur = str(org_row["github_org"] or "")
                if new_github_org is not None:
                    gh_org_next = new_github_org.strip()
                elif gh_org_cur.lower() == canonical_old.lower():
                    gh_org_next = new_clean
                else:
                    gh_org_next = gh_org_cur

                display_next = (
                    new_clean
                    if str(org_row["display_name"] or "").strip().lower() == canonical_old.lower()
                    else str(org_row["display_name"] or new_clean)
                )

                conn.execute(
                    "UPDATE orgs SET name = ?, display_name = ?, github_org = ? WHERE id = ?",
                    (new_clean, display_next, gh_org_next, org_row["id"]),
                )
                conn.execute(
                    "UPDATE repos SET owner = ? WHERE owner = ? COLLATE NOCASE",
                    (new_clean, canonical_old),
                )
                # Reclaim any old redirect that used new_clean as its source, flatten existing chains, and add new redirect
                conn.execute("DELETE FROM org_redirects WHERE old_name = ? COLLATE NOCASE", (new_clean,))
                conn.execute(
                    "UPDATE org_redirects SET new_name = ? WHERE new_name = ? COLLATE NOCASE",
                    (new_clean, canonical_old),
                )
                if canonical_old.lower() != new_clean.lower():
                    conn.execute(
                        "INSERT OR REPLACE INTO org_redirects (old_name, new_name, created_at) VALUES (?, ?, ?)",
                        (canonical_old, new_clean, now),
                    )
                conn.commit()
                updated = conn.execute("SELECT * FROM orgs WHERE id = ?", (org_row["id"],)).fetchone()
                return dict(updated)
            finally:
                conn.close()

    # ---- Repositories ----

    def create_repo(
        self,
        owner: str,
        name: str,
        description: str = "",
        is_private: bool = False,
        default_branch: str = "main",
        github_url: str = "",
        sync_mode: str = "off",
        forked_from: str = "",
    ) -> dict[str, Any]:
        now = utcnow_iso()
        if sync_mode not in ("off", "pull", "bidirectional"):
            sync_mode = "off"
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(
                    """
                    INSERT INTO repos (
                        owner, name, description, is_private, default_branch,
                        github_url, sync_mode, last_synced_at, last_sync_status, last_sync_error,
                        forked_from, fork_count, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, '', '', '', ?, 0, ?)
                    """,
                    (owner, name, description, 1 if is_private else 0, default_branch, github_url, sync_mode, forked_from, now),
                )
                conn.commit()
                row = conn.execute("SELECT * FROM repos WHERE id = ?", (cur.lastrowid,)).fetchone()
                return dict(row)
            finally:
                conn.close()

    def increment_fork_count(self, repo_id: int) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("UPDATE repos SET fork_count = fork_count + 1 WHERE id = ?", (repo_id,))
                conn.commit()
            finally:
                conn.close()

    # ---- Stars ----

    def toggle_star(self, user_id: int, repo_id: int) -> tuple[bool, int]:
        """Toggle star for (user_id, repo_id). Returns (is_starred_now, total_star_count)."""
        with self._lock:
            conn = self._connect()
            try:
                existing = conn.execute(
                    "SELECT 1 FROM stars WHERE user_id = ? AND repo_id = ?",
                    (user_id, repo_id),
                ).fetchone()
                if existing:
                    conn.execute("DELETE FROM stars WHERE user_id = ? AND repo_id = ?", (user_id, repo_id))
                    starred = False
                else:
                    conn.execute(
                        "INSERT INTO stars (user_id, repo_id, created_at) VALUES (?, ?, ?)",
                        (user_id, repo_id, utcnow_iso()),
                    )
                    starred = True
                conn.commit()
                row = conn.execute("SELECT COUNT(*) AS c FROM stars WHERE repo_id = ?", (repo_id,)).fetchone()
                return starred, int(row["c"]) if row else 0
            finally:
                conn.close()

    def count_stars(self, repo_id: int) -> int:
        row = self._fetchone("SELECT COUNT(*) AS c FROM stars WHERE repo_id = ?", (repo_id,))
        return int(row["c"]) if row else 0

    def is_starred(self, user_id: int | None, repo_id: int) -> bool:
        if not user_id:
            return False
        row = self._fetchone("SELECT 1 AS ok FROM stars WHERE user_id = ? AND repo_id = ?", (user_id, repo_id))
        return row is not None

    def star_counts_map(self) -> dict[int, int]:
        rows = self._fetchall("SELECT repo_id, COUNT(*) AS c FROM stars GROUP BY repo_id")
        return {int(r["repo_id"]): int(r["c"]) for r in rows}

    def list_starred_repos(self, user_id: int, include_private: bool = False) -> list[dict[str, Any]]:
        vis_clause = "" if include_private else "AND r.is_private = 0"
        return self._fetchall(
            f"""
            SELECT r.* FROM stars s
            JOIN repos r ON r.id = s.repo_id
            WHERE s.user_id = ? {vis_clause}
            ORDER BY s.created_at DESC, r.id DESC
            """,
            (user_id,),
        )

    # ---- Pinned Repositories ----

    def list_pinned_repos(self, user_id: int, include_private: bool = False) -> list[dict[str, Any]]:
        vis_clause = "" if include_private else "AND r.is_private = 0"
        return self._fetchall(
            f"""
            SELECT r.* FROM pinned_repos p
            JOIN repos r ON r.id = p.repo_id
            WHERE p.user_id = ? {vis_clause}
            ORDER BY p.position ASC, r.id ASC
            """,
            (user_id,),
        )

    def set_pinned_repos(self, user_id: int, repo_ids: list[int]) -> list[int]:
        deduped: list[int] = []
        seen: set[int] = set()
        for rid in repo_ids:
            try:
                ival = int(rid)
            except (TypeError, ValueError):
                continue
            if ival not in seen:
                seen.add(ival)
                deduped.append(ival)
            if len(deduped) >= 6:
                break
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("DELETE FROM pinned_repos WHERE user_id = ?", (user_id,))
                for pos, rid in enumerate(deduped):
                    conn.execute(
                        "INSERT OR IGNORE INTO pinned_repos (user_id, repo_id, position) VALUES (?, ?, ?)",
                        (user_id, rid, pos),
                    )
                conn.commit()
                return deduped
            finally:
                conn.close()

    # ---- Follows (Orgs & Users) ----

    def follow_org(self, user_id: int, org_id: int) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "INSERT OR IGNORE INTO org_follows (user_id, org_id, created_at) VALUES (?, ?, ?)",
                    (user_id, org_id, utcnow_iso()),
                )
                conn.commit()
            finally:
                conn.close()

    def toggle_org_follow(self, user_id: int, org_id: int) -> tuple[bool, int]:
        with self._lock:
            conn = self._connect()
            try:
                existing = conn.execute(
                    "SELECT 1 FROM org_follows WHERE user_id = ? AND org_id = ?",
                    (user_id, org_id),
                ).fetchone()
                if existing:
                    conn.execute("DELETE FROM org_follows WHERE user_id = ? AND org_id = ?", (user_id, org_id))
                    following = False
                else:
                    conn.execute(
                        "INSERT INTO org_follows (user_id, org_id, created_at) VALUES (?, ?, ?)",
                        (user_id, org_id, utcnow_iso()),
                    )
                    following = True
                conn.commit()
                row = conn.execute("SELECT COUNT(*) AS c FROM org_follows WHERE org_id = ?", (org_id,)).fetchone()
                return following, int(row["c"]) if row else 0
            finally:
                conn.close()

    def is_following_org(self, user_id: int | None, org_id: int) -> bool:
        if not user_id:
            return False
        row = self._fetchone(
            "SELECT 1 AS ok FROM org_follows WHERE user_id = ? AND org_id = ?",
            (user_id, org_id),
        )
        return row is not None

    def count_org_followers(self, org_id: int) -> int:
        row = self._fetchone("SELECT COUNT(*) AS c FROM org_follows WHERE org_id = ?", (org_id,))
        return int(row["c"]) if row else 0

    def list_followed_orgs(self, user_id: int, include_private_counts: bool = False) -> list[dict[str, Any]]:
        orgs = self._fetchall(
            """
            SELECT o.* FROM org_follows f
            JOIN orgs o ON o.id = f.org_id
            WHERE f.user_id = ?
            ORDER BY o.name ASC
            """,
            (user_id,),
        )
        for o in orgs:
            o["repo_count"] = self.count_org_repos(o["name"], include_private=include_private_counts)
        return orgs

    def toggle_user_follow(self, follower_id: int, following_id: int) -> tuple[bool, int]:
        if follower_id == following_id:
            return False, self.count_user_followers(following_id)
        with self._lock:
            conn = self._connect()
            try:
                existing = conn.execute(
                    "SELECT 1 FROM user_follows WHERE follower_id = ? AND following_id = ?",
                    (follower_id, following_id),
                ).fetchone()
                if existing:
                    conn.execute(
                        "DELETE FROM user_follows WHERE follower_id = ? AND following_id = ?",
                        (follower_id, following_id),
                    )
                    following = False
                else:
                    conn.execute(
                        "INSERT INTO user_follows (follower_id, following_id, created_at) VALUES (?, ?, ?)",
                        (follower_id, following_id, utcnow_iso()),
                    )
                    following = True
                conn.commit()
                row = conn.execute(
                    "SELECT COUNT(*) AS c FROM user_follows WHERE following_id = ?",
                    (following_id,),
                ).fetchone()
                return following, int(row["c"]) if row else 0
            finally:
                conn.close()

    def is_following_user(self, follower_id: int | None, following_id: int) -> bool:
        if not follower_id or follower_id == following_id:
            return False
        row = self._fetchone(
            "SELECT 1 AS ok FROM user_follows WHERE follower_id = ? AND following_id = ?",
            (follower_id, following_id),
        )
        return row is not None

    def count_user_followers(self, user_id: int) -> int:
        row = self._fetchone("SELECT COUNT(*) AS c FROM user_follows WHERE following_id = ?", (user_id,))
        return int(row["c"]) if row else 0

    def count_user_following(self, user_id: int) -> int:
        row = self._fetchone("SELECT COUNT(*) AS c FROM user_follows WHERE follower_id = ?", (user_id,))
        return int(row["c"]) if row else 0

    # ---- Monthly Repo of the Month Votes ----

    def cast_monthly_vote(self, month: str, user_id: int, repo_id: int) -> None:
        now = utcnow_iso()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    """
                    INSERT INTO monthly_votes (month, user_id, repo_id, created_at)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT(month, user_id) DO UPDATE SET
                        repo_id = excluded.repo_id,
                        created_at = excluded.created_at
                    """,
                    (month, user_id, repo_id, now),
                )
                conn.commit()
            finally:
                conn.close()

    def get_user_monthly_vote(self, month: str, user_id: int | None) -> int | None:
        if not user_id:
            return None
        row = self._fetchone(
            "SELECT repo_id FROM monthly_votes WHERE month = ? AND user_id = ?",
            (month, user_id),
        )
        return int(row["repo_id"]) if row else None

    def get_monthly_vote_counts(self, month: str) -> dict[int, int]:
        rows = self._fetchall(
            "SELECT repo_id, COUNT(*) AS c FROM monthly_votes WHERE month = ? GROUP BY repo_id",
            (month,),
        )
        return {int(r["repo_id"]): int(r["c"]) for r in rows}

    def get_past_monthly_winners(self, current_month: str) -> list[dict[str, Any]]:
        rows = self._fetchall(
            """
            SELECT mv.month, r.id AS repo_id, r.owner, r.name, r.description, COUNT(*) AS votes
            FROM monthly_votes mv
            JOIN repos r ON r.id = mv.repo_id
            WHERE mv.month < ? AND r.is_private = 0
            GROUP BY mv.month, r.id
            ORDER BY mv.month DESC, votes DESC, r.id ASC
            """,
            (current_month,),
        )
        winners: list[dict[str, Any]] = []
        seen_months: set[str] = set()
        for r in rows:
            m = r["month"]
            if m in seen_months:
                continue
            seen_months.add(m)
            winners.append(r)
        return winners

    def get_repo(self, owner: str, name: str) -> dict[str, Any] | None:
        return self._fetchone(
            "SELECT * FROM repos WHERE owner = ? COLLATE NOCASE AND name = ? COLLATE NOCASE",
            (owner, name),
        )

    def get_repo_by_id(self, repo_id: int) -> dict[str, Any] | None:
        return self._fetchone("SELECT * FROM repos WHERE id = ?", (repo_id,))

    def update_repo_default_branch(self, repo_id: int, default_branch: str) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("UPDATE repos SET default_branch = ? WHERE id = ?", (default_branch, repo_id))
                conn.commit()
            finally:
                conn.close()

    def update_repo(
        self,
        repo_id: int,
        *,
        description: str | None = None,
        is_private: bool | None = None,
        default_branch: str | None = None,
        github_url: str | None = None,
        sync_mode: str | None = None,
    ) -> dict[str, Any] | None:
        sets: list[str] = []
        params: list[Any] = []
        if description is not None:
            sets.append("description = ?")
            params.append(description)
        if is_private is not None:
            sets.append("is_private = ?")
            params.append(1 if is_private else 0)
        if default_branch is not None:
            sets.append("default_branch = ?")
            params.append(default_branch)
        if github_url is not None:
            sets.append("github_url = ?")
            params.append(github_url)
        if sync_mode is not None and sync_mode in ("off", "pull", "bidirectional"):
            sets.append("sync_mode = ?")
            params.append(sync_mode)
        if not sets:
            return self._fetchone("SELECT * FROM repos WHERE id = ?", (repo_id,))
        params.append(repo_id)
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(f"UPDATE repos SET {', '.join(sets)} WHERE id = ?", tuple(params))
                conn.commit()
                row = conn.execute("SELECT * FROM repos WHERE id = ?", (repo_id,)).fetchone()
                return dict(row) if row else None
            finally:
                conn.close()

    def update_repo_sync_status(
        self,
        repo_id: int,
        status: str,
        error: str = "",
        synced_at: str | None = None,
    ) -> None:
        ts = synced_at if synced_at is not None else utcnow_iso()
        with self._lock:
            conn = self._connect()
            try:
                conn.execute(
                    "UPDATE repos SET last_synced_at = ?, last_sync_status = ?, last_sync_error = ? WHERE id = ?",
                    (ts, status, error, repo_id),
                )
                conn.commit()
            finally:
                conn.close()

    def delete_repo(self, repo_id: int) -> bool:
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute("DELETE FROM repos WHERE id = ?", (repo_id,))
                conn.commit()
                return cur.rowcount > 0
            finally:
                conn.close()

    def list_synced_repos(self) -> list[dict[str, Any]]:
        return self._fetchall(
            "SELECT * FROM repos WHERE sync_mode IN ('pull', 'bidirectional') AND github_url != '' ORDER BY owner, name"
        )

    def find_repos_by_github(self, full_name: str = "", clone_url: str = "") -> list[dict[str, Any]]:
        """Find repos matching a GitHub full_name (org/repo) or clone_url."""
        all_repos = self._fetchall("SELECT * FROM repos WHERE github_url != ''")
        matches: list[dict[str, Any]] = []
        fn_norm = full_name.strip().strip("/").lower()
        url_norm = clone_url.strip().rstrip("/").removesuffix(".git").lower()
        for r in all_repos:
            gh = (r.get("github_url") or "").strip().rstrip("/").removesuffix(".git").lower()
            if not gh:
                continue
            if url_norm and gh == url_norm:
                matches.append(r)
                continue
            if fn_norm and (gh.endswith(f"/{fn_norm}") or f"{r['owner']}/{r['name']}".lower() == fn_norm):
                matches.append(r)
        return matches

    def list_repos(
        self,
        owner: str | None = None,
        include_private: bool = False,
        query: str = "",
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if owner:
            clauses.append("owner = ? COLLATE NOCASE")
            params.append(owner)
        if not include_private:
            clauses.append("is_private = 0")
        if query:
            clauses.append("(name LIKE ? OR description LIKE ? OR owner LIKE ?)")
            like = f"%{query}%"
            params.extend([like, like, like])
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        return self._fetchall(f"SELECT * FROM repos {where} ORDER BY created_at DESC, id DESC", tuple(params))

    # ---- Issues ----

    def create_issue(
        self,
        repo_id: int,
        title: str,
        body: str,
        author: str,
        labels: str = "",
    ) -> dict[str, Any]:
        now = utcnow_iso()
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute("SELECT COALESCE(MAX(number), 0) + 1 AS n FROM issues WHERE repo_id = ?", (repo_id,)).fetchone()
                number = int(row["n"])
                cur = conn.execute(
                    """
                    INSERT INTO issues (repo_id, number, title, body, state, author, labels, created_at)
                    VALUES (?, ?, ?, ?, 'open', ?, ?, ?)
                    """,
                    (repo_id, number, title, body, author, labels, now),
                )
                conn.commit()
                created = conn.execute("SELECT * FROM issues WHERE id = ?", (cur.lastrowid,)).fetchone()
                return dict(created)
            finally:
                conn.close()

    def list_issues(self, repo_id: int, state: str | None = None, label: str = "") -> list[dict[str, Any]]:
        if state in ("open", "closed"):
            rows = self._fetchall(
                "SELECT * FROM issues WHERE repo_id = ? AND state = ? ORDER BY number DESC",
                (repo_id, state),
            )
        else:
            rows = self._fetchall("SELECT * FROM issues WHERE repo_id = ? ORDER BY number DESC", (repo_id,))
        lbl = label.strip().lower()
        if lbl:
            rows = [
                r for r in rows
                if lbl in {x.strip().lower() for x in (r.get("labels") or "").split(",") if x.strip()}
            ]
        return rows

    def get_issue(self, repo_id: int, number: int) -> dict[str, Any] | None:
        return self._fetchone("SELECT * FROM issues WHERE repo_id = ? AND number = ?", (repo_id, number))

    def set_issue_state(self, issue_id: int, state: str) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("UPDATE issues SET state = ? WHERE id = ?", (state, issue_id))
                conn.commit()
            finally:
                conn.close()

    def set_issue_labels(self, issue_id: int, labels: str) -> None:
        clean = ", ".join(dict.fromkeys(x.strip() for x in labels.split(",") if x.strip()))
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("UPDATE issues SET labels = ? WHERE id = ?", (clean, issue_id))
                conn.commit()
            finally:
                conn.close()

    def add_issue_comment(self, issue_id: int, author: str, body: str) -> dict[str, Any]:
        now = utcnow_iso()
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(
                    "INSERT INTO issue_comments (issue_id, author, body, created_at) VALUES (?, ?, ?, ?)",
                    (issue_id, author, body, now),
                )
                conn.commit()
                row = conn.execute("SELECT * FROM issue_comments WHERE id = ?", (cur.lastrowid,)).fetchone()
                return dict(row)
            finally:
                conn.close()

    def list_issue_comments(self, issue_id: int) -> list[dict[str, Any]]:
        return self._fetchall("SELECT * FROM issue_comments WHERE issue_id = ? ORDER BY id ASC", (issue_id,))

    # ---- Pull Requests ----

    def create_pr(
        self,
        repo_id: int,
        title: str,
        body: str,
        head_branch: str,
        base_branch: str,
        author: str,
        labels: str = "",
    ) -> dict[str, Any]:
        now = utcnow_iso()
        clean_labels = ", ".join(dict.fromkeys(x.strip() for x in labels.split(",") if x.strip()))
        with self._lock:
            conn = self._connect()
            try:
                row = conn.execute(
                    "SELECT COALESCE(MAX(number), 0) + 1 AS n FROM pull_requests WHERE repo_id = ?",
                    (repo_id,),
                ).fetchone()
                number = int(row["n"])
                cur = conn.execute(
                    """
                    INSERT INTO pull_requests (repo_id, number, title, body, head_branch, base_branch, state, author, labels, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, 'open', ?, ?, ?)
                    """,
                    (repo_id, number, title, body, head_branch, base_branch, author, clean_labels, now),
                )
                conn.commit()
                created = conn.execute("SELECT * FROM pull_requests WHERE id = ?", (cur.lastrowid,)).fetchone()
                return dict(created)
            finally:
                conn.close()

    def list_prs(self, repo_id: int, state: str | None = None, label: str = "") -> list[dict[str, Any]]:
        if state in ("open", "closed", "merged"):
            rows = self._fetchall(
                "SELECT * FROM pull_requests WHERE repo_id = ? AND state = ? ORDER BY number DESC",
                (repo_id, state),
            )
        else:
            rows = self._fetchall("SELECT * FROM pull_requests WHERE repo_id = ? ORDER BY number DESC", (repo_id,))
        lbl = label.strip().lower()
        if lbl:
            rows = [
                r for r in rows
                if lbl in {x.strip().lower() for x in (r.get("labels") or "").split(",") if x.strip()}
            ]
        return rows

    def get_pr(self, repo_id: int, number: int) -> dict[str, Any] | None:
        return self._fetchone("SELECT * FROM pull_requests WHERE repo_id = ? AND number = ?", (repo_id, number))

    def set_pr_state(self, pr_id: int, state: str) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("UPDATE pull_requests SET state = ? WHERE id = ?", (state, pr_id))
                conn.commit()
            finally:
                conn.close()

    def set_pr_labels(self, pr_id: int, labels: str) -> None:
        clean = ", ".join(dict.fromkeys(x.strip() for x in labels.split(",") if x.strip()))
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("UPDATE pull_requests SET labels = ? WHERE id = ?", (clean, pr_id))
                conn.commit()
            finally:
                conn.close()

    def add_pr_line_comment(
        self,
        pr_id: int,
        author_id: int | None,
        author: str,
        filepath: str,
        line_num: int,
        body: str,
    ) -> dict[str, Any]:
        now = utcnow_iso()
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(
                    """
                    INSERT INTO pr_line_comments (pr_id, author_id, author, filepath, line_num, body, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (pr_id, author_id, author, filepath, int(line_num), body, now),
                )
                conn.commit()
                row = conn.execute("SELECT * FROM pr_line_comments WHERE id = ?", (cur.lastrowid,)).fetchone()
                return dict(row)
            finally:
                conn.close()

    def list_pr_line_comments(self, pr_id: int) -> list[dict[str, Any]]:
        return self._fetchall(
            "SELECT * FROM pr_line_comments WHERE pr_id = ? ORDER BY filepath ASC, line_num ASC, id ASC",
            (pr_id,),
        )
