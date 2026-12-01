"""Minimalist, smooth, animated dark-first GitHub-style HTML templates (zero external deps)."""

from __future__ import annotations

import html
from typing import Any
from urllib.parse import quote

from .languages import ACHILLES_LANGUAGES, LANG_BY_NAME, LanguageSpec
from .markdown_render import render_markdown

CSS = """
:root {
  --bg: #0a0d12;
  --surface: #11161f;
  --surface-2: #161c27;
  --surface-hover: #1b2230;
  --border: rgba(255, 255, 255, 0.08);
  --border-strong: rgba(255, 255, 255, 0.14);
  --text: #e6edf3;
  --text-muted: #8b949e;
  --text-subtle: #6e7681;
  --accent: #ff6b35;
  --accent-soft: rgba(255, 107, 53, 0.14);
  --link: #58a6ff;
  --green: #3fb950;
  --green-soft: rgba(63, 185, 80, 0.14);
  --purple: #a78bfa;
  --purple-soft: rgba(167, 139, 250, 0.14);
  --red: #f85149;
  --red-soft: rgba(248, 81, 73, 0.14);
  --amber: #facc15;
  --amber-soft: rgba(250, 204, 21, 0.14);
  --radius: 10px;
  --radius-sm: 6px;
  --ease: cubic-bezier(0.22, 1, 0.36, 1);
  --font-sans: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  --font-mono: ui-monospace, "SF Mono", "JetBrains Mono", Menlo, Monaco, Consolas, monospace;
}

* { box-sizing: border-box; }

html, body {
  margin: 0;
  padding: 0;
  background: var(--bg);
  color: var(--text);
  font-family: var(--font-sans);
  font-size: 14px;
  line-height: 1.55;
  -webkit-font-smoothing: antialiased;
  min-height: 100vh;
}

a {
  color: var(--link);
  text-decoration: none;
  transition: color 0.18s var(--ease);
}
a:hover { color: #8ac2ff; text-decoration: underline; }

/* Animations */
@keyframes fadeSlideUp {
  from { opacity: 0; transform: translateY(8px); }
  to { opacity: 1; transform: translateY(0); }
}

@keyframes growBar {
  from { transform: scaleX(0); opacity: 0.6; }
  to { transform: scaleX(1); opacity: 1; }
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after {
    animation-duration: 0.01ms !important;
    animation-iteration-count: 1 !important;
    transition-duration: 0.01ms !important;
  }
}

/* Header */
.topbar {
  position: sticky;
  top: 0;
  z-index: 40;
  background: rgba(10, 13, 18, 0.82);
  backdrop-filter: blur(14px);
  -webkit-backdrop-filter: blur(14px);
  border-bottom: 1px solid var(--border);
}

.topbar-inner {
  max-width: 1180px;
  margin: 0 auto;
  padding: 0 24px;
  height: 58px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.brand {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  color: var(--text);
  font-weight: 600;
  font-size: 15px;
  letter-spacing: -0.01em;
}
.brand:hover { text-decoration: none; color: #fff; }

.brand-mark {
  width: 26px;
  height: 26px;
  border-radius: 7px;
  background: linear-gradient(135deg, #ff6b35 0%, #f43f5e 100%);
  display: grid;
  place-items: center;
  color: #fff;
  font-weight: 800;
  font-size: 13px;
  box-shadow: 0 2px 12px rgba(255, 107, 53, 0.28);
  transition: transform 0.25s var(--ease);
}
.brand:hover .brand-mark { transform: scale(1.06) rotate(-2deg); }

.nav-links {
  display: flex;
  align-items: center;
  gap: 6px;
}

.nav-link {
  color: var(--text-muted);
  padding: 6px 11px;
  border-radius: var(--radius-sm);
  font-size: 13.5px;
  font-weight: 500;
  transition: background 0.18s var(--ease), color 0.18s var(--ease);
}
.nav-link:hover {
  background: var(--surface-2);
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
  border-radius: 7px;
  padding: 6px 11px;
  color: var(--text);
  font-size: 13px;
  outline: none;
  transition: width 0.25s var(--ease), border-color 0.2s var(--ease), background 0.2s var(--ease);
}
.nav-search input:focus {
  width: 280px;
  border-color: var(--border-strong);
  background: var(--surface-2);
}
.nav-search input::placeholder { color: var(--text-subtle); }

/* Layout */
.container {
  max-width: 1180px;
  margin: 0 auto;
  padding: 28px 24px 64px;
  animation: fadeSlideUp 0.35s var(--ease) both;
}

.hero {
  padding: 16px 0 28px;
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 20px;
  flex-wrap: wrap;
}
.hero h1 {
  margin: 0 0 6px;
  font-size: 26px;
  font-weight: 650;
  letter-spacing: -0.025em;
}
.hero p {
  margin: 0;
  color: var(--text-muted);
  max-width: 640px;
  font-size: 14.5px;
}

.grid-main {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 290px;
  gap: 28px;
  align-items: start;
}

@media (max-width: 900px) {
  .grid-main { grid-template-columns: 1fr; }
  .nav-search input { width: 150px; }
  .nav-search input:focus { width: 180px; }
}

/* Cards & Surfaces */
.card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  overflow: hidden;
  transition: border-color 0.2s var(--ease), transform 0.22s var(--ease), box-shadow 0.22s var(--ease);
}

.repo-card {
  display: block;
  padding: 18px 20px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  margin-bottom: 12px;
  color: var(--text);
  transition: border-color 0.2s var(--ease), transform 0.22s var(--ease), background 0.2s var(--ease);
  animation: fadeSlideUp 0.35s var(--ease) both;
}
.repo-card:hover {
  border-color: var(--border-strong);
  background: var(--surface-2);
  transform: translateY(-1px);
  text-decoration: none;
}

.repo-card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 6px;
}
.repo-card-title {
  font-size: 15.5px;
  font-weight: 600;
  color: var(--link);
  letter-spacing: -0.01em;
}
.repo-card-desc {
  margin: 0 0 12px;
  color: var(--text-muted);
  font-size: 13.5px;
}
.repo-card-meta {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
  font-size: 12.5px;
  color: var(--text-muted);
}

/* Badges & Pills */
.pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 2px 9px;
  border-radius: 999px;
  font-size: 11.5px;
  font-weight: 500;
  border: 1px solid var(--border);
  color: var(--text-muted);
  background: rgba(255, 255, 255, 0.03);
}
.pill-achilles {
  border-color: rgba(255, 107, 53, 0.35);
  color: #ffb195;
  background: var(--accent-soft);
}
.pill-open { border-color: rgba(63, 185, 80, 0.35); color: #7ee787; background: var(--green-soft); }
.pill-closed { border-color: rgba(248, 81, 73, 0.35); color: #ffa198; background: var(--red-soft); }
.pill-merged { border-color: rgba(167, 139, 250, 0.35); color: #d2c2ff; background: var(--purple-soft); }
.pill-permit { border-color: rgba(63, 185, 80, 0.32); color: #7ee787; background: var(--green-soft); }
.pill-require { border-color: rgba(250, 204, 21, 0.32); color: #fde047; background: var(--amber-soft); }
.pill-forbid { border-color: rgba(248, 81, 73, 0.32); color: #ffa198; background: var(--red-soft); }

.lang-dot {
  display: inline-block;
  width: 9px;
  height: 9px;
  border-radius: 50%;
  flex-shrink: 0;
}

/* Buttons */
.btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  padding: 7px 14px;
  border-radius: 7px;
  border: 1px solid var(--border-strong);
  background: var(--surface-2);
  color: var(--text);
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  font-family: inherit;
  transition: background 0.18s var(--ease), border-color 0.18s var(--ease), transform 0.15s var(--ease), color 0.18s var(--ease);
}
.btn:hover {
  background: var(--surface-hover);
  border-color: rgba(255, 255, 255, 0.22);
  text-decoration: none;
  color: #fff;
  transform: translateY(-1px);
}
.btn:active { transform: translateY(0); }
.btn-primary {
  background: var(--accent);
  border-color: transparent;
  color: #fff;
  font-weight: 600;
}
.btn-primary:hover {
  background: #ff7e4f;
  color: #fff;
}
.btn-sm { padding: 5px 10px; font-size: 12.5px; }
.btn-ghost { background: transparent; border-color: transparent; color: var(--text-muted); }
.btn-ghost:hover { background: var(--surface-2); border-color: var(--border); color: var(--text); }

/* Repo Header & Tabs */
.repo-header {
  border-bottom: 1px solid var(--border);
  background: rgba(17, 22, 31, 0.45);
}
.repo-header-inner {
  max-width: 1180px;
  margin: 0 auto;
  padding: 18px 24px 0;
}
.repo-breadcrumb {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 18px;
  margin-bottom: 14px;
  flex-wrap: wrap;
}
.repo-breadcrumb .sep { color: var(--text-subtle); }
.repo-breadcrumb .repo-name { font-weight: 650; color: var(--text); }

.repo-tabs {
  display: flex;
  align-items: center;
  gap: 4px;
  overflow-x: auto;
}
.repo-tab {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 9px 14px;
  color: var(--text-muted);
  font-size: 13.5px;
  font-weight: 500;
  border-bottom: 2px solid transparent;
  transition: color 0.18s var(--ease), border-color 0.2s var(--ease);
}
.repo-tab:hover { color: var(--text); text-decoration: none; }
.repo-tab.active {
  color: var(--text);
  border-bottom-color: var(--accent);
}
.tab-count {
  font-size: 11.5px;
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--surface-2);
  color: var(--text-muted);
}

/* Action bar above tree */
.tree-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 14px;
  flex-wrap: wrap;
}

.clone-box {
  display: flex;
  align-items: center;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 7px;
  overflow: hidden;
  max-width: 100%;
}
.clone-box input {
  background: transparent;
  border: none;
  color: var(--text-muted);
  font-family: var(--font-mono);
  font-size: 12px;
  padding: 7px 11px;
  width: 300px;
  max-width: 60vw;
  outline: none;
}
.clone-box button {
  background: var(--surface-2);
  border: none;
  border-left: 1px solid var(--border);
  color: var(--text);
  padding: 7px 12px;
  font-size: 12px;
  font-weight: 500;
  cursor: pointer;
  transition: background 0.18s var(--ease), color 0.18s var(--ease);
}
.clone-box button:hover { background: var(--surface-hover); }
.clone-box button.copied { color: #7ee787; background: var(--green-soft); }

/* File Tree */
.tree-table {
  width: 100%;
  border-collapse: collapse;
}
.tree-row {
  border-top: 1px solid var(--border);
  transition: background 0.15s var(--ease);
}
.tree-row:first-child { border-top: none; }
.tree-row:hover { background: var(--surface-hover); }
.tree-row td { padding: 9px 16px; font-size: 13.5px; }
.tree-icon { width: 28px; color: var(--text-muted); text-align: center; }
.tree-name a { color: var(--text); font-weight: 450; }
.tree-name a:hover { color: var(--link); }
.tree-size { text-align: right; color: var(--text-subtle); font-family: var(--font-mono); font-size: 12px; }

/* Language Bar */
.lang-bar {
  display: flex;
  height: 8px;
  border-radius: 999px;
  overflow: hidden;
  background: var(--surface-2);
  gap: 2px;
  margin: 10px 0 12px;
}
.lang-seg {
  height: 100%;
  transform-origin: left center;
  animation: growBar 0.6s var(--ease) both;
  transition: opacity 0.2s var(--ease);
}
.lang-seg:hover { opacity: 0.82; }

.lang-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 14px;
  font-size: 12.5px;
}
.lang-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--text);
}
.lang-pct { color: var(--text-muted); font-family: var(--font-mono); font-size: 11.5px; }

/* Sidebar */
.sidebar-section {
  padding: 18px 0;
  border-bottom: 1px solid var(--border);
}
.sidebar-section:first-child { padding-top: 0; }
.sidebar-section:last-child { border-bottom: none; }
.sidebar-title {
  font-size: 12.5px;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--text-muted);
  margin: 0 0 10px;
}

.dpl-group { margin-top: 8px; }
.dpl-label { font-size: 11.5px; color: var(--text-subtle); margin-bottom: 5px; display: block; }
.pill-row { display: flex; flex-wrap: wrap; gap: 6px; }

/* Code Viewer */
.blob-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 11px 16px;
  background: var(--surface-2);
  border-bottom: 1px solid var(--border);
  flex-wrap: wrap;
}
.blob-meta {
  display: flex;
  align-items: center;
  gap: 10px;
  font-family: var(--font-mono);
  font-size: 12.5px;
  color: var(--text-muted);
}

.code-scroll { overflow-x: auto; }
.code-table {
  width: 100%;
  border-collapse: collapse;
  font-family: var(--font-mono);
  font-size: 12.5px;
  line-height: 1.6;
}
.code-table tr:hover { background: rgba(255, 255, 255, 0.025); }
.line-num {
  width: 52px;
  padding: 0 14px;
  text-align: right;
  user-select: none;
  color: var(--text-subtle);
  border-right: 1px solid var(--border);
}
.line-num a { color: inherit; }
.line-num a:hover { color: var(--text); text-decoration: none; }
.line-code {
  padding: 0 16px;
  white-space: pre;
  color: #e6edf3;
}

/* Syntax Tokens */
.tok-kw { color: #ff7b72; font-weight: 500; }
.tok-str { color: #a5d6ff; }
.tok-num { color: #79c0ff; }
.tok-com { color: #6e7681; font-style: italic; }
.tok-fn { color: #d2a8ff; }
.tok-type { color: #ffa657; }

/* Explain Drawer */
.explain-drawer {
  max-height: 0;
  opacity: 0;
  overflow: hidden;
  transform: translateY(-4px);
  transition: max-height 0.35s var(--ease), opacity 0.28s var(--ease), transform 0.28s var(--ease);
  border-bottom: 0 solid var(--border);
  background: linear-gradient(180deg, rgba(255, 107, 53, 0.06) 0%, rgba(17, 22, 31, 0.96) 100%);
}
.explain-drawer.open {
  max-height: 520px;
  opacity: 1;
  transform: translateY(0);
  overflow-y: auto;
  border-bottom: 1px solid var(--border);
}
.explain-inner { padding: 16px 20px; }
.explain-summary {
  font-size: 13.5px;
  color: var(--text);
  margin: 0 0 12px;
}
.explain-list {
  display: grid;
  gap: 6px;
}
.explain-item {
  display: grid;
  grid-template-columns: 44px 72px 1fr;
  gap: 10px;
  align-items: baseline;
  font-size: 12.5px;
  padding: 5px 8px;
  border-radius: 6px;
  background: rgba(255, 255, 255, 0.025);
}
.explain-ln { font-family: var(--font-mono); color: var(--text-subtle); }
.explain-kind {
  font-family: var(--font-mono);
  font-size: 11px;
  color: #ffb195;
  text-transform: uppercase;
}
.explain-note { color: var(--text-muted); }

/* Markdown */
.markdown-body {
  padding: 24px 28px;
  font-size: 14.5px;
  line-height: 1.68;
}
.markdown-body h1, .markdown-body h2, .markdown-body h3 {
  margin-top: 22px;
  margin-bottom: 10px;
  font-weight: 600;
  letter-spacing: -0.015em;
}
.markdown-body h1 { font-size: 22px; border-bottom: 1px solid var(--border); padding-bottom: 8px; margin-top: 0; }
.markdown-body h2 { font-size: 18px; border-bottom: 1px solid var(--border); padding-bottom: 6px; }
.markdown-body h3 { font-size: 15.5px; }
.markdown-body code {
  font-family: var(--font-mono);
  font-size: 12.5px;
  background: var(--surface-2);
  padding: 2px 6px;
  border-radius: 5px;
}
.markdown-body .md-code-wrap {
  position: relative;
  margin: 14px 0;
}
.markdown-body .md-code-lang {
  position: absolute;
  top: 8px;
  right: 10px;
  font-size: 11px;
  font-family: var(--font-mono);
  color: var(--text-subtle);
}
.markdown-body pre {
  background: #0d1117;
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 14px 16px;
  overflow-x: auto;
  margin: 0;
}
.markdown-body pre code { background: none; padding: 0; }
.markdown-body blockquote {
  margin: 12px 0;
  padding: 4px 14px;
  border-left: 3px solid var(--accent);
  color: var(--text-muted);
}
.markdown-body .md-table {
  width: 100%;
  border-collapse: collapse;
  margin: 14px 0;
}
.markdown-body .md-table th, .markdown-body .md-table td {
  border: 1px solid var(--border);
  padding: 8px 12px;
  text-align: left;
}
.markdown-body .md-table th { background: var(--surface-2); }

/* Diff Viewer */
.diff-block {
  font-family: var(--font-mono);
  font-size: 12.5px;
  line-height: 1.55;
  overflow-x: auto;
  padding: 10px 0;
}
.diff-line { padding: 0 16px; white-space: pre; }
.diff-add { background: rgba(63, 185, 80, 0.13); color: #aff5b4; }
.diff-del { background: rgba(248, 81, 73, 0.13); color: #ffdcd7; }
.diff-hunk { background: rgba(88, 166, 255, 0.1); color: #79c0ff; padding-top: 4px; padding-bottom: 4px; }

/* Forms */
.form-card {
  max-width: 560px;
  margin: 0 auto;
  padding: 26px 28px;
}
.field { margin-bottom: 16px; }
.field label {
  display: block;
  font-size: 13px;
  font-weight: 500;
  margin-bottom: 6px;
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
  border: 1px solid var(--border-strong);
  border-radius: 7px;
  padding: 9px 12px;
  color: var(--text);
  font-family: inherit;
  font-size: 13.5px;
  outline: none;
  transition: border-color 0.18s var(--ease);
}
.field textarea { min-height: 110px; resize: vertical; font-family: var(--font-mono); font-size: 13px; }
.field input:focus, .field select:focus, .field textarea:focus { border-color: var(--accent); }

.alert {
  padding: 12px 15px;
  border-radius: 8px;
  margin-bottom: 16px;
  font-size: 13.5px;
  border: 1px solid var(--border);
}
.alert-error { background: var(--red-soft); border-color: rgba(248, 81, 73, 0.35); color: #ffb4ae; }
.alert-ok { background: var(--green-soft); border-color: rgba(63, 185, 80, 0.35); color: #a7f3d0; }

/* List items (commits, issues, PRs) */
.list-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  padding: 13px 18px;
  border-top: 1px solid var(--border);
  transition: background 0.15s var(--ease);
}
.list-row:first-child { border-top: none; }
.list-row:hover { background: var(--surface-hover); }
.list-title { font-weight: 550; color: var(--text); font-size: 14px; }
.list-sub { font-size: 12.5px; color: var(--text-muted); margin-top: 3px; }
.sha-pill {
  font-family: var(--font-mono);
  font-size: 12px;
  padding: 3px 8px;
  border-radius: 6px;
  background: var(--surface-2);
  border: 1px solid var(--border);
  color: var(--link);
}

.empty-state {
  text-align: center;
  padding: 44px 24px;
  color: var(--text-muted);
}

.footer {
  max-width: 1180px;
  margin: 0 auto;
  padding: 20px 24px 36px;
  border-top: 1px solid var(--border);
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  font-size: 12.5px;
  color: var(--text-subtle);
}
"""

