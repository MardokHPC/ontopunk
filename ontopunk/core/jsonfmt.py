"""Versioned JSON envelopes: one builder per document.

Within major version 1 fields may be added; removing, renaming, retyping or
changing the meaning of a field requires a new major and updated contracts.
"""

from __future__ import annotations

from . import model

SCHEMA_REVIEW = "ontopunk.review/1"
SCHEMA_DOMAINS = "ontopunk.domains/1"
SCHEMA_DOMAIN = "ontopunk.domain/1"
SCHEMA_CHECK = "ontopunk.check/1"
SCHEMA_NOTE = "ontopunk.note/1"
SCHEMA_CERTIFY = "ontopunk.certify/1"
SCHEMA_DISCARD = "ontopunk.discard/1"
SCHEMA_ERROR = "ontopunk.error/1"


def review(counts, domains, by_state, pending_candidates, lint):
    return {
        "schema": SCHEMA_REVIEW,
        "counts": counts,
        "domains": domains,
        "by_state": by_state,
        "pending_candidates": pending_candidates,
        "lint": lint,
    }


def domains(counts, domain_list, lint):
    return {
        "schema": SCHEMA_DOMAINS,
        "counts": counts,
        "domains": domain_list,
        "lint": lint,
    }


def domain(domain_summary, pages, lint):
    return {
        "schema": SCHEMA_DOMAIN,
        "domain": domain_summary,
        "pages": pages,
        "lint": lint,
    }


def check(ok, snapshot, committed, violations, warnings, lint):
    return {
        "schema": SCHEMA_CHECK,
        "ok": bool(ok),
        "snapshot": snapshot,
        "committed": bool(committed),
        "violations": violations,
        "warnings": warnings,
        "lint": lint,
    }


def note(note_id, text, domain, page, anchors, sources, created_commit, created):
    return {
        "schema": SCHEMA_NOTE,
        "id": note_id,
        "kind": "note",
        "text": text,
        "domain": domain,
        "page": page,
        "anchors": list(anchors),
        "sources": list(sources),
        "created_commit": created_commit,
        "created": bool(created),
    }


def certify(action, page, path, status, state, candidate_id, certified_commit):
    return {
        "schema": SCHEMA_CERTIFY,
        "action": action,
        "page": page,
        "path": path,
        "status": status,
        "state": state,
        "candidate_id": candidate_id,
        "certified_commit": certified_commit,
    }


def discard(candidate_id, kind, newly_dismissed):
    return {
        "schema": SCHEMA_DISCARD,
        "id": candidate_id,
        "kind": kind,
        "newly_dismissed": bool(newly_dismissed),
    }


def error(category, message, exit_code):
    if (category, exit_code) not in (
        (model.CATEGORY_VIOLATION, model.EXIT_VIOLATION),
        (model.CATEGORY_CANNOT_JUDGE, model.EXIT_CANNOT_JUDGE),
    ):
        raise ValueError("invalid error envelope category/exit_code pair")
    return {
        "schema": SCHEMA_ERROR,
        "category": category,
        "message": message,
        "exit_code": exit_code,
    }
