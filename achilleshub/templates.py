"""Minimalist, high-density Operate-mode dark HTML templates for AchillesHub (zero external deps)."""

from __future__ import annotations

import html
from typing import Any
from urllib.parse import quote

from .languages import ACHILLES_LANGUAGES, LanguageSpec
from .markdown_render import render_markdown

# Crisp 16px 1.5px-stroke inline SVG icons (zero emoji)
ICON_BRAND = (
    '<svg width="18" height="18" viewBox="0 0 18 18" fill="none" aria-hidden="true">'
    '<path d="M9 2L15.5 15H12.7L9 7.6L5.3 15H2.5L9 2Z" fill="currentColor"/>'
    '<rect x="6.5" y="11.5" width="5" height="1.75" fill="currentColor"/>'
    "</svg>"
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

CSS = """
:root {
  --bg: #09090b;
  --surface: #111113;
  --elevated: #18181b;
  --border: #27272a;
  --border-strong: #3f3f46;
  --text: #fafafa;
  --text-secondary: #a1a1aa;
  --text-muted: #71717a;
  --btn-primary-bg: #fafafa;
  --btn-primary-text: #09090b;
  --btn-primary-hover: #e4e4e7;
  --danger: #ef4444;
  --danger-soft: rgba(239, 68, 68, 0.12);
  --green: #22c55e;
  --green-soft: rgba(34, 197, 94, 0.12);
  --amber: #eab308;
  --amber-soft: rgba(234, 179, 8, 0.12);
  --purple: #a855f7;
  --purple-soft: rgba(168, 85, 247, 0.12);
  --radius: 6px;
  --radius-sm: 4px;
  --ease: cubic-bezier(0.2, 0, 0, 1);
  --font-sans: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  --font-mono: ui-monospace, "SF Mono", "JetBrains Mono", Menlo, Monaco, Consolas, monospace;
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
.markdown-body .md-code-lang {
  position: absolute;
  top: 7px;
  right: 10px;
  font-size: 11px;
  font-family: var(--font-mono);
  color: var(--text-muted);
}
.markdown-body pre {
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 12px 14px;
  overflow-x: auto;
  margin: 0;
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
  margin: 0 auto;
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
"""

JS = """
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
) -> str:
    if user:
        user_nav = f"""
        <a class="nav-link" href="/new">New</a>
        <a class="nav-link" href="/import">Import</a>
        <a class="nav-link" href="/settings">Settings</a>
        <a class="nav-link" href="/{esc(user['username'])}">{esc(user['username'])}</a>
        <form method="post" action="/logout" style="margin:0;display:inline;">
          <button class="btn btn-sm btn-ghost" type="submit">Sign out</button>
        </form>
        """
    else:
        user_nav = """
        <a class="nav-link" href="/import">Import</a>
        <a class="nav-link" href="/settings">Settings</a>
        <a class="nav-link" href="/login">Sign in</a>
        <a class="btn btn-sm btn-primary" href="/register" style="margin-left:4px;">Sign up</a>
        """

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{esc(title)} · AchillesHub</title>
  <style>{CSS}</style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner">
      <div class="topbar-left">
        <a class="brand" href="/">
          <span class="brand-icon">{ICON_BRAND}</span>
          <span>AchillesHub</span>
        </a>
        <form class="nav-search" method="get" action="/">
          <input type="text" name="q" value="{esc(query)}" placeholder="Search repositories..." aria-label="Search repositories">
        </form>
      </div>
      <nav class="nav-links">
        <a class="nav-link" href="/AchillesOrg">AchillesOrg</a>
        {user_nav}
      </nav>
    </div>
  </header>
  {sub_header}
  <main class="container">
    {body_html}
  </main>
  <footer class="footer">
    <span>AchillesHub</span>
    <span>Git Smart HTTP · <a href="/settings" style="color:var(--text-secondary);">Settings</a></span>
  </footer>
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


def render_dpl_sidebar(dpl: dict[str, Any] | None) -> str:
    if not dpl:
        return ""
    ver = f' <span class="pill">v{esc(dpl["version"])}</span>' if dpl.get("version") else ""
    parts = [
        '<div class="sidebar-section">',
        '<h3 class="sidebar-title">License</h3>',
        f'<div style="font-weight:550;font-size:13px;margin-bottom:2px;">{esc(dpl["title"])}{ver}</div>',
        f'<div style="font-size:11.5px;color:var(--text-muted);font-family:var(--font-mono);margin-bottom:8px;">{esc(dpl["filename"])}</div>',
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
) -> str:
    owner = repo["owner"]
    name = repo["name"]
    if repo["is_private"]:
        vis = f'<span class="pill">{ICON_LOCK} Private</span>'
    else:
        vis = '<span class="pill">Public</span>'
    base = f"/{quote(owner)}/{quote(name)}"
    return f"""
    <div class="repo-header">
      <div class="repo-header-inner">
        <div class="repo-breadcrumb">
          <a href="/{quote(owner)}">{esc(owner)}</a>
          <span class="sep">/</span>
          <a class="repo-name" href="{base}">{esc(name)}</a>
          {vis}
        </div>
        <div class="repo-tabs">
          <a class="repo-tab {'active' if active_tab == 'code' else ''}" href="{base}">{ICON_CODE}<span>Code</span></a>
          <a class="repo-tab {'active' if active_tab == 'commits' else ''}" href="{base}/commits/{quote(ref, safe='')}">{ICON_COMMIT}<span>Commits</span></a>
          <a class="repo-tab {'active' if active_tab == 'issues' else ''}" href="{base}/issues">{ICON_ISSUE}<span>Issues</span><span class="tab-count">{issue_count}</span></a>
          <a class="repo-tab {'active' if active_tab == 'pulls' else ''}" href="{base}/pulls">{ICON_PR}<span>Pull Requests</span><span class="tab-count">{pr_count}</span></a>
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
) -> str:
    if repos:
        rows = "".join(_render_repo_row(r, show_owner=True, highlight_achilles=highlight_achilles) for r in repos)
        repos_html = f'<div class="repo-list">{rows}</div>'
    else:
        repos_html = """
        <div class="card empty-state">
          <p style="font-size:14px;color:var(--text);margin:0 0 6px;">No repositories found.</p>
          <p style="margin:0 0 16px;font-size:13px;">Create a new repository or import an existing Git URL.</p>
          <div style="display:flex;gap:8px;justify-content:center;">
            <a class="btn btn-sm btn-primary" href="/new">New repository</a>
            <a class="btn btn-sm" href="/import">Import</a>
          </div>
        </div>
        """

    org_rows = "".join(
        f'<div style="padding:7px 0;border-bottom:1px solid var(--border);">'
        f'<a href="/{quote(o["name"])}" style="font-weight:550;font-size:13px;">{esc(o["name"])}</a>'
        f'<div style="font-size:12px;color:var(--text-secondary);margin-top:2px;">{esc(o["description"][:90])}</div>'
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

    body = f"""
    <div class="page-toolbar">
      <div class="page-title-row">
        <h1>Explore</h1>
        <span class="count-badge">{len(repos)}</span>
      </div>
      <div style="display:flex;gap:8px;">
        <a class="btn btn-sm" href="/import">Import</a>
        <a class="btn btn-sm btn-primary" href="/new">New</a>
      </div>
    </div>

    <div class="grid-main">
      <div>
        {repos_html}
      </div>
      <aside>
        <div class="sidebar-section">
          <h3 class="sidebar-title">Organizations</h3>
          {org_rows or '<p style="color:var(--text-muted);font-size:12.5px;margin:0;">None</p>'}
        </div>
        {ach_sidebar}
      </aside>
    </div>
    """
    return render_page("Explore", body, user=user, query=query)


def render_owner_profile(
    owner_name: str,
    description: str,
    is_org: bool,
    repos: list[dict[str, Any]],
    user: dict[str, Any] | None,
    highlight_achilles: bool = False,
) -> str:
    badge = '<span class="pill">Organization</span>' if is_org else '<span class="pill">User</span>'
    if repos:
        rows = "".join(_render_repo_row(r, show_owner=False, highlight_achilles=highlight_achilles) for r in repos)
        list_html = f'<div class="repo-list">{rows}</div>'
    else:
        list_html = '<div class="card empty-state">No visible repositories under this account yet.</div>'

    desc_html = f'<p style="margin:0 0 16px;color:var(--text-secondary);font-size:13px;">{esc(description)}</p>' if description else ""
    body = f"""
    <div class="page-toolbar">
      <div class="page-title-row">
        <h1>{esc(owner_name)}</h1>
        {badge}
        <span class="count-badge">{len(repos)}</span>
      </div>
      <div style="display:flex;gap:8px;">
        <a class="btn btn-sm" href="/import">Import</a>
        <a class="btn btn-sm btn-primary" href="/new">New</a>
      </div>
    </div>
    {desc_html}
    {list_html}
    """
    return render_page(owner_name, body, user=user)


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
) -> str:
    owner = repo["owner"]
    name = repo["name"]
    base = f"/{quote(owner)}/{quote(name)}"
    sub_header = render_repo_header(repo, "code", ref, issue_count=issue_count, pr_count=pr_count)

    branch_opts = "".join(
        f'<option value="{base}/tree/{quote(b, safe="")}" {"selected" if b == ref else ""}>{esc(b)}</option>'
        for b in (branches or [ref])
    )

    if is_empty:
        main_col = f"""
        <div class="card" style="padding:20px 22px;">
          <h2 style="margin:0 0 6px;font-size:15px;">Quick setup — empty repository</h2>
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
            rendered = render_markdown(r_text) if r_name.lower().endswith((".md", ".markdown")) else f"<pre>{esc(r_text)}</pre>"
            readme_card = f"""
            <div class="card" style="margin-top:16px;">
              <div class="blob-header"><span class="blob-meta">{esc(r_name)}</span></div>
              <div class="markdown-body">{rendered}</div>
            </div>
            """

        path_crumb = f'<span style="color:var(--text-secondary);font-family:var(--font-mono);font-size:12px;">/{esc(subpath)}</span>' if subpath else ""

        main_col = f"""
        <div class="tree-toolbar">
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
            <select class="branch-select" onchange="if(this.value) window.location=this.value;" aria-label="Branch selector">
              {branch_opts}
            </select>
            <span class="num" style="font-size:12px;color:var(--text-muted);">{len(branches)} branches · {len(tags)} tags</span>
            {path_crumb}
          </div>
          <div class="clone-box">
            <input type="text" readonly value="{esc(clone_url)}" aria-label="Git clone URL">
            <button type="button" onclick="copyCloneUrl(this)">Copy</button>
          </div>
        </div>
        <div class="card">
          {commit_strip}
          <table class="tree-table"><tbody>{"".join(rows)}</tbody></table>
        </div>
        {readme_card}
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
      {render_dpl_sidebar(dpl)}
    </aside>
    """

    body = f'<div class="grid-main"><div>{main_col}</div>{sidebar}</div>'
    return render_page(f"{owner}/{name}", body, user=user, sub_header=sub_header)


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
) -> str:
    owner = repo["owner"]
    name = repo["name"]
    base = f"/{quote(owner)}/{quote(name)}"
    sub_header = render_repo_header(repo, "code", ref, issue_count=issue_count, pr_count=pr_count)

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
          <a class="btn btn-sm" href="{raw_url}">Raw</a>
        </div>
      </div>
      {explain_drawer}
      {content_block}
    </div>
    """
    return render_page(f"{filepath} · {owner}/{name}", body, user=user, sub_header=sub_header)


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


