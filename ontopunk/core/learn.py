"""Learn extractors: rebuild .onto/learned/snippets.jsonl from docs, comments and commits.

The extractor patterns and rules in this module are mirrored verbatim in
docs/learn.md.
"""

from __future__ import annotations

import ast
import fnmatch
import hashlib
import json
import os
import re
import stat
from collections.abc import Sequence
from pathlib import Path

from . import anchors, candidates, gitscan, jsonfmt, model, store

SNIPPETS_LABEL = candidates.SNIPPETS_LABEL
DEFAULT_HISTORY = 200
MAX_FILE_BYTES = 1024 * 1024
BINARY_PROBE_BYTES = 8 * 1024
MAX_LINE_CHARS = 600
MAX_PER_COMMIT = 50
MAX_TOTAL = 2000

DOC_EXTENSIONS = (".md", ".txt")
UNTRACKED_DOC_EXTENSIONS = (".md",)
COMMENT_EXTENSIONS = (
    ".py",
    ".js",
    ".ts",
    ".go",
    ".rs",
    ".java",
    ".c",
    ".cc",
    ".cpp",
    ".h",
    ".hpp",
)
KEYWORD_PATTERNS = (
    " must ",
    " never ",
    " invariant",
    " trap",
    " decision",
    " because ",
    " -> ",
)
MAX_TERM_LABEL = 60
TERM_COLON_PATTERN = re.compile(
    r"^([A-Za-z0-9][A-Za-z0-9_-]*(?: [A-Za-z0-9][A-Za-z0-9_-]*){0,5}):\s+(\S.*)$"
)
TERM_BOLD_PATTERN = re.compile(r"^\*\*([^*]{1,60})\*\*\s*-\s*(\S.*)$")
LINE_MARKER_PATTERN = re.compile(r"^(?:>\s*|[-*+]\s+|\d+[.)]\s+)")
PRIVATE_KEY_PATTERN = re.compile(
    r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY( BLOCK)?-----"
)
SECRET_PATH_PARTS = ("secret", "credential", "token")
EXCLUDED_TOP_DIRS = ("memory", ".onto", "ui", "showcase")


def _invalid(message):
    raise model.OntoError(
        model.CATEGORY_CANNOT_JUDGE, message, model.EXIT_CANNOT_JUDGE
    )


def validate_history(history):
    if not isinstance(history, int) or isinstance(history, bool) or history < 1:
        _invalid("history must be a positive integer")
    return history


def validate_globs(value, name):
    if isinstance(value, (str, bytes, bytearray)) or not isinstance(
        value, Sequence
    ):
        _invalid("%s must be a sequence of glob patterns" % name)
    patterns = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            _invalid("invalid %s glob: %r" % (name, item))
        patterns.append(item)
    return patterns


def snippet_id(source_kind, source_path, source_ref, normalized_text):
    """12 hex of sha256 over snippet\\0kind\\0path\\0ref\\0normalized text."""
    raw = (
        "snippet\x00%s\x00%s\x00%s\x00%s"
        % (source_kind, source_path, source_ref, normalized_text)
    ).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:12]


def glob_matches(rel_path, pattern):
    """Match a repo-relative POSIX path against a glob pattern.

    Patterns are split on ``/``; a ``**`` segment matches zero or more path
    segments; other segments use ``fnmatchcase`` (``*`` and ``?`` do not cross
    ``/``). Matching is case-sensitive.
    """
    path_parts = rel_path.split("/")
    pattern_parts = pattern.split("/")
    memo = {}

    def match(pi, si):
        key = (pi, si)
        if key in memo:
            return memo[key]
        if pi == len(pattern_parts):
            result = si == len(path_parts)
        elif pattern_parts[pi] == "**":
            result = match(pi + 1, si) or (
                si < len(path_parts) and match(pi, si + 1)
            )
        elif si >= len(path_parts):
            result = False
        else:
            result = fnmatch.fnmatchcase(
                path_parts[si], pattern_parts[pi]
            ) and match(pi + 1, si + 1)
        memo[key] = result
        return result

    return match(0, 0)


def _included_path(rel_path, include, exclude):
    if include and not any(glob_matches(rel_path, pattern) for pattern in include):
        return False
    if exclude and any(glob_matches(rel_path, pattern) for pattern in exclude):
        return False
    return True


