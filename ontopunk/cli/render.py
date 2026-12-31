"""Text renderers and JSON serialization for the CLI; no file access, no logic."""

from __future__ import annotations

import json


def dump_json(payload):
    return json.dumps(payload, ensure_ascii=True, indent=2) + "\n"


def _or_dash(value):
    return "-" if value is None else value


def _counts_text(counts):
    return "pages %d (fresh %d, needs-review %d, stale %d, draft %d)" % (
        counts["pages"],
        counts["fresh"],
        counts["needs_review"],
        counts["stale"],
        counts["draft"],
    )


def _domain_line(domain):
    return "%s | steward: %s | scope: %s | %s" % (
        domain["name"],
        _or_dash(domain["steward"]),
        _or_dash(domain["scope"]),
        _counts_text(domain["counts"]),
    )


def _lint_lines(lint):
    return ["%s:%d: %s" % (item["path"], item["line"], item["message"]) for item in lint]


def _gnosis_init_lines(gnosis):
    lines = ["gnosis:"]
    human = None
    for entry in gnosis["keys"]:
        label = "created" if entry["created"] else "existing"
        lines.append(
            "  key %s %s %s" % (entry["role"], entry["fingerprint"], label)
        )
        if entry["role"] == "human":
            human = entry["fingerprint"]
    vocab = gnosis["vocab"]
    label = "created" if vocab["created"] else "existing"
    lines.append(
        "  vocab %s@%d %s %s"
        % (vocab["name"], vocab["version"], vocab["digest"], label)
    )
    statement = gnosis["statement"]
    label = "created" if statement["created"] else "existing"
    lines.append(
        "  statement %s %s %s"
        % (statement["id"], statement["state"], label)
    )
    lines.append("  next: onto knowledge state")
    lines.append("  next: onto ui --repo .")
    if human is not None:
        lines.append(
            '  next: onto knowledge doubt %s --actor %s --reason "..."'
            % (statement["id"], human)
        )
        lines.append(
            "  next: onto knowledge resolve <doubt-id> --actor %s "
            "--outcome cleared --basis decision" % human
        )
    return lines


def render_init(result):
    lines = []
    for path in result["created"]:
        lines.append("created " + path)
    for path in result["existing"]:
        lines.append("existing " + path)
    state = result["gitignore"]
    if state == "created":
        lines.append("created .gitignore")
    elif state == "updated":
        lines.append("updated .gitignore")
    else:
        lines.append(".gitignore already ignores .onto/")
    if result.get("gnosis"):
        lines.extend(_gnosis_init_lines(result["gnosis"]))
    return "\n".join(lines) + "\n"


def render_repos(payload):
    counts = payload["counts"]
    lines = [
        "repos: %d (ready %d, missing %d, uninitialized %d)"
        % (counts["total"], counts["ready"], counts["missing"], counts["uninitialized"])
    ]
    if not payload["repos"]:
        lines.append(
            "no repositories registered (run onto init in a repository, or onto repos add PATH)"
        )
    for entry in payload["repos"]:
        lines.append("  %s | %s | %s" % (entry["state"], entry["name"], entry["path"]))
    return "\n".join(lines) + "\n"


def render_repos_change(payload):
    if payload["action"] == "added":
        line = "%s %s" % (
            "added" if payload["changed"] else "already registered",
            payload["path"],
        )
    else:
        line = "%s %s" % (
            "removed" if payload["changed"] else "not registered",
            payload["path"],
        )
    return line + "\n"


def render_review(payload):
    counts = payload["counts"]
    lines = ["memory: " + _counts_text(counts)]
    lines.append("domains: %d" % len(payload["domains"]))
    for domain in payload["domains"]:
        lines.append("  " + _domain_line(domain))
    lines.append("pages by state:")
    labels = (
        ("fresh", "fresh"),
        ("needs_review", "needs-review"),
        ("stale", "stale"),
        ("draft", "draft"),
    )
    for key, label in labels:
        items = payload["by_state"][key]
        if not items:
            lines.append("  %s: none" % label)
        for page in items:
            lines.append(
                "  %s | %s | %s | status: %s | owner: %s | %s"
                % (
                    label,
                    page["id"],
                    _or_dash(page["title"]),
                    _or_dash(page["status"]),
                    _or_dash(page["owner"]),
                    page["path"],
                )
            )
            for reason in page["reasons"]:
                lines.append("    - " + reason)
    pending = payload["pending_candidates"]
    lines.append(
        "pending candidates: %d (notes %d, snippets %d)"
        % (pending["total"], pending["notes"], pending["snippets"])
    )
    if payload["lint"]:
        lines.append("lint:")
        lines.extend(_lint_lines(payload["lint"]))
    else:
        lines.append("lint: clean")
    return "\n".join(lines) + "\n"


