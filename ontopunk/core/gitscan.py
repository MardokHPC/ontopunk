"""Read-only git queries: HEAD sha, anchor views, tracked files and recent commits."""

from __future__ import annotations

import os
import re
import subprocess

from . import model

HEAD_PATTERN = re.compile(r"^[0-9a-f]{40}$")


def _git_stdout(root, args):
    try:
        proc = subprocess.run(
            ["git", "-C", str(root)] + list(args),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=30,
        )
    except subprocess.TimeoutExpired:
        return None
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout


def _git_output(root, args):
    data = _git_stdout(root, args)
    if data is None:
        return None
    return data.decode("utf-8", "replace").strip()


def _same_path(left, right):
    try:
        first = os.path.realpath(os.path.abspath(left))
        second = os.path.realpath(os.path.abspath(right))
    except OSError:
        return False
    return os.path.normcase(first) == os.path.normcase(second)


def _is_git_root(root):
    toplevel = _git_output(root, ["rev-parse", "--show-toplevel"])
    return bool(toplevel) and _same_path(toplevel, root)


def head_commit(root):
    """Return the full 40-hex HEAD sha when root is the git top level, else None."""
    if not _is_git_root(root):
        return None
    sha = _git_output(root, ["rev-parse", "--verify", "HEAD"])
    if not sha or HEAD_PATTERN.match(sha) is None:
        return None
    return sha


def short_commit(root):
    """Return the first 7 hex of HEAD, or None."""
    head = head_commit(root)
    return head[:7] if head is not None else None


def is_git_repo(root):
    """True when root itself is the git top level (same check as HEAD stamps)."""
    return _is_git_root(root)


def _nul_paths(root, args):
    data = _git_stdout(root, args)
    if data is None:
        return []
    paths = [
        part for part in data.decode("utf-8", "replace").split("\0") if part
    ]
    paths.sort()
    return paths


def tracked_files(root):
    """Sorted repo-relative POSIX paths tracked in the git index (empty if git fails)."""
    return _nul_paths(root, ["ls-files", "-z"])


def untracked_files(root):
    """Sorted untracked, non-ignored repo-relative POSIX paths (empty if git fails)."""
    return _nul_paths(
        root, ["ls-files", "-z", "--others", "--exclude-standard"]
    )


def last_commit_time(root, rel_path):
    """Committer Unix time of the last commit touching rel_path, or 0."""
    output = _git_output(root, ["log", "-1", "--format=%ct", "--", rel_path])
    if not output:
        return 0
    try:
        value = int(output.splitlines()[0].strip())
    except (ValueError, IndexError):
        return 0
    return value if value >= 0 else 0


def recent_commits(root, limit):
    """Return [(sha, committer_time, message)] for recent non-merge commits."""
    data = _git_stdout(
        root,
        [
            "log",
            "--no-merges",
            "-n",
            str(limit),
            "--format=%H%x1f%ct%x1f%B%x1e",
        ],
    )
    if data is None:
        return []
    text = data.decode("utf-8", "replace")
    commits = []
    for record in text.split("\x1e"):
        record = record.strip("\n")
        if not record:
            continue
        parts = record.split("\x1f")
        if len(parts) < 3:
            continue
        sha = parts[0].strip()
        time_text = parts[1].strip()
        if HEAD_PATTERN.match(sha) is None:
            continue
        try:
            timestamp = int(time_text)
        except ValueError:
            continue
        message = "\x1f".join(parts[2:])
        commits.append((sha, timestamp, message))
    return commits


def anchor_view(root, rel_path):
    """Return the anchor panel view for one repo-relative path.

    ``{"kind": "diff", "text": ...}`` when ``git diff HEAD -- <path>`` is not
    empty, else ``{"kind": "commit", "text": "<short-sha> <subject>"}`` from
    the last commit touching the path, else ``{"kind": "none", "text": null}``
    (non-git root, subdirectory, untracked path, or git failure).
    """
    if not _is_git_root(root):
        return {"kind": "none", "text": None}
    diff_data = _git_stdout(root, ["diff", "--no-color", "HEAD", "--", rel_path])
    if diff_data is not None:
        diff = (
            diff_data.decode("utf-8", "replace")
            .replace("\r\n", "\n")
            .rstrip("\n")
        )
        if diff:
            return {"kind": "diff", "text": diff}
    summary = _git_output(
        root, ["log", "-1", "--format=%h %s", "--", rel_path]
    )
    if summary:
        return {"kind": "commit", "text": summary}
    return {"kind": "none", "text": None}
