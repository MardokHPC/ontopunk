"""Core data model, shared constants and error type."""

from __future__ import annotations

import re

NAME_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]*$")
HASH_PATTERN = re.compile(r"^[0-9a-f]{12}$")
COMMIT_PATTERN = re.compile(r"^[0-9a-f]{7,40}$")
SYMBOL_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)?$")

STATE_FRESH = "fresh"
STATE_NEEDS_REVIEW = "needs-review"
STATE_STALE = "stale"
STATE_DRAFT = "draft"
STATES = (STATE_FRESH, STATE_NEEDS_REVIEW, STATE_STALE, STATE_DRAFT)
STATE_COUNT_KEYS = {
    STATE_FRESH: "fresh",
    STATE_NEEDS_REVIEW: "needs_review",
    STATE_STALE: "stale",
    STATE_DRAFT: "draft",
}
COUNT_KEYS = ("pages", "fresh", "needs_review", "stale", "draft")

STATUS_DRAFT = "draft"
STATUS_CERTIFIED = "certified"

HEADINGS = ("Facts", "Decisions", "Invariants and traps", "Open questions")

PAGE_KEYS = (
    "title",
    "owner",
    "status",
    "anchors",
    "sources",
    "certified_anchors",
    "certified_body",
    "certified_commit",
)
PAGE_REQUIRED_KEYS = ("title", "owner", "status", "anchors")
PAGE_LIST_KEYS = ("anchors", "sources", "certified_anchors")
PAGE_SCALAR_KEYS = ("title", "owner", "status", "certified_body", "certified_commit")
STAMP_KEYS = ("certified_anchors", "certified_body", "certified_commit")

DOMAIN_KEYS = ("steward", "scope")
DOMAIN_REQUIRED_KEYS = ("steward",)
DOMAIN_SCALAR_KEYS = ("steward", "scope")

EXIT_OK = 0
EXIT_VIOLATION = 1
EXIT_CANNOT_JUDGE = 2
CATEGORY_VIOLATION = "violation"
CATEGORY_CANNOT_JUDGE = "cannot-judge"


def is_valid_name(value):
    return isinstance(value, str) and NAME_PATTERN.match(value) is not None


def empty_counts():
    return {"pages": 0, "fresh": 0, "needs_review": 0, "stale": 0, "draft": 0}


class OntoError(Exception):
    """Service error mapped by the CLI to an error envelope and exit code 1 or 2."""

    def __init__(self, category, message, exit_code):
        Exception.__init__(self, message)
        if (category, exit_code) not in (
            (CATEGORY_VIOLATION, EXIT_VIOLATION),
            (CATEGORY_CANNOT_JUDGE, EXIT_CANNOT_JUDGE),
        ):
            raise ValueError("invalid OntoError category/exit_code pair")
        self.category = category
        self.message = message
        self.exit_code = exit_code


class Issue:
    """One lint finding: repo-relative POSIX path, 1-based line, message."""

    __slots__ = ("path", "line", "message")

    def __init__(self, path, line, message):
        self.path = path
        self.line = int(line)
        self.message = message

    def as_dict(self):
        return {"path": self.path, "line": self.line, "message": self.message}

    def as_text(self):
        return "%s:%d: %s" % (self.path, self.line, self.message)

    def key(self):
        return (self.path, self.line, self.message)


class Anchor:
    """A parsed code anchor: repo-relative POSIX path and optional symbol."""

    __slots__ = ("text", "path", "symbol")

    def __init__(self, text, path, symbol):
        self.text = text
        self.path = path
        self.symbol = symbol


class Page:
    """Parsed page candidate: typed header fields, body bytes and parse issues."""

    __slots__ = (
        "domain",
        "slug",
        "id",
        "path",
        "has_header",
        "entries",
        "key_lines",
        "raw",
        "title",
        "owner",
        "status",
        "anchors",
        "anchor_items",
        "sources",
        "certified_anchors_items",
        "certified_anchors_map",
        "certified_body",
        "certified_commit",
        "body",
        "body_bytes",
        "body_line",
        "format_issues",
    )

    def __init__(self, domain, slug, path):
        self.domain = domain
        self.slug = slug
        self.id = "%s/%s" % (domain, slug)
        self.path = path
        self.has_header = False
        self.entries = []
        self.key_lines = {}
        self.raw = {}
        self.title = None
        self.owner = None
        self.status = None
        self.anchors = []
        self.anchor_items = []
        self.sources = []
        self.certified_anchors_items = []
        self.certified_anchors_map = {}
        self.certified_body = None
        self.certified_commit = None
        self.body = ""
        self.body_bytes = b""
        self.body_line = 1
        self.format_issues = []


class DomainDoc:
    """Parsed ``memory/<domain>/_domain.md``: steward, optional scope, prose body."""

    __slots__ = (
        "domain",
        "path",
        "has_header",
        "entries",
        "key_lines",
        "raw",
        "steward",
        "scope",
        "body",
        "body_line",
        "format_issues",
    )

    def __init__(self, domain, path):
        self.domain = domain
        self.path = path
        self.has_header = False
        self.entries = []
        self.key_lines = {}
        self.raw = {}
        self.steward = None
        self.scope = None
        self.body = ""
        self.body_line = 1
        self.format_issues = []
