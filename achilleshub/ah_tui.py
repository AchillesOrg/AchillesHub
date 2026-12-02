"""Full terminal version of AchillesHub (web) — zero-dependency curses TUI."""

from __future__ import annotations

import curses
import locale
import os
import sys
import textwrap
import threading
import urllib.parse
import webbrowser
from typing import Any, Callable

# ---- Tabs & Sub-tabs ----

TOP_TABS: tuple[tuple[str, str, str], ...] = (
    ("1", "repos", "Repos"),
    ("2", "orgs", "Orgs"),
    ("3", "monthly", "Monthly"),
    ("4", "search", "Search"),
    ("5", "account", "Account"),
)

REPO_SUBTABS: tuple[tuple[str, str, str], ...] = (
    ("f", "files", "Files"),
    ("R", "readme", "README"),
    ("C", "commits", "Commits"),
    ("i", "issues", "Issues"),
    ("p", "prs", "PRs"),
    ("t", "releases", "Releases"),
)

SUBTAB_LOAD_ACTION: dict[str, str] = {
    "files": "load_repo_files",
    "readme": "load_repo_readme",
    "commits": "load_repo_commits",
    "issues": "load_repo_issues",
    "prs": "load_repo_prs",
    "releases": "load_repo_releases",
}

TAB_LOAD_ACTION: dict[str, str] = {
    "repos": "ensure_repos",
    "orgs": "ensure_orgs",
    "monthly": "ensure_monthly",
    "search": "ensure_search",
    "account": "ensure_account",
}

# ---- Color Pair IDs (Obsidian & Vermilion palette) ----

PAIR_HEADER = 1
PAIR_TAB_ACTIVE = 2
PAIR_TAB_INACTIVE = 3
PAIR_ACCENT = 4
PAIR_MUTED = 5
PAIR_DIFF_ADD = 6
PAIR_DIFF_DEL = 7
PAIR_DIFF_HUNK = 8
PAIR_BADGE_OPEN = 9
PAIR_BADGE_MERGED = 10
PAIR_SELECTED = 11
PAIR_EXPLAIN = 12
PAIR_BAR = 13
PAIR_FOOTER = 14
PAIR_MODAL_BORDER = 15

DYNAMIC_PAIR_START = 20


class Palette:
    """256-color Obsidian & Vermilion theme with graceful monochrome fallback."""

    def __init__(self) -> None:
        self.has_color = False
        self.is_256 = False

    def init(self) -> None:
        if not curses.has_colors():
            return
        try:
            curses.start_color()
            curses.use_default_colors()
        except curses.error:
            return
        self.has_color = True
        colors = getattr(curses, "COLORS", 8)
        self.is_256 = colors >= 256
        try:
            if self.is_256:
                # Obsidian (234/235/238) + Vermilion (202/208) + Crisp White (255/231)
                curses.init_pair(PAIR_HEADER, 255, 235)
                curses.init_pair(PAIR_TAB_ACTIVE, 231, 202)
                curses.init_pair(PAIR_TAB_INACTIVE, 248, 235)
                curses.init_pair(PAIR_ACCENT, 208, -1)
                curses.init_pair(PAIR_MUTED, 244, -1)
                curses.init_pair(PAIR_DIFF_ADD, 78, -1)
                curses.init_pair(PAIR_DIFF_DEL, 203, -1)
                curses.init_pair(PAIR_DIFF_HUNK, 81, -1)
                curses.init_pair(PAIR_BADGE_OPEN, 78, -1)
                curses.init_pair(PAIR_BADGE_MERGED, 141, -1)
                curses.init_pair(PAIR_SELECTED, 231, 238)
                curses.init_pair(PAIR_EXPLAIN, 221, -1)
                curses.init_pair(PAIR_BAR, 202, -1)
                curses.init_pair(PAIR_FOOTER, 250, 235)
                curses.init_pair(PAIR_MODAL_BORDER, 208, -1)
            else:
                curses.init_pair(PAIR_HEADER, curses.COLOR_WHITE, curses.COLOR_BLACK)
                curses.init_pair(PAIR_TAB_ACTIVE, curses.COLOR_WHITE, curses.COLOR_RED)
                curses.init_pair(PAIR_TAB_INACTIVE, curses.COLOR_WHITE, curses.COLOR_BLACK)
                curses.init_pair(PAIR_ACCENT, curses.COLOR_RED, -1)
                curses.init_pair(PAIR_MUTED, curses.COLOR_WHITE, -1)
                curses.init_pair(PAIR_DIFF_ADD, curses.COLOR_GREEN, -1)
                curses.init_pair(PAIR_DIFF_DEL, curses.COLOR_RED, -1)
                curses.init_pair(PAIR_DIFF_HUNK, curses.COLOR_CYAN, -1)
                curses.init_pair(PAIR_BADGE_OPEN, curses.COLOR_GREEN, -1)
                curses.init_pair(PAIR_BADGE_MERGED, curses.COLOR_MAGENTA, -1)
                curses.init_pair(PAIR_SELECTED, curses.COLOR_BLACK, curses.COLOR_WHITE)
                curses.init_pair(PAIR_EXPLAIN, curses.COLOR_YELLOW, -1)
                curses.init_pair(PAIR_BAR, curses.COLOR_RED, -1)
                curses.init_pair(PAIR_FOOTER, curses.COLOR_WHITE, curses.COLOR_BLACK)
                curses.init_pair(PAIR_MODAL_BORDER, curses.COLOR_RED, -1)
        except curses.error:
            self.has_color = False

    def attr(self, pair_id: int, extra: int = 0, mono_fallback: int = 0) -> int:
        if not self.has_color:
            return mono_fallback | extra
        return curses.color_pair(pair_id) | extra


# ---- Testable TUI State Machine ----


