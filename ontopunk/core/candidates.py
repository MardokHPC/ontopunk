"""Local candidate records: note ids, notes.jsonl, snippet lookup and decisions.json."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from . import anchors, model, store

NOTES_LABEL = ".onto/notes.jsonl"
SNIPPETS_LABEL = ".onto/learned/snippets.jsonl"
DECISIONS_LABEL = ".onto/decisions.json"
MAX_NOTE_TEXT = 1000
TITLE_WORDS = 6
MAX_TITLE = 60
CANDIDATE_KINDS = ("note", "snippet")


def normalize_text(text):
    """Collapse all whitespace runs to single spaces and trim."""
    return " ".join(text.split())


def note_id(created_commit, normalized_text):
    """12 hex of sha256 over note\\0<commit or ->\\0<normalized text>."""
    commit_part = created_commit if created_commit else "-"
    raw = ("note\x00%s\x00%s" % (commit_part, normalized_text)).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:12]


def default_title(normalized_text):
    """First six words of the text, at most 60 characters."""
    title = " ".join(normalized_text.split()[:TITLE_WORDS])
    if len(title) > MAX_TITLE:
        title = title[:MAX_TITLE].rstrip()
    return title


def _iter_valid_records(path):
    try:
        data = path.read_bytes()
    except OSError:
        return
    for line in data.decode("utf-8", "replace").split("\n"):
        text = line.strip()
        if not text:
            continue
        try:
            record = json.loads(text)
        except ValueError:
            continue
        if not isinstance(record, dict):
            continue
        record_id = record.get("id")
        if not isinstance(record_id, str) or not record_id:
            continue
        yield record


def load_candidates(root):
    """Return id -> (kind, record); notes.jsonl wins over snippets for duplicate ids."""
    root_path = Path(root)
    result = {}
    for default_kind, rel in (("note", NOTES_LABEL), ("snippet", SNIPPETS_LABEL)):
        path = root_path.joinpath(*rel.split("/"))
        for record in _iter_valid_records(path):
            record_kind = record.get("kind")
            if record_kind not in CANDIDATE_KINDS:
                record_kind = default_kind
            if record["id"] not in result:
                result[record["id"]] = (record_kind, record)
    return result


def read_notes(root):
    """Strictly read .onto/notes.jsonl for rewriting; a missing file returns []."""
    path = Path(root).joinpath(*NOTES_LABEL.split("/"))
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return []
    except OSError as exc:
        raise model.OntoError(
            model.CATEGORY_CANNOT_JUDGE,
            "cannot read %s: %s" % (NOTES_LABEL, exc.strerror or "I/O error"),
            model.EXIT_CANNOT_JUDGE,
        )
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise model.OntoError(
            model.CATEGORY_CANNOT_JUDGE,
            "invalid %s: not UTF-8" % NOTES_LABEL,
            model.EXIT_CANNOT_JUDGE,
        )
    records = []
    for line_no, line in enumerate(text.split("\n"), 1):
        stripped = line.strip()
        if not stripped:
            continue
        try:
            record = json.loads(stripped)
        except ValueError:
            raise model.OntoError(
                model.CATEGORY_CANNOT_JUDGE,
                "invalid %s: line %d is not JSON" % (NOTES_LABEL, line_no),
                model.EXIT_CANNOT_JUDGE,
            )
        if (
            not isinstance(record, dict)
            or not isinstance(record.get("id"), str)
            or not record["id"]
        ):
            raise model.OntoError(
                model.CATEGORY_CANNOT_JUDGE,
                "invalid %s: line %d is not a candidate record" % (NOTES_LABEL, line_no),
                model.EXIT_CANNOT_JUDGE,
            )
        records.append(record)
    return records


def write_notes(root, records):
    """Write records sorted by id, one JSON object per line, atomically."""
    ordered = sorted(records, key=lambda record: record["id"])
    lines = [json.dumps(record, ensure_ascii=True) for record in ordered]
    data = ("\n".join(lines) + "\n").encode("utf-8") if lines else b""
    path = Path(root).joinpath(*NOTES_LABEL.split("/"))
    store.write_atomic(path, data, NOTES_LABEL)


def _invalid_decisions(detail):
    return model.OntoError(
        model.CATEGORY_CANNOT_JUDGE,
        "invalid %s: %s" % (DECISIONS_LABEL, detail),
        model.EXIT_CANNOT_JUDGE,
    )


def load_decisions(root):
    """Strictly load decisions.json for writing; a missing file returns empty decisions."""
    path = Path(root).joinpath(*DECISIONS_LABEL.split("/"))
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return {"promoted": {}, "dismissed": []}
    except OSError as exc:
        raise model.OntoError(
            model.CATEGORY_CANNOT_JUDGE,
            "cannot read %s: %s" % (DECISIONS_LABEL, exc.strerror or "I/O error"),
            model.EXIT_CANNOT_JUDGE,
        )
    try:
        document = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise _invalid_decisions("not valid JSON")
    if not isinstance(document, dict):
        raise _invalid_decisions("not an object")
    promoted_raw = document.get("promoted", {})
    if not isinstance(promoted_raw, dict):
        raise _invalid_decisions("promoted must be an object")
    promoted = {}
    for key, value in promoted_raw.items():
        if (
            not isinstance(key, str)
            or not key
            or not isinstance(value, str)
            or not value
        ):
            raise _invalid_decisions(
                "promoted entries must map non-empty strings to non-empty strings"
            )
        promoted[key] = value
    dismissed_raw = document.get("dismissed", [])
    if not isinstance(dismissed_raw, list) or not all(
        isinstance(item, str) and item for item in dismissed_raw
    ):
        raise _invalid_decisions("dismissed must be an array of non-empty strings")
    return {"promoted": promoted, "dismissed": list(dismissed_raw)}


def write_decisions(root, decisions):
    """Write canonical decisions.json (sorted promoted keys, sorted unique dismissed), atomically."""
    document = {
        "promoted": {
            key: decisions["promoted"][key]
            for key in sorted(decisions["promoted"])
        },
        "dismissed": sorted(set(decisions["dismissed"])),
    }
    data = (json.dumps(document, ensure_ascii=True) + "\n").encode("utf-8")
    path = Path(root).joinpath(*DECISIONS_LABEL.split("/"))
    store.write_atomic(path, data, DECISIONS_LABEL)


def load_decisions_read(root):
    """Tolerant decisions.json read for read views; missing/corrupt -> empty."""
    path = Path(root).joinpath(*DECISIONS_LABEL.split("/"))
    empty = {"promoted": {}, "dismissed": []}
    try:
        data = path.read_bytes()
    except OSError:
        return empty
    try:
        document = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return empty
    if not isinstance(document, dict):
        return empty
    promoted = {}
    promoted_raw = document.get("promoted")
    if isinstance(promoted_raw, dict):
        for key, value in promoted_raw.items():
            if isinstance(key, str) and key and isinstance(value, str) and value:
                promoted[key] = value
    dismissed = []
    dismissed_raw = document.get("dismissed")
    if isinstance(dismissed_raw, list):
        for item in dismissed_raw:
            if isinstance(item, str) and item:
                dismissed.append(item)
    return {"promoted": promoted, "dismissed": dismissed}


def _has_control(text):
    return any(ord(char) < 32 or ord(char) == 127 for char in text)


def _safe_rel_path(value):
    if not isinstance(value, str) or value == "":
        return False
    if "\\" in value or value.startswith("/") or _has_control(value):
        return False
    for part in value.split("/"):
        if part in ("", ".", ".."):
            return False
    return True


def _snippet_state(record, snapshot):
    """Return (state, reasons, freshness) for a snippet record."""
    if record.get("source_kind") == "commit":
        return "fresh", [], 2
    path_value = record.get("source_path")
    if not _safe_rel_path(path_value):
        if isinstance(path_value, str) and path_value.strip():
            label = path_value.strip()
        else:
            label = "<unknown>"
        return "stale", ["source-missing %s" % label], 0
    data = snapshot.read(path_value)
    if data is None:
        return "stale", ["source-missing %s" % path_value], 0
    expected = record.get("source_sha256")
    actual = hashlib.sha256(anchors.normalize_lf(data)).hexdigest()
    if not isinstance(expected, str) or expected != actual:
        return "stale", ["source-changed %s" % path_value], 0
    return "fresh", [], 2


def _string_list(record, key):
    raw = record.get(key)
    if not isinstance(raw, list):
        return []
    return [item.strip() for item in raw if isinstance(item, str) and item.strip()]


def candidate_views(root, snapshot=None):
    """Return usable candidate views sorted by id with status, state and fields.

    A record is usable when it has text (normalized non-empty, no control
    characters) and, for snippets, a non-empty source_ref. Promoted and
    dismissed statuses come from decisions.json; promoted wins over dismissed.
    """
    root_path = Path(root)
    if snapshot is None:
        snapshot = store.WorktreeSnapshot(root_path.resolve())
    decisions = load_decisions_read(root_path)
    records = load_candidates(root_path)
    promoted = decisions["promoted"]
    dismissed = set(decisions["dismissed"])
    views = []
    for candidate_id in sorted(records):
        kind, record = records[candidate_id]
        text = record.get("text")
        if not isinstance(text, str):
            continue
        normalized = normalize_text(text)
        if not normalized or _has_control(normalized):
            continue
        if kind == "snippet":
            source_ref = record.get("source_ref")
            if not isinstance(source_ref, str):
                continue
            source_ref = source_ref.strip()
            if not source_ref or _has_control(source_ref):
                continue
            state, reasons, freshness = _snippet_state(record, snapshot)
            term = record.get("term")
            source_kind = record.get("source_kind")
            source_path = record.get("source_path")
            view = {
                "id": candidate_id,
                "kind": "snippet",
                "state": state,
                "reasons": reasons,
                "freshness": freshness,
                "text": normalized,
                "title": default_title(normalized),
                "source": source_ref,
                "sources": [source_ref],
                "domain": None,
                "page": None,
                "anchors": [],
                "created_commit": None,
                "term": term if isinstance(term, str) else None,
                "source_kind": source_kind if isinstance(source_kind, str) else None,
                "source_path": source_path if isinstance(source_path, str) else None,
                "source_ref": source_ref,
            }
        else:
            page_raw = record.get("page")
            page_value = page_raw.strip() if isinstance(page_raw, str) and page_raw.strip() else None
            domain_raw = record.get("domain")
            domain_value = (
                domain_raw.strip()
                if isinstance(domain_raw, str) and domain_raw.strip()
                else None
            )
            if domain_value is None and page_value is not None and "/" in page_value:
                domain_value = page_value.split("/", 1)[0] or None
            commit_raw = record.get("created_commit")
            created_commit = (
                commit_raw
                if isinstance(commit_raw, str) and commit_raw != ""
                else None
            )
            source = ("commit " + created_commit) if created_commit else "uncommitted"
            view = {
                "id": candidate_id,
                "kind": "note",
                "state": "fresh",
                "reasons": [],
                "freshness": 2,
                "text": normalized,
                "title": default_title(normalized),
                "source": source,
                "sources": _string_list(record, "sources"),
                "domain": domain_value,
                "page": page_value,
                "anchors": _string_list(record, "anchors"),
                "created_commit": created_commit,
                "term": None,
                "source_kind": None,
                "source_path": None,
                "source_ref": None,
            }
        if candidate_id in promoted:
            view["status"] = "promoted"
        elif candidate_id in dismissed:
            view["status"] = "dismissed"
        else:
            view["status"] = "pending"
        view["promoted_page"] = (
            promoted.get(candidate_id) if view["status"] == "promoted" else None
        )
        views.append(view)
    return views
