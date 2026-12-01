"""SQLite3 persistence layer for AchillesHub."""

from __future__ import annotations

import os
import sqlite3
import threading
from datetime import datetime, timezone
from typing import Any


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    email TEXT NOT NULL DEFAULT '',
    password_hash TEXT NOT NULL,
    is_admin INTEGER NOT NULL DEFAULT 0,
    bio TEXT NOT NULL DEFAULT '',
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
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS repos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner TEXT NOT NULL COLLATE NOCASE,
    name TEXT NOT NULL COLLATE NOCASE,
    description TEXT NOT NULL DEFAULT '',
    is_private INTEGER NOT NULL DEFAULT 0,
    default_branch TEXT NOT NULL DEFAULT 'main',
    created_at TEXT NOT NULL,
    UNIQUE(owner, name)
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
    created_at TEXT NOT NULL,
    UNIQUE(repo_id, number)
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

    def _init_db(self) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.executescript(SCHEMA_SQL)
                # Auto-seed AchillesOrg on first boot
                conn.execute(
                    """
                    INSERT OR IGNORE INTO orgs (name, display_name, description, created_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        "AchillesOrg",
                        "AchillesOrg",
                        "Home of the Achilles programming language ecosystem — AUPL, Kestral, SayLang, ACH-Cpp, AchillesPY, FirePot, DPL, AchSH, and KilnSH.",
                        utcnow_iso(),
                    ),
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

    # ---- Users ----

    def create_user(
        self,
        username: str,
        password_hash: str,
        email: str = "",
        is_admin: bool = False,
        bio: str = "",
    ) -> dict[str, Any]:
        now = utcnow_iso()
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(
                    """
                    INSERT INTO users (username, email, password_hash, is_admin, bio, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (username, email, password_hash, 1 if is_admin else 0, bio, now),
                )
                conn.commit()
                row = conn.execute("SELECT * FROM users WHERE id = ?", (cur.lastrowid,)).fetchone()
                return dict(row)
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

    def list_orgs(self) -> list[dict[str, Any]]:
        return self._fetchall("SELECT * FROM orgs ORDER BY name ASC")

    def create_org(self, name: str, display_name: str = "", description: str = "") -> dict[str, Any]:
        now = utcnow_iso()
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(
                    "INSERT INTO orgs (name, display_name, description, created_at) VALUES (?, ?, ?, ?)",
                    (name, display_name or name, description, now),
                )
                conn.commit()
                row = conn.execute("SELECT * FROM orgs WHERE id = ?", (cur.lastrowid,)).fetchone()
                return dict(row)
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
    ) -> dict[str, Any]:
        now = utcnow_iso()
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.execute(
                    """
                    INSERT INTO repos (owner, name, description, is_private, default_branch, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (owner, name, description, 1 if is_private else 0, default_branch, now),
                )
                conn.commit()
                row = conn.execute("SELECT * FROM repos WHERE id = ?", (cur.lastrowid,)).fetchone()
                return dict(row)
            finally:
                conn.close()

    def get_repo(self, owner: str, name: str) -> dict[str, Any] | None:
        return self._fetchone(
            "SELECT * FROM repos WHERE owner = ? COLLATE NOCASE AND name = ? COLLATE NOCASE",
            (owner, name),
        )

    def update_repo_default_branch(self, repo_id: int, default_branch: str) -> None:
        with self._lock:
            conn = self._connect()
            try:
                conn.execute("UPDATE repos SET default_branch = ? WHERE id = ?", (default_branch, repo_id))
                conn.commit()
            finally:
                conn.close()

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

    def list_issues(self, repo_id: int, state: str | None = None) -> list[dict[str, Any]]:
        if state in ("open", "closed"):
            return self._fetchall(
                "SELECT * FROM issues WHERE repo_id = ? AND state = ? ORDER BY number DESC",
                (repo_id, state),
            )
        return self._fetchall("SELECT * FROM issues WHERE repo_id = ? ORDER BY number DESC", (repo_id,))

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
    ) -> dict[str, Any]:
        now = utcnow_iso()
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
                    INSERT INTO pull_requests (repo_id, number, title, body, head_branch, base_branch, state, author, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, 'open', ?, ?)
                    """,
                    (repo_id, number, title, body, head_branch, base_branch, author, now),
                )
                conn.commit()
                created = conn.execute("SELECT * FROM pull_requests WHERE id = ?", (cur.lastrowid,)).fetchone()
                return dict(created)
            finally:
                conn.close()

    def list_prs(self, repo_id: int, state: str | None = None) -> list[dict[str, Any]]:
        if state in ("open", "closed", "merged"):
            return self._fetchall(
                "SELECT * FROM pull_requests WHERE repo_id = ? AND state = ? ORDER BY number DESC",
                (repo_id, state),
            )
        return self._fetchall("SELECT * FROM pull_requests WHERE repo_id = ? ORDER BY number DESC", (repo_id,))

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