class TUIState:
    """Pure, TTY-independent state machine for the interactive `ah` terminal UI."""

    def __init__(
        self,
        host: str,
        token: str = "",
        repos: list[dict[str, Any]] | None = None,
        username: str = "",
    ) -> None:
        self.host = host.rstrip("/")
        self.token = token
        self.username = username
        self.is_admin: bool = False
        self.status_msg: str = ""

        # Top-level navigation
        self.active_tab: str = "repos"  # repos | orgs | monthly | search | account
        self.show_help: bool = False

        # [1] Repos list state
        self.repos: list[dict[str, Any]] = list(repos or [])
        self.repos_loaded: bool = repos is not None
        self.filter_text: str = ""
        self.owner_filter: str = ""
        self.mine_only: bool = False
        self.selected: int = 0
        self.mode: str = "repos"  # repos | filter | issues | repo_view
        self.issues_cache: dict[str, list[dict[str, Any]]] = {}

        # Full Repo View state
        self.current_repo: dict[str, Any] | None = None
        self.repo_subtab: str = "files"  # files | readme | commits | issues | prs | releases
        self.repo_ref: str = "main"
        self.repo_view_detail: str | None = None  # None | blob | diff | issue_detail | pr_detail
        self.detail_scroll: int = 0

        # Files & Blob Viewer
        self.tree_path: str = ""
        self.tree_entries: list[dict[str, Any]] = []
        self.tree_selected: int = 0
        self.readme_data: dict[str, Any] | None = None
        self.readme_scroll: int = 0
        self.blob_path: str = ""
        self.blob_data: dict[str, Any] | None = None
        self.explain_mode: bool = False

        # Commits & Diff Viewer
        self.repo_commits: list[dict[str, Any]] = []
        self.commits_selected: int = 0
        self.commit_detail: dict[str, Any] | None = None

        # Issues
        self.repo_issues: list[dict[str, Any]] = []
        self.issues_selected: int = 0
        self.issue_detail: dict[str, Any] | None = None

        # PRs
        self.repo_prs: list[dict[str, Any]] = []
        self.prs_selected: int = 0
        self.pr_detail: dict[str, Any] | None = None

        # Releases
        self.repo_releases: list[dict[str, Any]] = []
        self.releases_selected: int = 0

        # [2] Orgs tab
        self.orgs: list[dict[str, Any]] = []
        self.orgs_loaded: bool = False
        self.orgs_selected: int = 0

        # [3] Monthly tab
        self.monthly_month: str = ""
        self.monthly_total_votes: int = 0
        self.monthly_user_vote_repo_id: int | None = None
        self.monthly_repos: list[dict[str, Any]] = []
        self.monthly_loaded: bool = False
        self.monthly_selected: int = 0

        # [4] Search tab
        self.search_query: str = ""
        self.search_repos: list[dict[str, Any]] = []
        self.search_code: list[dict[str, Any]] = []
        self.search_selected: int = 0

    # ---- Repo filtering & selection helpers ----

    def filtered_repos(self) -> list[dict[str, Any]]:
        items = self.repos
        if self.owner_filter:
            of = self.owner_filter.lower()
            items = [r for r in items if str(r.get("owner", "")).lower() == of]
        if self.mine_only and self.username:
            un = self.username.lower()
            items = [r for r in items if str(r.get("owner", "")).lower() == un]
        q = self.filter_text.strip().lower()
        if not q:
            return items
        out: list[dict[str, Any]] = []
        for r in items:
            slug = f"{r.get('owner', '')}/{r.get('name', '')}".lower()
            desc = (r.get("description") or "").lower()
            langs = " ".join(str(l.get("name", "")).lower() for l in (r.get("languages") or []))
            if q in slug or q in desc or q in langs:
                out.append(r)
        return out

    def clamp_selection(self) -> None:
        items = self.filtered_repos()
        self.selected = 0 if not items else max(0, min(self.selected, len(items) - 1))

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

    def selected_org(self) -> dict[str, Any] | None:
        if not self.orgs:
            return None
        self.orgs_selected = max(0, min(self.orgs_selected, len(self.orgs) - 1))
        return self.orgs[self.orgs_selected]

    def selected_monthly_repo(self) -> dict[str, Any] | None:
        if not self.monthly_repos:
            return None
        self.monthly_selected = max(0, min(self.monthly_selected, len(self.monthly_repos) - 1))
        return self.monthly_repos[self.monthly_selected]

    def search_items(self) -> list[tuple[str, dict[str, Any]]]:
        items: list[tuple[str, dict[str, Any]]] = []
        for r in self.search_repos:
            items.append(("repo", r))
        for c in self.search_code:
            items.append(("code", c))
        return items

    def selected_search_item(self) -> tuple[str, dict[str, Any]] | None:
        items = self.search_items()
        if not items:
            return None
        self.search_selected = max(0, min(self.search_selected, len(items) - 1))
        return items[self.search_selected]

    def selected_tree_entry(self) -> dict[str, Any] | None:
        if not self.tree_entries:
            return None
        self.tree_selected = max(0, min(self.tree_selected, len(self.tree_entries) - 1))
        return self.tree_entries[self.tree_selected]

    def selected_commit(self) -> dict[str, Any] | None:
        if not self.repo_commits:
            return None
        self.commits_selected = max(0, min(self.commits_selected, len(self.repo_commits) - 1))
        return self.repo_commits[self.commits_selected]

    def selected_issue(self) -> dict[str, Any] | None:
        if not self.repo_issues:
            return None
        self.issues_selected = max(0, min(self.issues_selected, len(self.repo_issues) - 1))
        return self.repo_issues[self.issues_selected]

    def selected_pr(self) -> dict[str, Any] | None:
        if not self.repo_prs:
            return None
        self.prs_selected = max(0, min(self.prs_selected, len(self.repo_prs) - 1))
        return self.repo_prs[self.prs_selected]

    # ---- Repo View transitions ----

    def enter_repo_view(self, repo: dict[str, Any], subtab: str = "files") -> str:
        self.active_tab = "repos"
        self.mode = "repo_view"
        self.current_repo = dict(repo)
        self.repo_ref = str(repo.get("default_branch") or "main")
        self.repo_subtab = subtab
        self.repo_view_detail = None
        self.detail_scroll = 0
        self.tree_path = ""
        self.tree_entries = []
        self.tree_selected = 0
        self.readme_data = None
        self.readme_scroll = 0
        self.blob_path = ""
        self.blob_data = None
        self.explain_mode = False
        self.repo_commits = []
        self.commits_selected = 0
        self.commit_detail = None
        self.repo_issues = []
        self.issues_selected = 0
        self.issue_detail = None
        self.repo_prs = []
        self.prs_selected = 0
        self.pr_detail = None
        self.repo_releases = []
        self.releases_selected = 0
        return SUBTAB_LOAD_ACTION.get(subtab, "load_repo_files")

    def exit_repo_view(self) -> None:
        self.mode = "repos"
        self.repo_view_detail = None
        self.explain_mode = False
        self.detail_scroll = 0

    def switch_tab(self, tab: str) -> str:
        self.active_tab = tab
        if self.mode == "repo_view":
            self.exit_repo_view()
        elif self.mode in ("filter", "issues") and tab != "repos":
            self.mode = "repos"
        return TAB_LOAD_ACTION.get(tab, "refresh")

    def set_auth(self, token: str, username: str = "", is_admin: bool = False) -> None:
        self.token = token.strip()
        self.username = username.strip()
        self.is_admin = bool(is_admin)

    # ---- Key dispatcher ----

    def handle_key(self, ch: int) -> str | None:
        """Process a curses key code and return an action name or None."""
        if ch == curses.KEY_RESIZE:
            return None

        # Help overlay dismisses on any key
        if self.show_help:
            self.show_help = False
            return None

        # Live filter typing mode on Repos tab
        if self.active_tab == "repos" and self.mode == "filter":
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

        # Global ? Help overlay
        if ch == ord("?"):
            self.show_help = True
            return None

        # Global 1-5 top-level tab switching
        for key_ch, tab_id, _ in TOP_TABS:
            if ch == ord(key_ch):
                return self.switch_tab(tab_id)

        # Repo View mode (drilled into a repository)
        if self.active_tab == "repos" and self.mode == "repo_view":
            return self._handle_repo_view_key(ch)

        # Tab key cycles top-level tabs
        if ch == 9:  # Tab
            tab_ids = [t[1] for t in TOP_TABS]
            idx = tab_ids.index(self.active_tab) if self.active_tab in tab_ids else 0
            next_tab = tab_ids[(idx + 1) % len(tab_ids)]
            return self.switch_tab(next_tab)

        # Dispatch to active top-level tab
        if self.active_tab == "repos":
            return self._handle_repos_tab_key(ch)
        if self.active_tab == "orgs":
            return self._handle_orgs_tab_key(ch)
        if self.active_tab == "monthly":
            return self._handle_monthly_tab_key(ch)
        if self.active_tab == "search":
            return self._handle_search_tab_key(ch)
        if self.active_tab == "account":
            return self._handle_account_tab_key(ch)
        return None

    def _handle_repos_tab_key(self, ch: int) -> str | None:
        if ch in (ord("q"), ord("Q")):
            if self.mode == "issues":
                self.mode = "repos"
                return None
            return "quit"
        if ch == 27:  # Esc
            if self.mode == "issues":
                self.mode = "repos"
            elif self.filter_text or self.owner_filter:
                self.filter_text = ""
                self.owner_filter = ""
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
        if ch == curses.KEY_NPAGE:
            self.move(10)
            return None
        if ch == curses.KEY_PPAGE:
            self.move(-10)
            return None
        if ch == ord("/"):
            self.mode = "filter"
            return None
        if ch == ord("m"):
            if not self.username:
                self.mine_only = False
                self.status_msg = "Sign in (tab [5]) to filter to your repositories."
            else:
                self.mine_only = not self.mine_only
                self.owner_filter = ""
                self.clamp_selection()
                self.status_msg = "Showing: My repositories" if self.mine_only else "Showing: All repositories"
            return None
        if ch in (10, 13):  # Enter -> Full Repo View
            repo = self.selected_repo()
            if repo:
                return self.enter_repo_view(repo, subtab="files")
            return None
        if ch == ord("r"):
            return "refresh"
        if ch == ord("c"):
            return "clone"
        if ch == ord("o"):
            return "open"
        if ch == ord("s"):
            return "star_repo"
        if ch == ord("F"):
            return "fork_repo"
        if ch == ord("S"):
            return "sync_repo"
        if ch == ord("N"):
            return "create_repo"
        if ch == ord("i"):
            if self.mode == "issues":
                self.mode = "repos"
                return None
            self.mode = "issues"
            return "load_issues"
        return None

    def _handle_repo_view_key(self, ch: int) -> str | None:
        # Detail overlay inside Repo View (blob viewer, diff viewer, issue detail, PR detail)
        if self.repo_view_detail is not None:
            if ch in (27, ord("b"), ord("q")):
                self.repo_view_detail = None
                self.detail_scroll = 0
                return None
            if ch in (ord("j"), curses.KEY_DOWN):
                self.detail_scroll += 1
                return None
            if ch in (ord("k"), curses.KEY_UP):
                self.detail_scroll = max(0, self.detail_scroll - 1)
                return None
            if ch in (curses.KEY_NPAGE, ord(" ")):
                self.detail_scroll += 15
                return None
            if ch == curses.KEY_PPAGE:
                self.detail_scroll = max(0, self.detail_scroll - 15)
                return None
            if ch == ord("g"):
                self.detail_scroll = 0
                return None
            if self.repo_view_detail == "blob" and ch == ord("e"):
                self.explain_mode = not self.explain_mode
                self.detail_scroll = 0
                self.status_msg = "Explain Mode: ON (offline analysis)" if self.explain_mode else "Explain Mode: OFF (source view)"
                return None
            if self.repo_view_detail == "issue_detail":
                if ch == ord("a"):
                    return "comment_issue"
                if ch == ord("x"):
                    return "toggle_issue_state"
            if self.repo_view_detail == "pr_detail":
                if ch == ord("M"):
                    return "merge_pr"
            return None

        # Exiting Repo View or going up in file tree
        if ch in (27, ord("b")):
            if self.repo_subtab == "files" and self.tree_path:
                self._go_parent_dir()
                return "load_repo_files"
            self.exit_repo_view()
            return None
        if ch in (ord("q"), ord("Q")):
            self.exit_repo_view()
            return None

        # Sub-tab switching keys
        if ch == ord("f"):
            self.repo_subtab = "files"
            return "load_repo_files"
        if ch == ord("R"):
            self.repo_subtab = "readme"
            self.readme_scroll = 0
            return "load_repo_readme"
        if ch == ord("C"):
            self.repo_subtab = "commits"
            return "load_repo_commits"
        if ch == ord("i"):
            self.repo_subtab = "issues"
            return "load_repo_issues"
        if ch == ord("p"):
            self.repo_subtab = "prs"
            return "load_repo_prs"
        if ch == ord("t"):
            self.repo_subtab = "releases"
            return "load_repo_releases"
        if ch == 9:  # Tab cycles sub-tabs
            sub_ids = [s[1] for s in REPO_SUBTABS]
            idx = sub_ids.index(self.repo_subtab) if self.repo_subtab in sub_ids else 0
            self.repo_subtab = sub_ids[(idx + 1) % len(sub_ids)]
            return SUBTAB_LOAD_ACTION[self.repo_subtab]

        # Repo-level quick actions
        if ch == ord("o"):
            return "open_current_repo"
        if ch == ord("r"):
            return SUBTAB_LOAD_ACTION.get(self.repo_subtab, "load_repo_files")

        # Sub-tab specific navigation and actions
        if self.repo_subtab == "files":
            if ch in (ord("j"), curses.KEY_DOWN) and self.tree_entries:
                self.tree_selected = min(len(self.tree_entries) - 1, self.tree_selected + 1)
            elif ch in (ord("k"), curses.KEY_UP) and self.tree_entries:
                self.tree_selected = max(0, self.tree_selected - 1)
            elif ch in (curses.KEY_BACKSPACE, 127, 8):
                if self.tree_path:
                    self._go_parent_dir()
                    return "load_repo_files"
            elif ch in (10, 13):
                entry = self.selected_tree_entry()
                if entry:
                    if entry.get("type") == "tree":
                        self.tree_path = str(entry.get("path") or "")
                        self.tree_selected = 0
                        return "load_repo_files"
                    self.blob_path = str(entry.get("path") or "")
                    self.blob_data = None
                    self.explain_mode = False
                    self.detail_scroll = 0
                    self.repo_view_detail = "blob"
                    return "load_repo_blob"
            return None

        if self.repo_subtab == "readme":
            if ch in (ord("j"), curses.KEY_DOWN):
                self.readme_scroll += 1
            elif ch in (ord("k"), curses.KEY_UP):
                self.readme_scroll = max(0, self.readme_scroll - 1)
            elif ch in (curses.KEY_NPAGE, ord(" ")):
                self.readme_scroll += 15
            elif ch == curses.KEY_PPAGE:
                self.readme_scroll = max(0, self.readme_scroll - 15)
            elif ch == ord("g"):
                self.readme_scroll = 0
            return None

        if self.repo_subtab == "commits":
            if ch in (ord("j"), curses.KEY_DOWN) and self.repo_commits:
                self.commits_selected = min(len(self.repo_commits) - 1, self.commits_selected + 1)
            elif ch in (ord("k"), curses.KEY_UP) and self.repo_commits:
                self.commits_selected = max(0, self.commits_selected - 1)
            elif ch in (10, 13):
                if self.selected_commit():
                    self.commit_detail = None
                    self.detail_scroll = 0
                    self.repo_view_detail = "diff"
                    return "load_commit_diff"
            return None

        if self.repo_subtab == "issues":
            if ch in (ord("j"), curses.KEY_DOWN) and self.repo_issues:
                self.issues_selected = min(len(self.repo_issues) - 1, self.issues_selected + 1)
            elif ch in (ord("k"), curses.KEY_UP) and self.repo_issues:
                self.issues_selected = max(0, self.issues_selected - 1)
            elif ch in (10, 13):
                if self.selected_issue():
                    self.issue_detail = None
                    self.detail_scroll = 0
                    self.repo_view_detail = "issue_detail"
                    return "load_issue_detail"
            elif ch == ord("n"):
                return "create_issue"
            elif ch == ord("a"):
                if self.selected_issue():
                    return "comment_issue"
            elif ch == ord("x"):
                if self.selected_issue():
                    return "toggle_issue_state"
            return None

        if self.repo_subtab == "prs":
            if ch in (ord("j"), curses.KEY_DOWN) and self.repo_prs:
                self.prs_selected = min(len(self.repo_prs) - 1, self.prs_selected + 1)
            elif ch in (ord("k"), curses.KEY_UP) and self.repo_prs:
                self.prs_selected = max(0, self.prs_selected - 1)
            elif ch in (10, 13):
                if self.selected_pr():
                    self.pr_detail = None
                    self.detail_scroll = 0
                    self.repo_view_detail = "pr_detail"
                    return "load_pr_detail"
            elif ch == ord("M"):
                if self.selected_pr():
                    return "merge_pr"
            return None

        if self.repo_subtab == "releases":
            if ch in (ord("j"), curses.KEY_DOWN) and self.repo_releases:
                self.releases_selected = min(len(self.repo_releases) - 1, self.releases_selected + 1)
            elif ch in (ord("k"), curses.KEY_UP) and self.repo_releases:
                self.releases_selected = max(0, self.releases_selected - 1)
            return None

        return None

    def _go_parent_dir(self) -> None:
        if "/" in self.tree_path:
            self.tree_path = self.tree_path.rsplit("/", 1)[0]
        else:
            self.tree_path = ""
        self.tree_selected = 0

    def _handle_orgs_tab_key(self, ch: int) -> str | None:
        if ch in (ord("q"), ord("Q")):
            return "quit"
        if ch in (ord("j"), curses.KEY_DOWN) and self.orgs:
            self.orgs_selected = min(len(self.orgs) - 1, self.orgs_selected + 1)
        elif ch in (ord("k"), curses.KEY_UP) and self.orgs:
            self.orgs_selected = max(0, self.orgs_selected - 1)
        elif ch in (10, 13):
            org = self.selected_org()
            if org:
                self.owner_filter = str(org.get("name") or "")
                self.mine_only = False
                self.filter_text = ""
                self.selected = 0
                self.active_tab = "repos"
                self.mode = "repos"
                self.status_msg = f"Filtered repos to org: {self.owner_filter}"
                return "ensure_repos"
        elif ch == ord("f"):
            return "follow_org"
        elif ch == ord("S"):
            return "sync_org"
        elif ch == ord("r"):
            return "load_orgs"
        return None

    def _handle_monthly_tab_key(self, ch: int) -> str | None:
        if ch in (ord("q"), ord("Q")):
            return "quit"
        if ch in (ord("j"), curses.KEY_DOWN) and self.monthly_repos:
            self.monthly_selected = min(len(self.monthly_repos) - 1, self.monthly_selected + 1)
        elif ch in (ord("k"), curses.KEY_UP) and self.monthly_repos:
            self.monthly_selected = max(0, self.monthly_selected - 1)
        elif ch == ord("v"):
            return "vote_monthly"
        elif ch in (10, 13):
            repo = self.selected_monthly_repo()
            if repo:
                return self.enter_repo_view(repo, subtab="files")
        elif ch == ord("r"):
            return "load_monthly"
        return None

    def _handle_search_tab_key(self, ch: int) -> str | None:
        if ch in (ord("q"), ord("Q")):
            return "quit"
        items = self.search_items()
        if ch == ord("/"):
            return "prompt_search"
        if ch in (ord("j"), curses.KEY_DOWN) and items:
            self.search_selected = min(len(items) - 1, self.search_selected + 1)
        elif ch in (ord("k"), curses.KEY_UP) and items:
            self.search_selected = max(0, self.search_selected - 1)
        elif ch in (10, 13):
            if not items:
                return "prompt_search"
            sel = self.selected_search_item()
            if sel:
                kind, data = sel
                if kind == "repo":
                    return self.enter_repo_view(data, subtab="files")
                # Code match -> open Repo View directly on matched file
                owner = str(data.get("owner") or "")
                repo_name = str(data.get("repo") or "")
                branch = str(data.get("branch") or "main")
                path = str(data.get("path") or "")
                stub = {"owner": owner, "name": repo_name, "default_branch": branch}
                self.enter_repo_view(stub, subtab="files")
                self.blob_path = path
                self.repo_view_detail = "blob"
                return "load_repo_blob"
        return None

    def _handle_account_tab_key(self, ch: int) -> str | None:
        if ch in (ord("q"), ord("Q")):
            return "quit"
        if ch == ord("L"):
            return "login"
        if ch == ord("X"):
            return "logout"
        if ch == ord("r"):
            return "load_account"
        return None