JS = """
function copyCloneUrl(btn) {
  const input = btn.parentElement.querySelector('input');
  if (!input) return;
  const text = input.value;
  const done = () => {
    const orig = btn.textContent;
    btn.textContent = 'Copied ✓';
    btn.classList.add('copied');
    setTimeout(() => {
      btn.textContent = orig;
      btn.classList.remove('copied');
    }, 1600);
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


def render_page(
    title: str,
    body_html: str,
    user: dict[str, Any] | None = None,
    sub_header: str = "",
    query: str = "",
) -> str:
    if user:
        user_nav = f"""
        <a class="nav-link" href="/new">+ New</a>
        <a class="nav-link" href="/import">Import</a>
        <a class="nav-link" href="/settings/tokens">Tokens</a>
        <a class="nav-link" href="/{esc(user['username'])}">{esc(user['username'])}</a>
        <form method="post" action="/logout" style="margin:0;display:inline;">
          <button class="btn btn-sm btn-ghost" type="submit">Sign out</button>
        </form>
        """
    else:
        user_nav = """
        <a class="nav-link" href="/import">Import</a>
        <a class="nav-link" href="/login">Sign in</a>
        <a class="btn btn-sm btn-primary" href="/register">Sign up</a>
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
      <div style="display:flex;align-items:center;gap:18px;">
        <a class="brand" href="/">
          <span class="brand-mark">A</span>
          <span>AchillesHub</span>
        </a>
        <form class="nav-search" method="get" action="/">
          <input type="text" name="q" value="{esc(query)}" placeholder="Search repositories…" aria-label="Search repositories">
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
    <span>AchillesHub — Self-hostable Git forge with native Achilles language support.</span>
    <span>Zero-dependency Python · Git Smart HTTP · Cloudflare Tunnel ready</span>
  </footer>
  <script>{JS}</script>
