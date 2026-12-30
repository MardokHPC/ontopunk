"""Contract tests: schema templates, CLI parity and error envelopes."""

from __future__ import annotations

import contextlib
import copy
import io
import json
import os
import shutil
import unittest
from unittest import mock

import support

from ontopunk.cli import main as cli_main
from ontopunk.core import jsonfmt, model, service

STR = ("str",)
NULLABLE_STR = ("str", "null")
INT = ("int",)
BOOL = ("bool",)


def ENUM(*values):
    return ("enum", tuple(values))


COUNTS = {
    "pages": INT,
    "fresh": INT,
    "needs_review": INT,
    "stale": INT,
    "draft": INT,
}
DOMAIN_SUMMARY = {
    "name": STR,
    "steward": NULLABLE_STR,
    "scope": NULLABLE_STR,
    "counts": COUNTS,
}
PAGE_SUMMARY = {
    "id": STR,
    "domain": STR,
    "slug": STR,
    "path": STR,
    "title": NULLABLE_STR,
    "owner": NULLABLE_STR,
    "status": NULLABLE_STR,
    "state": ENUM("fresh", "needs-review", "stale", "draft"),
    "reasons": [STR],
}
LINT_FINDING = {"path": STR, "line": INT, "message": STR}
INFO = {
    "page": STR,
    "rule": ENUM("needs-review", "stale", "unresolved-anchor"),
    "reasons": [STR],
}
INBOX_COUNTS = {
    "proposals": INT,
    "needs_review": INT,
    "new_pages": INT,
    "total": INT,
}
CARD_DEFAULTS = {
    "domain": NULLABLE_STR,
    "slug": STR,
    "title": NULLABLE_STR,
    "owner": NULLABLE_STR,
    "anchors": [STR],
    "ready": BOOL,
    "missing": [STR],
}
DIFF_ITEM = {"path": STR, "kind": ENUM("diff", "commit", "none"), "text": NULLABLE_STR}
INBOX_ANCHOR = {
    "text": STR,
    "path": STR,
    "symbol": NULLABLE_STR,
    "state": ENUM("fresh", "changed", "missing", "draft"),
    "exists": BOOL,
    "reasons": [STR],
}
PROPOSAL_CARD = {
    "id": STR,
    "kind": ENUM("note", "snippet"),
    "text": STR,
    "title": STR,
    "source": STR,
    "sources": [STR],
    "domain": NULLABLE_STR,
    "page_hint": NULLABLE_STR,
    "anchors": [STR],
    "files": [STR],
    "diff": [DIFF_ITEM],
    "state": ENUM("fresh", "stale"),
    "reasons": [STR],
    "defaults": CARD_DEFAULTS,
}
PAGE_CARD = {
    "id": STR,
    "kind": ("const", "page"),
    "path": STR,
    "title": NULLABLE_STR,
    "owner": NULLABLE_STR,
    "status": NULLABLE_STR,
    "state": ENUM("needs-review", "stale", "draft"),
    "reasons": [STR],
    "text": STR,
    "anchors": [INBOX_ANCHOR],
    "files": [STR],
    "diff": [DIFF_ITEM],
    "defaults": CARD_DEFAULTS,
}
INIT_RESULT_WITH_SCHEMA = {
    "schema": ("const", "ontopunk.init/1"),
    "created": [STR],
    "existing": [STR],
    "gitignore": ENUM("created", "updated", "unchanged"),
    "domain": NULLABLE_STR,
}
PENDING = {"notes": INT, "snippets": INT, "total": INT}
COMPONENTS = {
    "phrase": INT,
    "title": INT,
    "body": INT,
    "anchors": INT,
    "tokens": INT,
    "note_reference": INT,
}
COUNTERS = {"included": INT, "helpful": INT, "unhelpful": INT}
PAGE_HEADER = {
    "title": NULLABLE_STR,
    "owner": NULLABLE_STR,
    "status": NULLABLE_STR,
    "anchors": [STR],
    "sources": [STR],
    "certified_anchors": [STR],
    "certified_body": NULLABLE_STR,
    "certified_commit": NULLABLE_STR,
}
SECTION_LINE = {"line": INT, "text": STR}
SECTION = {
    "name": NULLABLE_STR,
    "heading": NULLABLE_STR,
    "line": INT,
    "lines": [SECTION_LINE],
}
ANCHOR_VIEW = {"kind": ENUM("diff", "commit", "none"), "text": NULLABLE_STR}
PAGE_ANCHOR = {
    "anchor": STR,
    "path": STR,
    "symbol": NULLABLE_STR,
    "state": ENUM("fresh", "changed", "missing", "draft"),
    "exists": BOOL,
    "reasons": [STR],
    "anchor_view": ANCHOR_VIEW,
}
CANDIDATE_ITEM = {
    "id": STR,
    "kind": ENUM("note", "snippet"),
    "status": ENUM("pending", "promoted", "dismissed"),
    "state": ENUM("fresh", "stale"),
    "reasons": [STR],
    "text": STR,
    "title": STR,
    "source": STR,
    "sources": [STR],
    "domain": NULLABLE_STR,
    "page": NULLABLE_STR,
    "promoted_page": NULLABLE_STR,
    "anchors": [STR],
    "created_commit": NULLABLE_STR,
    "term": NULLABLE_STR,
    "source_kind": NULLABLE_STR,
    "source_path": NULLABLE_STR,
    "source_ref": NULLABLE_STR,
}
DOMAIN_NODE = {
    "id": STR,
    "type": ("const", "domain"),
    "label": STR,
    "name": STR,
    "steward": NULLABLE_STR,
    "scope": NULLABLE_STR,
}
PAGE_NODE = {
    "id": STR,
    "type": ("const", "page"),
    "label": STR,
    "page": STR,
    "domain": STR,
    "slug": STR,
    "path": STR,
    "title": NULLABLE_STR,
    "status": NULLABLE_STR,
    "state": ENUM("fresh", "needs-review", "stale", "draft"),
    "reasons": [STR],
}
ANCHOR_NODE = {
    "id": STR,
    "type": ("const", "anchor"),
    "label": STR,
    "anchor": STR,
    "path": STR,
    "symbol": NULLABLE_STR,
    "missing": BOOL,
}
GRAPH_EDGE = {
    "id": STR,
    "source": STR,
    "target": STR,
    "kind": ENUM("domain-page", "page-anchor"),
}
STATE_VALUES = ("fresh", "needs-review", "stale", "draft")
BRIEF_COUNTS = {
    "pages": INT,
    "certified": INT,
    "draft": INT,
    "needs_review": INT,
    "stale": INT,
    "candidates": INT,
}
BRIEF_ITEM = {
    "id": STR,
    "kind": ENUM("page", "candidate"),
    "status": NULLABLE_STR,
    "tier": INT,
    "state": ENUM(*STATE_VALUES),
    "title": STR,
    "body": STR,
    "source": STR,
    "anchors": [STR],
    "reasons": [STR],
    "score": INT,
    "components": COMPONENTS,
    "citations": [STR],
    "unverified": BOOL,
    "truncated": BOOL,
}
OMITTED = {"id": STR, "reason": ENUM("budget")}
SEARCH_COUNTS = {"pages": INT, "candidates": INT, "total": INT}
SEARCH_RESULT = {
    "kind": ENUM("page", "candidate"),
    "id": STR,
    "title": STR,
    "status": NULLABLE_STR,
    "state": ENUM(*STATE_VALUES),
    "domain": NULLABLE_STR,
    "path": NULLABLE_STR,
    "source": STR,
    "score": INT,
    "components": COMPONENTS,
    "tier": INT,
    "freshness": INT,
    "helpful_net": INT,
    "included": INT,
    "reasons": [STR],
    "unverified": BOOL,
}
LEARN_SNIPPET = {
    "id": STR,
    "kind": ("const", "snippet"),
    "source_kind": ENUM("doc", "comment", "commit"),
    "source_path": STR,
    "source_ref": STR,
    "source_sha256": STR,
    "source_time": INT,
    "text": STR,
    "term": STR,
}
LEARN_COUNTS = {
    "total": INT,
    "doc": INT,
    "comment": INT,
    "commit": INT,
    "suppressed": INT,
}
INSTALL_CHAT_ENTRY = {
    "kind": ENUM("rule", "command"),
    "tool": STR,
    "name": NULLABLE_STR,
    "path": STR,
    "status": ENUM(
        "wrote",
        "up to date",
        "skipped (foreign file, missing onto marker)",
    ),
}
INSTALL_CHAT_RESULT = {
    "schema": ("const", "ontopunk.install_chat/1"),
    "home": STR,
    "entries": [INSTALL_CHAT_ENTRY],
    "counts": {"wrote": INT, "up_to_date": INT, "skipped": INT},
    "message": NULLABLE_STR,
}