# ---- Low-level Curses Drawing Helpers ----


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


def _fmt_bytes(n: int) -> str:
    if n < 1024:
        return f"{n} B"
    if n < 1024 * 1024:
        return f"{n / 1024:.1f} KB"
    return f"{n / (1024 * 1024):.1f} MB"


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
        base_id = DYNAMIC_PAIR_START + len(color_cache) * 2
        if base_id + 1 >= getattr(curses, "COLOR_PAIRS", 64):
            return (0, 0)
        try:
            curses.init_pair(base_id, c256, -1)
            curses.init_pair(base_id + 1, -1, c256)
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


def _wrap_text(text: str, width: int) -> list[str]:
    if width < 10:
        width = 10
    out: list[str] = []
    for raw_line in text.splitlines() or [""]:
        if not raw_line:
            out.append("")
        else:
            out.extend(textwrap.wrap(raw_line, width=width, replace_whitespace=False, drop_whitespace=False) or [""])
    return out


# ---- View Renderers ----


def _draw_top_bar(stdscr: Any, state: TUIState, pal: Palette, w: int) -> None:
    _safe_addstr(stdscr, 0, 0, " " * max(0, w - 1), pal.attr(PAIR_HEADER, mono_fallback=curses.A_REVERSE))
    brand = " AchillesHub "
    _safe_addstr(stdscr, 0, 0, brand, pal.attr(PAIR_ACCENT, curses.A_BOLD, mono_fallback=curses.A_REVERSE | curses.A_BOLD))
    col = len(brand) + 1
    for key_ch, tab_id, label in TOP_TABS:
        pill = f" [{key_ch}] {label} "
        if col + len(pill) >= w - 14:
            break
        is_active = state.active_tab == tab_id
        attr = (
            pal.attr(PAIR_TAB_ACTIVE, curses.A_BOLD, mono_fallback=curses.A_REVERSE | curses.A_BOLD)
            if is_active
            else pal.attr(PAIR_TAB_INACTIVE, mono_fallback=curses.A_DIM)
        )
        _safe_addstr(stdscr, 0, col, pill, attr)
        col += len(pill) + 1

    right = f" @{state.username} | ? Help " if state.username else " anon | ? Help "
    if len(right) < w - col:
        _safe_addstr(stdscr, 0, w - len(right) - 1, right, pal.attr(PAIR_HEADER, curses.A_DIM, mono_fallback=curses.A_REVERSE))


def _draw_footer(stdscr: Any, state: TUIState, pal: Palette, h: int, w: int, spinner_msg: str = "") -> None:
    if state.active_tab == "repos" and state.mode == "filter":
        hint = " FILTER: type to search · Enter apply · Esc clear "
    elif state.active_tab == "repos" and state.mode == "repo_view":
        if state.repo_view_detail == "blob":
            ex = "ON" if state.explain_mode else "OFF"
            hint = f" j/k scroll · e Explain ({ex}) · Esc/b back · ? help "
        elif state.repo_view_detail == "diff":
            hint = " j/k scroll diff · Space/PgDn page · Esc/b back · ? help "
        elif state.repo_view_detail == "issue_detail":
            hint = " j/k scroll · a comment · x close/reopen · Esc/b back "
        elif state.repo_view_detail == "pr_detail":
            hint = " j/k scroll · M merge PR · Esc/b back "
        elif state.repo_subtab == "files":
            hint = " Enter open · Backspace up · f/R/C/i/p/t subtabs · Esc/b repos · ? help "
        elif state.repo_subtab == "issues":
            hint = " Enter view · n new · a comment · x close/reopen · Esc/b repos "
        elif state.repo_subtab == "prs":
            hint = " Enter view · M merge · f/R/C/i/p/t subtabs · Esc/b repos "
        else:
            hint = " j/k move · Enter open · f/R/C/i/p/t subtabs · Esc/b repos · ? help "
    elif state.active_tab == "repos":
        hint = " Enter open · j/k move · / filter · m mine · s star · F fork · c clone · S sync · N new · ? help · q quit "
    elif state.active_tab == "orgs":
        hint = " j/k move · Enter filter repos · f follow/unfollow · S sync org · r refresh · ? help · q quit "
    elif state.active_tab == "monthly":
        hint = " j/k move · v vote · Enter open repo · r refresh · ? help · q quit "
    elif state.active_tab == "search":
        hint = " / search repos & code · j/k move · Enter open match · ? help · q quit "
    else:
        hint = " L sign in · X sign out · r refresh · ? help · q quit "

    if spinner_msg:
        status_line = f" {spinner_msg}"
    elif state.status_msg:
        status_line = f" {state.status_msg}"
    else:
        status_line = f" {state.host}"

    _safe_addstr(stdscr, h - 2, 0, status_line.ljust(max(0, w - 1)), pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))
    _safe_addstr(stdscr, h - 1, 0, hint.ljust(max(0, w - 1)), pal.attr(PAIR_FOOTER, mono_fallback=curses.A_REVERSE))


def _draw_repos_tab(
    stdscr: Any,
    state: TUIState,
    pal: Palette,
    color_cache: dict[str, tuple[int, int]],
    h: int,
    w: int,
) -> None:
    body_top = 2
    body_h = max(1, h - 4)
    left_w = max(24, min(42, w // 3))
    right_x = left_w + 2
    right_w = max(16, w - right_x - 1)

    # Filter / scope sub-bar on row 1
    scope = "Mine" if state.mine_only else (f"Org: {state.owner_filter}" if state.owner_filter else "All")
    if state.mode == "filter":
        fbar = f" / {state.filter_text}_   [{scope}] "
        _safe_addstr(stdscr, 1, 0, fbar, pal.attr(PAIR_ACCENT, curses.A_BOLD, mono_fallback=curses.A_BOLD))
    else:
        ft = f"  Filter: {state.filter_text}" if state.filter_text else ""
        _safe_addstr(stdscr, 1, 1, f"Scope: {scope}{ft}", pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))

    items = state.filtered_repos()
    state.clamp_selection()

    # Vertical divider
    for row in range(body_top, h - 2):
        _safe_addstr(stdscr, row, left_w, "|", pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))

    # Left pane: repo list
    if not items:
        _safe_addstr(stdscr, body_top + 1, 2, "(no matching repositories)", pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))
    else:
        scroll = max(0, state.selected - body_h + 2)
        for idx in range(scroll, min(len(items), scroll + body_h)):
            r = items[idx]
            row = body_top + (idx - scroll)
            priv = "*" if r.get("is_private") else " "
            slug = f"{r.get('owner', '')}/{r.get('name', '')}"
            stars = int(r.get("star_count") or 0)
            star_str = f" ★{stars}" if stars else ""
            max_slug = max(8, left_w - len(star_str) - 4)
            line = f" {priv} {slug[:max_slug]}{star_str}"
            if idx == state.selected:
                _safe_addstr(
                    stdscr,
                    row,
                    0,
                    line.ljust(left_w),
                    pal.attr(PAIR_SELECTED, curses.A_BOLD, mono_fallback=curses.A_REVERSE | curses.A_BOLD),
                )
            else:
                _safe_addstr(stdscr, row, 0, line[:left_w])

    # Right pane: repo details or quick issues preview
    repo = state.selected_repo()
    if not repo:
        return
    slug = f"{repo.get('owner', '')}/{repo.get('name', '')}"
    y = body_top
    _safe_addstr(stdscr, y, right_x, slug, pal.attr(PAIR_ACCENT, curses.A_BOLD, mono_fallback=curses.A_BOLD))
    y += 1
    vis = "Private" if repo.get("is_private") else "Public"
    branch = str(repo.get("default_branch") or "main")
    stars = int(repo.get("star_count") or 0)
    forks = int(repo.get("fork_count") or 0)
    _safe_addstr(
        stdscr,
        y,
        right_x,
        f"{vis} · branch: {branch} · ★ {stars} · forks: {forks}",
        pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM),
    )
    y += 2

    if state.mode == "issues":
        _safe_addstr(stdscr, y, right_x, "Open Issues (press i or Esc to close):", curses.A_BOLD)
        y += 1
        issues = state.issues_cache.get(slug, [])
        if not issues:
            _safe_addstr(stdscr, y, right_x, "No open issues.", pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))
        else:
            for iss in issues:
                if y >= h - 3:
                    break
                line = f"#{iss.get('number')}  {iss.get('title', '')}  (@{iss.get('author', '')})"
                _safe_addstr(stdscr, y, right_x, line[:right_w])
                y += 1
        return

    desc = str(repo.get("description") or "").strip() or "No description."
    for dline in _wrap_text(desc, right_w)[:3]:
        if y >= h - 4:
            break
        _safe_addstr(stdscr, y, right_x, dline)
        y += 1
    y += 1

    clone_url = str(repo.get("clone_url") or f"{state.host}/{slug}.git")
    _safe_addstr(stdscr, y, right_x, f"Clone: {clone_url}"[:right_w], pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))
    y += 2

    if y < h - 4:
        _safe_addstr(stdscr, y, right_x, "Languages:", curses.A_BOLD)
        y += 1
        _draw_tui_lang_bar(stdscr, y, right_x, right_w, h - 3, repo.get("languages") or [], color_cache)


