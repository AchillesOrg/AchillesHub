"""Achilles language detection, syntax highlighting, DPL license parsing, and offline explain engine."""

from __future__ import annotations

import fnmatch
import hashlib
import html
import os
import re
from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class LanguageSpec:
    name: str
    color: str
    is_achilles: bool = False
    badge: str = ""
    extensions: tuple[str, ...] = ()
    filenames: tuple[str, ...] = ()
    shebangs: tuple[str, ...] = ()


ACHILLES_LANGUAGES: tuple[LanguageSpec, ...] = (
    LanguageSpec(
        name="AUPL",
        color="#FF6B35",
        is_achilles=True,
        badge="AUPL",
        extensions=(".aupl", ".bits"),
        shebangs=("aupl", "auplc"),
    ),
    LanguageSpec(
        name="Kestral",
        color="#38BDF8",
        is_achilles=True,
        badge="KES",
        extensions=(".kes",),
        shebangs=("kestral", "kes"),
    ),
    LanguageSpec(
        name="SayLang",
        color="#A78BFA",
        is_achilles=True,
        badge="SAY",
        extensions=(".say", ".saylang"),
        shebangs=("saylang", "say"),
    ),
    LanguageSpec(
        name="ACH-Cpp",
        color="#F43F5E",
        is_achilles=True,
        badge="ACH",
        extensions=(".ach",),
        shebangs=("achcpp", "ach"),
    ),
    LanguageSpec(
        name="AchillesPY",
        color="#FACC15",
        is_achilles=True,
        badge="APY",
        extensions=(".apy",),
        shebangs=("achillespy", "apy"),
    ),
    LanguageSpec(
        name="FirePot",
        color="#FB923C",
        is_achilles=True,
        badge="FP",
        extensions=(".fp",),
        shebangs=("firepot", "fp"),
    ),
    LanguageSpec(
        name="AchillesPseudocode",
        color="#34D399",
        is_achilles=True,
        badge="PSEUDO",
        extensions=(".pseudo", ".kap"),
        shebangs=("achillespseudo", "pseudo", "kap"),
    ),
    LanguageSpec(
        name="DPL",
        color="#C084FC",
        is_achilles=True,
        badge="DPL",
        extensions=(".dpl",),
        shebangs=("dpl",),
    ),
    LanguageSpec(
        name="AchSH",
        color="#2DD4BF",
        is_achilles=True,
        badge="ASH",
        extensions=(".ash",),
        shebangs=("achsh",),
    ),
    LanguageSpec(
        name="KilnSH",
        color="#94A3B8",
        is_achilles=True,
        badge="KSH",
        extensions=(".ksh",),
        shebangs=("kilnsh",),
    ),
)

STANDARD_LANGUAGES: tuple[LanguageSpec, ...] = (
    LanguageSpec("C++", "#F34B7D", extensions=(".cpp", ".cc", ".cxx", ".hpp", ".hh", ".hxx")),
    LanguageSpec("C", "#555555", extensions=(".c", ".h")),
    LanguageSpec("Python", "#3572A5", extensions=(".py", ".pyi"), shebangs=("python", "python3")),
    LanguageSpec("JavaScript", "#F1E05A", extensions=(".js", ".mjs", ".cjs", ".jsx"), shebangs=("node",)),
    LanguageSpec("TypeScript", "#3178C6", extensions=(".ts", ".tsx", ".mts", ".cts")),
    LanguageSpec("Swift", "#F05138", extensions=(".swift",)),
    LanguageSpec("Rust", "#DEA584", extensions=(".rs",)),
    LanguageSpec("Go", "#00ADD8", extensions=(".go",)),
    LanguageSpec("Shell", "#89E051", extensions=(".sh", ".bash", ".zsh"), shebangs=("sh", "bash", "zsh")),
    LanguageSpec("Perl", "#0298C3", extensions=(".pm",), shebangs=("perl",)),
    LanguageSpec("HTML", "#E34C26", extensions=(".html", ".htm")),
    LanguageSpec("CSS", "#563D7C", extensions=(".css", ".scss")),
    LanguageSpec("Makefile", "#427819", extensions=(".mk",), filenames=("Makefile", "makefile", "GNUmakefile")),
    LanguageSpec("Markdown", "#083FA1", extensions=(".md", ".markdown")),
    LanguageSpec("JSON", "#292929", extensions=(".json", ".jsonc")),
    LanguageSpec("YAML", "#CB171E", extensions=(".yml", ".yaml")),
    LanguageSpec("TOML", "#9C4221", extensions=(".toml",)),
    LanguageSpec("SQL", "#E38C00", extensions=(".sql",)),
)

