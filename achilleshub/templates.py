"""Minimalist, high-density Operate-mode dark HTML templates for AchillesHub (zero external deps)."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import html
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

CSS = """
:root {
  --bg: #09090b;
  --surface: #111113;
  --elevated: #18181b;
  --hover-bg: #222226;
  --border: #27272a;
  --border-strong: #3f3f46;
  --text: #fafafa;
  --text-strong: #ffffff;
  --text-code: #e4e4e7;
  --text-secondary: #a1a1aa;
  --text-muted: #71717a;
  --btn-primary-bg: #fafafa;
  --btn-primary-text: #09090b;
  --btn-primary-hover: #e4e4e7;
  --danger: #ef4444;
  --danger-text: #fca5a5;
  --danger-soft: rgba(239, 68, 68, 0.12);
  --green: #22c55e;
  --green-text: #86efac;
  --green-soft: rgba(34, 197, 94, 0.12);
  --amber: #eab308;
  --amber-text: #fde047;
  --amber-soft: rgba(234, 179, 8, 0.12);
  --purple: #a855f7;
  --purple-text: #d8b4fe;
  --purple-soft: rgba(168, 85, 247, 0.12);
  --tok-kw: #f472b6;
  --tok-str: #86efac;
  --tok-num: #93c5fd;
  --tok-com: #71717a;
  --tok-fn: #c4b5fd;
  --tok-type: #fdba74;
  --diff-add-text: #bbf7d0;
  --diff-del-text: #fecaca;
  --code-font-size: 13px;
  --tab-size: 4;
  --radius: 6px;
  --radius-sm: 4px;
  --ease: cubic-bezier(0.2, 0, 0, 1);
  --font-sans: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  --font-mono: ui-monospace, "SF Mono", "JetBrains Mono", Menlo, Monaco, Consolas, monospace;
}

:root[data-theme="light"] {
  --bg: #ffffff;
  --surface: #fafafa;
  --elevated: #f4f4f5;
  --hover-bg: #e4e4e7;
  --border: #e4e4e7;
  --border-strong: #d4d4d8;
  --text: #09090b;
  --text-strong: #000000;
  --text-code: #18181b;
  --text-secondary: #52525b;
  --text-muted: #71717a;
  --btn-primary-bg: #18181b;
  --btn-primary-text: #fafafa;
  --btn-primary-hover: #27272a;
  --danger: #dc2626;
  --danger-text: #b91c1c;
  --danger-soft: rgba(220, 38, 38, 0.08);
  --green: #16a34a;
  --green-text: #15803d;
  --green-soft: rgba(22, 163, 74, 0.1);
  --amber: #ca8a04;
  --amber-text: #a16207;
  --amber-soft: rgba(202, 138, 4, 0.1);
  --purple: #9333ea;
  --purple-text: #7e22ce;
  --purple-soft: rgba(147, 51, 234, 0.1);
  --tok-kw: #be185d;
  --tok-str: #15803d;
  --tok-num: #1d4ed8;
  --tok-com: #71717a;
  --tok-fn: #6d28d9;
  --tok-type: #c2410c;
  --diff-add-text: #14532d;
  --diff-del-text: #7f1d1d;
}

@media (prefers-color-scheme: light) {
  :root[data-theme="system"] {
    --bg: #ffffff;
    --surface: #fafafa;
    --elevated: #f4f4f5;
    --hover-bg: #e4e4e7;
    --border: #e4e4e7;
    --border-strong: #d4d4d8;
    --text: #09090b;
    --text-strong: #000000;
    --text-code: #18181b;
    --text-secondary: #52525b;
    --text-muted: #71717a;
    --btn-primary-bg: #18181b;
    --btn-primary-text: #fafafa;
    --btn-primary-hover: #27272a;
    --danger: #dc2626;
    --danger-text: #b91c1c;
    --danger-soft: rgba(220, 38, 38, 0.08);
    --green: #16a34a;
    --green-text: #15803d;
    --green-soft: rgba(22, 163, 74, 0.1);
    --amber: #ca8a04;
    --amber-text: #a16207;
    --amber-soft: rgba(202, 138, 4, 0.1);
    --purple: #9333ea;
    --purple-text: #7e22ce;
    --purple-soft: rgba(147, 51, 234, 0.1);
    --tok-kw: #be185d;
    --tok-str: #15803d;
    --tok-num: #1d4ed8;
    --tok-com: #71717a;
    --tok-fn: #6d28d9;
    --tok-type: #c2410c;
    --diff-add-text: #14532d;
    --diff-del-text: #7f1d1d;
  }
}

* { box-sizing: border-box; }

html {
  scrollbar-color: #27272a #09090b;
  scrollbar-width: thin;
}

::-webkit-scrollbar { width: 8px; height: 8px; }
::-webkit-scrollbar-track { background: #09090b; }
::-webkit-scrollbar-thumb { background: #27272a; border-radius: 4px; }
::-webkit-scrollbar-thumb:hover { background: #3f3f46; }

::selection {
  background: #3f3f46;
  color: #fafafa;
}

html, body {
  margin: 0;
  padding: 0;
  background: var(--bg);
  color: var(--text);
  font-family: var(--font-sans);
  font-size: 13.5px;
  line-height: 1.5;
  -webkit-font-smoothing: antialiased;
  min-height: 100vh;
}

input, textarea, select {
  caret-color: var(--text);
}

:focus-visible {
  outline: 2px solid var(--text);
  outline-offset: 2px;
}

a {
  color: var(--text);
  text-decoration: none;
  text-underline-offset: 3px;
  transition: color 150ms var(--ease);
}
a:hover {
  color: #ffffff;
  text-decoration: underline;
}

code {
  font-family: var(--font-mono);
  font-size: 12px;
}

.num, .tab-count, .tree-size, .lang-pct, .line-num, .sha-pill, .explain-ln, .count-badge {
  font-variant-numeric: tabular-nums;
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
  }
}

/* Topbar */
.topbar {
  position: sticky;
  top: 0;
  z-index: 40;
  background: var(--bg);
  border-bottom: 1px solid var(--border);
}

.topbar-inner {
  max-width: 1200px;
  margin: 0 auto;
  padding: 0 20px;
  height: 52px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.topbar-left {
  display: flex;
  align-items: center;
  gap: 16px;
  min-width: 0;
}

.brand {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: var(--text);
  font-weight: 600;
  font-size: 14px;
  letter-spacing: -0.015em;
  flex-shrink: 0;
}
.brand:hover { text-decoration: none; color: #fff; }

.brand-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--text);
}

.nav-links {
  display: flex;
  align-items: center;
  gap: 2px;
}

.nav-link {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: var(--text-secondary);
  padding: 5px 9px;
  border-radius: var(--radius-sm);
  font-size: 13px;
  font-weight: 450;
  transition: background 150ms var(--ease), color 150ms var(--ease);
}
.nav-link:hover {
  background: var(--elevated);
  color: var(--text);
  text-decoration: none;
}

.nav-search {
  display: flex;
  align-items: center;
}
.nav-search input {
  width: 220px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 5px 10px;
  color: var(--text);
  font-size: 12.5px;
  font-family: inherit;
  transition: border-color 150ms var(--ease), background 150ms var(--ease);
}
.nav-search input:focus {
  outline: none;
  border-color: var(--border-strong);
  background: var(--elevated);
}
.nav-search input::placeholder { color: var(--text-muted); }

/* Layout */
.container {
  max-width: 1200px;
  margin: 0 auto;
  padding: 20px 20px 56px;
}

.page-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
  flex-wrap: wrap;
}

.page-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
}
.page-title-row h1 {
  margin: 0;
  font-size: 17px;
  font-weight: 600;
  letter-spacing: -0.02em;
}

.count-badge {
  display: inline-flex;
  align-items: center;
  padding: 1px 7px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 500;
  background: var(--elevated);
  border: 1px solid var(--border);
  color: var(--text-secondary);
}

.grid-main {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 272px;
  gap: 24px;
  align-items: start;
}

@media (max-width: 900px) {
  .grid-main { grid-template-columns: 1fr; }
  .nav-search input { width: 140px; }
}

/* Panels & Flat Lists */
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  overflow: hidden;
}

.repo-list {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  overflow: hidden;
}

.repo-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 12px 16px;
  border-top: 1px solid var(--border);
  transition: background 150ms var(--ease);
}
.repo-row:first-child { border-top: none; }
.repo-row:hover { background: var(--elevated); }