def _draw_repo_view(
    stdscr: Any,
    state: TUIState,
    pal: Palette,
    h: int,
    w: int,
) -> None:
    repo = state.current_repo or {}
    slug = f"{repo.get('owner', '')}/{repo.get('name', '')}"
    # Row 1: Repo header + sub-tabs
    prefix = f" <- {slug} ({state.repo_ref})  "
    _safe_addstr(stdscr, 1, 0, prefix, pal.attr(PAIR_ACCENT, curses.A_BOLD, mono_fallback=curses.A_BOLD))
    col = len(prefix)
    for key_ch, sub_id, label in REPO_SUBTABS:
        pill = f"[{key_ch}] {label}"
        if col + len(pill) >= w - 1:
            break
        is_act = state.repo_subtab == sub_id
        attr = (
            pal.attr(PAIR_TAB_ACTIVE, curses.A_BOLD, mono_fallback=curses.A_REVERSE | curses.A_BOLD)
            if is_act
            else pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM)
        )
        _safe_addstr(stdscr, 1, col, f" {pill} ", attr)
        col += len(pill) + 3

    _safe_addstr(stdscr, 2, 0, "-" * max(0, w - 1), pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))
    top = 3
    body_h = max(1, h - 5)

    # Detail overlays first
    if state.repo_view_detail == "blob":
        _draw_blob_viewer(stdscr, state, pal, top, body_h, w)
        return
    if state.repo_view_detail == "diff":
        _draw_diff_viewer(stdscr, state, pal, top, body_h, w)
        return
    if state.repo_view_detail == "issue_detail":
        _draw_issue_detail(stdscr, state, pal, top, body_h, w)
        return
    if state.repo_view_detail == "pr_detail":
        _draw_pr_detail(stdscr, state, pal, top, body_h, w)
        return

    # Sub-tab views
    if state.repo_subtab == "files":
        path_hdr = f" Path: /{state.tree_path}" if state.tree_path else " Path: / (root)"
        _safe_addstr(stdscr, top, 1, path_hdr, pal.attr(PAIR_MUTED, curses.A_BOLD, mono_fallback=curses.A_BOLD))
        list_top = top + 1
        list_h = max(1, body_h - 1)
        if not state.tree_entries:
            _safe_addstr(stdscr, list_top + 1, 2, "(empty directory)", pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))
            return
        state.tree_selected = max(0, min(state.tree_selected, len(state.tree_entries) - 1))
        scroll = max(0, state.tree_selected - list_h + 2)
        for idx in range(scroll, min(len(state.tree_entries), scroll + list_h)):
            e = state.tree_entries[idx]
            row = list_top + (idx - scroll)
            is_dir = e.get("type") == "tree"
            icon = "[DIR] " if is_dir else "      "
            name = str(e.get("name") or "") + ("/" if is_dir else "")
            size_s = "" if is_dir else _fmt_bytes(int(e.get("size") or 0))
            line = f"  {icon}{name:<44}  {size_s:>10}"
            if idx == state.tree_selected:
                _safe_addstr(stdscr, row, 0, line.ljust(max(0, w - 1)), pal.attr(PAIR_SELECTED, curses.A_BOLD, mono_fallback=curses.A_REVERSE))
            else:
                attr = pal.attr(PAIR_ACCENT, curses.A_BOLD) if is_dir else 0
                _safe_addstr(stdscr, row, 0, line, attr)
        return

    if state.repo_subtab == "readme":
        if not state.readme_data or not state.readme_data.get("content"):
            _safe_addstr(stdscr, top + 1, 2, "No README found in repository root.", pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))
            return
        _safe_addstr(stdscr, top, 2, f"README: {state.readme_data.get('name', 'README.md')}", pal.attr(PAIR_ACCENT, curses.A_BOLD, mono_fallback=curses.A_BOLD))
        lines = _wrap_text(str(state.readme_data.get("content") or ""), w - 4)
        max_scroll = max(0, len(lines) - (body_h - 1))
        state.readme_scroll = max(0, min(state.readme_scroll, max_scroll))
        for i in range(body_h - 1):
            li = state.readme_scroll + i
            if li >= len(lines):
                break
            line = lines[li]
            attr = pal.attr(PAIR_ACCENT, curses.A_BOLD) if line.startswith("#") else 0
            _safe_addstr(stdscr, top + 1 + i, 2, line, attr)
        return

    if state.repo_subtab == "commits":
        if not state.repo_commits:
            _safe_addstr(stdscr, top + 1, 2, "(no commits)", pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))
            return
        state.commits_selected = max(0, min(state.commits_selected, len(state.repo_commits) - 1))
        scroll = max(0, state.commits_selected - body_h + 2)
        for idx in range(scroll, min(len(state.repo_commits), scroll + body_h)):
            c = state.repo_commits[idx]
            row = top + (idx - scroll)
            sha = str(c.get("short_sha") or str(c.get("sha") or "")[:7])
            subj = str(c.get("subject") or "")
            author = str(c.get("author") or "")
            date = str(c.get("date") or "")[:10]
            line = f"  {sha}  {subj[:max(12, w - 42)]}  ({author}, {date})"
            if idx == state.commits_selected:
                _safe_addstr(stdscr, row, 0, line.ljust(max(0, w - 1)), pal.attr(PAIR_SELECTED, curses.A_BOLD, mono_fallback=curses.A_REVERSE))
            else:
                _safe_addstr(stdscr, row, 2, sha, pal.attr(PAIR_ACCENT, curses.A_BOLD))
                _safe_addstr(stdscr, row, 2 + len(sha), f"  {subj[:max(12, w - 42)]}  ({author}, {date})")
        return

    if state.repo_subtab == "issues":
        if not state.repo_issues:
            _safe_addstr(stdscr, top + 1, 2, "No issues yet. Press 'n' to create one.", pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))
            return
        state.issues_selected = max(0, min(state.issues_selected, len(state.repo_issues) - 1))
        scroll = max(0, state.issues_selected - body_h + 2)
        for idx in range(scroll, min(len(state.repo_issues), scroll + body_h)):
            iss = state.repo_issues[idx]
            row = top + (idx - scroll)
            st = str(iss.get("state") or "open").upper()
            badge = f"[{st:6}]"
            line = f"  {badge} #{iss.get('number')}  {iss.get('title', '')}  (@{iss.get('author', '')})"
            if idx == state.issues_selected:
                _safe_addstr(stdscr, row, 0, line.ljust(max(0, w - 1)), pal.attr(PAIR_SELECTED, curses.A_BOLD, mono_fallback=curses.A_REVERSE))
            else:
                b_attr = pal.attr(PAIR_BADGE_OPEN, curses.A_BOLD) if st == "OPEN" else pal.attr(PAIR_BADGE_MERGED, curses.A_BOLD)
                _safe_addstr(stdscr, row, 2, badge, b_attr)
                _safe_addstr(stdscr, row, 2 + len(badge), f" #{iss.get('number')}  {iss.get('title', '')}  (@{iss.get('author', '')})")
        return

    if state.repo_subtab == "prs":
        if not state.repo_prs:
            _safe_addstr(stdscr, top + 1, 2, "No pull requests.", pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))
            return
        state.prs_selected = max(0, min(state.prs_selected, len(state.repo_prs) - 1))
        scroll = max(0, state.prs_selected - body_h + 2)
        for idx in range(scroll, min(len(state.repo_prs), scroll + body_h)):
            pr = state.repo_prs[idx]
            row = top + (idx - scroll)
            st = str(pr.get("state") or "open").upper()
            badge = f"[{st:6}]"
            branches = f"{pr.get('head_branch', '')} -> {pr.get('base_branch', '')}"
            line = f"  {badge} !{pr.get('number')}  {pr.get('title', '')}  ({branches})"
            if idx == state.prs_selected:
                _safe_addstr(stdscr, row, 0, line.ljust(max(0, w - 1)), pal.attr(PAIR_SELECTED, curses.A_BOLD, mono_fallback=curses.A_REVERSE))
            else:
                b_attr = pal.attr(PAIR_BADGE_OPEN, curses.A_BOLD) if st == "OPEN" else pal.attr(PAIR_BADGE_MERGED, curses.A_BOLD)
                _safe_addstr(stdscr, row, 2, badge, b_attr)
                _safe_addstr(stdscr, row, 2 + len(badge), f" !{pr.get('number')}  {pr.get('title', '')}  ({branches})")
        return

    if state.repo_subtab == "releases":
        if not state.repo_releases:
            _safe_addstr(stdscr, top + 1, 2, "No tags or releases found.", pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))
            return
        state.releases_selected = max(0, min(state.releases_selected, len(state.repo_releases) - 1))
        scroll = max(0, state.releases_selected - body_h + 2)
        for idx in range(scroll, min(len(state.repo_releases), scroll + body_h)):
            rel = state.repo_releases[idx]
            row = top + (idx - scroll)
            name = str(rel.get("name") or "")
            sha = str(rel.get("short_sha") or str(rel.get("sha") or "")[:7])
            date = str(rel.get("date") or "")[:10]
            subj = str(rel.get("subject") or rel.get("message") or "")
            line = f"  {name:<16}  {sha}  {date}  {subj}"
            if idx == state.releases_selected:
                _safe_addstr(stdscr, row, 0, line.ljust(max(0, w - 1)), pal.attr(PAIR_SELECTED, curses.A_BOLD, mono_fallback=curses.A_REVERSE))
            else:
                _safe_addstr(stdscr, row, 2, f"{name:<16}", pal.attr(PAIR_ACCENT, curses.A_BOLD))
                _safe_addstr(stdscr, row, 20, f"{sha}  {date}  {subj}")


def _draw_blob_viewer(stdscr: Any, state: TUIState, pal: Palette, top: int, body_h: int, w: int) -> None:
    blob = state.blob_data
    if not blob:
        _safe_addstr(stdscr, top + 1, 2, "Loading file...", pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))
        return
    lang = str(blob.get("language") or "Text")
    size_s = _fmt_bytes(int(blob.get("size") or 0))
    mode_tag = " [EXPLAIN MODE]" if state.explain_mode else " [SOURCE]"
    hdr = f" File: {state.blob_path} · {lang} · {size_s}{mode_tag}"
    _safe_addstr(stdscr, top, 1, hdr, pal.attr(PAIR_ACCENT, curses.A_BOLD, mono_fallback=curses.A_BOLD))

    if blob.get("is_binary"):
        _safe_addstr(stdscr, top + 2, 2, "(Binary file — preview not available in terminal)", pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))
        return

    view_h = max(1, body_h - 1)
    if state.explain_mode:
        explain = blob.get("explain") or {}
        render_rows: list[tuple[str, int]] = []
        summary = str(explain.get("summary") or "No offline explanation available.")
        for sline in _wrap_text(f"Summary: {summary}", w - 4):
            render_rows.append((sline, pal.attr(PAIR_EXPLAIN, curses.A_BOLD, mono_fallback=curses.A_BOLD)))
        syms = explain.get("symbols") or []
        if syms:
            render_rows.append((f"Symbols: {', '.join(str(s) for s in syms[:16])}", pal.attr(PAIR_ACCENT)))
        render_rows.append(("", 0))
        for item in explain.get("lines") or []:
            ln = item.get("line", "")
            kind = str(item.get("kind") or "stmt").upper()
            code = str(item.get("code") or "")
            note = str(item.get("explanation") or "")
            render_rows.append((f"L{ln:<4} [{kind:<9}] {code}", curses.A_BOLD))
            for nline in _wrap_text(f"       -> {note}", w - 4):
                render_rows.append((nline, pal.attr(PAIR_EXPLAIN, mono_fallback=curses.A_DIM)))
        max_scroll = max(0, len(render_rows) - view_h)
        state.detail_scroll = max(0, min(state.detail_scroll, max_scroll))
        for i in range(view_h):
            ri = state.detail_scroll + i
            if ri >= len(render_rows):
                break
            txt, attr = render_rows[ri]
            _safe_addstr(stdscr, top + 1 + i, 2, txt, attr)
        return

    code_lines = str(blob.get("content") or "").splitlines()
    max_scroll = max(0, len(code_lines) - view_h)
    state.detail_scroll = max(0, min(state.detail_scroll, max_scroll))
    num_w = max(3, len(str(len(code_lines))))
    for i in range(view_h):
        li = state.detail_scroll + i
        if li >= len(code_lines):
            break
        lnum = f"{li + 1:>{num_w}} | "
        _safe_addstr(stdscr, top + 1 + i, 1, lnum, pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))
        _safe_addstr(stdscr, top + 1 + i, 1 + len(lnum), code_lines[li].replace("\t", "    "))


