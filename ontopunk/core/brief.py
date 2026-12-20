"""Brief assembly: selection, budget/truncation, Markdown rendering and payload."""

from __future__ import annotations

from . import jsonfmt, model, ranking

OMIT_REASON = "budget"
TRUNCATED_MARKER = "[truncated]"
MAX_CANDIDATES = 5


def _counters(usage_counts, target):
    entry = usage_counts.get(target)
    if not isinstance(entry, dict):
        return {"included": 0, "helpful": 0, "unhelpful": 0}
    return {
        "included": int(entry.get("included", 0)),
        "helpful": int(entry.get("helpful", 0)),
        "unhelpful": int(entry.get("unhelpful", 0)),
    }


def _page_freshness(state):
    if state == model.STATE_FRESH:
        return 2
    if state == model.STATE_STALE:
        return 0
    return 1


def _body_pairs(page):
    pairs = []
    for offset, raw in enumerate(page.body.split("\n")):
        text = raw.rstrip()
        if text.strip() == "":
            continue
        pairs.append((text, "%s:%d" % (page.path, page.body_line + offset)))
    return pairs


def _page_block(page, state, reasons, title):
    status_label = page.status if page.status is not None else "-"
    anchors_text = (
        ", ".join(anchor.text for anchor in page.anchors)
        if page.anchors
        else "none"
    )
    lines = [
        "### %s — %s [%s, %s]" % (page.id, title, status_label, state),
        "Owner: %s | Anchors: %s"
        % (page.owner if page.owner is not None else "-", anchors_text),
    ]
    if state in (model.STATE_NEEDS_REVIEW, model.STATE_STALE) and reasons:
        lines.append("Warning: " + "; ".join(reasons))
    pairs = _body_pairs(page)
    for text, citation in pairs:
        lines.append(text)
        lines.append("Source: " + citation)
    return lines, [citation for _text, citation in pairs]


def _modeled_bullets(pages_scope):
    bullets = set()
    for page, _state, _reasons in pages_scope:
        for raw in page.body.split("\n"):
            text = raw.strip()
            if text.startswith("- "):
                bullet = " ".join(text[2:].split())
                if bullet:
                    bullets.add(bullet)
    return bullets


def _page_entry(page, state, reasons, tokens, query_norm, usage_counts):
    title = page.title if page.title is not None else page.id
    tier = 2 if page.status == model.STATUS_CERTIFIED else 1
    freshness = _page_freshness(state)
    score, components = ranking.page_relevance(
        page.title,
        page.id,
        page.domain,
        page.slug,
        page.body,
        [anchor.path for anchor in page.anchors],
        tokens,
        query_norm,
    )
    counters = _counters(usage_counts, page.id)
    helpful_net = counters["helpful"] - counters["unhelpful"]
    included = counters["included"]
    block_lines, citations = _page_block(page, state, reasons, title)
    payload = {
        "id": page.id,
        "kind": "page",
        "status": page.status,
        "tier": tier,
        "state": state,
        "title": title,
        "body": page.body.rstrip("\n"),
        "source": page.path,
        "anchors": [anchor.text for anchor in page.anchors],
        "reasons": list(reasons),
        "score": score,
        "components": components,
        "citations": citations,
        "unverified": False,
        "truncated": False,
    }
    return {
        "id": page.id,
        "kind": "page",
        "state": state,
        "section": "certified" if tier == 2 else "draft",
        "score": score,
        "rank_key": ranking.result_key(
            score, tier, freshness, helpful_net, included, page.id
        ),
        "block_lines": block_lines,
        "payload": payload,
        "text": None,
    }


def _candidate_entry(view, tokens, matched_page_ids, matched_domains, usage_counts):
    score, components = ranking.candidate_relevance(
        view["kind"],
        view["text"],
        view.get("term"),
        view.get("source_path"),
        view.get("page"),
        view.get("domain"),
        tokens,
        matched_page_ids,
        matched_domains,
    )
    counters = _counters(usage_counts, view["id"])
    helpful_net = counters["helpful"] - counters["unhelpful"]
    included = counters["included"]
    line = "- [%s] %s (%s)" % (view["id"], view["text"], view["source"])
    payload = {
        "id": view["id"],
        "kind": "candidate",
        "status": "pending",
        "tier": 0,
        "state": "fresh",
        "title": view["title"],
        "body": view["text"],
        "source": view["source"],
        "anchors": [],
        "reasons": [],
        "score": score,
        "components": components,
        "citations": [],
        "unverified": True,
        "truncated": False,
    }
    return {
        "id": view["id"],
        "kind": "candidate",
        "state": "fresh",
        "section": "candidate",
        "score": score,
        "rank_key": ranking.result_key(
            score, 0, view["freshness"], helpful_net, included, view["id"]
        ),
        "block_lines": [line],
        "payload": payload,
        "text": view["text"],
    }


def _render_markdown(task, counts, items, decisions, truncated_lines):
    cert_blocks = []
    draft_blocks = []
    candidate_blocks = []
    omitted_lines = []
    for index, item in enumerate(items):
        decision = decisions[index]
        if decision == "none":
            continue
        if decision == "omitted":
            omitted_lines.append("- %s [%s]" % (item["id"], item["state"]))
            continue
        lines = item["block_lines"] if decision == "full" else truncated_lines[index]
        if item["kind"] == "candidate":
            candidate_blocks.append(lines)
        elif item["section"] == "certified":
            cert_blocks.append(lines)
        else:
            draft_blocks.append(lines)

    def section(heading, blocks):
        body = []
        for block_index, block in enumerate(blocks):
            if block_index:
                body.append("")
            body.extend(block)
        if not body:
            body = ["(none)"]
        return heading + "\n" + "\n".join(body)

    header = "\n".join(
        [
            "# ontopunk brief",
            "",
            "Task: " + (task if task is not None else "(none)"),
            "Memory: %d pages (%d certified, %d draft, %d needs-review, %d stale), "
            "%d pending candidates"
            % (
                counts["pages"],
                counts["certified"],
                counts["draft"],
                counts["needs_review"],
                counts["stale"],
                counts["candidates"],
            ),
        ]
    )
    parts = [
        header,
        section("## Certified memory", cert_blocks),
        section("## Draft memory (not certified)", draft_blocks),
        section("## Learned candidates (unverified)", candidate_blocks),
        section(
            "## Omitted (budget)",
            [omitted_lines] if omitted_lines else [],
        ),
    ]
    return "\n\n".join(parts) + "\n"