def _is_excluded_path(rel_path):
    if not rel_path or rel_path.startswith("/") or "\\" in rel_path:
        return True
    parts = rel_path.split("/")
    if any(part in ("", ".", "..") for part in parts):
        return True
    if parts[0] in EXCLUDED_TOP_DIRS:
        return True
    for part in parts:
        if part.startswith("."):
            return True
        if part == "Qbench":
            return True
    name = parts[-1]
    if name == "QVERSION":
        return True
    if name.startswith("Q") and name.endswith((".md", ".json")):
        return True
    if name.startswith(".env"):
        return True
    lower = rel_path.lower()
    if any(part in lower for part in SECRET_PATH_PARTS):
        return True
    return False


def _has_extension(rel_path, extensions):
    return rel_path.lower().endswith(extensions)


def _prepare_text(text):
    """Strip optional list/quote markers, collapse whitespace; None when empty."""
    text = text.strip()
    while True:
        match = LINE_MARKER_PATTERN.match(text)
        if match is None:
            break
        text = text[match.end():].strip()
    normalized = candidates.normalize_text(text)
    return normalized or None


def _prepare_line(raw_line):
    if len(raw_line) > MAX_LINE_CHARS:
        return None
    return _prepare_text(raw_line)


def _colon_term(text):
    match = TERM_COLON_PATTERN.match(text)
    if match is None:
        return ""
    label = match.group(1)
    if len(label) > MAX_TERM_LABEL:
        return ""
    return label


def _parse_term(text):
    match = TERM_BOLD_PATTERN.match(text)
    if match is not None:
        term = candidates.normalize_text(match.group(1))
        if term:
            return term
    colon = _colon_term(text)
    if colon:
        return colon
    return ""


def _matches_patterns(text):
    if TERM_BOLD_PATTERN.match(text) or _colon_term(text):
        return True
    return any(keyword in text for keyword in KEYWORD_PATTERNS)


def _make_record(
    source_kind,
    source_path,
    source_ref,
    source_sha256,
    source_time,
    text,
    term,
):
    return {
        "id": snippet_id(source_kind, source_path, source_ref, text),
        "kind": "snippet",
        "source_kind": source_kind,
        "source_path": source_path,
        "source_ref": source_ref,
        "source_sha256": source_sha256,
        "source_time": int(source_time),
        "text": text,
        "term": term,
    }


def _read_source(root_path, rel_path):
    """Return (text, sha256) for an eligible file, or None when skipped."""
    path = root_path.joinpath(*rel_path.split("/"))
    try:
        if os.path.islink(str(path)):
            return None
        info = os.stat(str(path))
    except OSError:
        return None
    if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_FILE_BYTES:
        return None
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if len(data) > MAX_FILE_BYTES:
        return None
    if b"\x00" in data[:BINARY_PROBE_BYTES]:
        return None
    text = anchors.normalize_lf(data).decode("utf-8", "replace")
    if PRIVATE_KEY_PATTERN.search(text):
        return None
    sha256 = hashlib.sha256(anchors.normalize_lf(data)).hexdigest()
    return text, sha256


def _extract_doc_records(rel_path, text, sha256, source_time, suppressed):
    records = []
    skipped = 0
    for line_no, raw_line in enumerate(text.split("\n"), 1):
        prepared = _prepare_line(raw_line)
        if prepared is None or not _matches_patterns(prepared):
            continue
        record = _make_record(
            "doc",
            rel_path,
            "%s:%d" % (rel_path, line_no),
            sha256,
            source_time,
            prepared,
            _parse_term(prepared),
        )
        if record["id"] in suppressed:
            skipped += 1
            continue
        records.append(record)
    return records, skipped


def _python_docstring_nodes(text):
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return []
    nodes = []
    for node in ast.walk(tree):
        if isinstance(
            node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
        ):
            body = getattr(node, "body", None)
            if not body:
                continue
            first = body[0]
            if (
                isinstance(first, ast.Expr)
                and isinstance(first.value, ast.Constant)
                and isinstance(first.value.value, str)
            ):
                nodes.append(first)
    nodes.sort(key=lambda item: (item.lineno, item.col_offset))
    return nodes


def _docstring_first_line(node):
    docstring = node.value.value
    for offset, line in enumerate(docstring.split("\n")):
        if line.strip():
            return node.lineno + offset, line
    return None


