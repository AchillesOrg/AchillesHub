"""Git repository operations and Git Smart HTTP backend bridge."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
from functools import lru_cache
from typing import Any

from .languages import compute_language_stats, parse_dpl_license, should_ignore_path

VALID_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")


def validate_slug(value: str, label: str = "name") -> str:
    val = value.strip()
    if not VALID_NAME_RE.match(val) or ".." in val or val.endswith(".git"):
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


def list_commits(repo_path: str, ref: str, limit: int = 30) -> list[dict[str, Any]]:
    fmt = "%H%x1f%h%x1f%an%x1f%ae%x1f%aI%x1f%s"
    proc = _run_git(repo_path, ["log", f"-n{limit}", f"--format={fmt}", ref])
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
    return {"commits": commits, "diff": diff_text}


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
    for line in proc.stdout.decode("utf-8", errors="replace").splitlines():
        if "\t" not in line:
            continue
        meta, path = line.split("\t", 1)
        if should_ignore_path(path):
            continue
        parts = meta.split()
        if len(parts) < 4 or parts[1] != "blob":
            continue
        sha = parts[2]
        size = int(parts[3]) if parts[3].isdigit() else 0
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

    return compute_language_stats(files)


def find_dpl_license(repo_path: str, ref: str) -> dict[str, Any] | None:
    """Detect and parse a `.dpl` license file in the repository root."""
    entries = list_tree(repo_path, ref, "")
    dpl_files = [e for e in entries if e["type"] == "blob" and e["name"].lower().endswith(".dpl")]
    if not dpl_files:
        return None
    # Prefer LICENSE.dpl or dpl*.dpl
    dpl_files.sort(
        key=lambda e: (
            0 if e["name"].lower() == "license.dpl" else 1 if e["name"].lower().startswith("dpl") else 2,
            e["name"].lower(),
        )
    )
    chosen = dpl_files[0]
    raw = read_blob(repo_path, ref, chosen["path"])
    if raw is None:
        return None
    return parse_dpl_license(raw.decode("utf-8", errors="replace"), filename=chosen["name"])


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
