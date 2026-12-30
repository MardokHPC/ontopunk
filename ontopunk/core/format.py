"""Strict document reader: header lines, body bytes and typed page/domain fields."""

from __future__ import annotations

import re

from . import anchors, model

HEADER_LINE = re.compile(r"^([a-z_]+):(?:[ \t]+(.*))?$")


def split_list(value):
    """Split a comma list into trimmed non-empty items and report empty items."""
    if value == "":
        return [], False
    items = []
    had_empty = False
    for part in value.split(","):
        item = part.strip()
        if item == "":
            had_empty = True
        else:
            items.append(item)
    return items, had_empty


def split_header(rel_path, data):
    """Split raw document bytes into header entries, key lines, body bytes and issues."""
    issues = []
    normalized = anchors.normalize_lf(data)
    lines = normalized.split(b"\n")
    if not lines or lines[0] != b"---":
        issues.append(model.Issue(rel_path, 1, "missing opening ---"))
        return {
            "ok": False,
            "entries": [],
            "key_lines": {},
            "body_bytes": normalized,
            "body": normalized.decode("utf-8", "replace"),
            "body_line": 1,
            "issues": issues,
        }
    closing = None
    for index in range(1, len(lines)):
        if lines[index] == b"---":
            closing = index
            break
    if closing is None:
        issues.append(model.Issue(rel_path, 1, "missing closing ---"))
        return {
            "ok": False,
            "entries": [],
            "key_lines": {},
            "body_bytes": b"",
            "body": "",
            "body_line": 1,
            "issues": issues,
        }
    entries = []
    key_lines = {}
    for index in range(1, closing):
        line_no = index + 1
        text = lines[index].decode("utf-8", "replace")
        match = HEADER_LINE.match(text)
        if match is None:
            issues.append(model.Issue(rel_path, line_no, "invalid header line"))
            continue
        key = match.group(1)
        value = (match.group(2) or "").strip()
        if key in key_lines:
            issues.append(model.Issue(rel_path, line_no, "duplicate key: %s" % key))
            continue
        key_lines[key] = line_no
        entries.append((key, value, line_no))
    body_bytes = b"\n".join(lines[closing + 1:])
    return {
        "ok": True,
        "entries": entries,
        "key_lines": key_lines,
        "body_bytes": body_bytes,
        "body": body_bytes.decode("utf-8", "replace"),
        "body_line": closing + 2,
        "issues": issues,
    }


def parse_page(rel_path, domain, slug, data):
    """Parse one page file into a Page; structural issues stay in format_issues."""
    page = model.Page(domain, slug, rel_path)
    header = split_header(rel_path, data)
    page.has_header = header["ok"]
    page.format_issues = list(header["issues"])
    page.body = header["body"]
    page.body_bytes = header["body_bytes"]
    page.body_line = header["body_line"]
    if not header["ok"]:
        return page
    page.entries = header["entries"]
    page.key_lines = header["key_lines"]
    for key, value, line_no in header["entries"]:
        if key in model.PAGE_KEYS:
            page.raw[key] = value
    for key in model.PAGE_SCALAR_KEYS:
        if key in page.raw and page.raw[key] == "":
            page.format_issues.append(
                model.Issue(rel_path, page.key_lines[key], "empty value for key: %s" % key)
            )
    lists = {}
    for key in model.PAGE_LIST_KEYS:
        if key in page.raw:
            items, had_empty = split_list(page.raw[key])
            if had_empty:
                page.format_issues.append(
                    model.Issue(rel_path, page.key_lines[key], "empty item in %s" % key)
                )
            lists[key] = items
        else:
            lists[key] = []
    page.anchor_items = lists["anchors"]
    page.sources = lists["sources"]
    page.certified_anchors_items = lists["certified_anchors"]
    seen_anchors = set()
    for item in page.anchor_items:
        if item in seen_anchors:
            continue
        seen_anchors.add(item)
        try:
            page.anchors.append(anchors.parse_anchor(item))
        except ValueError:
            continue
    for item in page.certified_anchors_items:
        anchor_text, sep, hash_part = item.rpartition("=")
        if not sep or not anchor_text or model.HASH_PATTERN.match(hash_part) is None:
            continue
        if anchor_text not in page.certified_anchors_map:
            page.certified_anchors_map[anchor_text] = hash_part
    page.title = page.raw.get("title") or None
    page.owner = page.raw.get("owner") or None
    page.status = page.raw.get("status") or None
    page.certified_body = page.raw.get("certified_body") or None
    page.certified_commit = page.raw.get("certified_commit") or None
    return page


def render_page(entries, body_bytes):
    """Render ordered header entries and exact LF-normalized body bytes."""
    lines = ["---"]
    for key, value in entries:
        if "\n" in key or "\r" in key or "\n" in value or "\r" in value:
            raise ValueError("header entries must be single-line")
        if value == "":
            lines.append(key + ":")
        else:
            lines.append("%s: %s" % (key, value))
    lines.append("---")
    header = ("\n".join(lines) + "\n").encode("utf-8")
    return header + anchors.normalize_lf(body_bytes)


def parse_sections(page):
    """Split a page body into sections with absolute 1-based line numbers.

    Canonical ``## <name>`` heading lines start a section; other non-blank
    lines before the first heading form a preamble section with name/heading
    null. Blank lines are skipped; line text is right-stripped.
    """
    heading_map = {}
    for name in model.HEADINGS:
        heading_map["## " + name] = name
    sections = []
    current = None
    for offset, raw in enumerate(page.body.split("\n")):
        text = raw.rstrip()
        if text.strip() == "":
            continue
        line_no = page.body_line + offset
        name = heading_map.get(text)
        if name is not None:
            current = {
                "name": name,
                "heading": text,
                "line": line_no,
                "lines": [],
            }
            sections.append(current)
            continue
        if current is None:
            current = {
                "name": None,
                "heading": None,
                "line": line_no,
                "lines": [],
            }
            sections.append(current)
        current["lines"].append({"line": line_no, "text": text})
    return sections


def is_knowledge_page(data):
    """Return True when the header declares a gnosis knowledge page (kind key)."""
    header = split_header("memory/page.md", data)
    if not header["ok"]:
        return False
    return any(key == "kind" for key, _value, _line in header["entries"])


def parse_domain_doc(rel_path, domain, data):
    """Parse ``memory/<domain>/_domain.md`` into a DomainDoc."""
    doc = model.DomainDoc(domain, rel_path)
    header = split_header(rel_path, data)
    doc.has_header = header["ok"]
    doc.format_issues = list(header["issues"])
    doc.body = header["body"]
    doc.body_line = header["body_line"]
    if not header["ok"]:
        return doc
    doc.entries = header["entries"]
    doc.key_lines = header["key_lines"]
    for key, value, line_no in header["entries"]:
        if key in model.DOMAIN_KEYS:
            doc.raw[key] = value
    for key in model.DOMAIN_SCALAR_KEYS:
        if key in doc.raw and doc.raw[key] == "":
            doc.format_issues.append(
                model.Issue(rel_path, doc.key_lines[key], "empty value for key: %s" % key)
            )
    doc.steward = doc.raw.get("steward") or None
    doc.scope = doc.raw.get("scope") or None
    return doc
