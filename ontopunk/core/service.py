"""Typed service API called by the CLI; the only entry to core logic."""

from __future__ import annotations

from . import checks, freshness, jsonfmt, model, store


def init(root, domain=None):
    """Create memory/, memory/README.md, .onto/ and the .gitignore entry (idempotent)."""
    return store.initialize(root, domain)


def review(root):
    """Return the ontopunk.review/1 dashboard envelope."""
    scan = store.load_memory(root)
    lint = checks.lint_memory(scan)
    rows, counts, domain_counts = _analyze_pages(scan)
    by_state = {"fresh": [], "needs_review": [], "stale": [], "draft": []}
    for page, state, reasons in rows:
        by_state[model.STATE_COUNT_KEYS[state]].append(
            _page_summary(page, state, reasons)
        )
    domain_list = _domain_summaries(scan, domain_counts)
    pending = store.pending_candidates(root)
    return jsonfmt.review(
        counts, domain_list, by_state, pending, [issue.as_dict() for issue in lint]
    )


def domain_list(root):
    """Return the ontopunk.domains/1 envelope."""
    scan = store.load_memory(root)
    lint = checks.lint_memory(scan)
    _rows, counts, domain_counts = _analyze_pages(scan)
    domain_list = _domain_summaries(scan, domain_counts)
    return jsonfmt.domains(counts, domain_list, [issue.as_dict() for issue in lint])


def domain_detail(root, name):
    """Return the ontopunk.domain/1 envelope for one domain; unknown domain raises exit 2."""
    scan = store.load_memory(root)
    if not isinstance(name, str) or not model.is_valid_name(name) or name not in scan.domains:
        raise model.OntoError(
            model.CATEGORY_CANNOT_JUDGE,
            "unknown domain: %s" % name,
            model.EXIT_CANNOT_JUDGE,
        )
    lint = checks.lint_memory(scan)
    rows, _counts, domain_counts = _analyze_pages(scan)
    pages = [
        _page_summary(page, state, reasons)
        for page, state, reasons in rows
        if page.domain == name
    ]
    prefix = "memory/%s/" % name
    domain_lint = [issue.as_dict() for issue in lint if issue.path.startswith(prefix)]
    summary = _domain_summary(scan, name, domain_counts[name])
    return jsonfmt.domain(summary, pages, domain_lint)


def check(root, staged=False):
    """Return the ontopunk.check/1 envelope for the working tree."""
    if staged:
        raise model.OntoError(
            model.CATEGORY_CANNOT_JUDGE,
            "onto check --staged is available from M5",
            model.EXIT_CANNOT_JUDGE,
        )
    return checks.check_worktree(root)


def _analyze_pages(scan):
    """Compute states and counts once for review, domains and domain views."""
    counts = model.empty_counts()
    domain_counts = {}
    for name in scan.domains:
        domain_counts[name] = model.empty_counts()
    rows = []
    for page in scan.pages:
        state, reasons = freshness.compute_state(page, scan.snapshot)
        rows.append((page, state, reasons))
        key = model.STATE_COUNT_KEYS[state]
        counts["pages"] += 1
        counts[key] += 1
        current = domain_counts.get(page.domain)
        if current is None:
            current = model.empty_counts()
            domain_counts[page.domain] = current
        current["pages"] += 1
        current[key] += 1
    return rows, counts, domain_counts


def _domain_summaries(scan, domain_counts):
    return [
        _domain_summary(scan, name, domain_counts[name]) for name in scan.domains
    ]


def _page_summary(page, state, reasons):
    return {
        "id": page.id,
        "domain": page.domain,
        "slug": page.slug,
        "path": page.path,
        "title": page.title,
        "owner": page.owner,
        "status": page.status,
        "state": state,
        "reasons": list(reasons),
    }


def _domain_summary(scan, name, counts):
    document = scan.domain_docs.get(name)
    steward = document.steward if document is not None else None
    scope = document.scope if document is not None else None
    return {"name": name, "steward": steward, "scope": scope, "counts": counts}