REPO_ENTRY = {
    "path": STR,
    "name": STR,
    "state": ENUM("ready", "missing", "uninitialized"),
}
REPOS_COUNTS = {"total": INT, "ready": INT, "missing": INT, "uninitialized": INT}
REPOS_RESULT = {
    "schema": ("const", "ontopunk.repos/1"),
    "counts": REPOS_COUNTS,
    "repos": [REPO_ENTRY],
    "warning": NULLABLE_STR,
}
REPOS_CHANGE_RESULT = {
    "schema": ("const", "ontopunk.repos_change/1"),
    "action": ENUM("added", "removed"),
    "path": STR,
    "changed": BOOL,
}
KNOWLEDGE_NODE = {
    "id": STR,
    "kind": ENUM(
        "concept", "claim", "argument", "issue", "decision", "structure-note"
    ),
    "title": STR,
    "domain": STR,
    "local": STR,
    "state": ENUM("proposed", "justified", "contested", "refuted", "superseded"),
    "affected": BOOL,
    "proof": NULLABLE_STR,
    "evidence": NULLABLE_STR,
}
KNOWLEDGE_EDGE = {
    "id": STR,
    "source": STR,
    "target": STR,
    "relation": ENUM(
        "about",
        "supports",
        "objects_to",
        "answers",
        "contradicts",
        "derived_from",
        "quotes",
        "broader",
        "part_of",
        "supersedes",
    ),
    "note": NULLABLE_STR,
}
KNOWLEDGE_KEY = {
    "role": ENUM("recorder", "sealer", "vocab", "witness", "human"),
    "label": STR,
    "fingerprint": STR,
    "public_key": STR,
}

SCHEMAS = {
    "ontopunk.review/1": {
        "schema": ("const", "ontopunk.review/1"),
        "counts": COUNTS,
        "domains": [DOMAIN_SUMMARY],
        "by_state": {
            "fresh": [PAGE_SUMMARY],
            "needs_review": [PAGE_SUMMARY],
            "stale": [PAGE_SUMMARY],
            "draft": [PAGE_SUMMARY],
        },
        "pending_candidates": PENDING,
        "lint": [LINT_FINDING],
    },
    "ontopunk.domains/1": {
        "schema": ("const", "ontopunk.domains/1"),
        "counts": COUNTS,
        "domains": [DOMAIN_SUMMARY],
        "lint": [LINT_FINDING],
    },
    "ontopunk.domain/1": {
        "schema": ("const", "ontopunk.domain/1"),
        "domain": DOMAIN_SUMMARY,
        "pages": [PAGE_SUMMARY],
        "lint": [LINT_FINDING],
    },
    "ontopunk.check/2": {
        "schema": ("const", "ontopunk.check/2"),
        "ok": BOOL,
        "lint": [LINT_FINDING],
        "info": [INFO],
    },
    "ontopunk.inbox/1": {
        "schema": ("const", "ontopunk.inbox/1"),
        "counts": INBOX_COUNTS,
        "sections": {
            "proposals": [PROPOSAL_CARD],
            "needs_review": [PAGE_CARD],
            "new_pages": [PAGE_CARD],
        },
        "lint": [LINT_FINDING],
    },
    "ontopunk.init/1": INIT_RESULT_WITH_SCHEMA,
    "ontopunk.revise/1": {
        "schema": ("const", "ontopunk.revise/1"),
        "action": ("const", "revised"),
        "target": STR,
        "page": STR,
        "path": STR,
        "status": ENUM("certified", "draft"),
        "state": ENUM("fresh", "draft"),
        "candidate_id": NULLABLE_STR,
        "certified_commit": NULLABLE_STR,
    },
    "ontopunk.note/1": {
        "schema": ("const", "ontopunk.note/1"),
        "id": STR,
        "kind": ("const", "note"),
        "text": STR,
        "domain": NULLABLE_STR,
        "page": NULLABLE_STR,
        "anchors": [STR],
        "sources": [STR],
        "created_commit": NULLABLE_STR,
        "created": BOOL,
    },
    "ontopunk.certify/1": {
        "schema": ("const", "ontopunk.certify/1"),
        "action": ENUM("created", "certified", "demoted"),
        "page": STR,
        "path": STR,
        "status": ENUM("certified", "draft"),
        "state": ENUM("fresh", "draft"),
        "candidate_id": NULLABLE_STR,
        "certified_commit": NULLABLE_STR,
    },
    "ontopunk.discard/1": {
        "schema": ("const", "ontopunk.discard/1"),
        "id": STR,
        "kind": ENUM("note", "snippet"),
        "newly_dismissed": BOOL,
    },
    "ontopunk.page/1": {
        "schema": ("const", "ontopunk.page/1"),
        "id": STR,
        "domain": STR,
        "slug": STR,
        "path": STR,
        "state": ENUM(*STATE_VALUES),
        "reasons": [STR],
        "header": PAGE_HEADER,
        "sections": [SECTION],
        "anchors": [PAGE_ANCHOR],
        "lint": [LINT_FINDING],
    },
    "ontopunk.candidates/1": {
        "schema": ("const", "ontopunk.candidates/1"),
        "status_filter": ENUM("pending", "promoted", "dismissed", None),
        "counts": {"pending": INT, "promoted": INT, "dismissed": INT, "total": INT},
        "candidates": [CANDIDATE_ITEM],
    },
    "ontopunk.graph/1": {
        "schema": ("const", "ontopunk.graph/1"),
        "domain_filter": NULLABLE_STR,
        "nodes": [DOMAIN_NODE, PAGE_NODE, ANCHOR_NODE],
        "edges": [GRAPH_EDGE],
    },
    "ontopunk.brief/1": {
        "schema": ("const", "ontopunk.brief/1"),
        "task": NULLABLE_STR,
        "domain": NULLABLE_STR,
        "max_chars": INT,
        "counts": BRIEF_COUNTS,
        "markdown": STR,
        "items": [BRIEF_ITEM],
        "omitted": [OMITTED],
        "warnings": [STR],
        "lint_errors": INT,
    },
    "ontopunk.search/1": {
        "schema": ("const", "ontopunk.search/1"),
        "query": STR,
        "tokens": [STR],
        "domain": NULLABLE_STR,
        "status": NULLABLE_STR,
        "kind": NULLABLE_STR,
        "limit": INT,
        "counts": SEARCH_COUNTS,
        "results": [SEARCH_RESULT],
        "warnings": [STR],
    },
    "ontopunk.feedback/1": {
        "schema": ("const", "ontopunk.feedback/1"),
        "target": STR,
        "target_kind": ENUM("page", "candidate"),
        "kind": ENUM("helpful", "unhelpful"),
        "written": BOOL,
        "warning": NULLABLE_STR,
        "counters": COUNTERS,
    },
    "ontopunk.usage/1": {
        "schema": ("const", "ontopunk.usage/1"),
        "ids": [STR],
        "written": BOOL,
        "warning": NULLABLE_STR,
        "counts": ("map", COUNTERS),
    },
    "ontopunk.learn/1": {
        "schema": ("const", "ontopunk.learn/1"),
        "history": INT,
        "include": [STR],
        "exclude": [STR],
        "path": ("const", ".onto/learned/snippets.jsonl"),
        "counts": LEARN_COUNTS,
        "snippets": [LEARN_SNIPPET],
    },
    "ontopunk.install_chat/1": INSTALL_CHAT_RESULT,
    "ontopunk.repos/1": REPOS_RESULT,
    "ontopunk.repos_change/1": REPOS_CHANGE_RESULT,
    "ontopunk.knowledge_state/1": {
        "schema": ("const", "ontopunk.knowledge_state/1"),
        "states": ("map", ENUM("proposed", "justified", "contested", "refuted", "superseded")),
        "affected": [STR],
        "proofs": ("map", STR),
        "impact": ("map", {"red": [STR], "yellow": [STR]}),
    },
    "ontopunk.knowledge_event/1": {
        "schema": ("const", "ontopunk.knowledge_event/1"),
        "type": ENUM("doubt", "resolution"),
        "event": STR,
        "created": BOOL,
        "target": STR,
    },
    "ontopunk.knowledge_inbox/1": {
        "schema": ("const", "ontopunk.knowledge_inbox/1"),
        "counts": {
            "contested": INT,
            "refuted": INT,
            "affected": INT,
            "proposed": INT,
            "total": INT,
        },
        "sections": {
            "contested": [STR],
            "refuted": [STR],
            "affected": [STR],
            "proposed": [STR],
        },
    },
    "ontopunk.knowledge_graph/1": {
        "schema": ("const", "ontopunk.knowledge_graph/1"),
        "nodes": [KNOWLEDGE_NODE],
        "edges": [KNOWLEDGE_EDGE],
        "impact": ("map", {"red": [STR], "yellow": [STR]}),
    },
    "ontopunk.knowledge_keys/1": {
        "schema": ("const", "ontopunk.knowledge_keys/1"),
        "keys": [KNOWLEDGE_KEY],
    },
    "ontopunk.error/1": {
        "schema": ("const", "ontopunk.error/1"),
        "category": ENUM("violation", "cannot-judge"),
        "message": STR,
        "exit_code": INT,
    },
}

INIT_RESULT = {
    "created": [STR],
    "existing": [STR],
    "gitignore": ENUM("created", "updated", "unchanged"),
    "domain": NULLABLE_STR,
}


class SchemaError(ValueError):
    pass


def json_type(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, str):
        return "str"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def check_schema(value, template, path="payload"):
    if isinstance(template, dict):
        if not isinstance(value, dict):
            raise SchemaError("%s: expected object, got %s" % (path, json_type(value)))
        for key, sub in template.items():
            if key not in value:
                raise SchemaError("%s.%s: missing field" % (path, key))
            check_schema(value[key], sub, "%s.%s" % (path, key))
        return
    if isinstance(template, list):
        if not isinstance(value, list):
            raise SchemaError("%s: expected array, got %s" % (path, json_type(value)))
        for index, item in enumerate(value):
            errors = []
            for alternative in template:
                try:
                    check_schema(item, alternative, "%s[%d]" % (path, index))
                    break
                except SchemaError as exc:
                    errors.append(exc)
            else:
                raise SchemaError(
                    "%s[%d]: matched no allowed shape (%s)"
                    % (path, index, "; ".join(str(error) for error in errors))
                )
        return
    if isinstance(template, tuple):
        kind = template[0]
        if kind == "map":
            if not isinstance(value, dict):
                raise SchemaError(
                    "%s: expected object, got %s" % (path, json_type(value))
                )
            for key, item in value.items():
                if not isinstance(key, str) or not key:
                    raise SchemaError("%s: map keys must be non-empty strings" % path)
                check_schema(item, template[1], "%s.%s" % (path, key))
            return
        if kind == "const":
            if value != template[1] or json_type(value) != json_type(template[1]):
                raise SchemaError(
                    "%s: expected constant %r, got %r"
                    % (path, template[1], value)
                )
            return
        if kind == "enum":
            if not any(value == allowed and json_type(value) == json_type(allowed) for allowed in template[1]):
                raise SchemaError(
                    "%s: value %r is not one of %r" % (path, value, template[1])
                )
            return
        got = json_type(value)
        if got not in template:
            raise SchemaError(
                "%s: expected %s, got %s" % (path, " or ".join(template), got)
            )
        return
    raise AssertionError("bad template at %s" % path)


