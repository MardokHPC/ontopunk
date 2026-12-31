"""Typed service API called by the CLI; the only entry to core logic."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

from . import candidates, checks, freshness, gitscan, jsonfmt, model, ranking, store
from . import repos as repos_lib
from . import anchors as anchor_lib
from . import brief as brief_mod
from . import format as fmt
from . import graph as graph_mod
from . import inbox as inbox_mod
from . import learn as learn_mod
from . import usage as usage_lib

SEARCH_STATUS_VALUES = ("certified", "draft", "pending")
SEARCH_KIND_VALUES = ("page", "candidate")
CANDIDATE_STATUS_VALUES = ("pending", "promoted", "dismissed")
FEEDBACK_KINDS = ("helpful", "unhelpful")
MAX_OWNER_LENGTH = 80
MAX_TITLE_LENGTH = 200
ROLE_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._@/+-]*$")

UI_BIN_ENV = "ONTOPUNK_UI_BIN"
UI_IS_WINDOWS = os.name == "nt"
UI_BIN_NAME = "ontopunk-desktop.exe" if UI_IS_WINDOWS else "ontopunk-desktop"
UI_INSTALLED_ENV = "LOCALAPPDATA"
UI_INSTALLED_SUBDIR = "ontopunk"
UI_PACKAGE_ROOT = Path(__file__).resolve().parents[2]
UI_NOT_FOUND_MESSAGE = (
    "desktop app binary not found; build it from ui/ with `npm ci` then "
    "`npm run tauri build -- --no-bundle`, install the Windows NSIS bundle "
    "(%LOCALAPPDATA%\\ontopunk\\ontopunk-desktop.exe), or set ONTOPUNK_UI_BIN "
    "to the binary path"
)


def init(root, domain=None):
    """Create memory/, memory/README.md, .onto/ and the .gitignore entry (idempotent)."""
    return store.initialize(root, domain)


def init_gnosis(root, domain=None, env=None):
    """Run init plus the gnosis first-run wizard; returns the init envelope with gnosis."""
    from . import gnosis_init

    domain_value = gnosis_init.domain_name(domain)
    result = store.initialize(root, domain)
    result["gnosis"] = gnosis_init.init_gnosis(
        root, domain=domain_value, env=env
    )
    return result


def list_repos(env=None):
    """Return the ontopunk.repos/1 envelope for the user-level repository registry."""
    entries, warning = repos_lib.list_repos(env)
    counts = {"total": len(entries), "ready": 0, "missing": 0, "uninitialized": 0}
    for entry in entries:
        counts[entry["state"]] += 1
    return jsonfmt.repos(counts, entries, warning)


def register_repo(root, env=None):
    """Add an initialized repository to the registry; return ontopunk.repos_change/1."""
    raw = _require_repo_path(root)
    resolved = store.require_project(raw)
    outcome = repos_lib.register(str(resolved), env=env)
    return jsonfmt.repos_change("added", outcome["path"], outcome["changed"])


def remove_repo(path, env=None):
    """Remove a path from the registry (idempotent); return ontopunk.repos_change/1."""
    raw = _require_repo_path(path)
    outcome = repos_lib.unregister(repos_lib.normalize_path(raw), env=env)
    return jsonfmt.repos_change("removed", outcome["path"], outcome["changed"])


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


def check(root):
    """Return the ontopunk.check/2 envelope for the working tree (lint only)."""
    return checks.check_worktree(root)


def inbox(root):
    """Return the ontopunk.inbox/1 envelope: the single producer of count N."""
    return inbox_mod.inbox(root)


def _installed_ui_binary(env_map):
    """Return the Windows per-user NSIS install path when it exists."""
    if not UI_IS_WINDOWS:
        return None
    local_appdata = env_map.get(UI_INSTALLED_ENV)
    if not local_appdata:
        return None
    candidate = Path(local_appdata).joinpath(UI_INSTALLED_SUBDIR, UI_BIN_NAME)
    if candidate.is_file():
        return str(candidate)
    return None


def resolve_ui_binary(package_root=None, env=None, which=None):
    """Resolve the desktop binary: ONTOPUNK_UI_BIN, PATH, Windows install, repo build."""
    env_map = os.environ if env is None else env
    which_func = shutil.which if which is None else which
    configured = env_map.get(UI_BIN_ENV)
    if configured and os.path.isfile(configured):
        return configured
    on_path = which_func("ontopunk-desktop")
    if on_path:
        return on_path
    installed = _installed_ui_binary(env_map)
    if installed:
        return installed
    root = Path(package_root) if package_root is not None else UI_PACKAGE_ROOT
    candidate = root.joinpath(
        "ui", "src-tauri", "target", "release", UI_BIN_NAME
    )
    if candidate.is_file():
        return str(candidate)
    return None


def launch_ui(repo=None, package_root=None):
    """Launch the desktop app detached; return {'binary': ..., 'repo': ...}."""
    resolved_repo = None
    if repo is not None:
        if not isinstance(repo, str) or repo == "" or not os.path.isdir(repo):
            raise model.OntoError(
                model.CATEGORY_CANNOT_JUDGE,
                "repository path is not a directory: %s" % repo,
                model.EXIT_CANNOT_JUDGE,
            )
        resolved_repo = os.path.realpath(os.path.abspath(repo))
    binary = resolve_ui_binary(package_root=package_root)
    if binary is None:
        raise model.OntoError(
            model.CATEGORY_CANNOT_JUDGE,
            UI_NOT_FOUND_MESSAGE,
            model.EXIT_CANNOT_JUDGE,
        )
    argv = [binary]
    if resolved_repo is not None:
        argv.extend(["--repo", resolved_repo])
    kwargs = {
        "shell": False,
        "close_fds": True,
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
    }
    if UI_IS_WINDOWS:
        flags = getattr(subprocess, "DETACHED_PROCESS", 0)
        flags |= getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        kwargs["creationflags"] = flags
    else:
        kwargs["start_new_session"] = True
    try:
        subprocess.Popen(argv, **kwargs)
    except OSError as exc:
        raise model.OntoError(
            model.CATEGORY_CANNOT_JUDGE,
            "cannot launch desktop app: %s" % (exc.strerror or "I/O error"),
            model.EXIT_CANNOT_JUDGE,
        )
    return {"binary": binary, "repo": resolved_repo}


def learn(root, history=200, include=(), exclude=()):
    """Rebuild .onto/learned/snippets.jsonl atomically; return ontopunk.learn/1."""
    return learn_mod.rebuild(
        root, history=history, include=include, exclude=exclude
    )


def note(root, text, domain=None, page=None, anchors=(), sources=()):
    """Append a normalized note candidate to .onto/notes.jsonl (idempotent per commit)."""
    root_path = store.require_project(root)
    if not isinstance(text, str):
        _invalid("note text must be a string")
    normalized = candidates.normalize_text(text)
    if not (1 <= len(normalized) <= candidates.MAX_NOTE_TEXT):
        _invalid(
            "note text must be 1..%d characters after whitespace normalization"
            % candidates.MAX_NOTE_TEXT
        )
    if _has_control(normalized):
        _invalid("note text must not contain control characters")
    domain_value = _validate_domain(domain)
    if domain_value is None:
        _invalid("domain is required (use --domain)")
    page_value = _normalize_note_page(page, domain_value)
    anchor_list = _validate_anchors(anchors if anchors is not None else ())
    if not anchor_list:
        _invalid("at least one anchor is required (use --anchor)")
    source_list = _validate_sources(sources if sources is not None else ())
    head = gitscan.head_commit(root_path)
    record_id = candidates.note_id(head, normalized)
    records = candidates.read_notes(str(root_path))
    for record in records:
        if record.get("id") == record_id:
            return _note_payload_from_record(record, created=False)
    record = {"id": record_id, "kind": "note", "text": normalized}
    if domain_value is not None:
        record["domain"] = domain_value
    if page_value is not None:
        record["page"] = page_value
    if anchor_list:
        record["anchors"] = [anchor.text for anchor in anchor_list]
    if source_list:
        record["sources"] = source_list
    record["created_commit"] = head
    records.append(record)
    candidates.write_notes(str(root_path), records)
    return jsonfmt.note(
        record_id,
        normalized,
        domain_value,
        page_value,
        [anchor.text for anchor in anchor_list],
        source_list,
        head,
        True,
    )


def certify_candidate(
    root,
    candidate_id,
    owner=None,
    domain=None,
    page=None,
    title=None,
    anchors=(),
    draft=False,
):
    """Create memory/<domain>/<slug>.md from a candidate and mark it promoted.

    Defaults follow the contract: domain from --domain or the candidate
    record; owner from --owner or the domain steward; slug from --page or the
    candidate id; anchors from --anchors or the candidate's stored anchors;
    title from --title or the first six words. Unresolvable defaults exit 2.
    """
    root_path = store.require_project(root)
    decisions, record, candidate = _candidate_lookup(root_path, candidate_id)
    slug, resolved_domain, owner_value, page_title, anchor_list, effective_text = (
        _resolve_candidate_fields(
            root_path,
            candidate_id,
            record,
            candidate,
            owner,
            domain,
            page,
            title,
            anchors,
            draft,
            text_override=None,
        )
    )
    body_bytes = _candidate_body(effective_text, candidate["source_label"]).encode(
        "utf-8"
    )
    page_id, rel_path, certified_commit = _write_new_page(
        root_path,
        candidate_id,
        resolved_domain,
        slug,
        page_title,
        owner_value,
        anchor_list,
        candidate["header_sources"],
        body_bytes,
        draft,
        decisions,
    )
    return jsonfmt.certify(
        "created",
        page_id,
        rel_path,
        model.STATUS_DRAFT if draft else model.STATUS_CERTIFIED,
        model.STATE_DRAFT if draft else model.STATE_FRESH,
        candidate_id,
        certified_commit,
    )


def certify_page(root, page_id, owner=None):
    """Validate a page, stamp fresh hashes and write the canonical certified header."""
    root_path = store.require_project(root)
    owner_value = _validate_owner(owner, required=False)
    rel_path, domain, slug, data = _locate_existing_page(root_path, page_id)
    page = fmt.parse_page(rel_path, domain, slug, data)
    existing_issues = checks.structural_page_issues(page)
    if existing_issues:
        _validation_failed([issue.as_text() for issue in existing_issues])
    final_owner = owner_value if owner_value is not None else page.owner
    anchor_list = page.anchors
    if not anchor_list:
        _validation_failed("certified page requires at least one anchor")
    snapshot = store.WorktreeSnapshot(root_path)
    missing = freshness.missing_reasons_for_anchors(anchor_list, snapshot)
    if missing:
        _validation_failed(missing)
    stamps = []
    for anchor in anchor_list:
        file_data = snapshot.read(anchor.path)
        stamps.append("%s=%s" % (anchor.text, anchor_lib.hash_bytes(file_data)))
    commit = gitscan.short_commit(root_path)
    entries = [
        ("title", page.raw.get("title", "")),
        ("owner", final_owner if final_owner is not None else ""),
        ("status", model.STATUS_CERTIFIED),
        ("anchors", ", ".join(anchor.text for anchor in anchor_list)),
    ]
    if page.sources:
        entries.append(("sources", ", ".join(page.sources)))
    entries.append(("certified_anchors", ", ".join(stamps)))
    entries.append(("certified_body", anchor_lib.hash_bytes(page.body_bytes)))
    if commit is not None:
        entries.append(("certified_commit", commit))
    new_data = fmt.render_page(entries, page.body_bytes)
    issues, _parsed = _parse_and_lint(rel_path, domain, slug, new_data)
    if issues:
        _validation_failed([issue.as_text() for issue in issues])
    store.write_atomic(root_path.joinpath(*rel_path.split("/")), new_data, rel_path)
    return jsonfmt.certify(
        "certified",
        "%s/%s" % (domain, slug),
        rel_path,
        model.STATUS_CERTIFIED,
        model.STATE_FRESH,
        None,
        commit,
    )


def demote_page(root, page_id):
    """Demote a page to draft, removing certified_anchors, certified_body and certified_commit."""
    root_path = store.require_project(root)
    rel_path, domain, slug, data = _locate_existing_page(root_path, page_id)
    page = fmt.parse_page(rel_path, domain, slug, data)
    existing_issues = checks.structural_page_issues(page)
    if existing_issues:
        _validation_failed([issue.as_text() for issue in existing_issues])
    entries = [
        ("title", page.raw.get("title", "")),
        ("owner", page.raw.get("owner", "")),
        ("status", model.STATUS_DRAFT),
        ("anchors", ", ".join(page.anchor_items)),
    ]
    if page.sources:
        entries.append(("sources", ", ".join(page.sources)))
    new_data = fmt.render_page(entries, page.body_bytes)
    issues, _parsed = _parse_and_lint(rel_path, domain, slug, new_data)
    if issues:
        _validation_failed([issue.as_text() for issue in issues])
    store.write_atomic(root_path.joinpath(*rel_path.split("/")), new_data, rel_path)
    return jsonfmt.certify(
        "demoted",
        "%s/%s" % (domain, slug),
        rel_path,
        model.STATUS_DRAFT,
        model.STATE_DRAFT,
        None,
        None,
    )


def discard(root, candidate_id):
    """Dismiss a candidate id in .onto/decisions.json (idempotent if already dismissed)."""
    root_path = store.require_project(root)
    decisions = candidates.load_decisions(str(root_path))
    if isinstance(candidate_id, str) and candidate_id in decisions["promoted"]:
        _invalid(
            "candidate already promoted: %s -> %s"
            % (candidate_id, decisions["promoted"][candidate_id])
        )
    all_candidates = candidates.load_candidates(str(root_path))
    found = all_candidates.get(candidate_id) if isinstance(candidate_id, str) else None
    if found is None:
        _invalid("unknown candidate: %s" % candidate_id)
    kind, _record = found
    if candidate_id in decisions["dismissed"]:
        return jsonfmt.discard(candidate_id, kind, False)
    decisions["dismissed"].append(candidate_id)
    candidates.write_decisions(str(root_path), decisions)
    return jsonfmt.discard(candidate_id, kind, True)


def revise(
    root,
    target,
    owner=None,
    domain=None,
    page=None,
    title=None,
    anchors=(),
    text=None,
    body=None,
    body_file=None,
    draft=False,
):
    """Edit fields and body then certify (or create/keep draft) in one atomic call."""
    root_path = store.require_project(root)
    if not isinstance(target, str) or target.strip() == "":
        _invalid("unknown page: %s" % target)
    target_text = target.strip()
    if text is not None and (body is not None or body_file is not None):
        _invalid("--text and --body-file are mutually exclusive")
    if body is not None and body_file is not None:
        _invalid("--text and --body-file are mutually exclusive")
    override_body = _load_body_override(root_path, body, body_file)
    if "/" in target_text or target_text.endswith(".md"):
        return _revise_page(
            root_path,
            target,
            target_text,
            owner,
            domain,
            page,
            title,
            anchors,
            text,
            override_body,
            draft,
        )
    return _revise_candidate(
        root_path,
        target,
        target_text,
        owner,
        domain,
        page,
        title,
        anchors,
        text,
        override_body,
        draft,
    )


def _steward_for(root_path, domain):
    if domain is None:
        return None
    rel_path = "memory/%s/_domain.md" % domain
    snapshot = store.WorktreeSnapshot(root_path)
    data = snapshot.read(rel_path)
    if data is None:
        return None
    document = fmt.parse_domain_doc(rel_path, domain, data)
    if document.steward:
        return document.steward
    return None


def _candidate_lookup(root_path, candidate_id):
    decisions = candidates.load_decisions(str(root_path))
    if isinstance(candidate_id, str) and candidate_id in decisions["promoted"]:
        _invalid(
            "candidate already promoted: %s -> %s"
            % (candidate_id, decisions["promoted"][candidate_id])
        )
    if isinstance(candidate_id, str) and candidate_id in decisions["dismissed"]:
        _invalid("candidate is dismissed: %s" % candidate_id)
    all_candidates = candidates.load_candidates(str(root_path))
    found = all_candidates.get(candidate_id) if isinstance(candidate_id, str) else None
    if found is None:
        _invalid("unknown candidate: %s" % candidate_id)
    kind, record = found
    candidate = _extract_candidate(kind, record, candidate_id)
    return decisions, record, candidate


def _resolve_candidate_fields(
    root_path,
    candidate_id,
    record,
    candidate,
    owner,
    domain,
    page,
    title,
    anchors,
    draft,
    text_override,
):
    domain_arg = _validate_domain(domain)
    title_arg = _validate_title(title)
    if page is not None and (not isinstance(page, str) or not model.is_valid_name(page)):
        _invalid("invalid page name: %s" % page)
    anchors_input = [] if anchors is None else list(anchors)
    override_anchors = _validate_anchors(anchors_input) if anchors_input else None
    slug = page if page is not None else candidate_id
    if not model.is_valid_name(slug):
        _invalid("invalid page name: %s" % slug)
    resolved_domain = domain_arg
    if resolved_domain is None:
        raw_domain = record.get("domain")
        if isinstance(raw_domain, str) and raw_domain != "":
            if not model.is_valid_name(raw_domain):
                _invalid("invalid domain name: %s" % raw_domain)
            resolved_domain = raw_domain
    if resolved_domain is None:
        _invalid("domain is required (use --domain)")
    if owner is not None:
        owner_value = _validate_owner(owner, required=True)
    else:
        steward = _steward_for(root_path, resolved_domain)
        if steward is None:
            _invalid("owner is required (use --owner)")
        owner_value = _validate_owner(steward, required=True)
    effective_text = candidate["text"]
    if text_override is not None:
        if not isinstance(text_override, str):
            _invalid("text must be a string")
        normalized = candidates.normalize_text(text_override)
        if not (1 <= len(normalized) <= candidates.MAX_NOTE_TEXT):
            _invalid(
                "text must be 1..%d characters after whitespace normalization"
                % candidates.MAX_NOTE_TEXT
            )
        if _has_control(normalized):
            _invalid("text must not contain control characters")
        if normalized.startswith("-"):
            _invalid("text must not start with '-'")
        effective_text = normalized
    page_title = (
        title_arg
        if title_arg is not None
        else candidates.default_title(effective_text)
    )
    anchor_list = (
        override_anchors if override_anchors is not None else candidate["stored_anchors"]
    )
    if not draft and not anchor_list:
        _invalid("at least one anchor is required (use --anchors)")
    return (
        slug,
        resolved_domain,
        owner_value,
        page_title,
        anchor_list,
        effective_text,
    )


def _write_new_page(
    root_path,
    candidate_id,
    resolved_domain,
    slug,
    page_title,
    owner_value,
    anchor_list,
    sources,
    body_bytes,
    draft,
    decisions,
):
    page_id = "%s/%s" % (resolved_domain, slug)
    rel_path = "memory/%s/%s.md" % (resolved_domain, slug)
    page_path = root_path.joinpath(*rel_path.split("/"))
    if os.path.lexists(str(page_path)):
        raise model.OntoError(
            model.CATEGORY_VIOLATION,
            "page already exists: %s" % rel_path,
            model.EXIT_VIOLATION,
        )
    entries = [
        ("title", page_title),
        ("owner", owner_value),
        ("status", model.STATUS_DRAFT if draft else model.STATUS_CERTIFIED),
        ("anchors", ", ".join(anchor.text for anchor in anchor_list)),
    ]
    if sources:
        entries.append(("sources", ", ".join(sources)))
    certified_commit = None
    if not draft:
        snapshot = store.WorktreeSnapshot(root_path)
        missing = freshness.missing_reasons_for_anchors(anchor_list, snapshot)
        if missing:
            _validation_failed(missing)
        stamps = []
        for anchor in anchor_list:
            file_data = snapshot.read(anchor.path)
            stamps.append("%s=%s" % (anchor.text, anchor_lib.hash_bytes(file_data)))
        entries.append(("certified_anchors", ", ".join(stamps)))
        entries.append(("certified_body", anchor_lib.hash_bytes(body_bytes)))
        certified_commit = gitscan.short_commit(root_path)
        if certified_commit is not None:
            entries.append(("certified_commit", certified_commit))
    data = fmt.render_page(entries, body_bytes)
    issues, _parsed = _parse_and_lint(rel_path, resolved_domain, slug, data)
    if issues:
        _validation_failed([issue.as_text() for issue in issues])
    store.write_atomic(page_path, data, rel_path)
    decisions["promoted"][candidate_id] = page_id
    try:
        candidates.write_decisions(str(root_path), decisions)
    except Exception:
        try:
            os.remove(str(page_path))
        except OSError:
            pass
        raise
    return page_id, rel_path, certified_commit


def _load_body_override(root_path, body, body_file):
    if body is not None:
        if not isinstance(body, str):
            _invalid("body must be a string")
        data = body.encode("utf-8")
    elif body_file is not None:
        if not isinstance(body_file, str) or body_file.strip() == "":
            _invalid("body file must be a non-empty path")
        if body_file == "-":
            _invalid("body file '-' is read from stdin by the CLI")
        target = Path(body_file)
        if not target.is_absolute():
            target = root_path / target
        try:
            data = target.read_bytes()
        except OSError as exc:
            _invalid(
                "cannot read body file %s: %s"
                % (body_file, exc.strerror or "I/O error")
            )
        try:
            data.decode("utf-8")
        except UnicodeDecodeError:
            _invalid("body file is not UTF-8: %s" % body_file)
    else:
        return None
    if data.strip() == b"":
        _validation_failed("body must not be empty")
    return data


def _revise_candidate(
    root_path,
    target,
    target_text,
    owner,
    domain,
    page,
    title,
    anchors,
    text,
    override_body,
    draft,
):
    decisions, record, candidate = _candidate_lookup(root_path, target_text)
    slug, resolved_domain, owner_value, page_title, anchor_list, effective_text = (
        _resolve_candidate_fields(
            root_path,
            target_text,
            record,
            candidate,
            owner,
            domain,
            page,
            title,
            anchors,
            draft,
            text_override=text,
        )
    )
    if override_body is not None:
        body_bytes = override_body
    else:
        body_bytes = _candidate_body(
            effective_text, candidate["source_label"]
        ).encode("utf-8")
    page_id, rel_path, certified_commit = _write_new_page(
        root_path,
        target_text,
        resolved_domain,
        slug,
        page_title,
        owner_value,
        anchor_list,
        candidate["header_sources"],
        body_bytes,
        draft,
        decisions,
    )
    return jsonfmt.revise(
        "revised",
        target,
        page_id,
        rel_path,
        model.STATUS_DRAFT if draft else model.STATUS_CERTIFIED,
        model.STATE_DRAFT if draft else model.STATE_FRESH,
        target_text,
        certified_commit,
    )


def _revise_page(
    root_path,
    target,
    target_text,
    owner,
    domain,
    page,
    title,
    anchors,
    text,
    override_body,
    draft,
):
    if domain is not None or page is not None:
        _invalid("--domain and --page apply to candidate targets only")
    rel_path, page_domain, slug, data = _locate_existing_page(root_path, target_text)
    parsed_page = fmt.parse_page(rel_path, page_domain, slug, data)
    if owner is not None:
        final_owner = _validate_owner(owner, required=True)
    else:
        final_owner = parsed_page.raw.get("owner", "")
    if title is not None:
        final_title = _validate_title(title)
        if final_title is None:
            _invalid("invalid title: %s" % title)
    else:
        final_title = parsed_page.raw.get("title", "")
    anchors_input = [] if anchors is None else list(anchors)
    if anchors_input:
        try:
            anchor_list = _validate_anchors(anchors_input)
        except model.OntoError as exc:
            _validation_failed([exc.message])
        anchor_texts = [anchor.text for anchor in anchor_list]
    else:
        seen = set()
        for item in parsed_page.anchor_items:
            if item in seen:
                _validation_failed(["duplicate anchor: %s" % item])
            seen.add(item)
        try:
            anchor_list = _validate_anchors(parsed_page.anchor_items)
        except model.OntoError as exc:
            _validation_failed([exc.message])
        anchor_texts = [anchor.text for anchor in anchor_list]
    if override_body is not None:
        final_body = override_body
    elif text is not None:
        if not isinstance(text, str):
            _invalid("text must be a string")
        normalized = candidates.normalize_text(text)
        if normalized == "":
            _validation_failed("body must not be empty")
        if len(normalized) > candidates.MAX_NOTE_TEXT:
            _invalid(
                "text must be 1..%d characters after whitespace normalization"
                % candidates.MAX_NOTE_TEXT
            )
        if _has_control(normalized):
            _invalid("body must not contain control characters")
        if normalized.startswith("-"):
            _invalid("text must not start with '-'")
        final_body = (normalized + "\n").encode("utf-8")
    else:
        final_body = parsed_page.body_bytes
    if final_body.strip() == b"":
        _validation_failed("body must not be empty")
    page_id = "%s/%s" % (page_domain, slug)
    entries = [
        ("title", final_title),
        ("owner", final_owner),
        ("status", model.STATUS_DRAFT if draft else model.STATUS_CERTIFIED),
        ("anchors", ", ".join(anchor_texts)),
    ]
    if parsed_page.sources:
        entries.append(("sources", ", ".join(parsed_page.sources)))
    certified_commit = None
    if not draft:
        if not anchor_list:
            _validation_failed("certified page requires at least one anchor")
        snapshot = store.WorktreeSnapshot(root_path)
        missing = freshness.missing_reasons_for_anchors(anchor_list, snapshot)
        if missing:
            _validation_failed(missing)
        stamps = []
        for anchor in anchor_list:
            file_data = snapshot.read(anchor.path)
            stamps.append("%s=%s" % (anchor.text, anchor_lib.hash_bytes(file_data)))
        entries.append(("certified_anchors", ", ".join(stamps)))
        entries.append(("certified_body", anchor_lib.hash_bytes(final_body)))
        certified_commit = gitscan.short_commit(root_path)
        if certified_commit is not None:
            entries.append(("certified_commit", certified_commit))
    new_data = fmt.render_page(entries, final_body)
    issues, _parsed = _parse_and_lint(rel_path, page_domain, slug, new_data)
    if issues:
        _validation_failed([issue.as_text() for issue in issues])
    store.write_atomic(root_path.joinpath(*rel_path.split("/")), new_data, rel_path)
    return jsonfmt.revise(
        "revised",
        target,
        page_id,
        rel_path,
        model.STATUS_DRAFT if draft else model.STATUS_CERTIFIED,
        model.STATE_DRAFT if draft else model.STATE_FRESH,
        None,
        certified_commit,
    )


def brief(root, task=None, domain=None, max_chars=6000):
    """Assemble the ontopunk.brief/1 payload; pure, never writes local state."""
    root_path = store.require_project(root)
    if task is not None and not isinstance(task, str):
        _invalid("task must be a string")
    task_value = None
    if isinstance(task, str) and task.strip():
        task_value = " ".join(task.split())
    domain_value = _validate_domain(domain)
    if not isinstance(max_chars, int) or isinstance(max_chars, bool) or max_chars < 1:
        _invalid("max_chars must be a positive integer")
    scan = store.load_memory(root_path)
    lint = checks.lint_memory(scan)
    rows, _counts, _domain_counts = _analyze_pages(scan)
    views = candidates.candidate_views(str(root_path), scan.snapshot)
    usage, usage_warning = usage_lib.load_usage(root_path)
    usage_counts = usage_lib.canonical_usage(usage)["counts"]
    warnings = [usage_warning] if usage_warning else []
    tokens = ranking.distinct_tokens(task_value) if task_value is not None else []
    query_norm = ranking.normalize_phrase(task_value) if task_value is not None else ""
    return brief_mod.build_brief(
        task_value,
        domain_value,
        max_chars,
        rows,
        views,
        usage_counts,
        warnings,
        len(lint),
        tokens,
        query_norm,
    )


def record_brief(root, ids):
    """Increment included counts for ids in .onto/usage.json; the only included writer."""
    root_path = store.require_project(root)
    if isinstance(ids, (str, bytes)):
        _invalid("ids must be a sequence of ids")
    try:
        raw_ids = list(ids)
    except TypeError:
        _invalid("ids must be a sequence of ids")
    unique = []
    seen = set()
    for item in raw_ids:
        if not isinstance(item, str) or item == "":
            _invalid("invalid usage id: %r" % (item,))
        if item not in seen:
            seen.add(item)
            unique.append(item)
    unique.sort()
    loaded, read_warning = usage_lib.load_usage(root_path)
    current = usage_lib.canonical_usage(loaded)
    warnings = [read_warning] if read_warning else []
    if not unique:
        return jsonfmt.usage(
            [], False, "; ".join(warnings) or None, current["counts"]
        )
    updated = usage_lib.increment_included(current, unique)
    try:
        usage_lib.write_usage(root_path, updated)
    except model.OntoError as exc:
        warnings.append(exc.message)
        return jsonfmt.usage(
            unique, False, "; ".join(warnings), current["counts"]
        )
    return jsonfmt.usage(
        unique, True, "; ".join(warnings) or None, updated["counts"]
    )


def search(root, query, domain=None, status=None, kind=None, limit=20):
    """Rank pages and candidates for a query; read-only."""
    root_path = store.require_project(root)
    if not isinstance(query, str) or query.strip() == "":
        _invalid("search query must not be empty")
    domain_value = _validate_domain(domain)
    if status is not None and status not in SEARCH_STATUS_VALUES:
        _invalid("invalid status filter: %s" % status)
    if kind is not None and kind not in SEARCH_KIND_VALUES:
        _invalid("invalid kind: %s" % kind)
    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        _invalid("limit must be a positive integer")
    scan = store.load_memory(root_path)
    rows, _counts, _domain_counts = _analyze_pages(scan)
    views = candidates.candidate_views(str(root_path), scan.snapshot)
    usage, usage_warning = usage_lib.load_usage(root_path)
    usage_counts = usage_lib.canonical_usage(usage)["counts"]
    warnings = [usage_warning] if usage_warning else []
    tokens = ranking.distinct_tokens(query)
    query_norm = ranking.normalize_phrase(query)
    matched = []
    matched_page_ids = set()
    matched_domains = set()
    for page, state, reasons in rows:
        if domain_value is not None and page.domain != domain_value:
            continue
        if status is not None and (
            status == "pending" or page.status != status
        ):
            continue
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
        if score == 0:
            continue
        matched_page_ids.add(page.id)
        matched_domains.add(page.domain)
        if kind is not None and kind != "page":
            continue
        counters = _usage_counters(usage_counts, page.id)
        helpful_net = counters["helpful"] - counters["unhelpful"]
        result = {
            "kind": "page",
            "id": page.id,
            "title": page.title if page.title is not None else page.id,
            "status": page.status,
            "state": state,
            "domain": page.domain,
            "path": page.path,
            "source": page.path,
            "score": score,
            "components": components,
            "tier": 2 if page.status == model.STATUS_CERTIFIED else 1,
            "freshness": _page_freshness_value(state),
            "helpful_net": helpful_net,
            "included": counters["included"],
            "reasons": list(reasons),
            "unverified": False,
        }
        key = ranking.result_key(
            score,
            result["tier"],
            result["freshness"],
            helpful_net,
            counters["included"],
            page.id,
        )
        matched.append((key, "page", result))
    if kind is None or kind == "candidate":
        for view in views:
            if view["status"] != "pending":
                continue
            if domain_value is not None and view["domain"] != domain_value:
                continue
            if status is not None and status != "pending":
                continue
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
            if score == 0:
                continue
            counters = _usage_counters(usage_counts, view["id"])
            helpful_net = counters["helpful"] - counters["unhelpful"]
            result = {
                "kind": "candidate",
                "id": view["id"],
                "title": view["title"],
                "status": "pending",
                "state": view["state"],
                "domain": view["domain"],
                "path": None,
                "source": view["source"],
                "score": score,
                "components": components,
                "tier": 0,
                "freshness": view["freshness"],
                "helpful_net": helpful_net,
                "included": counters["included"],
                "reasons": list(view["reasons"]),
                "unverified": True,
            }
            key = ranking.result_key(
                score,
                0,
                view["freshness"],
                helpful_net,
                counters["included"],
                view["id"],
            )
            matched.append((key, "candidate", result))
    matched.sort(key=lambda entry: entry[0])
    page_count = sum(1 for _key, entry_kind, _result in matched if entry_kind == "page")
    candidate_count = sum(
        1 for _key, entry_kind, _result in matched if entry_kind == "candidate"
    )
    results = [entry[2] for entry in matched[:limit]]
    return jsonfmt.search(
        query,
        tokens,
        domain_value,
        status,
        kind,
        limit,
        {
            "pages": page_count,
            "candidates": candidate_count,
            "total": page_count + candidate_count,
        },
        results,
        warnings,
    )


def feedback(root, target, kind):
    """Increment helpful or unhelpful for a page id or candidate id in usage.json."""
    root_path = store.require_project(root)
    if kind not in FEEDBACK_KINDS:
        _invalid("invalid feedback kind: %s" % kind)
    if not isinstance(target, str) or target == "":
        _invalid("unknown target: %s" % target)
    scan = store.load_memory(root_path)
    target_kind = None
    for page in scan.pages:
        if page.id == target:
            target_kind = "page"
            break
    if target_kind is None:
        if target in candidates.load_candidates(str(root_path)):
            target_kind = "candidate"
    if target_kind is None:
        _invalid("unknown target: %s" % target)
    loaded, read_warning = usage_lib.load_usage(root_path)
    current = usage_lib.canonical_usage(loaded)
    warnings = [read_warning] if read_warning else []
    old_counters = usage_lib.counters_for(current, target)
    updated = usage_lib.increment_counter(current, target, kind)
    new_counters = usage_lib.counters_for(updated, target)
    try:
        usage_lib.write_usage(root_path, updated)
    except model.OntoError as exc:
        warnings.append(exc.message)
        return jsonfmt.feedback(
            target, target_kind, kind, False, "; ".join(warnings), old_counters
        )
    return jsonfmt.feedback(
        target, target_kind, kind, True, "; ".join(warnings) or None, new_counters
    )


def page_detail(root, page_id):
    """Return the ontopunk.page/1 payload for one page; read-only."""
    root_path = store.require_project(root)
    rel_path, domain, slug, data = _locate_existing_page(root_path, page_id)
    page = fmt.parse_page(rel_path, domain, slug, data)
    snapshot = store.WorktreeSnapshot(root_path)
    state, reasons = freshness.compute_state(page, snapshot)
    lint = checks.lint_page(page)
    header = {
        "title": page.title,
        "owner": page.owner,
        "status": page.status,
        "anchors": list(page.anchor_items),
        "sources": list(page.sources),
        "certified_anchors": list(page.certified_anchors_items),
        "certified_body": page.certified_body,
        "certified_commit": page.certified_commit,
    }
    sections = fmt.parse_sections(page)
    views = {}
    anchors_out = []
    for anchor in page.anchors:
        if anchor.path not in views:
            views[anchor.path] = gitscan.anchor_view(root_path, anchor.path)
        view = views[anchor.path]
        file_data = snapshot.read(anchor.path)
        exists = file_data is not None
        anchor_reasons = []
        if file_data is None:
            anchor_state = "missing"
            anchor_reasons = ["anchor-missing %s" % anchor.path]
        elif anchor.symbol is not None and not anchor_lib.symbol_resolves(
            anchor.path, file_data, anchor.symbol
        ):
            anchor_state = "missing"
            anchor_reasons = ["symbol-missing %s" % anchor.text]
        elif page.status != model.STATUS_CERTIFIED:
            anchor_state = "draft"
        elif page.certified_anchors_map.get(anchor.text) == anchor_lib.hash_bytes(
            file_data
        ):
            anchor_state = "fresh"
        else:
            anchor_state = "changed"
            anchor_reasons = ["anchor-changed %s" % anchor.text]
        anchors_out.append(
            {
                "anchor": anchor.text,
                "path": anchor.path,
                "symbol": anchor.symbol,
                "state": anchor_state,
                "exists": exists,
                "reasons": anchor_reasons,
                "anchor_view": {"kind": view["kind"], "text": view["text"]},
            }
        )
    return jsonfmt.page(
        page.id,
        domain,
        slug,
        rel_path,
        state,
        list(reasons),
        header,
        sections,
        anchors_out,
        [issue.as_dict() for issue in lint],
    )


def list_candidates(root, status=None):
    """Return the ontopunk.candidates/1 payload with per-candidate status."""
    root_path = store.require_project(root)
    if status is not None and status not in CANDIDATE_STATUS_VALUES:
        _invalid("invalid candidate status: %s" % status)
    views = candidates.candidate_views(str(root_path))
    counts = {"pending": 0, "promoted": 0, "dismissed": 0, "total": len(views)}
    for view in views:
        counts[view["status"]] += 1
    items = []
    for view in views:
        if status is not None and view["status"] != status:
            continue
        items.append(
            {
                "id": view["id"],
                "kind": view["kind"],
                "status": view["status"],
                "state": view["state"],
                "reasons": list(view["reasons"]),
                "text": view["text"],
                "title": view["title"],
                "source": view["source"],
                "sources": list(view["sources"]),
                "domain": view["domain"],
                "page": view["page"],
                "promoted_page": view["promoted_page"],
                "anchors": list(view["anchors"]),
                "created_commit": view["created_commit"],
                "term": view["term"],
                "source_kind": view["source_kind"],
                "source_path": view["source_path"],
                "source_ref": view["source_ref"],
            }
        )
    return jsonfmt.candidates(status, counts, items)


def graph(root, domain=None):
    """Return the ontopunk.graph/1 payload for the memory map; read-only."""
    root_path = store.require_project(root)
    domain_value = _validate_domain(domain)
    scan = store.load_memory(root_path)
    rows, _counts, _domain_counts = _analyze_pages(scan)
    return graph_mod.build_graph(scan, rows, domain_value)


def _page_freshness_value(state):
    if state == model.STATE_FRESH:
        return 2
    if state == model.STATE_STALE:
        return 0
    return 1


def _usage_counters(usage_counts, target):
    entry = usage_counts.get(target)
    if not isinstance(entry, dict):
        return {"included": 0, "helpful": 0, "unhelpful": 0}
    return {
        "included": int(entry.get("included", 0)),
        "helpful": int(entry.get("helpful", 0)),
        "unhelpful": int(entry.get("unhelpful", 0)),
    }


def _invalid(message):
    raise model.OntoError(
        model.CATEGORY_CANNOT_JUDGE, message, model.EXIT_CANNOT_JUDGE
    )


def _validation_failed(details):
    text = details if isinstance(details, str) else "; ".join(details)
    raise model.OntoError(
        model.CATEGORY_VIOLATION, "validation failed: %s" % text, model.EXIT_VIOLATION
    )


def _has_control(text):
    return any(ord(char) < 32 or ord(char) == 127 for char in text)


def _require_repo_path(value):
    if not isinstance(value, str) or value.strip() == "":
        _invalid("repository path is empty")
    if _has_control(value):
        _invalid("repository path contains control characters")
    return value.strip()


def _validate_owner(owner, required=False):
    if owner is None:
        if required:
            _invalid("owner is required (use --owner)")
        return None
    if not isinstance(owner, str):
        _invalid("invalid owner: %r" % (owner,))
    text = owner.strip()
    if text == "":
        if required:
            _invalid("owner is required (use --owner)")
        _invalid("invalid owner: %s" % owner)
    if (
        len(text) > MAX_OWNER_LENGTH
        or _has_control(text)
        or ROLE_PATTERN.match(text) is None
    ):
        _invalid("invalid owner: %s" % owner)
    return text


def _validate_title(title):
    if title is None:
        return None
    if not isinstance(title, str):
        _invalid("invalid title: %r" % (title,))
    text = title.strip()
    if (
        text == ""
        or len(text) > MAX_TITLE_LENGTH
        or _has_control(text)
        or text.startswith("-")
    ):
        _invalid("invalid title: %s" % title)
    return text


def _validate_domain(domain):
    if domain is None:
        return None
    if not model.is_valid_name(domain):
        _invalid("invalid domain name: %s" % domain)
    return domain


def _validate_anchors(anchors_input):
    result = []
    seen = set()
    for item in anchors_input:
        if not isinstance(item, str):
            _invalid("invalid anchor: %r" % (item,))
        text = item.strip()
        if text == "" or "," in text:
            _invalid("invalid anchor: %s" % item)
        try:
            parsed = anchor_lib.parse_anchor(text)
        except ValueError as exc:
            _invalid("invalid anchor: %s (%s)" % (text, exc))
        if text in seen:
            continue
        seen.add(text)
        result.append(parsed)
    return result


def _validate_sources(sources_input):
    result = []
    seen = set()
    for item in sources_input:
        if not isinstance(item, str):
            _invalid("invalid source: %r" % (item,))
        text = item.strip()
        if text == "" or "," in text or _has_control(text):
            _invalid("invalid source: %s" % item)
        if text in seen:
            continue
        seen.add(text)
        result.append(text)
    return result


def _normalize_note_page(page, domain):
    if page is None:
        return None
    if not isinstance(page, str):
        _invalid("invalid page target: %r" % (page,))
    value = page.strip()
    if value == "":
        _invalid("invalid page target: %s" % page)
    if "/" in value:
        parts = value.split("/")
        if (
            len(parts) != 2
            or not model.is_valid_name(parts[0])
            or not model.is_valid_name(parts[1])
        ):
            _invalid("invalid page target: %s" % page)
        if domain is not None and domain != parts[0]:
            _invalid("page domain does not match domain: %s" % page)
        return parts[0] + "/" + parts[1]
    if not model.is_valid_name(value):
        _invalid("invalid page target: %s" % page)
    if domain is None:
        _invalid("page requires a domain: %s" % page)
    return domain + "/" + value


def _note_payload_from_record(record, created):
    record_id = record.get("id")
    text_value = record.get("text") if isinstance(record.get("text"), str) else ""
    domain_value = record.get("domain")
    if not isinstance(domain_value, str) or domain_value == "":
        domain_value = None
    page_value = record.get("page")
    if not isinstance(page_value, str) or page_value == "":
        page_value = None
    anchors_value = record.get("anchors")
    if not isinstance(anchors_value, list):
        anchors_value = []
    anchors_clean = [item for item in anchors_value if isinstance(item, str)]
    sources_value = record.get("sources")
    if not isinstance(sources_value, list):
        sources_value = []
    sources_clean = [item for item in sources_value if isinstance(item, str)]
    commit_value = record.get("created_commit")
    if not isinstance(commit_value, str) or commit_value == "":
        commit_value = None
    return jsonfmt.note(
        record_id,
        text_value,
        domain_value,
        page_value,
        anchors_clean,
        sources_clean,
        commit_value,
        created,
    )


def _extract_candidate(kind, record, candidate_id):
    bad = "invalid candidate record: %s" % candidate_id
    text = record.get("text")
    if not isinstance(text, str):
        _invalid(bad)
    normalized = candidates.normalize_text(text)
    if not normalized:
        _invalid(bad)
    if kind == "note":
        if _has_control(normalized):
            _invalid(bad)
        raw_anchors = record.get("anchors", [])
        if raw_anchors is None:
            raw_anchors = []
        if not isinstance(raw_anchors, list) or not all(
            isinstance(item, str) for item in raw_anchors
        ):
            _invalid(bad)
        try:
            stored_anchors = _validate_anchors(raw_anchors)
        except model.OntoError:
            _invalid(bad)
        raw_sources = record.get("sources", [])
        if raw_sources is None:
            raw_sources = []
        if not isinstance(raw_sources, list) or not all(
            isinstance(item, str) for item in raw_sources
        ):
            _invalid(bad)
        try:
            stored_sources = _validate_sources(raw_sources)
        except model.OntoError:
            _invalid(bad)
        created_commit = record.get("created_commit")
        if created_commit == "":
            created_commit = None
        if created_commit is not None and (
            not isinstance(created_commit, str) or _has_control(created_commit)
        ):
            _invalid(bad)
        if stored_sources:
            source_label = ", ".join(stored_sources)
        elif created_commit:
            source_label = "commit " + created_commit
        else:
            source_label = "uncommitted"
        return {
            "kind": "note",
            "text": normalized,
            "stored_anchors": stored_anchors,
            "header_sources": stored_sources,
            "source_label": source_label,
        }
    source_ref = record.get("source_ref")
    if not isinstance(source_ref, str):
        _invalid(bad)
    source_ref = source_ref.strip()
    if source_ref == "" or "," in source_ref or _has_control(source_ref):
        _invalid(bad)
    return {
        "kind": "snippet",
        "text": normalized,
        "stored_anchors": [],
        "header_sources": [source_ref],
        "source_label": source_ref,
    }


def _candidate_body(text, source_label):
    return (
        "## Facts\n"
        "- %s (%s)\n"
        "## Decisions\n"
        "None.\n"
        "## Invariants and traps\n"
        "None.\n"
        "## Open questions\n"
        "None.\n"
    ) % (text, source_label)


def _parse_and_lint(rel_path, domain, slug, data):
    parsed = fmt.parse_page(rel_path, domain, slug, data)
    return checks.lint_page(parsed), parsed


def _resolve_page_target(target):
    if not isinstance(target, str):
        return None
    value = target.strip()
    if value.startswith("memory/"):
        parts = value.split("/")
        if len(parts) == 3 and parts[0] == "memory" and parts[2].endswith(".md"):
            domain = parts[1]
            slug = parts[2][:-3]
            if model.is_valid_name(domain) and model.is_valid_name(slug):
                return domain, slug
        return None
    if "/" in value:
        parts = value.split("/")
        if (
            len(parts) == 2
            and model.is_valid_name(parts[0])
            and model.is_valid_name(parts[1])
        ):
            return parts[0], parts[1]
    return None


def _locate_existing_page(root_path, target):
    resolved = _resolve_page_target(target)
    if resolved is None:
        _invalid("unknown page: %s" % target)
    domain, slug = resolved
    rel_path = "memory/%s/%s.md" % (domain, slug)
    path = root_path.joinpath(*rel_path.split("/"))
    if not path.is_file():
        _invalid("unknown page: %s" % target)
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise model.OntoError(
            model.CATEGORY_CANNOT_JUDGE,
            "cannot read %s: %s" % (rel_path, exc.strerror or "I/O error"),
            model.EXIT_CANNOT_JUDGE,
        )
    if fmt.is_knowledge_page(data):
        _invalid("unknown page: %s" % target)
    return rel_path, domain, slug, data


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


def knowledge_state(root, env=None):
    """Return the ontopunk.knowledge_state/1 envelope for the workspace."""
    from . import gnosis_service

    result = gnosis_service.state(root, env=env)
    return jsonfmt.knowledge_state(
        result["states"], result["affected"], result["proofs"], result["impact"]
    )


def knowledge_doubt(root, target, actor, reason=None, proof=None, env=None):
    """Append a human doubt; return ontopunk.knowledge_event/1."""
    from . import gnosis_service

    result = gnosis_service.doubt(
        root, target, actor, reason=reason, proof=proof, env=env
    )
    return jsonfmt.knowledge_event(
        "doubt", result["event"], result["created"], result["target"]
    )


def knowledge_resolve(
    root, doubt_id, actor, outcome, basis, evidence=None, note=None, env=None
):
    """Append a human resolution; return ontopunk.knowledge_event/1."""
    from . import gnosis_service

    result = gnosis_service.resolve(
        root,
        doubt_id,
        actor,
        outcome,
        basis,
        evidence=evidence,
        note=note,
        env=env,
    )
    return jsonfmt.knowledge_event(
        "resolution", result["event"], result["created"], result["target"]
    )


def knowledge_inbox(root, env=None):
    """Return the ontopunk.knowledge_inbox/1 envelope (separate from anchor inbox N)."""
    from . import gnosis_service

    result = gnosis_service.inbox(root, env=env)
    return jsonfmt.knowledge_inbox(result["counts"], result["sections"])


def knowledge_graph(root, env=None):
    """Return the ontopunk.knowledge_graph/1 envelope for the workspace."""
    from . import gnosis_service

    result = gnosis_service.graph(root, env=env)
    return jsonfmt.knowledge_graph(result["nodes"], result["edges"], result["impact"])


def knowledge_keys(env=None):
    """Return the ontopunk.knowledge_keys/1 envelope listing local public key metadata."""
    from . import gnosis_service

    return jsonfmt.knowledge_keys(gnosis_service.keys(env=env))