</body>
</html>"""


def render_language_bar(langs: list[dict[str, Any]]) -> str:
    if not langs:
        return '<p style="color:var(--text-subtle);font-size:13px;margin:0;">No recognized source files yet.</p>'
    segments = []
    items = []
    for idx, lang in enumerate(langs):
        pct = lang["percent"]
        color = lang["color"]
        delay = f"{idx * 0.06:.2f}s"
        segments.append(
            f'<span class="lang-seg" title="{esc(lang["name"])} {pct}%" '
            f'style="width:{max(pct, 1.2)}%;background:{esc(color)};animation-delay:{delay};"></span>'
        )
        ach_tag = ' <span class="pill pill-achilles" style="padding:0 6px;font-size:10px;">Achilles</span>' if lang.get("is_achilles") else ""
        items.append(
            f'<span class="lang-item">'
            f'<span class="lang-dot" style="background:{esc(color)};"></span>'
            f'<span>{esc(lang["name"])}</span>{ach_tag}'
            f'<span class="lang-pct">{pct}%</span>'
            f'</span>'
        )
    return f'<div class="lang-bar">{"".join(segments)}</div><div class="lang-list">{"".join(items)}</div>'


def render_dpl_sidebar(dpl: dict[str, Any] | None) -> str:
    if not dpl:
        return ""
    ver = f' <span class="pill">v{esc(dpl["version"])}</span>' if dpl.get("version") else ""
    parts = [
        '<div class="sidebar-section">',
        '<h3 class="sidebar-title">DPL License</h3>',
        f'<div style="font-weight:600;margin-bottom:4px;">{esc(dpl["title"])}{ver}</div>',
        f'<div style="font-size:12px;color:var(--text-subtle);margin-bottom:8px;">{esc(dpl["filename"])}</div>',
    ]
    if dpl.get("permit"):
        pills = "".join(f'<span class="pill pill-permit">✓ {esc(p)}</span>' for p in dpl["permit"])
        parts.append(f'<div class="dpl-group"><span class="dpl-label">Permits</span><div class="pill-row">{pills}</div></div>')
    if dpl.get("require"):
        pills = "".join(f'<span class="pill pill-require">• {esc(r)}</span>' for r in dpl["require"])
        parts.append(f'<div class="dpl-group"><span class="dpl-label">Requires</span><div class="pill-row">{pills}</div></div>')
    if dpl.get("forbid"):
        pills = "".join(f'<span class="pill pill-forbid">✕ {esc(f)}</span>' for f in dpl["forbid"])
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
    vis = '<span class="pill">Private</span>' if repo["is_private"] else '<span class="pill">Public</span>'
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
          <a class="repo-tab {'active' if active_tab == 'code' else ''}" href="{base}">Code</a>
          <a class="repo-tab {'active' if active_tab == 'commits' else ''}" href="{base}/commits/{quote(ref, safe='')}">Commits</a>
          <a class="repo-tab {'active' if active_tab == 'issues' else ''}" href="{base}/issues">Issues <span class="tab-count">{issue_count}</span></a>
          <a class="repo-tab {'active' if active_tab == 'pulls' else ''}" href="{base}/pulls">Pull Requests <span class="tab-count">{pr_count}</span></a>
        </div>
      </div>
    </div>
    """


