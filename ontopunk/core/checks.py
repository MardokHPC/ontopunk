"""Structural lint, working-tree check and staged commit gate."""

from __future__ import annotations

from . import anchors, freshness, gitscan, jsonfmt, model, store


def lint_memory(scan):
    """Return sorted, de-duplicated structural lint findings for a loaded memory scan."""
    issues = list(scan.issues)
    for name in sorted(scan.domain_docs.keys()):
        document = scan.domain_docs[name]
        issues.extend(document.format_issues)
        issues.extend(_domain_issues(document))
    for page in scan.pages:
        issues.extend(page.format_issues)
        issues.extend(_page_issues(page))
    unique = {}
    for issue in issues:
        unique[issue.key()] = issue
    return [unique[key] for key in sorted(unique.keys())]


def lint_page(page):
    """Return sorted, de-duplicated structural lint findings for one parsed page."""
    issues = list(page.format_issues)
    issues.extend(_page_issues(page))
    unique = {}
    for issue in issues:
        unique[issue.key()] = issue
    return [unique[key] for key in sorted(unique.keys())]


def check_worktree(root):
    """Run the full working-tree check and return the ontopunk.check/1 envelope."""
    scan = store.load_memory(root)
    lint = lint_memory(scan)
    violations = []
    warnings = []
    for page in scan.pages:
        state, reasons = freshness.compute_state(page, scan.snapshot)
        if page.status == model.STATUS_CERTIFIED and state in (
            model.STATE_NEEDS_REVIEW,
            model.STATE_STALE,
        ):
            violations.append({"page": page.id, "rule": state, "reasons": list(reasons)})
        elif page.status == model.STATUS_DRAFT:
            warning_reasons = freshness.unresolved_anchor_reasons(page, scan.snapshot)
            if warning_reasons:
                warnings.append(
                    {"page": page.id, "rule": "unresolved-anchor", "reasons": warning_reasons}
                )
    ok = not lint and not violations
    return jsonfmt.check(
        ok,
        "worktree",
        False,
        violations,
        warnings,
        [issue.as_dict() for issue in lint],
    )


def check_index(root):
    """Run the staged commit gate on the git index and return ontopunk.check/1."""
    scan = store.load_memory_index(root)
    lint = lint_memory(scan)
    changed = set(gitscan.staged_changed_paths(str(scan.root)))
    violations = []
    warnings = []
    for page in scan.pages:
        state, reasons = freshness.compute_state(page, scan.snapshot)
        if page.status == model.STATUS_DRAFT:
            warning_reasons = freshness.unresolved_anchor_reasons(page, scan.snapshot)
            if warning_reasons:
                warnings.append(
                    {
                        "page": page.id,
                        "rule": "unresolved-anchor",
                        "reasons": warning_reasons,
                    }
                )
            continue
        if page.status != model.STATUS_CERTIFIED:
            continue
        anchor_changed = any(anchor.path in changed for anchor in page.anchors)
        page_staged = page.path in changed
        if state != model.STATE_FRESH:
            entry = {
                "page": page.id,
                "rule": state,
                "reasons": list(reasons),
            }
            if anchor_changed or page_staged:
                violations.append(entry)
            else:
                warnings.append(entry)
    violations.sort(key=lambda item: item["page"])
    warnings.sort(key=lambda item: item["page"])
    ok = not lint and not violations
    return jsonfmt.check(
        ok,
        "index",
        True,
        violations,
        warnings,
        [issue.as_dict() for issue in lint],
    )


def _domain_issues(document):
    issues = []
    if not document.has_header:
        return issues
    for key, value, line in document.entries:
        if key not in model.DOMAIN_KEYS:
            issues.append(model.Issue(document.path, line, "unknown key: %s" % key))
    for key in model.DOMAIN_REQUIRED_KEYS:
        if key not in document.key_lines:
            issues.append(model.Issue(document.path, 1, "missing key: %s" % key))
    return issues


def _structural_page_findings(page):
    issues = []
    if not page.has_header:
        return issues
    path = page.path
    for key, value, line in page.entries:
        if key not in model.PAGE_KEYS:
            issues.append(model.Issue(path, line, "unknown key: %s" % key))
    for key in model.PAGE_REQUIRED_KEYS:
        if key not in page.key_lines:
            issues.append(model.Issue(path, 1, "missing key: %s" % key))
    status = page.status
    if (
        "status" in page.key_lines
        and status is not None
        and status not in (model.STATUS_DRAFT, model.STATUS_CERTIFIED)
    ):
        issues.append(
            model.Issue(path, page.key_lines["status"], "invalid status: %s" % status)
        )
    anchors_line = page.key_lines.get("anchors", 1)
    seen_anchors = set()
    for item in page.anchor_items:
        duplicate = item in seen_anchors
        seen_anchors.add(item)
        try:
            anchors.parse_anchor(item)
        except ValueError as exc:
            issues.append(
                model.Issue(path, anchors_line, "invalid anchor: %s (%s)" % (item, exc))
            )
        if duplicate:
            issues.append(model.Issue(path, anchors_line, "duplicate anchor: %s" % item))
    return issues


