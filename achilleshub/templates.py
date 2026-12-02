"""Minimalist, high-density Operate-mode dark HTML templates for AchillesHub (zero external deps)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import hashlib
import html
from pathlib import Path
import re
from typing import Any
from urllib.parse import quote

from .languages import ACHILLES_LANGUAGES, LanguageSpec
from .markdown_render import render_markdown

# Crisp inline SVG icons (zero emoji)
ICON_BRAND = (
    '<svg width="22" height="22" viewBox="0 0 512 512" fill="none" aria-hidden="true" '
    'style="display:block;border-radius:5px;">'
    '<rect width="512" height="512" rx="76" fill="#18181B"/>'
    '<polygon points="256,88 326,204 256,320 186,204" fill="#FF5A1F"/>'
    '<polygon points="72,390 440,390 512,512 0,512" fill="#FF5A1F"/>'
    '<path d="M242,8 C249,-2 263,-2 270,8 L512,414 L512,512 L440,390 L72,390 L0,512 L0,414 Z '
    'M256,88 L116,320 L396,320 Z" fill="#FAFAFA" fill-rule="evenodd"/>'
    '<rect x="6" y="6" width="500" height="500" rx="70" stroke="rgba(255,255,255,0.14)" stroke-width="12"/>'
    "</svg>"
)
FAVICON_DATA_URI = (
    "data:image/svg+xml,"
    "%3Csvg%20xmlns%3D%27http%3A//www.w3.org/2000/svg%27%20viewBox%3D%270%200%20512%20512%27%3E"
    "%3Cdefs%3E%3CclipPath%20id%3D%27f%27%3E%3Crect%20width%3D%27512%27%20height%3D%27512%27%20rx%3D%2776%27/%3E%3C/clipPath%3E%3C/defs%3E"
    "%3Cg%20clip-path%3D%27url(%23f)%27%3E"
    "%3Crect%20width%3D%27512%27%20height%3D%27512%27%20fill%3D%27%2318181B%27/%3E"
    "%3Cpolygon%20points%3D%27256%2C88%20326%2C204%20256%2C320%20186%2C204%27%20fill%3D%27%23FF5A1F%27/%3E"
    "%3Cpolygon%20points%3D%2772%2C390%20440%2C390%20512%2C512%200%2C512%27%20fill%3D%27%23FF5A1F%27/%3E"
    "%3Cpath%20d%3D%27M242%2C8%20C249%2C-2%20263%2C-2%20270%2C8%20L512%2C414%20L512%2C512%20L440%2C390%20L72%2C390%20L0%2C512%20L0%2C414%20Z%20M256%2C88%20L116%2C320%20L396%2C320%20Z%27%20fill%3D%27%23FAFAFA%27%20fill-rule%3D%27evenodd%27/%3E"
    "%3C/g%3E%3C/svg%3E"
)
ICON_CODE = (
    '<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M5.5 4.5L2 8l3.5 3.5M10.5 4.5L14 8l-3.5 3.5"/>'
    "</svg>"
)
ICON_COMMIT = (
    '<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<circle cx="8" cy="8" r="2.75"/><path d="M1.5 8h3.75M10.75 8h3.75"/>'
    "</svg>"
)
ICON_ISSUE = (
    '<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<circle cx="8" cy="8" r="5.75"/><circle cx="8" cy="8" r="1" fill="currentColor" stroke="none"/>'
    "</svg>"
)
ICON_PR = (
    '<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<circle cx="4.5" cy="3.75" r="1.75"/><circle cx="4.5" cy="12.25" r="1.75"/>'
    '<circle cx="11.5" cy="12.25" r="1.75"/>'
    '<path d="M4.5 5.5v5M11.5 10.5V6.5a2 2 0 0 0-2-2H8"/>'
    "</svg>"
)
ICON_FOLDER = (
    '<svg width="15" height="15" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M2 4.25A1.25 1.25 0 0 1 3.25 3h3l1.5 1.5h5A1.25 1.25 0 0 1 14 5.75v6A1.25 1.25 0 0 1 12.75 13h-9.5A1.25 1.25 0 0 1 2 11.75v-7.5Z"/>'
    "</svg>"
)
ICON_FILE = (
    '<svg width="15" height="15" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M4 2.25h5.25L12.5 5.5v8.25H4V2.25Z"/><path d="M9 2.25V5.5h3.5"/>'
    "</svg>"
)
ICON_UP = (
    '<svg width="15" height="15" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M8 12V4M4.5 7.5L8 4l3.5 3.5"/>'
    "</svg>"
)
ICON_BRANCH = (
    '<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<circle cx="4.5" cy="3.75" r="1.75"/><circle cx="4.5" cy="12.25" r="1.75"/>'
    '<circle cx="11.5" cy="5.75" r="1.75"/>'
    '<path d="M4.5 5.5v5M11.5 7.5a3 3 0 0 1-3 3H4.5"/>'
    "</svg>"
)
ICON_LOCK = (
    '<svg width="12" height="12" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<rect x="3.5" y="7" width="9" height="6.5" rx="1.25"/><path d="M5.5 7V5.25a2.5 2.5 0 0 1 5 0V7"/>'
    "</svg>"
)
ICON_SETTINGS = (
    '<svg width="15" height="15" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M2.5 4.5h11M2.5 8h11M2.5 11.5h11"/>'
    '<circle cx="5.5" cy="4.5" r="1.25" fill="var(--bg)"/>'
    '<circle cx="10.5" cy="8" r="1.25" fill="var(--bg)"/>'
    '<circle cx="6.5" cy="11.5" r="1.25" fill="var(--bg)"/>'
    "</svg>"
)
ICON_TAG = (
    '<svg width="15" height="15" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M2.5 2.5h5.2l5.8 5.8-5.2 5.2-5.8-5.8V2.5Z"/>'
    '<circle cx="5.5" cy="5.5" r="1" fill="currentColor" stroke="none"/>'
    "</svg>"
)
ICON_DOWNLOAD = (
    '<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M8 2.5v7.5M5 7.5L8 10.5l3-3M2.5 13h11"/>'
    "</svg>"
)
ICON_SYNC = (
    '<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M13 8a5 5 0 0 1-8.5 3.5L3 10M3 8a5 5 0 0 1 8.5-3.5L13 6"/>'
    '<path d="M3 13v-3h3M13 3v3h-3"/>'
    "</svg>"
)
ICON_EDIT = (
    '<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M11.2 2.8l2 2L5.5 12.5H3.5v-2l7.7-7.7Z"/>'
    "</svg>"
)
ICON_PLUS = (
    '<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M8 3v10M3 8h10"/>'
    "</svg>"
)
ICON_ORG = (
    '<svg width="15" height="15" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<rect x="2.25" y="2.5" width="7" height="11" rx="1"/>'
    '<path d="M9.25 6.5h4.5v7h-4.5M4.75 5.25h2M4.75 7.75h2M4.75 10.25h2M11.25 9h1"/>'
    "</svg>"
)
ICON_SEARCH = (
    '<svg width="15" height="15" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<circle cx="7" cy="7" r="4.5"/><path d="M10.5 10.5L13.75 13.75"/>'
    "</svg>"
)
ICON_STAR = (
    '<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M8 2.25l1.75 3.55 3.9.57-2.82 2.75.67 3.88L8 11.15 4.5 13l.67-3.88L2.35 6.37l3.9-.57L8 2.25Z"/>'
    "</svg>"
)
ICON_STAR_FILLED = (
    '<svg width="14" height="14" viewBox="0 0 16 16" fill="currentColor" stroke="currentColor" '
    'stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M8 2.25l1.75 3.55 3.9.57-2.82 2.75.67 3.88L8 11.15 4.5 13l.67-3.88L2.35 6.37l3.9-.57L8 2.25Z"/>'
    "</svg>"
)
ICON_FORK = (
    '<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<circle cx="4.5" cy="3.5" r="1.5"/><circle cx="11.5" cy="3.5" r="1.5"/><circle cx="8" cy="12.5" r="1.5"/>'
    '<path d="M4.5 5v1.5A2 2 0 0 0 6.5 8.5h3a2 2 0 0 0 2-2V5M8 8.5V11"/>'
    "</svg>"
)
ICON_AWARD = (
    '<svg width="15" height="15" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<circle cx="8" cy="6.25" r="3.75"/><path d="M6 9.5L4.75 14 8 12.4 11.25 14 10 9.5"/>'
    "</svg>"
)
ICON_HOME = (
    '<svg width="15" height="15" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M2.5 7.25L8 2.5l5.5 4.75V13.5h-3.75V9.75h-3.5v3.75H2.5V7.25Z"/>'
    "</svg>"
)
ICON_MENU = (
    '<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M2.5 4h11M2.5 8h11M2.5 12h11"/>'
    "</svg>"
)
ICON_IMPORT = (
    '<svg width="15" height="15" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M8 2.5v7.5M5 7l3 3 3-3M2.5 11.5v1.5a1 1 0 0 0 1 1h9a1 1 0 0 0 1-1v-1.5"/>'
    "</svg>"
)
ICON_PEOPLE = (
    '<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<circle cx="6" cy="5.25" r="2.25"/><path d="M1.75 13c0-2.1 1.9-3.5 4.25-3.5s4.25 1.4 4.25 3.5"/>'
    '<circle cx="11.25" cy="6" r="1.75"/><path d="M11.5 9.75c1.55.15 2.75 1.15 2.75 2.75"/>'
    "</svg>"
)
ICON_REPO = (
    '<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M3.5 2.5h8.25a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H3.5a1 1 0 0 1-1-1v-9a1 1 0 0 1 1-1Z"/>'
    '<path d="M5.5 2.5v11M5.5 10.5h7.25"/>'
    "</svg>"
)
ICON_GITHUB = (
    '<svg width="16" height="16" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">'
    '<path d="M8 1.2a6.8 6.8 0 0 0-2.15 13.25c.34.06.46-.15.46-.33v-1.15c-1.88.41-2.28-.9-2.28-.9-.3-.78-.75-.99-.75-.99-.62-.42.05-.41.05-.41.68.05 1.04.7 1.04.7.6 1.04 1.59.74 1.98.56.06-.44.24-.74.43-.91-1.5-.17-3.08-.75-3.08-3.34 0-.74.26-1.34.7-1.81-.07-.17-.3-.86.07-1.79 0 0 .57-.18 1.87.7a6.5 6.5 0 0 1 3.4 0c1.3-.88 1.87-.7 1.87-.7.37.93.14 1.62.07 1.79.44.47.7 1.07.7 1.81 0 2.6-1.58 3.17-3.09 3.33.24.21.46.63.46 1.27v1.88c0 .18.12.4.47.33A6.8 6.8 0 0 0 8 1.2Z"/>'
    "</svg>"
)
ICON_COMPANY = (
    '<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<rect x="2.25" y="2.5" width="7" height="11" rx="1"/>'
    '<path d="M9.25 6.5h4.5v7h-4.5M4.75 5.25h2M4.75 7.75h2M4.75 10.25h2M11.25 9h1"/>'
    "</svg>"
)
ICON_LOCATION = (
    '<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M8 14s4.5-4.1 4.5-7.5a4.5 4.5 0 1 0-9 0C3.5 9.9 8 14 8 14Z"/>'
    '<circle cx="8" cy="6.5" r="1.5"/>'
    "</svg>"
)
ICON_LINK = (
    '<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M6.75 9.25l2.5-2.5M9.5 3.75l1.25-1.25a2.12 2.12 0 0 1 3 3L12.5 6.75M6.5 12.25L5.25 13.5a2.12 2.12 0 0 1-3-3L3.5 9.25"/>'
    "</svg>"
)
ICON_PIN = (
    '<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M9.75 2.5l3.75 3.75-1.5 1.5-.75-.25-2.5 2.5.25 1.75-1.25 1.25-2.5-2.5L2.5 13.5l3-2.75-2.5-2.5L4.25 7l1.75.25 2.5-2.5-.25-.75 1.5-1.5Z"/>'
    "</svg>"
)
ICON_USER = (
    '<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<circle cx="8" cy="5.25" r="2.75"/><path d="M2.75 13.5c0-2.5 2.35-4 5.25-4s5.25 1.5 5.25 4"/>'
    "</svg>"
)
ICON_LOGOUT = (
    '<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<path d="M6 2.5H3.5a1 1 0 0 0-1 1v9a1 1 0 0 0 1 1H6M10.5 11l3-3-3-3M13.5 8H6.5"/>'
    "</svg>"
)
ICON_STATUS = (
    '<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<circle cx="8" cy="8" r="5.5"/><circle cx="8" cy="8" r="1.75" fill="currentColor" stroke="none"/>'
    "</svg>"
)
ICON_KEY = (
    '<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" '
    'stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
    '<circle cx="5.25" cy="8" r="2.75"/><path d="M8 8h5.5M11.5 8v2M13.5 8v1.5"/>'
    "</svg>"
)

DEFAULT_PREFS: dict[str, Any] = {
    "theme": "dark",
    "code_font_size": 13,
    "tab_width": 4,
    "wrap_lines": False,
    "show_line_numbers": True,
    "compact_mode": False,
    "highlight_achilles": False,
    "readme_mode": "rendered",
}


def normalize_prefs(raw: dict[str, Any] | None = None) -> dict[str, Any]:
    prefs = dict(DEFAULT_PREFS)
    if not raw:
        return prefs
    theme = str(raw.get("theme", "dark")).lower()
    if theme in ("dark", "light", "system"):
        prefs["theme"] = theme
    try:
        fs = int(raw.get("code_font_size", 13))
        if fs in (12, 13, 14, 15):
            prefs["code_font_size"] = fs
    except (TypeError, ValueError):
        pass
    try:
        tw = int(raw.get("tab_width", 4))
        if tw in (2, 4, 8):
            prefs["tab_width"] = tw
    except (TypeError, ValueError):
        pass
    prefs["wrap_lines"] = bool(raw.get("wrap_lines", False))
    prefs["show_line_numbers"] = bool(raw.get("show_line_numbers", True))
    prefs["compact_mode"] = bool(raw.get("compact_mode", False))
    prefs["highlight_achilles"] = bool(raw.get("highlight_achilles", False))
    rm = str(raw.get("readme_mode", "rendered")).lower()
    if rm in ("rendered", "raw"):
        prefs["readme_mode"] = rm
    return prefs

_STATIC_DIR = Path(__file__).resolve().parent / "static"
CSS = (_STATIC_DIR / "app.css").read_text(encoding="utf-8")
JS = (_STATIC_DIR / "app.js").read_text(encoding="utf-8")
_STATIC_VER = hashlib.sha256((CSS + JS).encode("utf-8")).hexdigest()[:10]

def esc(s: Any) -> str:
    return html.escape("" if s is None else str(s))


def fmt_size(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.1f} MB"


def _achilles_badge(is_achilles: bool, highlight_achilles: bool) -> str:
    if highlight_achilles and is_achilles:
        return ' <span class="ach-badge">Achilles</span>'
    return ""


def render_page(
    title: str,
    body_html: str,
    user: dict[str, Any] | None = None,
    sub_header: str = "",
    query: str = "",
    prefs: dict[str, Any] | None = None,
    active_nav: str = "",
) -> str:
    p = normalize_prefs(prefs)
    theme = p["theme"]
    body_classes: list[str] = []
    if p["wrap_lines"]:
        body_classes.append("wrap-lines")
    if not p["show_line_numbers"]:
        body_classes.append("hide-line-numbers")
    if p["compact_mode"]:
        body_classes.append("compact-mode")
    body_cls_attr = f' class="{" ".join(body_classes)}"' if body_classes else ""
    html_style = f'--code-font-size:{p["code_font_size"]}px;--tab-size:{p["tab_width"]};'

    plus_menu = f"""
    <details class="download-menu">
      <summary class="btn btn-sm" aria-label="Create or import" title="Create or import">{ICON_PLUS}</summary>
      <div class="download-popover">
        <a href="/new"><span>New repository</span></a>
        <a href="/import"><span>Import repository</span></a>
        <a href="/orgs/new"><span>New organization</span></a>
      </div>
    </details>
    """

    if user:
        uname = user["username"]
        disp = (user.get("display_name") or "").strip() or uname
        initial = esc((uname[:1] or "U").upper())
        avatar_url = (user.get("avatar_url") or "").strip()
        avatar_inner = (
            f'<img src="{esc(avatar_url)}" alt="{esc(uname)}">'
            if avatar_url
            else initial
        )
        gh_sync_item = (
            f'<a class="avatar-popover-item" href="/settings/github">{ICON_SYNC}<span>GitHub Sync</span></a>'
            if user.get("is_admin")
            else ""
        )
        user_nav = f"""
        {plus_menu}
        <div class="avatar-menu">
          <button type="button" class="avatar-trigger" onclick="toggleAvatarMenu(this)" aria-haspopup="menu" aria-expanded="false" aria-label="Account menu" title="@{esc(uname)}">{avatar_inner}</button>
          <div class="avatar-popover" role="menu">
            <div class="avatar-popover-header">
              <span class="avatar-popover-avatar">{avatar_inner}</span>
              <div style="min-width:0;">
                <div class="avatar-popover-name">{esc(disp)}</div>
                <div class="avatar-popover-handle">@{esc(uname)}</div>
              </div>
            </div>
            <a class="avatar-popover-item" href="/{quote(uname)}" role="menuitem">{ICON_USER}<span>Profile</span></a>
            <a class="avatar-popover-item" href="/{quote(uname)}?tab=repositories" role="menuitem">{ICON_REPO}<span>Repositories</span></a>
            <a class="avatar-popover-item" href="/{quote(uname)}?tab=stars" role="menuitem">{ICON_STAR}<span>Stars</span></a>
            <a class="avatar-popover-item" href="/orgs" role="menuitem">{ICON_ORG}<span>Organizations</span></a>
            <div class="avatar-popover-divider"></div>
            <a class="avatar-popover-item" href="/settings/profile" role="menuitem">{ICON_EDIT}<span>Edit profile</span></a>
            <a class="avatar-popover-item" href="/settings/pins" role="menuitem">{ICON_PIN}<span>Customize pins</span></a>
            <a class="avatar-popover-item" href="/settings" role="menuitem">{ICON_SETTINGS}<span>Preferences</span></a>
            <a class="avatar-popover-item" href="/settings/tokens" role="menuitem">{ICON_KEY}<span>Access Tokens</span></a>
            {gh_sync_item}
            <div class="avatar-popover-divider"></div>
            <form method="post" action="/logout" style="margin:0;">
              <button class="avatar-popover-item" type="submit" role="menuitem">{ICON_LOGOUT}<span>Sign out</span></button>
            </form>
          </div>
        </div>
        """
    else:
        user_nav = """
        <a class="btn btn-sm btn-primary" href="/login">Sign in</a>
        """

    def _nav_cls(key: str) -> str:
        return "sidebar-item active" if active_nav == key else "sidebar-item"

    signed_in_nav = ""
    if user:
        signed_in_nav = f"""
        <div class="sidebar-divider"></div>
        <nav class="sidebar-nav-group">
          <a class="{_nav_cls('new')}" href="/new">{ICON_PLUS}<span>New Repository</span></a>
          <a class="{_nav_cls('import')}" href="/import">{ICON_IMPORT}<span>Import</span></a>
          <a class="{_nav_cls('orgs_new')}" href="/orgs/new">{ICON_ORG}<span>New Organization</span></a>
        </nav>
        """

    github_sync_nav = (
        f'<a class="{_nav_cls("github")}" href="/settings/github">{ICON_SYNC}<span>GitHub Sync</span></a>'
        if (user and user.get("is_admin"))
        else ""
    )

    sidebar_html = f"""
    <div class="sidebar-backdrop" onclick="closeSidebar()"></div>
    <aside class="app-sidebar" aria-label="Primary navigation">
      <div>
        <nav class="sidebar-nav-group">
          <a class="{_nav_cls('home')}" href="/">{ICON_HOME}<span>Home</span></a>
          <a class="{_nav_cls('orgs')}" href="/orgs">{ICON_ORG}<span>Organizations</span></a>
          <a class="{_nav_cls('search')}" href="/search">{ICON_SEARCH}<span>Code Search</span></a>
        </nav>
        {signed_in_nav}
      </div>
      <div>
        <div class="sidebar-divider"></div>
        <nav class="sidebar-nav-group">
          <a class="{_nav_cls('settings')}" href="/settings">{ICON_SETTINGS}<span>Settings</span></a>
          {github_sync_nav}
        </nav>
      </div>
    </aside>
    """

    return f"""<!DOCTYPE html>