def render_domains(payload):
    counts = payload["counts"]
    lines = ["domains: %d" % len(payload["domains"]), _counts_text(counts)]
    if not payload["domains"]:
        lines.append("no domains (run onto init --domain NAME)")
    for domain in payload["domains"]:
        lines.append(_domain_line(domain))
    if payload["lint"]:
        lines.append("lint:")
        lines.extend(_lint_lines(payload["lint"]))
    else:
        lines.append("lint: clean")
    return "\n".join(lines) + "\n"


def render_domain(payload):
    domain = payload["domain"]
    lines = [
        "domain: %s" % domain["name"],
        "steward: %s" % _or_dash(domain["steward"]),
        "scope: %s" % _or_dash(domain["scope"]),
        _counts_text(domain["counts"]),
    ]
    if not payload["pages"]:
        lines.append("no pages")
    for page in payload["pages"]:
        lines.append(
            "%s | %s | %s | %s | %s"
            % (
                page["id"],
                _or_dash(page["status"]),
                page["state"],
                _or_dash(page["title"]),
                page["path"],
            )
        )
        for reason in page["reasons"]:
            lines.append("  - " + reason)
    if payload["lint"]:
        lines.append("lint:")
        lines.extend(_lint_lines(payload["lint"]))
    else:
        lines.append("lint: clean")
    return "\n".join(lines) + "\n"


def render_note(payload):
    lines = [
        "%s note %s" % ("created" if payload["created"] else "existing", payload["id"]),
        "text: " + payload["text"],
    ]
    if payload["domain"] is not None:
        lines.append("domain: " + payload["domain"])
    if payload["page"] is not None:
        lines.append("page: " + payload["page"])
    if payload["anchors"]:
        lines.append("anchors: " + ", ".join(payload["anchors"]))
    if payload["sources"]:
        lines.append("sources: " + ", ".join(payload["sources"]))
    commit = payload["created_commit"]
    lines.append("commit: " + (commit if commit is not None else "uncommitted"))
    return "\n".join(lines) + "\n"


def render_certify(payload):
    lines = [
        "%s page %s (%s, %s) at %s"
        % (
            payload["action"],
            payload["page"],
            payload["status"],
            payload["state"],
            payload["path"],
        )
    ]
    if payload["candidate_id"] is not None:
        lines.append("candidate: " + payload["candidate_id"])
    if payload["certified_commit"] is not None:
        lines.append("certified_commit: " + payload["certified_commit"])
    return "\n".join(lines) + "\n"


def render_revise(payload):
    lines = [
        "revised page %s (%s, %s) at %s"
        % (payload["page"], payload["status"], payload["state"], payload["path"])
    ]
    if payload["candidate_id"] is not None:
        lines.append("candidate: " + payload["candidate_id"])
    if payload["certified_commit"] is not None:
        lines.append("certified_commit: " + payload["certified_commit"])
    return "\n".join(lines) + "\n"


def render_inbox(payload):
    counts = payload["counts"]
    lines = [
        "inbox: %d (proposals %d, needs review %d, new pages %d)"
        % (
            counts["total"],
            counts["proposals"],
            counts["needs_review"],
            counts["new_pages"],
        )
    ]
    for key, label in (
        ("proposals", "proposals"),
        ("needs_review", "needs review"),
        ("new_pages", "new pages"),
    ):
        items = payload["sections"][key]
        if not items:
            lines.append("%s: none" % label)
            continue
        lines.append("%s:" % label)
        for card in items:
            if card["kind"] == "page":
                lines.append(
                    "  page %s — %s [%s, %s] %s"
                    % (
                        card["id"],
                        _or_dash(card["title"]),
                        _or_dash(card["status"]),
                        card["state"],
                        card["path"],
                    )
                )
                anchors_text = ", ".join(item["text"] for item in card["anchors"])
            else:
                lines.append(
                    "  %s %s — %s [%s] %s"
                    % (
                        card["kind"],
                        card["id"],
                        card["title"],
                        card["state"],
                        card["source"],
                    )
                )
                anchors_text = ", ".join(card["anchors"])
            for reason in card["reasons"]:
                lines.append("    - " + reason)
            if anchors_text:
                lines.append("    anchors: " + anchors_text)
            if card["files"]:
                lines.append("    files: " + ", ".join(card["files"]))
            if not card["defaults"]["ready"]:
                lines.append(
                    "    certify defaults: not ready (%s)"
                    % "; ".join(card["defaults"]["missing"])
                )
    if payload["lint"]:
        lines.append("lint:")
        lines.extend(_lint_lines(payload["lint"]))
    else:
        lines.append("lint: clean")
    return "\n".join(lines) + "\n"