.repo-row-main { min-width: 0; flex: 1; }
.repo-row-head {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.repo-row-title {
  font-size: 14px;
  font-weight: 550;
  color: var(--text);
  letter-spacing: -0.01em;
}
.repo-row-title:hover { color: #ffffff; }
.repo-row-desc {
  margin: 3px 0 0;
  color: var(--text-secondary);
  font-size: 13px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.repo-row-meta {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-shrink: 0;
  font-size: 12px;
  color: var(--text-secondary);
}
@media (max-width: 720px) {
  .repo-row { flex-direction: column; align-items: flex-start; gap: 8px; }
  .repo-row-desc { white-space: normal; }
}

/* Badges & Tags */
.pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 1px 7px;
  border-radius: var(--radius-sm);
  font-size: 11px;
  font-weight: 500;
  border: 1px solid var(--border);
  color: var(--text-secondary);
  background: var(--elevated);
  line-height: 1.5;
}
.ach-badge {
  display: inline-flex;
  align-items: center;
  padding: 0 5px;
  border-radius: 3px;
  font-size: 10px;
  font-weight: 500;
  letter-spacing: 0.01em;
  border: 1px solid var(--border-strong);
  color: #d4d4d8;
  background: var(--elevated);
  line-height: 1.5;
}
.pill-open { border-color: rgba(34, 197, 94, 0.3); color: #86efac; background: var(--green-soft); }
.pill-closed { border-color: rgba(239, 68, 68, 0.3); color: #fca5a5; background: var(--danger-soft); }
.pill-merged { border-color: rgba(168, 85, 247, 0.3); color: #d8b4fe; background: var(--purple-soft); }
.pill-permit { border-color: rgba(34, 197, 94, 0.28); color: #86efac; background: var(--green-soft); }
.pill-require { border-color: rgba(234, 179, 8, 0.28); color: #fde047; background: var(--amber-soft); }
.pill-forbid { border-color: rgba(239, 68, 68, 0.28); color: #fca5a5; background: var(--danger-soft); }

.lang-dot {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex-shrink: 0;
}

/* Buttons */
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 6px 12px;
  border-radius: var(--radius);
  border: 1px solid var(--border);
  background: var(--elevated);
  color: var(--text);
  font-size: 12.5px;
  font-weight: 500;
  cursor: pointer;
  font-family: inherit;
  line-height: 1.4;
  transition: background 150ms var(--ease), border-color 150ms var(--ease), color 150ms var(--ease);
}
.btn:hover {
  background: #222226;
  border-color: var(--border-strong);
  text-decoration: none;
  color: #ffffff;
}
.btn-primary {
  background: var(--btn-primary-bg);
  border-color: var(--btn-primary-bg);
  color: var(--btn-primary-text);
  font-weight: 600;
}
.btn-primary:hover {
  background: var(--btn-primary-hover);
  border-color: var(--btn-primary-hover);
  color: var(--btn-primary-text);
}
.btn-danger {
  background: transparent;
  border-color: rgba(239, 68, 68, 0.35);
  color: #f87171;
}
.btn-danger:hover {
  background: var(--danger-soft);
  border-color: var(--danger);
  color: #fecaca;
}
.btn-sm { padding: 4px 10px; font-size: 12px; }
.btn-ghost { background: transparent; border-color: transparent; color: var(--text-secondary); }
.btn-ghost:hover { background: var(--elevated); border-color: transparent; color: var(--text); }

/* Repo Header & Tabs */
.repo-header {
  border-bottom: 1px solid var(--border);
  background: var(--surface);
}
.repo-header-inner {
  max-width: 1200px;
  margin: 0 auto;
  padding: 14px 20px 0;
}
.repo-breadcrumb {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 15px;
  margin-bottom: 10px;
  flex-wrap: wrap;
}
.repo-breadcrumb a { color: var(--text-secondary); }
.repo-breadcrumb a:hover { color: var(--text); }
.repo-breadcrumb .sep { color: var(--text-muted); }
.repo-breadcrumb .repo-name { font-weight: 600; color: var(--text); }

.repo-tabs {
  display: flex;
  align-items: center;
  gap: 2px;
  overflow-x: auto;
  margin-bottom: -1px;
}
.repo-tab {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 12px;
  color: var(--text-secondary);
  font-size: 13px;
  font-weight: 500;
  border-bottom: 2px solid transparent;
  transition: color 150ms var(--ease), border-color 150ms var(--ease);
}
.repo-tab:hover { color: var(--text); text-decoration: none; }
.repo-tab.active {
  color: var(--text);
  border-bottom-color: var(--text);
}
.tab-count {
  font-size: 11px;
  padding: 0 6px;
  border-radius: 999px;
  background: var(--elevated);
  border: 1px solid var(--border);
  color: var(--text-secondary);
}

/* Action bar above tree */
.tree-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.branch-select {
  appearance: none;
  background: var(--elevated);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  color: var(--text);
  font-family: var(--font-mono);
  font-size: 12px;
  padding: 5px 10px;
  cursor: pointer;
  transition: border-color 150ms var(--ease);
}
.branch-select:hover { border-color: var(--border-strong); }

.clone-box {
  display: flex;
  align-items: center;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  overflow: hidden;
  max-width: 100%;
}
.clone-box input {
  background: transparent;
  border: none;
  color: var(--text-secondary);
  font-family: var(--font-mono);
  font-size: 12px;
  padding: 5px 10px;
  width: 280px;
  max-width: 58vw;
  outline: none;
}
.clone-box button {
  background: var(--elevated);
  border: none;
  border-left: 1px solid var(--border);
  color: var(--text);
  padding: 5px 10px;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  font-family: inherit;
  transition: background 150ms var(--ease), color 150ms var(--ease);
}
.clone-box button:hover { background: #222226; }
.clone-box button.copied { color: #86efac; background: var(--green-soft); }

/* File Tree */
.tree-table {
  width: 100%;
  border-collapse: collapse;
}
.tree-row {
  border-top: 1px solid var(--border);
  transition: background 150ms var(--ease);
}
.tree-row:first-child { border-top: none; }
.tree-row:hover { background: var(--elevated); }
.tree-row td { padding: 7px 14px; font-size: 13px; }
.tree-icon {
  width: 28px;
  color: var(--text-muted);
  text-align: center;
  vertical-align: middle;
  padding-right: 0 !important;
}
.tree-name a { color: var(--text); font-weight: 450; }
.tree-name a:hover { color: #ffffff; }
.tree-size {
  text-align: right;
  color: var(--text-muted);
  font-family: var(--font-mono);
  font-size: 12px;
}

/* Language Bar */
.lang-bar {
  display: flex;
  height: 6px;
  border-radius: 999px;
  overflow: hidden;
  background: var(--elevated);
  gap: 1px;
  margin: 8px 0 10px;
}
.lang-seg {
  height: 100%;
  transition: opacity 150ms var(--ease);
}
.lang-seg:hover { opacity: 0.8; }

.lang-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 12px;
  font-size: 12px;
}
.lang-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--text);
}
.lang-pct {
  color: var(--text-secondary);
  font-family: var(--font-mono);
  font-size: 11.5px;
}

/* Sidebar */
.sidebar-section {
  padding: 14px 0;
  border-bottom: 1px solid var(--border);
}
.sidebar-section:first-child { padding-top: 0; }
.sidebar-section:last-child { border-bottom: none; }
.sidebar-title {
  font-size: 11.5px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--text-muted);
  margin: 0 0 8px;
}

.dpl-group { margin-top: 8px; }
.dpl-label { font-size: 11px; color: var(--text-muted); margin-bottom: 4px; display: block; }
.pill-row { display: flex; flex-wrap: wrap; gap: 5px; }

/* Code Viewer */
.blob-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 9px 14px;
  background: var(--elevated);
  border-bottom: 1px solid var(--border);
  flex-wrap: wrap;
}
.blob-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  font-family: var(--font-mono);
  font-size: 12px;
  color: var(--text-secondary);
}

.code-scroll { overflow-x: auto; }
.code-table {
  width: 100%;
  border-collapse: collapse;
  font-family: var(--font-mono);
  font-size: 12.5px;
  line-height: 1.55;
}
.code-table tr:hover { background: rgba(255, 255, 255, 0.02); }
.line-num {
  width: 48px;
  padding: 0 12px;
  text-align: right;
  user-select: none;
  color: var(--text-muted);
  border-right: 1px solid var(--border);
}
.line-num a { color: inherit; }
.line-num a:hover { color: var(--text); text-decoration: none; }
.line-code {
  padding: 0 14px;
  white-space: pre;
  color: #e4e4e7;
}

/* Syntax Tokens (restrained neutral-friendly dark syntax) */
.tok-kw { color: #f472b6; font-weight: 500; }
.tok-str { color: #86efac; }
.tok-num { color: #93c5fd; }
.tok-com { color: #71717a; font-style: italic; }
.tok-fn { color: #c4b5fd; }
.tok-type { color: #fdba74; }

/* Explain Drawer */
.explain-drawer {
  max-height: 0;
  opacity: 0;
  overflow: hidden;
  transition: max-height 240ms var(--ease), opacity 200ms var(--ease);
  border-bottom: 0 solid var(--border);
  background: var(--bg);
}
.explain-drawer.open {
  max-height: 480px;
  opacity: 1;
  overflow-y: auto;
  border-bottom: 1px solid var(--border);
}
.explain-inner { padding: 14px 16px; }
.explain-summary {
  font-size: 13px;
  color: var(--text);
  margin: 0 0 10px;
}
.explain-list {
  display: grid;
  gap: 4px;
}
.explain-item {
  display: grid;
  grid-template-columns: 42px 72px 1fr;
  gap: 10px;
  align-items: baseline;
  font-size: 12px;
  padding: 4px 8px;
  border-radius: var(--radius-sm);
  background: var(--surface);
  border: 1px solid var(--border);
}
.explain-ln { font-family: var(--font-mono); color: var(--text-muted); }
.explain-kind {
  font-family: var(--font-mono);
  font-size: 10.5px;
  color: var(--text-secondary);
  text-transform: uppercase;
}
.explain-note { color: var(--text-secondary); }

/* Markdown */
.markdown-body {
  padding: 20px 24px;
  font-size: 14px;
  line-height: 1.65;
  color: #e4e4e7;
}
.markdown-body a {
  color: var(--text);
  text-decoration: underline;
  text-decoration-color: var(--border-strong);
}
.markdown-body a:hover { text-decoration-color: var(--text); }
.markdown-body h1, .markdown-body h2, .markdown-body h3 {
  margin-top: 20px;
  margin-bottom: 8px;
  font-weight: 600;
  color: var(--text);
  letter-spacing: -0.015em;
}
.markdown-body h1 { font-size: 20px; border-bottom: 1px solid var(--border); padding-bottom: 6px; margin-top: 0; }
.markdown-body h2 { font-size: 16.5px; border-bottom: 1px solid var(--border); padding-bottom: 5px; }
.markdown-body h3 { font-size: 14.5px; }
.markdown-body code {
  font-family: var(--font-mono);
  font-size: 12px;
  background: var(--elevated);
  border: 1px solid var(--border);
  padding: 1px 5px;
  border-radius: var(--radius-sm);
}
.markdown-body .md-code-wrap {
  position: relative;
  margin: 12px 0;
}
.markdown-body .md-code-toolbar {
  position: absolute;
  top: 7px;
  right: 8px;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  z-index: 2;
  background: color-mix(in srgb, var(--bg) 88%, transparent);
  padding: 2px 2px 2px 6px;
  border-radius: var(--radius-sm);
}
.markdown-body .md-code-lang {
  font-size: 11px;
  font-family: var(--font-mono);
  color: var(--text-muted);
  user-select: none;
}
.markdown-body .md-code-copy {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  padding: 0;
  border-radius: var(--radius-sm);
  border: 1px solid var(--border);
  background: var(--surface);
  color: var(--text-secondary);
  cursor: pointer;
  opacity: 0.78;
  transition: opacity 140ms ease, background 140ms ease, color 140ms ease, border-color 140ms ease;
}
.markdown-body .md-code-wrap:hover .md-code-copy,
.markdown-body .md-code-copy:focus-visible {
  opacity: 1;
}
.markdown-body .md-code-copy:hover {
  background: var(--elevated);
  color: var(--text);
  border-color: var(--border-strong);
}
.markdown-body .md-code-copy.is-copied {
  opacity: 1;
  color: #3FB950;
  border-color: rgba(63, 185, 80, 0.45);
}
.markdown-body pre {
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 12px 14px;
  overflow-x: auto;
  margin: 0;
}
.markdown-body .md-code-wrap pre {
  padding-right: 92px;
}
.markdown-body pre code { background: none; border: none; padding: 0; }
.markdown-body blockquote {
  margin: 10px 0;
  padding: 2px 12px;
  border-left: 2px solid var(--border-strong);
  color: var(--text-secondary);
}
.markdown-body .md-table {
  width: 100%;
  border-collapse: collapse;
  margin: 12px 0;
}
.markdown-body .md-table th, .markdown-body .md-table td {
  border: 1px solid var(--border);
  padding: 7px 10px;
  text-align: left;
}
.markdown-body .md-table th { background: var(--elevated); color: var(--text); }

/* Diff Viewer */
.diff-block {
  font-family: var(--font-mono);
  font-size: 12px;
  line-height: 1.55;
  overflow-x: auto;
  padding: 8px 0;
}
.diff-line { padding: 0 14px; white-space: pre; }
.diff-add { background: rgba(34, 197, 94, 0.12); color: #bbf7d0; }
.diff-del { background: rgba(239, 68, 68, 0.12); color: #fecaca; }
.diff-hunk { background: var(--elevated); color: var(--text-secondary); padding-top: 3px; padding-bottom: 3px; }

/* Forms & Settings */
.form-card {
  max-width: 540px;
  margin: 0 auto;
  padding: 22px 24px;
}
.field { margin-bottom: 14px; }
.field label {
  display: block;
  font-size: 12.5px;
  font-weight: 500;
  margin-bottom: 5px;
  color: var(--text);
}
.field input[type="text"],
.field input[type="password"],
.field input[type="email"],
.field input[type="url"],
.field select,
.field textarea {
  width: 100%;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 7px 10px;
  color: var(--text);
  font-family: inherit;
  font-size: 13px;
  outline: none;
  transition: border-color 150ms var(--ease);
}
.field textarea { min-height: 100px; resize: vertical; font-family: var(--font-mono); font-size: 12.5px; }
.field input:focus, .field select:focus, .field textarea:focus { border-color: var(--border-strong); }

.setting-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 14px 16px;
}
.setting-label {
  font-size: 13.5px;
  font-weight: 550;
  color: var(--text);
  display: block;
  margin-bottom: 3px;
}
.setting-desc {
  font-size: 12.5px;
  color: var(--text-secondary);
  margin: 0;
  line-height: 1.45;
}

.toggle {
  position: relative;
  display: inline-block;
  width: 36px;
  height: 20px;
  flex-shrink: 0;
  margin-top: 2px;
}
.toggle input {
  opacity: 0;
  width: 0;
  height: 0;
}
.toggle-track {
  position: absolute;
  inset: 0;
  background: var(--elevated);
  border: 1px solid var(--border-strong);
  border-radius: 999px;
  cursor: pointer;
  transition: background 150ms var(--ease), border-color 150ms var(--ease);
}
.toggle-track::after {
  content: "";
  position: absolute;
  top: 2px;
  left: 2px;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: var(--text-secondary);
  transition: transform 150ms var(--ease), background 150ms var(--ease);
}
.toggle input:checked + .toggle-track {
  background: var(--text);
  border-color: var(--text);
}
.toggle input:checked + .toggle-track::after {
  transform: translateX(16px);
  background: var(--bg);
}
.toggle input:focus-visible + .toggle-track {
  outline: 2px solid var(--text);
  outline-offset: 2px;
}

.alert {
  padding: 10px 14px;
  border-radius: var(--radius);
  margin-bottom: 14px;
  font-size: 13px;
  border: 1px solid var(--border);
}
.alert-error { background: var(--danger-soft); border-color: rgba(239, 68, 68, 0.35); color: #fecaca; }
.alert-ok { background: var(--green-soft); border-color: rgba(34, 197, 94, 0.3); color: #bbf7d0; }

/* List items (commits, issues, PRs) */
.list-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 11px 16px;
  border-top: 1px solid var(--border);
  transition: background 150ms var(--ease);
}
.list-row:first-child { border-top: none; }
.list-row:hover { background: var(--elevated); }
.list-title { font-weight: 550; color: var(--text); font-size: 13.5px; }
.list-sub { font-size: 12px; color: var(--text-secondary); margin-top: 2px; }
.sha-pill {
  font-family: var(--font-mono);
  font-size: 12px;
  padding: 2px 7px;
  border-radius: var(--radius-sm);
  background: var(--elevated);
  border: 1px solid var(--border);
  color: var(--text-secondary);
  flex-shrink: 0;
}
.sha-pill:hover { color: var(--text); border-color: var(--border-strong); text-decoration: none; }

.empty-state {
  text-align: center;
  padding: 36px 20px;
  color: var(--text-secondary);
}

.footer {
  max-width: 1200px;
  width: 100%;
  margin: auto auto 0;
  padding: 16px 20px 28px;
  border-top: 1px solid var(--border);
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  font-size: 12px;
  color: var(--text-muted);
}

/* Theme-aware overrides */
html { scrollbar-color: var(--border) var(--bg); }
::-webkit-scrollbar-track { background: var(--bg); }
::-webkit-scrollbar-thumb { background: var(--border); }
::-webkit-scrollbar-thumb:hover { background: var(--border-strong); }
::selection { background: var(--border-strong); color: var(--text); }
a:hover { color: var(--text-strong); }
.btn:hover { background: var(--hover-bg); color: var(--text-strong); }
.pill-open, .pill-permit { color: var(--green-text); }
.pill-closed, .pill-forbid { color: var(--danger-text); }
.pill-merged { color: var(--purple-text); }
.pill-require { color: var(--amber-text); }
.markdown-body { color: var(--text-code); }
.diff-add { background: var(--green-soft); color: var(--diff-add-text); }
.diff-del { background: var(--danger-soft); color: var(--diff-del-text); }
.alert-error { color: var(--danger-text); }
.alert-ok { color: var(--green-text); }
.code-table { font-size: var(--code-font-size); tab-size: var(--tab-size); -moz-tab-size: var(--tab-size); }
.code-table tr:hover { background: rgba(128, 128, 128, 0.06); }
.line-code { color: var(--text-code); }
.tok-kw { color: var(--tok-kw); }
.tok-str { color: var(--tok-str); }
.tok-num { color: var(--tok-num); }
.tok-com { color: var(--tok-com); }
.tok-fn { color: var(--tok-fn); }
.tok-type { color: var(--tok-type); }
body.wrap-lines .line-code { white-space: pre-wrap; word-break: break-word; }
body.hide-line-numbers .line-num { display: none; }
body.compact-mode .repo-row, body.compact-mode .list-row { padding: 7px 12px; }
body.compact-mode .tree-row td { padding: 4px 12px; }
body.compact-mode .container { padding: 14px 16px 40px; }

/* Collapsible Slide-Over Drawer App Shell */
.topbar-inner { max-width: none; padding: 0 18px; }
.app-shell { display: flex; min-height: calc(100vh - 52px); }
.app-sidebar {
  position: fixed;
  top: 52px;
  left: 0;
  bottom: 0;
  z-index: 60;
  width: 256px;
  background: var(--bg);
  border-right: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  padding: 12px 10px;
  overflow-y: auto;
  transform: translateX(-100%);
  transition: transform 200ms var(--ease);
}
body.sidebar-open .app-sidebar { transform: translateX(0); }
.sidebar-nav-group { display: flex; flex-direction: column; gap: 2px; }
.sidebar-divider { height: 1px; background: var(--border); margin: 10px 6px; }
.sidebar-item {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 6px 10px;
  border-radius: var(--radius);
  font-size: 13px;
  font-weight: 450;
  color: var(--text-secondary);
  transition: background 150ms var(--ease), color 150ms var(--ease);
}
.sidebar-item:hover { background: var(--elevated); color: var(--text); text-decoration: none; }
.sidebar-item.active { background: var(--elevated); color: var(--text); font-weight: 550; }
.app-main { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.sidebar-toggle {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  border-radius: var(--radius);
  border: 1px solid var(--border);
  background: var(--surface);
  color: var(--text);
  cursor: pointer;
  flex-shrink: 0;
  transition: background 150ms var(--ease), border-color 150ms var(--ease);
}
.sidebar-toggle:hover { background: var(--elevated); border-color: var(--border-strong); }
.sidebar-backdrop { display: none; }
body.sidebar-open .sidebar-backdrop {
  display: block;
  position: fixed;
  inset: 52px 0 0 0;
  background: rgba(0, 0, 0, 0.55);
  z-index: 50;
}

/* GitHub-Style 2-Column User Profile */
.profile-layout {
  display: grid;
  grid-template-columns: 260px minmax(0, 1fr);
  gap: 28px;
  align-items: start;
}
@media (max-width: 820px) {
  .profile-layout { grid-template-columns: 1fr; gap: 20px; }
}
.profile-sidebar { display: flex; flex-direction: column; gap: 12px; }
.profile-avatar {
  width: 224px;
  height: 224px;
  border-radius: 50%;
  background: var(--elevated);
  border: 1px solid var(--border-strong);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 72px;
  font-weight: 600;
  color: var(--text);
  letter-spacing: -0.04em;
  overflow: hidden;
  user-select: none;
}
.profile-avatar-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
@media (max-width: 820px) {
  .profile-avatar { width: 96px; height: 96px; font-size: 36px; }
}
.profile-names h1 {
  margin: 0;
  font-size: 21px;
  font-weight: 600;
  line-height: 1.25;
  letter-spacing: -0.02em;
}
.profile-handle {
  font-size: 15px;
  color: var(--text-secondary);
  font-weight: 400;
}
.profile-stats {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
  color: var(--text-secondary);
  flex-wrap: wrap;
}
.profile-stats strong { color: var(--text); font-weight: 600; }
.profile-org-grid { display: flex; flex-wrap: wrap; gap: 6px; }
.profile-org-tile {
  width: 32px;
  height: 32px;
  border-radius: var(--radius);
  background: var(--elevated);
  border: 1px solid var(--border);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 600;
  color: var(--text);
  transition: border-color 150ms var(--ease), background 150ms var(--ease);
}
.profile-org-tile:hover { border-color: var(--border-strong); background: var(--hover-bg); text-decoration: none; }

.profile-tabs {
  display: flex;
  align-items: center;
  gap: 4px;
  border-bottom: 1px solid var(--border);
  margin-bottom: 18px;
}
.profile-tab {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 12px;
  font-size: 13px;
  font-weight: 500;
  color: var(--text-secondary);
  border-bottom: 2px solid transparent;
  margin-bottom: -1px;
  transition: color 150ms var(--ease), border-color 150ms var(--ease);
}
.profile-tab:hover { color: var(--text); text-decoration: none; }
.profile-tab.active { color: var(--text); border-bottom-color: var(--text); }

.pinned-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 20px;
}
@media (max-width: 680px) { .pinned-grid { grid-template-columns: 1fr; } }
.pinned-card {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 10px;
  padding: 13px 15px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  transition: border-color 150ms var(--ease), background 150ms var(--ease);
}
.pinned-card:hover { border-color: var(--border-strong); background: var(--elevated); }

.pinned-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 10px;
}
.pinned-header .section-label { margin: 0; }
.pinned-customize-link {
  font-size: 12px;
  color: var(--text-muted);
  transition: color 150ms var(--ease);
}
.pinned-customize-link:hover { color: var(--text); text-decoration: none; }

.profile-status {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 5px 10px;
  border-radius: var(--radius);
  border: 1px solid var(--border);
  background: var(--surface);
  font-size: 12.5px;
  color: var(--text-secondary);
  line-height: 1.35;
}
.profile-status svg { flex-shrink: 0; color: var(--text-muted); }
.profile-meta-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 12.5px;
  color: var(--text-secondary);
}
.profile-meta-item {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}
.profile-meta-item svg { flex-shrink: 0; color: var(--text-muted); }
.profile-meta-item a {
  color: var(--text-secondary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.profile-meta-item a:hover { color: var(--text); }
.profile-meta-item span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* Contributions Heatmap */
.contrib-card {
  padding: 14px 16px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
}
.contrib-scroll { overflow-x: auto; padding-bottom: 4px; }
.contrib-wrap { display: block; width: 100%; min-width: 560px; }
.contrib-months {
  display: grid;
  grid-template-columns: repeat(53, minmax(0, 1fr));
  gap: 2px;
  margin-left: 30px;
  margin-bottom: 5px;
  font-size: 10px;
  line-height: 12px;
  color: var(--text-muted);
  user-select: none;
}
.contrib-month-lbl {
  white-space: nowrap;
  overflow: visible;
}
.contrib-body {
  display: flex;
  align-items: stretch;
  width: 100%;
}
.contrib-weekdays {
  display: grid;
  grid-template-rows: repeat(7, 1fr);
  gap: 2px;
  width: 24px;
  margin-right: 6px;
  font-size: 9.5px;
  line-height: 1;
  color: var(--text-muted);
  text-align: right;
  align-items: center;
  user-select: none;
  flex-shrink: 0;
}
.contrib-grid {
  flex: 1;
  min-width: 0;
  display: grid;
  grid-auto-flow: column;
  grid-template-rows: repeat(7, 1fr);
  grid-template-columns: repeat(53, minmax(0, 1fr));
  gap: 2px;
}
.contrib-cell {
  width: 100%;
  aspect-ratio: 1 / 1;
  border-radius: 2px;
  background: var(--elevated);
  border: 1px solid rgba(128, 128, 128, 0.08);
  display: block;
}
.contrib-cell.contrib-future {
  visibility: hidden;
  pointer-events: none;
}

/* 3-column GitHub-style signed-in dashboard */
.dash-grid {
  display: grid;
  grid-template-columns: 240px minmax(0, 1fr) 240px;
  gap: 22px;
  align-items: start;
}
.dash-rail {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.dash-acct {
  display: flex;
  align-items: center;
  gap: 10px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--border);
}
.dash-acct-avatar {
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background: var(--elevated);
  border: 1px solid var(--border-strong);
  display: grid;
  place-items: center;
  font-size: 13px;
  font-weight: 600;
  color: var(--text);
  overflow: hidden;
  flex-shrink: 0;
}
.dash-acct-avatar img { width: 100%; height: 100%; object-fit: cover; display: block; }
.dash-repo-filter {
  width: 100%;
  padding: 5px 9px;
  font-size: 12px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  color: var(--text);
  margin-bottom: 8px;
}
.dash-repo-filter:focus { outline: none; border-color: var(--border-strong); }
.dash-repo-link {
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 4px 6px;
  border-radius: var(--radius-sm);
  color: var(--text);
  font-size: 12.5px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.dash-repo-link:hover { background: var(--elevated); text-decoration: none; }
.dash-repo-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--text-muted);
  flex-shrink: 0;
}
@media (max-width: 1040px) {
  .dash-grid { grid-template-columns: 220px minmax(0, 1fr); }
  .dash-right { grid-column: 1 / -1; }
}
@media (max-width: 760px) {
  .dash-grid { grid-template-columns: 1fr; }
}

/* Signed-out About / Landing Page (taste-minimalist + Obsidian & Vermilion) */
.about-shell {
  max-width: 960px;
  margin: 0 auto;
}
@media (prefers-reduced-motion: no-preference) {
  @keyframes aboutEnter {
    from { opacity: 0; transform: translateY(10px); }
    to { opacity: 1; transform: translateY(0); }
  }
  .about-enter {
    animation: aboutEnter 0.55s cubic-bezier(0.16, 1, 0.3, 1) both;
  }
  .about-enter-2 { animation-delay: 80ms; }
  .about-enter-3 { animation-delay: 160ms; }
}
.about-hero {
  min-height: calc(100vh - 140px);
  display: flex;
  flex-direction: column;
  justify-content: center;
  padding: 56px 0 72px;
}
.about-mark {
  width: 48px;
  height: 48px;
  margin-bottom: 28px;
}
.about-title {
  margin: 0 0 20px;
  font-family: "SF Pro Display", "Helvetica Neue", -apple-system, BlinkMacSystemFont, sans-serif;
  font-size: clamp(38px, 6vw, 64px);
  font-weight: 650;
  line-height: 1.04;
  letter-spacing: -0.035em;
  color: var(--text);
  max-width: 19ch;
  text-wrap: normal;
}
.about-title .dot {
  color: #FF5A1F;
}
.about-tw {
  position: relative;
  display: block;
}
.about-tw-sizer {
  visibility: hidden;
  display: block;
}
.about-tw-live {
  position: absolute;
  inset: 0;
  display: block;
}
.about-tw-caret {
  display: inline-block;
  width: 0.08em;
  min-width: 3px;
  height: 0.86em;
  margin-left: 0.06em;
  background: #FF5A1F;
  vertical-align: -0.08em;
  border-radius: 1px;
}
@media (prefers-reduced-motion: no-preference) {
  @keyframes aboutCaretBlink {
    0%, 49% { opacity: 1; }
    50%, 100% { opacity: 0; }
  }
  .about-tw-caret.is-done {
    animation: aboutCaretBlink 1.05s steps(1, end) infinite;
  }
}
.about-lead {
  margin: 0 0 32px;
  font-size: 17px;
  line-height: 1.6;
  color: var(--text-secondary);
  max-width: 48ch;
}
.about-actions {
  display: flex;
  align-items: center;
  gap: 18px;
  flex-wrap: wrap;
}
.btn-vermilion {
  background: #FF5A1F;
  border-color: #FF5A1F;
  color: #09090B;
  font-weight: 600;
  padding: 9px 18px;
  font-size: 14px;
  border-radius: 6px;
  transition: background 160ms ease, transform 120ms ease;
}
.btn-vermilion:hover {
  background: #ff6e3a;
  border-color: #ff6e3a;
  color: #09090B;
  text-decoration: none;
}
.btn-vermilion:active {
  transform: scale(0.98);
}
.about-text-link {
  font-size: 14px;
  font-weight: 500;
  color: var(--text-secondary);
  text-decoration: none;
  transition: color 150ms ease;
}
.about-text-link:hover {
  color: var(--text);
  text-decoration: none;
}
.about-section {
  padding: 64px 0;
  border-top: 1px solid var(--border);
}
.about-app-frame {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 10px;
  overflow: hidden;
}
.about-app-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 18px;
  border-bottom: 1px solid var(--border);
  font-size: 13px;
}
.about-app-body {
  display: grid;
  grid-template-columns: minmax(0, 1.5fr) 260px;
  gap: 0;
}
.about-app-tree {
  border-right: 1px solid var(--border);
}
.about-app-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 18px;
  border-bottom: 1px solid var(--border);
  font-family: var(--font-mono);
  font-size: 12.5px;
  color: var(--text);
}
.about-app-row:last-child { border-bottom: 0; }
.about-app-row span:last-child { color: var(--text-muted); font-size: 12px; }
.about-app-side {
  padding: 18px;
}
.about-app-bar {
  display: flex;
  height: 7px;
  border-radius: 3px;
  overflow: hidden;
  background: var(--elevated);
  margin: 10px 0 12px;
}
.about-spec-list {
  border-top: 1px solid var(--border);
}
.about-spec-row {
  display: grid;
  grid-template-columns: 240px minmax(0, 1fr);
  gap: 24px;
  padding: 28px 0;
  border-bottom: 1px solid var(--border);
  align-items: baseline;
}
.about-spec-label {
  font-size: 14px;
  font-weight: 600;
  color: var(--text);
  letter-spacing: -0.01em;
}
.about-spec-body {
  margin: 0;
  font-size: 15px;
  line-height: 1.6;
  color: var(--text-secondary);
  max-width: 58ch;
}
@media (max-width: 780px) {
  .about-hero { min-height: auto; padding: 32px 0 48px; }
  .about-app-body { grid-template-columns: 1fr; }
  .about-app-tree { border-right: 0; border-bottom: 1px solid var(--border); }
  .about-spec-row { grid-template-columns: 1fr; gap: 8px; padding: 20px 0; }
}
.contrib-l1 { background: #14532d; border-color: rgba(34, 197, 94, 0.25); }
.contrib-l2 { background: #15803d; border-color: rgba(34, 197, 94, 0.35); }
.contrib-l3 { background: #22c55e; border-color: rgba(34, 197, 94, 0.45); }
.contrib-l4 { background: #4ade80; border-color: rgba(74, 222, 128, 0.55); }
:root[data-theme="light"] .contrib-l1 { background: #bbf7d0; }
:root[data-theme="light"] .contrib-l2 { background: #86efac; }
:root[data-theme="light"] .contrib-l3 { background: #22c55e; }
:root[data-theme="light"] .contrib-l4 { background: #15803d; }
.contrib-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 10px;
  font-size: 11.5px;
  color: var(--text-muted);
}
.contrib-legend { display: inline-flex; align-items: center; gap: 3px; }

/* Auth details block */
.auth-divider {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 16px 0;
  color: var(--text-muted);
  font-size: 11.5px;
}
.auth-divider::before, .auth-divider::after {
  content: "";
  flex: 1;
  height: 1px;
  background: var(--border);
}
.gh-token-details {
  margin-top: 12px;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: var(--bg);
}
.gh-token-details summary {
  padding: 9px 12px;
  font-size: 12.5px;
  font-weight: 500;
  color: var(--text-secondary);
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 8px;
  list-style: none;
}
.gh-token-details summary::-webkit-details-marker { display: none; }
.gh-token-details summary:hover { color: var(--text); }
.gh-token-details[open] summary { border-bottom: 1px solid var(--border); color: var(--text); }
.gh-token-body { padding: 12px; }

.user-avatar-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 9px 3px 4px;
  border-radius: 999px;
  border: 1px solid var(--border);
  background: var(--surface);
  color: var(--text);
  font-size: 12.5px;
  font-weight: 500;
}
.user-avatar-chip:hover { background: var(--elevated); text-decoration: none; }
.user-avatar-dot {
  width: 20px;
  height: 20px;
  border-radius: 50%;
  background: var(--elevated);
  border: 1px solid var(--border-strong);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 11px;
  font-weight: 600;
  color: var(--text);
}

/* Top-Right Avatar Dropdown Menu */
.avatar-menu { position: relative; display: inline-flex; align-items: center; }
.avatar-trigger {
  width: 30px;
  height: 30px;
  padding: 0;
  border-radius: 50%;
  border: 1px solid var(--border-strong);
  background: var(--elevated);
  color: var(--text);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  overflow: hidden;
  transition: border-color 150ms var(--ease), box-shadow 150ms var(--ease);
}
.avatar-trigger:hover, .avatar-menu.open .avatar-trigger {
  border-color: var(--text-secondary);
  box-shadow: 0 0 0 2px rgba(255, 255, 255, 0.06);
}
.avatar-trigger img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}
.avatar-popover {
  display: none;
  position: absolute;
  right: 0;
  top: calc(100% + 6px);
  min-width: 232px;
  background: var(--surface);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius);
  padding: 4px;
  z-index: 60;
  box-shadow: 0 10px 28px rgba(0, 0, 0, 0.42);
}
.avatar-menu.open .avatar-popover { display: block; }
.avatar-popover-header {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px 10px;
  border-bottom: 1px solid var(--border);
  margin-bottom: 4px;
}
.avatar-popover-avatar {
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background: var(--elevated);
  border: 1px solid var(--border-strong);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  font-weight: 600;
  color: var(--text);
  overflow: hidden;
  flex-shrink: 0;
}
.avatar-popover-avatar img { width: 100%; height: 100%; object-fit: cover; display: block; }
.avatar-popover-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--text);
  line-height: 1.25;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.avatar-popover-handle {
  font-size: 12px;
  color: var(--text-muted);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.avatar-popover-item {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 6px 10px;
  border-radius: var(--radius-sm);
  border: none;
  background: transparent;
  color: var(--text);
  font-size: 12.5px;
  font-family: inherit;
  text-align: left;
  cursor: pointer;
  text-decoration: none;
  transition: background 120ms var(--ease);
}
.avatar-popover-item svg { color: var(--text-muted); flex-shrink: 0; }
.avatar-popover-item:hover { background: var(--elevated); text-decoration: none; color: var(--text); }
.avatar-popover-item:hover svg { color: var(--text); }
.avatar-popover-divider { height: 1px; background: var(--border); margin: 4px 0; }

/* Profile Settings & Pin Customizer */
.profile-settings-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 210px;
  gap: 24px;
  align-items: start;
}
@media (max-width: 720px) {
  .profile-settings-grid { grid-template-columns: 1fr; }
}
.profile-preview-card {
  padding: 16px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  gap: 10px;
}
.profile-preview-avatar {
  width: 140px;
  height: 140px;
  border-radius: 50%;
  background: var(--elevated);
  border: 1px solid var(--border-strong);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 48px;
  font-weight: 600;
  color: var(--text);
  overflow: hidden;
}
.profile-preview-avatar img { width: 100%; height: 100%; object-fit: cover; display: block; }
.pin-check-list { display: flex; flex-direction: column; }
.pin-check-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 10px 14px;
  border-top: 1px solid var(--border);
  cursor: pointer;
  transition: background 120ms var(--ease);
}
.pin-check-item:first-child { border-top: none; }
.pin-check-item:hover { background: var(--elevated); }
.pin-check-item input[type="checkbox"] {
  margin-top: 3px;
  accent-color: var(--text);
  cursor: pointer;
}

/* Org description 2-line clamp */
.org-desc-clamp {
  font-size: 12px;
  color: var(--text-secondary);
  margin-top: 2px;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  line-height: 1.45;
}

/* Settings sub-tabs */
.settings-tabs { display: flex; align-items: center; gap: 4px; border-bottom: 1px solid var(--border); margin-bottom: 16px; }
.settings-tab {
  padding: 8px 12px;
  font-size: 13px;
  font-weight: 500;
  color: var(--text-secondary);
  border-bottom: 2px solid transparent;
  margin-bottom: -1px;
  transition: color 150ms var(--ease), border-color 150ms var(--ease);
}
.settings-tab:hover { color: var(--text); text-decoration: none; }
.settings-tab.active { color: var(--text); border-bottom-color: var(--text); }
.setting-row + .setting-row { border-top: 1px solid var(--border); }
.setting-control { flex-shrink: 0; min-width: 140px; display: flex; justify-content: flex-end; align-items: center; }
.setting-control select {
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 5px 10px;
  color: var(--text);
  font-family: inherit;
  font-size: 12.5px;
}

/* Stars & Forks */
.stat-chip { display: inline-flex; align-items: center; gap: 4px; color: var(--text-secondary); font-size: 12px; font-variant-numeric: tabular-nums; }
.repo-header-top { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; margin-bottom: 10px; }
.repo-header-top .repo-breadcrumb { margin-bottom: 0; }
.repo-header-actions { display: flex; align-items: center; gap: 6px; }
.btn-stat {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 10px;
  border-radius: var(--radius);
  border: 1px solid var(--border);
  background: var(--elevated);
  color: var(--text);
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  font-family: inherit;
  transition: background 150ms var(--ease), border-color 150ms var(--ease);
}
.btn-stat:hover { background: var(--hover-bg); border-color: var(--border-strong); text-decoration: none; }
.btn-stat.starred { border-color: var(--border-strong); background: var(--bg); }
.btn-stat .stat-count { padding-left: 5px; margin-left: 2px; border-left: 1px solid var(--border); color: var(--text-secondary); font-variant-numeric: tabular-nums; }

/* Home Hub */
.quick-actions-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 12px 16px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  margin-bottom: 16px;
}
.rotm-inline {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 9px 14px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-left: 3px solid var(--text);
  border-radius: var(--radius);
  margin-bottom: 16px;
  font-size: 12.5px;
}
.top-repos-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin-bottom: 18px; }
@media (max-width: 820px) { .top-repos-grid { grid-template-columns: 1fr; } }
.top-repo-card {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 8px;
  padding: 12px 14px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  transition: border-color 150ms var(--ease), background 150ms var(--ease);
}
.top-repo-card:hover { border-color: var(--border-strong); background: var(--elevated); }
.section-label { font-size: 11.5px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; color: var(--text-muted); margin: 0 0 8px; }

/* Download & Plus Popovers (<details>) */
.download-menu { position: relative; display: inline-block; }
.download-menu summary { list-style: none; }
.download-menu summary::-webkit-details-marker { display: none; }
.download-popover {
  position: absolute;
  right: 0;
  top: calc(100% + 4px);
  min-width: 176px;
  background: var(--surface);
  border: 1px solid var(--border-strong);
  border-radius: var(--radius);
  padding: 4px;
  z-index: 45;
}
.download-popover a {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 6px 10px;
  font-size: 12.5px;
  border-radius: var(--radius-sm);
  color: var(--text);
}
.download-popover a:hover { background: var(--elevated); text-decoration: none; }

/* Vote Bar */
.vote-bar-track { height: 5px; background: var(--elevated); border-radius: 999px; overflow: hidden; width: 110px; }
.vote-bar-fill { height: 100%; background: var(--text); border-radius: 999px; }

/* Live Interactive .md Builder & File Editor */
.editor-shell { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); overflow: hidden; }
.editor-topbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 8px 12px;
  background: var(--elevated);
  border-bottom: 1px solid var(--border);
  flex-wrap: wrap;
}
.editor-md-toolbar {
  display: flex;
  align-items: center;
  gap: 3px;
  padding: 6px 10px;
  background: var(--surface);
  border-bottom: 1px solid var(--border);
  flex-wrap: wrap;
}
.md-tool-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  height: 26px;
  padding: 0 7px;
  border-radius: var(--radius-sm);
  border: 1px solid transparent;
  background: transparent;
  color: var(--text-secondary);
  font-size: 11.5px;
  font-weight: 500;
  cursor: pointer;
  font-family: var(--font-mono);
}
.md-tool-btn:hover { background: var(--elevated); border-color: var(--border); color: var(--text); }
.pane-switcher { display: inline-flex; border: 1px solid var(--border); border-radius: var(--radius-sm); overflow: hidden; }
.pane-btn {
  padding: 3px 10px;
  background: transparent;
  border: none;
  border-right: 1px solid var(--border);
  color: var(--text-secondary);
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  font-family: inherit;
}
.pane-btn:last-child { border-right: none; }
.pane-btn.active { background: var(--text); color: var(--bg); }
.editor-body { display: grid; grid-template-columns: 1fr 1fr; min-height: 440px; }
.editor-body.mode-write { grid-template-columns: 1fr; }
.editor-body.mode-write .editor-preview-pane { display: none; }
.editor-body.mode-preview { grid-template-columns: 1fr; }
.editor-body.mode-preview .editor-write-pane { display: none; }
@media (max-width: 820px) { .editor-body { grid-template-columns: 1fr; } }
.editor-write-pane { display: flex; flex-direction: column; border-right: 1px solid var(--border); }
.editor-body.mode-write .editor-write-pane { border-right: none; }
.editor-textarea {
  width: 100%;
  min-height: 440px;
  flex: 1;
  background: var(--bg);
  color: var(--text-code);
  border: none;
  padding: 14px 16px;
  font-family: var(--font-mono);
  font-size: var(--code-font-size);
  line-height: 1.55;
  tab-size: var(--tab-size);
  resize: vertical;
  outline: none;
  white-space: pre;
  overflow-x: auto;
}
body.wrap-lines .editor-textarea { white-space: pre-wrap; word-break: break-word; }
.editor-preview-pane { background: var(--surface); overflow-y: auto; max-height: 620px; }

/* Code Search Matches */
.search-match {
  display: flex;
  align-items: baseline;
  gap: 10px;
  padding: 5px 14px;
  border-top: 1px solid var(--border);
  font-family: var(--font-mono);
  font-size: 12px;
}
.search-match:hover { background: var(--elevated); }
.search-match-ln { color: var(--text-muted); min-width: 38px; text-align: right; font-variant-numeric: tabular-nums; }
.search-match-code { color: var(--text-code); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
"""

JS = """
function _copyString(text, onDone) {
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(onDone).catch(() => {
      _copyFallback(text);
      onDone();
    });
  } else {
    _copyFallback(text);
    onDone();
  }
}
function _copyFallback(text) {
  const ta = document.createElement('textarea');
  ta.value = text;
  ta.setAttribute('readonly', '');
  ta.style.position = 'fixed';
  ta.style.opacity = '0';
  document.body.appendChild(ta);
  ta.select();
  try { document.execCommand('copy'); } catch (e) {}
  document.body.removeChild(ta);
}
const _COPY_ICON_SVG = '<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="5" y="5" width="9" height="9" rx="1.5"/><path d="M11 5V3.5A1.5 1.5 0 0 0 9.5 2h-6A1.5 1.5 0 0 0 2 3.5v6A1.5 1.5 0 0 0 3.5 11H5"/></svg>';
const _CHECK_ICON_SVG = '<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 8.5l3.2 3.2L13 4.5"/></svg>';
function copyCodeBlock(btn) {
  const wrap = btn.closest('.md-code-wrap');
  const code = wrap && wrap.querySelector('pre code');
  if (!code) return;
  const text = code.innerText.replace(/\n$/, '');
  _copyString(text, () => {
    btn.classList.add('is-copied');
    btn.innerHTML = _CHECK_ICON_SVG;
    btn.setAttribute('title', 'Copied');
    clearTimeout(btn._copyTimer);
    btn._copyTimer = setTimeout(() => {
      btn.classList.remove('is-copied');
      btn.innerHTML = _COPY_ICON_SVG;
      btn.setAttribute('title', 'Copy');
    }, 1600);
  });
}
function copyBlobCode(btn) {
  const card = btn.closest('.card');
  const cells = card ? card.querySelectorAll('.code-table tr td:nth-child(2)') : [];
  if (!cells.length) return;
  const lines = [];
  cells.forEach((td) => { lines.push(td.textContent); });
  _copyString(lines.join('\n'), () => {
    const orig = btn.textContent;
    btn.textContent = 'Copied';
    setTimeout(() => { btn.textContent = orig; }, 1500);
  });
}
function copyCloneUrl(btn) {
  const input = btn.parentElement.querySelector('input');
  if (!input) return;
  const text = input.value;
  const done = () => {
    const orig = btn.textContent;
    btn.textContent = 'Copied';
    btn.classList.add('copied');
    setTimeout(() => {
      btn.textContent = orig;
      btn.classList.remove('copied');
    }, 1500);
  };
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(done).catch(() => {
      input.select();
      document.execCommand('copy');
      done();
    });
  } else {
    input.select();
    document.execCommand('copy');
    done();
  }
}

function toggleExplain(btn) {
  const drawer = document.getElementById('explain-drawer');
  if (!drawer) return;
  const isOpen = drawer.classList.toggle('open');
  btn.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
  btn.textContent = isOpen ? 'Hide Explain' : 'Explain';
}

function toggleSidebar() {
  document.body.classList.toggle('sidebar-open');
}

function closeSidebar() {
  document.body.classList.remove('sidebar-open');
}

function toggleAvatarMenu(btn) {
  const menu = btn.closest('.avatar-menu');
  if (!menu) return;
  const isOpen = menu.classList.toggle('open');
  btn.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
}

function closeAvatarMenus() {
  document.querySelectorAll('.avatar-menu.open').forEach(function(m) {
    m.classList.remove('open');
    const btn = m.querySelector('.avatar-trigger');
    if (btn) btn.setAttribute('aria-expanded', 'false');
  });
  document.querySelectorAll('details.download-menu[open]').forEach(function(d) {
    d.removeAttribute('open');
  });
}

document.addEventListener('click', function(e) {
  if (!e.target.closest('.avatar-menu')) {
    document.querySelectorAll('.avatar-menu.open').forEach(function(m) {
      m.classList.remove('open');
      const btn = m.querySelector('.avatar-trigger');
      if (btn) btn.setAttribute('aria-expanded', 'false');
    });
  }
  if (!e.target.closest('details.download-menu')) {
    document.querySelectorAll('details.download-menu[open]').forEach(function(d) {
      d.removeAttribute('open');
    });
  }
});

document.addEventListener('keydown', function(e) {
  if (e.key === 'Escape') {
    closeSidebar();
    closeAvatarMenus();
  }
});
"""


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
          <a class="{_nav_cls('monthly')}" href="/monthly">{ICON_AWARD}<span>Repo of the Month</span></a>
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
  <style>{CSS}</style>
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
        <span>Git Smart HTTP · <a href="/orgs" style="color:var(--text-secondary);">Organizations</a> · <a href="/monthly" style="color:var(--text-secondary);">Repo of the Month</a> · <a href="/settings" style="color:var(--text-secondary);">Settings</a></span>
      </footer>
    </div>
  </div>
  <script>{JS}</script>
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
            cards.append(
                f"""
                <div class="top-repo-card">
                  <div>
                    <a href="{href}" style="font-weight:600;font-size:13.5px;display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">{esc(r['owner'])} / {esc(r['name'])}</a>
                    <div class="org-desc-clamp" style="margin-top:4px;">{esc(r.get('description') or 'No description provided.')}</div>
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
            <h1 class="about-title" id="about-hero-title" data-tw-text="Fast Git hosting you actually own" data-tw-dot=".">Fast Git hosting you actually own<span class="dot">.</span></h1>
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
              <a class="about-text-link" href="/monthly">Repo of the Month &rarr;</a>
            </div>
          </section>

          <section class="about-section" aria-label="Product preview">
            <div class="about-app-frame">
              <div class="about-app-top">
                <a href="/AchillesOrg/AUPL" style="font-weight:600;color:var(--text);">AchillesOrg / AUPL</a>
                <span style="font-family:var(--font-mono);font-size:12px;color:var(--text-muted);">git clone https://hub.mandrusia.tech/AchillesOrg/AUPL.git</span>
              </div>
              <div class="about-app-body">
                <div class="about-app-tree">
                  <div class="about-app-row"><span>compiler/auplc.aupl</span><span>AUPL</span></div>
                  <div class="about-app-row"><span>bootstrap/stage0-arm64.bits</span><span>AUPL</span></div>
                  <div class="about-app-row"><span>tests/suite.aupl</span><span>AUPL</span></div>
                  <div class="about-app-row"><span>bootstrap/seed.sh</span><span>Shell</span></div>
                </div>
                <div class="about-app-side">
                  <div style="font-size:11.5px;font-weight:600;text-transform:uppercase;letter-spacing:0.06em;color:var(--text-muted);">Languages</div>
                  <div class="about-app-bar">
                    <span style="width:99.5%;background:#FF5A1F;"></span>
                    <span style="width:0.5%;background:#89E051;"></span>
                  </div>
                  <div style="display:flex;justify-content:space-between;font-size:12.5px;margin-bottom:6px;">
                    <span><span class="lang-dot" style="background:#FF5A1F;display:inline-block;margin-right:6px;"></span>AUPL</span>
                    <span class="num" style="color:var(--text-secondary);">99.8%</span>
                  </div>
                  <div style="display:flex;justify-content:space-between;font-size:12.5px;">
                    <span><span class="lang-dot" style="background:#89E051;display:inline-block;margin-right:6px;"></span>Shell</span>
                    <span class="num" style="color:var(--text-secondary);">0.2%</span>
                  </div>
                </div>
              </div>
            </div>
          </section>

          <section class="about-section" aria-label="Capabilities">
            <div class="about-spec-list">
              <div class="about-spec-row">
                <div class="about-spec-label">Language detection</div>
                <p class="about-spec-body">Respects <code>.gitattributes</code> <code>linguist-language</code> rules and counts custom and mainstream languages by actual file bytes.</p>
              </div>
              <div class="about-spec-row">
                <div class="about-spec-label">Two-way GitHub sync</div>
                <p class="about-spec-body">Sign in with GitHub to mirror your repositories and organizations. Local pushes sync back upstream and GitHub commits pull in automatically.</p>
              </div>
              <div class="about-spec-row">
                <div class="about-spec-label">Editor &amp; terminal</div>
                <p class="about-spec-body">Commit directly from the split-pane Markdown editor, inspect source files with offline Explain, or work from your shell with <code>git</code> and <code>ah</code>.</p>
              </div>
            </div>
          </section>

          <section class="about-section">
            {monthly_strip}
            {top3_html}
          </section>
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
                            <div class="org-desc-clamp" style="margin-top:6px;">{esc(r.get('description') or 'No description provided.')}</div>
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
            <a class="btn btn-sm btn-primary" href="{base}/new-file/{quote(ref, safe='')}?md=1">{ICON_PLUS} Create README.md</a>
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

        main_col = f"""
        <div class="tree-toolbar">
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
            <select class="branch-select" onchange="if(this.value) window.location=this.value;" aria-label="Branch selector">
              {branch_opts}
            </select>
            <span class="num" style="font-size:12px;color:var(--text-muted);">{b_lbl} · {t_lbl}</span>
            {path_crumb}
          </div>
          <div style="display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
            <a class="btn btn-sm" href="{base}/new-file/{ref_q}?md=1">{ICON_PLUS} .md Builder</a>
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

    sidebar = f"""
    <aside>
      <div class="sidebar-section">
        <h3 class="sidebar-title">About</h3>
        <p style="margin:0;color:var(--text-secondary);font-size:13px;">{esc(repo['description'] or 'No description provided.')}</p>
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

    explain_btn = ""
    explain_drawer = ""
    if explain_data:
        explain_btn = '<button type="button" class="btn btn-sm" aria-expanded="false" onclick="toggleExplain(this)">Explain</button>'
        items_html = "".join(
            f'<div class="explain-item">'
            f'<span class="explain-ln">L{item["line"]}</span>'
            f'<span class="explain-kind">{esc(item["kind"])}</span>'
            f'<span class="explain-note">{esc(item["explanation"])}</span>'
            f"</div>"
            for item in explain_data.get("lines", [])
        )
        explain_drawer = f"""
        <div id="explain-drawer" class="explain-drawer">
          <div class="explain-inner">
            <div style="display:flex;align-items:center;gap:8px;margin-bottom:8px;">
              <span class="pill">Offline Explain</span>
              <span style="font-size:12px;color:var(--text-muted);">Deterministic syntax &amp; line explainer</span>
            </div>
            <p class="explain-summary">{esc(explain_data['summary'])}</p>
            <div class="explain-list">{items_html}</div>
          </div>
        </div>
        """

    raw_url = f"{base}/raw/{quote(ref, safe='')}/{quote(filepath, safe='/')}"
    edit_url = f"{base}/edit/{quote(ref, safe='')}/{quote(filepath, safe='/')}"
    edit_btn = "" if is_binary else f'<a class="btn btn-sm" href="{edit_url}">{ICON_EDIT} Edit</a>'
    copy_blob_btn = "" if is_binary else '<button type="button" class="btn btn-sm" onclick="copyBlobCode(this)">Copy</button>'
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
        <div style="display:flex;gap:6px;align-items:center;">
          {explain_btn}
          {copy_blob_btn}
          {edit_btn}
          <a class="btn btn-sm" href="{raw_url}">Raw</a>
        </div>
      </div>
      {explain_drawer}
      {content_block}
    </div>
    """
    return render_page(f"{filepath} · {owner}/{name}", body, user=user, sub_header=sub_header, prefs=prefs)


def render_diff_html(diff_text: str) -> str:
    if not diff_text.strip():
        return '<div class="empty-state">No diff changes.</div>'
    lines_html = []
    for line in diff_text.splitlines():
        cls = "diff-line"
        if line.startswith("+++") or line.startswith("---"):
            cls += " diff-hunk"
        elif line.startswith("+"):
            cls += " diff-add"
        elif line.startswith("-"):
            cls += " diff-del"
        elif line.startswith("@@"):
            cls += " diff-hunk"
        lines_html.append(f'<div class="{cls}">{esc(line)}</div>')
    return f'<div class="diff-block">{"".join(lines_html)}</div>'


def render_commits_list(
    repo: dict[str, Any],
    ref: str,
    commits: list[dict[str, Any]],
    issue_count: int,
    pr_count: int,
    user: dict[str, Any] | None,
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
    body = f"""
    <div class="page-toolbar">
      <div class="page-title-row">
        <h1>Commits</h1>
        <span class="pill" style="font-family:var(--font-mono);">{esc(ref)}</span>
        <span class="count-badge">{len(commits)}</span>
      </div>
    </div>
    <div class="card">{''.join(rows) if rows else '<div class="empty-state">No commits yet.</div>'}</div>
    """
    return render_page(f"Commits · {repo['owner']}/{repo['name']}", body, user=user, sub_header=sub_header)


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
) -> str:
    base = f"/{quote(repo['owner'])}/{quote(repo['name'])}"
    sub_header = render_repo_header(repo, "issues", ref, issue_count=issue_count, pr_count=pr_count)
    rows = []
    for iss in issues:
        pill = "pill-open" if iss["state"] == "open" else "pill-closed"
        labels = "".join(
            f' <span class="pill">{esc(lbl.strip())}</span>'
            for lbl in (iss.get("labels") or "").split(",")
            if lbl.strip()
        )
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

    new_form = ""
    if user:
        new_form = f"""
        <div class="card" style="padding:18px 20px;margin-top:16px;">
          <h3 style="margin:0 0 12px;font-size:14px;">New Issue</h3>
          <form method="post" action="{base}/issues">
            <div class="field"><label>Title</label><input type="text" name="title" required placeholder="Short summary"></div>
            <div class="field"><label>Labels (comma separated)</label><input type="text" name="labels" placeholder="bug, enhancement"></div>
            <div class="field"><label>Description (Markdown)</label><textarea name="body" placeholder="Details..."></textarea></div>
            <button class="btn btn-primary" type="submit">Open issue</button>
          </form>
        </div>
        """

    body = f"""
    <div class="tree-toolbar">
      <div style="display:flex;gap:6px;">
        <a class="btn btn-sm {'btn-primary' if state_filter == 'open' else ''}" href="{base}/issues?state=open">Open</a>
        <a class="btn btn-sm {'btn-primary' if state_filter == 'closed' else ''}" href="{base}/issues?state=closed">Closed</a>
        <a class="btn btn-sm {'btn-primary' if state_filter == 'all' else ''}" href="{base}/issues?state=all">All</a>
      </div>
    </div>
    <div class="card">{''.join(rows) if rows else '<div class="empty-state">No issues match this filter.</div>'}</div>
    {new_form}
    """
    return render_page(f"Issues · {repo['owner']}/{repo['name']}", body, user=user, sub_header=sub_header)


def render_issue_detail(
    repo: dict[str, Any],
    issue: dict[str, Any],
    comments: list[dict[str, Any]],
    ref: str,
    issue_count: int,
    pr_count: int,
    user: dict[str, Any] | None,
) -> str:
    base = f"/{quote(repo['owner'])}/{quote(repo['name'])}"
    sub_header = render_repo_header(repo, "issues", ref, issue_count=issue_count, pr_count=pr_count)
    pill = "pill-open" if issue["state"] == "open" else "pill-closed"
    toggle_state = "closed" if issue["state"] == "open" else "open"
    toggle_label = "Close issue" if issue["state"] == "open" else "Reopen issue"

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
      </div>
    </div>
    <div class="card">
      <div class="blob-header">
        <span class="blob-meta"><strong>{esc(issue['author'])}</strong> opened on <span class="num">{esc(issue['created_at'][:10])}</span></span>
      </div>
      <div class="markdown-body">{render_markdown(issue['body'] or '_No description provided._')}</div>
    </div>
    {comment_cards}
    {reply_box}
    """
    return render_page(f"Issue #{issue['number']} · {repo['owner']}/{repo['name']}", body, user=user, sub_header=sub_header)


def render_prs_list(
    repo: dict[str, Any],
    prs: list[dict[str, Any]],
    branches: list[str],
    ref: str,
    issue_count: int,
    pr_count: int,
    user: dict[str, Any] | None,
) -> str:
    base = f"/{quote(repo['owner'])}/{quote(repo['name'])}"
    sub_header = render_repo_header(repo, "pulls", ref, issue_count=issue_count, pr_count=pr_count)
    rows = []
    for pr in prs:
        pill = "pill-merged" if pr["state"] == "merged" else ("pill-open" if pr["state"] == "open" else "pill-closed")
        rows.append(
            f"""
            <div class="list-row">
              <div>
                <a class="list-title" href="{base}/pulls/{pr['number']}"><span class="num" style="color:var(--text-muted);margin-right:5px;">#{pr['number']}</span>{esc(pr['title'])}</a>
                <div class="list-sub"><code>{esc(pr['head_branch'])}</code> &rarr; <code>{esc(pr['base_branch'])}</code> · by {esc(pr['author'])}</div>
              </div>
              <span class="pill {pill}">{esc(pr['state'])}</span>
            </div>
            """
        )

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
            <div class="field"><label>Description</label><textarea name="body" placeholder="Describe your changes..."></textarea></div>
            <button class="btn btn-primary" type="submit">Create Pull Request</button>
          </form>
        </div>
        """

    body = f"""
    <div class="card">{''.join(rows) if rows else '<div class="empty-state">No pull requests yet.</div>'}</div>
    {new_pr}
    """
    return render_page(f"Pull Requests · {repo['owner']}/{repo['name']}", body, user=user, sub_header=sub_header)


def render_pr_detail(
    repo: dict[str, Any],
    pr: dict[str, Any],
    comparison: dict[str, Any],
    ref: str,
    issue_count: int,
    pr_count: int,
    user: dict[str, Any] | None,
    flash: str = "",
) -> str:
    base = f"/{quote(repo['owner'])}/{quote(repo['name'])}"
    sub_header = render_repo_header(repo, "pulls", ref, issue_count=issue_count, pr_count=pr_count)
    pill = "pill-merged" if pr["state"] == "merged" else ("pill-open" if pr["state"] == "open" else "pill-closed")

    actions = ""
    if user and pr["state"] == "open":
        actions = f"""
        <form method="post" action="{base}/pulls/{pr['number']}/merge" style="display:inline;">
          <button class="btn btn-primary" type="submit">Merge Pull Request</button>
        </form>
        """

    flash_html = f'<div class="alert alert-ok">{esc(flash)}</div>' if flash else ""
    body = f"""
    {flash_html}
    <div class="page-toolbar">
      <div>
        <div class="page-title-row">
          <h1>{esc(pr['title'])} <span class="num" style="color:var(--text-muted);font-weight:400;">#{pr['number']}</span></h1>
          <span class="pill {pill}">{esc(pr['state'])}</span>
        </div>
        <div style="font-size:12.5px;color:var(--text-secondary);margin-top:4px;">
          <code>{esc(pr['head_branch'])}</code> &rarr; <code>{esc(pr['base_branch'])}</code> · by {esc(pr['author'])}
        </div>
      </div>
      <div>{actions}</div>
    </div>
    <div class="card" style="margin-bottom:14px;">
      <div class="markdown-body">{render_markdown(pr['body'] or '_No description provided._')}</div>
    </div>
    <h3 class="num" style="margin:0 0 8px;font-size:13.5px;color:var(--text-secondary);">Diff ({len(comparison.get('commits', []))} commit(s))</h3>
    <div class="card">{render_diff_html(comparison.get('diff', ''))}</div>
    """
    return render_page(f"PR #{pr['number']} · {repo['owner']}/{repo['name']}", body, user=user, sub_header=sub_header)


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
      <h2 style="margin:0 0 4px;font-size:16px;">Create a new repository</h2>
      <p style="margin:0 0 16px;color:var(--text-secondary);font-size:13px;">Initialize a bare Git repository hosted on AchillesHub.</p>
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