def _draw_diff_viewer(stdscr: Any, state: TUIState, pal: Palette, top: int, body_h: int, w: int) -> None:
    detail = state.commit_detail
    if not detail:
        _safe_addstr(stdscr, top + 1, 2, "Loading commit diff...", pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))
        return
    c = detail.get("commit") or {}
    diff_text = str(detail.get("diff") or "")
    hdr = f" Commit {c.get('short_sha', '')}: {c.get('subject', '')}  (@{c.get('author', '')}, {str(c.get('date', ''))[:10]})"
    _safe_addstr(stdscr, top, 1, hdr, pal.attr(PAIR_ACCENT, curses.A_BOLD, mono_fallback=curses.A_BOLD))
    lines = diff_text.splitlines() or ["(empty diff)"]
    view_h = max(1, body_h - 1)
    max_scroll = max(0, len(lines) - view_h)
    state.detail_scroll = max(0, min(state.detail_scroll, max_scroll))
    for i in range(view_h):
        li = state.detail_scroll + i
        if li >= len(lines):
            break
        line = lines[li].replace("\t", "    ")
        if line.startswith("@@"):
            attr = pal.attr(PAIR_DIFF_HUNK, curses.A_BOLD, mono_fallback=curses.A_BOLD)
        elif line.startswith("+") and not line.startswith("+++"):
            attr = pal.attr(PAIR_DIFF_ADD)
        elif line.startswith("-") and not line.startswith("---"):
            attr = pal.attr(PAIR_DIFF_DEL)
        elif line.startswith(("diff --git", "index ", "--- ", "+++ ")):
            attr = pal.attr(PAIR_MUTED, curses.A_BOLD, mono_fallback=curses.A_DIM)
        else:
            attr = 0
        _safe_addstr(stdscr, top + 1 + i, 1, line, attr)


def _draw_issue_detail(stdscr: Any, state: TUIState, pal: Palette, top: int, body_h: int, w: int) -> None:
    detail = state.issue_detail
    if not detail:
        _safe_addstr(stdscr, top + 1, 2, "Loading issue...", pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))
        return
    iss = detail.get("issue") or {}
    comments = detail.get("comments") or []
    st = str(iss.get("state") or "open").upper()
    hdr = f" Issue #{iss.get('number')} [{st}] {iss.get('title', '')}  by @{iss.get('author', '')}"
    _safe_addstr(stdscr, top, 1, hdr, pal.attr(PAIR_ACCENT, curses.A_BOLD, mono_fallback=curses.A_BOLD))

    rows: list[tuple[str, int]] = []
    if iss.get("labels"):
        rows.append((f"Labels: {iss.get('labels')}", pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM)))
    rows.append(("", 0))
    body = str(iss.get("body") or "(No description provided.)")
    for line in _wrap_text(body, w - 4):
        rows.append((line, 0))
    rows.append(("", 0))
    rows.append((f"--- Comments ({len(comments)}) ---", pal.attr(PAIR_ACCENT, curses.A_BOLD)))
    for c in comments:
        rows.append((f"@{c.get('author', '')} ({str(c.get('created_at', ''))[:16]}):", curses.A_BOLD))
        for cline in _wrap_text(str(c.get("body") or ""), w - 6):
            rows.append((f"  {cline}", 0))
        rows.append(("", 0))

    view_h = max(1, body_h - 1)
    max_scroll = max(0, len(rows) - view_h)
    state.detail_scroll = max(0, min(state.detail_scroll, max_scroll))
    for i in range(view_h):
        ri = state.detail_scroll + i
        if ri >= len(rows):
            break
        txt, attr = rows[ri]
        _safe_addstr(stdscr, top + 1 + i, 2, txt, attr)


def _draw_pr_detail(stdscr: Any, state: TUIState, pal: Palette, top: int, body_h: int, w: int) -> None:
    detail = state.pr_detail
    if not detail:
        _safe_addstr(stdscr, top + 1, 2, "Loading pull request...", pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))
        return
    pr = detail.get("pull") or {}
    comp = detail.get("comparison") or {}
    st = str(pr.get("state") or "open").upper()
    hdr = f" PR !{pr.get('number')} [{st}] {pr.get('title', '')}  ({pr.get('head_branch', '')} -> {pr.get('base_branch', '')})"
    _safe_addstr(stdscr, top, 1, hdr, pal.attr(PAIR_ACCENT, curses.A_BOLD, mono_fallback=curses.A_BOLD))

    rows: list[tuple[str, int]] = []
    rows.append((f"Author: @{pr.get('author', '')}   State: {st}", pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM)))
    rows.append(("", 0))
    for line in _wrap_text(str(pr.get("body") or "(No description.)"), w - 4):
        rows.append((line, 0))
    rows.append(("", 0))
    commits = comp.get("commits") or []
    rows.append((f"--- Commits ({len(commits)}) ---", pal.attr(PAIR_ACCENT, curses.A_BOLD)))
    for c in commits:
        rows.append((f"  {c.get('short_sha', '')}  {c.get('subject', '')}  (@{c.get('author', '')})", 0))
    diff_text = str(comp.get("diff") or "")
    if diff_text:
        rows.append(("", 0))
        rows.append(("--- Diff ---", pal.attr(PAIR_ACCENT, curses.A_BOLD)))
        for dline in diff_text.splitlines():
            if dline.startswith("@@"):
                attr = pal.attr(PAIR_DIFF_HUNK, curses.A_BOLD)
            elif dline.startswith("+") and not dline.startswith("+++"):
                attr = pal.attr(PAIR_DIFF_ADD)
            elif dline.startswith("-") and not dline.startswith("---"):
                attr = pal.attr(PAIR_DIFF_DEL)
            else:
                attr = 0
            rows.append((dline.replace("\t", "    "), attr))

    view_h = max(1, body_h - 1)
    max_scroll = max(0, len(rows) - view_h)
    state.detail_scroll = max(0, min(state.detail_scroll, max_scroll))
    for i in range(view_h):
        ri = state.detail_scroll + i
        if ri >= len(rows):
            break
        txt, attr = rows[ri]
        _safe_addstr(stdscr, top + 1 + i, 2, txt, attr)


def _draw_orgs_tab(stdscr: Any, state: TUIState, pal: Palette, h: int, w: int) -> None:
    _safe_addstr(stdscr, 1, 2, "Organizations (Enter to view org repos, f to follow/unfollow, S to sync from GitHub)", pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))
    top = 3
    body_h = max(1, h - 5)
    if not state.orgs:
        _safe_addstr(stdscr, top + 1, 2, "(no organizations found)", pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))
        return
    left_w = max(24, min(38, w // 3))
    right_x = left_w + 2
    right_w = max(16, w - right_x - 1)
    for row in range(top, h - 2):
        _safe_addstr(stdscr, row, left_w, "|", pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))

    state.orgs_selected = max(0, min(state.orgs_selected, len(state.orgs) - 1))
    scroll = max(0, state.orgs_selected - body_h + 2)
    for idx in range(scroll, min(len(state.orgs), scroll + body_h)):
        o = state.orgs[idx]
        row = top + (idx - scroll)
        fmark = "★" if o.get("is_following") else " "
        name = str(o.get("name") or "")
        rc = int(o.get("repo_count") or 0)
        line = f" {fmark} {name:<22} ({rc} repos)"
        if idx == state.orgs_selected:
            _safe_addstr(stdscr, row, 0, line.ljust(left_w), pal.attr(PAIR_SELECTED, curses.A_BOLD, mono_fallback=curses.A_REVERSE))
        else:
            _safe_addstr(stdscr, row, 0, line[:left_w])

    org = state.selected_org()
    if not org:
        return
    y = top
    _safe_addstr(stdscr, y, right_x, str(org.get("display_name") or org.get("name") or ""), pal.attr(PAIR_ACCENT, curses.A_BOLD, mono_fallback=curses.A_BOLD))
    y += 1
    _safe_addstr(stdscr, y, right_x, f"@{org.get('name', '')} · {org.get('repo_count', 0)} repos · {org.get('follower_count', 0)} followers", pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))
    y += 1
    follow_status = "Following (press f to unfollow)" if org.get("is_following") else "Not following (press f to follow)"
    _safe_addstr(stdscr, y, right_x, follow_status, pal.attr(PAIR_BADGE_OPEN if org.get("is_following") else PAIR_MUTED))
    y += 2
    desc = str(org.get("description") or "No description.")
    for line in _wrap_text(desc, right_w):
        if y >= h - 3:
            break
        _safe_addstr(stdscr, y, right_x, line)
        y += 1


def _draw_monthly_tab(stdscr: Any, state: TUIState, pal: Palette, h: int, w: int) -> None:
    hdr = f" Repo of the Month — {state.monthly_month or 'Current'} · Total votes: {state.monthly_total_votes}  (press v to vote)"
    _safe_addstr(stdscr, 1, 1, hdr, pal.attr(PAIR_ACCENT, curses.A_BOLD, mono_fallback=curses.A_BOLD))
    top = 3
    body_h = max(1, h - 5)
    if not state.monthly_repos:
        _safe_addstr(stdscr, top + 1, 2, "(no public repositories in monthly leaderboard)", pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))
        return

    max_votes = max([int(r.get("votes") or 0) for r in state.monthly_repos] + [1])
    bar_max = max(10, min(28, w - 58))
    state.monthly_selected = max(0, min(state.monthly_selected, len(state.monthly_repos) - 1))
    scroll = max(0, state.monthly_selected - body_h + 2)
    for idx in range(scroll, min(len(state.monthly_repos), scroll + body_h)):
        r = state.monthly_repos[idx]
        row = top + (idx - scroll)
        votes = int(r.get("votes") or 0)
        slug = f"{r.get('owner', '')}/{r.get('name', '')}"
        bar_len = round((votes / max_votes) * bar_max) if votes > 0 else 0
        bar = ("█" * bar_len).ljust(bar_max)
        voted_tag = " [YOUR VOTE]" if state.monthly_user_vote_repo_id == r.get("id") else ""
        rank = f"#{idx + 1:<2}"
        line = f"  {rank} {slug:<28} {bar}  {votes:3d} votes{voted_tag}"
        if idx == state.monthly_selected:
            _safe_addstr(stdscr, row, 0, line.ljust(max(0, w - 1)), pal.attr(PAIR_SELECTED, curses.A_BOLD, mono_fallback=curses.A_REVERSE))
        else:
            _safe_addstr(stdscr, row, 2, f"{rank} {slug:<28} ", curses.A_BOLD if idx == 0 else 0)
            _safe_addstr(stdscr, row, 35, bar, pal.attr(PAIR_BAR, mono_fallback=curses.A_BOLD))
            _safe_addstr(stdscr, row, 35 + bar_max, f"  {votes:3d} votes{voted_tag}", pal.attr(PAIR_EXPLAIN if voted_tag else PAIR_MUTED))