def render_discard(payload):
    if payload["newly_dismissed"]:
        return "dismissed %s candidate %s\n" % (payload["kind"], payload["id"])
    return "candidate %s already dismissed\n" % payload["id"]


def render_search(payload):
    counts = payload["counts"]
    lines = [
        "query: %s" % payload["query"],
        "results: %d of %d matched (pages %d, candidates %d)"
        % (len(payload["results"]), counts["total"], counts["pages"], counts["candidates"]),
    ]
    if not payload["results"]:
        lines.append("(none)")
    for result in payload["results"]:
        lines.append(
            "%s %s — %s [%s, %s] score %d"
            % (
                result["kind"],
                result["id"],
                result["title"],
                _or_dash(result["status"]),
                result["state"],
                result["score"],
            )
        )
        for reason in result["reasons"]:
            lines.append("  - " + reason)
    return "\n".join(lines) + "\n"


def render_learn(payload):
    counts = payload["counts"]
    return "learned %d snippets (doc %d, comment %d, commit %d) -> %s\n" % (
        counts["total"],
        counts["doc"],
        counts["comment"],
        counts["commit"],
        payload["path"],
    )


def render_feedback(payload):
    counters = payload["counters"]
    line = "feedback: %s for %s [%s] (included %d, helpful %d, unhelpful %d)" % (
        payload["kind"],
        payload["target"],
        payload["target_kind"],
        counters["included"],
        counters["helpful"],
        counters["unhelpful"],
    )
    if not payload["written"]:
        line += " [not saved]"
    return line + "\n"


def render_page(payload):
    header = payload["header"]
    lines = [
        "page: %s — %s [%s, %s]"
        % (
            payload["id"],
            _or_dash(header["title"]),
            _or_dash(header["status"]),
            payload["state"],
        ),
        "path: " + payload["path"],
        "owner: " + _or_dash(header["owner"]),
        "anchors: " + (", ".join(header["anchors"]) if header["anchors"] else "none"),
    ]
    if header["sources"]:
        lines.append("sources: " + ", ".join(header["sources"]))
    if header["certified_anchors"]:
        lines.append("certified_anchors: " + ", ".join(header["certified_anchors"]))
    if header["certified_body"] is not None:
        lines.append("certified_body: " + header["certified_body"])
    if header["certified_commit"] is not None:
        lines.append("certified_commit: " + header["certified_commit"])
    for reason in payload["reasons"]:
        lines.append("reason: " + reason)
    if not payload["sections"]:
        lines.append("sections: (none)")
    else:
        lines.append("sections:")
        for section in payload["sections"]:
            label = (
                section["heading"] if section["heading"] is not None else "(preamble)"
            )
            lines.append("  %s (line %d)" % (label, section["line"]))
            for item in section["lines"]:
                lines.append("    %d: %s" % (item["line"], item["text"]))
    if not payload["anchors"]:
        lines.append("anchor details: (none)")
    else:
        lines.append("anchor details:")
        for anchor in payload["anchors"]:
            lines.append(
                "  %s [%s]%s"
                % (
                    anchor["anchor"],
                    anchor["state"],
                    "" if anchor["exists"] else " (missing file)",
                )
            )
            for reason in anchor["reasons"]:
                lines.append("    - " + reason)
            view = anchor["anchor_view"]
            if view["kind"] == "none":
                lines.append("    view: none")
            else:
                lines.append("    view (%s):" % view["kind"])
                for view_line in (view["text"] or "").split("\n"):
                    lines.append("      " + view_line)
    if payload["lint"]:
        lines.append("lint:")
        lines.extend(_lint_lines(payload["lint"]))
    else:
        lines.append("lint: clean")
    return "\n".join(lines) + "\n"


def render_candidates(payload):
    counts = payload["counts"]
    lines = [
        "candidates: %d (pending %d, promoted %d, dismissed %d)"
        % (counts["total"], counts["pending"], counts["promoted"], counts["dismissed"])
    ]
    if not payload["candidates"]:
        lines.append("(none)")
    for candidate in payload["candidates"]:
        lines.append(
            "%s %s [%s, %s] %s (%s)"
            % (
                candidate["kind"],
                candidate["id"],
                candidate["status"],
                candidate["state"],
                candidate["text"],
                candidate["source"],
            )
        )
        for reason in candidate["reasons"]:
            lines.append("  - " + reason)
    return "\n".join(lines) + "\n"