def render_home(
    repos: list[dict[str, Any]],
    orgs: list[dict[str, Any]],
    user: dict[str, Any] | None,
    query: str = "",
) -> str:
    lang_badges = "".join(
        f'<span class="pill"><span class="lang-dot" style="background:{esc(l.color)};"></span>{esc(l.name)}</span>'
        for l in ACHILLES_LANGUAGES
    )

    repo_cards: list[str] = []
    for idx, r in enumerate(repos):
        delay = f"{min(idx * 0.04, 0.32):.2f}s"
        langs = r.get("languages") or []
        primary = langs[0] if langs else None
        lang_html = ""
        if primary:
            ach = ' <span class="pill pill-achilles">Achilles</span>' if primary.get("is_achilles") else ""
            lang_html = (
                f'<span class="lang-item">'
                f'<span class="lang-dot" style="background:{esc(primary["color"])};"></span>'
                f'{esc(primary["name"])} <span class="lang-pct">{primary["percent"]}%</span>'
                f"</span>{ach}"
            )
        vis = '<span class="pill">Private</span>' if r["is_private"] else '<span class="pill">Public</span>'
        repo_cards.append(
            f"""
            <a class="repo-card" href="/{quote(r['owner'])}/{quote(r['name'])}" style="animation-delay:{delay};">
              <div class="repo-card-head">
                <span class="repo-card-title">{esc(r['owner'])} / {esc(r['name'])}</span>
                {vis}
              </div>
              <p class="repo-card-desc">{esc(r['description'] or 'No description provided.')}</p>
              <div class="repo-card-meta">
                {lang_html}
                <span>Default: <code>{esc(r['default_branch'])}</code></span>
              </div>
            </a>
            """
        )

    if not repo_cards:
        repos_html = """
        <div class="card empty-state">
          <p style="font-size:15px;color:var(--text);margin:0 0 8px;">No repositories yet.</p>
          <p style="margin:0 0 18px;">Create a new repository or import an existing one from GitHub.</p>
          <div style="display:flex;gap:10px;justify-content:center;">
            <a class="btn btn-primary" href="/new">Create repository</a>
            <a class="btn" href="/import">Import from GitHub</a>
          </div>
        </div>
        """
    else:
        repos_html = "".join(repo_cards)

    org_rows = "".join(
        f'<div style="padding:8px 0;border-bottom:1px solid var(--border);"><a href="/{quote(o["name"])}" style="font-weight:600;">{esc(o["name"])}</a><div style="font-size:12px;color:var(--text-muted);">{esc(o["description"][:90])}</div></div>'
        for o in orgs
    )

    body = f"""
    <section class="hero">
      <div>
        <h1>Explore AchillesHub</h1>
        <p>Fast, self-hostable Git hosting with accurate Achilles language detection, DPL licence cards, and offline Explain.</p>
      </div>
      <div style="display:flex;gap:10px;">
        <a class="btn" href="/import">Import from GitHub</a>
        <a class="btn btn-primary" href="/new">New repository</a>
      </div>
    </section>

    <div class="grid-main">
      <div>
        {repos_html}
      </div>
      <aside>
        <div class="sidebar-section">
          <h3 class="sidebar-title">First-Class Achilles Languages</h3>
          <div class="pill-row">{lang_badges}</div>
        </div>
        <div class="sidebar-section">
          <h3 class="sidebar-title">Organizations</h3>
          {org_rows or '<p style="color:var(--text-subtle);font-size:13px;">None</p>'}
        </div>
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
) -> str:
    badge = '<span class="pill pill-achilles">Organization</span>' if is_org else '<span class="pill">User</span>'
    cards = []
    for r in repos:
        langs = r.get("languages") or []
        primary = langs[0] if langs else None
        lang_html = (
            f'<span class="lang-item"><span class="lang-dot" style="background:{esc(primary["color"])};"></span>{esc(primary["name"])} {primary["percent"]}%</span>'
            if primary
            else ""
        )
        cards.append(
            f"""
            <a class="repo-card" href="/{quote(r['owner'])}/{quote(r['name'])}">
              <div class="repo-card-head">
                <span class="repo-card-title">{esc(r['name'])}</span>
                <span class="pill">{'Private' if r['is_private'] else 'Public'}</span>
              </div>
              <p class="repo-card-desc">{esc(r['description'] or 'No description provided.')}</p>
              <div class="repo-card-meta">{lang_html}<span>Branch: {esc(r['default_branch'])}</span></div>
            </a>
            """
        )

    body = f"""
    <section class="hero">
      <div>
        <div style="display:flex;align-items:center;gap:10px;margin-bottom:6px;">
          <h1 style="margin:0;">{esc(owner_name)}</h1>
          {badge}
        </div>
        <p>{esc(description or 'Repositories hosted on AchillesHub.')}</p>
      </div>
      <div style="display:flex;gap:10px;">
        <a class="btn" href="/import">Import repo</a>
        <a class="btn btn-primary" href="/new">New repo</a>
      </div>
    </section>
    {''.join(cards) if cards else '<div class="card empty-state">No visible repositories under this account yet.</div>'}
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
) -> str:
    owner = repo["owner"]
    name = repo["name"]
    base = f"/{quote(owner)}/{quote(name)}"
    sub_header = render_repo_header(repo, "code", ref, issue_count=issue_count, pr_count=pr_count)

    # Branch selector
    branch_opts = "".join(
        f'<option value="{base}/tree/{quote(b, safe="")}" {"selected" if b == ref else ""}>{esc(b)}</option>'
        for b in (branches or [ref])
    )

    if is_empty:
        main_col = f"""
        <div class="card" style="padding:28px;">
          <h2 style="margin:0 0 8px;">Quick setup — this repository is empty</h2>
          <p style="color:var(--text-muted);margin:0 0 16px;">Push an existing Git repository over Smart HTTP:</p>
          <pre style="background:#0d1117;border:1px solid var(--border);border-radius:8px;padding:14px 16px;overflow-x:auto;font-family:var(--font-mono);font-size:12.5px;">git init -b main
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
                f'<tr class="tree-row"><td class="tree-icon">↑</td><td class="tree-name"><a href="{parent_url}">..</a></td><td class="tree-size"></td></tr>'
            )
        for e in entries:
            is_dir = e["type"] == "tree"
            icon = "▸" if is_dir else "·"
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
              <div style="display:flex;align-items:center;gap:10px;min-width:0;">
                <strong style="font-size:13px;">{esc(latest_commit['author'])}</strong>
                <span style="color:var(--text-muted);font-size:13px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">{esc(latest_commit['subject'])}</span>
              </div>
              <a class="sha-pill" href="{base}/commit/{esc(latest_commit['sha'])}">{esc(latest_commit['short_sha'])}</a>
            </div>
            """

        readme_card = ""
        if readme:
            r_name, r_text = readme
            rendered = render_markdown(r_text) if r_name.lower().endswith((".md", ".markdown")) else f"<pre>{esc(r_text)}</pre>"
            readme_card = f"""
            <div class="card" style="margin-top:20px;">
              <div class="blob-header"><span class="blob-meta">{esc(r_name)}</span></div>
              <div class="markdown-body">{rendered}</div>
            </div>
            """

        path_crumb = f'<span style="color:var(--text-muted);font-family:var(--font-mono);font-size:12.5px;">/{esc(subpath)}</span>' if subpath else ""

        main_col = f"""
        <div class="tree-toolbar">
          <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
            <select class="btn btn-sm" onchange="if(this.value) window.location=this.value;" aria-label="Branch selector">
              {branch_opts}
            </select>
            <span style="font-size:12.5px;color:var(--text-muted);">{len(branches)} branch(es) · {len(tags)} tag(s)</span>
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
        <p style="margin:0;color:var(--text-muted);font-size:13.5px;">{esc(repo['description'] or 'No description provided.')}</p>
      </div>
      <div class="sidebar-section">
        <h3 class="sidebar-title">Languages</h3>
        {render_language_bar(languages)}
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
        cls = "pill pill-achilles" if lang.is_achilles else "pill"
        lang_pill = f'<span class="{cls}"><span class="lang-dot" style="background:{esc(lang.color)};"></span>{esc(lang.name)}</span>'

    explain_btn = ""
    explain_drawer = ""
    if explain_data:
        explain_btn = '<button type="button" class="btn btn-sm btn-primary" aria-expanded="false" onclick="toggleExplain(this)">Explain</button>'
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
              <span class="pill pill-achilles">Offline Explain</span>
              <span style="font-size:12px;color:var(--text-subtle);">Deterministic Achilles AST/line explainer</span>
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
    <div style="margin-bottom:14px;font-size:13.5px;display:flex;align-items:center;gap:6px;flex-wrap:wrap;">
      {' <span style="color:var(--text-subtle);">/</span> '.join(crumbs)}
    </div>
    <div class="card">
      <div class="blob-header">
        <div class="blob-meta">
          {lang_pill}
          <span>{fmt_size(size_bytes)}</span>
        </div>
        <div style="display:flex;gap:8px;align-items:center;">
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
                <div class="list-sub">{esc(c['author'])} · {esc(c['date'][:10])}</div>
              </div>
              <a class="sha-pill" href="{base}/commit/{esc(c['sha'])}">{esc(c['short_sha'])}</a>
            </div>
            """
        )
    body = f"""
    <h2 style="margin:0 0 14px;font-size:17px;">Commits on <code>{esc(ref)}</code></h2>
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
    <div class="card" style="margin-bottom:18px;padding:18px 22px;">
      <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap;">
        <div>
          <h2 style="margin:0 0 6px;font-size:18px;">{esc(commit['subject'])}</h2>
          <div style="color:var(--text-muted);font-size:13px;">{esc(commit['author'])} &lt;{esc(commit['email'])}&gt; · {esc(commit['date'])}</div>
        </div>
        <span class="sha-pill">{esc(commit['sha'][:12])}</span>
      </div>
      {f'<pre style="margin:12px 0 0;color:var(--text-muted);white-space:pre-wrap;">{esc(commit["body"])}</pre>' if commit.get("body") else ''}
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
                <a class="list-title" href="{base}/issues/{iss['number']}">#{iss['number']} {esc(iss['title'])}</a>{labels}
                <div class="list-sub">Opened by {esc(iss['author'])} · {esc(iss['created_at'][:10])}</div>
              </div>
              <span class="pill {pill}">{esc(iss['state'])}</span>
            </div>
            """
        )

    new_form = ""
    if user:
        new_form = f"""
        <div class="card" style="padding:20px 22px;margin-top:20px;">
          <h3 style="margin:0 0 12px;font-size:15px;">New Issue</h3>
          <form method="post" action="{base}/issues">
            <div class="field"><label>Title</label><input type="text" name="title" required placeholder="Short summary"></div>
            <div class="field"><label>Labels (comma separated)</label><input type="text" name="labels" placeholder="bug, aupl, enhancement"></div>
            <div class="field"><label>Description (Markdown)</label><textarea name="body" placeholder="Details…"></textarea></div>
            <button class="btn btn-primary" type="submit">Open issue</button>
          </form>
        </div>
        """

    body = f"""
    <div class="tree-toolbar">
      <div style="display:flex;gap:8px;">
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
        <div class="card" style="margin-top:14px;">
          <div class="blob-header">
            <span class="blob-meta"><strong>{esc(c['author'])}</strong> · {esc(c['created_at'][:10])}</span>
          </div>
          <div class="markdown-body">{render_markdown(c['body'])}</div>
        </div>
        """
        for c in comments
    )

    reply_box = ""
    if user:
        reply_box = f"""
        <div class="card" style="padding:20px 22px;margin-top:18px;">
          <form method="post" action="{base}/issues/{issue['number']}/comment">
            <div class="field"><label>Add a comment</label><textarea name="body" required placeholder="Write a comment in Markdown…"></textarea></div>
            <div style="display:flex;gap:10px;">
              <button class="btn btn-primary" type="submit">Comment</button>
              <button class="btn" type="submit" formaction="{base}/issues/{issue['number']}/state" name="state" value="{toggle_state}" formnovalidate>{toggle_label}</button>
            </div>
          </form>
        </div>
        """

    body = f"""
    <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:14px;flex-wrap:wrap;">
      <h1 style="margin:0;font-size:21px;">{esc(issue['title'])} <span style="color:var(--text-subtle);font-weight:400;">#{issue['number']}</span></h1>
      <span class="pill {pill}">{esc(issue['state'])}</span>
    </div>
    <div class="card">
      <div class="blob-header">
        <span class="blob-meta"><strong>{esc(issue['author'])}</strong> opened on {esc(issue['created_at'][:10])}</span>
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
                <a class="list-title" href="{base}/pulls/{pr['number']}">#{pr['number']} {esc(pr['title'])}</a>
                <div class="list-sub"><code>{esc(pr['head_branch'])}</code> → <code>{esc(pr['base_branch'])}</code> · by {esc(pr['author'])}</div>
              </div>
              <span class="pill {pill}">{esc(pr['state'])}</span>
            </div>
            """
        )

    new_pr = ""
    if user and len(branches) >= 1:
        b_opts = "".join(f'<option value="{esc(b)}">{esc(b)}</option>' for b in branches)
        new_pr = f"""
        <div class="card" style="padding:20px 22px;margin-top:20px;">
          <h3 style="margin:0 0 12px;font-size:15px;">Open Pull Request</h3>
          <form method="post" action="{base}/pulls">
            <div class="field"><label>Title</label><input type="text" name="title" required placeholder="PR title"></div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px;">
              <div class="field"><label>Head branch</label><select name="head_branch">{b_opts}</select></div>
              <div class="field"><label>Base branch</label><select name="base_branch">{b_opts}</select></div>
            </div>
            <div class="field"><label>Description</label><textarea name="body" placeholder="Describe your changes…"></textarea></div>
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
    <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:14px;flex-wrap:wrap;">
      <div>
        <h1 style="margin:0 0 4px;font-size:21px;">{esc(pr['title'])} <span style="color:var(--text-subtle);font-weight:400;">#{pr['number']}</span></h1>
        <div style="font-size:13px;color:var(--text-muted);">
          <span class="pill {pill}">{esc(pr['state'])}</span>
          <code>{esc(pr['head_branch'])}</code> → <code>{esc(pr['base_branch'])}</code> · by {esc(pr['author'])}
        </div>
      </div>
      <div>{actions}</div>
    </div>
    <div class="card" style="margin-bottom:18px;">
      <div class="markdown-body">{render_markdown(pr['body'] or '_No description provided._')}</div>
    </div>
    <h3 style="margin:0 0 10px;font-size:15px;">Diff ({len(comparison.get('commits', []))} commit(s))</h3>
    <div class="card">{render_diff_html(comparison.get('diff', ''))}</div>
    """
    return render_page(f"PR #{pr['number']} · {repo['owner']}/{repo['name']}", body, user=user, sub_header=sub_header)


