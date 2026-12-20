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
    return "\n".join(lines) + "\n"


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


def render_discard(payload):
    if payload["newly_dismissed"]:
        return "dismissed %s candidate %s\n" % (payload["kind"], payload["id"])
    return "candidate %s already dismissed\n" % payload["id"]


def render_check(payload):
    lines = []
    if payload["ok"]:
        lines.append("check ok (%s)" % payload["snapshot"])
    else:
        lines.append("check failed (%s)" % payload["snapshot"])
    if payload["violations"]:
        lines.append("violations:")
        for violation in payload["violations"]:
            lines.append("  %s %s" % (violation["page"], violation["rule"]))
            for reason in violation["reasons"]:
                lines.append("    - " + reason)
    if payload["warnings"]:
        lines.append("warnings:")
        for warning in payload["warnings"]:
            lines.append("  %s %s" % (warning["page"], warning["rule"]))
            for reason in warning["reasons"]:
                lines.append("    - " + reason)
    if payload["lint"]:
        lines.append("lint:")
        lines.extend(_lint_lines(payload["lint"]))
    if payload["ok"] and not payload["warnings"]:
        lines.append("no violations, no warnings")
    return "\n".join(lines) + "\n"
