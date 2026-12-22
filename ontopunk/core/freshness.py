"""Freshness states and reasons computed from content hashes and symbol checks."""

from __future__ import annotations

from . import anchors, model


def compute_state(page, snapshot):
    """Return (state, reasons) for a page against the snapshot."""
    if page.status != model.STATUS_CERTIFIED:
        return model.STATE_DRAFT, []
    missing = missing_reasons(page, snapshot)
    if missing:
        return model.STATE_STALE, missing
    reasons = []
    for anchor in page.anchors:
        data = snapshot.read(anchor.path)
        actual = anchors.hash_bytes(data)
        if page.certified_anchors_map.get(anchor.text) != actual:
            reasons.append("anchor-changed %s" % anchor.text)
    if page.certified_body != anchors.hash_bytes(page.body_bytes):
        reasons.append("body-changed")
    if reasons:
        return model.STATE_NEEDS_REVIEW, reasons
    return model.STATE_FRESH, []


def missing_reasons_for_anchors(anchor_list, snapshot):
    """Missing anchor paths and symbols for an anchor list (deduplicated paths)."""
    reasons = []
    missing_paths = set()
    for anchor in anchor_list:
        data = snapshot.read(anchor.path)
        if data is None:
            if anchor.path not in missing_paths:
                missing_paths.add(anchor.path)
                reasons.append("anchor-missing %s" % anchor.path)
            continue
        if anchor.symbol is not None and not anchors.symbol_resolves(
            anchor.path, data, anchor.symbol
        ):
            reasons.append("symbol-missing %s" % anchor.text)
    return reasons


def missing_reasons(page, snapshot):
    """Missing anchor paths and symbols in anchor order (deduplicated paths)."""
    return missing_reasons_for_anchors(page.anchors, snapshot)


def unresolved_anchor_reasons(page, snapshot):
    """Missing anchor paths or symbols on a draft page (reported as info rows)."""
    return missing_reasons(page, snapshot)