def validate(payload, testcase):
    schema = payload.get("schema")
    if not isinstance(schema, str) or schema not in SCHEMAS:
        raise SchemaError("payload.schema: unknown schema %r" % (schema,))
    check_schema(payload, SCHEMAS[schema])


def round_trip(payload):
    return json.loads(json.dumps(payload))


class ContractRegistryTests(unittest.TestCase):
    def test_schema_registry_matches_jsonfmt_and_major_version(self):
        expected = {
            jsonfmt.SCHEMA_REVIEW,
            jsonfmt.SCHEMA_DOMAINS,
            jsonfmt.SCHEMA_DOMAIN,
            jsonfmt.SCHEMA_CHECK,
            jsonfmt.SCHEMA_INBOX,
            jsonfmt.SCHEMA_INIT,
            jsonfmt.SCHEMA_REVISE,
            jsonfmt.SCHEMA_PAGE,
            jsonfmt.SCHEMA_CANDIDATES,
            jsonfmt.SCHEMA_GRAPH,
            jsonfmt.SCHEMA_BRIEF,
            jsonfmt.SCHEMA_SEARCH,
            jsonfmt.SCHEMA_FEEDBACK,
            jsonfmt.SCHEMA_USAGE,
            jsonfmt.SCHEMA_LEARN,
            jsonfmt.SCHEMA_INSTALL_CHAT,
            jsonfmt.SCHEMA_REPOS,
            jsonfmt.SCHEMA_REPOS_CHANGE,
            jsonfmt.SCHEMA_KNOWLEDGE_STATE,
            jsonfmt.SCHEMA_KNOWLEDGE_EVENT,
            jsonfmt.SCHEMA_KNOWLEDGE_INBOX,
            jsonfmt.SCHEMA_KNOWLEDGE_GRAPH,
            jsonfmt.SCHEMA_KNOWLEDGE_KEYS,
            jsonfmt.SCHEMA_NOTE,
            jsonfmt.SCHEMA_CERTIFY,
            jsonfmt.SCHEMA_DISCARD,
            jsonfmt.SCHEMA_ERROR,
        }
        self.assertEqual(set(SCHEMAS), expected)
        for schema in expected:
            self.assertRegex(schema, r"^ontopunk\.[a-z_]+/[12]$")
        self.assertEqual(
            expected,
            {
                "ontopunk.review/1",
                "ontopunk.domains/1",
                "ontopunk.domain/1",
                "ontopunk.check/2",
                "ontopunk.inbox/1",
                "ontopunk.init/1",
                "ontopunk.revise/1",
                "ontopunk.page/1",
                "ontopunk.candidates/1",
                "ontopunk.graph/1",
                "ontopunk.brief/1",
                "ontopunk.search/1",
                "ontopunk.feedback/1",
                "ontopunk.usage/1",
                "ontopunk.learn/1",
                "ontopunk.install_chat/1",
                "ontopunk.repos/1",
                "ontopunk.repos_change/1",
                "ontopunk.knowledge_state/1",
                "ontopunk.knowledge_event/1",
                "ontopunk.knowledge_inbox/1",
                "ontopunk.knowledge_graph/1",
                "ontopunk.knowledge_keys/1",
                "ontopunk.note/1",
                "ontopunk.certify/1",
                "ontopunk.discard/1",
                "ontopunk.error/1",
            },
        )

    def test_builders_produce_schema_names(self):
        counts = model.empty_counts()
        self.assertEqual(
            jsonfmt.review(counts, [], {}, {}, [])["schema"], "ontopunk.review/1"
        )
        self.assertEqual(
            jsonfmt.domains(counts, [], [])["schema"], "ontopunk.domains/1"
        )
        self.assertEqual(
            jsonfmt.domain({}, [], [])["schema"], "ontopunk.domain/1"
        )
        self.assertEqual(
            jsonfmt.check(True, [], [])["schema"],
            "ontopunk.check/2",
        )
        self.assertEqual(
            jsonfmt.inbox(
                {"proposals": 0, "needs_review": 0, "new_pages": 0, "total": 0},
                {"proposals": [], "needs_review": [], "new_pages": []},
                [],
            )["schema"],
            "ontopunk.inbox/1",
        )
        self.assertEqual(
            jsonfmt.init([], [], "created", None)["schema"],
            "ontopunk.init/1",
        )
        self.assertEqual(
            jsonfmt.revise(
                "revised", "d/p", "d/p", "memory/d/p.md", "certified", "fresh", None, None
            )["schema"],
            "ontopunk.revise/1",
        )
        self.assertEqual(
            jsonfmt.note(
                "0123456789ab", "text", None, None, [], [], None, True
            )["schema"],
            "ontopunk.note/1",
        )
        self.assertEqual(
            jsonfmt.certify(
                "created", "d/p", "memory/d/p.md", "draft", "draft", "id", None
            )["schema"],
            "ontopunk.certify/1",
        )
        self.assertEqual(
            jsonfmt.discard("id", "note", True)["schema"], "ontopunk.discard/1"
        )
        self.assertEqual(
            jsonfmt.page("d/p", "d", "p", "memory/d/p.md", "fresh", [], {}, [], [], [])[
                "schema"
            ],
            "ontopunk.page/1",
        )
        self.assertEqual(
            jsonfmt.candidates(None, {}, [])["schema"], "ontopunk.candidates/1"
        )
        self.assertEqual(
            jsonfmt.graph(None, [], [])["schema"], "ontopunk.graph/1"
        )
        self.assertEqual(
            jsonfmt.brief(None, None, 6000, {}, "", [], [], [], 0)["schema"],
            "ontopunk.brief/1",
        )
        self.assertEqual(
            jsonfmt.search("q", [], None, None, None, 20, {}, [], [])["schema"],
            "ontopunk.search/1",
        )
        self.assertEqual(
            jsonfmt.feedback("d/p", "page", "helpful", True, None, {})["schema"],
            "ontopunk.feedback/1",
        )
        self.assertEqual(
            jsonfmt.usage([], False, None, {})["schema"], "ontopunk.usage/1"
        )
        self.assertEqual(
            jsonfmt.learn(200, [], [], ".onto/learned/snippets.jsonl", {}, [])[
                "schema"
            ],
            "ontopunk.learn/1",
        )
        self.assertEqual(
            jsonfmt.install_chat(
                "home", [], {"wrote": 0, "up_to_date": 0, "skipped": 0}, None
            )["schema"],
            "ontopunk.install_chat/1",
        )
        self.assertEqual(
            jsonfmt.repos(
                {"total": 0, "ready": 0, "missing": 0, "uninitialized": 0}, [], None
            )["schema"],
            "ontopunk.repos/1",
        )
        self.assertEqual(
            jsonfmt.repos_change("added", "path", True)["schema"],
            "ontopunk.repos_change/1",
        )
        self.assertEqual(
            jsonfmt.knowledge_graph([], [], {})["schema"],
            "ontopunk.knowledge_graph/1",
        )
        self.assertEqual(
            jsonfmt.knowledge_keys([])["schema"],
            "ontopunk.knowledge_keys/1",
        )
        self.assertEqual(
            jsonfmt.error("violation", "x", 1)["schema"], "ontopunk.error/1"
        )


