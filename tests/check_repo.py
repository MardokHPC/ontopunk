#!/usr/bin/env python3
"""Repository hygiene check for ontopunk; exit 0 pass, 1 failure.

Runs standalone from any working directory: python tests/check_repo.py
Compiles every Python source under ontopunk/, tests/ and examples/ with the
Python 3.8 grammar, then scans tracked text files (git ls-files) for drive-letter
paths, non-noreply email addresses, non-handle copyright holders and local Q
layer paths, and verifies relative Markdown links in README.md and docs/.
"""

from __future__ import annotations

import ast
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

LAYER_NAMES = {
    "QAGENTS.md",
    "QHANDOFF.md",
    "QDEVhandoff.md",
    "QPROJECT.json",
    "QSTATE.md",
    "QVERSION",
}
PUBLIC_HANDLE = "MardokHPC"
NOREPLY_SUFFIX = "@users.noreply.github.com"
EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
DRIVE_PATTERN = re.compile(r"(?<![A-Za-z0-9+.-])[A-Za-z]:[/\\]")
COPYRIGHT_PATTERN = re.compile(r"Copyright \(c\) \d{4} (.+)$")
LINK_PATTERN = re.compile(r"\[[^\]]*\]\(([^)]+)\)")
SCHEME_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


def iter_python_sources(root):
    result = []
    for top in ("ontopunk", "tests", "examples"):
        base = Path(root) / top
        if not base.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(str(base)):
            dirnames[:] = sorted(name for name in dirnames if name != "__pycache__")
            for name in sorted(filenames):
                if name.endswith(".py"):
                    rel = (Path(dirpath) / name).relative_to(root).as_posix()
                    result.append(rel)
    return sorted(result)


def check_python_syntax(root):
    root_path = Path(root)
    problems = []
    for rel in iter_python_sources(root_path):
        data = (root_path / rel).read_bytes()
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError as exc:
            problems.append("%s: source is not UTF-8: %s" % (rel, exc))
            continue
        try:
            ast.parse(text, filename=rel, feature_version=(3, 8))
        except SyntaxError as exc:
            problems.append(
                "%s:%s: syntax is not valid for Python 3.8: %s" % (rel, exc.lineno, exc.msg)
            )
            continue
        try:
            compile(text, rel, "exec")
        except (SyntaxError, ValueError) as exc:
            problems.append("%s: fails to compile: %s" % (rel, exc))
    return problems


def tracked_files(root):
    """Return (tracked paths, error message or None) from git ls-files."""
    try:
        proc = subprocess.run(
            ["git", "-C", str(root), "ls-files", "-z"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=60,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return [], "cannot run git ls-files: %s" % exc
    if proc.returncode != 0:
        detail = proc.stderr.decode("utf-8", "replace").strip().splitlines()
        reason = detail[0] if detail else "exit code %d" % proc.returncode
        return [], "git ls-files failed: %s" % reason
    names = proc.stdout.decode("utf-8", "replace").split("\0")
    return sorted(name for name in names if name), None


def check_tracked_names(paths):
    problems = []
    for rel in paths:
        base = rel.rsplit("/", 1)[-1]
        if rel in LAYER_NAMES or base in LAYER_NAMES:
            problems.append("tracked local-layer file: %s" % rel)
        if rel == ".onto" or rel.startswith(".onto/"):
            problems.append("tracked local state path: %s" % rel)
        if rel.startswith("Qbench/"):
            problems.append("tracked local-layer path: %s" % rel)
    return problems


def scan_tracked_text(rel, text):
    problems = []
    for number, line in enumerate(text.split("\n"), 1):
        if DRIVE_PATTERN.search(line):
            problems.append("%s:%d: drive-letter path is not allowed" % (rel, number))
        for match in EMAIL_PATTERN.finditer(line):
            email = match.group(0)
            if not email.endswith(NOREPLY_SUFFIX):
                problems.append(
                    "%s:%d: non-noreply email address: %s" % (rel, number, email)
                )
        match = COPYRIGHT_PATTERN.search(line)
        if match and match.group(1).strip() != PUBLIC_HANDLE:
            problems.append(
                "%s:%d: copyright holder must be the public handle" % (rel, number)
            )
    return problems


def markdown_link_files(root):
    root_path = Path(root)
    files = []
    if (root_path / "README.md").is_file():
        files.append("README.md")
    docs = root_path / "docs"
    if docs.is_dir():
        for dirpath, dirnames, filenames in os.walk(str(docs)):
            dirnames.sort()
            for name in sorted(filenames):
                if name.endswith(".md"):
                    rel = (Path(dirpath) / name).relative_to(root_path).as_posix()
                    files.append(rel)
    return sorted(files)


def check_markdown_links(root):
    root_path = Path(root)
    problems = []
    for rel in markdown_link_files(root_path):
        text = (root_path / rel).read_bytes().decode("utf-8", "replace")
        base = (root_path / rel).parent
        for number, line in enumerate(text.split("\n"), 1):
            for match in LINK_PATTERN.finditer(line):
                raw = match.group(1).strip()
                if raw.startswith("<") and raw.endswith(">"):
                    raw = raw[1:-1].strip()
                if not raw or raw.startswith("#"):
                    continue
                if SCHEME_PATTERN.match(raw) or raw.startswith("//"):
                    continue
                target = raw.split("#", 1)[0]
                if not target:
                    continue
                if not (base / target).exists():
                    problems.append(
                        "%s:%d: relative link does not resolve: %s" % (rel, number, raw)
                    )
    return problems


def run_all(root):
    root_path = Path(root)
    problems = []
    notes = []
    problems.extend(check_python_syntax(root_path))
    tracked, git_error = tracked_files(root_path)
    if git_error is not None:
        problems.append(git_error)
    elif not tracked:
        notes.append("no tracked files yet; tracked-file scans skipped")
    else:
        problems.extend(check_tracked_names(tracked))
        for rel in tracked:
            try:
                data = (root_path / rel).read_bytes()
            except OSError as exc:
                problems.append("%s: cannot read tracked file: %s" % (rel, exc))
                continue
            try:
                text = data.decode("utf-8")
            except UnicodeDecodeError:
                continue
            problems.extend(scan_tracked_text(rel, text))
    problems.extend(check_markdown_links(root_path))
    return problems, notes


def main():
    problems, notes = run_all(ROOT)
    for note in notes:
        print("note: " + note)
    for problem in problems:
        print("FAIL " + problem)
    if problems:
        print("check_repo: %d problem(s)" % len(problems))
        return 1
    print("check_repo: ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