def render_new_repo_page(orgs: list[dict[str, Any]], user: dict[str, Any], error: str = "") -> str:
    owners = [user["username"]] + [o["name"] for o in orgs if o["name"].lower() != user["username"].lower()]
    owner_opts = "".join(f'<option value="{esc(o)}">{esc(o)}</option>' for o in owners)
    err_html = f'<div class="alert alert-error">{esc(error)}</div>' if error else ""
    body = f"""
    <div class="card form-card">
      <h2 style="margin:0 0 6px;">Create a new repository</h2>
      <p style="margin:0 0 18px;color:var(--text-muted);">Host AUPL, Kestral, SayLang, ACH-Cpp, or any Git project.</p>
      {err_html}
      <form method="post" action="/new">
        <div class="field"><label>Owner</label><select name="owner">{owner_opts}</select></div>
        <div class="field"><label>Repository name</label><input type="text" name="name" required placeholder="AUPL"></div>
        <div class="field"><label>Description</label><input type="text" name="description" placeholder="Optional short description"></div>
        <div class="field">
          <label style="display:flex;align-items:center;gap:8px;cursor:pointer;">
            <input type="checkbox" name="is_private" value="1"> Private repository (requires auth to clone & push)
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
      <h2 style="margin:0 0 6px;">Import from GitHub or Git URL</h2>
      <p style="margin:0 0 18px;color:var(--text-muted);">Clone any public Git repository directly into AchillesHub with full commit history.</p>
      {err_html}
      <form method="post" action="/import">
        <div class="field"><label>Source Git URL</label><input type="url" name="url" required placeholder="https://github.com/AchillesOrg/AUPL"></div>
        <div class="field"><label>Owner</label><select name="owner">{owner_opts}</select></div>
        <div class="field"><label>Repository name (leave blank to infer from URL)</label><input type="text" name="name" placeholder="AUPL"></div>
        <div class="field"><label>Description</label><input type="text" name="description" placeholder="Optional description"></div>
        <button class="btn btn-primary" type="submit">Import repository</button>
      </form>
    </div>
    """
    return render_page("Import repository", body, user=user)


