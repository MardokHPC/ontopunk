"""Read-only git queries: HEAD sha for informational commit stamps."""

from __future__ import annotations

import os
import re
import subprocess

HEAD_PATTERN = re.compile(r"^[0-9a-f]{40}$")


def _git_output(root, args):
    try:
        proc = subprocess.run(
            ["git", "-C", str(root)] + list(args),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=30,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    return proc.stdout.decode("utf-8", "replace").strip()


def _same_path(left, right):
    try:
        first = os.path.realpath(os.path.abspath(left))
        second = os.path.realpath(os.path.abspath(right))
    except OSError:
        return False
    return os.path.normcase(first) == os.path.normcase(second)


def head_commit(root):
    """Return the full 40-hex HEAD sha when root is the git top level, else None."""
    toplevel = _git_output(root, ["rev-parse", "--show-toplevel"])
    if not toplevel or not _same_path(toplevel, root):
        return None
    sha = _git_output(root, ["rev-parse", "--verify", "HEAD"])
    if not sha or HEAD_PATTERN.match(sha) is None:
        return None
    return sha


def short_commit(root):
    """Return the first 7 hex of HEAD, or None."""
    head = head_commit(root)
    return head[:7] if head is not None else None