ALL_LANGUAGES: tuple[LanguageSpec, ...] = ACHILLES_LANGUAGES + STANDARD_LANGUAGES
LANG_BY_NAME: dict[str, LanguageSpec] = {spec.name: spec for spec in ALL_LANGUAGES}
ACHILLES_LANG_NAMES: frozenset[str] = frozenset(spec.name for spec in ACHILLES_LANGUAGES)

_EXT_MAP: dict[str, LanguageSpec] = {}
_FILENAME_MAP: dict[str, LanguageSpec] = {}
_SHEBANG_MAP: dict[str, LanguageSpec] = {}

for _spec in ALL_LANGUAGES:
    for _ext in _spec.extensions:
        _EXT_MAP[_ext.lower()] = _spec
    for _fn in _spec.filenames:
        _FILENAME_MAP[_fn] = _spec
    for _sb in _spec.shebangs:
        _SHEBANG_MAP[_sb.lower()] = _spec

IGNORED_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        "build",
        "dist",
        "node_modules",
        "__pycache__",
        ".venv",
        "venv",
        ".tox",
        ".mypy_cache",
        ".pytest_cache",
        "target",
    }
)

IGNORED_FILES: frozenset[str] = frozenset(
    {
        "package-lock.json",
        "yarn.lock",
        "pnpm-lock.yaml",
        "cargo.lock",
        "poetry.lock",
        "uv.lock",
        "go.sum",
        "gemfile.lock",
        "composer.lock",
        "podfile.lock",
        "flake.lock",
    }
)

# Extensions excluded from language bar stats (documentation / pure data if desired,
# though we keep Markdown/JSON/YAML/TOML detectable for highlighting; in stats we exclude
# lockfiles and non-code assets, and keep code languages prominent).
STATS_EXCLUDED_LANGUAGES: frozenset[str] = frozenset({"Markdown", "JSON", "YAML", "TOML"})


def should_ignore_path(path: str) -> bool:
    """Return True if path is inside an ignored directory or is a lockfile."""
    norm = path.replace("\\", "/").strip("/")
    if not norm:
        return True
    parts = norm.split("/")
    for part in parts[:-1]:
        if part in IGNORED_DIRS:
            return True
    base = parts[-1].lower()
    if base in IGNORED_FILES or base.endswith(".lock"):
        return True
    return False


def _decode_sample(content: bytes | str | None) -> str:
    if content is None:
        return ""
    if isinstance(content, bytes):
        return content[:8192].decode("utf-8", errors="ignore")
    return content[:8192]


def _disambiguate_pl(text: str) -> LanguageSpec:
    """Disambiguate .pl between SayLang and Perl using content heuristics."""
    if not text.strip():
        return LANG_BY_NAME["SayLang"]

    first_line = text.splitlines()[0].strip() if text.splitlines() else ""
    if first_line.startswith("#!"):
        low = first_line.lower()
        if "perl" in low:
            return LANG_BY_NAME["Perl"]
        if "saylang" in low or "say" in low:
            return LANG_BY_NAME["SayLang"]

    perl_score = 0
    say_score = 0

    perl_patterns = (
        r"\buse\s+strict\b",
        r"\buse\s+warnings\b",
        r"\bmy\s+[\$@%]\w+",
        r"\bsub\s+\w+\s*\{",
        r"[\$@%]\w+\s*=",
        r"\bchomp\b",
        r"=>",
        r"\bpackage\s+[\w:]+;",
    )
    for pat in perl_patterns:
        if re.search(pat, text):
            perl_score += 2

    say_patterns = (
        r"(?m)^\s*say\s+",
        r"(?m)^\s*set\s+\w+\s+to\s+",
        r"(?m)^\s*repeat\s+",
        r"(?m)^\s*define\s+\w+",
        r"(?m)^\s*ask\s+",
        r"(?m)^\s*if\s+.+\s+then\b",
        r"(?m)^\s*end\s*$",
    )
    for pat in say_patterns:
        if re.search(pat, text, re.IGNORECASE):
            say_score += 2

    if say_score > perl_score:
        return LANG_BY_NAME["SayLang"]
    if perl_score > say_score:
        return LANG_BY_NAME["Perl"]
    # Tie-breaker: presence of Perl sigils ($var) vs plain words
    if re.search(r"\$[a-zA-Z_]\w*", text):
        return LANG_BY_NAME["Perl"]
    return LANG_BY_NAME["SayLang"]