class PayloadSchemaTests(unittest.TestCase):
    def test_rich_repo_payloads_match_schema(self):
        root = support.make_rich_repo(self)
        payloads = [
            service.review(root),
            service.domain_list(root),
            service.domain_detail(root, "billing"),
            service.domain_detail(root, "empty"),
            service.check(root),
            service.inbox(root),
        ]
        for payload in payloads:
            with self.subTest(schema=payload.get("schema")):
                validate(payload, self)
        check_payload = service.check(root)
        self.assertEqual(check_payload["schema"], "ontopunk.check/2")
        self.assertFalse(check_payload["ok"])
        self.assertTrue(check_payload["info"])

    def test_examples_mini_payloads_match_schema(self):
        mini = str(support.ROOT / "examples" / "mini")
        for payload in (
            service.review(mini),
            service.domain_list(mini),
            service.domain_detail(mini, "billing"),
            service.check(mini),
            service.inbox(mini),
        ):
            with self.subTest(schema=payload.get("schema")):
                validate(payload, self)
        self.assertTrue(service.check(mini)["ok"])

    def test_check_inbox_revise_exact_envelope_keys(self):
        self.assertEqual(
            set(SCHEMAS["ontopunk.check/2"]),
            {"schema", "ok", "lint", "info"},
        )
        self.assertEqual(
            set(SCHEMAS["ontopunk.inbox/1"]),
            {"schema", "counts", "sections", "lint"},
        )
        self.assertEqual(
            set(SCHEMAS["ontopunk.revise/1"]),
            {
                "schema",
                "action",
                "target",
                "page",
                "path",
                "status",
                "state",
                "candidate_id",
                "certified_commit",
            },
        )
        root = support.make_rich_repo(self)
        check_payload = service.check(root)
        self.assertEqual(set(check_payload), {"schema", "ok", "lint", "info"})
        for removed in ("snapshot", "committed", "violations", "warnings"):
            self.assertNotIn(removed, check_payload)
        inbox = service.inbox(root)
        self.assertEqual(set(inbox), {"schema", "counts", "sections", "lint"})
        self.assertEqual(
            set(inbox["counts"]),
            {"proposals", "needs_review", "new_pages", "total"},
        )
        self.assertEqual(
            set(inbox["sections"]), {"proposals", "needs_review", "new_pages"}
        )
        revise_root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/a.py": "def f():\n    return 1\n",
                "memory/draft/p.md": support.draft_page(
                    title="Draft", owner="team", anchor_texts=["src/a.py#f"]
                ),
            },
        )
        revised = service.revise(revise_root, "draft/p", title="Revised")
        self.assertEqual(
            set(revised),
            {
                "schema",
                "action",
                "target",
                "page",
                "path",
                "status",
                "state",
                "candidate_id",
                "certified_commit",
            },
        )

    def test_install_chat_payload_matches_schema(self):
        home = support.make_temp_dir(self)
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            code = cli_main.main(["install-chat", "--home", home, "--json"])
        self.assertEqual(code, 0)
        payload = json.loads(stdout.getvalue())
        validate(payload, self)
        self.assertEqual(set(payload), {"schema", "home", "entries", "counts", "message"})

    def test_repos_payloads_match_schema(self):
        config = support.make_temp_dir(self)
        env = {"ONTOPUNK_CONFIG_DIR": config}
        service_root = support.make_temp_repo(
            self, {"memory/README.md": "readme\n"}
        )
        empty = service.list_repos(env)
        self.assertEqual(
            empty,
            {
                "schema": "ontopunk.repos/1",
                "counts": {"total": 0, "ready": 0, "missing": 0, "uninitialized": 0},
                "repos": [],
                "warning": None,
            },
        )
        validate(empty, self)
        uninitialized = support.make_temp_repo(
            self, {"memory/README.md": "readme\n"}
        )
        missing = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
        added_ready = service.register_repo(service_root, env=env)
        added_uninitialized = service.register_repo(uninitialized, env=env)
        added_missing = service.register_repo(missing, env=env)
        for payload in (added_ready, added_uninitialized, added_missing):
            validate(payload, self)
            self.assertEqual(
                set(payload), {"schema", "action", "path", "changed"}
            )
            self.assertTrue(payload["changed"])
        shutil.rmtree(missing)
        shutil.rmtree(os.path.join(uninitialized, "memory"))
        listed = service.list_repos(env)
        validate(listed, self)
        self.assertEqual(
            set(listed), {"schema", "counts", "repos", "warning"}
        )
        self.assertEqual(
            listed["counts"],
            {"total": 3, "ready": 1, "uninitialized": 1, "missing": 1},
        )
        by_path = {
            added_ready["path"]: "ready",
            added_uninitialized["path"]: "uninitialized",
            added_missing["path"]: "missing",
        }
        self.assertEqual(
            {entry["path"]: entry["state"] for entry in listed["repos"]}, by_path
        )
        self.assertEqual(
            [entry["path"] for entry in listed["repos"]],
            sorted(by_path, key=os.path.normcase),
        )
        for entry in listed["repos"]:
            self.assertEqual(set(entry), {"path", "name", "state"})
        self.assertFalse(service.register_repo(service_root, env=env)["changed"])
        removed = service.remove_repo(service_root, env=env)
        validate(removed, self)
        self.assertEqual(
            set(removed), {"schema", "action", "path", "changed"}
        )
        self.assertEqual(removed["action"], "removed")
        self.assertTrue(removed["changed"])
        again = service.remove_repo(service_root, env=env)
        self.assertFalse(again["changed"])
        registry = os.path.join(config, "repos.json")
        with open(registry, "rb") as handle:
            self.assertNotIn(b"\r", handle.read())

    def test_error_envelopes_match_schema(self):
        for category, message, exit_code in (
            ("violation", "boom", 1),
            ("cannot-judge", "nope", 2),
        ):
            payload = jsonfmt.error(category, message, exit_code)
            self.assertEqual(
                payload,
                {
                    "schema": "ontopunk.error/1",
                    "category": category,
                    "message": message,
                    "exit_code": exit_code,
                },
            )
            validate(payload, self)
        for bad in (
            ("violation", "x", 2),
            ("cannot-judge", "x", 1),
            ("other", "x", 1),
            ("cannot-judge", "x", 0),
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    jsonfmt.error(*bad)

    def test_init_result_matches_template(self):
        root = support.make_temp_dir(self)
        first = service.init(root, domain="billing")
        second = service.init(root)
        for result in (first, second):
            check_schema(result, INIT_RESULT_WITH_SCHEMA, "result")
        self.assertEqual(first["schema"], "ontopunk.init/1")
        self.assertEqual(first["created"][-1], "memory/billing/")
        self.assertIsNone(second["domain"])

    def test_states_are_locked_to_four_values(self):
        root = support.make_rich_repo(self)
        review = service.review(root)
        for key, items in review["by_state"].items():
            for page in items:
                self.assertIn(page["state"], ("fresh", "needs-review", "stale", "draft"))
                self.assertIn(key, ("fresh", "needs_review", "stale", "draft"))

    def test_m2_payloads_match_schema(self):
        root = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
        support.write_file(root, "src/a.py", "def f():\n    return 1\n")
        note = service.note(
            root,
            "  first   note  ",
            domain="docs",
            page="docs/refunds",
            anchors=("src/a.py#f",),
            sources=("src/a.py",),
        )
        validate(note, self)
        again = service.note(
            root,
            "first note",
            domain="docs",
            page="docs/refunds",
            anchors=("src/a.py#f",),
            sources=("src/a.py",),
        )
        validate(again, self)
        self.assertEqual(again["id"], note["id"])
        self.assertFalse(again["created"])
        created = service.certify_candidate(
            root, note["id"], "team", page="created-page"
        )
        validate(created, self)
        draft_note = service.note(
            root, "draft note", domain="docs", anchors=("src/a.py#f",)
        )
        draft = service.certify_candidate(
            root, draft_note["id"], "team", page="draft-page", draft=True
        )
        validate(draft, self)
        self.assertEqual(draft["status"], "draft")
        page_cert = service.certify_page(root, "docs/created-page", owner="other-team")
        validate(page_cert, self)
        revised = service.revise(root, "docs/created-page", title="Revised title")
        validate(revised, self)
        self.assertEqual(revised["action"], "revised")
        self.assertEqual(revised["status"], "certified")
        demoted = service.demote_page(root, "docs/draft-page")
        validate(demoted, self)
        second = service.note(root, "second note", domain="docs", anchors=("src/a.py#f",))
        validate(second, self)
        discarded = service.discard(root, second["id"])
        validate(discarded, self)
        inbox = service.inbox(root)
        validate(inbox, self)
        counts = inbox["counts"]
        self.assertEqual(
            counts["total"],
            counts["proposals"] + counts["needs_review"] + counts["new_pages"],
        )

    def test_m3_payloads_match_schema(self):
        root = support.make_m3_repo(self)
        payloads = [
            service.brief(root),
            service.brief(root, task="refund retry"),
            service.brief(root, domain="billing", max_chars=900),
            service.search(root, "refund retry"),
            service.search(
                root,
                "refunds",
                domain="billing",
                status="pending",
                kind="candidate",
                limit=1,
            ),
            service.search(root, "zzzz"),
            service.page_detail(root, "billing/refunds"),
            service.page_detail(root, "ops/runbook"),
            service.list_candidates(root),
            service.list_candidates(root, "pending"),
            service.graph(root),
            service.graph(root, "ops"),
            service.graph(root, "nope"),
            service.feedback(root, "billing/refunds", "helpful"),
            service.record_brief(root, ["billing/refunds", "111111111111"]),
            service.record_brief(root, []),
            service.inbox(root),
            service.revise(root, "billing/refunds", owner="billing-team"),
        ]
        for payload in payloads:
            with self.subTest(schema=payload.get("schema"), payload=payload):
                validate(payload, self)

    def test_examples_mini_m3_payloads_match_schema(self):
        mini = str(support.ROOT / "examples" / "mini")
        for payload in (
            service.brief(mini),
            service.search(mini, "refund"),
            service.page_detail(mini, "billing/refunds"),
            service.list_candidates(mini),
            service.graph(mini),
        ):
            with self.subTest(schema=payload.get("schema")):
                validate(payload, self)

    def test_m4_learn_payloads_match_schema(self):
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "docs/guide.md": "- Retry: delays double per attempt.\n",
                "src/a.py": "# Trap: never post twice\n",
            },
            message="Retry: initial commit",
        )
        payload = service.learn(root)
        validate(payload, self)
        self.assertEqual(payload["counts"]["doc"], 1)
        self.assertEqual(payload["counts"]["comment"], 1)
        self.assertEqual(payload["counts"]["commit"], 1)
        self.assertEqual(payload["counts"]["total"], 3)
        empty_root = support.make_temp_repo(
            self, {"memory/README.md": "readme\n"}
        )
        empty = service.learn(empty_root)
        validate(empty, self)
        self.assertEqual(empty["snippets"], [])
        self.assertEqual(empty["counts"]["total"], 0)