def render_graph(payload):
    nodes = payload["nodes"]
    edges = payload["edges"]
    domain_nodes = [node for node in nodes if node["type"] == "domain"]
    page_nodes = [node for node in nodes if node["type"] == "page"]
    anchor_nodes = [node for node in nodes if node["type"] == "anchor"]
    lines = [
        "graph: %d domains, %d pages, %d anchors, %d edges"
        % (len(domain_nodes), len(page_nodes), len(anchor_nodes), len(edges)),
        "filter: "
        + (
            payload["domain_filter"]
            if payload["domain_filter"] is not None
            else "(none)"
        ),
    ]
    for node in nodes:
        if node["type"] == "domain":
            lines.append(
                "domain %s | steward: %s | scope: %s"
                % (node["name"], _or_dash(node["steward"]), _or_dash(node["scope"]))
            )
        elif node["type"] == "page":
            lines.append(
                "page %s — %s [%s, %s]"
                % (
                    node["page"],
                    _or_dash(node["title"]),
                    _or_dash(node["status"]),
                    node["state"],
                )
            )
        else:
            lines.append(
                "anchor %s [%s]"
                % (node["anchor"], "missing" if node["missing"] else "ok")
            )
    for edge in edges:
        lines.append(
            "edge %s -> %s (%s)" % (edge["source"], edge["target"], edge["kind"])
        )
    return "\n".join(lines) + "\n"


def render_check(payload):
    lines = ["check ok" if payload["ok"] else "check failed"]
    if payload["lint"]:
        lines.append("lint:")
        lines.extend(_lint_lines(payload["lint"]))
    if payload["info"]:
        lines.append("info:")
        for item in payload["info"]:
            lines.append("  %s %s" % (item["page"], item["rule"]))
            for reason in item["reasons"]:
                lines.append("    - " + reason)
    if payload["ok"] and not payload["lint"] and not payload["info"]:
        lines.append("no lint findings, no info")
    return "\n".join(lines) + "\n"


def render_knowledge_state(payload):
    affected = set(payload["affected"])
    lines = ["knowledge states: %d" % len(payload["states"])]
    if not payload["states"]:
        lines.append("(none)")
    for sid in sorted(payload["states"]):
        suffix = " [affected]" if sid in affected else ""
        lines.append("  %s = %s%s" % (sid, payload["states"][sid], suffix))
    for target in sorted(payload["impact"]):
        groups = payload["impact"][target]
        red = ", ".join(groups["red"]) or "-"
        yellow = ", ".join(groups["yellow"]) or "-"
        lines.append("  impact %s: red [%s] yellow [%s]" % (target, red, yellow))
    return "\n".join(lines) + "\n"


def render_knowledge_event(payload):
    state = "created" if payload["created"] else "already present"
    return "%s %s %s for %s\n" % (
        payload["type"],
        payload["event"],
        state,
        payload["target"],
    )


def render_knowledge_graph(payload):
    lines = [
        "knowledge graph: %d statement%s, %d link%s"
        % (
            len(payload["nodes"]),
            "" if len(payload["nodes"]) == 1 else "s",
            len(payload["edges"]),
            "" if len(payload["edges"]) == 1 else "s",
        )
    ]
    for node in payload["nodes"]:
        suffix = " [affected]" if node["affected"] else ""
        lines.append(
            "  %s = %s%s (%s) %s"
            % (node["id"], node["state"], suffix, node["kind"], node["title"])
        )
    for edge in payload["edges"]:
        note = " | " + edge["note"] if edge["note"] else ""
        lines.append("  %s -> %s (%s%s)" % (edge["source"], edge["target"], edge["relation"], note))
    return "\n".join(lines) + "\n"


def render_knowledge_keys(payload):
    lines = ["knowledge keys: %d" % len(payload["keys"])]
    if not payload["keys"]:
        lines.append("(none)")
    for key in payload["keys"]:
        label = key["label"] or "-"
        lines.append(
            "  %s | %s | %s" % (key["fingerprint"], key["role"], label)
        )
    return "\n".join(lines) + "\n"


def render_knowledge_inbox(payload):
    counts = payload["counts"]
    lines = [
        "knowledge inbox: %d (contested %d, refuted %d, affected %d, proposed %d)"
        % (
            counts["total"],
            counts["contested"],
            counts["refuted"],
            counts["affected"],
            counts["proposed"],
        )
    ]
    for key in ("contested", "refuted", "affected", "proposed"):
        items = payload["sections"][key]
        if not items:
            lines.append("%s: none" % key)
            continue
        lines.append("%s:" % key)
        for sid in items:
            lines.append("  " + sid)
    return "\n".join(lines) + "\n"
