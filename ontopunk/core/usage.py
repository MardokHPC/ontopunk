"""Local usage counters in .onto/usage.json: included, helpful, unhelpful."""

from __future__ import annotations

import json
from pathlib import Path

from . import store

USAGE_LABEL = ".onto/usage.json"
COUNTER_KEYS = ("included", "helpful", "unhelpful")
CORRUPT_WARNING = "corrupt .onto/usage.json: treated as empty"


def empty_usage():
    return {"format": 1, "counts": {}}


def counters_zero():
    return {"included": 0, "helpful": 0, "unhelpful": 0}


def _valid_count(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _parse_usage(data):
    try:
        document = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        return None
    if not isinstance(document, dict):
        return None
    fmt = document.get("format")
    if not isinstance(fmt, int) or isinstance(fmt, bool) or fmt != 1:
        return None
    raw_counts = document.get("counts")
    if not isinstance(raw_counts, dict):
        return None
    counts = {}
    for key, entry in raw_counts.items():
        if not isinstance(key, str) or not key or not isinstance(entry, dict):
            return None
        counter = {}
        for name in COUNTER_KEYS:
            value = entry.get(name, 0)
            if not _valid_count(value):
                return None
            counter[name] = value
        counts[key] = counter
    return {"format": 1, "counts": counts}


def load_usage(root):
    """Return (usage, warning); missing file is empty, corrupt/unreadable warns."""
    path = Path(root).joinpath(*USAGE_LABEL.split("/"))
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return empty_usage(), None
    except OSError as exc:
        return empty_usage(), "cannot read %s: %s" % (
            USAGE_LABEL,
            exc.strerror or "I/O error",
        )
    parsed = _parse_usage(data)
    if parsed is None:
        return empty_usage(), CORRUPT_WARNING
    return parsed, None


def canonical_usage(usage):
    """Return a new usage dict with counts sorted by id and all counters present."""
    counts = {}
    for key in sorted(usage.get("counts", {})):
        entry = usage["counts"][key]
        counts[key] = {
            name: int(entry.get(name, 0)) for name in COUNTER_KEYS
        }
    return {"format": 1, "counts": counts}


def canonical_bytes(usage):
    return (json.dumps(canonical_usage(usage), ensure_ascii=True) + "\n").encode("utf-8")


def write_usage(root, usage):
    path = Path(root).joinpath(*USAGE_LABEL.split("/"))
    store.write_atomic(path, canonical_bytes(usage), USAGE_LABEL)


def counters_for(usage, target):
    entry = usage.get("counts", {}).get(target)
    if not isinstance(entry, dict):
        return counters_zero()
    return {name: int(entry.get(name, 0)) for name in COUNTER_KEYS}


def increment_included(usage, ids):
    """Return new usage with included += 1 for each id in ids."""
    updated = canonical_usage(usage)
    counts = updated["counts"]
    for target in ids:
        entry = counts.get(target)
        if entry is None:
            entry = counters_zero()
            counts[target] = entry
        entry["included"] += 1
    return updated


def increment_counter(usage, target, kind):
    """Return new usage with helpful or unhelpful += 1 for target."""
    updated = canonical_usage(usage)
    counts = updated["counts"]
    entry = counts.get(target)
    if entry is None:
        entry = counters_zero()
        counts[target] = entry
    entry[kind] += 1
    return updated
