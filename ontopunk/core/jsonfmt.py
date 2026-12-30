"""Versioned JSON envelopes: one builder per document.

Within major version 1 fields may be added; removing, renaming, retyping or
changing the meaning of a field requires a new major and updated contracts.
"""

from __future__ import annotations

from . import model

SCHEMA_REVIEW = "ontopunk.review/1"
SCHEMA_DOMAINS = "ontopunk.domains/1"
SCHEMA_DOMAIN = "ontopunk.domain/1"
SCHEMA_CHECK = "ontopunk.check/2"
SCHEMA_INBOX = "ontopunk.inbox/1"
SCHEMA_INIT = "ontopunk.init/1"
SCHEMA_REVISE = "ontopunk.revise/1"
SCHEMA_PAGE = "ontopunk.page/1"
SCHEMA_CANDIDATES = "ontopunk.candidates/1"
SCHEMA_GRAPH = "ontopunk.graph/1"
SCHEMA_BRIEF = "ontopunk.brief/1"
SCHEMA_SEARCH = "ontopunk.search/1"
SCHEMA_FEEDBACK = "ontopunk.feedback/1"
SCHEMA_USAGE = "ontopunk.usage/1"
SCHEMA_LEARN = "ontopunk.learn/1"
SCHEMA_INSTALL_CHAT = "ontopunk.install_chat/1"
SCHEMA_REPOS = "ontopunk.repos/1"
SCHEMA_REPOS_CHANGE = "ontopunk.repos_change/1"
SCHEMA_KNOWLEDGE_STATE = "ontopunk.knowledge_state/1"
SCHEMA_KNOWLEDGE_EVENT = "ontopunk.knowledge_event/1"
SCHEMA_KNOWLEDGE_INBOX = "ontopunk.knowledge_inbox/1"
SCHEMA_KNOWLEDGE_GRAPH = "ontopunk.knowledge_graph/1"
SCHEMA_KNOWLEDGE_KEYS = "ontopunk.knowledge_keys/1"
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


def check(ok, lint, info):
    return {
        "schema": SCHEMA_CHECK,
        "ok": bool(ok),
        "lint": lint,
        "info": info,
    }


def inbox(counts, sections, lint):
    return {
        "schema": SCHEMA_INBOX,
        "counts": counts,
        "sections": sections,
        "lint": lint,
    }


def init(created, existing, gitignore, domain):
    return {
        "schema": SCHEMA_INIT,
        "created": list(created),
        "existing": list(existing),
        "gitignore": gitignore,
        "domain": domain,
    }


def revise(action, target, page, path, status, state, candidate_id, certified_commit):
    return {
        "schema": SCHEMA_REVISE,
        "action": action,
        "target": target,
        "page": page,
        "path": path,
        "status": status,
        "state": state,
        "candidate_id": candidate_id,
        "certified_commit": certified_commit,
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


def page(page_id, domain, slug, path, state, reasons, header, sections, anchors, lint):
    return {
        "schema": SCHEMA_PAGE,
        "id": page_id,
        "domain": domain,
        "slug": slug,
        "path": path,
        "state": state,
        "reasons": list(reasons),
        "header": header,
        "sections": sections,
        "anchors": anchors,
        "lint": lint,
    }


def candidates(status_filter, counts, items):
    return {
        "schema": SCHEMA_CANDIDATES,
        "status_filter": status_filter,
        "counts": counts,
        "candidates": items,
    }


def graph(domain_filter, nodes, edges):
    return {
        "schema": SCHEMA_GRAPH,
        "domain_filter": domain_filter,
        "nodes": nodes,
        "edges": edges,
    }


def brief(task, domain, max_chars, counts, markdown, items, omitted, warnings, lint_errors):
    return {
        "schema": SCHEMA_BRIEF,
        "task": task,
        "domain": domain,
        "max_chars": max_chars,
        "counts": counts,
        "markdown": markdown,
        "items": items,
        "omitted": omitted,
        "warnings": list(warnings),
        "lint_errors": lint_errors,
    }


def search(query, tokens, domain, status, kind, limit, counts, results, warnings):
    return {
        "schema": SCHEMA_SEARCH,
        "query": query,
        "tokens": list(tokens),
        "domain": domain,
        "status": status,
        "kind": kind,
        "limit": limit,
        "counts": counts,
        "results": results,
        "warnings": list(warnings),
    }


def feedback(target, target_kind, kind, written, warning, counters):
    return {
        "schema": SCHEMA_FEEDBACK,
        "target": target,
        "target_kind": target_kind,
        "kind": kind,
        "written": bool(written),
        "warning": warning,
        "counters": counters,
    }


def usage(ids, written, warning, counts):
    return {
        "schema": SCHEMA_USAGE,
        "ids": list(ids),
        "written": bool(written),
        "warning": warning,
        "counts": counts,
    }


def learn(history, include, exclude, path, counts, snippets):
    return {
        "schema": SCHEMA_LEARN,
        "history": history,
        "include": list(include),
        "exclude": list(exclude),
        "path": path,
        "counts": counts,
        "snippets": snippets,
    }


def install_chat(home, entries, counts, message):
    return {
        "schema": SCHEMA_INSTALL_CHAT,
        "home": home,
        "entries": list(entries),
        "counts": counts,
        "message": message,
    }


def repos(counts, entries, warning):
    return {
        "schema": SCHEMA_REPOS,
        "counts": counts,
        "repos": list(entries),
        "warning": warning,
    }


def repos_change(action, path, changed):
    return {
        "schema": SCHEMA_REPOS_CHANGE,
        "action": action,
        "path": path,
        "changed": bool(changed),
    }


def knowledge_state(states, affected, proofs, impact):
    return {
        "schema": SCHEMA_KNOWLEDGE_STATE,
        "states": dict(states),
        "affected": list(affected),
        "proofs": dict(proofs),
        "impact": dict(impact),
    }


def knowledge_event(event_type, event, created, target):
    return {
        "schema": SCHEMA_KNOWLEDGE_EVENT,
        "type": event_type,
        "event": event,
        "created": bool(created),
        "target": target,
    }


def knowledge_inbox(counts, sections):
    return {
        "schema": SCHEMA_KNOWLEDGE_INBOX,
        "counts": dict(counts),
        "sections": {key: list(value) for key, value in sections.items()},
    }


def knowledge_graph(nodes, edges, impact):
    return {
        "schema": SCHEMA_KNOWLEDGE_GRAPH,
        "nodes": list(nodes),
        "edges": list(edges),
        "impact": dict(impact),
    }


def knowledge_keys(keys):
    return {
        "schema": SCHEMA_KNOWLEDGE_KEYS,
        "keys": list(keys),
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