REGENERATED_STAMP_FORMAT_MESSAGES = {
    "empty value for key: certified_body",
    "empty value for key: certified_commit",
    "empty item in certified_anchors",
}


def structural_page_issues(page):
    """Header grammar, required keys, status validity and anchor syntax findings.

    Stamp-line format findings are skipped: certify and demote rewrite or drop
    certified_anchors, certified_body and certified_commit.
    """
    issues = [
        issue
        for issue in page.format_issues
        if issue.message not in REGENERATED_STAMP_FORMAT_MESSAGES
    ]
    issues.extend(_structural_page_findings(page))
    unique = {}
    for issue in issues:
        unique[issue.key()] = issue
    return [unique[key] for key in sorted(unique.keys())]


def _page_issues(page):
    issues = _structural_page_findings(page)
    if not page.has_header:
        return issues
    path = page.path
    status = page.status
    if status == model.STATUS_DRAFT:
        for key in model.STAMP_KEYS:
            if key in page.key_lines:
                issues.append(
                    model.Issue(path, page.key_lines[key], "draft page must not carry %s" % key)
                )
        if page.body.strip() == "":
            issues.append(
                model.Issue(path, page.body_line, "draft page requires a non-empty body")
            )
    elif status == model.STATUS_CERTIFIED:
        _certified_issues(page, issues)
    else:
        _stamp_format_issues(page, issues)
    return issues


def _certified_issues(page, issues):
    path = page.path
    for key in ("certified_anchors", "certified_body"):
        if key not in page.key_lines:
            issues.append(model.Issue(path, 1, "certified page requires %s" % key))
    if not page.anchors:
        issues.append(
            model.Issue(path, 1, "certified page requires at least one anchor")
        )
    had_entry_error = _stamp_format_issues(page, issues)
    if "certified_anchors" in page.key_lines and not had_entry_error:
        _entries, keys = _certified_anchor_entries(page)
        expected = [anchor.text for anchor in page.anchors]
        if keys != expected:
            issues.append(
                model.Issue(
                    path,
                    page.key_lines["certified_anchors"],
                    "certified_anchors must match anchors in order",
                )
            )
    _heading_issues(page, issues)


def _stamp_format_issues(page, issues):
    """Validate stamp formats; return True when certified_anchors had entry errors."""
    path = page.path
    had_entry_error = False
    if "certified_anchors" in page.key_lines:
        entry_issues, _keys = _certified_anchor_entries(page)
        if entry_issues:
            had_entry_error = True
            issues.extend(entry_issues)
    if "certified_body" in page.key_lines and page.certified_body is not None:
        if model.HASH_PATTERN.match(page.certified_body) is None:
            issues.append(
                model.Issue(path, page.key_lines["certified_body"], "invalid certified_body hash")
            )
    if "certified_commit" in page.key_lines and page.certified_commit is not None:
        if model.COMMIT_PATTERN.match(page.certified_commit) is None:
            issues.append(
                model.Issue(
                    path,
                    page.key_lines["certified_commit"],
                    "invalid certified_commit: %s" % page.certified_commit,
                )
            )
    return had_entry_error


def _certified_anchor_entries(page):
    path = page.path
    line = page.key_lines["certified_anchors"]
    known = set(anchor.text for anchor in page.anchors)
    issues = []
    keys = []
    seen = set()
    for item in page.certified_anchors_items:
        anchor_text, sep, hash_part = item.rpartition("=")
        valid = sep != "" and anchor_text != "" and model.HASH_PATTERN.match(hash_part) is not None
        if valid:
            try:
                anchors.parse_anchor(anchor_text)
            except ValueError:
                valid = False
        if not valid:
            issues.append(model.Issue(path, line, "invalid certified_anchors entry: %s" % item))
            continue
        if anchor_text not in known:
            issues.append(
                model.Issue(path, line, "certified_anchors key is not an anchor: %s" % anchor_text)
            )
            continue
        if anchor_text in seen:
            issues.append(
                model.Issue(path, line, "duplicate certified_anchors entry: %s" % anchor_text)
            )
            continue
        seen.add(anchor_text)
        keys.append(anchor_text)
    return issues, keys


def _heading_issues(page, issues):
    headings = ["## " + name for name in model.HEADINGS]
    positions = {}
    for index, text in enumerate(headings):
        positions[text] = index
    seen = set()
    last_index = -1
    for offset, raw_line in enumerate(page.body.split("\n")):
        text = raw_line.rstrip()
        if text not in positions:
            continue
        index = positions[text]
        line_no = page.body_line + offset
        if text in seen:
            issues.append(model.Issue(page.path, line_no, "duplicate heading: %s" % text))
            continue
        seen.add(text)
        if index < last_index:
            issues.append(model.Issue(page.path, line_no, "heading out of order: %s" % text))
        if index > last_index:
            last_index = index
    for text in headings:
        if text not in seen:
            issues.append(model.Issue(page.path, page.body_line, "missing heading: %s" % text))
