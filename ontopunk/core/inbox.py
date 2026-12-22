"""The single inbox producer: ontopunk.inbox/1 and the exact count N."""

from __future__ import annotations

from . import anchors, candidates, checks, freshness, gitscan, jsonfmt, model, store


def inbox(root):
    """Return the ontopunk.inbox/1 envelope for the working tree (read-only, pure).

    N = P + R + D: pending usable candidate views (notes + snippets) +
    certified pages whose working-tree state is needs-review or stale +
    pages whose state is draft.
    """
    scan = store.load_memory(root)
    lint = checks.lint_memory(scan)
    steward_by_domain = {}
    for name in scan.domain_docs:
        document = scan.domain_docs[name]
        if document.steward:
            steward_by_domain[name] = document.steward

    proposal_cards = []
    views = candidates.candidate_views(str(scan.root), scan.snapshot)
    for view in views:
        if view["status"] != "pending":
            continue
        proposal_cards.append(_proposal_card(view, scan, steward_by_domain))
    proposal_cards.sort(key=lambda card: card["id"])

    needs_review_cards = []
    new_page_cards = []
    for page in scan.pages:
        state, reasons = freshness.compute_state(page, scan.snapshot)
        if page.status == model.STATUS_CERTIFIED and state in (
            model.STATE_NEEDS_REVIEW,
            model.STATE_STALE,
        ):
            needs_review_cards.append(
                _page_card(scan, page, state, reasons, steward_by_domain)
            )
        elif state == model.STATE_DRAFT:
            new_page_cards.append(
                _page_card(scan, page, state, reasons, steward_by_domain)
            )
    needs_review_cards.sort(
        key=lambda card: (
            0 if card["state"] == model.STATE_STALE else 1,
            card["id"],
        )
    )
    new_page_cards.sort(key=lambda card: card["id"])

    counts = {
        "proposals": len(proposal_cards),
        "needs_review": len(needs_review_cards),
        "new_pages": len(new_page_cards),
        "total": len(proposal_cards) + len(needs_review_cards) + len(new_page_cards),
    }
    sections = {
        "proposals": proposal_cards,
        "needs_review": needs_review_cards,
        "new_pages": new_page_cards,
    }
    return jsonfmt.inbox(counts, sections, [issue.as_dict() for issue in lint])


def _proposal_card(view, scan, steward_by_domain):
    parsed_anchors = []
    seen_anchors = set()
    for raw in view.get("anchors", []):
        text_value = raw.strip() if isinstance(raw, str) else ""
        if not text_value or text_value in seen_anchors:
            continue
        try:
            parsed = anchors.parse_anchor(text_value)
        except ValueError:
            continue
        seen_anchors.add(text_value)
        parsed_anchors.append(parsed)
    anchor_texts = [anchor.text for anchor in parsed_anchors]
    files = []
    for anchor in parsed_anchors:
        if anchor.path not in files:
            files.append(anchor.path)
    if view["kind"] == "snippet":
        source_path = view.get("source_path")
        if isinstance(source_path, str) and source_path and source_path not in files:
            files.append(source_path)

    missing = []
    domain = view["domain"]
    if domain is None:
        missing.append("domain is required")
    elif not model.is_valid_name(domain):
        domain = None
        missing.append("invalid domain stored on candidate")
    slug = view["id"]
    if not model.is_valid_name(slug):
        missing.append("candidate id is not a valid page slug")
    owner = steward_by_domain.get(domain) if domain is not None else None
    if owner is None:
        missing.append("owner is required (no domain steward)")
    if not anchor_texts:
        missing.append("at least one anchor is required")
    defaults = {
        "domain": domain,
        "slug": slug,
        "title": view["title"],
        "owner": owner,
        "anchors": list(anchor_texts),
        "ready": not missing,
        "missing": missing,
    }
    return {
        "id": view["id"],
        "kind": view["kind"],
        "text": view["text"],
        "title": view["title"],
        "source": view["source"],
        "sources": list(view["sources"]),
        "domain": view["domain"],
        "page_hint": view["page"],
        "anchors": list(anchor_texts),
        "files": files,
        "diff": [],
        "state": view["state"],
        "reasons": list(view["reasons"]),
        "defaults": defaults,
    }


def _page_card(scan, page, state, reasons, steward_by_domain):
    anchor_cards = []
    files = []
    diff = []
    seen_paths = set()
    for anchor in page.anchors:
        file_data = scan.snapshot.read(anchor.path)
        exists = file_data is not None
        anchor_reasons = []
        if file_data is None:
            anchor_state = "missing"
            anchor_reasons = ["anchor-missing %s" % anchor.path]
        elif anchor.symbol is not None and not anchors.symbol_resolves(
            anchor.path, file_data, anchor.symbol
        ):
            anchor_state = "missing"
            anchor_reasons = ["symbol-missing %s" % anchor.text]
        elif page.status != model.STATUS_CERTIFIED:
            anchor_state = "draft"
        elif page.certified_anchors_map.get(anchor.text) == anchors.hash_bytes(
            file_data
        ):
            anchor_state = "fresh"
        else:
            anchor_state = "changed"
            anchor_reasons = ["anchor-changed %s" % anchor.text]
        anchor_cards.append(
            {
                "text": anchor.text,
                "path": anchor.path,
                "symbol": anchor.symbol,
                "state": anchor_state,
                "exists": exists,
                "reasons": anchor_reasons,
            }
        )
        if anchor.path not in seen_paths:
            seen_paths.add(anchor.path)
            files.append(anchor.path)
            view = gitscan.anchor_view(scan.root, anchor.path)
            diff.append(
                {"path": anchor.path, "kind": view["kind"], "text": view["text"]}
            )

    domain = page.domain
    slug = page.slug
    steward = steward_by_domain.get(domain)
    owner = page.owner if page.owner else steward
    missing = []
    if not model.is_valid_name(domain) or not model.is_valid_name(slug):
        missing.append("invalid page id")
    if not owner:
        missing.append("owner is required")
    if not page.anchors:
        missing.append("at least one anchor is required")
    else:
        missing.extend(
            freshness.missing_reasons_for_anchors(page.anchors, scan.snapshot)
        )
    defaults = {
        "domain": domain,
        "slug": slug,
        "title": page.title,
        "owner": owner,
        "anchors": [anchor.text for anchor in page.anchors],
        "ready": not missing,
        "missing": missing,
    }
    return {
        "id": page.id,
        "kind": "page",
        "path": page.path,
        "title": page.title,
        "owner": page.owner,
        "status": page.status,
        "state": state,
        "reasons": list(reasons),
        "text": page.body,
        "anchors": anchor_cards,
        "files": files,
        "diff": diff,
        "defaults": defaults,
    }