<html lang="en" data-theme="{esc(theme)}" style="{html_style}">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <link rel="icon" type="image/svg+xml" href="{FAVICON_DATA_URI}">
  <title>{esc(title)} · AchillesHub</title>
  <link rel="stylesheet" href="/static/app.css?v={_STATIC_VER}">
</head>
<body{body_cls_attr}>
  <header class="topbar">
    <div class="topbar-inner">
      <div class="topbar-left">
        <button type="button" class="sidebar-toggle" onclick="toggleSidebar()" aria-label="Toggle navigation">{ICON_MENU}</button>
        <a class="brand" href="/">
          <span class="brand-icon">{ICON_BRAND}</span>
          <span>AchillesHub</span>
        </a>
        <form class="nav-search" method="get" action="/search">
          <input type="text" name="q" value="{esc(query)}" placeholder="Search repos &amp; code..." aria-label="Search repositories and code">
        </form>
      </div>
      <div class="nav-links" style="gap:8px;">
        {user_nav}
      </div>
    </div>
  </header>
  <div class="app-shell">
    {sidebar_html}
    <div class="app-main">
      {sub_header}
      <main class="container" style="width:100%;">
        {body_html}
      </main>
      <footer class="footer">
        <span>AchillesHub</span>
        <span>Git Smart HTTP · <a href="/about" style="color:var(--text-secondary);">About</a> · <a href="/api/health" style="color:var(--text-secondary);">API</a></span>
      </footer>
    </div>
  </div>
  <script src="/static/app.js?v={_STATIC_VER}" defer></script>