def _iter_c_comment_lines(lines):
    in_block = False
    for line_no, raw_line in enumerate(lines, 1):
        stripped = raw_line.strip()
        if not stripped:
            continue
        if in_block:
            content = stripped
            if "*/" in content:
                content = content.split("*/", 1)[0]
                in_block = False
            content = content.lstrip("*").strip()
            if content:
                yield line_no, raw_line, content
            continue
        if stripped.startswith("//"):
            content = stripped.lstrip("/").strip()
            if content:
                yield line_no, raw_line, content
            continue
        if stripped.startswith("/*"):
            content = stripped[2:]
            if "*/" in content:
                content = content.split("*/", 1)[0]
            else:
                in_block = True
            content = content.lstrip("*").strip()
            if content:
                yield line_no, raw_line, content


def _comment_record(rel_path, line_no, raw_line, content, sha256, source_time):
    if len(raw_line) > MAX_LINE_CHARS:
        return None
    prepared = _prepare_text(content)
    if prepared is None or not _matches_patterns(prepared):
        return None
    return _make_record(
        "comment",
        rel_path,
        "%s:%d" % (rel_path, line_no),
        sha256,
        source_time,
        prepared,
        _parse_term(prepared),
    )


def _extract_comment_records(rel_path, text, sha256, source_time, suppressed):
    records = []
    skipped = 0
    lines = text.split("\n")
    if rel_path.lower().endswith(".py"):
        docstring_nodes = _python_docstring_nodes(text)
        spans = []
        for node in docstring_nodes:
            end = getattr(node, "end_lineno", None) or node.lineno
            spans.append((node.lineno, end))
        if docstring_nodes:
            found = _docstring_first_line(docstring_nodes[0])
            if found is not None:
                line_no, content = found
                raw_line = (
                    lines[line_no - 1]
                    if 1 <= line_no <= len(lines)
                    else content
                )
                if len(raw_line) <= MAX_LINE_CHARS:
                    prepared = _prepare_text(content)
                    if prepared is not None and _matches_patterns(prepared):
                        record = _make_record(
                            "comment",
                            rel_path,
                            "%s:%d" % (rel_path, line_no),
                            sha256,
                            source_time,
                            prepared,
                            _parse_term(prepared),
                        )
                        if record["id"] in suppressed:
                            skipped += 1
                        else:
                            records.append(record)
        for line_no, raw_line in enumerate(lines, 1):
            if any(start <= line_no <= end for start, end in spans):
                continue
            stripped = raw_line.lstrip()
            if not stripped.startswith("#"):
                continue
            content = stripped.lstrip("#")
            record = _comment_record(
                rel_path,
                line_no,
                raw_line,
                content,
                sha256,
                source_time,
            )
            if record is None:
                continue
            if record["id"] in suppressed:
                skipped += 1
                continue
            records.append(record)
        return records, skipped

    for line_no, raw_line, content in _iter_c_comment_lines(lines):
        record = _comment_record(
            rel_path,
            line_no,
            raw_line,
            content,
            sha256,
            source_time,
        )
        if record is None:
            continue
        if record["id"] in suppressed:
            skipped += 1
            continue
        records.append(record)
    return records, skipped


def _extract_commit_records(root, history, suppressed):
    records = []
    skipped = 0
    for sha, timestamp, message in gitscan.recent_commits(root, history):
        if PRIVATE_KEY_PATTERN.search(message):
            continue
        per_commit = {}
        for raw_line in message.split("\n"):
            prepared = _prepare_line(raw_line)
            if prepared is None or not _matches_patterns(prepared):
                continue
            record = _make_record(
                "commit",
                "",
                sha,
                sha,
                timestamp,
                prepared,
                _parse_term(prepared),
            )
            if record["id"] in suppressed:
                skipped += 1
                continue
            per_commit.setdefault(record["id"], record)
        ordered = [per_commit[key] for key in sorted(per_commit)]
        records.extend(ordered[:MAX_PER_COMMIT])
    return records, skipped


def _walk_markdown(root_path):
    results = []
    root_str = str(root_path)
    for dirpath, dirnames, filenames in os.walk(root_str):
        rel_dir = os.path.relpath(dirpath, root_str)
        rel_dir = "" if rel_dir == "." else rel_dir.replace(os.sep, "/")
        kept = []
        for name in sorted(dirnames):
            if name.startswith(".") or name == "Qbench":
                continue
            rel = name if not rel_dir else rel_dir + "/" + name
            if rel in EXCLUDED_TOP_DIRS:
                continue
            kept.append(name)
        dirnames[:] = kept
        for name in sorted(filenames):
            rel = name if not rel_dir else rel_dir + "/" + name
            if _has_extension(rel, UNTRACKED_DOC_EXTENSIONS):
                results.append(rel)
    results.sort()
    return results