def render_settings_page(
    user: dict[str, Any] | None,
    highlight_achilles: bool = False,
    saved: bool = False,
) -> str:
    saved_html = '<div class="alert alert-ok">Settings saved.</div>' if saved else ""
    tokens_link = (
        '<a class="btn btn-sm" href="/settings/tokens">Access Tokens</a>'
        if user
        else ""
    )
    checked = "checked" if highlight_achilles else ""
    body = f"""
    <div style="max-width:640px;margin:0 auto;">
      <div class="page-toolbar">
        <div class="page-title-row">
          {ICON_SETTINGS}
          <h1>Settings</h1>
        </div>
        <div>{tokens_link}</div>
      </div>
      {saved_html}
      <form method="post" action="/settings">
        <div class="card">
          <div class="setting-row">
            <div>
              <label class="setting-label" for="highlight_achilles">Highlight Achilles languages</label>
              <p class="setting-desc">Show subtle badges on AchillesOrg languages (AUPL, Kestral, SayLang, ACH-Cpp, etc.) across repositories and language bars.</p>
            </div>
            <label class="toggle">
              <input id="highlight_achilles" type="checkbox" name="highlight_achilles" value="1" {checked}>
              <span class="toggle-track"></span>
            </label>
          </div>
          <div style="padding:12px 16px;border-top:1px solid var(--border);background:var(--bg);display:flex;justify-content:flex-end;">
            <button class="btn btn-sm btn-primary" type="submit">Save preferences</button>
          </div>
        </div>
      </form>
    </div>
    """
    return render_page("Settings", body, user=user)