def _detect_from_shebang(text: str) -> LanguageSpec | None:
    if not text.startswith("#!"):
        return None
    first_line = text.splitlines()[0].strip()[2:].strip()
    if not first_line:
        return None
    tokens = first_line.split()
    prog = os.path.basename(tokens[0]).lower()
    if prog == "env" and len(tokens) > 1:
        # Handle `#!/usr/bin/env -S python3` or `#!/usr/bin/env aupl`
        idx = 1
        while idx < len(tokens) and tokens[idx].startswith("-"):
            idx += 1
        if idx < len(tokens):
            prog = os.path.basename(tokens[idx]).lower()
    if prog in _SHEBANG_MAP:
        return _SHEBANG_MAP[prog]
    if prog.startswith("python"):
        return LANG_BY_NAME["Python"]
    return None


def detect_language(path: str, content: bytes | str | None = None) -> LanguageSpec | None:
    """Detect language for a file path and optional content sample."""
    base = os.path.basename(path)
    if base in _FILENAME_MAP:
        return _FILENAME_MAP[base]

    _, ext = os.path.splitext(base)
    ext_low = ext.lower()
    text = _decode_sample(content)

    if ext_low == ".pl":
        return _disambiguate_pl(text)

    if ext_low == ".ksh":
        # KilnSH is first-class in AchillesHub unless explicitly POSIX ksh shebang
        if text.startswith("#!") and "/ksh" in text.splitlines()[0].lower() and "kiln" not in text.splitlines()[0].lower():
            return LANG_BY_NAME["Shell"]
        return LANG_BY_NAME["KilnSH"]

    if ext_low in _EXT_MAP:
        return _EXT_MAP[ext_low]

    if text:
        sb = _detect_from_shebang(text)
        if sb is not None:
            return sb

    return None


def parse_gitattributes(text: str) -> list[tuple[str, dict[str, str]]]:
    """Parse `.gitattributes` lines for linguist-language / linguist-vendored / linguist-detectable rules."""
    rules: list[tuple[str, dict[str, str]]] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        pattern = parts[0]
        attrs: dict[str, str] = {}
        for tok in parts[1:]:
            if "=" in tok:
                k, v = tok.split("=", 1)
                attrs[k.strip()] = v.strip()
            elif tok.startswith("-"):
                attrs[tok[1:].strip()] = "false"
            else:
                attrs[tok.strip()] = "true"
        if any(k.startswith("linguist-") for k in attrs):
            rules.append((pattern, attrs))
    return rules


def _custom_lang_color(name: str) -> str:
    palette = ["#FF5A1F", "#38BDF8", "#34D399", "#FACC15", "#A78BFA", "#F43F5E", "#2DD4BF", "#FB923C"]
    idx = int(hashlib.sha256(name.encode("utf-8")).hexdigest()[:8], 16) % len(palette)
    return palette[idx]


def _match_gitattributes(path: str, rules: list[tuple[str, dict[str, str]]]) -> dict[str, str]:
    merged: dict[str, str] = {}
    base = os.path.basename(path)
    for pattern, attrs in rules:
        target = path if "/" in pattern else base
        if fnmatch.fnmatch(target, pattern) or fnmatch.fnmatch(path, pattern):
            merged.update(attrs)
    return merged


def compute_language_stats(
    files: Iterable[tuple[str, int, bytes | str | None]],
    include_data_langs: bool = False,
    gitattributes: str = "",
) -> list[dict]:
    """Compute byte-weighted language breakdown across repo files.

    Respects `.gitattributes` `linguist-language=<Name>`, `linguist-vendored`,
    `linguist-generated`, and `linguist-detectable` rules.
    Each item in `files` is `(path, size_bytes, content_sample)`.
    Returns list sorted by bytes descending:
    `[{"name": str, "bytes": int, "percent": float, "color": str, "is_achilles": bool, "badge": str}]`.
    """
    rules = parse_gitattributes(gitattributes) if gitattributes else []
    file_list = list(files)
    totals: dict[str, int] = {}
    for path, size, sample in file_list:
        if size <= 0 or should_ignore_path(path):
            continue
        attrs = _match_gitattributes(path, rules) if rules else {}
        if attrs.get("linguist-vendored") == "true" or attrs.get("linguist-generated") == "true":
            continue
        if attrs.get("linguist-detectable") == "false":
            continue
        override_lang = attrs.get("linguist-language", "").strip()
        if override_lang:
            lang_name = override_lang
            if not include_data_langs and lang_name in STATS_EXCLUDED_LANGUAGES and attrs.get("linguist-detectable") != "true":
                continue
            totals[lang_name] = totals.get(lang_name, 0) + int(size)
            continue

        spec = detect_language(path, sample)
        if spec is None:
            continue
        if not include_data_langs and spec.name in STATS_EXCLUDED_LANGUAGES and attrs.get("linguist-detectable") != "true":
            continue
        totals[spec.name] = totals.get(spec.name, 0) + int(size)

    if not totals and not include_data_langs:
        # Fallback: include Markdown/JSON/YAML/TOML if repo has no other recognized code
        return compute_language_stats(file_list, include_data_langs=True, gitattributes=gitattributes)

    grand_total = sum(totals.values())
    if grand_total <= 0:
        return []

    result = []
    for name, byte_count in sorted(totals.items(), key=lambda kv: (-kv[1], kv[0])):
        spec = LANG_BY_NAME.get(name)
        pct = round((byte_count / grand_total) * 100.0, 1)
        result.append(
            {
                "name": spec.name if spec else name,
                "bytes": byte_count,
                "percent": pct,
                "color": spec.color if spec else _custom_lang_color(name),
                "is_achilles": spec.is_achilles if spec else False,
                "badge": spec.badge if spec else "",
            }
        )
    return result