def render_login_page(error: str = "") -> str:
    err_html = f'<div class="alert alert-error">{esc(error)}</div>' if error else ""
    body = f"""
    <div class="card form-card" style="max-width:420px;">
      <h2 style="margin:0 0 16px;">Sign in to AchillesHub</h2>
      {err_html}
      <form method="post" action="/login">
        <div class="field"><label>Username</label><input type="text" name="username" required autofocus></div>
        <div class="field"><label>Password</label><input type="password" name="password" required></div>
        <button class="btn btn-primary" style="width:100%;" type="submit">Sign in</button>
      </form>
      <p style="margin:16px 0 0;font-size:13px;color:var(--text-muted);text-align:center;">
        New here? <a href="/register">Create an account</a>
      </p>
    </div>
    """
    return render_page("Sign in", body)


def render_register_page(error: str = "") -> str:
    err_html = f'<div class="alert alert-error">{esc(error)}</div>' if error else ""
    body = f"""
    <div class="card form-card" style="max-width:420px;">
      <h2 style="margin:0 0 16px;">Create your AchillesHub account</h2>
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
          <div style="margin-top:8px;font-family:var(--font-mono);font-size:13px;word-break:break-all;">{esc(newly_created)}</div>
        </div>
        """
    rows = "".join(
        f"""
        <div class="list-row">
          <div>
            <div class="list-title">{esc(t['label'])}</div>
            <div class="list-sub"><code>{esc(t['token_prefix'])}…</code> · created {esc(t['created_at'][:10])}</div>
          </div>
          <form method="post" action="/settings/tokens/{t['id']}/delete" style="margin:0;">
            <button class="btn btn-sm" type="submit">Revoke</button>
          </form>
        </div>
        """
        for t in tokens
    )
    body = f"""
    <div style="max-width:680px;margin:0 auto;">
      <h1 style="margin:0 0 6px;font-size:22px;">Personal Access Tokens</h1>
      <p style="margin:0 0 18px;color:var(--text-muted);">Use tokens as your HTTP password when running <code>git push</code> or calling the API.</p>
      {new_box}
      <div class="card" style="padding:20px 22px;margin-bottom:20px;">
        <form method="post" action="/settings/tokens" style="display:flex;gap:10px;align-items:flex-end;">
          <div class="field" style="flex:1;margin:0;"><label>Token label</label><input type="text" name="label" required placeholder="laptop-git-push"></div>
          <button class="btn btn-primary" type="submit">Generate token</button>
        </form>
      </div>
      <div class="card">{rows or '<div class="empty-state">No tokens created yet.</div>'}</div>
    </div>
    """
    return render_page("Personal Access Tokens", body, user=user)