class CliParityTests(unittest.TestCase):
    def assert_cli_equals(self, args, cwd, expected, code):
        result = support.run_cli(args, cwd)
        self.assertEqual(result.code, code, msg=result.err)
        self.assertNotIn("\r", result.out)
        self.assertTrue(result.out.endswith("\n"))
        parsed = json.loads(result.out)
        self.assertEqual(parsed, expected)
        validate(parsed, self)
        if code == 0:
            self.assertEqual(result.err, "")
        else:
            self.assertTrue(result.err.strip())
        return parsed

    def test_cli_json_equals_service_payload_on_rich_repo(self):
        root = support.make_rich_repo(self)
        cases = [
            (["review", "--json"], service.review(root), 0),
            (["domain", "--json"], service.domain_list(root), 0),
            (["domain", "list", "--json"], service.domain_list(root), 0),
            (["domain", "--json", "list"], service.domain_list(root), 0),
            (["domain", "--json", "show", "billing"], service.domain_detail(root, "billing"), 0),
            (["domain", "show", "billing", "--json"], service.domain_detail(root, "billing"), 0),
            (["check", "--json"], service.check(root), 1),
        ]
        for args, expected, code in cases:
            with self.subTest(args=args):
                self.assert_cli_equals(args, root, expected, code)

    def test_cli_json_equals_service_payload_on_examples_mini(self):
        mini = str(support.ROOT / "examples" / "mini")
        cases = [
            (["review", "--json"], service.review(mini)),
            (["domain", "--json"], service.domain_list(mini)),
            (["domain", "list", "--json"], service.domain_list(mini)),
            (["domain", "show", "billing", "--json"], service.domain_detail(mini, "billing")),
            (["check", "--json"], service.check(mini)),
        ]
        for args, expected in cases:
            with self.subTest(args=args):
                self.assert_cli_equals(args, mini, expected, 0)

    def test_cli_json_equals_service_payload_for_write_commands(self):
        parent = support.make_temp_dir(self)
        service_root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/a.py": "def f():\n    return 1\n",
            },
        )
        cli_root = os.path.join(parent, "cli-repo")
        shutil.copytree(service_root, cli_root)
        note = service.note(
            service_root,
            "CLI parity note",
            domain="docs",
            page="docs/target",
            anchors=("src/a.py#f",),
            sources=("src/a.py",),
        )
        result = support.run_cli(
            [
                "note",
                "CLI parity note",
                "--domain",
                "docs",
                "--page",
                "docs/target",
                "--anchor",
                "src/a.py#f",
                "--source",
                "src/a.py",
                "--json",
            ],
            cli_root,
        )
        self.assertEqual(result.code, 0, msg=result.err)
        self.assertEqual(result.err, "")
        self.assertEqual(json.loads(result.out), note)
        validate(note, self)
        certified = service.certify_candidate(service_root, note["id"], "team")
        result = support.run_cli(
            ["certify", note["id"], "--owner", "team", "--json"], cli_root
        )
        self.assertEqual(result.code, 0, msg=result.err)
        self.assertEqual(result.err, "")
        self.assertEqual(json.loads(result.out), certified)
        validate(certified, self)
        note2 = service.note(service_root, "discard me", domain="docs", anchors=("src/a.py#f",))
        result = support.run_cli(
            [
                "note",
                "discard me",
                "--domain",
                "docs",
                "--anchor",
                "src/a.py#f",
                "--json",
            ],
            cli_root,
        )
        self.assertEqual(result.code, 0, msg=result.err)
        self.assertEqual(json.loads(result.out), note2)
        discarded = service.discard(service_root, note2["id"])
        result = support.run_cli(["discard", note2["id"], "--json"], cli_root)
        self.assertEqual(result.code, 0, msg=result.err)
        self.assertEqual(result.err, "")
        self.assertEqual(json.loads(result.out), discarded)
        validate(discarded, self)
        self.assertEqual(
            support.snapshot_tree(cli_root), support.snapshot_tree(service_root)
        )

    def test_cli_json_equals_service_payload_for_page_certify_and_demote(self):
        parent = support.make_temp_dir(self)
        service_root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/a.py": "def f():\n    return 1\n",
                "memory/d/p.md": support.page_from_pairs(
                    [
                        ("title", "My page"),
                        ("owner", "team"),
                        ("status", "draft"),
                        ("anchors", "src/a.py#f"),
                    ],
                    support.VALID_BODY,
                ),
            },
        )
        cli_root = os.path.join(parent, "cli-page-repo")
        shutil.copytree(service_root, cli_root)
        certified = service.certify_page(service_root, "d/p", owner="ops")
        result = support.run_cli(
            ["certify", "d/p", "--owner", "ops", "--json"], cli_root
        )
        self.assertEqual(result.code, 0, msg=result.err)
        self.assertEqual(result.err, "")
        self.assertEqual(json.loads(result.out), certified)
        validate(certified, self)
        self.assertEqual(
            support.snapshot_tree(cli_root), support.snapshot_tree(service_root)
        )
        demoted = service.demote_page(service_root, "memory/d/p.md")
        result = support.run_cli(
            ["certify", "memory/d/p.md", "--draft", "--json"], cli_root
        )
        self.assertEqual(result.code, 0, msg=result.err)
        self.assertEqual(result.err, "")
        self.assertEqual(json.loads(result.out), demoted)
        validate(demoted, self)
        self.assertEqual(
            support.snapshot_tree(cli_root), support.snapshot_tree(service_root)
        )

    def test_cli_real_exit_1_and_exit_2_error_envelopes(self):
        root = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
        note = service.note(
            root, "needs missing anchor", domain="d", anchors=("src/missing.py",)
        )
        result = support.run_cli(
            ["certify", note["id"], "--owner", "team", "--json"], root
        )
        self.assertEqual(result.code, 1)
        expected = {
            "schema": "ontopunk.error/1",
            "category": "violation",
            "message": "validation failed: anchor-missing src/missing.py",
            "exit_code": 1,
        }
        self.assertEqual(json.loads(result.out), expected)
        validate(expected, self)
        self.assertEqual(
            result.err, "onto: validation failed: anchor-missing src/missing.py\n"
        )
        self.assertFalse(
            os.path.exists(os.path.join(root, "memory", "d", note["id"] + ".md"))
        )
        self.assertFalse(
            os.path.exists(os.path.join(root, ".onto", "decisions.json"))
        )
        missing_owner = support.run_cli(["certify", note["id"], "--json"], root)
        self.assertEqual(missing_owner.code, 2)
        self.assertEqual(
            json.loads(missing_owner.out),
            {
                "schema": "ontopunk.error/1",
                "category": "cannot-judge",
                "message": "owner is required (use --owner)",
                "exit_code": 2,
            },
        )
        self.assertEqual(
            missing_owner.err, "onto: owner is required (use --owner)\n"
        )
        unknown = support.run_cli(["discard", "ffffffffffff", "--json"], root)
        self.assertEqual(unknown.code, 2)
        self.assertEqual(
            json.loads(unknown.out),
            {
                "schema": "ontopunk.error/1",
                "category": "cannot-judge",
                "message": "unknown candidate: ffffffffffff",
                "exit_code": 2,
            },
        )

    def test_cli_json_equals_service_payload_for_m3_read_commands(self):
        root = support.make_m3_repo(self)
        cases = [
            (["brief", "--no-usage", "--json"], service.brief(root)),
            (
                [
                    "brief",
                    "--task",
                    "refund retry",
                    "--max-chars",
                    "900",
                    "--no-usage",
                    "--json",
                ],
                service.brief(root, task="refund retry", max_chars=900),
            ),
            (["brief", "--domain", "billing", "--no-usage", "--json"], service.brief(root, domain="billing")),
            (["search", "refund retry", "--json"], service.search(root, "refund retry")),
            (
                [
                    "search",
                    "refunds",
                    "--domain",
                    "billing",
                    "--status",
                    "pending",
                    "--kind",
                    "candidate",
                    "--limit",
                    "1",
                    "--json",
                ],
                service.search(
                    root,
                    "refunds",
                    domain="billing",
                    status="pending",
                    kind="candidate",
                    limit=1,
                ),
            ),
            (["page", "billing/refunds", "--json"], service.page_detail(root, "billing/refunds")),
            (["candidates", "--json"], service.list_candidates(root)),
            (["candidates", "--status", "promoted", "--json"], service.list_candidates(root, "promoted")),
            (["graph", "--json"], service.graph(root)),
            (["graph", "--domain", "ops", "--json"], service.graph(root, "ops")),
        ]
        for args, expected in cases:
            with self.subTest(args=args):
                self.assert_cli_equals(args, root, expected, 0)

    def test_cli_json_equals_service_payload_for_m3_write_commands(self):
        parent = support.make_temp_dir(self)
        service_root = support.make_m3_repo(self)
        cli_root = os.path.join(parent, "cli-m3-repo")
        shutil.copytree(service_root, cli_root)
        expected = service.feedback(service_root, "111111111111", "helpful")
        validate(expected, self)
        result = support.run_cli(
            ["feedback", "111111111111", "helpful", "--json"], cli_root
        )
        self.assertEqual(result.code, 0, msg=result.err)
        self.assertEqual(result.err, "")
        self.assertEqual(json.loads(result.out), expected)
        validate(json.loads(result.out), self)
        self.assertEqual(
            support.snapshot_tree(cli_root), support.snapshot_tree(service_root)
        )
        expected_brief = service.brief(service_root, task="refund retry")
        validate(expected_brief, self)
        result = support.run_cli(
            ["brief", "--task", "refund retry", "--json"], cli_root
        )
        self.assertEqual(result.code, 0, msg=result.err)
        self.assertEqual(result.err, "")
        self.assertEqual(json.loads(result.out), expected_brief)
        service.record_brief(
            service_root, [item["id"] for item in expected_brief["items"]]
        )
        self.assertEqual(
            support.snapshot_tree(cli_root), support.snapshot_tree(service_root)
        )
        second_feedback = service.feedback(service_root, "billing/refunds", "unhelpful")
        result = support.run_cli(
            ["feedback", "billing/refunds", "unhelpful", "--json"], cli_root
        )
        self.assertEqual(result.code, 0, msg=result.err)
        self.assertEqual(result.err, "")
        self.assertEqual(json.loads(result.out), second_feedback)
        validate(second_feedback, self)
        self.assertEqual(
            support.snapshot_tree(cli_root), support.snapshot_tree(service_root)
        )

    def test_cli_json_equals_service_payload_for_learn(self):
        parent = support.make_temp_dir(self)
        service_root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "docs/guide.md": "- Retry: delays double per attempt.\n",
                "docs/other.md": "This must never happen.\n",
                "src/a.py": "# Trap: never post twice\n",
            },
            message="Retry: initial commit",
        )
        cli_root = os.path.join(parent, "cli-learn-repo")
        shutil.copytree(service_root, cli_root)
        expected = service.learn(
            service_root, history=2, include=("docs/**", "src/**")
        )
        validate(expected, self)
        result = support.run_cli(
            [
                "learn",
                "--history",
                "2",
                "--include",
                "docs/**",
                "--include",
                "src/**",
                "--json",
            ],
            cli_root,
        )
        self.assertEqual(result.code, 0, msg=result.err)
        self.assertEqual(result.err, "")
        self.assertEqual(json.loads(result.out), expected)
        validate(json.loads(result.out), self)
        self.assertEqual(
            support.snapshot_tree(cli_root), support.snapshot_tree(service_root)
        )

    def test_cli_learn_errors_and_argparse(self):
        root = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
        cases = [
            (
                ["learn", "--history", "0", "--json"],
                "history must be a positive integer",
            ),
            (
                ["learn", "--include", "", "--json"],
                "invalid include glob: ''",
            ),
            (
                ["learn", "--exclude", "", "--json"],
                "invalid exclude glob: ''",
            ),
        ]
        for args, message in cases:
            with self.subTest(args=args):
                result = support.run_cli(args, root)
                self.assertEqual(result.code, 2)
                expected = {
                    "schema": "ontopunk.error/1",
                    "category": "cannot-judge",
                    "message": message,
                    "exit_code": 2,
                }
                self.assertEqual(json.loads(result.out), expected)
                validate(expected, self)
                self.assertEqual(result.err, "onto: %s\n" % message)
        self.assertFalse(os.path.exists(os.path.join(root, ".onto")))
        text = support.run_cli(["learn", "--history", "0"], root)
        self.assertEqual(text.code, 2)
        self.assertEqual(text.out, "")
        self.assertEqual(
            text.err, "onto: history must be a positive integer\n"
        )
        argparse = support.run_cli(["learn", "--history", "abc"], root)
        self.assertEqual(argparse.code, 2)
        self.assertEqual(argparse.out, "")
        self.assertIn("invalid int value", argparse.err)

    def test_cli_brief_exit_1_and_m3_exit_2_error_envelopes(self):
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "memory/d/p.md": (
                    "---\n"
                    "title: T\n"
                    "owner: team\n"
                    "status: draft\n"
                    "anchors:\n"
                    "color: blue\n"
                    "---\n"
                    "Body.\n"
                ),
            },
        )
        payload = service.brief(root)
        self.assertEqual(payload["lint_errors"], 1)
        validate(payload, self)
        result = support.run_cli(["brief", "--no-usage", "--json"], root)
        self.assertEqual(result.code, 1)
        self.assertEqual(json.loads(result.out), payload)
        self.assertEqual(
            result.err,
            "onto: brief: 1 lint error(s) in memory (run onto check)\n",
        )
        text = support.run_cli(["brief", "--no-usage"], root)
        self.assertEqual(text.code, 1)
        self.assertEqual(text.out, payload["markdown"])
        self.assertEqual(
            text.err,
            "onto: brief: 1 lint error(s) in memory (run onto check)\n",
        )
        self.assertFalse(
            os.path.exists(os.path.join(root, ".onto", "usage.json"))
        )
        result = support.run_cli(["brief", "--json"], root)
        self.assertEqual(result.code, 1)
        self.assertEqual(
            result.err,
            "onto: brief: 1 lint error(s) in memory (run onto check)\n",
        )
        self.assertTrue(
            os.path.exists(os.path.join(root, ".onto", "usage.json"))
        )
        mini = str(support.ROOT / "examples" / "mini")
        before = support.snapshot_tree(mini)
        cases = [
            (["brief", "--max-chars", "0", "--json"], "max_chars must be a positive integer"),
            (["brief", "--domain", "Bad", "--json"], "invalid domain name: Bad"),
            (["search", "", "--json"], "search query must not be empty"),
            (["search", "x", "--status", "fresh", "--json"], "invalid status filter: fresh"),
            (["search", "x", "--kind", "note", "--json"], "invalid kind: note"),
            (["search", "x", "--limit", "0", "--json"], "limit must be a positive integer"),
            (["feedback", "billing/refunds", "maybe", "--json"], "invalid feedback kind: maybe"),
            (["feedback", "nope", "helpful", "--json"], "unknown target: nope"),
            (["page", "billing/nope", "--json"], "unknown page: billing/nope"),
            (["candidates", "--status", "weird", "--json"], "invalid candidate status: weird"),
            (["graph", "--domain", "Bad", "--json"], "invalid domain name: Bad"),
        ]
        for args, message in cases:
            with self.subTest(args=args):
                result = support.run_cli(args, mini)
                self.assertEqual(result.code, 2)
                expected = {
                    "schema": "ontopunk.error/1",
                    "category": "cannot-judge",
                    "message": message,
                    "exit_code": 2,
                }
                self.assertEqual(json.loads(result.out), expected)
                validate(expected, self)
                self.assertEqual(result.err, "onto: %s\n" % message)
        self.assertEqual(support.snapshot_tree(mini), before)

    def test_cli_error_envelope_exit_2(self):
        root = support.make_temp_dir(self)
        expected = {
            "schema": "ontopunk.error/1",
            "category": "cannot-judge",
            "message": "memory/ not found (run onto init)",
            "exit_code": 2,
        }
        for args in (
            ["review", "--json"],
            ["domain", "--json"],
            ["domain", "list", "--json"],
            ["check", "--json"],
            ["inbox", "--json"],
            ["learn", "--json"],
        ):
            with self.subTest(args=args):
                result = support.run_cli(args, root)
                self.assertEqual(result.code, 2)
                self.assertEqual(json.loads(result.out), expected)
                validate(expected, self)
                self.assertIn("onto: memory/ not found (run onto init)", result.err)
        mini = str(support.ROOT / "examples" / "mini")
        result = support.run_cli(["domain", "show", "nope", "--json"], mini)
        self.assertEqual(result.code, 2)
        self.assertEqual(
            json.loads(result.out),
            {
                "schema": "ontopunk.error/1",
                "category": "cannot-judge",
                "message": "unknown domain: nope",
                "exit_code": 2,
            },
        )
        self.assertIn("onto: unknown domain: nope", result.err)

    def test_cli_error_envelope_exit_1_in_process(self):
        def boom(root):
            raise model.OntoError("violation", "answer is not 42", 1)

        stdout = io.StringIO()
        stderr = io.StringIO()
        with mock.patch.object(cli_main.service, "review", boom):
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                code = cli_main.main(["review", "--json"])
        self.assertEqual(code, 1)
        payload = json.loads(stdout.getvalue())
        self.assertEqual(
            payload,
            {
                "schema": "ontopunk.error/1",
                "category": "violation",
                "message": "answer is not 42",
                "exit_code": 1,
            },
        )
        validate(payload, self)
        self.assertIn("answer is not 42", stderr.getvalue())

        stdout = io.StringIO()
        stderr = io.StringIO()
        with mock.patch.object(cli_main.service, "review", boom):
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                code = cli_main.main(["review"])
        self.assertEqual(code, 1)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("onto: answer is not 42", stderr.getvalue())

    def test_error_envelopes_exit_code_matches_category(self):
        for payload in (
            jsonfmt.error("violation", "v", 1),
            jsonfmt.error("cannot-judge", "c", 2),
        ):
            if payload["category"] == "violation":
                self.assertEqual(payload["exit_code"], 1)
            else:
                self.assertEqual(payload["exit_code"], 2)
            validate(payload, self)