# ---------------------------------------------------------------------------
# Zero-dependency syntax highlighter
# ---------------------------------------------------------------------------

_LANGUAGE_KEYWORDS: dict[str, frozenset[str]] = {
    "AUPL": frozenset(
        {
            "fn", "func", "let", "var", "const", "mut", "if", "else", "elif", "while",
            "for", "in", "return", "emit", "import", "export", "module", "struct",
            "enum", "match", "case", "break", "continue", "true", "false", "null",
            "bits", "stage", "bootstrap", "extern", "pub", "type", "as",
        }
    ),
    "Kestral": frozenset(
        {
            "fn", "let", "mut", "const", "if", "else", "while", "for", "in", "return",
            "struct", "trait", "impl", "enum", "match", "use", "mod", "pub", "async",
            "await", "spawn", "true", "false", "nil", "self", "type",
        }
    ),
    "SayLang": frozenset(
        {
            "say", "set", "to", "ask", "repeat", "times", "while", "if", "then", "else",
            "end", "define", "call", "return", "give", "add", "subtract", "multiply",
            "divide", "from", "by", "and", "or", "not", "true", "false", "with", "for",
            "each", "in", "list", "print",
        }
    ),
    "ACH-Cpp": frozenset(
        {
            "fn", "let", "var", "const", "class", "struct", "namespace", "template",
            "typename", "public", "private", "protected", "virtual", "override",
            "if", "else", "for", "while", "switch", "case", "return", "break",
            "continue", "import", "include", "using", "auto", "void", "int", "float",
            "double", "bool", "char", "str", "true", "false", "nullptr", "new", "delete",
        }
    ),
    "AchillesPY": frozenset(
        {
            "def", "fn", "class", "if", "elif", "else", "for", "while", "in", "return",
            "yield", "import", "from", "as", "with", "try", "except", "finally", "raise",
            "pass", "break", "continue", "and", "or", "not", "is", "lambda", "async",
            "await", "let", "const", "True", "False", "None", "self",
        }
    ),
    "FirePot": frozenset(
        {
            "pot", "brew", "heat", "pour", "ignite", "spark", "fn", "let", "var", "if",
            "else", "loop", "while", "for", "in", "return", "emit", "import", "from",
            "true", "false", "null", "match", "case", "break", "continue",
        }
    ),
    "AchillesPseudocode": frozenset(
        {
            "ALGORITHM", "BEGIN", "END", "FUNCTION", "PROCEDURE", "RETURN", "IF", "THEN",
            "ELSE", "ENDIF", "WHILE", "DO", "ENDWHILE", "FOR", "TO", "STEP", "ENDFOR",
            "REPEAT", "UNTIL", "SET", "LET", "INPUT", "OUTPUT", "PRINT", "READ", "WRITE",
            "AND", "OR", "NOT", "TRUE", "FALSE", "NULL", "CALL", "DECLARE", "ARRAY",
        }
    ),
    "DPL": frozenset(
        {
            "license", "policy", "version", "title", "author", "jurisdiction", "permit",
            "require", "forbid", "condition", "grant", "warranty", "liability", "notice",
            "attribution", "sharealike", "commercial", "modify", "distribute", "private",
            "patent", "trademark", "sublicense", "source", "true", "false", "none",
        }
    ),
    "AchSH": frozenset(
        {
            "if", "then", "else", "elif", "fi", "for", "in", "do", "done", "while",
            "case", "esac", "fn", "function", "let", "export", "local", "return",
            "exit", "echo", "print", "run", "pipe", "set", "unset", "source", "true", "false",
        }
    ),
    "KilnSH": frozenset(
        {
            "kiln", "bake", "fire", "task", "target", "step", "run", "env", "export",
            "if", "then", "else", "fi", "for", "in", "do", "done", "while", "fn",
            "return", "exit", "echo", "set", "depend", "needs", "true", "false",
        }
    ),
    "Python": frozenset(
        {
            "def", "class", "if", "elif", "else", "for", "while", "in", "return", "yield",
            "import", "from", "as", "with", "try", "except", "finally", "raise", "pass",
            "break", "continue", "and", "or", "not", "is", "lambda", "async", "await",
            "True", "False", "None", "global", "nonlocal", "assert", "del", "match", "case",
        }
    ),
    "C++": frozenset(
        {
            "int", "long", "short", "char", "float", "double", "void", "bool", "auto",
            "const", "constexpr", "static", "extern", "class", "struct", "enum", "union",
            "namespace", "using", "template", "typename", "public", "private", "protected",
            "virtual", "override", "if", "else", "for", "while", "do", "switch", "case",
            "default", "return", "break", "continue", "new", "delete", "try", "catch",
            "throw", "true", "false", "nullptr", "sizeof", "include", "define",
        }
    ),
    "C": frozenset(
        {
            "int", "long", "short", "char", "float", "double", "void", "unsigned", "signed",
            "const", "static", "extern", "struct", "enum", "union", "typedef", "if", "else",
            "for", "while", "do", "switch", "case", "default", "return", "break", "continue",
            "sizeof", "NULL", "include", "define",
        }
    ),
    "JavaScript": frozenset(
        {
            "function", "const", "let", "var", "if", "else", "for", "while", "do", "switch",
            "case", "default", "return", "break", "continue", "class", "extends", "new",
            "this", "super", "import", "export", "from", "async", "await", "try", "catch",
            "finally", "throw", "typeof", "instanceof", "true", "false", "null", "undefined",
        }
    ),
    "TypeScript": frozenset(
        {
            "function", "const", "let", "var", "if", "else", "for", "while", "do", "switch",
            "case", "default", "return", "break", "continue", "class", "extends", "implements",
            "interface", "type", "enum", "namespace", "new", "this", "super", "import",
            "export", "from", "async", "await", "try", "catch", "finally", "throw", "as",
            "readonly", "private", "public", "protected", "true", "false", "null", "undefined",
        }
    ),
    "Rust": frozenset(
        {
            "fn", "let", "mut", "const", "static", "struct", "enum", "trait", "impl", "mod",
            "pub", "use", "crate", "self", "super", "if", "else", "match", "loop", "while",
            "for", "in", "return", "break", "continue", "async", "await", "move", "ref",
            "where", "type", "unsafe", "extern", "true", "false",
        }
    ),
    "Go": frozenset(
        {
            "package", "import", "func", "var", "const", "type", "struct", "interface", "map",
            "chan", "if", "else", "for", "range", "switch", "case", "default", "select",
            "return", "break", "continue", "go", "defer", "true", "false", "nil",
        }
    ),
    "Shell": frozenset(
        {
            "if", "then", "else", "elif", "fi", "for", "in", "do", "done", "while", "until",
            "case", "esac", "function", "local", "export", "readonly", "return", "exit",
            "echo", "printf", "set", "unset", "shift", "source", "true", "false",
        }
    ),
    "Swift": frozenset(
        {
            "func", "let", "var", "class", "struct", "enum", "protocol", "extension", "init",
            "if", "else", "guard", "switch", "case", "default", "for", "in", "while", "repeat",
            "return", "break", "continue", "import", "public", "private", "internal", "async",
            "await", "try", "catch", "throw", "throws", "true", "false", "nil", "self",
        }
    ),
    "SQL": frozenset(
        {
            "SELECT", "FROM", "WHERE", "INSERT", "INTO", "VALUES", "UPDATE", "SET", "DELETE",
            "CREATE", "TABLE", "INDEX", "DROP", "ALTER", "JOIN", "LEFT", "RIGHT", "INNER",
            "ON", "GROUP", "BY", "ORDER", "LIMIT", "OFFSET", "AS", "AND", "OR", "NOT", "NULL",
            "PRIMARY", "KEY", "FOREIGN", "REFERENCES", "UNIQUE", "DEFAULT", "INTEGER", "TEXT",
        }
    ),
}