def _candidate_file_lists(root, is_repo):
    root_text = str(root)
    if not is_repo:
        return [], [], _walk_markdown(root)
    tracked = gitscan.tracked_files(root_text)
    untracked = gitscan.untracked_files(root_text)
    tracked_docs = [
        path for path in tracked if _has_extension(path, DOC_EXTENSIONS)
    ]
    tracked_comments = [
        path for path in tracked if _has_extension(path, COMMENT_EXTENSIONS)
    ]
    untracked_docs = [
        path
        for path in untracked
        if _has_extension(path, UNTRACKED_DOC_EXTENSIONS)
    ]
    return tracked_docs, tracked_comments, untracked_docs


def rebuild(root, history=DEFAULT_HISTORY, include=(), exclude=()):
    """Rebuild .onto/learned/snippets.jsonl atomically and return ontopunk.learn/1."""
    root_path = store.require_project(root)
    history_value = validate_history(history)
    include_list = validate_globs(include, "include")
    exclude_list = validate_globs(exclude, "exclude")
    decisions = candidates.load_decisions_read(str(root_path))
    suppressed = set(decisions["promoted"]) | set(decisions["dismissed"])

    is_repo = gitscan.is_git_repo(str(root_path))
    tracked_docs, tracked_comments, untracked_docs = _candidate_file_lists(
        root_path, is_repo
    )
    tracked_doc_set = set(tracked_docs)
    records_by_id = {}
    suppressed_count = 0
    time_cache = {}

    def source_time_for(rel_path, tracked):
        if not tracked:
            return 0
        if rel_path not in time_cache:
            time_cache[rel_path] = gitscan.last_commit_time(
                str(root_path), rel_path
            )
        return time_cache[rel_path]

    def add_records(records):
        for record in records:
            records_by_id.setdefault(record["id"], record)

    for rel_path in sorted(tracked_doc_set | set(untracked_docs)):
        if _is_excluded_path(rel_path):
            continue
        if not _included_path(rel_path, include_list, exclude_list):
            continue
        source = _read_source(root_path, rel_path)
        if source is None:
            continue
        text, sha256 = source
        tracked = rel_path in tracked_doc_set
        records, skipped = _extract_doc_records(
            rel_path, text, sha256, 0, suppressed
        )
        suppressed_count += skipped
        if records:
            stamp = source_time_for(rel_path, tracked)
            for record in records:
                record["source_time"] = stamp
        add_records(records)

    for rel_path in sorted(tracked_comments):
        if _is_excluded_path(rel_path):
            continue
        if not _included_path(rel_path, include_list, exclude_list):
            continue
        source = _read_source(root_path, rel_path)
        if source is None:
            continue
        text, sha256 = source
        records, skipped = _extract_comment_records(
            rel_path, text, sha256, 0, suppressed
        )
        suppressed_count += skipped
        if records:
            stamp = source_time_for(rel_path, True)
            for record in records:
                record["source_time"] = stamp
        add_records(records)

    if is_repo:
        commit_records, commit_skipped = _extract_commit_records(
            str(root_path), history_value, suppressed
        )
    else:
        commit_records, commit_skipped = [], 0
    suppressed_count += commit_skipped
    add_records(commit_records)

    ordered = [records_by_id[key] for key in sorted(records_by_id)][:MAX_TOTAL]
    counts = {
        "total": len(ordered),
        "doc": sum(1 for record in ordered if record["source_kind"] == "doc"),
        "comment": sum(
            1 for record in ordered if record["source_kind"] == "comment"
        ),
        "commit": sum(
            1 for record in ordered if record["source_kind"] == "commit"
        ),
        "suppressed": suppressed_count,
    }
    lines = [json.dumps(record, ensure_ascii=True) for record in ordered]
    data = ("\n".join(lines) + "\n").encode("utf-8") if lines else b""
    path = root_path.joinpath(*SNIPPETS_LABEL.split("/"))
    store.write_atomic(path, data, SNIPPETS_LABEL)
    return jsonfmt.learn(
        history_value,
        include_list,
        exclude_list,
        SNIPPETS_LABEL,
        counts,
        ordered,
    )
