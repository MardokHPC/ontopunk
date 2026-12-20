"""Graph payload for the desktop memory map: domains -> pages -> anchors."""

from __future__ import annotations

from . import anchors as anchor_lib
from . import jsonfmt


def build_graph(scan, rows, domain_filter=None):
    """Build ontopunk.graph/1 from a loaded memory scan and page rows.

    Nodes: domains (name order), pages (id order), anchors (anchor text order).
    Edges: domain -> page for every included page, page -> anchor for every
    valid anchor of an included page, sorted by edge id. An anchor string used
    by several pages is one shared anchor node.
    """
    if domain_filter is None:
        domain_names = list(scan.domains)
    else:
        domain_names = [domain_filter] if domain_filter in scan.domains else []
    allowed = set(domain_names)
    filtered = [
        (page, state, reasons)
        for page, state, reasons in rows
        if page.domain in allowed
    ]
    filtered.sort(key=lambda item: item[0].id)

    nodes = []
    for name in sorted(domain_names):
        document = scan.domain_docs.get(name)
        nodes.append(
            {
                "id": "domain:" + name,
                "type": "domain",
                "label": name,
                "name": name,
                "steward": document.steward if document is not None else None,
                "scope": document.scope if document is not None else None,
            }
        )
    for page, state, reasons in filtered:
        nodes.append(
            {
                "id": "page:" + page.id,
                "type": "page",
                "label": page.title if page.title is not None else page.id,
                "page": page.id,
                "domain": page.domain,
                "slug": page.slug,
                "path": page.path,
                "title": page.title,
                "status": page.status,
                "state": state,
                "reasons": list(reasons),
            }
        )

    anchors_by_text = {}
    for page, _state, _reasons in filtered:
        for anchor in page.anchors:
            if anchor.text not in anchors_by_text:
                anchors_by_text[anchor.text] = anchor
    for text in sorted(anchors_by_text):
        anchor = anchors_by_text[text]
        data = scan.snapshot.read(anchor.path)
        missing = data is None or (
            anchor.symbol is not None
            and not anchor_lib.symbol_resolves(anchor.path, data, anchor.symbol)
        )
        nodes.append(
            {
                "id": "anchor:" + text,
                "type": "anchor",
                "label": text,
                "anchor": text,
                "path": anchor.path,
                "symbol": anchor.symbol,
                "missing": bool(missing),
            }
        )

    edges = []
    for page, _state, _reasons in filtered:
        edges.append(
            {
                "id": "edge:domain:%s->page:%s" % (page.domain, page.id),
                "source": "domain:" + page.domain,
                "target": "page:" + page.id,
                "kind": "domain-page",
            }
        )
        for anchor in page.anchors:
            edges.append(
                {
                    "id": "edge:page:%s->anchor:%s" % (page.id, anchor.text),
                    "source": "page:" + page.id,
                    "target": "anchor:" + anchor.text,
                    "kind": "page-anchor",
                }
            )
    edges.sort(key=lambda edge: edge["id"])
    return jsonfmt.graph(domain_filter, nodes, edges)
