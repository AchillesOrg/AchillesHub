"""Git repository operations and Git Smart HTTP backend bridge."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any

from .languages import compute_language_stats, parse_dpl_license, should_ignore_path

VALID_NAME_RE = re.compile(r"^[A-Za-z0-9.][A-Za-z0-9._-]{0,99}$")


def validate_slug(value: str, label: str = "name") -> str:
    val = value.strip()
    if not VALID_NAME_RE.match(val) or val in (".", "..") or ".." in val or val.endswith(".git"):
        raise ValueError(f"Invalid {label}: {value!r}")
    return val


def repos_root(data_dir: str) -> str:
    path = os.path.join(os.path.abspath(data_dir), "repos")
    os.makedirs(path, exist_ok=True)
    return path


def repo_disk_path(data_dir: str, owner: str, name: str) -> str:
    root = repos_root(data_dir)
    # Match existing case on disk if present (helpful on case-sensitive FS)
    candidate = os.path.join(root, owner, f"{name}.git")
    if os.path.isdir(candidate):
        return candidate
    if os.path.isdir(root):
        for entry in os.listdir(root):
            if entry.lower() == owner.lower():
                owner_dir = os.path.join(root, entry)
                if os.path.isdir(owner_dir):
                    for r in os.listdir(owner_dir):
                        if r.lower() == f"{name}.git".lower():
                            return os.path.join(owner_dir, r)
    return candidate


@lru_cache(maxsize=1)
def get_git_http_backend_path() -> str:
    proc = subprocess.run(
        ["git", "--exec-path"],
        capture_output=True,
        text=True,
        check=True,
    )
    exec_path = proc.stdout.strip()
    backend = os.path.join(exec_path, "git-http-backend")
    if not os.path.isfile(backend):
        raise RuntimeError(f"git-http-backend not found at {backend}")
    return backend


def _run_git(repo_path: str, args: list[str], check: bool = False) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "--git-dir", repo_path, *args],
        capture_output=True,
        check=check,
    )


def create_bare_repo(data_dir: str, owner: str, name: str, default_branch: str = "main") -> str:
    owner = validate_slug(owner, "owner")
    name = validate_slug(name, "repository name")
    path = os.path.join(repos_root(data_dir), owner, f"{name}.git")
    if os.path.exists(path):
        raise FileExistsError(f"Repository already exists on disk: {owner}/{name}")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    subprocess.run(
        ["git", "init", "--bare", "-b", default_branch, path],
        capture_output=True,
        check=True,
    )
    _run_git(path, ["config", "http.receivepack", "true"], check=True)
    _run_git(path, ["config", "http.uploadpack", "true"], check=True)
    return path


def import_from_url(data_dir: str, owner: str, name: str, url: str) -> tuple[str, str]:
    """Clone a remote Git repository as a bare repo. Returns `(repo_path, default_branch)`."""
    owner = validate_slug(owner, "owner")
    name = validate_slug(name, "repository name")
    url = url.strip()
    if not url:
        raise ValueError("Source URL is required")
    path = os.path.join(repos_root(data_dir), owner, f"{name}.git")
    if os.path.exists(path):
        raise FileExistsError(f"Repository already exists on disk: {owner}/{name}")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    proc = subprocess.run(
        ["git", "clone", "--bare", url, path],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        shutil.rmtree(path, ignore_errors=True)
        raise RuntimeError(f"git clone failed: {proc.stderr.strip() or proc.stdout.strip()}")
    _run_git(path, ["config", "http.receivepack", "true"], check=True)
    _run_git(path, ["config", "http.uploadpack", "true"], check=True)
    default_branch = get_default_branch(path) or "main"
    return path, default_branch


def run_git_http_backend(
    data_dir: str,
    method: str,
    path_info: str,
    query_string: str,
    content_type: str,
    body: bytes,
    remote_user: str = "",
) -> tuple[int, list[tuple[str, str]], bytes]:
    """Delegate a Git Smart HTTP request to `git-http-backend` via CGI."""
    backend = get_git_http_backend_path()
    env = os.environ.copy()
    env.update(
        {
            "GIT_PROJECT_ROOT": repos_root(data_dir),
            "GIT_HTTP_EXPORT_ALL": "1",
            "PATH_INFO": path_info,
            "QUERY_STRING": query_string,
            "REQUEST_METHOD": method,
            "CONTENT_TYPE": content_type or "",
            "CONTENT_LENGTH": str(len(body)),
            "REMOTE_USER": remote_user or "",
            "REMOTE_ADDR": "127.0.0.1",
            "SERVER_PROTOCOL": "HTTP/1.1",
        }
    )

    proc = subprocess.run(
        [backend],
        input=body,
        capture_output=True,
        env=env,
    )
    raw = proc.stdout
    sep = b"\r\n\r\n"
    idx = raw.find(sep)
    if idx == -1:
        sep = b"\n\n"
        idx = raw.find(sep)
    if idx == -1:
        err = proc.stderr.decode("utf-8", errors="replace")
        return 500, [("Content-Type", "text/plain")], f"git-http-backend error: {err}".encode("utf-8")

    header_bytes = raw[:idx]
    body_bytes = raw[idx + len(sep) :]

    status_code = 200
    headers: list[tuple[str, str]] = []
    for line in header_bytes.decode("iso-8859-1").splitlines():
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k = k.strip()
        v = v.strip()
        if k.lower() == "status":
            try:
                status_code = int(v.split()[0])
            except Exception:
                status_code = 200
        else:
            headers.append((k, v))

    return status_code, headers, body_bytes


def is_empty_repo(repo_path: str) -> bool:
    if not os.path.isdir(repo_path):
        return True
    proc = _run_git(repo_path, ["rev-parse", "--verify", "HEAD"])
    if proc.returncode == 0:
        return False
    return len(list_branches(repo_path)) == 0


def list_branches(repo_path: str) -> list[str]:
    if not os.path.isdir(repo_path):
        return []
    proc = _run_git(repo_path, ["for-each-ref", "--format=%(refname:short)", "refs/heads/"])
    if proc.returncode != 0:
        return []
    return [line.strip() for line in proc.stdout.decode("utf-8", errors="replace").splitlines() if line.strip()]


def list_tags(repo_path: str) -> list[str]:
    if not os.path.isdir(repo_path):
        return []
    proc = _run_git(repo_path, ["for-each-ref", "--sort=-creatordate", "--format=%(refname:short)", "refs/tags/"])
    if proc.returncode != 0:
        return []
    return [line.strip() for line in proc.stdout.decode("utf-8", errors="replace").splitlines() if line.strip()]


def get_default_branch(repo_path: str) -> str:
    if not os.path.isdir(repo_path):
        return "main"
    branches = list_branches(repo_path)
    proc = _run_git(repo_path, ["symbolic-ref", "--short", "HEAD"])
    if proc.returncode == 0:
        head = proc.stdout.decode("utf-8", errors="replace").strip()
        if head in branches or not branches:
            return head
    if "main" in branches:
        return "main"
    if "master" in branches:
        return "master"
    return branches[0] if branches else "main"


def resolve_ref(repo_path: str, ref: str) -> str | None:
    if not ref:
        return None
    proc = _run_git(repo_path, ["rev-parse", "--verify", f"{ref}^{{commit}}"])
    if proc.returncode != 0:
        return None
    return proc.stdout.decode("utf-8", errors="replace").strip()


def list_tree(repo_path: str, ref: str, subpath: str = "") -> list[dict[str, Any]]:
    """List directory entries at `ref:subpath`."""
    clean_sub = subpath.strip("/")
    spec = f"{ref}:{clean_sub}" if clean_sub else ref
    proc = _run_git(repo_path, ["ls-tree", "-l", spec])
    if proc.returncode != 0:
        return []
    entries: list[dict[str, Any]] = []
    for line in proc.stdout.decode("utf-8", errors="replace").splitlines():
        if "\t" not in line:
            continue
        meta, name = line.split("\t", 1)
        parts = meta.split()
        if len(parts) < 4:
            continue
        mode, obj_type, sha, size_s = parts[0], parts[1], parts[2], parts[3]
        size = int(size_s) if size_s.isdigit() else 0
        full_path = f"{clean_sub}/{name}" if clean_sub else name
        entries.append(
            {
                "mode": mode,
                "type": obj_type,
                "sha": sha,
                "size": size,
                "name": name,
                "path": full_path,
            }
        )
    entries.sort(key=lambda e: (0 if e["type"] == "tree" else 1, e["name"].lower()))
    return entries


def read_blob(repo_path: str, ref: str, filepath: str) -> bytes | None:
    clean_path = filepath.strip("/")
    if not clean_path:
        return None
    proc = _run_git(repo_path, ["show", f"{ref}:{clean_path}"])
    if proc.returncode != 0:
        return None
    return proc.stdout


def list_commits(repo_path: str, ref: str, limit: int = 30, filepath: str = "") -> list[dict[str, Any]]:
    fmt = "%H%x1f%h%x1f%an%x1f%ae%x1f%aI%x1f%s"
    args = ["log", f"-n{limit}", f"--format={fmt}", ref]
    if filepath and filepath.strip():
        args.extend(["--", filepath.strip().lstrip("/")])
    proc = _run_git(repo_path, args)
    if proc.returncode != 0:
        return []
    commits: list[dict[str, Any]] = []
    for line in proc.stdout.decode("utf-8", errors="replace").splitlines():
        parts = line.split("\x1f")
        if len(parts) != 6:
            continue
        commits.append(
            {
                "sha": parts[0],
                "short_sha": parts[1],
                "author": parts[2],
                "email": parts[3],
                "date": parts[4],
                "subject": parts[5],
            }
        )
    return commits


def collect_commit_dates(
    repo_path: str,
    since_date: str,
    author_patterns: list[str] | None = None,
    seen_shas: set[str] | None = None,
) -> dict[str, int]:
    """Return a {YYYY-MM-DD: count} map of commits in `repo_path` on or after `since_date`.

    Deduplicates commits by SHA (within this call and across calls if `seen_shas` is supplied).
    If `author_patterns` is provided, only commits whose author name or email matches any pattern
    case-insensitively are counted.
    """
    if not os.path.isdir(repo_path) or is_empty_repo(repo_path):
        return {}
    ref = get_default_branch(repo_path) or "HEAD"
    proc = _run_git(repo_path, ["log", ref, "--no-merges", f"--since={since_date}", "--format=%H%x1f%as%x1f%an%x1f%ae"])
    if proc.returncode != 0:
        return {}
    patterns = [p.strip().lower() for p in (author_patterns or []) if p and p.strip()]
    local_seen = seen_shas if seen_shas is not None else set()
    counts: dict[str, int] = {}
    for line in proc.stdout.decode("utf-8", errors="replace").splitlines():
        parts = line.split("\x1f")
        if len(parts) < 2:
            continue
        sha = parts[0].strip()
        d = parts[1].strip()
        if not sha or sha in local_seen:
            continue
        if len(d) != 10 or d[4] != "-" or d[7] != "-":
            continue
        if patterns:
            an = parts[2].strip().lower() if len(parts) > 2 else ""
            ae = parts[3].strip().lower() if len(parts) > 3 else ""
            matched = False
            for pat in patterns:
                if len(pat) == 1:
                    if an == pat or ae == pat:
                        matched = True
                        break
                elif pat in an or pat in ae:
                    matched = True
                    break
            if not matched:
                continue
        local_seen.add(sha)
        counts[d] = counts.get(d, 0) + 1
    return counts


def get_commit_detail(repo_path: str, sha: str) -> dict[str, Any] | None:
    fmt = "%H%x1f%h%x1f%an%x1f%ae%x1f%aI%x1f%P%x1f%s%x1f%b"
    proc = _run_git(repo_path, ["show", "--no-patch", f"--format={fmt}", sha])
    if proc.returncode != 0:
        return None
    parts = proc.stdout.decode("utf-8", errors="replace").split("\x1f", 7)
    if len(parts) < 7:
        return None
    diff_proc = _run_git(repo_path, ["show", "--format=", "--patch", "--stat", sha])
    diff_text = diff_proc.stdout.decode("utf-8", errors="replace") if diff_proc.returncode == 0 else ""
    return {
        "sha": parts[0],
        "short_sha": parts[1],
        "author": parts[2],
        "email": parts[3],
        "date": parts[4],
        "parents": parts[5].split() if parts[5].strip() else [],
        "subject": parts[6].strip(),
        "body": parts[7].strip() if len(parts) > 7 else "",
        "diff": diff_text,
    }


def compare_branches(repo_path: str, base_ref: str, head_ref: str) -> dict[str, Any]:
    """Return commits and unified diff between `base_ref` and `head_ref`."""
    fmt = "%H%x1f%h%x1f%an%x1f%aI%x1f%s"
    log_proc = _run_git(repo_path, ["log", f"--format={fmt}", f"{base_ref}..{head_ref}"])
    commits: list[dict[str, str]] = []
    if log_proc.returncode == 0:
        for line in log_proc.stdout.decode("utf-8", errors="replace").splitlines():
            parts = line.split("\x1f")
            if len(parts) == 5:
                commits.append(
                    {
                        "sha": parts[0],
                        "short_sha": parts[1],
                        "author": parts[2],
                        "date": parts[3],
                        "subject": parts[4],
                    }
                )
    diff_proc = _run_git(repo_path, ["diff", f"{base_ref}...{head_ref}"])
    diff_text = diff_proc.stdout.decode("utf-8", errors="replace") if diff_proc.returncode == 0 else ""

    mergeable: bool | None = None
    merge_status = "unknown"
    if base_ref == head_ref:
        mergeable = True
        merge_status = "clean"
    else:
        base_sha = resolve_ref(repo_path, base_ref)
        head_sha = resolve_ref(repo_path, head_ref)
        if base_sha and head_sha:
            mt = _run_git(repo_path, ["merge-tree", "--write-tree", base_sha, head_sha])
            if mt.returncode == 0:
                mergeable = True
                merge_status = "clean"
            elif mt.returncode == 1:
                mergeable = False
                merge_status = "conflict"

    return {
        "commits": commits,
        "diff": diff_text,
        "mergeable": mergeable,
        "merge_status": merge_status,
    }


def merge_pr_branches(
    repo_path: str,
    base_branch: str,
    head_branch: str,
    author_name: str,
    author_email: str,
    message: str,
) -> tuple[bool, str]:
    """Merge `head_branch` into `base_branch` inside a bare repository using a temp clone."""
    with tempfile.TemporaryDirectory(prefix="achilleshub-merge-") as tmp:
        clone = subprocess.run(
            ["git", "clone", "-b", base_branch, repo_path, tmp],
            capture_output=True,
            text=True,
        )
        if clone.returncode != 0:
            return False, f"Failed to checkout base branch {base_branch}: {clone.stderr.strip()}"

        env = os.environ.copy()
        env.update(
            {
                "GIT_AUTHOR_NAME": author_name,
                "GIT_AUTHOR_EMAIL": author_email,
                "GIT_COMMITTER_NAME": author_name,
                "GIT_COMMITTER_EMAIL": author_email,
            }
        )
        merge = subprocess.run(
            ["git", "-C", tmp, "merge", "--no-ff", "-m", message, f"origin/{head_branch}"],
            capture_output=True,
            text=True,
            env=env,
        )
        if merge.returncode != 0:
            return False, f"Merge conflict or error: {merge.stderr.strip() or merge.stdout.strip()}"

        push = subprocess.run(
            ["git", "-C", tmp, "push", "origin", base_branch],
            capture_output=True,
            text=True,
            env=env,
        )
        if push.returncode != 0:
            return False, f"Push merged result failed: {push.stderr.strip()}"

    return True, f"Merged {head_branch} into {base_branch}."


def compute_repo_languages(repo_path: str, ref: str) -> list[dict[str, Any]]:
    """Compute accurate byte-weighted language stats across a Git tree."""
    proc = _run_git(repo_path, ["ls-tree", "-r", "-l", ref])
    if proc.returncode != 0:
        return []

    files: list[tuple[str, int, bytes | None]] = []
    gitattributes_text = ""
    for line in proc.stdout.decode("utf-8", errors="replace").splitlines():
        if "\t" not in line:
            continue
        meta, path = line.split("\t", 1)
        parts = meta.split()
        if len(parts) < 4 or parts[1] != "blob":
            continue
        sha = parts[2]
        size = int(parts[3]) if parts[3].isdigit() else 0
        if path == ".gitattributes" and size > 0:
            ga_proc = _run_git(repo_path, ["cat-file", "blob", sha])
            if ga_proc.returncode == 0:
                gitattributes_text = ga_proc.stdout[:16384].decode("utf-8", errors="replace")
            continue
        if should_ignore_path(path):
            continue
        if size <= 0:
            continue

        # Read content sample only for ambiguous extensions (.pl, .ksh) or extensionless files
        _, ext = os.path.splitext(path)
        sample: bytes | None = None
        if ext.lower() in (".pl", ".ksh", ""):
            blob_proc = _run_git(repo_path, ["cat-file", "blob", sha])
            if blob_proc.returncode == 0:
                sample = blob_proc.stdout[:8192]
        files.append((path, size, sample))

    return compute_language_stats(files, gitattributes=gitattributes_text)


def _detect_text_license(text: str, filename: str) -> dict[str, Any]:
    """Detect Daniel Public License, standard SPDX licenses, or a custom license from a LICENSE file."""
    low = text.lower()
    head_lines = [ln.strip().lstrip("#").strip() for ln in text.splitlines() if ln.strip()]
    first_line = head_lines[0][:80] if head_lines else filename

    if "daniel public license" in low or "daniel public licence" in low:
        m_ver = re.search(r"(?:version|v)\s*([0-9]+(?:\.[0-9]+)*)", text, re.IGNORECASE)
        return {
            "kind": "license",
            "title": "Daniel Public License",
            "version": m_ver.group(1) if m_ver else "",
            "filename": filename,
            "permit": ["use", "modify", "distribute"],
            "require": ["attribution"],
            "forbid": [],
        }
    if "permission is hereby granted, free of charge" in low and "mit license" in low or ("mit license" in first_line.lower()):
        return {"kind": "license", "title": "MIT License", "version": "", "filename": filename, "permit": ["use", "modify", "distribute", "sublicense"], "require": ["attribution"], "forbid": []}
    if "apache license" in low and "version 2.0" in low:
        return {"kind": "license", "title": "Apache License 2.0", "version": "2.0", "filename": filename, "permit": ["use", "modify", "distribute", "patent_use"], "require": ["attribution", "state_changes"], "forbid": ["trademark_use"]}
    if "gnu general public license" in low and "version 3" in low:
        return {"kind": "license", "title": "GNU GPL v3.0", "version": "3.0", "filename": filename, "permit": ["use", "modify", "distribute"], "require": ["attribution", "source_disclosure"], "forbid": ["proprietary_derivatives"]}
    if "gnu general public license" in low and "version 2" in low:
        return {"kind": "license", "title": "GNU GPL v2.0", "version": "2.0", "filename": filename, "permit": ["use", "modify", "distribute"], "require": ["attribution", "source_disclosure"], "forbid": ["proprietary_derivatives"]}
    if "redistribution and use in source and binary forms" in low:
        title = "BSD 3-Clause License" if "neither the name" in low else "BSD 2-Clause License"
        return {"kind": "license", "title": title, "version": "", "filename": filename, "permit": ["use", "modify", "distribute"], "require": ["attribution"], "forbid": []}
    if "mozilla public license" in low and "2.0" in low:
        return {"kind": "license", "title": "Mozilla Public License 2.0", "version": "2.0", "filename": filename, "permit": ["use", "modify", "distribute"], "require": ["source_disclosure"], "forbid": []}
    if "this is free and unencumbered software released into the public domain" in low or "unlicense" in first_line.lower():
        return {"kind": "license", "title": "The Unlicense", "version": "", "filename": filename, "permit": ["use", "modify", "distribute"], "require": [], "forbid": []}
    if "isc license" in low:
        return {"kind": "license", "title": "ISC License", "version": "", "filename": filename, "permit": ["use", "modify", "distribute"], "require": ["attribution"], "forbid": []}
    # Custom license: use first clean heading/title line
    title = first_line if (first_line and len(first_line) >= 3) else "Custom License"
    return {"kind": "license", "title": title, "version": "", "filename": filename, "permit": [], "require": [], "forbid": []}


def find_dpl_license(repo_path: str, ref: str) -> dict[str, Any] | None:
    """Detect a `.dpl` license file or standard/custom LICENSE file in the repository root."""
    entries = list_tree(repo_path, ref, "")
    dpl_files = [e for e in entries if e["type"] == "blob" and e["name"].lower().endswith(".dpl")]
    if dpl_files:
        dpl_files.sort(
            key=lambda e: (
                0 if e["name"].lower() == "license.dpl" else 1 if e["name"].lower().startswith("dpl") else 2,
                e["name"].lower(),
            )
        )
        chosen = dpl_files[0]
        raw = read_blob(repo_path, ref, chosen["path"])
        if raw is not None:
            parsed = parse_dpl_license(raw.decode("utf-8", errors="replace"), filename=chosen["name"])
            if parsed:
                return parsed

    lic_names = ("license", "license.md", "license.txt", "licence", "licence.md", "licence.txt", "copying", "copying.md", "copying.txt")
    lic_files = [e for e in entries if e["type"] == "blob" and e["name"].lower() in lic_names]
    if not lic_files:
        return None
    lic_files.sort(key=lambda e: lic_names.index(e["name"].lower()))
    chosen = lic_files[0]
    raw = read_blob(repo_path, ref, chosen["path"])
    if raw is None:
        return None
    return _detect_text_license(raw.decode("utf-8", errors="replace"), chosen["name"])


def find_readme(repo_path: str, ref: str, subpath: str = "") -> tuple[str, str] | None:
    """Find and read a README file in the given tree directory."""
    entries = list_tree(repo_path, ref, subpath)
    candidates = [
        e for e in entries if e["type"] == "blob" and e["name"].lower() in ("readme.md", "readme.markdown", "readme.txt", "readme")
    ]
    if not candidates:
        return None
    candidates.sort(key=lambda e: 0 if e["name"].lower().endswith(".md") else 1)
    chosen = candidates[0]
    raw = read_blob(repo_path, ref, chosen["path"])
    if raw is None:
        return None
    return chosen["name"], raw.decode("utf-8", errors="replace")


def rename_owner_repos_dir(data_dir: str, old_owner: str, new_owner: str) -> None:
    """Move all bare repositories on disk from data/repos/<old_owner> to data/repos/<new_owner>."""
    if not old_owner or not new_owner or old_owner == new_owner:
        return
    base = os.path.join(os.path.abspath(data_dir), "repos")
    old_dir = os.path.join(base, old_owner)
    new_dir = os.path.join(base, new_owner)
    if not os.path.isdir(old_dir):
        return
    # Handle case-only rename on case-insensitive filesystems (macOS) via a temporary hop
    if old_owner.lower() == new_owner.lower():
        tmp_dir = os.path.join(base, f".{old_owner}.rename-{os.getpid()}")
        os.rename(old_dir, tmp_dir)
        os.rename(tmp_dir, new_dir)
        return
    if not os.path.exists(new_dir):
        os.makedirs(base, exist_ok=True)
        shutil.move(old_dir, new_dir)
        return
    for entry in os.listdir(old_dir):
        src = os.path.join(old_dir, entry)
        dst = os.path.join(new_dir, entry)
        if not os.path.exists(dst):
            shutil.move(src, dst)
    try:
        os.rmdir(old_dir)
    except OSError:
        pass


def delete_bare_repo(data_dir: str, owner: str, name: str) -> None:
    """Remove a bare repository directory from disk if it exists."""
    path = repo_disk_path(data_dir, owner, name)
    root = os.path.abspath(repos_root(data_dir))
    abs_path = os.path.abspath(path)
    if not abs_path.startswith(root + os.sep):
        raise ValueError("Refusing to delete path outside repos root")
    if os.path.isdir(abs_path):
        shutil.rmtree(abs_path)


def fork_bare_repo(
    data_dir: str,
    src_owner: str,
    src_name: str,
    dst_owner: str,
    dst_name: str,
) -> tuple[str, str]:
    """Clone an existing bare repo into a new owner/name bare repo. Returns `(dst_path, default_branch)`."""
    src_path = repo_disk_path(data_dir, src_owner, src_name)
    if not os.path.isdir(src_path):
        raise FileNotFoundError(f"Source repository not found on disk: {src_owner}/{src_name}")
    dst_owner = validate_slug(dst_owner, "owner")
    dst_name = validate_slug(dst_name, "repository name")
    dst_path = os.path.join(repos_root(data_dir), dst_owner, f"{dst_name}.git")
    if os.path.exists(dst_path):
        raise FileExistsError(f"Repository already exists on disk: {dst_owner}/{dst_name}")
    os.makedirs(os.path.dirname(dst_path), exist_ok=True)
    if is_empty_repo(src_path):
        create_bare_repo(data_dir, dst_owner, dst_name, default_branch=get_default_branch(src_path))
        return dst_path, get_default_branch(src_path)
    proc = subprocess.run(
        ["git", "clone", "--bare", src_path, dst_path],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        shutil.rmtree(dst_path, ignore_errors=True)
        raise RuntimeError(f"Fork failed: {proc.stderr.strip() or proc.stdout.strip()}")
    _run_git(dst_path, ["config", "http.receivepack", "true"], check=True)
    _run_git(dst_path, ["config", "http.uploadpack", "true"], check=True)
    return dst_path, get_default_branch(dst_path) or "main"


def set_default_branch(repo_path: str, branch: str) -> bool:
    """Update HEAD symbolic-ref of a bare repository to point to `branch`."""
    if not os.path.isdir(repo_path) or not branch:
        return False
    proc = _run_git(repo_path, ["symbolic-ref", "HEAD", f"refs/heads/{branch}"])
    return proc.returncode == 0


def archive_repo(repo_path: str, ref: str, fmt: str = "tar.gz", prefix: str = "") -> bytes | None:
    """Export a repository ref as a tar.gz or zip archive via `git archive`."""
    if not os.path.isdir(repo_path) or not resolve_ref(repo_path, ref):
        return None
    if fmt not in ("tar.gz", "zip"):
        raise ValueError(f"Unsupported archive format: {fmt}")
    args = ["archive", f"--format={fmt}"]
    if prefix:
        clean_prefix = prefix.rstrip("/") + "/"
        args.append(f"--prefix={clean_prefix}")
    args.append(ref)
    proc = _run_git(repo_path, args)
    if proc.returncode != 0:
        return None
    return proc.stdout


def list_tags_detailed(repo_path: str) -> list[dict[str, Any]]:
    """List tags sorted newest-first with commit SHA, date, and subject."""
    if not os.path.isdir(repo_path):
        return []
    fmt = "%(refname:short)%00%(if)%(*objectname)%(then)%(*objectname)%(else)%(objectname)%(end)%00%(creatordate:iso-strict)%00%(subject)"
    proc = _run_git(repo_path, ["for-each-ref", "--sort=-creatordate", f"--format={fmt}", "refs/tags/"])
    if proc.returncode != 0:
        return []
    tags: list[dict[str, Any]] = []
    for line in proc.stdout.decode("utf-8", errors="replace").splitlines():
        parts = line.split("\x00")
        if len(parts) < 4:
            continue
        name, sha, date_str, subject = parts[0], parts[1], parts[2], parts[3]
        if not name:
            continue
        tags.append(
            {
                "name": name,
                "sha": sha,
                "short_sha": sha[:7] if sha else "",
                "date": date_str,
                "subject": subject.strip(),
            }
        )
    return tags


def grep_repo(repo_path: str, ref: str, query: str, max_matches: int = 40) -> list[dict[str, Any]]:
    """Search file contents inside a bare repository at `ref` using `git grep`."""
    q = query.strip()
    if not q or not os.path.isdir(repo_path) or not resolve_ref(repo_path, ref):
        return []
    proc = _run_git(
        repo_path,
        ["grep", "-n", "-i", "-I", "--fixed-strings", "-e", q, ref],
    )
    if proc.returncode not in (0, 1):
        return []
    matches: list[dict[str, Any]] = []
    prefix = f"{ref}:"
    for line in proc.stdout.decode("utf-8", errors="replace").splitlines():
        if len(matches) >= max_matches:
            break
        if line.startswith(prefix):
            rest = line[len(prefix) :]
        else:
            rest = line
        # Format: <path>:<lineno>:<text>
        first = rest.find(":")
        if first == -1:
            continue
        second = rest.find(":", first + 1)
        if second == -1:
            continue
        filepath = rest[:first]
        lineno_s = rest[first + 1 : second]
        snippet = rest[second + 1 :]
        if not lineno_s.isdigit():
            continue
        matches.append(
            {
                "path": filepath,
                "line": int(lineno_s),
                "text": snippet[:240],
            }
        )
    return matches


def sanitize_repo_filepath(filepath: str) -> str:
    """Validate and normalize a repository-relative file path for web commits."""
    clean = filepath.strip().replace("\\", "/").strip("/")
    if not clean:
        raise ValueError("File path cannot be empty.")
    parts = clean.split("/")
    for seg in parts:
        if not seg or seg in (".", "..", ".git"):
            raise ValueError(f"Invalid path segment: {seg!r}")
    return "/".join(parts)


def commit_file_to_bare_repo(
    repo_path: str,
    branch: str,
    filepath: str,
    content_bytes: bytes,
    message: str,
    author_name: str,
    author_email: str,
) -> tuple[bool, str]:
    """Create or update a file directly inside a bare repository using Git plumbing (no working tree)."""
    if not os.path.isdir(repo_path):
        return False, "Repository does not exist on disk."
    try:
        clean_path = sanitize_repo_filepath(filepath)
    except ValueError as exc:
        return False, str(exc)

    branch = branch.strip() or "main"
    commit_msg = message.strip() or f"Update {clean_path}"

    # 1. Write blob object into bare repo
    hash_proc = subprocess.run(
        ["git", "--git-dir", repo_path, "hash-object", "-w", "--stdin"],
        input=content_bytes,
        capture_output=True,
    )
    if hash_proc.returncode != 0:
        return False, f"hash-object failed: {hash_proc.stderr.decode('utf-8', errors='replace').strip()}"
    blob_sha = hash_proc.stdout.decode("utf-8", errors="replace").strip()

    # 2. Check existing parent commit on branch
    parent_proc = _run_git(repo_path, ["rev-parse", "--verify", f"refs/heads/{branch}"])
    parent_sha = parent_proc.stdout.decode("utf-8", errors="replace").strip() if parent_proc.returncode == 0 else ""

    env = os.environ.copy()
    env.update(
        {
            "GIT_AUTHOR_NAME": author_name or "AchillesHub",
            "GIT_AUTHOR_EMAIL": author_email or "noreply@achilleshub.local",
            "GIT_COMMITTER_NAME": author_name or "AchillesHub",
            "GIT_COMMITTER_EMAIL": author_email or "noreply@achilleshub.local",
        }
    )

    with tempfile.TemporaryDirectory(prefix="achilleshub-idx-") as tmp:
        idx_file = os.path.join(tmp, "index")
        env["GIT_INDEX_FILE"] = idx_file

        if parent_sha:
            rt = subprocess.run(
                ["git", "--git-dir", repo_path, "read-tree", parent_sha],
                capture_output=True,
                text=True,
                env=env,
            )
            if rt.returncode != 0:
                return False, f"read-tree failed: {rt.stderr.strip()}"

        ui = subprocess.run(
            [
                "git",
                "--git-dir",
                repo_path,
                "update-index",
                "--add",
                "--cacheinfo",
                f"100644,{blob_sha},{clean_path}",
            ],
            capture_output=True,
            text=True,
            env=env,
        )
        if ui.returncode != 0:
            return False, f"update-index failed: {ui.stderr.strip()}"

        wt = subprocess.run(
            ["git", "--git-dir", repo_path, "write-tree"],
            capture_output=True,
            text=True,
            env=env,
        )
        if wt.returncode != 0:
            return False, f"write-tree failed: {wt.stderr.strip()}"
        tree_sha = wt.stdout.strip()

        ct_args = ["git", "--git-dir", repo_path, "commit-tree", tree_sha]
        if parent_sha:
            ct_args.extend(["-p", parent_sha])
        ct_args.extend(["-m", commit_msg])
        ct = subprocess.run(ct_args, capture_output=True, text=True, env=env)
        if ct.returncode != 0:
            return False, f"commit-tree failed: {ct.stderr.strip()}"
        commit_sha = ct.stdout.strip()

        ur_args = ["git", "--git-dir", repo_path, "update-ref", f"refs/heads/{branch}", commit_sha]
        if parent_sha:
            ur_args.append(parent_sha)
        ur = subprocess.run(ur_args, capture_output=True, text=True, env=env)
        if ur.returncode != 0:
            return False, f"update-ref failed: {ur.stderr.strip()}"

        if not parent_sha:
            set_default_branch(repo_path, branch)

    return True, commit_sha


def delete_file_from_bare_repo(
    repo_path: str,
    branch: str,
    filepath: str,
    message: str,
    author_name: str,
    author_email: str,
) -> tuple[bool, str]:
    """Delete a file directly inside a bare repository using Git plumbing."""
    if not os.path.isdir(repo_path):
        return False, "Repository does not exist on disk."
    try:
        clean_path = sanitize_repo_filepath(filepath)
    except ValueError as exc:
        return False, str(exc)

    branch = branch.strip() or "main"
    commit_msg = message.strip() or f"Delete {clean_path}"

    parent_proc = _run_git(repo_path, ["rev-parse", "--verify", f"refs/heads/{branch}"])
    if parent_proc.returncode != 0:
        return False, f"Branch '{branch}' does not exist."
    parent_sha = parent_proc.stdout.decode("utf-8", errors="replace").strip()

    if read_blob(repo_path, parent_sha, clean_path) is None:
        return False, f"File '{clean_path}' not found on branch '{branch}'."

    env = os.environ.copy()
    env.update(
        {
            "GIT_AUTHOR_NAME": author_name or "AchillesHub",
            "GIT_AUTHOR_EMAIL": author_email or "noreply@achilleshub.local",
            "GIT_COMMITTER_NAME": author_name or "AchillesHub",
            "GIT_COMMITTER_EMAIL": author_email or "noreply@achilleshub.local",
        }
    )

    with tempfile.TemporaryDirectory(prefix="achilleshub-del-") as tmp:
        idx_file = os.path.join(tmp, "index")
        env["GIT_INDEX_FILE"] = idx_file

        rt = subprocess.run(
            ["git", "--git-dir", repo_path, "read-tree", parent_sha],
            capture_output=True,
            text=True,
            env=env,
        )
        if rt.returncode != 0:
            return False, f"read-tree failed: {rt.stderr.strip()}"

        ui = subprocess.run(
            ["git", "--git-dir", repo_path, "update-index", "--index-info"],
            input=f"0 0000000000000000000000000000000000000000\t{clean_path}\n",
            capture_output=True,
            text=True,
            env=env,
        )
        if ui.returncode != 0:
            return False, f"update-index failed: {ui.stderr.strip()}"

        wt = subprocess.run(
            ["git", "--git-dir", repo_path, "write-tree"],
            capture_output=True,
            text=True,
            env=env,
        )
        if wt.returncode != 0:
            return False, f"write-tree failed: {wt.stderr.strip()}"
        tree_sha = wt.stdout.strip()

        ct = subprocess.run(
            ["git", "--git-dir", repo_path, "commit-tree", tree_sha, "-p", parent_sha, "-m", commit_msg],
            capture_output=True,
            text=True,
            env=env,
        )
        if ct.returncode != 0:
            return False, f"commit-tree failed: {ct.stderr.strip()}"
        commit_sha = ct.stdout.strip()

        ur = subprocess.run(
            ["git", "--git-dir", repo_path, "update-ref", f"refs/heads/{branch}", commit_sha, parent_sha],
            capture_output=True,
            text=True,
            env=env,
        )
        if ur.returncode != 0:
            return False, f"update-ref failed: {ur.stderr.strip()}"

    return True, commit_sha


def create_branch_in_bare_repo(
    repo_path: str,
    new_branch: str,
    source_ref: str,
) -> tuple[bool, str]:
    """Create a new branch pointing at source_ref inside a bare repository."""
    if not os.path.isdir(repo_path):
        return False, "Repository does not exist on disk."
    branch = new_branch.strip()
    if not branch or any(ch.isspace() for ch in branch):
        return False, "Invalid branch name."
    chk = _run_git(repo_path, ["check-ref-format", "--branch", branch])
    if chk.returncode != 0:
        return False, f"Invalid branch name: {branch!r}"
    existing = _run_git(repo_path, ["rev-parse", "--verify", f"refs/heads/{branch}"])
    if existing.returncode == 0:
        return False, f"Branch '{branch}' already exists."
    sha = resolve_ref(repo_path, source_ref)
    if not sha:
        return False, f"Source ref '{source_ref}' not found."
    ur = _run_git(repo_path, ["update-ref", f"refs/heads/{branch}", sha])
    if ur.returncode != 0:
        return False, f"Failed to create branch: {ur.stderr.decode('utf-8', errors='replace').strip()}"
    return True, sha


def blame_file(repo_path: str, ref: str, filepath: str) -> list[dict[str, Any]] | None:
    """Run git blame --porcelain on a file at ref and return per-line annotations."""
    clean_path = filepath.strip().lstrip("/")
    if not clean_path or not os.path.isdir(repo_path):
        return None
    proc = _run_git(repo_path, ["blame", "--porcelain", ref, "--", clean_path])
    if proc.returncode != 0:
        return None
    raw = proc.stdout.decode("utf-8", errors="replace")
    meta_cache: dict[str, dict[str, Any]] = {}
    rows: list[dict[str, Any]] = []
    cur_sha = ""
    cur_line = 0
    for line in raw.splitlines():
        if line.startswith("\t"):
            info = meta_cache.get(cur_sha, {})
            ts = info.get("author_time", 0)
            date_str = ""
            if ts:
                try:
                    date_str = datetime.fromtimestamp(int(ts), tz=timezone.utc).strftime("%Y-%m-%d")
                except Exception:
                    date_str = ""
            rows.append(
                {
                    "sha": cur_sha,
                    "short_sha": cur_sha[:7],
                    "author": info.get("author", ""),
                    "date": date_str,
                    "summary": info.get("summary", ""),
                    "line_num": cur_line,
                    "code": line[1:],
                }
            )
            continue
        parts = line.split(" ")
        if len(parts) >= 3 and len(parts[0]) == 40 and all(c in "0123456789abcdef" for c in parts[0]):
            cur_sha = parts[0]
            try:
                cur_line = int(parts[2])
            except ValueError:
                cur_line = len(rows) + 1
            if cur_sha not in meta_cache:
                meta_cache[cur_sha] = {}
            continue
        if cur_sha:
            if line.startswith("author "):
                meta_cache[cur_sha]["author"] = line[len("author "):]
            elif line.startswith("author-time "):
                meta_cache[cur_sha]["author_time"] = line[len("author-time "):]
            elif line.startswith("summary "):
                meta_cache[cur_sha]["summary"] = line[len("summary "):]
    return rows
