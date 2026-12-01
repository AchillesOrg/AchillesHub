"""Zero-dependency safe Markdown-to-HTML renderer for READMEs, issues, and PRs."""

from __future__ import annotations

import html
import re

from .languages import LANG_BY_NAME, _highlight_line


def _render_inline(text: str) -> str:
    escaped = html.escape(text)

    # Inline code first (protect its contents from further formatting)
    code_spans: list[str] = []

    def _stash_code(m: re.Match) -> str:
        idx = len(code_spans)
        code_spans.append(f"<code>{m.group(1)}</code>")
        return f"\x00CODE{idx}\x00"

    escaped = re.sub(r"`([^`]+)`", _stash_code, escaped)

    # Links [label](url) - allow safe schemes only
    def _link_repl(m: re.Match) -> str:
        label = m.group(1)
        url = m.group(2).strip()
        if url.startswith(("http://", "https://", "/", "#", "./", "../")):
            return f'<a href="{url}" rel="noopener noreferrer">{label}</a>'
        return f"{label} ({url})"

    escaped = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", _link_repl, escaped)

    # Bold & italic
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"__([^_]+)__", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", escaped)

    for idx, snippet in enumerate(code_spans):
        escaped = escaped.replace(f"\x00CODE{idx}\x00", snippet)

    return escaped


def _resolve_fence_lang(hint: str) -> str:
    h = hint.strip().lower()
    alias = {
        "py": "Python",
        "python": "Python",
        "python3": "Python",
        "sh": "Shell",
        "bash": "Shell",
        "zsh": "Shell",
        "shell": "Shell",
        "js": "JavaScript",
        "javascript": "JavaScript",
        "ts": "TypeScript",
        "typescript": "TypeScript",
        "cpp": "C++",
        "c++": "C++",
        "c": "C",
        "rs": "Rust",
        "rust": "Rust",
        "go": "Go",
        "aupl": "AUPL",
        "kes": "Kestral",
        "kestral": "Kestral",
        "say": "SayLang",
        "saylang": "SayLang",
        "ach": "ACH-Cpp",
        "ach-cpp": "ACH-Cpp",
        "apy": "AchillesPY",
        "achillespy": "AchillesPY",
        "fp": "FirePot",
        "firepot": "FirePot",
        "pseudo": "AchillesPseudocode",
        "kap": "AchillesPseudocode",
        "dpl": "DPL",
        "ash": "AchSH",
        "achsh": "AchSH",
        "ksh": "KilnSH",
        "kilnsh": "KilnSH",
        "sql": "SQL",
    }
    if h in alias:
        return alias[h]
    for name in LANG_BY_NAME:
        if name.lower() == h:
            return name
    return ""


def render_markdown(md_text: str) -> str:
    """Render Markdown text to clean, safe HTML."""
    lines = md_text.splitlines()
    out: list[str] = []
    i = 0
    n = len(lines)

    while i < n:
        line = lines[i]
        stripped = line.strip()

        # Fenced code block
        if stripped.startswith("```"):
            lang_hint = stripped[3:].strip()
            lang_name = _resolve_fence_lang(lang_hint)
            code_lines: list[str] = []
            i += 1
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1  # consume closing ```
            rendered_lines = [
                _highlight_line(cl, lang_name) if lang_name else html.escape(cl)
                for cl in code_lines
            ]
            lang_badge = f'<span class="md-code-lang">{html.escape(lang_name or lang_hint)}</span>' if (lang_name or lang_hint) else ""
            out.append(f'<div class="md-code-wrap">{lang_badge}<pre><code>' + "\n".join(rendered_lines) + "</code></pre></div>")
            continue

        # Blank line
        if not stripped:
            i += 1
            continue

        # Horizontal rule
        if re.match(r"^([-*_])\1{2,}$", stripped):
            out.append("<hr>")
            i += 1
            continue

        # Heading
        m_h = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if m_h:
            level = len(m_h.group(1))
            out.append(f"<h{level}>{_render_inline(m_h.group(2).strip())}</h{level}>")
            i += 1
            continue

        # Blockquote
        if stripped.startswith(">"):
            quote_lines: list[str] = []
            while i < n and lines[i].strip().startswith(">"):
                quote_lines.append(lines[i].strip()[1:].strip())
                i += 1
            out.append("<blockquote><p>" + "<br>".join(_render_inline(q) for q in quote_lines) + "</p></blockquote>")
            continue

        # Simple Markdown table
        if "|" in stripped and i + 1 < n and re.match(r"^\s*\|?[\s:-]+\|[\s|:-]+\s*$", lines[i + 1]):
            headers = [c.strip() for c in stripped.strip("|").split("|")]
            i += 2
            rows_html: list[str] = []
            while i < n and "|" in lines[i] and lines[i].strip():
                cols = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                rows_html.append("<tr>" + "".join(f"<td>{_render_inline(c)}</td>" for c in cols) + "</tr>")
                i += 1
            thead = "<thead><tr>" + "".join(f"<th>{_render_inline(h)}</th>" for h in headers) + "</tr></thead>"
            out.append(f'<table class="md-table">{thead}<tbody>{"".join(rows_html)}</tbody></table>')
            continue

        # Unordered list
        if re.match(r"^[-*+]\s+", stripped):
            items: list[str] = []
            while i < n and re.match(r"^\s*[-*+]\s+", lines[i]):
                item_text = re.sub(r"^\s*[-*+]\s+", "", lines[i])
                items.append(f"<li>{_render_inline(item_text)}</li>")
                i += 1
            out.append("<ul>" + "".join(items) + "</ul>")
            continue

        # Ordered list
        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < n and re.match(r"^\s*\d+\.\s+", lines[i]):
                item_text = re.sub(r"^\s*\d+\.\s+", "", lines[i])
                items.append(f"<li>{_render_inline(item_text)}</li>")
                i += 1
            out.append("<ol>" + "".join(items) + "</ol>")
            continue

        # Paragraph
        para_lines: list[str] = []
        while i < n:
            s = lines[i].strip()
            if not s or s.startswith(("```", "#", ">")) or re.match(r"^[-*+]\s+", s) or re.match(r"^\d+\.\s+", s):
                break
            para_lines.append(s)
            i += 1
        out.append("<p>" + _render_inline(" ".join(para_lines)) + "</p>")

    return "\n".join(out)