</body>
</html>"""


def render_language_bar(langs: list[dict[str, Any]], highlight_achilles: bool = False) -> str:
    if not langs:
        return '<p style="color:var(--text-muted);font-size:12.5px;margin:0;">No recognized source files yet.</p>'
    segments = []
    items = []
    for lang in langs:
        pct = lang["percent"]
        color = lang["color"]
        segments.append(
            f'<span class="lang-seg" title="{esc(lang["name"])} {pct}%" '
            f'style="width:{max(pct, 1.0)}%;background:{esc(color)};"></span>'
        )
        ach_tag = _achilles_badge(bool(lang.get("is_achilles")), highlight_achilles)
        items.append(
            f'<span class="lang-item">'
            f'<span class="lang-dot" style="background:{esc(color)};"></span>'
            f'<span>{esc(lang["name"])}</span>{ach_tag}'
            f'<span class="lang-pct">{pct}%</span>'
            f"</span>"
        )
    return f'<div class="lang-bar">{"".join(segments)}</div><div class="lang-list">{"".join(items)}</div>'


def render_dpl_sidebar(
    dpl: dict[str, Any] | None,
    repo_base: str = "",
    ref: str = "main",
) -> str:
    if not dpl:
        return ""
    ver = f' <span class="pill">v{esc(dpl["version"])}</span>' if dpl.get("version") else ""
    lic_href = (
        f'{repo_base}/blob/{quote(ref, safe="")}/{quote(dpl["filename"], safe="/")}'
        if repo_base and dpl.get("filename")
        else ""
    )
    title_html = (
        f'<a href="{lic_href}" style="color:var(--text);font-weight:550;">{esc(dpl["title"])}</a>'
        if lic_href
        else esc(dpl["title"])
    )
    file_html = (
        f'<a href="{lic_href}" style="color:var(--text-muted);">{esc(dpl["filename"])}</a>'
        if lic_href
        else esc(dpl["filename"])
    )
    parts = [
        '<div class="sidebar-section">',
        '<h3 class="sidebar-title">License</h3>',
        f'<div style="font-weight:550;font-size:13px;margin-bottom:2px;">{title_html}{ver}</div>',
        f'<div style="font-size:11.5px;color:var(--text-muted);font-family:var(--font-mono);margin-bottom:8px;">{file_html}</div>',
    ]
    if dpl.get("permit"):
        pills = "".join(f'<span class="pill pill-permit">{esc(p)}</span>' for p in dpl["permit"])
        parts.append(f'<div class="dpl-group"><span class="dpl-label">Permits</span><div class="pill-row">{pills}</div></div>')
    if dpl.get("require"):
        pills = "".join(f'<span class="pill pill-require">{esc(r)}</span>' for r in dpl["require"])
        parts.append(f'<div class="dpl-group"><span class="dpl-label">Requires</span><div class="pill-row">{pills}</div></div>')
    if dpl.get("forbid"):
        pills = "".join(f'<span class="pill pill-forbid">{esc(f)}</span>' for f in dpl["forbid"])
        parts.append(f'<div class="dpl-group"><span class="dpl-label">Forbids</span><div class="pill-row">{pills}</div></div>')
    parts.append("</div>")
    return "".join(parts)


def render_repo_header(
    repo: dict[str, Any],
    active_tab: str,
    ref: str,
    issue_count: int = 0,
    pr_count: int = 0,
    tag_count: int = 0,
    star_count: int = 0,
    is_starred: bool = False,
) -> str:
    owner = repo["owner"]
    name = repo["name"]
    if repo["is_private"]:
        vis = f'<span class="pill">{ICON_LOCK} Private</span>'
    else:
        vis = '<span class="pill">Public</span>'
    sync_pill = ""
    if repo.get("github_url") and repo.get("sync_mode") in ("pull", "bidirectional"):
        mode_lbl = "Bidirectional" if repo["sync_mode"] == "bidirectional" else "Mirror"
        sync_pill = f'<span class="pill">{ICON_SYNC} {mode_lbl}</span>'
    base = f"/{quote(owner)}/{quote(name)}"
    forked_from = (repo.get("forked_from") or "").strip()
    fork_sub = ""
    if forked_from and "/" in forked_from:
        f_owner, f_name = forked_from.split("/", 1)
        fork_sub = (
            f'<div style="font-size:11.5px;color:var(--text-muted);margin:-6px 0 8px;">'
            f'Forked from <a href="/{quote(f_owner)}/{quote(f_name)}" style="color:var(--text-secondary);">{esc(forked_from)}</a>'
            f"</div>"
        )
    fork_count = int(repo.get("fork_count") or 0)
    star_icon = ICON_STAR_FILLED if is_starred else ICON_STAR
    star_label = "Starred" if is_starred else "Star"
    star_cls = "btn-stat starred" if is_starred else "btn-stat"

    return f"""
    <div class="repo-header">
      <div class="repo-header-inner">
        <div class="repo-header-top">
          <div class="repo-breadcrumb">
            <a href="/{quote(owner)}">{esc(owner)}</a>
            <span class="sep">/</span>
            <a class="repo-name" href="{base}">{esc(name)}</a>
            {vis}
            {sync_pill}
          </div>
          <div class="repo-header-actions">
            <form method="post" action="{base}/star" style="margin:0;display:inline;">
              <button class="{star_cls}" type="submit">{star_icon}<span>{star_label}</span><span class="stat-count">{star_count}</span></button>
            </form>
            <form method="post" action="{base}/fork" style="margin:0;display:inline;">
              <button class="btn-stat" type="submit">{ICON_FORK}<span>Fork</span><span class="stat-count">{fork_count}</span></button>
            </form>
          </div>
        </div>
        {fork_sub}
        <div class="repo-tabs">
          <a class="repo-tab {'active' if active_tab == 'code' else ''}" href="{base}">{ICON_CODE}<span>Code</span></a>
          <a class="repo-tab {'active' if active_tab == 'commits' else ''}" href="{base}/commits/{quote(ref, safe='')}">{ICON_COMMIT}<span>Commits</span></a>
          <a class="repo-tab {'active' if active_tab == 'releases' else ''}" href="{base}/releases">{ICON_TAG}<span>Releases</span><span class="tab-count">{tag_count}</span></a>
          <a class="repo-tab {'active' if active_tab == 'issues' else ''}" href="{base}/issues">{ICON_ISSUE}<span>Issues</span><span class="tab-count">{issue_count}</span></a>
          <a class="repo-tab {'active' if active_tab == 'pulls' else ''}" href="{base}/pulls">{ICON_PR}<span>Pull Requests</span><span class="tab-count">{pr_count}</span></a>
          <a class="repo-tab {'active' if active_tab == 'settings' else ''}" href="{base}/settings">{ICON_SETTINGS}<span>Settings</span></a>
        </div>
      </div>
    </div>
    """


def _render_repo_row(r: dict[str, Any], show_owner: bool, highlight_achilles: bool) -> str:
    langs = r.get("languages") or []
    primary = langs[0] if langs else None
    lang_html = ""
    if primary:
        ach = _achilles_badge(bool(primary.get("is_achilles")), highlight_achilles)
        lang_html = (
            f'<span class="lang-item">'
            f'<span class="lang-dot" style="background:{esc(primary["color"])};"></span>'
            f'<span>{esc(primary["name"])}</span>{ach}'
            f'<span class="lang-pct">{primary["percent"]}%</span>'
            f"</span>"
        )
    vis = f'<span class="pill">{ICON_LOCK} Private</span>' if r["is_private"] else '<span class="pill">Public</span>'
    title = f"{esc(r['owner'])} / {esc(r['name'])}" if show_owner else esc(r["name"])
    href = f"/{quote(r['owner'])}/{quote(r['name'])}"
    desc = esc(r["description"]) if r.get("description") else ""
    desc_html = f'<p class="repo-row-desc">{desc}</p>' if desc else ""
    stars = int(r.get("star_count") or 0)
    forks = int(r.get("fork_count") or 0)
    return f"""
    <div class="repo-row">
      <div class="repo-row-main">
        <div class="repo-row-head">
          <a class="repo-row-title" href="{href}">{title}</a>
          {vis}
        </div>
        {desc_html}
      </div>
      <div class="repo-row-meta">
        {lang_html}
        <span class="stat-chip" title="Stars">{ICON_STAR}{stars}</span>
        <span class="stat-chip" title="Forks">{ICON_FORK}{forks}</span>
        <span style="display:inline-flex;align-items:center;gap:4px;color:var(--text-muted);font-family:var(--font-mono);font-size:11.5px;">{ICON_BRANCH}{esc(r['default_branch'])}</span>
      </div>
    </div>
    """


def render_home(
    repos: list[dict[str, Any]],
    orgs: list[dict[str, Any]],
    user: dict[str, Any] | None,
    query: str = "",
    highlight_achilles: bool = False,
    prefs: dict[str, Any] | None = None,
    monthly_leader: dict[str, Any] | None = None,
    feed_mode: bool = False,
    feed_items: list[dict[str, Any]] | None = None,
    about_mode: bool = False,
) -> str:
    # Search results mode (/?q=...)
    if query:
        if repos:
            rows = "".join(_render_repo_row(r, show_owner=True, highlight_achilles=highlight_achilles) for r in repos)
            repos_html = f'<div class="repo-list">{rows}</div>'
        else:
            repos_html = f'<div class="card empty-state">No repositories matched <strong>{esc(query)}</strong>.</div>'
        body = f"""
        <div class="page-toolbar" style="margin-bottom:10px;">
          <div class="page-title-row">
            <h1>Search Results</h1>
            <span class="count-badge">{len(repos)}</span>
          </div>
          <a class="btn btn-sm" href="/search?q={quote(query)}">{ICON_SEARCH} Search code too</a>
        </div>
        {repos_html}
        """
        return render_page("Search", body, user=user, query=query, prefs=prefs, active_nav="home")

    ranked = sorted(
        repos,
        key=lambda r: (
            int(r.get("star_count") or 0) * 3 + int(r.get("fork_count") or 0) * 2,
            str(r.get("last_synced_at") or r.get("created_at") or ""),
            int(r.get("id") or 0),
        ),
        reverse=True,
    )

    monthly_strip = ""
    if monthly_leader:
        ml_href = f"/{quote(monthly_leader['owner'])}/{quote(monthly_leader['name'])}"
        votes = int(monthly_leader.get("votes") or 0)
        v_lbl = f"{votes} vote" if votes == 1 else f"{votes} votes"
        monthly_strip = f"""
        <div class="rotm-inline">
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
            <span class="pill">{ICON_AWARD} Repo of the Month</span>
            <a href="{ml_href}" style="font-weight:600;">{esc(monthly_leader['owner'])} / {esc(monthly_leader['name'])}</a>
            <span class="num" style="color:var(--text-muted);">({v_lbl})</span>
          </div>
          <a href="/monthly" style="color:var(--text-secondary);font-size:12px;">Vote &amp; leaderboard &rarr;</a>
        </div>
        """

    top3_html = ""
    if ranked:
        cards = []
        for r in ranked[:3]:
            href = f"/{quote(r['owner'])}/{quote(r['name'])}"
            r_langs = r.get("languages") or []
            lang_chip = ""
            if r_langs:
                p0 = r_langs[0]
                ach = _achilles_badge(bool(p0.get("is_achilles")), highlight_achilles)
                lang_chip = (
                    f'<span class="lang-item" style="font-size:11.5px;">'
                    f'<span class="lang-dot" style="background:{esc(p0["color"])};"></span>'
                    f'<span>{esc(p0["name"])}</span>{ach}</span>'
                )
            desc_html = (
                f'<div class="org-desc-clamp" style="margin-top:4px;">{esc(r["description"])}</div>'
                if (r.get("description") or "").strip()
                else ""
            )
            cards.append(
                f"""
                <div class="top-repo-card">
                  <div>
                    <a href="{href}" style="font-weight:600;font-size:13.5px;display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">{esc(r['owner'])} / {esc(r['name'])}</a>
                    {desc_html}
                  </div>
                  <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;padding-top:4px;">
                    {lang_chip or '<span></span>'}
                    <div style="display:flex;align-items:center;gap:10px;">
                      <span class="stat-chip">{ICON_STAR}{int(r.get('star_count') or 0)}</span>
                      <span class="stat-chip">{ICON_FORK}{int(r.get('fork_count') or 0)}</span>
                    </div>
                  </div>
                </div>
                """
            )
        top3_html = f"""
        <div style="margin-bottom:18px;">
          <h2 class="section-label">Top Repositories</h2>
          <div class="top-repos-grid">{"".join(cards)}</div>
        </div>
        """
    else:
        top3_html = '<div class="card empty-state">No public repositories hosted yet.</div>'

    # Signed-out homepage or explicit /about: minimalist Obsidian & Vermilion About page
    if not user or about_mode:
        primary_cta = (
            '<a class="btn btn-vermilion" href="/">Open Dashboard</a>'
            if user
            else '<a class="btn btn-vermilion" href="/login">Sign in</a>'
        )
        hero_logo = (
            '<svg width="48" height="48" viewBox="0 0 512 512" fill="none" aria-hidden="true" '
            'style="display:block;border-radius:10px;">'
            '<rect width="512" height="512" rx="76" fill="#18181B"/>'
            '<polygon points="256,88 326,204 256,320 186,204" fill="#FF5A1F"/>'
            '<polygon points="72,390 440,390 512,512 0,512" fill="#FF5A1F"/>'
            '<path d="M242,8 C249,-2 263,-2 270,8 L512,414 L512,512 L440,390 L72,390 L0,512 L0,414 Z '
            'M256,88 L116,320 L396,320 Z" fill="#FAFAFA" fill-rule="evenodd"/>'
            '<rect x="6" y="6" width="500" height="500" rx="70" stroke="rgba(255,255,255,0.14)" stroke-width="12"/>'
            "</svg>"
        )
        body = f"""
        <div class="about-shell">
          <section class="about-hero">
            <div class="about-mark about-enter">{hero_logo}</div>
            <h1 class="about-title" id="about-hero-title" data-tw-text="GitHub, debloated" data-tw-dot=".">GitHub, debloated<span class="dot">.</span></h1>
            <script>
            (function() {{
              var h = document.getElementById('about-hero-title');
              if (!h) return;
              if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
              var txt = h.getAttribute('data-tw-text') || '';
              var dot = h.getAttribute('data-tw-dot') || '';
              h.setAttribute('aria-label', txt + dot);
              h.innerHTML =
                '<span class="about-tw">' +
                  '<span class="about-tw-sizer" aria-hidden="true">' + txt + '<span class="dot">' + dot + '</span></span>' +
                  '<span class="about-tw-live" aria-hidden="true"><span class="about-tw-out"></span><span class="about-tw-caret"></span></span>' +
                '</span>';
              var out = h.querySelector('.about-tw-out');
              var caret = h.querySelector('.about-tw-caret');
              var i = 0;
              function step() {{
                if (i < txt.length) {{
                  i += 1;
                  out.textContent = txt.slice(0, i);
                  var ch = txt.charAt(i - 1);
                  var delay = ch === ' ' ? 72 : 38;
                  setTimeout(step, delay);
                }} else {{
                  if (dot) {{
                    var d = document.createElement('span');
                    d.className = 'dot';
                    d.textContent = dot;
                    out.appendChild(d);
                  }}
                  if (caret) caret.classList.add('is-done');
                }}
              }}
              setTimeout(step, 140);
            }})();
            </script>
            <p class="about-lead about-enter about-enter-2">
              Self-hosted Git over Smart HTTP, two-way GitHub sync, and the <code>ah</code> terminal client.
            </p>
            <div class="about-actions about-enter about-enter-3">
              {primary_cta}
              <a class="about-text-link" href="/orgs">Organizations &rarr;</a>
              <a class="about-text-link" href="/search">Code search &rarr;</a>
            </div>
          </section>

          <section class="about-section" aria-label="Active repositories">
            <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:10px;">
              <h2 class="section-label" style="margin:0;">Public Repositories</h2>
              <span class="count-badge">{len(ranked)}</span>
            </div>
            {"".join([
                '<div class="repo-list">' + "".join(
                    _render_repo_row(r, show_owner=True, highlight_achilles=highlight_achilles)
                    for r in ranked[:10]
                ) + '</div>'
            ]) if ranked else '<div class="card empty-state">No public repositories hosted yet.</div>'}
          </section>

          {"".join([
              '<section class="about-section" aria-label="Organizations">'
              '<div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:10px;">'
              '<h2 class="section-label" style="margin:0;">Organizations</h2>'
              '<a href="/orgs" style="font-size:12px;color:var(--text-secondary);">All organizations &rarr;</a>'
              '</div>'
              '<div style="display:flex;flex-wrap:wrap;gap:8px;">'
              + "".join(
                  f'<a class="pill" href="/{quote(o["name"])}" style="padding:6px 12px;font-size:12.5px;color:var(--text);">'
                  f'{ICON_ORG} <span>{esc(o["name"])}</span>'
                  f'<span class="num" style="color:var(--text-muted);">{int(o.get("repo_count", 0))}</span></a>'
                  for o in orgs[:12]
              )
              + '</div></section>'
          ]) if orgs else ''}
        </div>
        """
        return render_page("About", body, user=user, query=query, prefs=prefs, active_nav="about" if about_mode else "home")

    # Signed-in homepage: 3-column GitHub-style Dashboard
    uname = user["username"]
    disp = (user.get("display_name") or "").strip() or uname
    avatar_url = (user.get("avatar_url") or "").strip()
    avatar_inner = f'<img src="{esc(avatar_url)}" alt="{esc(uname)}">' if avatar_url else esc((uname[:1] or "U").upper())

    mine = [r for r in repos if r["owner"].lower() == uname.lower()]
    followed_org_names = {o["name"].lower() for o in orgs}
    sidebar_repos = mine + [r for r in repos if r["owner"].lower() in followed_org_names]
    if not sidebar_repos:
        sidebar_repos = repos[:12]

    rail_repo_links = []
    for r in sidebar_repos[:14]:
        r_langs = r.get("languages") or []
        dot_color = r_langs[0]["color"] if r_langs else "var(--text-muted)"
        slug = f"{r['owner']}/{r['name']}"
        rail_repo_links.append(
            f'<a class="dash-repo-link" data-repo-name="{esc(slug.lower())}" href="/{quote(r["owner"])}/{quote(r["name"])}">'
            f'<span class="dash-repo-dot" style="background:{esc(dot_color)};"></span>'
            f'<span style="overflow:hidden;text-overflow:ellipsis;">{esc(slug)}</span></a>'
        )
    rail_repos_html = "".join(rail_repo_links) or '<p style="font-size:12px;color:var(--text-muted);margin:0;">No repositories yet.</p>'

    if mine:
        my_rows = "".join(_render_repo_row(r, show_owner=False, highlight_achilles=highlight_achilles) for r in mine[:6])
        my_list_html = f'<div class="repo-list">{my_rows}</div>'
    else:
        my_list_html = """
        <div class="card empty-state" style="padding:24px 18px;">
          <p style="margin:0 0 12px;font-size:13px;">You don&rsquo;t have any repositories yet.</p>
          <div style="display:flex;gap:8px;justify-content:center;">
            <a class="btn btn-sm btn-primary" href="/new">New repository</a>
            <a class="btn btn-sm" href="/import">Import</a>
          </div>
        </div>
        """

    your_repos_html = f"""
    <div style="margin-bottom:20px;">
      <div class="page-toolbar" style="margin-bottom:10px;">
        <div class="page-title-row">
          <h2 class="section-label" style="margin:0;">Your Repositories</h2>
          <span class="count-badge">{len(mine)}</span>
        </div>
        <div style="display:flex;gap:6px;flex-wrap:wrap;">
          {f'<a class="btn btn-sm btn-ghost" href="/{quote(uname)}?tab=repositories">View all ({len(mine)})</a>' if len(mine) > 6 else ''}
        </div>
      </div>
      {my_list_html}
    </div>
    """

    org_rows = "".join(
        f'<div style="padding:8px 0;border-bottom:1px solid var(--border);">'
        f'<div style="display:flex;align-items:center;justify-content:space-between;gap:6px;">'
        f'<a href="/{quote(o["name"])}" style="font-weight:550;font-size:13px;">{esc(o["name"])}</a>'
        f'<span class="count-badge">{int(o.get("repo_count", 0))}</span>'
        f"</div>"
        f'<div class="org-desc-clamp">{esc(o["description"])}</div>'
        f"</div>"
        for o in orgs
    )

    ach_sidebar = ""
    if highlight_achilles:
        lang_badges = "".join(
            f'<span class="pill"><span class="lang-dot" style="background:{esc(l.color)};"></span>{esc(l.name)}</span>'
            for l in ACHILLES_LANGUAGES
        )
        ach_sidebar = f"""
        <div class="sidebar-section">
          <h3 class="sidebar-title">Achilles Languages</h3>
          <div class="pill-row">{lang_badges}</div>
        </div>
        """

    rotm_card = (
        f"""
        <div class="sidebar-section">
          <h3 class="sidebar-title">Repo of the Month</h3>
          <a href="/{quote(monthly_leader['owner'])}/{quote(monthly_leader['name'])}" style="font-weight:600;font-size:13px;display:block;margin-bottom:4px;">{esc(monthly_leader['owner'])} / {esc(monthly_leader['name'])}</a>
          <div style="font-size:12px;color:var(--text-muted);margin-bottom:8px;">Leading with {int(monthly_leader.get('votes') or 0)} vote(s)</div>
          <a href="/monthly" style="font-size:12px;color:var(--text-secondary);">Vote &amp; leaderboard &rarr;</a>
        </div>
        """
        if monthly_leader
        else """
        <div class="sidebar-section">
          <h3 class="sidebar-title">Repo of the Month</h3>
          <p style="font-size:12px;color:var(--text-muted);margin:0 0 8px;">Vote for your favourite repository this month.</p>
          <a href="/monthly" style="font-size:12px;color:var(--text-secondary);">Open leaderboard &rarr;</a>
        </div>
        """
    )

    if feed_mode:
        cards_html = []
        for item in (feed_items or []):
            r = item["repo"]
            href = f"/{quote(r['owner'])}/{quote(r['name'])}"
            r_langs = r.get("languages") or []
            lang_chip = ""
            if r_langs:
                p0 = r_langs[0]
                lang_chip = f'<span class="lang-item" style="font-size:11.5px;"><span class="lang-dot" style="background:{esc(p0["color"])};"></span><span>{esc(p0["name"])}</span></span>'
            ts = str(item.get("timestamp") or "")[:10]
            verb = "pushed to" if item["kind"] == "commit" else "created"
            sha_chip = f'<span class="pill" style="font-family:var(--font-mono);">{esc(item["sha"])}</span>' if item.get("sha") else ""
            star_lbl = "Starred" if item.get("is_starred") else "Star"
            cards_html.append(
                f"""
                <div class="card" style="padding:14px 16px;margin-bottom:10px;">
                  <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:8px;font-size:12.5px;color:var(--text-secondary);">
                    <div><strong style="color:var(--text);">{esc(item['actor'])}</strong> {verb} <a href="{href}" style="font-weight:550;">{esc(r['owner'])}/{esc(r['name'])}</a> {sha_chip}</div>
                    <span class="num" style="color:var(--text-muted);font-size:11.5px;">{esc(ts)}</span>
                  </div>
                  <div style="padding:10px 12px;background:var(--bg);border:1px solid var(--border);border-radius:var(--radius-sm);display:flex;align-items:center;justify-content:space-between;gap:12px;">
                    <div style="min-width:0;">
                      <div style="font-size:13px;font-weight:500;color:var(--text);margin-bottom:4px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">{esc(item['title'])}</div>
                      <div style="display:flex;align-items:center;gap:12px;font-size:11.5px;color:var(--text-muted);">
                        {lang_chip}
                        <span class="stat-chip">{ICON_STAR}{int(r.get('star_count') or 0)}</span>
                        <span class="stat-chip">{ICON_FORK}{int(r.get('fork_count') or 0)}</span>
                      </div>
                    </div>
                    <form method="post" action="{href}/star" style="margin:0;flex-shrink:0;">
                      <button class="btn btn-sm" type="submit">{ICON_STAR} {star_lbl}</button>
                    </form>
                  </div>
                </div>
                """
            )
        center_html = f"""
        <div class="page-toolbar" style="margin-bottom:12px;">
          <div class="page-title-row">
            <h1>Feed</h1>
            <span class="count-badge">{len(cards_html)}</span>
          </div>
          <a class="btn btn-sm" href="/orgs">Manage followed orgs</a>
        </div>
        {"".join(cards_html) or '<div class="card empty-state">No recent activity yet. Follow an organization or push a commit to populate your feed.</div>'}
        {top3_html}
        """
    else:
        center_html = f"""
        <div class="quick-actions-bar" style="margin-bottom:18px;">
          <div style="font-size:16px;font-weight:600;letter-spacing:-0.02em;color:var(--text);">Welcome back, {esc(disp)}</div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;">
            <a class="btn btn-sm btn-primary" href="/new">{ICON_PLUS} New repository</a>
            <a class="btn btn-sm" href="/import">Import</a>
            <a class="btn btn-sm" href="/orgs/new">New org</a>
            <a class="btn btn-sm" href="/search">{ICON_SEARCH} Code search</a>
          </div>
        </div>
        {your_repos_html}
        {top3_html}
        """

    body = f"""
    <div class="dash-grid">
      <aside class="dash-rail">
        <div class="dash-acct">
          <a href="/{quote(uname)}" class="dash-acct-avatar">{avatar_inner}</a>
          <div style="min-width:0;">
            <a href="/{quote(uname)}" style="font-weight:600;font-size:13.5px;color:var(--text);display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">{esc(disp)}</a>
            <div style="font-size:11.5px;color:var(--text-muted);">@{esc(uname)}</div>
          </div>
        </div>
        <div style="display:flex;flex-direction:column;gap:2px;">
          <a class="dash-repo-link" style="{'' if feed_mode else 'background:var(--elevated);font-weight:550;'}" href="/">{ICON_HOME}<span>Home</span></a>
          <a class="dash-repo-link" style="{'background:var(--elevated);font-weight:550;' if feed_mode else ''}" href="/feed">{ICON_COMMIT}<span>Feed</span></a>
          <a class="dash-repo-link" href="/{quote(uname)}">{ICON_USER}<span>Profile</span></a>
          <a class="dash-repo-link" href="/orgs">{ICON_ORG}<span>Organizations</span></a>
          <a class="dash-repo-link" href="/monthly">{ICON_AWARD}<span>Repo of the Month</span></a>
        </div>
        <div style="border-top:1px solid var(--border);padding-top:12px;">
          <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:8px;">
            <span style="font-size:12px;font-weight:600;color:var(--text-secondary);">Top repositories</span>
            <a class="btn btn-sm btn-primary" style="padding:2px 8px;font-size:11.5px;" href="/new">New</a>
          </div>
          <input class="dash-repo-filter" type="search" placeholder="Find a repository…" oninput="document.querySelectorAll('.dash-rail [data-repo-name]').forEach(function(el){{el.style.display=el.dataset.repoName.indexOf(this.value.toLowerCase())>=0?'flex':'none';}}.bind(this))">
          <div>{rail_repos_html}</div>
          {f'<a href="/{quote(uname)}?tab=repositories" style="display:block;margin-top:8px;font-size:11.5px;color:var(--text-muted);">Show more ({len(mine)})</a>' if len(mine) > 14 else ''}
        </div>
      </aside>
      <div>
        {center_html}
      </div>
      <aside class="dash-rail dash-right">
        <div class="sidebar-section">
          <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:8px;">
            <h3 class="sidebar-title" style="margin:0;">Your &amp; Followed Organizations</h3>
            <a href="/orgs/new" style="font-size:11.5px;color:var(--text-secondary);">+ New</a>
          </div>
          {org_rows or '<p style="color:var(--text-muted);font-size:12.5px;margin:0;">You aren&rsquo;t following any organizations yet.</p>'}
          <div style="margin-top:8px;"><a href="/orgs" style="font-size:12px;color:var(--text-secondary);">Browse organizations &rarr;</a></div>
        </div>
        {rotm_card}
        {ach_sidebar}
      </aside>
    </div>
    """
    return render_page("Feed" if feed_mode else "Dashboard", body, user=user, query=query, prefs=prefs, active_nav="home")


def _render_contributions_heatmap(contributions: dict[str, int]) -> str:
    today = datetime.now(timezone.utc).date()
    # Align 53-week grid from the Sunday 52 weeks ago through Saturday of the current week (Sun..Sat rows)
    days_since_sun = (today.weekday() + 1) % 7  # Sun=0, Mon=1, ..., Sat=6
    end_sunday = today - timedelta(days=days_since_sun)
    start_sunday = end_sunday - timedelta(weeks=52)
    num_weeks = 53

    # Restrict contribution counts to the displayed 53-week window up through today
    window_counts: dict[str, int] = {}
    for d_str, cnt in contributions.items():
        try:
            d_obj = date.fromisoformat(d_str)
        except ValueError:
            continue
        if start_sunday <= d_obj <= today and int(cnt) > 0:
            window_counts[d_str] = int(cnt)

    total = sum(window_counts.values())
    max_val = max(window_counts.values()) if window_counts else 0

    def _level(c: int) -> int:
        if c <= 0:
            return 0
        if max_val <= 4:
            return min(c, 4)
        ratio = c / max_val
        if ratio <= 0.25:
            return 1
        if ratio <= 0.5:
            return 2
        if ratio <= 0.75:
            return 3
        return 4

    # Compute month labels aligned to the week column where each month starts
    month_positions: list[tuple[int, str]] = []
    for w in range(num_weeks):
        w_start = start_sunday + timedelta(weeks=w)
        first_in_week: date | None = None
        for offset in range(7):
            day_d = w_start + timedelta(days=offset)
            if day_d <= today and day_d.day == 1:
                first_in_week = day_d
                break
        if first_in_week is not None:
            if not month_positions or (w - month_positions[-1][0]) >= 3:
                month_positions.append((w, first_in_week.strftime("%b")))
        elif w == 0:
            # Label initial month only if week 1 doesn't start a new month
            next_w_has_first = any(
                (start_sunday + timedelta(days=7 + o)).day == 1 for o in range(7)
            )
            if not next_w_has_first:
                month_positions.append((0, w_start.strftime("%b")))

    months_html = "".join(
        f'<span class="contrib-month-lbl" style="grid-column:{w + 1};">{esc(m)}</span>'
        for w, m in month_positions
    )

    weekdays_html = (
        '<span></span>'
        '<span>Mon</span>'
        '<span></span>'
        '<span>Wed</span>'
        '<span></span>'
        '<span>Fri</span>'
        '<span></span>'
    )

    # Emit 53 * 7 cells directly in column-major order for grid-auto-flow: column
    cells_html: list[str] = []
    cur = start_sunday
    for _ in range(num_weeks * 7):
        if cur > today:
            cells_html.append('<span class="contrib-cell contrib-future" aria-hidden="true"></span>')
        else:
            iso = cur.isoformat()
            cnt = int(window_counts.get(iso, 0))
            lvl = _level(cnt)
            cls = f"contrib-cell contrib-l{lvl}" if lvl > 0 else "contrib-cell"
            if cnt == 0:
                tip = f"No contributions on {iso}"
            elif cnt == 1:
                tip = f"1 contribution on {iso}"
            else:
                tip = f"{cnt} contributions on {iso}"
            cells_html.append(f'<span class="{cls}" title="{tip}"></span>')
        cur += timedelta(days=1)

    total_lbl = f"{total} contribution" if total == 1 else f"{total} contributions"
    return f"""
    <div>
      <h2 class="section-label">{total_lbl} in the last year</h2>
      <div class="contrib-card">
        <div class="contrib-scroll">
          <div class="contrib-wrap">
            <div class="contrib-months">{months_html}</div>
            <div class="contrib-body">
              <div class="contrib-weekdays">{weekdays_html}</div>
              <div class="contrib-grid">{"".join(cells_html)}</div>
            </div>
          </div>
        </div>
        <div class="contrib-footer">
          <span>Commit activity across repositories</span>
          <span class="contrib-legend">
            <span>Less</span>
            <span class="contrib-cell"></span>
            <span class="contrib-cell contrib-l1"></span>
            <span class="contrib-cell contrib-l2"></span>
            <span class="contrib-cell contrib-l3"></span>
            <span class="contrib-cell contrib-l4"></span>
            <span>More</span>
          </span>
        </div>
      </div>
    </div>
    """


def _safe_external_href(raw: str) -> tuple[str, str] | None:
    """Return `(href, display_label)` for a user-supplied URL, rejecting unsafe schemes."""
    val = (raw or "").strip()
    if not val:
        return None
    low = val.lower()
    if low.startswith(("javascript:", "data:", "vbscript:")):
        return None
    if low.startswith(("http://", "https://")):
        href = val
        label = val.split("://", 1)[1].rstrip("/")
    else:
        href = f"https://{val}"
        label = val.rstrip("/")
    return href, label or href


def render_owner_profile(
    owner_name: str,
    description: str,
    is_org: bool,
    repos: list[dict[str, Any]],
    user: dict[str, Any] | None,
    highlight_achilles: bool = False,
    org_data: dict[str, Any] | None = None,
    user_data: dict[str, Any] | None = None,
    flash: str = "",
    prefs: dict[str, Any] | None = None,
    profile_readme: dict[str, str] | None = None,
    is_following: bool = False,
    follower_count: int = 0,
    following_count: int = 0,
    followed_orgs: list[dict[str, Any]] | None = None,
    contributions: dict[str, int] | None = None,
    active_tab: str = "overview",
    pinned_repos: list[dict[str, Any]] | None = None,
    starred_repos: list[dict[str, Any]] | None = None,
) -> str:
    flash_html = f'<div class="alert alert-ok">{esc(flash)}</div>' if flash else ""

    if repos:
        rows = "".join(_render_repo_row(r, show_owner=False, highlight_achilles=highlight_achilles) for r in repos)
        list_html = f'<div class="repo-list">{rows}</div>'
    else:
        list_html = '<div class="card empty-state">No visible repositories under this account yet.</div>'

    readme_html = ""
    if profile_readme:
        pr_repo = profile_readme["repo"]
        pr_ref = profile_readme["ref"]
        pr_path = profile_readme["path"]
        rendered_md = render_markdown(profile_readme["content"])
        edit_btn = (
            f'<a class="btn btn-sm" href="/{quote(owner_name)}/{quote(pr_repo)}/edit/{quote(pr_ref)}/{pr_path}">{ICON_EDIT} Edit</a>'
            if user
            else ""
        )
        readme_html = f"""
        <div class="card" style="margin-bottom:18px;">
          <div class="blob-header">
            <span class="blob-meta">
              {ICON_FILE}
              <a href="/{quote(owner_name)}/{quote(pr_repo)}/blob/{quote(pr_ref)}/{pr_path}" style="color:var(--text-secondary);">{esc(pr_repo)}/{esc(pr_path)}</a>
            </span>
            {edit_btn}
          </div>
          <div class="markdown-body">{rendered_md}</div>
        </div>
        """

    # ---- User Profile (GitHub-style 2-column layout) ----
    if not is_org:
        uinfo = user_data or {}
        display_name = (uinfo.get("display_name") or "").strip() or owner_name
        avatar_url = (uinfo.get("avatar_url") or "").strip()
        pronouns = (uinfo.get("pronouns") or "").strip()
        status_text = (uinfo.get("status_text") or "").strip()
        company = (uinfo.get("company") or "").strip()
        location = (uinfo.get("location") or "").strip()
        website = (uinfo.get("website") or "").strip()
        social_links_raw = (uinfo.get("social_links") or "").strip()
        initial = esc((owner_name[:1] or "U").upper())
        if avatar_url:
            avatar_html = f'<div class="profile-avatar"><img class="profile-avatar-img" src="{esc(avatar_url)}" alt="{esc(owner_name)}"></div>'
        else:
            avatar_html = f'<div class="profile-avatar">{initial}</div>'

        handle_suffix = f' &middot; {esc(pronouns)}' if pronouns else ""
        status_html = (
            f'<div class="profile-status">{ICON_STATUS}<span>{esc(status_text)}</span></div>'
            if status_text
            else ""
        )

        is_self = bool(user and user["username"].lower() == owner_name.lower())
        action_btns: list[str] = []
        if is_self:
            action_btns.append(
                '<a class="btn" href="/settings/profile" style="width:100%;justify-content:center;">Edit profile</a>'
            )
            if (user.get("github_login") or "").strip() or user.get("is_admin"):
                action_btns.append(
                    f"""
                    <form method="post" action="/settings/sync-my-github" style="margin:0;">
                      <button class="btn" type="submit" style="width:100%;">{ICON_SYNC} Sync GitHub repos</button>
                    </form>
                    """
                )
        elif user:
            f_cls = "btn" if is_following else "btn btn-primary"
            f_lbl = "Following" if is_following else "Follow"
            action_btns.append(
                f"""
                <form method="post" action="/{quote(owner_name)}/follow" style="margin:0;">
                  <button class="{f_cls}" type="submit" style="width:100%;">{f_lbl}</button>
                </form>
                """
            )
        follow_btn_html = (
            f'<div style="display:flex;flex-direction:column;gap:6px;">{"".join(action_btns)}</div>'
            if action_btns
            else ""
        )

        bio_html = f'<p style="margin:0;color:var(--text-secondary);font-size:13px;line-height:1.5;">{esc(description)}</p>' if description else ""
        flw_lbl = "follower" if follower_count == 1 else "followers"
        stats_html = (
            f'<div class="profile-stats">'
            f'{ICON_PEOPLE}'
            f'<span><strong class="num">{follower_count}</strong> {flw_lbl}</span>'
            f'<span>&middot;</span>'
            f'<span><strong class="num">{following_count}</strong> following</span>'
            f"</div>"
        )

        meta_rows: list[str] = []
        if company:
            meta_rows.append(f'<div class="profile-meta-item">{ICON_COMPANY}<span>{esc(company)}</span></div>')
        if location:
            meta_rows.append(f'<div class="profile-meta-item">{ICON_LOCATION}<span>{esc(location)}</span></div>')
        if website:
            parsed_w = _safe_external_href(website)
            if parsed_w:
                whref, wlbl = parsed_w
                meta_rows.append(
                    f'<div class="profile-meta-item">{ICON_LINK}'
                    f'<a href="{esc(whref)}" target="_blank" rel="noopener">{esc(wlbl)}</a></div>'
                )
        if social_links_raw:
            for line in social_links_raw.splitlines():
                parsed_s = _safe_external_href(line)
                if parsed_s:
                    shref, slbl = parsed_s
                    meta_rows.append(
                        f'<div class="profile-meta-item">{ICON_LINK}'
                        f'<a href="{esc(shref)}" target="_blank" rel="noopener">{esc(slbl)}</a></div>'
                    )
        meta_block = f'<div class="profile-meta-list">{"".join(meta_rows)}</div>' if meta_rows else ""

        orgs_block = ""
        f_orgs = followed_orgs or []
        if f_orgs:
            tiles = "".join(
                f'<a class="profile-org-tile" href="/{quote(o["name"])}" title="{esc(o.get("display_name") or o["name"])}">'
                f'{esc((o["name"][:2] or "O").upper())}'
                f"</a>"
                for o in f_orgs
            )
            orgs_block = f"""
            <div style="border-top:1px solid var(--border);padding-top:12px;">
              <h3 class="sidebar-title">Organizations</h3>
              <div class="profile-org-grid">{tiles}</div>
            </div>
            """

        starred_list = starred_repos if starred_repos is not None else []
        tab_mode = active_tab if active_tab in ("overview", "repositories", "stars") else "overview"
        tabs_html = f"""
        <nav class="profile-tabs" aria-label="Profile sections">
          <a class="profile-tab {'active' if tab_mode == 'overview' else ''}" href="/{quote(owner_name)}">{ICON_HOME}<span>Overview</span></a>
          <a class="profile-tab {'active' if tab_mode == 'repositories' else ''}" href="/{quote(owner_name)}?tab=repositories">{ICON_REPO}<span>Repositories</span><span class="tab-count">{len(repos)}</span></a>
          <a class="profile-tab {'active' if tab_mode == 'stars' else ''}" href="/{quote(owner_name)}?tab=stars">{ICON_STAR}<span>Stars</span><span class="tab-count">{len(starred_list)}</span></a>
        </nav>
        """

        if tab_mode == "repositories":
            right_content = list_html
        elif tab_mode == "stars":
            if starred_list:
                s_rows = "".join(_render_repo_row(r, show_owner=True, highlight_achilles=highlight_achilles) for r in starred_list)
                right_content = f'<div class="repo-list">{s_rows}</div>'
            else:
                right_content = '<div class="card empty-state">No starred repositories yet.</div>'
        else:
            # Pinned: use custom pinned_repos if set, otherwise fallback to top 6 of user's repos
            if pinned_repos:
                display_pinned = pinned_repos[:6]
            else:
                display_pinned = sorted(
                    repos,
                    key=lambda r: (
                        int(r.get("star_count") or 0) * 3 + int(r.get("fork_count") or 0) * 2,
                        str(r.get("last_synced_at") or r.get("created_at") or ""),
                        int(r.get("id") or 0),
                    ),
                    reverse=True,
                )[:6]

            customize_link = (
                '<a class="pinned-customize-link" href="/settings/pins">Customize your pins</a>'
                if is_self
                else ""
            )
            pinned_html = ""
            if display_pinned:
                p_cards: list[str] = []
                for r in display_pinned:
                    href = f"/{quote(r['owner'])}/{quote(r['name'])}"
                    vis = '<span class="pill">Private</span>' if r["is_private"] else '<span class="pill">Public</span>'
                    r_langs = r.get("languages") or []
                    lang_chip = ""
                    if r_langs:
                        p0 = r_langs[0]
                        ach = _achilles_badge(bool(p0.get("is_achilles")), highlight_achilles)
                        lang_chip = (
                            f'<span class="lang-item" style="font-size:11.5px;">'
                            f'<span class="lang-dot" style="background:{esc(p0["color"])};"></span>'
                            f'<span>{esc(p0["name"])}</span>{ach}</span>'
                        )
                    show_cross_owner = r["owner"].lower() != owner_name.lower()
                    title_inner = (
                        f'<span style="color:var(--text-muted);font-weight:400;">{esc(r["owner"])}/</span>{esc(r["name"])}'
                        if show_cross_owner
                        else esc(r["name"])
                    )
                    p_cards.append(
                        f"""
                        <div class="pinned-card">
                          <div>
                            <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
                              <a href="{href}" style="display:inline-flex;align-items:center;gap:6px;font-weight:600;font-size:13.5px;min-width:0;">
                                {ICON_REPO}
                                <span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">{title_inner}</span>
                              </a>
                              {vis}
                            </div>
                            {f'<div class="org-desc-clamp" style="margin-top:6px;">{esc(r["description"])}</div>' if (r.get("description") or "").strip() else ""}
                          </div>
                          <div style="display:flex;align-items:center;gap:12px;font-size:12px;color:var(--text-secondary);">
                            {lang_chip}
                            <span class="stat-chip">{ICON_STAR}{int(r.get('star_count') or 0)}</span>
                            <span class="stat-chip">{ICON_FORK}{int(r.get('fork_count') or 0)}</span>
                          </div>
                        </div>
                        """
                    )
                pinned_html = f"""
                <div>
                  <div class="pinned-header">
                    <h2 class="section-label">Pinned</h2>
                    {customize_link}
                  </div>
                  <div class="pinned-grid">{"".join(p_cards)}</div>
                </div>
                """
            else:
                pinned_header = (
                    f'<div class="pinned-header"><h2 class="section-label">Pinned</h2>{customize_link}</div>'
                    if is_self
                    else ""
                )
                pinned_html = f'{pinned_header}<div class="card empty-state" style="margin-bottom:18px;">No public repositories yet.</div>'

            heatmap_html = _render_contributions_heatmap(contributions or {})
            right_content = f"{readme_html}{pinned_html}{heatmap_html}"

        body = f"""
        {flash_html}
        <div class="profile-layout">
          <aside class="profile-sidebar">
            {avatar_html}
            <div class="profile-names">
              <h1>{esc(display_name)}</h1>
              <div class="profile-handle">{esc(owner_name)}{handle_suffix}</div>
            </div>
            {status_html}
            {bio_html}
            {follow_btn_html}
            {stats_html}
            {meta_block}
            {orgs_block}
          </aside>
          <div>
            {tabs_html}
            {right_content}
          </div>
        </div>
        """
        return render_page(owner_name, body, user=user, prefs=prefs)

    # ---- Organization Profile ----
    badge = '<span class="pill">Organization</span>'
    meta_bits: list[str] = []
    flw_lbl = "follower" if follower_count == 1 else "followers"
    meta_bits.append(f'<span class="stat-chip">{ICON_PEOPLE}<span class="num">{follower_count}</span> {flw_lbl}</span>')
    if org_data:
        if org_data.get("website"):
            w = org_data["website"]
            meta_bits.append(f'<a href="{esc(w)}" target="_blank" rel="noopener" style="color:var(--text-secondary);">{esc(w)}</a>')
        if org_data.get("github_org"):
            gh = org_data["github_org"]
            meta_bits.append(f'<span class="pill">{ICON_SYNC} GitHub: {esc(gh)}</span>')
        if org_data.get("last_synced_at"):
            meta_bits.append(f'<span style="font-size:12px;color:var(--text-muted);">Last synced <span class="num">{esc(org_data["last_synced_at"][:16].replace("T", " "))}</span></span>')

    meta_html = (
        f'<div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin:-8px 0 14px;font-size:12.5px;">{" ".join(meta_bits)}</div>'
        if meta_bits
        else ""
    )

    org_actions = ""
    if user:
        f_cls = "btn btn-sm" if is_following else "btn btn-sm btn-primary"
        f_lbl = "Following" if is_following else "Follow"
        follow_form = f"""
        <form method="post" action="/{quote(owner_name)}/follow" style="margin:0;display:inline;">
          <button class="{f_cls}" type="submit">{f_lbl}</button>
        </form>
        """
        sync_btn = ""
        admin_org_btns = ""
        if user.get("is_admin"):
            if org_data and org_data.get("github_org"):
                sync_btn = f"""
                <form method="post" action="/{quote(owner_name)}/sync" style="margin:0;display:inline;">
                  <button class="btn btn-sm" type="submit">{ICON_SYNC} Sync from GitHub</button>
                </form>
                """
            admin_org_btns = f"""
            {sync_btn}
            <a class="btn btn-sm" href="/{quote(owner_name)}/settings">{ICON_SETTINGS} Org Settings</a>
            <a class="btn btn-sm" href="/import">Import</a>
            <a class="btn btn-sm btn-primary" href="/new">New</a>
            """
        org_actions = f"""
        {follow_form}
        {admin_org_btns}
        """

    desc_html = f'<p style="margin:0 0 14px;color:var(--text-secondary);font-size:13px;">{esc(description)}</p>' if description else ""
    display = (org_data.get("display_name") if org_data else "") or owner_name

    body = f"""
    {flash_html}
    <div class="page-toolbar">
      <div class="page-title-row">
        <h1>{esc(display)}</h1>
        {badge}
        <span class="count-badge">{len(repos)}</span>
      </div>
      <div style="display:flex;gap:8px;flex-wrap:wrap;">
        {org_actions}
      </div>
    </div>
    {desc_html}
    {meta_html}
    {readme_html}
    {list_html}
    """
    return render_page(owner_name, body, user=user, prefs=prefs, active_nav="orgs")


def render_repo_tree(
    repo: dict[str, Any],
    ref: str,
    subpath: str,
    branches: list[str],
    tags: list[str],
    entries: list[dict[str, Any]],
    languages: list[dict[str, Any]],
    dpl: dict[str, Any] | None,
    readme: tuple[str, str] | None,
    clone_url: str,
    latest_commit: dict[str, Any] | None,
    is_empty: bool,
    issue_count: int,
    pr_count: int,
    user: dict[str, Any] | None,
    highlight_achilles: bool = False,
    star_count: int = 0,
    is_starred: bool = False,
    prefs: dict[str, Any] | None = None,
    can_write: bool = False,
) -> str:
    p = normalize_prefs(prefs)
    owner = repo["owner"]
    name = repo["name"]
    base = f"/{quote(owner)}/{quote(name)}"
    sub_header = render_repo_header(
        repo,
        "code",
        ref,
        issue_count=issue_count,
        pr_count=pr_count,
        tag_count=len(tags),
        star_count=star_count,
        is_starred=is_starred,
    )

    branch_opts = "".join(
        f'<option value="{base}/tree/{quote(b, safe="")}" {"selected" if b == ref else ""}>{esc(b)}</option>'
        for b in (branches or [ref])
    )

    if is_empty:
        main_col = f"""
        <div class="card" style="padding:20px 22px;">
          <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:8px;">
            <h2 style="margin:0;font-size:15px;">Quick setup — empty repository</h2>
            <a class="btn btn-sm btn-primary" href="{base}/new-file/{quote(ref, safe='')}?name=README.md">{ICON_PLUS} Create README.md</a>
          </div>
          <p style="color:var(--text-secondary);margin:0 0 14px;font-size:13px;">Push an existing Git repository over Smart HTTP:</p>
          <pre style="background:var(--bg);border:1px solid var(--border);border-radius:var(--radius);padding:12px 14px;overflow-x:auto;font-family:var(--font-mono);font-size:12px;margin:0;">git init -b main