class SchemaDriftTests(unittest.TestCase):
    def setUp(self):
        root = support.make_rich_repo(self)
        self.payload = round_trip(service.review(root))
        validate(self.payload, self)

    def assert_fails(self, payload, fragment):
        with self.assertRaises(SchemaError) as raised:
            validate(payload, self)
        self.assertIn(fragment, str(raised.exception))

    def test_added_keys_pass(self):
        payload = copy.deepcopy(self.payload)
        payload["added_top"] = {"anything": True}
        payload["counts"]["added_count"] = 7
        payload["domains"][0]["added_field"] = None
        payload["by_state"]["fresh"][0]["added_field"] = [1, 2, 3]
        payload["by_state"]["fresh"][0]["reasons"] = ["extra reason"]
        payload["pending_candidates"]["added"] = 1
        payload["lint"][0]["added"] = "x"
        validate(payload, self)

    def test_missing_fields_fail_naming_field(self):
        payload = copy.deepcopy(self.payload)
        del payload["lint"]
        self.assert_fails(payload, "lint")
        payload = copy.deepcopy(self.payload)
        del payload["counts"]["fresh"]
        self.assert_fails(payload, "counts.fresh")
        payload = copy.deepcopy(self.payload)
        del payload["by_state"]["draft"]
        self.assert_fails(payload, "by_state.draft")
        payload = copy.deepcopy(self.payload)
        del payload["by_state"]["fresh"][0]["status"]
        self.assert_fails(payload, "by_state.fresh[0].status")
        payload = copy.deepcopy(self.payload)
        del payload["domains"][0]["counts"]["stale"]
        self.assert_fails(payload, "domains[0].counts.stale")
        payload = copy.deepcopy(self.payload)
        del payload["pending_candidates"]["total"]
        self.assert_fails(payload, "pending_candidates.total")

    def test_retyped_fields_fail_naming_field(self):
        payload = copy.deepcopy(self.payload)
        payload["counts"]["pages"] = "4"
        self.assert_fails(payload, "counts.pages")
        payload = copy.deepcopy(self.payload)
        payload["counts"]["pages"] = True
        self.assert_fails(payload, "counts.pages")
        payload = copy.deepcopy(self.payload)
        payload["counts"]["pages"] = 4.0
        self.assert_fails(payload, "counts.pages")
        payload = copy.deepcopy(self.payload)
        payload["by_state"]["fresh"][0]["title"] = 5
        self.assert_fails(payload, "by_state.fresh[0].title")
        payload = copy.deepcopy(self.payload)
        payload["by_state"]["fresh"][0]["reasons"] = "none"
        self.assert_fails(payload, "by_state.fresh[0].reasons")
        payload = copy.deepcopy(self.payload)
        payload["lint"][0]["line"] = "1"
        self.assert_fails(payload, "lint[0].line")
        payload = copy.deepcopy(self.payload)
        payload["domains"] = {}
        self.assert_fails(payload, "domains")
        payload = copy.deepcopy(self.payload)
        payload["domains"][0] = "billing"
        self.assert_fails(payload, "domains[0]")

    def test_schema_and_enum_changes_fail(self):
        payload = copy.deepcopy(self.payload)
        payload["schema"] = "ontopunk.review/2"
        self.assert_fails(payload, "schema")
        payload = copy.deepcopy(self.payload)
        payload["by_state"]["fresh"][0]["state"] = "gone"
        self.assert_fails(payload, "by_state.fresh[0].state")
        payload = copy.deepcopy(self.payload)
        payload["by_state"]["fresh"][0]["state"] = None
        self.assert_fails(payload, "by_state.fresh[0].state")

    def test_check_schema_locks_types(self):
        root = support.make_temp_repo(
            self,
            {
                "src/a.py": "def f():\n    return 1\n",
                "memory/d/p.md": support.certified_page(
                    ["src/a.py#f"], {"src/a.py": "def f():\n    return 1\n"}
                ),
            },
        )
        payload = round_trip(service.check(root))
        validate(payload, self)
        self.assertTrue(payload["ok"])
        payload["ok"] = "yes"
        with self.assertRaises(SchemaError) as raised:
            validate(payload, self)
        self.assertIn("ok", str(raised.exception))
        payload = round_trip(service.check(root))
        payload["info"] = "none"
        with self.assertRaises(SchemaError) as raised:
            validate(payload, self)
        self.assertIn("info", str(raised.exception))


