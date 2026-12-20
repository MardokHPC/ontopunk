"""Local candidate records: note ids, notes.jsonl, snippet lookup and decisions.json."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from . import model, store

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