git add .
git commit -m "Initial commit"
git remote add origin {esc(clone_url)}
git push -u origin main</pre>
        </div>
        """
    else:
        rows: list[str] = []
        if subpath:
            parent = "/".join(subpath.strip("/").split("/")[:-1])
            parent_url = f"{base}/tree/{quote(ref, safe='')}/{quote(parent, safe='/')}" if parent else f"{base}/tree/{quote(ref, safe='')}"
            rows.append(
                f'<tr class="tree-row"><td class="tree-icon">{ICON_UP}</td><td class="tree-name"><a href="{parent_url}">..</a></td><td class="tree-size"></td></tr>'
            )
        for e in entries:
            is_dir = e["type"] == "tree"
            icon = ICON_FOLDER if is_dir else ICON_FILE
            href = (
                f"{base}/tree/{quote(ref, safe='')}/{quote(e['path'], safe='/')}"
                if is_dir
                else f"{base}/blob/{quote(ref, safe='')}/{quote(e['path'], safe='/')}"
            )
            size_txt = "" if is_dir else fmt_size(e["size"])
            rows.append(
                f'<tr class="tree-row">'
                f'<td class="tree-icon">{icon}</td>'
                f'<td class="tree-name"><a href="{href}">{esc(e["name"])}{"/" if is_dir else ""}</a></td>'
                f'<td class="tree-size">{size_txt}</td>'
                f"</tr>"
            )

        commit_strip = ""
        if latest_commit:
            commit_strip = f"""
            <div class="blob-header">
              <div style="display:flex;align-items:center;gap:8px;min-width:0;">
                <strong style="font-size:12.5px;color:var(--text);">{esc(latest_commit['author'])}</strong>
                <span style="color:var(--text-secondary);font-size:12.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">{esc(latest_commit['subject'])}</span>
              </div>
              <a class="sha-pill" href="{base}/commit/{esc(latest_commit['sha'])}">{esc(latest_commit['short_sha'])}</a>
            </div>
            """

        readme_card = ""
        if readme:
            r_name, r_text = readme
            if p["readme_mode"] == "raw":
                rendered = f'<pre style="margin:0;white-space:pre-wrap;font-family:var(--font-mono);font-size:var(--code-font-size);">{esc(r_text)}</pre>'
            else:
                rendered = render_markdown(r_text) if r_name.lower().endswith((".md", ".markdown")) else f"<pre>{esc(r_text)}</pre>"
            r_path = f"{subpath.strip('/')}/{r_name}" if subpath.strip("/") else r_name
            readme_card = f"""
            <div class="card" style="margin-top:16px;">
              <div class="blob-header">
                <span class="blob-meta">{esc(r_name)}</span>
                <a class="btn btn-sm" href="{base}/edit/{quote(ref, safe='')}/{quote(r_path, safe='/')}">{ICON_EDIT} Edit</a>
              </div>
              <div class="markdown-body">{rendered}</div>
            </div>
            """

        path_crumb = f'<span style="color:var(--text-secondary);font-family:var(--font-mono);font-size:12px;">/{esc(subpath)}</span>' if subpath else ""
        b_cnt = len(branches)
        t_cnt = len(tags)
        b_lbl = f"{b_cnt} branch" if b_cnt == 1 else f"{b_cnt} branches"
        t_lbl = f"{t_cnt} tag" if t_cnt == 1 else f"{t_cnt} tags"
        ref_q = quote(ref, safe="")
        sub_suffix = f"/{quote(subpath, safe='/')}" if subpath else ""

        branch_items = "".join(
            f'<a class="ref-item {"active" if b == ref else ""}" data-ref-name="{esc(b)}" '
            f'href="{base}/tree/{quote(b, safe="")}{sub_suffix}">'
            f'<span>{esc(b)}</span>{"<span>✓</span>" if b == ref else ""}</a>'
            for b in (branches or [ref])
        )
        tag_items = (
            "".join(
                f'<a class="ref-item {"active" if t == ref else ""}" data-ref-name="{esc(t)}" '
                f'href="{base}/tree/{quote(t, safe="")}{sub_suffix}">'
                f'<span>{esc(t)}</span>{"<span>✓</span>" if t == ref else ""}</a>'
                for t in tags
            )
            if tags
            else '<div style="padding:10px 12px;font-size:12px;color:var(--text-muted);">No tags yet.</div>'
        )
        create_branch_form = ""
        if can_write:
            create_branch_form = f"""
            <form class="ref-create-form" method="post" action="{base}/branches">
              <input type="hidden" name="source_ref" value="{esc(ref)}">
              <input type="text" name="name" required placeholder="New branch from {esc(ref)}">
              <button type="submit" class="btn btn-sm btn-primary">Create</button>
            </form>
            """

        ref_switcher = f"""
        <details class="ref-menu">
          <summary class="btn btn-sm" aria-label="Switch branch or tag">
            {ICON_BRANCH}
            <span style="font-family:var(--font-mono);">{esc(ref)}</span>
            <span style="font-size:10px;color:var(--text-muted);">▾</span>
          </summary>
          <div class="ref-popover">
            <div class="ref-filter-wrap">
              <input type="search" class="ref-filter" placeholder="Filter branches or tags…" oninput="filterRefList(this)" aria-label="Filter branches or tags">
            </div>
            <div class="ref-tabs" role="tablist">
              <button type="button" class="ref-tab active" data-tab="branches" onclick="switchRefTab(this, 'branches')">Branches ({b_cnt})</button>
              <button type="button" class="ref-tab" data-tab="tags" onclick="switchRefTab(this, 'tags')">Tags ({t_cnt})</button>
            </div>
            <div class="ref-list" data-tab="branches">{branch_items}</div>
            <div class="ref-list" data-tab="tags" style="display:none;">{tag_items}</div>
            {create_branch_form}
          </div>
        </details>
        """

        main_col = f"""
        <div class="tree-toolbar">
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
            {ref_switcher}
            <span class="num" style="font-size:12px;color:var(--text-muted);">{b_lbl} · {t_lbl}</span>
            {path_crumb}
          </div>
          <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
            <a class="btn btn-sm" href="{base}/new-file/{ref_q}">{ICON_PLUS} Add file</a>
            <details class="download-menu">
              <summary class="btn btn-sm">{ICON_DOWNLOAD} Download</summary>
              <div class="download-popover">
                <a href="{base}/archive/{ref_q}.tar.gz"><span>Source (.tar.gz)</span></a>
                <a href="{base}/archive/{ref_q}.zip"><span>Source (.zip)</span></a>
              </div>
            </details>
            <div class="clone-box">
              <input type="text" readonly value="{esc(clone_url)}" aria-label="Git clone URL">
              <button type="button" onclick="copyCloneUrl(this)">Copy</button>
            </div>
          </div>
        </div>
        <div class="card">
          {commit_strip}
          <table class="tree-table"><tbody>{"".join(rows)}</tbody></table>
        </div>
        {readme_card}
        """

    sync_sidebar = ""
    if repo.get("github_url"):
        mode_lbl = repo.get("sync_mode") or "off"
        sync_sidebar = f"""
        <div class="sidebar-section">
          <h3 class="sidebar-title">GitHub Sync</h3>
          <div style="font-size:12px;color:var(--text-secondary);word-break:break-all;margin-bottom:6px;">
            <a href="{esc(repo['github_url'])}" target="_blank" rel="noopener" style="color:var(--text-secondary);">{esc(repo['github_url'])}</a>
          </div>
          <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
            <span class="pill">{esc(mode_lbl)}</span>
            {f'<span style="font-size:11.5px;color:var(--text-muted);">{esc(repo["last_sync_status"])}</span>' if repo.get("last_sync_status") else ''}
          </div>
        </div>
        """

    ref_q_side = quote(ref, safe="")
    desc_val = (repo.get("description") or "").strip()
    about_edit_btn = (
        '<button type="button" class="btn btn-sm btn-ghost" style="padding:2px 6px;font-size:11.5px;" '
        'onclick="toggleAboutEdit()" aria-label="Edit description">Edit</button>'
        if can_write
        else ""
    )
    if desc_val:
        about_desc_html = f'<p id="about-desc-text" style="margin:0;color:var(--text-secondary);font-size:13px;">{esc(desc_val)}</p>'
    elif can_write:
        about_desc_html = (
            '<p id="about-desc-text" style="margin:0;font-size:12.5px;">'
            '<button type="button" class="btn btn-sm btn-ghost" style="padding:0;color:var(--text-muted);" '
            'onclick="toggleAboutEdit()">Add description</button></p>'
        )
    else:
        about_desc_html = ""

    about_form_html = ""
    if can_write:
        about_form_html = f"""
        <form id="about-edit-form" method="post" action="{base}/about" style="display:none;margin-top:8px;">
          <input type="text" name="description" value="{esc(desc_val)}" placeholder="Short repository description" style="width:100%;background:var(--bg);border:1px solid var(--border);border-radius:var(--radius-sm);padding:6px 8px;color:var(--text);font-size:12.5px;margin-bottom:6px;">
          <div style="display:flex;gap:6px;">
            <button type="submit" class="btn btn-sm btn-primary">Save</button>
            <button type="button" class="btn btn-sm" onclick="toggleAboutEdit()">Cancel</button>
          </div>
        </form>
        """

    about_quick_links: list[str] = []
    if can_write and not dpl:
        about_quick_links.append(
            f'<a href="{base}/new-file/{ref_q_side}?template=license" style="display:inline-flex;align-items:center;gap:5px;font-size:12px;color:var(--text-secondary);">{ICON_PLUS} Add a license</a>'
        )
    if can_write and not readme and not subpath:
        about_quick_links.append(
            f'<a href="{base}/new-file/{ref_q_side}?name=README.md" style="display:inline-flex;align-items:center;gap:5px;font-size:12px;color:var(--text-secondary);">{ICON_PLUS} Add a README</a>'
        )
    about_links_html = (
        '<div style="display:flex;flex-direction:column;gap:5px;margin-top:10px;">' + "".join(about_quick_links) + "</div>"
        if about_quick_links
        else ""
    )

    sidebar = f"""
    <aside>
      <div class="sidebar-section">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;margin-bottom:6px;">
          <h3 class="sidebar-title" style="margin:0;">About</h3>
          {about_edit_btn}
        </div>
        {about_desc_html}
        {about_form_html}
        {about_links_html}
      </div>
      <div class="sidebar-section">
        <h3 class="sidebar-title">Languages</h3>
        {render_language_bar(languages, highlight_achilles=highlight_achilles)}
      </div>
      {render_dpl_sidebar(dpl, repo_base=base, ref=ref)}
      {sync_sidebar}
    </aside>
    """

    body = f'<div class="grid-main"><div>{main_col}</div>{sidebar}</div>'
    return render_page(f"{owner}/{name}", body, user=user, sub_header=sub_header, prefs=prefs)


def render_blob_view(
    repo: dict[str, Any],
    ref: str,
    filepath: str,
    size_bytes: int,
    lang: LanguageSpec | None,
    highlighted_html: str | None,
    is_binary: bool,
    explain_data: dict[str, Any] | None,
    issue_count: int,
    pr_count: int,
    user: dict[str, Any] | None,
    highlight_achilles: bool = False,
    tag_count: int = 0,
    star_count: int = 0,
    is_starred: bool = False,
    prefs: dict[str, Any] | None = None,
    can_write: bool = False,
) -> str:
    owner = repo["owner"]
    name = repo["name"]
    base = f"/{quote(owner)}/{quote(name)}"
    sub_header = render_repo_header(
        repo,
        "code",
        ref,
        issue_count=issue_count,
        pr_count=pr_count,
        tag_count=tag_count,
        star_count=star_count,
        is_starred=is_starred,
    )

    parts = filepath.strip("/").split("/")
    crumbs = [f'<a href="{base}/tree/{quote(ref, safe="")}">{esc(name)}</a>']
    acc = []
    for idx, p in enumerate(parts):
        acc.append(p)
        if idx < len(parts) - 1:
            crumbs.append(f'<a href="{base}/tree/{quote(ref, safe="")}/{quote("/".join(acc), safe="/")}">{esc(p)}</a>')
        else:
            crumbs.append(f'<strong>{esc(p)}</strong>')

    lang_pill = ""
    if lang:
        ach = _achilles_badge(lang.is_achilles, highlight_achilles)
        lang_pill = (
            f'<span class="lang-item" style="font-family:var(--font-sans);font-size:12px;">'
            f'<span class="lang-dot" style="background:{esc(lang.color)};"></span>'
            f'<span>{esc(lang.name)}</span>{ach}'
            f"</span>"
        )

    raw_url = f"{base}/raw/{quote(ref, safe='')}/{quote(filepath, safe='/')}"
    edit_url = f"{base}/edit/{quote(ref, safe='')}/{quote(filepath, safe='/')}"
    history_url = f"{base}/commits/{quote(ref, safe='')}/{quote(filepath, safe='/')}"
    blame_url = f"{base}/blame/{quote(ref, safe='')}/{quote(filepath, safe='/')}"
    del_url = f"{base}/delete-file/{quote(ref, safe='')}/{quote(filepath, safe='/')}"
    edit_btn = "" if is_binary else f'<a class="btn btn-sm" href="{edit_url}">{ICON_EDIT} Edit</a>'
    blame_btn = "" if is_binary else f'<a class="btn btn-sm" href="{blame_url}">Blame</a>'
    copy_blob_btn = "" if is_binary else '<button type="button" class="btn btn-sm" onclick="copyBlobCode(this)">Copy</button>'
    delete_btn = (
        f'<form method="post" action="{del_url}" style="margin:0;" onsubmit="return confirm(\'Delete {esc(filepath)}?\');">'
        '<button type="submit" class="btn btn-sm btn-danger">Delete</button></form>'
        if can_write
        else ""
    )
    if is_binary:
        content_block = f'<div class="empty-state">Binary file ({fmt_size(size_bytes)}). <a href="{raw_url}">Download raw</a></div>'
    else:
        content_block = f'<div class="code-scroll">{highlighted_html}</div>'

    body = f"""
    <div style="margin-bottom:12px;font-size:13px;display:flex;align-items:center;gap:6px;flex-wrap:wrap;color:var(--text-secondary);">
      {' <span style="color:var(--text-muted);">/</span> '.join(crumbs)}
    </div>
    <div class="card">
      <div class="blob-header">
        <div class="blob-meta">
          {lang_pill}
          <span class="num">{fmt_size(size_bytes)}</span>
        </div>
        <div style="display:flex;gap:6px;align-items:center;flex-wrap:wrap;">
          {copy_blob_btn}
          {edit_btn}
          <a class="btn btn-sm" href="{history_url}">History</a>
          {blame_btn}
          <a class="btn btn-sm" href="{raw_url}">Raw</a>
          {delete_btn}
        </div>
      </div>
      {content_block}
    </div>
    """
    return render_page(f"{filepath} · {owner}/{name}", body, user=user, sub_header=sub_header, prefs=prefs)


_HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def _parse_labels(raw: str | None) -> list[str]:
    if not raw:
        return []
    return list(dict.fromkeys(x.strip() for x in str(raw).split(",") if x.strip()))


def _render_label_chips(raw: str | None, filter_base_url: str = "", active_label: str = "") -> str:
    labels = _parse_labels(raw)
    if not labels:
        return ""
    chips: list[str] = []
    act = active_label.strip().lower()
    for lbl in labels:
        cls = "label-chip active" if act and lbl.lower() == act else "label-chip"
        if filter_base_url:
            sep = "&" if "?" in filter_base_url else "?"
            chips.append(f'<a class="{cls}" href="{filter_base_url}{sep}label={quote(lbl)}">{esc(lbl)}</a>')
        else:
            chips.append(f'<span class="{cls}">{esc(lbl)}</span>')
    return " " + " ".join(chips)


def render_diff_html(
    diff_text: str,
    line_comments: list[dict[str, Any]] | None = None,
    comment_action: str = "",
) -> str:
    if not diff_text.strip():
        return '<div class="empty-state">No diff changes.</div>'
    comments_by_pos: dict[tuple[str, int], list[dict[str, Any]]] = {}
    for c in (line_comments or []):
        key = (str(c.get("filepath") or ""), int(c.get("line_num") or 0))
        comments_by_pos.setdefault(key, []).append(c)

    lines_html: list[str] = []
    current_file = ""
    new_line = 0
    form_idx = 0
    for line in diff_text.splitlines():
        cls = "diff-line"
        track_line: int | None = None
        if line.startswith("+++ "):
            cls += " diff-hunk"
            path_part = line[4:].strip()
            if path_part.startswith("b/"):
                path_part = path_part[2:]
            current_file = "" if path_part == "/dev/null" else path_part
            new_line = 0
        elif line.startswith("--- "):
            cls += " diff-hunk"
        elif line.startswith("@@"):
            cls += " diff-hunk"
            m = _HUNK_RE.match(line)
            if m:
                new_line = int(m.group(1))
        elif line.startswith("+"):
            cls += " diff-add"
            if current_file and new_line > 0:
                track_line = new_line
                new_line += 1
        elif line.startswith("-"):
            cls += " diff-del"
        else:
            if current_file and new_line > 0 and (line.startswith(" ") or line == ""):
                track_line = new_line
                new_line += 1

        if track_line is not None and current_file and comment_action:
            form_idx += 1
            fid = f"icf-{form_idx}"
            lines_html.append(
                f'<div class="diff-line-wrap">'
                f'<button type="button" class="diff-comment-btn" data-target="{fid}" '
                f'onclick="toggleInlineCommentForm(this)" title="Comment on {esc(current_file)}:{track_line}">+</button>'
                f'<div class="{cls}">{esc(line)}</div>'
                f'</div>'
            )
            lines_html.append(
                f'<form id="{fid}" class="inline-comment-form" method="post" action="{comment_action}" style="display:none;">'
                f'<input type="hidden" name="filepath" value="{esc(current_file)}">'
                f'<input type="hidden" name="line_num" value="{track_line}">'
                f'<div style="font-size:11.5px;color:var(--text-muted);margin-bottom:6px;font-family:var(--font-mono);">{esc(current_file)}:{track_line}</div>'
                f'<textarea name="body" required rows="2" placeholder="Leave an inline comment…" style="width:100%;background:var(--bg);border:1px solid var(--border);border-radius:var(--radius-sm);padding:6px 8px;color:var(--text);font-size:12.5px;margin-bottom:6px;"></textarea>'
                f'<div style="display:flex;gap:6px;">'
                f'<button type="submit" class="btn btn-sm btn-primary">Comment</button>'
                f'<button type="button" class="btn btn-sm" onclick="this.closest(\'form\').style.display=\'none\'">Cancel</button>'
                f'</div></form>'
            )
        else:
            lines_html.append(f'<div class="{cls}">{esc(line)}</div>')

        if track_line is not None and current_file:
            for cm in comments_by_pos.get((current_file, track_line), []):
                lines_html.append(
                    f'<div class="inline-comment-box" data-filepath="{esc(current_file)}" data-line="{track_line}">'
                    f'<div class="inline-comment-meta"><strong>{esc(cm.get("author") or "user")}</strong> · '
                    f'<span style="font-family:var(--font-mono);">{esc(current_file)}:{track_line}</span> · '
                    f'<span class="num">{esc(str(cm.get("created_at") or "")[:10])}</span></div>'
                    f'<div class="markdown-body" style="padding:0;">{render_markdown(cm.get("body") or "")}</div>'
                    f'</div>'
                )

    return f'<div class="diff-block">{"".join(lines_html)}</div>'


def render_commits_list(
    repo: dict[str, Any],
    ref: str,
    commits: list[dict[str, Any]],
    issue_count: int,
    pr_count: int,
    user: dict[str, Any] | None,
    filepath: str = "",
    prefs: dict[str, Any] | None = None,
) -> str:
    base = f"/{quote(repo['owner'])}/{quote(repo['name'])}"
    sub_header = render_repo_header(repo, "commits", ref, issue_count=issue_count, pr_count=pr_count)
    rows = []
    for c in commits:
        rows.append(
            f"""
            <div class="list-row">
              <div>
                <a class="list-title" href="{base}/commit/{esc(c['sha'])}">{esc(c['subject'])}</a>
                <div class="list-sub">{esc(c['author'])} · <span class="num">{esc(c['date'][:10])}</span></div>
              </div>
              <a class="sha-pill" href="{base}/commit/{esc(c['sha'])}">{esc(c['short_sha'])}</a>
            </div>
            """
        )
    if filepath:
        blob_url = f"{base}/blob/{quote(ref, safe='')}/{quote(filepath, safe='/')}"
        heading_html = f'<h1>History for <span style="font-family:var(--font-mono);font-size:15px;">{esc(filepath)}</span></h1>'
        right_btn = f'<a class="btn btn-sm" href="{blob_url}">View file</a>'
    else:
        heading_html = "<h1>Commits</h1>"
        right_btn = ""
    body = f"""
    <div class="page-toolbar">
      <div class="page-title-row">
        {heading_html}
        <span class="pill" style="font-family:var(--font-mono);">{esc(ref)}</span>
        <span class="count-badge">{len(commits)}</span>
      </div>
      {right_btn}
    </div>
    <div class="card">{''.join(rows) if rows else '<div class="empty-state">No commits yet.</div>'}</div>
    """
    return render_page(f"Commits · {repo['owner']}/{repo['name']}", body, user=user, sub_header=sub_header, prefs=prefs)


def render_blame_view(
    repo: dict[str, Any],
    ref: str,
    filepath: str,
    blame_rows: list[dict[str, Any]],
    highlighted_lines: list[str] | None,
    issue_count: int,
    pr_count: int,
    user: dict[str, Any] | None,
    tag_count: int = 0,
    star_count: int = 0,
    is_starred: bool = False,
    prefs: dict[str, Any] | None = None,
) -> str:
    owner = repo["owner"]
    name = repo["name"]
    base = f"/{quote(owner)}/{quote(name)}"
    sub_header = render_repo_header(
        repo,
        "code",
        ref,
        issue_count=issue_count,
        pr_count=pr_count,
        tag_count=tag_count,
        star_count=star_count,
        is_starred=is_starred,
    )
    blob_url = f"{base}/blob/{quote(ref, safe='')}/{quote(filepath, safe='/')}"
    history_url = f"{base}/commits/{quote(ref, safe='')}/{quote(filepath, safe='/')}"
    raw_url = f"{base}/raw/{quote(ref, safe='')}/{quote(filepath, safe='/')}"

    tr_list: list[str] = []
    prev_sha = None
    for idx, row in enumerate(blame_rows):
        sha = row["sha"]
        is_new_group = sha != prev_sha
        prev_sha = sha
        cls = "blame-row blame-group-start" if (is_new_group and idx > 0) else "blame-row"
        if is_new_group:
            summary_tip = esc(row.get("summary") or "")
            meta_cell = (
                f'<td class="blame-meta" title="{summary_tip}">'
                f'<a href="{base}/commit/{esc(sha)}">{esc(row["short_sha"])}</a>'
                f'<span>{esc(row["author"])}</span> · <span class="num">{esc(row["date"])}</span>'
                f"</td>"
            )
        else:
            meta_cell = '<td class="blame-meta"></td>'
        code_html = (
            highlighted_lines[idx]
            if (highlighted_lines and idx < len(highlighted_lines))
            else esc(row["code"])
        )
        tr_list.append(
            f'<tr class="{cls}">{meta_cell}<td class="blame-ln">{row["line_num"]}</td>'
            f'<td class="blame-code">{code_html}</td></tr>'
        )

    body = f"""
    <div class="page-toolbar">
      <div class="page-title-row">
        <h1>Blame · <span style="font-family:var(--font-mono);font-size:15px;">{esc(filepath)}</span></h1>
        <span class="pill" style="font-family:var(--font-mono);">{esc(ref)}</span>
        <span class="count-badge">{len(blame_rows)} lines</span>
      </div>
      <div style="display:flex;gap:6px;">
        <a class="btn btn-sm" href="{blob_url}">Normal view</a>
        <a class="btn btn-sm" href="{history_url}">History</a>
        <a class="btn btn-sm" href="{raw_url}">Raw</a>
      </div>
    </div>
    <div class="card" style="overflow-x:auto;">
      <table class="blame-table"><tbody>{"".join(tr_list) if tr_list else '<tr><td class="empty-state">Empty file.</td></tr>'}</tbody></table>
    </div>
    """
    return render_page(f"Blame {filepath} · {owner}/{name}", body, user=user, sub_header=sub_header, prefs=prefs)


def render_commit_detail(
    repo: dict[str, Any],
    commit: dict[str, Any],
    ref: str,
    issue_count: int,
    pr_count: int,
    user: dict[str, Any] | None,
) -> str:
    sub_header = render_repo_header(repo, "commits", ref, issue_count=issue_count, pr_count=pr_count)
    body = f"""
    <div class="card" style="margin-bottom:14px;padding:16px 18px;">
      <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap;">
        <div>
          <h2 style="margin:0 0 4px;font-size:16px;">{esc(commit['subject'])}</h2>
          <div style="color:var(--text-secondary);font-size:12.5px;">{esc(commit['author'])} &lt;{esc(commit['email'])}&gt; · <span class="num">{esc(commit['date'])}</span></div>
        </div>
        <span class="sha-pill">{esc(commit['sha'][:12])}</span>
      </div>
      {f'<pre style="margin:10px 0 0;color:var(--text-secondary);white-space:pre-wrap;font-family:var(--font-mono);font-size:12px;">{esc(commit["body"])}</pre>' if commit.get("body") else ''}
    </div>
    <div class="card">{render_diff_html(commit['diff'])}</div>
    """
    return render_page(f"Commit {commit['short_sha']} · {repo['owner']}/{repo['name']}", body, user=user, sub_header=sub_header)


def render_issues_list(
    repo: dict[str, Any],
    issues: list[dict[str, Any]],
    state_filter: str,
    ref: str,
    issue_count: int,
    pr_count: int,
    user: dict[str, Any] | None,
    label_filter: str = "",
    all_labels: list[str] | None = None,
    prefs: dict[str, Any] | None = None,
) -> str:
    base = f"/{quote(repo['owner'])}/{quote(repo['name'])}"
    sub_header = render_repo_header(repo, "issues", ref, issue_count=issue_count, pr_count=pr_count)
    filter_base = f"{base}/issues?state={quote(state_filter)}"
    rows = []
    for iss in issues:
        pill = "pill-open" if iss["state"] == "open" else "pill-closed"
        labels = _render_label_chips(iss.get("labels"), filter_base_url=filter_base, active_label=label_filter)
        rows.append(
            f"""
            <div class="list-row">
              <div>
                <a class="list-title" href="{base}/issues/{iss['number']}"><span class="num" style="color:var(--text-muted);margin-right:5px;">#{iss['number']}</span>{esc(iss['title'])}</a>{labels}
                <div class="list-sub">Opened by {esc(iss['author'])} · <span class="num">{esc(iss['created_at'][:10])}</span></div>
              </div>
              <span class="pill {pill}">{esc(iss['state'])}</span>
            </div>
            """
        )

    label_bar = ""
    if all_labels or label_filter:
        chips = "".join(
            f'<a class="label-chip {"active" if l.lower() == label_filter.lower() else ""}" href="{filter_base}&label={quote(l)}">{esc(l)}</a>'
            for l in (all_labels or [])
        )
        clear_link = f'<a class="btn btn-sm btn-ghost" href="{filter_base}">Clear label</a>' if label_filter else ""
        label_bar = f'<div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:10px;"><span style="font-size:12px;color:var(--text-muted);">Labels:</span>{chips}{clear_link}</div>'

    new_form = ""
    if user:
        new_form = f"""
        <div class="card" style="padding:18px 20px;margin-top:16px;">
          <h3 style="margin:0 0 12px;font-size:14px;">New Issue</h3>
          <form method="post" action="{base}/issues">
            <div class="field"><label>Title</label><input type="text" name="title" required placeholder="Short summary"></div>
            <div class="field"><label>Labels (comma separated)</label><input type="text" name="labels" placeholder="bug, enhancement, docs"></div>
            <div class="field"><label>Description (Markdown)</label><textarea name="body" placeholder="Details..."></textarea></div>
            <button class="btn btn-primary" type="submit">Open issue</button>
          </form>
        </div>
        """

    lbl_q = f"&label={quote(label_filter)}" if label_filter else ""
    body = f"""
    <div class="tree-toolbar">
      <div style="display:flex;gap:6px;">
        <a class="btn btn-sm {'btn-primary' if state_filter == 'open' else ''}" href="{base}/issues?state=open{lbl_q}">Open</a>
        <a class="btn btn-sm {'btn-primary' if state_filter == 'closed' else ''}" href="{base}/issues?state=closed{lbl_q}">Closed</a>
        <a class="btn btn-sm {'btn-primary' if state_filter == 'all' else ''}" href="{base}/issues?state=all{lbl_q}">All</a>
      </div>
    </div>
    {label_bar}
    <div class="card">{''.join(rows) if rows else '<div class="empty-state">No issues match this filter.</div>'}</div>
    {new_form}
    """
    return render_page(f"Issues · {repo['owner']}/{repo['name']}", body, user=user, sub_header=sub_header, prefs=prefs)


def render_issue_detail(
    repo: dict[str, Any],
    issue: dict[str, Any],
    comments: list[dict[str, Any]],
    ref: str,
    issue_count: int,
    pr_count: int,
    user: dict[str, Any] | None,
    prefs: dict[str, Any] | None = None,
) -> str:
    base = f"/{quote(repo['owner'])}/{quote(repo['name'])}"
    sub_header = render_repo_header(repo, "issues", ref, issue_count=issue_count, pr_count=pr_count)
    pill = "pill-open" if issue["state"] == "open" else "pill-closed"
    toggle_state = "closed" if issue["state"] == "open" else "open"
    toggle_label = "Close issue" if issue["state"] == "open" else "Reopen issue"
    label_chips = _render_label_chips(issue.get("labels"), filter_base_url=f"{base}/issues?state=open")

    labels_editor = ""
    if user:
        labels_editor = f"""
        <form method="post" action="{base}/issues/{issue['number']}/labels" style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:12px;">
          <input type="text" name="labels" value="{esc(issue.get('labels') or '')}" placeholder="bug, enhancement" aria-label="Issue labels" style="background:var(--bg);border:1px solid var(--border);border-radius:var(--radius-sm);padding:4px 8px;color:var(--text);font-size:12px;width:240px;">
          <button type="submit" class="btn btn-sm">Update labels</button>
        </form>
        """

    comment_cards = "".join(
        f"""
        <div class="card" style="margin-top:12px;">
          <div class="blob-header">
            <span class="blob-meta"><strong>{esc(c['author'])}</strong> · <span class="num">{esc(c['created_at'][:10])}</span></span>
          </div>
          <div class="markdown-body">{render_markdown(c['body'])}</div>
        </div>
        """
        for c in comments
    )

    reply_box = ""
    if user:
        reply_box = f"""
        <div class="card" style="padding:18px 20px;margin-top:14px;">
          <form method="post" action="{base}/issues/{issue['number']}/comment">
            <div class="field"><label>Add a comment</label><textarea name="body" required placeholder="Write a comment in Markdown..."></textarea></div>
            <div style="display:flex;gap:8px;">
              <button class="btn btn-primary" type="submit">Comment</button>
              <button class="btn" type="submit" formaction="{base}/issues/{issue['number']}/state" name="state" value="{toggle_state}" formnovalidate>{toggle_label}</button>
            </div>
          </form>
        </div>
        """

    body = f"""
    <div class="page-toolbar">
      <div class="page-title-row">
        <h1>{esc(issue['title'])} <span class="num" style="color:var(--text-muted);font-weight:400;">#{issue['number']}</span></h1>
        <span class="pill {pill}">{esc(issue['state'])}</span>
        {label_chips}
      </div>
    </div>
    {labels_editor}
    <div class="card">
      <div class="blob-header">
        <span class="blob-meta"><strong>{esc(issue['author'])}</strong> opened on <span class="num">{esc(issue['created_at'][:10])}</span></span>
      </div>
      <div class="markdown-body">{render_markdown(issue['body'] or '_No description provided._')}</div>
    </div>
    {comment_cards}
    {reply_box}
    """
    return render_page(f"Issue #{issue['number']} · {repo['owner']}/{repo['name']}", body, user=user, sub_header=sub_header, prefs=prefs)


def render_prs_list(
    repo: dict[str, Any],
    prs: list[dict[str, Any]],
    branches: list[str],
    ref: str,
    issue_count: int,
    pr_count: int,
    user: dict[str, Any] | None,
    label_filter: str = "",
    all_labels: list[str] | None = None,
    prefs: dict[str, Any] | None = None,
) -> str:
    base = f"/{quote(repo['owner'])}/{quote(repo['name'])}"
    sub_header = render_repo_header(repo, "pulls", ref, issue_count=issue_count, pr_count=pr_count)
    rows = []
    for pr in prs:
        pill = "pill-merged" if pr["state"] == "merged" else ("pill-open" if pr["state"] == "open" else "pill-closed")
        labels = _render_label_chips(pr.get("labels"), filter_base_url=f"{base}/pulls", active_label=label_filter)
        rows.append(
            f"""
            <div class="list-row">
              <div>
                <a class="list-title" href="{base}/pulls/{pr['number']}"><span class="num" style="color:var(--text-muted);margin-right:5px;">#{pr['number']}</span>{esc(pr['title'])}</a>{labels}
                <div class="list-sub"><code>{esc(pr['head_branch'])}</code> &rarr; <code>{esc(pr['base_branch'])}</code> · by {esc(pr['author'])}</div>
              </div>
              <span class="pill {pill}">{esc(pr['state'])}</span>
            </div>
            """
        )

    label_bar = ""
    if all_labels or label_filter:
        chips = "".join(
            f'<a class="label-chip {"active" if l.lower() == label_filter.lower() else ""}" href="{base}/pulls?label={quote(l)}">{esc(l)}</a>'
            for l in (all_labels or [])
        )
        clear_link = f'<a class="btn btn-sm btn-ghost" href="{base}/pulls">Clear label</a>' if label_filter else ""
        label_bar = f'<div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:10px;"><span style="font-size:12px;color:var(--text-muted);">Labels:</span>{chips}{clear_link}</div>'

    new_pr_btn = f'<a class="btn btn-sm btn-primary" href="{base}/pulls/new">{ICON_PLUS} New pull request</a>' if user else ""

    new_pr = ""
    if user and len(branches) >= 1:
        b_opts = "".join(f'<option value="{esc(b)}">{esc(b)}</option>' for b in branches)
        new_pr = f"""
        <div class="card" style="padding:18px 20px;margin-top:16px;">
          <h3 style="margin:0 0 12px;font-size:14px;">Open Pull Request</h3>
          <form method="post" action="{base}/pulls">
            <div class="field"><label>Title</label><input type="text" name="title" required placeholder="PR title"></div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">
              <div class="field"><label>Head branch</label><select name="head_branch">{b_opts}</select></div>
              <div class="field"><label>Base branch</label><select name="base_branch">{b_opts}</select></div>
            </div>
            <div class="field"><label>Labels (comma separated)</label><input type="text" name="labels" placeholder="feature, bugfix"></div>
            <div class="field"><label>Description</label><textarea name="body" placeholder="Describe your changes..."></textarea></div>
            <button class="btn btn-primary" type="submit">Create Pull Request</button>
          </form>
        </div>
        """

    body = f"""
    <div class="page-toolbar">
      <div class="page-title-row">
        <h1>Pull Requests</h1>
        <span class="count-badge">{len(prs)}</span>
      </div>
      {new_pr_btn}
    </div>
    {label_bar}
    <div class="card">{''.join(rows) if rows else '<div class="empty-state">No pull requests yet.</div>'}</div>
    {new_pr}
    """
    return render_page(f"Pull Requests · {repo['owner']}/{repo['name']}", body, user=user, sub_header=sub_header, prefs=prefs)


def render_new_pr_page(
    repo: dict[str, Any],
    branches: list[str],
    ref: str,
    issue_count: int,
    pr_count: int,
    user: dict[str, Any] | None,
    base_branch: str = "",
    head_branch: str = "",
    prefs: dict[str, Any] | None = None,
) -> str:
    base = f"/{quote(repo['owner'])}/{quote(repo['name'])}"
    sub_header = render_repo_header(repo, "pulls", ref, issue_count=issue_count, pr_count=pr_count)
    sel_base = base_branch or (ref if ref in branches else (branches[0] if branches else ref))
    sel_head = head_branch or (next((b for b in branches if b != sel_base), sel_base))
    base_opts = "".join(f'<option value="{esc(b)}" {"selected" if b == sel_base else ""}>{esc(b)}</option>' for b in branches)
    head_opts = "".join(f'<option value="{esc(b)}" {"selected" if b == sel_head else ""}>{esc(b)}</option>' for b in branches)

    compare_js = f"""
    <script>
    (function() {{
      const baseSel = document.getElementById('pr-base-branch');
      const headSel = document.getElementById('pr-head-branch');
      const statusEl = document.getElementById('pr-compare-status');
      const diffEl = document.getElementById('pr-compare-diff');
      function loadCompare() {{
        if (!baseSel || !headSel || !statusEl || !diffEl) return;
        const b = encodeURIComponent(baseSel.value);
        const h = encodeURIComponent(headSel.value);
        statusEl.textContent = 'Checking mergeability…';
        fetch('{base}/compare?base=' + b + '&head=' + h + '&format=json')
          .then(r => r.json())
          .then(d => {{
            const cnt = d.commit_count || 0;
            const st = d.merge_status || 'unknown';
            if (st === 'clean') {{
              statusEl.innerHTML = '<span class="compare-status-clean">✓ Able to merge cleanly</span> · <span class="num">' + cnt + ' commit(s)</span>';
            }} else if (st === 'conflict') {{
              statusEl.innerHTML = '<span class="compare-status-conflict">✕ Merge conflict detected</span> · <span class="num">' + cnt + ' commit(s)</span>';
            }} else {{
              statusEl.innerHTML = '<span class="num">' + cnt + ' commit(s)</span>';
            }}
            diffEl.innerHTML = d.diff_html || '<div class="empty-state">No diff changes.</div>';
          }})
          .catch(() => {{ statusEl.textContent = ''; }});
      }}
      if (baseSel) baseSel.addEventListener('change', loadCompare);
      if (headSel) headSel.addEventListener('change', loadCompare);
      loadCompare();
    }})();
    </script>
    """

    body = f"""
    <div class="page-toolbar">
      <div class="page-title-row"><h1>Compare &amp; Open Pull Request</h1></div>
      <a class="btn btn-sm" href="{base}/pulls">Back to PRs</a>
    </div>
    <div class="card" style="padding:18px 20px;margin-bottom:14px;">
      <form method="post" action="{base}/pulls">
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">
          <div class="field"><label>Base branch</label><select id="pr-base-branch" name="base_branch">{base_opts}</select></div>
          <div class="field"><label>Head branch</label><select id="pr-head-branch" name="head_branch">{head_opts}</select></div>
        </div>
        <div id="pr-compare-status" style="margin:2px 0 12px;font-size:12.5px;color:var(--text-secondary);"></div>
        <div class="field"><label>Title</label><input type="text" name="title" required placeholder="PR title"></div>
        <div class="field"><label>Labels (comma separated)</label><input type="text" name="labels" placeholder="feature, bugfix"></div>
        <div class="field"><label>Description (Markdown)</label><textarea name="body" placeholder="Describe your changes..."></textarea></div>
        <button class="btn btn-primary" type="submit">Create Pull Request</button>
      </form>
    </div>
    <h3 style="margin:0 0 8px;font-size:13.5px;color:var(--text-secondary);">Compare preview</h3>
    <div id="pr-compare-diff" class="card"><div class="empty-state">Loading diff…</div></div>
    {compare_js}
    """
    return render_page(f"New Pull Request · {repo['owner']}/{repo['name']}", body, user=user, sub_header=sub_header, prefs=prefs)


def render_pr_detail(
    repo: dict[str, Any],
    pr: dict[str, Any],
    comparison: dict[str, Any],
    ref: str,
    issue_count: int,
    pr_count: int,
    user: dict[str, Any] | None,
    flash: str = "",
    line_comments: list[dict[str, Any]] | None = None,
    prefs: dict[str, Any] | None = None,
) -> str:
    base = f"/{quote(repo['owner'])}/{quote(repo['name'])}"
    sub_header = render_repo_header(repo, "pulls", ref, issue_count=issue_count, pr_count=pr_count)
    pill = "pill-merged" if pr["state"] == "merged" else ("pill-open" if pr["state"] == "open" else "pill-closed")
    label_chips = _render_label_chips(pr.get("labels"), filter_base_url=f"{base}/pulls")

    merge_status = comparison.get("merge_status", "unknown")
    merge_badge = ""
    if pr["state"] == "open":
        if merge_status == "clean":
            merge_badge = '<span class="compare-status-clean" style="margin-right:10px;">✓ Clean merge</span>'
        elif merge_status == "conflict":
            merge_badge = '<span class="compare-status-conflict" style="margin-right:10px;">✕ Conflicts</span>'

    actions = ""
    if user and pr["state"] == "open":
        actions = f"""
        {merge_badge}
        <form method="post" action="{base}/pulls/{pr['number']}/merge" style="display:inline;">
          <button class="btn btn-primary" type="submit">Merge Pull Request</button>
        </form>
        """

    labels_editor = ""
    if user:
        labels_editor = f"""
        <form method="post" action="{base}/pulls/{pr['number']}/labels" style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;margin-bottom:12px;">
          <input type="text" name="labels" value="{esc(pr.get('labels') or '')}" placeholder="feature, bugfix" aria-label="Pull request labels" style="background:var(--bg);border:1px solid var(--border);border-radius:var(--radius-sm);padding:4px 8px;color:var(--text);font-size:12px;width:240px;">
          <button type="submit" class="btn btn-sm">Update labels</button>
        </form>
        """

    comment_action = f"{base}/pulls/{pr['number']}/line-comment" if user else ""
    flash_html = f'<div class="alert alert-ok">{esc(flash)}</div>' if flash else ""
    body = f"""
    {flash_html}
    <div class="page-toolbar">
      <div>
        <div class="page-title-row">
          <h1>{esc(pr['title'])} <span class="num" style="color:var(--text-muted);font-weight:400;">#{pr['number']}</span></h1>
          <span class="pill {pill}">{esc(pr['state'])}</span>
          {label_chips}
        </div>
        <div style="font-size:12.5px;color:var(--text-secondary);margin-top:4px;">
          <code>{esc(pr['head_branch'])}</code> &rarr; <code>{esc(pr['base_branch'])}</code> · by {esc(pr['author'])}
        </div>
      </div>
      <div>{actions}</div>
    </div>
    {labels_editor}
    <div class="card" style="margin-bottom:14px;">
      <div class="markdown-body">{render_markdown(pr['body'] or '_No description provided._')}</div>
    </div>
    <h3 class="num" style="margin:0 0 8px;font-size:13.5px;color:var(--text-secondary);">Diff ({len(comparison.get('commits', []))} commit(s))</h3>
    <div class="card">{render_diff_html(comparison.get('diff', ''), line_comments=line_comments, comment_action=comment_action)}</div>
    """
    return render_page(f"PR #{pr['number']} · {repo['owner']}/{repo['name']}", body, user=user, sub_header=sub_header, prefs=prefs)


def render_settings_tabs(active_tab: str, user: dict[str, Any] | None) -> str:
    profile_tab = (
        f'<a class="settings-tab {"active" if active_tab == "profile" else ""}" href="/settings/profile">Profile</a>'
        if user
        else ""
    )
    pins_tab = (
        f'<a class="settings-tab {"active" if active_tab == "pins" else ""}" href="/settings/pins">Pinned Repos</a>'
        if user
        else ""
    )
    github_tab = (
        f'<a class="settings-tab {"active" if active_tab == "github" else ""}" href="/settings/github">GitHub Sync</a>'
        if (user and user.get("is_admin"))
        else ""
    )
    tokens_tab = (
        f'<a class="settings-tab {"active" if active_tab == "tokens" else ""}" href="/settings/tokens">Access Tokens</a>'
        if user
        else ""
    )
    return f"""
    <div class="settings-tabs">
      {profile_tab}
      {pins_tab}
      <a class="settings-tab {'active' if active_tab == 'prefs' else ''}" href="/settings">Preferences</a>
      {github_tab}
      {tokens_tab}
    </div>
    """


def render_settings_page(
    user: dict[str, Any] | None,
    highlight_achilles: bool = False,
    saved: bool = False,
    prefs: dict[str, Any] | None = None,
) -> str:
    p = normalize_prefs(prefs)
    if highlight_achilles:
        p["highlight_achilles"] = True
    saved_html = '<div class="alert alert-ok">Preferences saved.</div>' if saved else ""

    def _sel(cur: Any, val: Any) -> str:
        return "selected" if str(cur) == str(val) else ""

    def _chk(val: bool) -> str:
        return "checked" if val else ""

    body = f"""
    <div style="max-width:680px;margin:0 auto;">
      <div class="page-toolbar">
        <div class="page-title-row">
          {ICON_SETTINGS}
          <h1>Settings</h1>
        </div>
      </div>
      {render_settings_tabs("prefs", user)}
      {saved_html}
      <form method="post" action="/settings">
        <div class="card">
          <div class="setting-row">
            <div>
              <label class="setting-label" for="theme">Theme</label>
              <p class="setting-desc">Choose dark, light, or match your operating system appearance.</p>
            </div>
            <div class="setting-control">
              <select id="theme" name="theme">
                <option value="dark" {_sel(p['theme'], 'dark')}>Dark</option>
                <option value="light" {_sel(p['theme'], 'light')}>Light</option>
                <option value="system" {_sel(p['theme'], 'system')}>System</option>
              </select>
            </div>
          </div>

          <div class="setting-row">
            <div>
              <label class="setting-label" for="code_font_size">Code font size</label>
              <p class="setting-desc">Monospace font size in file views and the Markdown editor.</p>
            </div>
            <div class="setting-control">
              <select id="code_font_size" name="code_font_size">
                <option value="12" {_sel(p['code_font_size'], 12)}>12 px</option>
                <option value="13" {_sel(p['code_font_size'], 13)}>13 px (Default)</option>
                <option value="14" {_sel(p['code_font_size'], 14)}>14 px</option>
                <option value="15" {_sel(p['code_font_size'], 15)}>15 px</option>
              </select>
            </div>
          </div>

          <div class="setting-row">
            <div>
              <label class="setting-label" for="tab_width">Tab width</label>
              <p class="setting-desc">Visual width of tab characters when viewing or editing code.</p>
            </div>
            <div class="setting-control">
              <select id="tab_width" name="tab_width">
                <option value="2" {_sel(p['tab_width'], 2)}>2 spaces</option>
                <option value="4" {_sel(p['tab_width'], 4)}>4 spaces (Default)</option>
                <option value="8" {_sel(p['tab_width'], 8)}>8 spaces</option>
              </select>
            </div>
          </div>

          <div class="setting-row">
            <div>
              <label class="setting-label" for="readme_mode">README display</label>
              <p class="setting-desc">Render Markdown READMEs or display raw plain text.</p>
            </div>
            <div class="setting-control">
              <select id="readme_mode" name="readme_mode">
                <option value="rendered" {_sel(p['readme_mode'], 'rendered')}>Rendered</option>
                <option value="raw" {_sel(p['readme_mode'], 'raw')}>Raw</option>
              </select>
            </div>
          </div>

          <div class="setting-row">
            <div>
              <label class="setting-label" for="wrap_lines">Wrap long code lines</label>
              <p class="setting-desc">Soft-wrap long lines in code viewer and editor instead of scrolling horizontally.</p>
            </div>
            <label class="toggle">
              <input id="wrap_lines" type="checkbox" name="wrap_lines" value="1" {_chk(p['wrap_lines'])}>
              <span class="toggle-track"></span>
            </label>
          </div>

          <div class="setting-row">
            <div>
              <label class="setting-label" for="show_line_numbers">Show line numbers</label>
              <p class="setting-desc">Display line number gutter in source code views.</p>
            </div>
            <label class="toggle">
              <input id="show_line_numbers" type="checkbox" name="show_line_numbers" value="1" {_chk(p['show_line_numbers'])}>
              <span class="toggle-track"></span>
            </label>
          </div>

          <div class="setting-row">
            <div>
              <label class="setting-label" for="compact_mode">Compact density</label>
              <p class="setting-desc">Tighter row padding across repository lists, file trees, and commits.</p>
            </div>
            <label class="toggle">
              <input id="compact_mode" type="checkbox" name="compact_mode" value="1" {_chk(p['compact_mode'])}>
              <span class="toggle-track"></span>
            </label>
          </div>

          <div class="setting-row">
            <div>
              <label class="setting-label" for="highlight_achilles">Highlight Achilles languages</label>
              <p class="setting-desc">Show subtle badges on AchillesOrg languages (AUPL, Kestral, SayLang, ACH-Cpp, etc.) across repositories and language bars.</p>
            </div>
            <label class="toggle">
              <input id="highlight_achilles" type="checkbox" name="highlight_achilles" value="1" {_chk(p['highlight_achilles'])}>
              <span class="toggle-track"></span>
            </label>
          </div>

          <div style="padding:12px 16px;border-top:1px solid var(--border);background:var(--bg);display:flex;justify-content:flex-end;">
            <button class="btn btn-sm btn-primary" type="submit">Save preferences</button>
          </div>
        </div>
      </form>
      {
          f'''
      <div class="card" style="margin-top:16px;">
        <div class="setting-row">
          <div>
            <div class="setting-label">Your GitHub Repositories</div>
            <p class="setting-desc">Pull and bidirectionally sync personal repositories from <code>@{esc((user.get("github_login") or user["username"]).strip())}</code> into your AchillesHub account.</p>
          </div>
          <form method="post" action="/settings/sync-my-github" style="margin:0;flex-shrink:0;">
            <button class="btn btn-sm" type="submit">{ICON_SYNC} Sync my GitHub repos</button>
          </form>
        </div>
      </div>
          '''
          if (user and ((user.get("github_login") or "").strip() or user.get("is_admin")))
          else ""
      }
    </div>
    """
    return render_page("Settings", body, user=user, prefs=p, active_nav="settings")


def render_new_repo_page(orgs: list[dict[str, Any]], user: dict[str, Any], error: str = "", prefs: dict[str, Any] | None = None) -> str:
    owners = [user["username"]] + [o["name"] for o in orgs if o["name"].lower() != user["username"].lower()]
    owner_opts = "".join(f'<option value="{esc(o)}">{esc(o)}</option>' for o in owners)
    err_html = f'<div class="alert alert-error">{esc(error)}</div>' if error else ""
    body = f"""
    <div class="card form-card">
      <h2 style="margin:0 0 14px;font-size:16px;">Create a new repository</h2>
      {err_html}
      <form method="post" action="/new">
        <div class="field"><label>Owner</label><select name="owner">{owner_opts}</select></div>
        <div class="field"><label>Repository name</label><input type="text" name="name" required placeholder="my-repo"></div>
        <div class="field"><label>Description</label><input type="text" name="description" placeholder="Optional short description"></div>
        <div class="field">
          <label>License (optional)</label>
          <select name="license" onchange="document.getElementById('custom-lic-box').style.display=this.value==='custom'?'block':'none';">
            <option value="">None</option>
            <option value="dpl-0.6">Daniel Public License (DPL v0.6)</option>
            <option value="mit">MIT License</option>
            <option value="apache-2.0">Apache License 2.0</option>
            <option value="gpl-3.0">GNU GPL v3.0</option>
            <option value="unlicense">The Unlicense</option>
            <option value="custom">Custom license…</option>
          </select>
        </div>
        <div class="field" id="custom-lic-box" style="display:none;">
          <label>Custom license text</label>
          <textarea name="custom_license_text" rows="6" placeholder="My Custom License v1.0&#10;&#10;Permission is granted to..."></textarea>
        </div>
        <div class="field">
          <label style="display:flex;align-items:center;gap:8px;cursor:pointer;font-weight:450;color:var(--text-secondary);">
            <input type="checkbox" name="is_private" value="1"> Private repository (requires auth to clone &amp; push)
          </label>
        </div>
        <button class="btn btn-primary" type="submit">Create repository</button>
      </form>
    </div>
    """
    return render_page("New repository", body, user=user, prefs=prefs, active_nav="new")


def render_import_page(orgs: list[dict[str, Any]], user: dict[str, Any] | None, error: str = "", prefs: dict[str, Any] | None = None) -> str:
    owners = ([user["username"]] if user else []) + [o["name"] for o in orgs]
    seen = set()
    uniq_owners = []
    for o in owners:
        if o.lower() not in seen:
            seen.add(o.lower())
            uniq_owners.append(o)
    owner_opts = "".join(f'<option value="{esc(o)}">{esc(o)}</option>' for o in uniq_owners)
    err_html = f'<div class="alert alert-error">{esc(error)}</div>' if error else ""
    body = f"""
    <div class="card form-card">
      <h2 style="margin:0 0 4px;font-size:16px;">Import from Git URL</h2>
      <p style="margin:0 0 16px;color:var(--text-secondary);font-size:13px;">Mirror any public Git repository into AchillesHub with full commit history.</p>
      {err_html}
      <form method="post" action="/import">
        <div class="field"><label>Source Git URL</label><input type="url" name="url" required placeholder="https://github.com/owner/repo"></div>
        <div class="field"><label>Owner</label><select name="owner">{owner_opts}</select></div>
        <div class="field"><label>Repository name (leave blank to infer from URL)</label><input type="text" name="name" placeholder="repo"></div>
        <div class="field"><label>Description</label><input type="text" name="description" placeholder="Optional description"></div>
        <button class="btn btn-primary" type="submit">Import repository</button>
      </form>
    </div>
    """
    return render_page("Import repository", body, user=user, prefs=prefs, active_nav="import")


def render_login_page(
    error: str = "",
    prefs: dict[str, Any] | None = None,
    github_oauth_enabled: bool = False,
) -> str:
    err_html = f'<div class="alert alert-error">{esc(error)}</div>' if error else ""
    gh_oauth_section = ""
    if github_oauth_enabled:
        gh_oauth_section = f"""
      <div class="auth-divider"><span>or</span></div>
      <a class="btn" href="/auth/github" style="width:100%;">
        {ICON_GITHUB}
        <span>Continue with GitHub</span>
      </a>
        """
    body = f"""
    <div class="card form-card" style="max-width:400px;">
      <h2 style="margin:0 0 14px;font-size:16px;">Sign in to AchillesHub</h2>
      {err_html}
      <form method="post" action="/login">
        <div class="field"><label>Username</label><input type="text" name="username" required autofocus></div>
        <div class="field"><label>Password</label><input type="password" name="password" required></div>
        <button class="btn btn-primary" style="width:100%;" type="submit">Sign in</button>
      </form>
      {gh_oauth_section}
      <p style="margin:14px 0 0;font-size:12.5px;color:var(--text-secondary);text-align:center;">
        New here? <a href="/register">Create an account</a>
      </p>
    </div>
    """
    return render_page("Sign in", body, prefs=prefs)


def render_register_page(error: str = "", prefs: dict[str, Any] | None = None) -> str:
    err_html = f'<div class="alert alert-error">{esc(error)}</div>' if error else ""
    body = f"""
    <div class="card form-card" style="max-width:400px;">
      <h2 style="margin:0 0 14px;font-size:16px;">Create account</h2>
      {err_html}
      <form method="post" action="/register">
        <div class="field"><label>Username</label><input type="text" name="username" required autofocus></div>
        <div class="field"><label>Email (optional)</label><input type="email" name="email"></div>
        <div class="field"><label>Password</label><input type="password" name="password" required></div>
        <button class="btn btn-primary" style="width:100%;" type="submit">Create account</button>
      </form>
      <p style="margin:14px 0 0;font-size:12.5px;color:var(--text-secondary);text-align:center;">
        Already have an account? <a href="/login">Sign in</a>
      </p>
    </div>
    """
    return render_page("Register", body, prefs=prefs)


def render_tokens_page(
    user: dict[str, Any],
    tokens: list[dict[str, Any]],
    newly_created: str = "",
    prefs: dict[str, Any] | None = None,
) -> str:
    new_box = ""
    if newly_created:
        new_box = f"""
        <div class="alert alert-ok">
          <strong>Token created — copy it now (shown only once):</strong>
          <div style="margin-top:6px;font-family:var(--font-mono);font-size:12.5px;word-break:break-all;">{esc(newly_created)}</div>
        </div>
        """
    rows = "".join(
        f"""
        <div class="list-row">
          <div>
            <div class="list-title">{esc(t['label'])}</div>
            <div class="list-sub"><code>{esc(t['token_prefix'])}...</code> · created <span class="num">{esc(t['created_at'][:10])}</span></div>
          </div>
          <form method="post" action="/settings/tokens/{t['id']}/delete" style="margin:0;">
            <button class="btn btn-sm btn-danger" type="submit">Revoke</button>
          </form>
        </div>
        """
        for t in tokens
    )
    body = f"""
    <div style="max-width:680px;margin:0 auto;">
      <div class="page-toolbar">
        <div class="page-title-row">
          {ICON_SETTINGS}
          <h1>Settings</h1>
        </div>
      </div>
      {render_settings_tabs("tokens", user)}
      <p style="margin:0 0 14px;color:var(--text-secondary);font-size:13px;">Use Personal Access Tokens for <code>git push</code>, the <code>ah</code> CLI, and REST API authentication.</p>
      {new_box}
      <div class="card" style="padding:16px 18px;margin-bottom:14px;">
        <form method="post" action="/settings/tokens" style="display:flex;gap:8px;align-items:flex-end;">
          <div class="field" style="flex:1;margin:0;"><label>Token label</label><input type="text" name="label" required placeholder="laptop-git-push"></div>
          <button class="btn btn-primary" type="submit">Generate token</button>
        </form>
      </div>
      <div class="card">{rows or '<div class="empty-state">No tokens created yet.</div>'}</div>
    </div>
    """
    return render_page("Personal Access Tokens", body, user=user, prefs=prefs, active_nav="settings")
