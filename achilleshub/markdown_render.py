"""Zero-dependency safe Markdown-to-HTML renderer for READMEs, issues, and PRs."""

from __future__ import annotations

import html
import re

from .languages import LANG_BY_NAME, _highlight_line


_SAFE_HTML_TAGS = {
    "p", "div", "img", "picture", "source", "strong", "b", "em", "i", "br", "hr",
    "a", "code", "h1", "h2", "h3", "h4", "h5", "h6",
    "details", "summary", "span", "sup", "sub",
}
_SAFE_URL_PREFIXES = ("http://", "https://", "/", "#", "./", "../")
_HTML_TAG_RE = re.compile(r"<(/?)([A-Za-z][A-Za-z0-9]*)(\s[^>]*)?(/?)>")
_HTML_ATTR_RE = re.compile(r'([A-Za-z][A-Za-z0-9_-]*)\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s"\'=<>`]+))')


def _sanitize_html_tag(m: re.Match) -> str:
    closing, tag_raw, attrs_raw, self_close = m.group(1), m.group(2), m.group(3) or "", m.group(4)
    tag = tag_raw.lower()
    if tag not in _SAFE_HTML_TAGS:
        return html.escape(m.group(0))
    if closing:
        return f"</{tag}>"
    if tag in ("br", "hr"):
        return f"<{tag}>"
    clean_attrs: list[str] = []
    for am in _HTML_ATTR_RE.finditer(attrs_raw):
        aname = am.group(1).lower()
        aval = (am.group(2) if am.group(2) is not None else am.group(3) if am.group(3) is not None else am.group(4) or "").strip()
        if aname in ("src", "href", "srcset"):
            if not aval.startswith(_SAFE_URL_PREFIXES):
                continue
            clean_attrs.append(f'{aname}="{html.escape(aval, quote=True)}"')
        elif aname == "media" and tag == "source":
            if re.match(r"^[A-Za-z0-9\s():,-]+$", aval):
                clean_attrs.append(f'media="{html.escape(aval, quote=True)}"')
        elif aname in ("alt", "title"):
            clean_attrs.append(f'{aname}="{html.escape(aval, quote=True)}"')
        elif aname == "align" and aval.lower() in ("left", "center", "right"):
            clean_attrs.append(f'style="text-align:{aval.lower()};"')
        elif aname in ("width", "height") and re.match(r"^\d+(?:%|px)?$", aval):
            clean_attrs.append(f'{aname}="{html.escape(aval, quote=True)}"')
    if tag == "img":
        clean_attrs.append('style="max-width:100%;height:auto;"')
    if tag == "a":
        clean_attrs.append('rel="noopener noreferrer"')
    attr_str = (" " + " ".join(clean_attrs)) if clean_attrs else ""
    slash = " /" if (self_close or tag in ("img", "source")) else ""
    return f"<{tag}{attr_str}{slash}>"


def _split_table_row(line: str) -> list[str]:
    """Split a Markdown table row on unescaped '|' outside backtick spans."""
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|") and not s.endswith(r"\|"):
        s = s[:-1]
    cells: list[str] = []
    buf: list[str] = []
    in_code = False
    i = 0
    while i < len(s):
        ch = s[i]
        if ch == "\\" and i + 1 < len(s) and s[i + 1] == "|":
            buf.append("|")
            i += 2
            continue
        if ch == "`":
            in_code = not in_code
            buf.append(ch)
            i += 1
            continue
        if ch == "|" and not in_code:
            cells.append("".join(buf).strip())
            buf = []
            i += 1
            continue
        buf.append(ch)
        i += 1
    cells.append("".join(buf).strip())
    return cells


def _render_inline(text: str) -> str:
    # Protect inline code first before HTML tag stashing/escaping
    code_spans: list[str] = []

    def _stash_code(m: re.Match) -> str:
        idx = len(code_spans)
        code_spans.append(f"<code>{html.escape(m.group(1))}</code>")
        return f"\x00CODE{idx}\x00"

    working = re.sub(r"`([^`]+)`", _stash_code, text)

    # Stash safe inline HTML tags (e.g. <img>, <strong>, <br/>, <p align="center">)
    html_tags: list[str] = []

    def _stash_html(m: re.Match) -> str:
        idx = len(html_tags)
        html_tags.append(_sanitize_html_tag(m))
        return f"\x00HTML{idx}\x00"

    working = _HTML_TAG_RE.sub(_stash_html, working)
    escaped = html.escape(working)

    # Markdown images ![alt](url)
    def _img_repl(m: re.Match) -> str:
        alt = m.group(1)
        url = m.group(2).strip()
        if url.startswith(_SAFE_URL_PREFIXES):
            return f'<img src="{url}" alt="{alt}" style="max-width:100%;height:auto;" />'
        return alt

    escaped = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", _img_repl, escaped)

    # Links [label](url) - allow safe schemes only
    def _link_repl(m: re.Match) -> str:
        label = m.group(1)
        url = m.group(2).strip()
        if url.startswith(_SAFE_URL_PREFIXES):
            return f'<a href="{url}" rel="noopener noreferrer">{label}</a>'
        return f"{label} ({url})"

    escaped = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", _link_repl, escaped)

    # Bold & italic
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"__([^_]+)__", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", escaped)

    for idx, snippet in enumerate(html_tags):
        escaped = escaped.replace(f"\x00HTML{idx}\x00", snippet)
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
            copy_btn = (
                '<button type="button" class="md-code-copy" onclick="copyCodeBlock(this)" '
                'aria-label="Copy code" title="Copy">'
                '<svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'
                '<rect x="5" y="5" width="9" height="9" rx="1.5"/>'
                '<path d="M11 5V3.5A1.5 1.5 0 0 0 9.5 2h-6A1.5 1.5 0 0 0 2 3.5v6A1.5 1.5 0 0 0 3.5 11H5"/>'
                "</svg></button>"
            )
            toolbar = f'<div class="md-code-toolbar">{lang_badge}{copy_btn}</div>'
            out.append(f'<div class="md-code-wrap">{toolbar}<pre><code>' + "\n".join(rendered_lines) + "</code></pre></div>")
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
            headers = _split_table_row(stripped)
            i += 2
            rows_html: list[str] = []
            while i < n and "|" in lines[i] and lines[i].strip():
                cols = _split_table_row(lines[i])
                rows_html.append("<tr>" + "".join(f"<td>{_render_inline(c)}</td>" for c in cols) + "</tr>")
                i += 1
            thead = "<thead><tr>" + "".join(f'<th style="text-align:left;">{_render_inline(h)}</th>' for h in headers) + "</tr></thead>"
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

        # Block-level safe HTML (e.g. <p align="center"><img ...></p>)
        if re.match(r"^<(?:p|div|h[1-6]|details|summary|hr|br)\b", stripped, re.IGNORECASE):
            html_lines: list[str] = []
            while i < n and lines[i].strip():
                html_lines.append(lines[i].strip())
                i += 1
            out.append(_render_inline(" ".join(html_lines)))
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