class M2SchemaDriftTests(unittest.TestCase):
    def setUp(self):
        self.root = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
        self.note = round_trip(
            service.note(self.root, "drift note", domain="d", anchors=("src/a.py",))
        )
        self.certify = round_trip(
            service.certify_candidate(
                self.root, self.note["id"], "team", page="drift", draft=True
            )
        )
        other = service.note(
            self.root, "drift other", domain="d", anchors=("src/a.py",)
        )
        self.discard = round_trip(service.discard(self.root, other["id"]))

    def assert_fails(self, payload, fragment):
        with self.assertRaises(SchemaError) as raised:
            validate(payload, self)
        self.assertIn(fragment, str(raised.exception))

    def test_added_keys_pass(self):
        for payload in (self.note, self.certify, self.discard):
            mutated = copy.deepcopy(payload)
            mutated["added_field"] = {"anything": True}
            validate(mutated, self)

    def test_missing_and_retyped_fields_fail_naming_field(self):
        cases = [
            (self.note, "created_commit", None, "payload.created_commit"),
            (self.note, "created", "yes", "payload.created"),
            (self.note, "kind", "snippet", "payload.kind"),
            (self.note, "anchors", "x", "payload.anchors"),
            (self.note, "schema", "ontopunk.note/2", "payload.schema"),
            (self.certify, "candidate_id", None, "payload.candidate_id"),
            (self.certify, "action", "promoted", "payload.action"),
            (self.certify, "status", "fresh", "payload.status"),
            (self.certify, "state", "needs-review", "payload.state"),
            (self.certify, "page", 5, "payload.page"),
            (self.discard, "kind", None, "payload.kind"),
            (self.discard, "newly_dismissed", 1, "payload.newly_dismissed"),
            (self.discard, "id", None, "payload.id"),
        ]
        for payload, key, replacement, fragment in cases:
            with self.subTest(fragment=fragment):
                mutated = copy.deepcopy(payload)
                if replacement is None:
                    del mutated[key]
                else:
                    mutated[key] = replacement
                self.assert_fails(mutated, fragment)