def _select(task, counts, items, max_chars):
    """Budget selection and truncation; returns markdown, items, omitted.

    Every item starts represented by its omitted line under
    ``## Omitted (budget)``; those omitted lines stay inside the budget while
    earlier items are tested. Each item is then visited once in rank order:
    upgraded to its full block when the whole document still fits, or, when
    the item is oversized on its own, to a line-boundary prefix plus
    ``[truncated]``; otherwise it stays omitted.
    """
    total = len(items)
    decisions = ["omitted"] * total
    truncated_lines = {}

    def markdown():
        return _render_markdown(task, counts, items, decisions, truncated_lines)

    def fits(index, decision, lines=None):
        previous = decisions[index]
        had_previous = index in truncated_lines
        previous_lines = truncated_lines.get(index)
        decisions[index] = decision
        if lines is not None:
            truncated_lines[index] = lines
        elif index in truncated_lines:
            del truncated_lines[index]
        ok = len(markdown()) <= max_chars
        decisions[index] = previous
        if had_previous:
            truncated_lines[index] = previous_lines
        elif index in truncated_lines:
            del truncated_lines[index]
        return ok

    def alone_length(index):
        saved_decisions = list(decisions)
        saved_lines = dict(truncated_lines)
        for position in range(total):
            decisions[position] = "none"
        truncated_lines.clear()
        decisions[index] = "full"
        result = len(markdown())
        decisions[:] = saved_decisions
        truncated_lines.clear()
        truncated_lines.update(saved_lines)
        return result

    for index, item in enumerate(items):
        if fits(index, "full"):
            decisions[index] = "full"
            truncated_lines.pop(index, None)
            continue
        if alone_length(index) > max_chars:
            block = item["block_lines"]
            chosen = None
            low, high = 1, len(block)
            while low <= high:
                middle = (low + high) // 2
                candidate = list(block[:middle]) + [TRUNCATED_MARKER]
                if fits(index, "truncated", candidate):
                    chosen = candidate
                    low = middle + 1
                else:
                    high = middle - 1
            if chosen is not None:
                decisions[index] = "truncated"
                truncated_lines[index] = chosen
                continue
        decisions[index] = "omitted"
        truncated_lines.pop(index, None)

    payload_items = []
    omitted = []
    for index, item in enumerate(items):
        if decisions[index] == "omitted":
            omitted.append({"id": item["id"], "reason": OMIT_REASON})
        else:
            payload = dict(item["payload"])
            payload["truncated"] = decisions[index] == "truncated"
            payload_items.append(payload)
    return markdown(), payload_items, omitted


def build_brief(
    task,
    domain,
    max_chars,
    rows,
    candidate_views,
    usage_counts,
    warnings,
    lint_errors,
    tokens,
    query_norm,
):
    """Assemble the ontopunk.brief/1 envelope from prepared scan data."""
    pages_scope = [
        (page, state, reasons)
        for page, state, reasons in rows
        if domain is None or page.domain == domain
    ]
    views_scope = [
        view
        for view in candidate_views
        if domain is None or view["domain"] == domain
    ]
    counts = {
        "pages": len(pages_scope),
        "certified": 0,
        "draft": 0,
        "needs_review": 0,
        "stale": 0,
        "candidates": sum(1 for view in views_scope if view["status"] == "pending"),
    }
    for _page, state, _reasons in pages_scope:
        if state == model.STATE_FRESH:
            counts["certified"] += 1
        elif state == model.STATE_NEEDS_REVIEW:
            counts["certified"] += 1
            counts["needs_review"] += 1
        elif state == model.STATE_STALE:
            counts["certified"] += 1
            counts["stale"] += 1
        else:
            counts["draft"] += 1

    pages = []
    matched_page_ids = set()
    matched_domains = set()
    for page, state, reasons in pages_scope:
        entry = _page_entry(page, state, reasons, tokens, query_norm, usage_counts)
        if entry["score"] > 0:
            matched_page_ids.add(page.id)
            matched_domains.add(page.domain)
        if task is not None and entry["score"] == 0:
            continue
        pages.append(entry)
    pages.sort(key=lambda entry: entry["rank_key"])

    bullets = _modeled_bullets(pages_scope)
    candidates = []
    for view in views_scope:
        if view["status"] != "pending" or view["freshness"] != 2:
            continue
        entry = _candidate_entry(
            view, tokens, matched_page_ids, matched_domains, usage_counts
        )
        if task is not None and entry["score"] == 0:
            continue
        if entry["text"] in bullets:
            continue
        candidates.append(entry)
    candidates.sort(key=lambda entry: entry["rank_key"])
    candidates = candidates[:MAX_CANDIDATES]

    items = pages + candidates
    markdown, payload_items, omitted = _select(task, counts, items, max_chars)
    return jsonfmt.brief(
        task,
        domain,
        max_chars,
        counts,
        markdown,
        payload_items,
        omitted,
        warnings,
        lint_errors,
    )