_TOKEN_RE = re.compile(
    r"""
    (?P<comment>\#[^\n]*|//[^\n]*|--[^\n]*|/\*[\s\S]*?\*/)
    | (?P<string>"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`)
    | (?P<number>\b(?:0x[0-9a-fA-F_]+|0b[01_]+|\d+(?:\.\d+)?)\b)
    | (?P<ident>\b[A-Za-z_][A-Za-z0-9_]*\b)
    """,
    re.VERBOSE,
)


def _highlight_line(line: str, lang_name: str) -> str:
    keywords = _LANGUAGE_KEYWORDS.get(lang_name, frozenset())
    case_insensitive = lang_name in {"SayLang", "AchillesPseudocode", "SQL", "DPL"}
    kw_cmp = {k.lower() for k in keywords} if case_insensitive else keywords

    out: list[str] = []
    pos = 0
    for m in _TOKEN_RE.finditer(line):
        if m.start() > pos:
            out.append(html.escape(line[pos : m.start()]))
        kind = m.lastgroup
        val = m.group()
        esc = html.escape(val)
        if kind == "comment":
            # Avoid treating `--` inside non-SQL unless it's a comment
            if val.startswith("--") and lang_name not in {"SQL", "AchillesPseudocode"}:
                out.append(esc)
            else:
                out.append(f'<span class="tok-com">{esc}</span>')
        elif kind == "string":
            out.append(f'<span class="tok-str">{esc}</span>')
        elif kind == "number":
            out.append(f'<span class="tok-num">{esc}</span>')
        elif kind == "ident":
            probe = val.lower() if case_insensitive else val
            if probe in kw_cmp:
                out.append(f'<span class="tok-kw">{esc}</span>')
            elif m.end() < len(line) and line[m.end() : m.end() + 1] == "(":
                out.append(f'<span class="tok-fn">{esc}</span>')
            elif val[0].isupper() and any(c.islower() for c in val[1:]):
                out.append(f'<span class="tok-type">{esc}</span>')
            else:
                out.append(esc)
        else:
            out.append(esc)
        pos = m.end()
    if pos < len(line):
        out.append(html.escape(line[pos:]))
    return "".join(out)


