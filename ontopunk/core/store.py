"""Worktree snapshot, memory loader, local candidate counts and workspace init."""

from __future__ import annotations

import errno
import json
import os
import stat
from pathlib import Path

from . import format, gitscan, model

MEMORY_README = """# Project memory

Tracked memory pages live in `memory/<domain>/<slug>.md`; an optional
`memory/<domain>/_domain.md` names the domain `steward` and `scope`.

Each page opens with a strict `---` header of single-line `key: value` entries:
required `title`, `owner`, `status` (`draft` or `certified`) and `anchors`
(comma-separated repo-relative paths, optionally `#Symbol` or `#Class.method`);
optional `sources`, `certified_anchors`, `certified_body`, `certified_commit`.

Certified pages carry the four sections `## Facts`, `## Decisions`,
`## Invariants and traps`, `## Open questions` in that order. Only `onto certify`
writes the certified stamps. Local agent state lives in `.onto/` and is never
committed.
"""


class WorktreeSnapshot:
    """Read-only working-tree view of repository files, cached per instance."""

    __slots__ = ("root", "source", "_cache")

    def __init__(self, root):
        self.root = Path(root)
        self.source = "worktree"
        self._cache = {}

    def read(self, rel):
        if rel in self._cache:
            return self._cache[rel]
        path = self.root.joinpath(*rel.split("/"))
        try:
            info = os.stat(path)
        except OSError as exc:
            if exc.errno in (errno.ENOENT, errno.ENOTDIR, errno.EINVAL):
                data = None
            else:
                raise model.OntoError(
                    model.CATEGORY_CANNOT_JUDGE,
                    "cannot read %s: %s" % (rel, exc.strerror or "I/O error"),
                    model.EXIT_CANNOT_JUDGE,
                )
        else:
            if not stat.S_ISREG(info.st_mode):
                data = None
            else:
                try:
                    data = path.read_bytes()
                except OSError as exc:
                    raise model.OntoError(
                        model.CATEGORY_CANNOT_JUDGE,
                        "cannot read %s: %s" % (rel, exc.strerror or "I/O error"),
                        model.EXIT_CANNOT_JUDGE,
                    )
        self._cache[rel] = data
        return data


class IndexSnapshot:
    """Read-only git-index view of repository files, cached per instance."""

    __slots__ = ("root", "source", "_cache")

    def __init__(self, root):
        self.root = Path(root)
        self.source = "index"
        self._cache = {}

    def read(self, rel):
        if rel in self._cache:
            return self._cache[rel]
        data = gitscan.index_file(str(self.root), rel)
        self._cache[rel] = data
        return data


class MemoryScan:
    """Loaded memory snapshot: domains, pages, domain docs, path-level issues."""

    __slots__ = ("root", "snapshot", "domains", "pages", "domain_docs", "issues")

    def __init__(self, root, snapshot):
        self.root = root
        self.snapshot = snapshot
        self.domains = []
        self.pages = []
        self.domain_docs = {}
        self.issues = []


def require_project(root):
    """Return the resolved project path; raise OntoError(2) if root or memory/ is missing."""
    root_path = Path(root).resolve()
    if not root_path.is_dir():
        raise model.OntoError(
            model.CATEGORY_CANNOT_JUDGE, "project directory not found", model.EXIT_CANNOT_JUDGE
        )
    if not (root_path / "memory").is_dir():
        raise model.OntoError(
            model.CATEGORY_CANNOT_JUDGE, "memory/ not found (run onto init)", model.EXIT_CANNOT_JUDGE
        )
    return root_path


def load_memory(root):
    """Load memory/ from the working tree; raise OntoError(2) when it is missing."""
    root_path = require_project(root)
    memory_dir = root_path / "memory"
    snapshot = WorktreeSnapshot(root_path)
    scan = MemoryScan(root_path, snapshot)
    try:
        children = list(memory_dir.iterdir())
    except OSError as exc:
        raise model.OntoError(
            model.CATEGORY_CANNOT_JUDGE,
            "cannot read memory/: %s" % (exc.strerror or "I/O error"),
            model.EXIT_CANNOT_JUDGE,
        )
    for child in children:
        try:
            is_dir = child.is_dir()
        except OSError:
            is_dir = False
        if is_dir and model.is_valid_name(child.name):
            scan.domains.append(child.name)
    scan.domains.sort()
    for dirpath, dirnames, filenames in os.walk(str(memory_dir)):
        dirnames[:] = sorted(name for name in dirnames if not name.startswith("."))
        filenames.sort()
        rel_parts = Path(dirpath).relative_to(root_path).parts
        rel_dir = "/".join(rel_parts)
        for name in filenames:
            _classify_file(scan, rel_dir + "/" + name, name)
    scan.pages.sort(key=lambda page: page.path)
    return scan


def load_memory_index(root):
    """Load memory/ from the git index; raise OntoError(2) when unavailable."""
    root_path = require_project(root)
    gitscan.require_git_root(str(root_path))
    snapshot = IndexSnapshot(root_path)
    scan = MemoryScan(root_path, snapshot)
    paths = gitscan.index_memory_paths(str(root_path))
    for rel in paths:
        parts = rel.split("/")
        if len(parts) >= 3 and model.is_valid_name(parts[1]):
            if parts[1] not in scan.domains:
                scan.domains.append(parts[1])
    scan.domains.sort()
    for rel in paths:
        parts = rel.split("/")
        if any(part.startswith(".") for part in parts):
            continue
        _classify_file(scan, rel, parts[-1])
    scan.pages.sort(key=lambda page: page.path)
    return scan