def _draw_search_tab(stdscr: Any, state: TUIState, pal: Palette, h: int, w: int) -> None:
    q_disp = state.search_query or "(press / or Enter to search repos & code)"
    _safe_addstr(stdscr, 1, 2, f"Search: {q_disp}", pal.attr(PAIR_ACCENT, curses.A_BOLD, mono_fallback=curses.A_BOLD))
    top = 3
    body_h = max(1, h - 5)
    items = state.search_items()
    if not items:
        msg = f"No matches for '{state.search_query}'." if state.search_query else "Press / to search repository names and source code across AchillesHub."
        _safe_addstr(stdscr, top + 1, 2, msg, pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))
        return

    state.search_selected = max(0, min(state.search_selected, len(items) - 1))
    scroll = max(0, state.search_selected - body_h + 2)
    for idx in range(scroll, min(len(items), scroll + body_h)):
        kind, data = items[idx]
        row = top + (idx - scroll)
        if kind == "repo":
            slug = f"{data.get('owner', '')}/{data.get('name', '')}"
            desc = str(data.get("description") or "")[:40]
            line = f"  [REPO] {slug:<30}  {desc}"
        else:
            slug = f"{data.get('owner', '')}/{data.get('repo', '')}"
            loc = f"{data.get('path', '')}:{data.get('line', '')}"
            snippet = str(data.get("text") or "").strip()[:50]
            line = f"  [CODE] {slug} :: {loc}  |  {snippet}"
        if idx == state.search_selected:
            _safe_addstr(stdscr, row, 0, line.ljust(max(0, w - 1)), pal.attr(PAIR_SELECTED, curses.A_BOLD, mono_fallback=curses.A_REVERSE))
        else:
            badge_attr = pal.attr(PAIR_ACCENT, curses.A_BOLD) if kind == "repo" else pal.attr(PAIR_DIFF_HUNK, curses.A_BOLD)
            _safe_addstr(stdscr, row, 2, line[2:8], badge_attr)
            _safe_addstr(stdscr, row, 8, line[8:])


def _draw_account_tab(stdscr: Any, state: TUIState, pal: Palette, h: int, w: int) -> None:
    from .ah_cli import config_path

    y = 3
    _safe_addstr(stdscr, y, 3, "AchillesHub Account & Connection", pal.attr(PAIR_ACCENT, curses.A_BOLD, mono_fallback=curses.A_BOLD))
    y += 2
    if state.username:
        _safe_addstr(stdscr, y, 3, f"Signed in as : @{state.username}" + (" (admin)" if state.is_admin else ""), pal.attr(PAIR_BADGE_OPEN, curses.A_BOLD, mono_fallback=curses.A_BOLD))
    else:
        _safe_addstr(stdscr, y, 3, "Signed in as : Not signed in (anonymous read-only)", pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))
    y += 1
    _safe_addstr(stdscr, y, 3, f"Host         : {state.host}")
    y += 1
    tok_disp = f"{state.token[:10]}... ({len(state.token)} chars)" if state.token else "(none)"
    _safe_addstr(stdscr, y, 3, f"Token        : {tok_disp}")
    y += 1
    _safe_addstr(stdscr, y, 3, f"Config file  : {config_path()}", pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM))
    y += 3
    _safe_addstr(stdscr, y, 3, "[L] Sign in with username & password (mints PAT & saves with chmod 600)", pal.attr(PAIR_ACCENT, curses.A_BOLD))
    y += 1
    _safe_addstr(stdscr, y, 3, "[X] Sign out (clears stored token)")
    y += 1
    _safe_addstr(stdscr, y, 3, "[r] Refresh account status")