class M3SchemaDriftTests(unittest.TestCase):
    def setUp(self):
        self.root = support.make_m3_repo(self)
        self.brief = round_trip(service.brief(self.root, task="refund retry"))
        self.brief_budget = round_trip(service.brief(self.root, max_chars=900))
        self.search = round_trip(service.search(self.root, "refund retry"))
        self.page = round_trip(service.page_detail(self.root, "billing/refunds"))
        self.candidates = round_trip(service.list_candidates(self.root))
        self.graph = round_trip(service.graph(self.root))
        self.feedback = round_trip(
            service.feedback(self.root, "billing/refunds", "helpful")
        )
        self.usage = round_trip(service.record_brief(self.root, ["billing/refunds"]))
        for payload in (
            self.brief,
            self.brief_budget,
            self.search,
            self.page,
            self.candidates,
            self.graph,
            self.feedback,
            self.usage,
        ):
            validate(payload, self)

    def assert_fails(self, payload, fragment):
        with self.assertRaises(SchemaError) as raised:
            validate(payload, self)
        self.assertIn(fragment, str(raised.exception))

    def mutate(self, payload, path, replacement):
        mutated = copy.deepcopy(payload)
        target = mutated
        for key in path[:-1]:
            target = target[key]
        if replacement is None and path[-1] in target:
            del target[path[-1]]
        else:
            target[path[-1]] = replacement
        return mutated

    def test_added_keys_pass(self):
        for payload in (
            self.brief,
            self.search,
            self.page,
            self.candidates,
            self.graph,
            self.feedback,
            self.usage,
        ):
            with self.subTest(schema=payload["schema"]):
                mutated = copy.deepcopy(payload)
                mutated["added_top"] = {"anything": True}
                validate(mutated, self)
        mutated = copy.deepcopy(self.brief)
        mutated["counts"]["added"] = 1
        mutated["items"][0]["added"] = None
        mutated["items"][0]["components"]["added"] = 2
        validate(mutated, self)
        mutated = copy.deepcopy(self.graph)
        mutated["nodes"][0]["added"] = "x"
        mutated["nodes"][2]["added"] = "x"
        mutated["nodes"][6]["added"] = "x"
        mutated["edges"][0]["added"] = "x"
        validate(mutated, self)
        mutated = copy.deepcopy(self.page)
        mutated["header"]["added"] = 1
        mutated["sections"][0]["added"] = 1
        mutated["sections"][0]["lines"][0]["added"] = 1
        mutated["anchors"][0]["added"] = 1
        mutated["anchors"][0]["anchor_view"]["added"] = 1
        mutated["lint"][0:0] = [{"path": "x", "line": 1, "message": "m", "added": 1}]
        validate(mutated, self)
        mutated = copy.deepcopy(self.candidates)
        mutated["candidates"][0]["added"] = 1
        validate(mutated, self)
        mutated = copy.deepcopy(self.search)
        mutated["results"][0]["added"] = 1
        mutated["results"][0]["components"]["added"] = 1
        validate(mutated, self)
        mutated = copy.deepcopy(self.usage)
        mutated["counts"]["billing/refunds"]["added"] = 1
        mutated["counts"]["extra/entry"] = {
            "included": 0,
            "helpful": 0,
            "unhelpful": 0,
        }
        validate(mutated, self)

    def test_missing_fields_fail_naming_field(self):
        cases = [
            (self.brief, ("markdown",), None, "payload.markdown"),
            (self.brief, ("counts", "certified"), None, "payload.counts.certified"),
            (self.brief, ("counts",), None, "payload.counts"),
            (
                self.brief,
                ("items", 0, "components", "note_reference"),
                None,
                "payload.items[0].components.note_reference",
            ),
            (self.brief_budget, ("omitted", 0, "id"), None, "payload.omitted[0].id"),
            (self.search, ("results", 0, "freshness"), None, "payload.results[0].freshness"),
            (self.search, ("results", 0, "components"), None, "payload.results[0].components"),
            (self.search, ("counts", "total"), None, "payload.counts.total"),
            (self.page, ("header", "owner"), None, "payload.header.owner"),
            (self.page, ("sections", 0, "lines", 0, "text"), None, "payload.sections[0].lines[0].text"),
            (self.page, ("anchors", 0, "anchor_view", "kind"), None, "payload.anchors[0].anchor_view.kind"),
            (self.page, ("anchors", 0, "reasons"), None, "payload.anchors[0].reasons"),
            (self.candidates, ("counts", "promoted"), None, "payload.counts.promoted"),
            (self.candidates, ("candidates", 0, "source_kind"), None, "payload.candidates[0].source_kind"),
            (self.candidates, ("candidates", 0, "id"), None, "payload.candidates[0].id"),
            (self.graph, ("nodes", 0, "name"), None, "payload.nodes[0].name"),
            (self.graph, ("nodes", 2, "page"), None, "payload.nodes[2].page"),
            (self.graph, ("nodes", 6, "missing"), None, "payload.nodes[6].missing"),
            (self.graph, ("edges", 0, "target"), None, "payload.edges[0].target"),
            (self.feedback, ("counters", "helpful"), None, "payload.counters.helpful"),
            (self.feedback, ("warning",), None, "payload.warning"),
            (self.usage, ("counts", "billing/refunds", "included"), None, "payload.counts.billing/refunds.included"),
            (self.usage, ("ids",), None, "payload.ids"),
            (self.usage, ("warning",), None, "payload.warning"),
        ]
        for payload, path, replacement, fragment in cases:
            with self.subTest(fragment=fragment):
                self.assert_fails(self.mutate(payload, path, replacement), fragment)

    def test_retyped_fields_fail_naming_field(self):
        cases = [
            (self.brief, ("markdown",), 5, "payload.markdown"),
            (self.brief, ("lint_errors",), True, "payload.lint_errors"),
            (self.brief, ("counts", "certified"), "4", "payload.counts.certified"),
            (self.brief, ("task",), 5, "payload.task"),
            (self.brief, ("items", 0, "kind"), "note", "payload.items[0].kind"),
            (self.brief, ("items", 0, "status"), True, "payload.items[0].status"),
            (self.brief, ("items", 0, "truncated"), 1, "payload.items[0].truncated"),
            (self.brief, ("items", 0, "components", "tokens"), "0", "payload.items[0].components.tokens"),
            (self.brief_budget, ("omitted", 0, "reason"), "other", "payload.omitted[0].reason"),
            (self.search, ("results", 0, "freshness"), "2", "payload.results[0].freshness"),
            (self.search, ("results", 0, "kind"), "note", "payload.results[0].kind"),
            (self.search, ("results", 0, "status"), 5, "payload.results[0].status"),
            (self.search, ("results", 0, "components"), [], "payload.results[0].components"),
            (self.search, ("warnings",), "none", "payload.warnings"),
            (self.search, ("counts", "total"), "4", "payload.counts.total"),
            (self.search, ("tokens",), "refund", "payload.tokens"),
            (self.page, ("state",), "gone", "payload.state"),
            (self.page, ("header", "owner"), 5, "payload.header.owner"),
            (self.page, ("sections", 0, "line"), "10", "payload.sections[0].line"),
            (self.page, ("sections", 0, "name"), 5, "payload.sections[0].name"),
            (self.page, ("anchors", 0, "state"), "gone", "payload.anchors[0].state"),
            (self.page, ("anchors", 0, "exists"), "yes", "payload.anchors[0].exists"),
            (self.page, ("anchors", 0, "anchor_view", "kind"), "log", "payload.anchors[0].anchor_view.kind"),
            (self.page, ("anchors", 0, "anchor_view", "text"), 5, "payload.anchors[0].anchor_view.text"),
            (self.page, ("lint",), {}, "payload.lint"),
            (self.candidates, ("status_filter",), 5, "payload.status_filter"),
            (self.candidates, ("counts", "promoted"), "1", "payload.counts.promoted"),
            (self.candidates, ("candidates", 0, "kind"), "other", "payload.candidates[0].kind"),
            (self.candidates, ("candidates", 0, "status"), "other", "payload.candidates[0].status"),
            (self.candidates, ("candidates", 0, "created_commit"), 5, "payload.candidates[0].created_commit"),
            (self.candidates, ("candidates", 0, "anchors"), "x", "payload.candidates[0].anchors"),
            (self.graph, ("nodes", 0, "type"), "page", "payload.nodes[0].type"),
            (self.graph, ("nodes", 2, "type"), "anchor", "payload.nodes[2].type"),
            (self.graph, ("nodes", 6, "type"), "domain", "payload.nodes[6].type"),
            (self.graph, ("nodes", 6, "missing"), "no", "payload.nodes[6].missing"),
            (self.graph, ("edges", 0, "kind"), "other", "payload.edges[0].kind"),
            (self.graph, ("edges", 0, "source"), 5, "payload.edges[0].source"),
            (self.graph, ("nodes",), {}, "payload.nodes"),
            (self.feedback, ("kind",), "maybe", "payload.kind"),
            (self.feedback, ("target_kind",), "other", "payload.target_kind"),
            (self.feedback, ("written",), "yes", "payload.written"),
            (self.feedback, ("warning",), 5, "payload.warning"),
            (self.usage, ("counts",), [], "payload.counts"),
            (self.usage, ("counts", "billing/refunds", "included"), "1", "payload.counts.billing/refunds.included"),
            (self.usage, ("ids",), "billing/refunds", "payload.ids"),
            (self.usage, ("written",), 1, "payload.written"),
        ]
        for payload, path, replacement, fragment in cases:
            with self.subTest(fragment=fragment):
                self.assert_fails(self.mutate(payload, path, replacement), fragment)

    def test_schema_and_enum_changes_fail(self):
        for payload, schema in (
            (self.brief, "ontopunk.brief/2"),
            (self.search, "ontopunk.search/2"),
            (self.page, "ontopunk.page/2"),
            (self.candidates, "ontopunk.candidates/2"),
            (self.graph, "ontopunk.graph/2"),
            (self.feedback, "ontopunk.feedback/2"),
            (self.usage, "ontopunk.usage/2"),
        ):
            with self.subTest(schema=schema):
                self.assert_fails(self.mutate(payload, ("schema",), schema), "payload.schema")
        self.assert_fails(
            self.mutate(self.usage, ("counts", ""), {"included": 0, "helpful": 0, "unhelpful": 0}),
            "map keys must be non-empty strings",
        )


class M4SchemaDriftTests(unittest.TestCase):
    def setUp(self):
        self.root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "docs/guide.md": "Retry: delays double per attempt.\n",
                "src/a.py": "# Trap: never post twice\n",
            },
            message="Retry: initial commit",
        )
        self.payload = round_trip(service.learn(self.root))
        validate(self.payload, self)
        self.assertEqual(self.payload["counts"]["total"], 3)

    def assert_fails(self, payload, fragment):
        with self.assertRaises(SchemaError) as raised:
            validate(payload, self)
        self.assertIn(fragment, str(raised.exception))

    def mutate(self, path, replacement):
        mutated = copy.deepcopy(self.payload)
        target = mutated
        for key in path[:-1]:
            target = target[key]
        if replacement is None and path[-1] in target:
            del target[path[-1]]
        else:
            target[path[-1]] = replacement
        return mutated

    def test_added_keys_pass(self):
        mutated = copy.deepcopy(self.payload)
        mutated["added_top"] = {"anything": True}
        mutated["counts"]["added"] = 1
        mutated["snippets"][0]["added"] = None
        validate(mutated, self)

    def test_missing_and_retyped_fields_fail_naming_field(self):
        cases = [
            (("history",), None, "payload.history"),
            (("include",), None, "payload.include"),
            (("exclude",), None, "payload.exclude"),
            (("path",), None, "payload.path"),
            (("counts",), None, "payload.counts"),
            (("counts", "suppressed"), None, "payload.counts.suppressed"),
            (("snippets",), None, "payload.snippets"),
            (("snippets", 0, "id"), None, "payload.snippets[0].id"),
            (("snippets", 0, "kind"), None, "payload.snippets[0].kind"),
            (("snippets", 0, "source_kind"), None, "payload.snippets[0].source_kind"),
            (("snippets", 0, "source_path"), None, "payload.snippets[0].source_path"),
            (("snippets", 0, "source_ref"), None, "payload.snippets[0].source_ref"),
            (("snippets", 0, "source_sha256"), None, "payload.snippets[0].source_sha256"),
            (("snippets", 0, "source_time"), None, "payload.snippets[0].source_time"),
            (("snippets", 0, "text"), None, "payload.snippets[0].text"),
            (("snippets", 0, "term"), None, "payload.snippets[0].term"),
            (("history",), "200", "payload.history"),
            (("include",), "docs/**", "payload.include"),
            (("exclude",), "tests/**", "payload.exclude"),
            (("path",), ".onto/other.jsonl", "payload.path"),
            (("counts", "total"), "3", "payload.counts.total"),
            (("counts", "doc"), True, "payload.counts.doc"),
            (("snippets", 0, "kind"), "note", "payload.snippets[0].kind"),
            (("snippets", 0, "source_kind"), "other", "payload.snippets[0].source_kind"),
            (("snippets", 0, "source_time"), "5", "payload.snippets[0].source_time"),
            (("snippets", 0, "term"), 5, "payload.snippets[0].term"),
            (("schema",), "ontopunk.learn/2", "payload.schema"),
        ]
        for path, replacement, fragment in cases:
            with self.subTest(fragment=fragment):
                self.assert_fails(self.mutate(path, replacement), fragment)


if __name__ == "__main__":
    unittest.main()