def _classify_file(scan, rel, name):
    if rel == "memory/README.md":
        return
    if name.startswith("."):
        return
    parts = rel.split("/")
    if name.startswith("_"):
        if len(parts) == 3 and name == "_domain.md":
            domain = parts[1]
            if not model.is_valid_name(domain):
                scan.issues.append(model.Issue(rel, 1, "invalid domain name: %s" % domain))
                return
            data = scan.snapshot.read(rel)
            if data is not None:
                scan.domain_docs[domain] = format.parse_domain_doc(rel, domain, data)
        return
    if not name.endswith(".md"):
        return
    if len(parts) != 3:
        scan.issues.append(model.Issue(rel, 1, "page must live at memory/<domain>/<slug>.md"))
        return
    domain = parts[1]
    slug = name[:-3]
    if not model.is_valid_name(domain):
        scan.issues.append(model.Issue(rel, 1, "invalid domain name: %s" % domain))
        return
    if not model.is_valid_name(slug):
        scan.issues.append(model.Issue(rel, 1, "invalid page name: %s" % slug))
        return
    data = scan.snapshot.read(rel)
    if data is not None:
        scan.pages.append(format.parse_page(rel, domain, slug, data))


def initialize(root, domain=None):
    """Create memory/, memory/README.md, .onto/ and the .gitignore entry; idempotent."""
    if domain is not None and not model.is_valid_name(domain):
        raise model.OntoError(
            model.CATEGORY_CANNOT_JUDGE,
            "invalid domain name: %s" % domain,
            model.EXIT_CANNOT_JUDGE,
        )
    root_path = Path(root)
    if not root_path.is_dir():
        raise model.OntoError(
            model.CATEGORY_CANNOT_JUDGE, "project directory not found", model.EXIT_CANNOT_JUDGE
        )
    created = []
    existing = []
    try:
        _ensure_directory(root_path / "memory", "memory/", created, existing)
        readme = root_path / "memory" / "README.md"
        if readme.exists():
            existing.append("memory/README.md")
        else:
            readme.write_bytes(MEMORY_README.encode("utf-8"))
            created.append("memory/README.md")
        _ensure_directory(root_path / ".onto", ".onto/", created, existing)
        if domain is not None:
            _ensure_directory(
                root_path / "memory" / domain, "memory/%s/" % domain, created, existing
            )
        gitignore_state = _ensure_gitignore(root_path / ".gitignore")
    except OSError as exc:
        raise model.OntoError(
            model.CATEGORY_CANNOT_JUDGE,
            "cannot initialize project: %s" % (exc.strerror or "I/O error"),
            model.EXIT_CANNOT_JUDGE,
        )
    return {
        "created": created,
        "existing": existing,
        "gitignore": gitignore_state,
        "domain": domain,
    }


def _ensure_directory(path, label, created, existing):
    if path.is_dir():
        existing.append(label)
        return
    path.mkdir(parents=True)
    created.append(label)


def _ensure_gitignore(path):
    if path.is_file():
        data = path.read_bytes()
        text = data.decode("utf-8-sig", "replace").replace("\r\n", "\n")
        lines = [line.strip() for line in text.split("\n")]
        if any(line in (".onto/", ".onto", "/.onto/", "/.onto") for line in lines):
            return "unchanged"
        if data and not data.endswith(b"\n"):
            data += b"\n"
        path.write_bytes(data + b".onto/\n")
        return "updated"
    path.write_bytes(b".onto/\n")
    return "created"


def write_atomic(path, data, label):
    """Write bytes atomically through a sibling temp file and os.replace."""
    path = Path(path)
    temp = path.with_name(path.name + ".tmp")
    try:
        if not path.parent.is_dir():
            path.parent.mkdir(parents=True)
        temp.write_bytes(data)
        os.replace(str(temp), str(path))
    except OSError as exc:
        try:
            if temp.exists():
                temp.unlink()
        except OSError:
            pass
        raise model.OntoError(
            model.CATEGORY_CANNOT_JUDGE,
            "cannot write %s: %s" % (label, exc.strerror or "I/O error"),
            model.EXIT_CANNOT_JUDGE,
        )


def pending_candidates(root):
    """Count pending note and snippet records not suppressed by decisions.json."""
    root_path = Path(root)
    suppressed = _load_suppressed(root_path / ".onto" / "decisions.json")
    notes = _count_records(root_path / ".onto" / "notes.jsonl", suppressed)
    snippets = _count_records(root_path / ".onto" / "learned" / "snippets.jsonl", suppressed)
    return {"notes": notes, "snippets": snippets, "total": notes + snippets}


def _load_suppressed(path):
    try:
        raw = path.read_bytes().decode("utf-8", "replace")
    except OSError:
        return set()
    try:
        document = json.loads(raw)
    except ValueError:
        return set()
    suppressed = set()
    if not isinstance(document, dict):
        return suppressed
    promoted = document.get("promoted")
    if isinstance(promoted, dict):
        for key in promoted.keys():
            if isinstance(key, str) and key:
                suppressed.add(key)
    dismissed = document.get("dismissed")
    if isinstance(dismissed, list):
        for item in dismissed:
            if isinstance(item, str) and item:
                suppressed.add(item)
    return suppressed


def _count_records(path, suppressed):
    try:
        raw = path.read_bytes()
    except OSError:
        return 0
    count = 0
    for line in raw.decode("utf-8", "replace").split("\n"):
        text = line.strip()
        if not text:
            continue
        try:
            record = json.loads(text)
        except ValueError:
            continue
        if not isinstance(record, dict):
            continue
        record_id = record.get("id")
        if not isinstance(record_id, str) or not record_id:
            continue
        if record_id in suppressed:
            continue
        count += 1
    return count