def _draw_help_overlay(stdscr: Any, pal: Palette, h: int, w: int) -> None:
    lines = [
        " AchillesHub Terminal UI — Keybindings ",
        "",
        " Global:",
        "   1-5 / Tab    Switch top tabs (Repos, Orgs, Monthly, Search, Account)",
        "   ?            Toggle this help modal",
        "   q / Ctrl+C   Quit (or go back inside Repo View)",
        "",
        " [1] Repos List:",
        "   j/k / Arrows Move selection    /   Live filter    m   Mine vs All",
        "   Enter        Open Full Repo View",
        "   s Star   F Fork   c Clone   S Sync GitHub   N New Repo   o Browser",
        "",
        " Full Repo View (inside a repository):",
        "   f Files   R README   C Commits   i Issues   p PRs   t Releases",
        "   Esc / b      Back (or up one directory in Files)",
        "   e            Toggle Offline Explain Mode inside File Viewer",
        "   Issues: n New   a Comment   x Close/Reopen   |   PRs: M Merge",
        "",
        " [2] Orgs: Enter filter repos · f Follow/Unfollow · S Sync org",
        " [3] Monthly: v Vote for selected repo · Enter open repo",
        " [4] Search: / Query repos & code · Enter open matched repo/file",
        " [5] Account: L Sign in · X Sign out",
        "",
        " Press any key to close ",
    ]
    box_w = min(w - 4, max(len(l) for l in lines) + 4)
    box_h = min(h - 2, len(lines) + 2)
    sy = max(1, (h - box_h) // 2)
    sx = max(2, (w - box_w) // 2)

    border_attr = pal.attr(PAIR_MODAL_BORDER, curses.A_BOLD, mono_fallback=curses.A_REVERSE)
    _safe_addstr(stdscr, sy, sx, "+" + "-" * (box_w - 2) + "+", border_attr)
    for row in range(1, box_h - 1):
        _safe_addstr(stdscr, sy + row, sx, "|" + " " * (box_w - 2) + "|", border_attr)
        li = row - 1
        if li < len(lines):
            attr = pal.attr(PAIR_ACCENT, curses.A_BOLD) if li in (0, len(lines) - 1) else 0
            _safe_addstr(stdscr, sy + row, sx + 2, lines[li][: box_w - 4], attr)
    _safe_addstr(stdscr, sy + box_h - 1, sx, "+" + "-" * (box_w - 2) + "+", border_attr)


def _draw_tui(
    stdscr: Any,
    state: TUIState,
    pal: Palette,
    color_cache: dict[str, tuple[int, int]],
    spinner_msg: str = "",
) -> None:
    stdscr.erase()
    h, w = stdscr.getmaxyx()
    if h < 8 or w < 36:
        _safe_addstr(stdscr, 0, 0, "Terminal too small — resize or press q", curses.A_BOLD)
        stdscr.refresh()
        return

    _draw_top_bar(stdscr, state, pal, w)

    if state.active_tab == "repos":
        if state.mode == "repo_view":
            _draw_repo_view(stdscr, state, pal, h, w)
        else:
            _draw_repos_tab(stdscr, state, pal, color_cache, h, w)
    elif state.active_tab == "orgs":
        _draw_orgs_tab(stdscr, state, pal, h, w)
    elif state.active_tab == "monthly":
        _draw_monthly_tab(stdscr, state, pal, h, w)
    elif state.active_tab == "search":
        _draw_search_tab(stdscr, state, pal, h, w)
    elif state.active_tab == "account":
        _draw_account_tab(stdscr, state, pal, h, w)

    _draw_footer(stdscr, state, pal, h, w, spinner_msg=spinner_msg)

    if state.show_help:
        _draw_help_overlay(stdscr, pal, h, w)

    stdscr.refresh()


# ---- Interactive Modal Prompt & Non-blocking Spinner ----


def _prompt_modal(
    stdscr: Any,
    pal: Palette,
    title: str,
    fields: list[tuple[str, str, bool]],
) -> dict[str, str] | None:
    """Centered multi-field modal prompt.

    `fields` is a list of `(key, label, is_secret)`.
    Returns dict mapping key -> value, or None if cancelled with Esc.
    """
    values: list[str] = ["" for _ in fields]
    cur = 0
    try:
        curses.curs_set(1)
    except curses.error:
        pass

    try:
        while True:
            h, w = stdscr.getmaxyx()
            box_w = min(w - 4, 62)
            box_h = min(h - 2, len(fields) * 3 + 5)
            sy = max(1, (h - box_h) // 2)
            sx = max(2, (w - box_w) // 2)

            b_attr = pal.attr(PAIR_MODAL_BORDER, curses.A_BOLD, mono_fallback=curses.A_REVERSE)
            _safe_addstr(stdscr, sy, sx, "+" + "-" * (box_w - 2) + "+", b_attr)
            for r in range(1, box_h - 1):
                _safe_addstr(stdscr, sy + r, sx, "|" + " " * (box_w - 2) + "|", b_attr)
            _safe_addstr(stdscr, sy + box_h - 1, sx, "+" + "-" * (box_w - 2) + "+", b_attr)
            _safe_addstr(stdscr, sy + 1, sx + 2, title[: box_w - 4], pal.attr(PAIR_ACCENT, curses.A_BOLD, mono_fallback=curses.A_BOLD))

            cursor_y, cursor_x = sy + 3, sx + 3
            for idx, (_, label, secret) in enumerate(fields):
                fy = sy + 3 + idx * 3
                if fy + 1 >= sy + box_h - 2:
                    break
                l_attr = pal.attr(PAIR_ACCENT, curses.A_BOLD) if idx == cur else pal.attr(PAIR_MUTED)
                _safe_addstr(stdscr, fy, sx + 2, f"{label}:", l_attr)
                val_disp = ("*" * len(values[idx])) if secret else values[idx]
                inner_w = max(8, box_w - 6)
                visible = val_disp[-inner_w:]
                f_attr = pal.attr(PAIR_SELECTED, mono_fallback=curses.A_REVERSE) if idx == cur else 0
                _safe_addstr(stdscr, fy + 1, sx + 2, f" {visible.ljust(inner_w)} ", f_attr)
                if idx == cur:
                    cursor_y = fy + 1
                    cursor_x = min(sx + 3 + len(visible), sx + box_w - 3)

            _safe_addstr(
                stdscr,
                sy + box_h - 2,
                sx + 2,
                "Enter next/submit · Tab switch field · Esc cancel"[: box_w - 4],
                pal.attr(PAIR_MUTED, mono_fallback=curses.A_DIM),
            )
            try:
                stdscr.move(cursor_y, cursor_x)
            except curses.error:
                pass
            stdscr.refresh()

            ch = stdscr.getch()
            if ch == curses.KEY_RESIZE:
                continue
            if ch == 27:  # Esc
                return None
            if ch in (9, curses.KEY_DOWN):
                cur = (cur + 1) % len(fields)
                continue
            if ch == curses.KEY_UP:
                cur = (cur - 1) % len(fields)
                continue
            if ch in (10, 13):  # Enter
                if cur < len(fields) - 1:
                    cur += 1
                    continue
                return {fields[i][0]: values[i] for i in range(len(fields))}
            if ch in (curses.KEY_BACKSPACE, 127, 8):
                values[cur] = values[cur][:-1]
                continue
            if 32 <= ch <= 126:
                values[cur] += chr(ch)
    finally:
        try:
            curses.curs_set(0)
        except curses.error:
            pass


def _fetch_with_spinner(
    stdscr: Any,
    state: TUIState,
    pal: Palette,
    color_cache: dict[str, tuple[int, int]],
    label: str,
    fn: Callable[[], Any],
) -> Any:
    """Execute `fn()` in a background thread while animating a status-bar spinner."""
    box: dict[str, Any] = {"done": False, "result": None, "error": None}

    def _worker() -> None:
        try:
            box["result"] = fn()
        except Exception as exc:  # pragma: no cover - network/unexpected error guard
            box["error"] = exc
        finally:
            box["done"] = True

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    frames = ("⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏")
    i = 0
    stdscr.timeout(80)
    try:
        while not box["done"]:
            _draw_tui(stdscr, state, pal, color_cache, spinner_msg=f"{frames[i % len(frames)]} {label}")
            stdscr.getch()
            i += 1
    finally:
        stdscr.timeout(-1)

    if box["error"] is not None:
        raise box["error"]
    return box["result"]


# ---- Main Curses TUI Entrypoint ----


def run_tui(host: str, token: str = "") -> int:
    """Launch the full interactive AchillesHub curses TUI."""
    from .ah_cli import _api_request, _clone_repo_url, load_config, save_config

    def _loop(stdscr: Any) -> int:
        try:
            curses.curs_set(0)
        except curses.error:
            pass
        stdscr.keypad(True)
        pal = Palette()
        pal.init()
        color_cache: dict[str, tuple[int, int]] = {}

        # Non-blocking initial load with centered spinner
        init_box: dict[str, Any] = {"done": False, "repos_st": 0, "repos_data": {}, "me": None}

        def _init_fetch() -> None:
            st, d = _api_request(host, "/api/repos", token=token)
            init_box["repos_st"] = st
            init_box["repos_data"] = d
            if token:
                mst, md = _api_request(host, "/api/me", token=token)
                if mst == 200 and isinstance(md, dict) and isinstance(md.get("user"), dict):
                    init_box["me"] = md["user"]
            init_box["done"] = True

        threading.Thread(target=_init_fetch, daemon=True).start()
        frames = ("⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏")
        frame = 0
        stdscr.timeout(80)
        while not init_box["done"]:
            stdscr.erase()
            h, w = stdscr.getmaxyx()
            header = f" AchillesHub · {host} "
            _safe_addstr(stdscr, 0, 0, header.ljust(max(0, w - 1)), pal.attr(PAIR_TAB_ACTIVE, curses.A_BOLD, mono_fallback=curses.A_REVERSE | curses.A_BOLD))
            msg = f"{frames[frame % len(frames)]} Loading AchillesHub from {host}..."
            _safe_addstr(stdscr, max(2, h // 2), max(1, (w - len(msg)) // 2), msg[: max(0, w - 2)], pal.attr(PAIR_ACCENT, curses.A_BOLD, mono_fallback=curses.A_BOLD))
            _safe_addstr(stdscr, h - 1, 0, " q quit ".ljust(max(0, w - 1)), pal.attr(PAIR_FOOTER, mono_fallback=curses.A_REVERSE))
            stdscr.refresh()
            ch = stdscr.getch()
            if ch in (ord("q"), ord("Q"), 27):
                return 0
            frame += 1

        stdscr.timeout(-1)
        if init_box["repos_st"] != 200:
            err = (init_box["repos_data"] or {}).get("error", f"HTTP {init_box['repos_st']}")
            curses.endwin()
            print(f"Error connecting to {host}: {err}", file=sys.stderr)
            return 1

        me = init_box["me"] or {}
        state = TUIState(
            host=host,
            token=token,
            repos=(init_box["repos_data"] or {}).get("repos") or [],
            username=str(me.get("username") or ""),
        )
        state.is_admin = bool(me.get("is_admin"))

        def _api(path: str, method: str = "GET", payload: dict[str, Any] | None = None, label: str = "Loading...") -> tuple[int, Any]:
            return _fetch_with_spinner(
                stdscr,
                state,
                pal,
                color_cache,
                label,
                lambda: _api_request(state.host, path, method=method, payload=payload, token=state.token),
            )

        def _reload_repos() -> None:
            st, d = _api("/api/repos", label="Refreshing repositories...")
            if st == 200:
                state.repos = d.get("repos") or []
                state.repos_loaded = True
                state.issues_cache.clear()
                state.clamp_selection()
                state.status_msg = f"Loaded {len(state.repos)} repositories."
            else:
                state.status_msg = f"Refresh failed: {d.get('error', f'HTTP {st}')}"

        def _load_orgs() -> None:
            st, d = _api("/api/orgs", label="Loading organizations...")
            if st == 200:
                state.orgs = d.get("orgs") or []
                state.orgs_loaded = True
                state.status_msg = f"Loaded {len(state.orgs)} organization(s)."
            else:
                state.status_msg = f"Failed to load orgs: {d.get('error', f'HTTP {st}')}"

        def _load_monthly() -> None:
            st, d = _api("/api/monthly", label="Loading Repo of the Month...")
            if st == 200:
                state.monthly_month = str(d.get("month") or "")
                state.monthly_total_votes = int(d.get("total_votes") or 0)
                state.monthly_user_vote_repo_id = d.get("user_vote_repo_id")
                state.monthly_repos = d.get("repos") or []
                state.monthly_loaded = True
                state.status_msg = f"Monthly leaderboard: {state.monthly_month} ({state.monthly_total_votes} votes)."
            else:
                state.status_msg = f"Failed to load monthly: {d.get('error', f'HTTP {st}')}"

        def _load_account() -> None:
            if not state.token:
                state.username = ""
                state.is_admin = False
                state.status_msg = "Not signed in."
                return
            st, d = _api("/api/me", label="Checking account...")
            if st == 200 and isinstance(d.get("user"), dict):
                state.username = str(d["user"].get("username") or "")
                state.is_admin = bool(d["user"].get("is_admin"))
                state.status_msg = f"Signed in as @{state.username}."
            else:
                state.username = ""
                state.is_admin = False
                state.status_msg = f"Token invalid or expired ({d.get('error', f'HTTP {st}')})."

        def _repo_slug() -> tuple[str, str] | None:
            r = state.current_repo
            if not r:
                return None
            return str(r.get("owner") or ""), str(r.get("name") or "")

        def _load_tree() -> None:
            pair = _repo_slug()
            if not pair:
                return
            o, n = pair
            qs = urllib.parse.urlencode({"ref": state.repo_ref, "path": state.tree_path})
            st, d = _api(f"/api/repos/{urllib.parse.quote(o)}/{urllib.parse.quote(n)}/tree?{qs}", label="Loading files...")
            if st == 200:
                state.tree_entries = d.get("entries") or []
                state.tree_selected = 0
                if not state.tree_path and d.get("readme"):
                    state.readme_data = d.get("readme")
                state.status_msg = f"{o}/{n}: /{state.tree_path} ({len(state.tree_entries)} items)"
            else:
                state.status_msg = f"Failed to load tree: {d.get('error', f'HTTP {st}')}"

        def _load_blob() -> None:
            pair = _repo_slug()
            if not pair or not state.blob_path:
                return
            o, n = pair
            qs = urllib.parse.urlencode({"ref": state.repo_ref, "path": state.blob_path})
            st, d = _api(f"/api/repos/{urllib.parse.quote(o)}/{urllib.parse.quote(n)}/blob?{qs}", label=f"Loading {state.blob_path}...")
            if st == 200:
                state.blob_data = d
                state.status_msg = f"Viewing {state.blob_path} ({d.get('language', 'Text')}) — press e for Explain"
            else:
                state.status_msg = f"Failed to load file: {d.get('error', f'HTTP {st}')}"
                state.repo_view_detail = None

        def _load_commits() -> None:
            pair = _repo_slug()
            if not pair:
                return
            o, n = pair
            qs = urllib.parse.urlencode({"ref": state.repo_ref, "limit": 50})
            st, d = _api(f"/api/repos/{urllib.parse.quote(o)}/{urllib.parse.quote(n)}/commits?{qs}", label="Loading commits...")
            if st == 200:
                state.repo_commits = d.get("commits") or []
                state.commits_selected = 0
                state.status_msg = f"Loaded {len(state.repo_commits)} commit(s)."
            else:
                state.status_msg = f"Failed to load commits: {d.get('error', f'HTTP {st}')}"

        def _load_repo_issues() -> None:
            pair = _repo_slug()
            if not pair:
                return
            o, n = pair
            st, d = _api(f"/api/repos/{urllib.parse.quote(o)}/{urllib.parse.quote(n)}/issues?state=all", label="Loading issues...")
            if st == 200:
                state.repo_issues = d.get("issues") or []
                state.issues_selected = 0
                state.status_msg = f"Loaded {len(state.repo_issues)} issue(s)."
            else:
                state.status_msg = f"Failed to load issues: {d.get('error', f'HTTP {st}')}"

        def _load_repo_prs() -> None:
            pair = _repo_slug()
            if not pair:
                return
            o, n = pair
            st, d = _api(f"/api/repos/{urllib.parse.quote(o)}/{urllib.parse.quote(n)}/pulls?state=all", label="Loading pull requests...")
            if st == 200:
                state.repo_prs = d.get("pulls") or []
                state.prs_selected = 0
                state.status_msg = f"Loaded {len(state.repo_prs)} pull request(s)."
            else:
                state.status_msg = f"Failed to load PRs: {d.get('error', f'HTTP {st}')}"

        def _load_repo_releases() -> None:
            pair = _repo_slug()
            if not pair:
                return
            o, n = pair
            st, d = _api(f"/api/repos/{urllib.parse.quote(o)}/{urllib.parse.quote(n)}/releases", label="Loading releases...")
            if st == 200:
                state.repo_releases = d.get("releases") or []
                state.releases_selected = 0
                state.status_msg = f"Loaded {len(state.repo_releases)} tag(s)/release(s)."
            else:
                state.status_msg = f"Failed to load releases: {d.get('error', f'HTTP {st}')}"

        while True:
            _draw_tui(stdscr, state, pal, color_cache)
            ch = stdscr.getch()
            action = state.handle_key(ch)
            if not action:
                continue

            if action == "quit":
                return 0
            if action == "refresh":
                _reload_repos()
            elif action == "ensure_repos":
                if not state.repos_loaded:
                    _reload_repos()
            elif action == "ensure_orgs":
                if not state.orgs_loaded:
                    _load_orgs()
            elif action == "load_orgs":
                _load_orgs()
            elif action == "ensure_monthly":
                if not state.monthly_loaded:
                    _load_monthly()
            elif action == "load_monthly":
                _load_monthly()
            elif action in ("ensure_account", "load_account"):
                _load_account()
            elif action == "load_issues":
                repo = state.selected_repo()
                if repo:
                    slug = f"{repo['owner']}/{repo['name']}"
                    path = f"/api/repos/{urllib.parse.quote(repo['owner'])}/{urllib.parse.quote(repo['name'])}/issues?state=open"
                    st, d = _api(path, label=f"Loading issues for {slug}...")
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
            elif action == "open_current_repo":
                pair = _repo_slug()
                if pair:
                    url = f"{state.host}/{urllib.parse.quote(pair[0])}/{urllib.parse.quote(pair[1])}"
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
                    state.status_msg = f"Cloned {repo['owner']}/{repo['name']}." if rc == 0 else f"Clone failed (exit {rc})."
            elif action == "star_repo":
                repo = state.selected_repo()
                if repo:
                    st, d = _api(
                        f"/api/repos/{urllib.parse.quote(repo['owner'])}/{urllib.parse.quote(repo['name'])}/star",
                        method="POST",
                        payload={},
                        label="Toggling star...",
                    )
                    if st == 200:
                        repo["star_count"] = d.get("star_count", repo.get("star_count", 0))
                        verb = "Starred" if d.get("starred") else "Unstarred"
                        state.status_msg = f"{verb} {repo['owner']}/{repo['name']} (★ {repo['star_count']})."
                    else:
                        state.status_msg = f"Star failed: {d.get('error', f'HTTP {st}')}"
            elif action == "fork_repo":
                repo = state.selected_repo()
                if repo:
                    st, d = _api(
                        f"/api/repos/{urllib.parse.quote(repo['owner'])}/{urllib.parse.quote(repo['name'])}/fork",
                        method="POST",
                        payload={},
                        label=f"Forking {repo['owner']}/{repo['name']}...",
                    )
                    if st in (200, 201):
                        forked = d.get("repo") or {}
                        state.status_msg = f"Forked to {forked.get('owner', '')}/{forked.get('name', '')}."
                        _reload_repos()
                    else:
                        state.status_msg = f"Fork failed: {d.get('error', f'HTTP {st}')}"
            elif action == "sync_repo":
                repo = state.selected_repo()
                if repo:
                    st, d = _api(
                        f"/api/repos/{urllib.parse.quote(repo['owner'])}/{urllib.parse.quote(repo['name'])}/sync",
                        method="POST",
                        payload={},
                        label=f"Syncing {repo['owner']}/{repo['name']}...",
                    )
                    if st == 200 and d.get("ok"):
                        state.status_msg = f"Synced {repo['owner']}/{repo['name']} with GitHub."
                    else:
                        state.status_msg = f"Sync failed: {d.get('error', f'HTTP {st}')}"
            elif action == "create_repo":
                form = _prompt_modal(
                    stdscr,
                    pal,
                    "Create New Repository",
                    [
                        ("slug", "Repository (name or owner/name)", False),
                        ("description", "Description (optional)", False),
                        ("private", "Private? (y/N)", False),
                    ],
                )
                if form and form["slug"].strip():
                    raw_slug = form["slug"].strip()
                    if "/" in raw_slug:
                        owner_v, name_v = raw_slug.split("/", 1)
                    else:
                        owner_v, name_v = state.username, raw_slug
                    is_priv = form["private"].strip().lower() in ("y", "yes", "true", "1")
                    st, d = _api(
                        "/api/repos",
                        method="POST",
                        payload={"owner": owner_v, "name": name_v, "description": form["description"].strip(), "is_private": is_priv},
                        label="Creating repository...",
                    )
                    if st in (200, 201):
                        state.status_msg = f"Created {owner_v}/{name_v}."
                        _reload_repos()
                    else:
                        state.status_msg = f"Create failed: {d.get('error', f'HTTP {st}')}"
            elif action == "load_repo_files":
                _load_tree()
            elif action == "load_repo_readme":
                if not state.readme_data:
                    pair = _repo_slug()
                    if pair:
                        o, n = pair
                        qs = urllib.parse.urlencode({"ref": state.repo_ref, "path": ""})
                        st, d = _api(f"/api/repos/{urllib.parse.quote(o)}/{urllib.parse.quote(n)}/tree?{qs}", label="Loading README...")
                        if st == 200:
                            state.readme_data = d.get("readme")
            elif action == "load_repo_blob":
                _load_blob()
            elif action == "load_repo_commits":
                _load_commits()
            elif action == "load_commit_diff":
                pair = _repo_slug()
                commit = state.selected_commit()
                if pair and commit:
                    o, n = pair
                    sha = str(commit.get("sha") or "")
                    st, d = _api(f"/api/repos/{urllib.parse.quote(o)}/{urllib.parse.quote(n)}/commits/{urllib.parse.quote(sha)}", label=f"Loading diff {sha[:7]}...")
                    if st == 200:
                        state.commit_detail = d
                    else:
                        state.status_msg = f"Failed to load diff: {d.get('error', f'HTTP {st}')}"
                        state.repo_view_detail = None
            elif action == "load_repo_issues":
                _load_repo_issues()
            elif action == "load_issue_detail":
                pair = _repo_slug()
                iss = state.selected_issue()
                if pair and iss:
                    o, n = pair
                    num = int(iss["number"])
                    st, d = _api(f"/api/repos/{urllib.parse.quote(o)}/{urllib.parse.quote(n)}/issues/{num}", label=f"Loading issue #{num}...")
                    if st == 200:
                        state.issue_detail = d
                    else:
                        state.status_msg = f"Failed to load issue: {d.get('error', f'HTTP {st}')}"
                        state.repo_view_detail = None
            elif action == "create_issue":
                pair = _repo_slug()
                if pair:
                    o, n = pair
                    form = _prompt_modal(
                        stdscr,
                        pal,
                        f"New Issue in {o}/{n}",
                        [("title", "Title", False), ("body", "Body (optional)", False)],
                    )
                    if form and form["title"].strip():
                        st, d = _api(
                            f"/api/repos/{urllib.parse.quote(o)}/{urllib.parse.quote(n)}/issues",
                            method="POST",
                            payload={"title": form["title"].strip(), "body": form["body"].strip()},
                            label="Creating issue...",
                        )
                        if st in (200, 201):
                            state.status_msg = f"Created issue #{(d.get('issue') or {}).get('number', '')}."
                            _load_repo_issues()
                        else:
                            state.status_msg = f"Create issue failed: {d.get('error', f'HTTP {st}')}"
            elif action == "comment_issue":
                pair = _repo_slug()
                iss = (state.issue_detail or {}).get("issue") if state.repo_view_detail == "issue_detail" else state.selected_issue()
                if pair and iss:
                    o, n = pair
                    num = int(iss["number"])
                    form = _prompt_modal(stdscr, pal, f"Comment on #{num}", [("body", "Comment", False)])
                    if form and form["body"].strip():
                        st, d = _api(
                            f"/api/repos/{urllib.parse.quote(o)}/{urllib.parse.quote(n)}/issues/{num}/comments",
                            method="POST",
                            payload={"body": form["body"].strip()},
                            label="Posting comment...",
                        )
                        if st in (200, 201):
                            state.status_msg = f"Comment added to #{num}."
                            if state.repo_view_detail == "issue_detail":
                                st2, d2 = _api(f"/api/repos/{urllib.parse.quote(o)}/{urllib.parse.quote(n)}/issues/{num}", label="Refreshing issue...")
                                if st2 == 200:
                                    state.issue_detail = d2
                        else:
                            state.status_msg = f"Comment failed: {d.get('error', f'HTTP {st}')}"
            elif action == "toggle_issue_state":
                pair = _repo_slug()
                iss = (state.issue_detail or {}).get("issue") if state.repo_view_detail == "issue_detail" else state.selected_issue()
                if pair and iss:
                    o, n = pair
                    num = int(iss["number"])
                    new_st = "closed" if str(iss.get("state") or "open") == "open" else "open"
                    st, d = _api(
                        f"/api/repos/{urllib.parse.quote(o)}/{urllib.parse.quote(n)}/issues/{num}/state",
                        method="POST",
                        payload={"state": new_st},
                        label=f"Setting issue #{num} to {new_st}...",
                    )
                    if st == 200:
                        state.status_msg = f"Issue #{num} is now {new_st}."
                        _load_repo_issues()
                        if state.repo_view_detail == "issue_detail":
                            st2, d2 = _api(f"/api/repos/{urllib.parse.quote(o)}/{urllib.parse.quote(n)}/issues/{num}", label="Refreshing issue...")
                            if st2 == 200:
                                state.issue_detail = d2
                    else:
                        state.status_msg = f"State update failed: {d.get('error', f'HTTP {st}')}"
            elif action == "load_repo_prs":
                _load_repo_prs()
            elif action == "load_pr_detail":
                pair = _repo_slug()
                pr = state.selected_pr()
                if pair and pr:
                    o, n = pair
                    num = int(pr["number"])
                    st, d = _api(f"/api/repos/{urllib.parse.quote(o)}/{urllib.parse.quote(n)}/pulls/{num}", label=f"Loading PR !{num}...")
                    if st == 200:
                        state.pr_detail = d
                    else:
                        state.status_msg = f"Failed to load PR: {d.get('error', f'HTTP {st}')}"
                        state.repo_view_detail = None
            elif action == "merge_pr":
                pair = _repo_slug()
                pr = (state.pr_detail or {}).get("pull") if state.repo_view_detail == "pr_detail" else state.selected_pr()
                if pair and pr:
                    o, n = pair
                    num = int(pr["number"])
                    st, d = _api(
                        f"/api/repos/{urllib.parse.quote(o)}/{urllib.parse.quote(n)}/pulls/{num}/merge",
                        method="POST",
                        payload={},
                        label=f"Merging PR !{num}...",
                    )
                    if st == 200:
                        state.status_msg = f"Merged PR !{num}."
                        _load_repo_prs()
                        if state.repo_view_detail == "pr_detail":
                            st2, d2 = _api(f"/api/repos/{urllib.parse.quote(o)}/{urllib.parse.quote(n)}/pulls/{num}", label="Refreshing PR...")
                            if st2 == 200:
                                state.pr_detail = d2
                    else:
                        state.status_msg = f"Merge failed: {d.get('error', f'HTTP {st}')}"
            elif action == "load_repo_releases":
                _load_repo_releases()
            elif action == "follow_org":
                org = state.selected_org()
                if org:
                    st, d = _api(
                        f"/api/orgs/{urllib.parse.quote(str(org['name']))}/follow",
                        method="POST",
                        payload={},
                        label=f"Toggling follow on {org['name']}...",
                    )
                    if st == 200:
                        org["is_following"] = bool(d.get("following"))
                        org["follower_count"] = int(d.get("follower_count") or 0)
                        verb = "Following" if org["is_following"] else "Unfollowed"
                        state.status_msg = f"{verb} {org['name']} ({org['follower_count']} followers)."
                    else:
                        state.status_msg = f"Follow failed: {d.get('error', f'HTTP {st}')}"
            elif action == "sync_org":
                org = state.selected_org()
                if org:
                    st, d = _api(
                        f"/api/orgs/{urllib.parse.quote(str(org['name']))}/sync",
                        method="POST",
                        payload={"sync_mode": "bidirectional"},
                        label=f"Syncing org {org['name']} from GitHub...",
                    )
                    if st == 200 and d.get("ok"):
                        state.status_msg = f"Synced org {org['name']}."
                        _load_orgs()
                        _reload_repos()
                    else:
                        state.status_msg = f"Org sync failed: {d.get('error', f'HTTP {st}')}"
            elif action == "vote_monthly":
                repo = state.selected_monthly_repo()
                if repo:
                    st, d = _api(
                        "/api/monthly/vote",
                        method="POST",
                        payload={"owner": repo["owner"], "name": repo["name"]},
                        label=f"Voting for {repo['owner']}/{repo['name']}...",
                    )
                    if st == 200:
                        state.status_msg = f"Voted for {repo['owner']}/{repo['name']}!"
                        _load_monthly()
                    else:
                        state.status_msg = f"Vote failed: {d.get('error', f'HTTP {st}')}"
            elif action == "prompt_search":
                form = _prompt_modal(stdscr, pal, "Search AchillesHub (Repos & Code)", [("q", "Query", False)])
                if form is not None:
                    q = form["q"].strip()
                    state.search_query = q
                    if q:
                        qs = urllib.parse.urlencode({"q": q})
                        st, d = _api(f"/api/search?{qs}", label=f"Searching '{q}'...")
                        if st == 200:
                            state.search_repos = d.get("repos") or []
                            state.search_code = d.get("code") or []
                            state.search_selected = 0
                            state.status_msg = f"Found {len(state.search_repos)} repo(s) and {len(state.search_code)} code match(es)."
                        else:
                            state.status_msg = f"Search failed: {d.get('error', f'HTTP {st}')}"
                    else:
                        state.search_repos = []
                        state.search_code = []
            elif action == "login":
                form = _prompt_modal(
                    stdscr,
                    pal,
                    f"Sign in to {state.host}",
                    [("username", "Username", False), ("password", "Password", True)],
                )
                if form and form["username"].strip() and form["password"]:
                    st, d = _api(
                        "/api/auth/token",
                        method="POST",
                        payload={"username": form["username"].strip(), "password": form["password"], "label": "ah-tui"},
                        label="Signing in...",
                    )
                    if st in (200, 201) and d.get("token"):
                        new_tok = str(d["token"])
                        new_user = str(d.get("username") or form["username"].strip())
                        cfg = load_config()
                        cfg["host"] = state.host
                        cfg["token"] = new_tok
                        cfg["username"] = new_user
                        saved_path = save_config(cfg)
                        state.set_auth(new_tok, new_user)
                        state.status_msg = f"Signed in as @{new_user} (saved to {saved_path})."
                        _reload_repos()
                    else:
                        state.status_msg = f"Sign in failed: {d.get('error', f'HTTP {st}')}"
            elif action == "logout":
                cfg = load_config()
                cfg.pop("token", None)
                cfg.pop("username", None)
                save_config(cfg)
                state.set_auth("", "", False)
                state.mine_only = False
                state.status_msg = "Signed out and cleared stored token."
                _reload_repos()

    try:
        locale.setlocale(locale.LC_ALL, "")
    except locale.Error:
        pass
    try:
        return int(curses.wrapper(_loop))
    except KeyboardInterrupt:
        return 0