def highlight_code(code: str, lang: str | LanguageSpec | None = None) -> str:
    """Return HTML table with line numbers and syntax-highlighted lines."""
    if isinstance(lang, LanguageSpec):
        lang_name = lang.name
    elif isinstance(lang, str):
        lang_name = lang
    else:
        lang_name = ""

    lines = code.splitlines()
    if not lines:
        lines = [""]

    rows: list[str] = []
    for idx, line in enumerate(lines, start=1):
        highlighted = _highlight_line(line, lang_name) if lang_name else html.escape(line)
        rows.append(
            f'<tr id="L{idx}">'
            f'<td class="line-num"><a href="#L{idx}">{idx}</a></td>'
            f'<td class="line-code">{highlighted}</td>'
            f"</tr>"
        )
    return '<table class="code-table"><tbody>' + "".join(rows) + "</tbody></table>"


# ---------------------------------------------------------------------------
# DPL (Daniel Publishing Language) Licence Sidebar Parser
# ---------------------------------------------------------------------------


def parse_dpl_license(text: str, filename: str = "LICENSE.dpl") -> dict:
    """Parse a .dpl license/policy file into structured sidebar pills.

    Supports both brace blocks (`permit { commercial; modify }`), indented blocks
    (`permit:\n  - commercial`), and single-line directives (`permit commercial, modify`).
    """
    title = ""
    version = ""
    permits: list[str] = []
    requires: list[str] = []
    forbids: list[str] = []

    section_map = {
        "permit": permits,
        "permits": permits,
        "allow": permits,
        "require": requires,
        "requires": requires,
        "condition": requires,
        "forbid": forbids,
        "forbids": forbids,
        "prohibit": forbids,
        "deny": forbids,
    }

    current_section: str | None = None
    in_braces = False

    def _add_items(target: list[str], raw: str) -> None:
        cleaned = raw.strip().strip("{}").strip()
        if not cleaned:
            return
        for part in re.split(r"[,;]+", cleaned):
            item = part.strip().lstrip("-*•").strip().strip('"').strip("'")
            if item and item not in target:
                target.append(item)

    for raw_line in text.splitlines():
        line = re.sub(r"(#|//).*$", "", raw_line).strip()
        if not line:
            if not in_braces:
                current_section = None
            continue

        # Header metadata: license "Name" / policy "Name" / title: ... / version: ...
        m_title = re.match(r'^(?:license|policy|title)\s*[:=]?\s*"?([^"{}]+?)"?\s*\{?$', line, re.IGNORECASE)
        if m_title and not title:
            candidate = m_title.group(1).strip()
            if candidate and candidate.lower() not in section_map:
                title = candidate
                continue

        m_ver = re.match(r'^(?:version|ver)\s*[:=]?\s*"?([0-9A-Za-z._-]+)"?\s*;?$', line, re.IGNORECASE)
        if m_ver and not version:
            version = m_ver.group(1).strip()
            continue

        if line == "}":
            in_braces = False
            current_section = None
            continue

        m_sec = re.match(
            r"^(permits?|allows?|requires?|condition|forbids?|prohibit|deny)\b\s*[:=]?\s*(.*)$",
            line,
            re.IGNORECASE,
        )
        if m_sec:
            key = m_sec.group(1).lower()
            rest = m_sec.group(2).strip()
            current_section = key
            target = section_map[key]
            if "{" in rest:
                in_braces = "}" not in rest
                _add_items(target, rest)
                if "}" in rest:
                    current_section = None
            elif rest:
                _add_items(target, rest)
                if not rest.endswith(":"):
                    current_section = None
            continue

        if current_section and current_section in section_map:
            if "}" in line:
                _add_items(section_map[current_section], line.replace("}", ""))
                in_braces = False
                current_section = None
            else:
                _add_items(section_map[current_section], line)

    if not title:
        stem = os.path.splitext(os.path.basename(filename))[0]
        title = stem.upper() if stem.lower().startswith("dpl") else f"DPL ({stem})"

    return {
        "filename": filename,
        "title": title,
        "version": version,
        "permit": permits,
        "require": requires,
        "forbid": forbids,
    }