def render_new_repo_page(orgs: list[dict[str, Any]], user: dict[str, Any], error: str = "") -> str:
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
          <label style="display:flex;align-items:center;gap:8px;cursor:pointer;font-weight:450;color:var(--text-secondary);">
            <input type="checkbox" name="is_private" value="1"> Private repository (requires auth to clone &amp; push)
          </label>
        </div>
        <button class="btn btn-primary" type="submit">Create repository</button>
      </form>
    </div>
    """
    return render_page("New repository", body, user=user)


def render_import_page(orgs: list[dict[str, Any]], user: dict[str, Any] | None, error: str = "") -> str:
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
    return render_page("Import repository", body, user=user)


def render_login_page(error: str = "") -> str:
    err_html = f'<div class="alert alert-error">{esc(error)}</div>' if error else ""
    body = f"""
    <div class="card form-card" style="max-width:400px;">
      <h2 style="margin:0 0 14px;font-size:16px;">Sign in to AchillesHub</h2>
      {err_html}
      <form method="post" action="/login">
        <div class="field"><label>Username</label><input type="text" name="username" required autofocus></div>
        <div class="field"><label>Password</label><input type="password" name="password" required></div>
        <button class="btn btn-primary" style="width:100%;" type="submit">Sign in</button>
      </form>
      <p style="margin:14px 0 0;font-size:12.5px;color:var(--text-secondary);text-align:center;">
        No account? <a href="/register">Create one</a>
      </p>
    </div>
    """
    return render_page("Sign in", body)


def render_register_page(error: str = "") -> str:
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
    </div>
    """
    return render_page("Register", body)


def render_tokens_page(
    user: dict[str, Any],
    tokens: list[dict[str, Any]],
    newly_created: str = "",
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
    <div style="max-width:640px;margin:0 auto;">
      <div class="page-toolbar">
        <div class="page-title-row">
          <h1>Personal Access Tokens</h1>
        </div>
        <a class="btn btn-sm" href="/settings">Settings</a>
      </div>
      <p style="margin:0 0 14px;color:var(--text-secondary);font-size:13px;">Use tokens for <code>git push</code>, the <code>ah</code> CLI, and REST API authentication.</p>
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
    return render_page("Personal Access Tokens", body, user=user)