# ---------------------------------------------------------------------------
# Deterministic Offline Explain Panel for Achilles Languages
# ---------------------------------------------------------------------------


def explain_achilles_code(code: str, lang_name: str, filename: str = "") -> dict:
    """Deterministic offline AST/line explainer for Achilles language files.

    Works completely offline without requiring external compiler binaries.
    Returns `{"language": str, "filename": str, "summary": str, "symbols": list[str], "lines": list[dict]}`.
    """
    lines = code.splitlines()
    explanations: list[dict] = []
    symbols: list[str] = []
    imports: list[str] = []

    for idx, raw in enumerate(lines, start=1):
        stripped = raw.strip()
        if not stripped:
            continue

        note = ""
        kind = "statement"

        if stripped.startswith("#!") and idx == 1:
            kind = "shebang"
            note = f"Interpreter directive selecting `{stripped[2:].strip()}`."
        elif stripped.startswith("#") or stripped.startswith("//"):
            kind = "comment"
            note = "Comment documenting code intent."
        elif lang_name == "DPL":
            if re.match(r"^(license|policy|title)\b", stripped, re.IGNORECASE):
                kind = "header"
                note = f"Declares the DPL license/policy header: `{stripped}`."
            elif re.match(r"^version\b", stripped, re.IGNORECASE):
                kind = "metadata"
                note = f"Specifies the DPL policy version: `{stripped}`."
            elif re.match(r"^(permit|allow)\b", stripped, re.IGNORECASE):
                kind = "permit"
                note = f"Grants permitted rights: `{stripped}`."
            elif re.match(r"^(require|condition)\b", stripped, re.IGNORECASE):
                kind = "require"
                note = f"Imposes required obligations: `{stripped}`."
            elif re.match(r"^(forbid|prohibit|deny)\b", stripped, re.IGNORECASE):
                kind = "forbid"
                note = f"Explicitly forbids actions: `{stripped}`."
            else:
                kind = "clause"
                note = f"DPL clause item `{stripped}`."
        elif lang_name == "SayLang":
            m_say = re.match(r"^say\s+(.+)$", stripped, re.IGNORECASE)
            m_set = re.match(r"^set\s+(\w+)\s+to\s+(.+)$", stripped, re.IGNORECASE)
            m_rep = re.match(r"^repeat\s+(.+)$", stripped, re.IGNORECASE)
            m_def = re.match(r"^define\s+(\w+)(.*)$", stripped, re.IGNORECASE)
            if m_say:
                kind = "io"
                note = f"Outputs `{m_say.group(1)}` to standard output."
            elif m_set:
                kind = "binding"
                symbols.append(m_set.group(1))
                note = f"Binds variable `{m_set.group(1)}` to `{m_set.group(2)}`."
            elif m_rep:
                kind = "loop"
                note = f"Repeats block `{m_rep.group(1)}`."
            elif m_def:
                kind = "function"
                symbols.append(m_def.group(1))
                note = f"Defines SayLang routine `{m_def.group(1)}`."
            elif re.match(r"^if\b", stripped, re.IGNORECASE):
                kind = "branch"
                note = f"Conditional branch `{stripped}`."
            elif stripped.lower() == "end":
                kind = "block"
                note = "Closes the current SayLang block."
            else:
                note = f"Executes SayLang statement `{stripped}`."
        elif lang_name == "AchillesPseudocode":
            up = stripped.upper()
            if up.startswith("ALGORITHM") or up.startswith("FUNCTION") or up.startswith("PROCEDURE"):
                kind = "function"
                parts = stripped.split()
                if len(parts) > 1:
                    symbols.append(parts[1].split("(")[0])
                note = f"Begins pseudocode unit `{stripped}`."
            elif up.startswith(("SET ", "LET ", "DECLARE ")):
                kind = "binding"
                note = f"Assigns or declares state: `{stripped}`."
            elif up.startswith(("INPUT ", "READ ")):
                kind = "io"
                note = f"Reads input value: `{stripped}`."
            elif up.startswith(("OUTPUT ", "PRINT ", "WRITE ")):
                kind = "io"
                note = f"Emits output: `{stripped}`."
            elif up.startswith(("IF ", "ELSE", "ENDIF")):
                kind = "branch"
                note = f"Conditional control flow: `{stripped}`."
            elif up.startswith(("FOR ", "WHILE ", "REPEAT", "UNTIL", "ENDFOR", "ENDWHILE")):
                kind = "loop"
                note = f"Iterative loop construct: `{stripped}`."
            elif up.startswith("RETURN"):
                kind = "return"
                note = f"Returns result from routine: `{stripped}`."
            else:
                note = f"Pseudocode step `{stripped}`."
        else:
            # General Achilles family: AUPL, Kestral, ACH-Cpp, AchillesPY, FirePot, AchSH, KilnSH
            m_fn = re.match(
                r"^(?:pub\s+|async\s+)?(?:fn|func|def|function|pot|brew|task|target)\s+([A-Za-z_]\w*)",
                stripped,
            )
            m_imp = re.match(r"^(?:import|use|include|from|source)\s+(.+)$", stripped)
            m_let = re.match(r"^(?:let|var|const|mut|export|local|set)\s+([A-Za-z_]\w*)\s*(?:[:=]\s*(.+))?", stripped)
            m_type = re.match(r"^(?:pub\s+)?(?:struct|class|enum|trait|module|namespace)\s+([A-Za-z_]\w*)", stripped)

            if m_fn:
                kind = "function"
                symbols.append(m_fn.group(1))
                note = f"Defines {lang_name} callable/target `{m_fn.group(1)}`."
            elif m_type:
                kind = "type"
                symbols.append(m_type.group(1))
                note = f"Declares {lang_name} type/container `{m_type.group(1)}`."
            elif m_imp:
                kind = "import"
                imports.append(m_imp.group(1).strip(";"))
                note = f"Imports module or dependency `{m_imp.group(1).strip(';')}`."
            elif m_let:
                kind = "binding"
                symbols.append(m_let.group(1))
                val_desc = f" initialized to `{m_let.group(2)}`" if m_let.group(2) else ""
                note = f"Declares binding `{m_let.group(1)}`{val_desc}."
            elif re.match(r"^(?:if|elif|else|match|case|switch)\b", stripped):
                kind = "branch"
                note = f"Branches execution on `{stripped}`."
            elif re.match(r"^(?:for|while|loop)\b", stripped):
                kind = "loop"
                note = f"Iterates with `{stripped}`."
            elif re.match(r"^(?:return|emit|yield|pour)\b", stripped):
                kind = "return"
                note = f"Produces/returns output via `{stripped}`."
            elif stripped in ("{", "}", "end", "fi", "done"):
                kind = "block"
                note = "Block delimiter."
            else:
                note = f"Executes {lang_name} expression `{stripped[:80]}`."

        explanations.append({"line": idx, "kind": kind, "code": stripped, "explanation": note})

    summary_parts = [f"{lang_name} source file"]
    if filename:
        summary_parts[0] = f"`{os.path.basename(filename)}` ({lang_name})"
    summary_parts.append(f"{len(lines)} lines")
    if symbols:
        uniq_syms = list(dict.fromkeys(symbols))[:8]
        summary_parts.append(f"defines {', '.join(uniq_syms)}")
    if imports:
        summary_parts.append(f"imports {len(imports)} module(s)")

    return {
        "language": lang_name,
        "filename": filename,
        "summary": " — ".join(summary_parts) + ".",
        "symbols": list(dict.fromkeys(symbols)),
        "imports": imports,
        "lines": explanations[:200],
    }
