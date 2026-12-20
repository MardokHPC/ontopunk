"""Tests for page_detail, list_candidates and graph payloads."""

from __future__ import annotations

import json
import os
import unittest
from pathlib import Path

import support

from ontopunk.core import model, service


class PageDetailTests(unittest.TestCase):
    def setUp(self):
        self.root = support.make_m3_repo(self)

    def test_certified_page_detail_sections_and_anchors(self):
        payload = service.page_detail(self.root, "billing/refunds")
        self.assertEqual(payload["schema"], "ontopunk.page/1")
        self.assertEqual(payload["id"], "billing/refunds")
        self.assertEqual(payload["domain"], "billing")
        self.assertEqual(payload["slug"], "refunds")
        self.assertEqual(payload["path"], "memory/billing/refunds.md")
        self.assertEqual(payload["state"], "fresh")
        self.assertEqual(payload["reasons"], [])
        refund_hash = support.anchors.hash_bytes(support.M3_REFUND_CODE.encode("utf-8"))
        body_hash = support.anchors.hash_bytes(support.M3_REFUND_BODY.encode("utf-8"))
        self.assertEqual(
            payload["header"],
            {
                "title": "Refund lifecycle",
                "owner": "billing-team",
                "status": "certified",
                "anchors": [
                    "src/refunds.py#RefundLedger.apply",
                    "src/refunds.py#retry_delay",
                ],
                "sources": ["src/refunds.py"],
                "certified_anchors": [
                    "src/refunds.py#RefundLedger.apply=" + refund_hash,
                    "src/refunds.py#retry_delay=" + refund_hash,
                ],
                "certified_body": body_hash,
                "certified_commit": None,
            },
        )
        self.assertEqual(
            payload["sections"],
            [
                {
                    "name": "Facts",
                    "heading": "## Facts",
                    "line": 10,
                    "lines": [
                        {
                            "line": 11,
                            "text": "- Refunds are posted through `RefundLedger.apply`; the ledger is the source of truth.",
                        }
                    ],
                },
                {
                    "name": "Decisions",
                    "heading": "## Decisions",
                    "line": 12,
                    "lines": [
                        {
                            "line": 13,
                            "text": "- A refund is posted exactly once per refund id.",
                        }
                    ],
                },
                {
                    "name": "Invariants and traps",
                    "heading": "## Invariants and traps",
                    "line": 14,
                    "lines": [
                        {
                            "line": 15,
                            "text": "- `RefundLedger.apply` must stay safe to call twice with the same refund id.",
                        }
                    ],
                },
                {
                    "name": "Open questions",
                    "heading": "## Open questions",
                    "line": 16,
                    "lines": [
                        {
                            "line": 17,
                            "text": "- Whether refunds older than 180 days need manual approval (owner: finance).",
                        }
                    ],
                },
            ],
        )
        self.assertEqual(
            payload["anchors"],
            [
                {
                    "anchor": "src/refunds.py#RefundLedger.apply",
                    "path": "src/refunds.py",
                    "symbol": "RefundLedger.apply",
                    "state": "fresh",
                    "exists": True,
                    "reasons": [],
                    "anchor_view": {"kind": "none", "text": None},
                },
                {
                    "anchor": "src/refunds.py#retry_delay",
                    "path": "src/refunds.py",
                    "symbol": "retry_delay",
                    "state": "fresh",
                    "exists": True,
                    "reasons": [],
                    "anchor_view": {"kind": "none", "text": None},
                },
            ],
        )
        self.assertEqual(payload["lint"], [])
        self.assertEqual(service.page_detail(self.root, "billing/refunds"), payload)
        self.assertEqual(
            service.page_detail(self.root, "memory/billing/refunds.md"), payload
        )

    def test_draft_and_stale_and_needs_review_pages(self):
        draft = service.page_detail(self.root, "billing/draft-notes")
        self.assertEqual(draft["state"], "draft")
        self.assertEqual(draft["header"]["title"], "Refund retry policy")
        self.assertEqual(draft["header"]["status"], "draft")
        self.assertEqual(draft["header"]["anchors"], ["src/refunds.py"])
        self.assertEqual(
            draft["sections"],
            [
                {
                    "name": None,
                    "heading": None,
                    "line": 7,
                    "lines": [
                        {
                            "line": 7,
                            "text": "Retry delays double per attempt and cap at 60 seconds.",
                        }
                    ],
                }
            ],
        )
        self.assertEqual(
            draft["anchors"],
            [
                {
                    "anchor": "src/refunds.py",
                    "path": "src/refunds.py",
                    "symbol": None,
                    "state": "draft",
                    "exists": True,
                    "reasons": [],
                    "anchor_view": {"kind": "none", "text": None},
                }
            ],
        )
        self.assertEqual(draft["lint"], [])

        stale = service.page_detail(self.root, "ops/runbook")
        self.assertEqual(stale["state"], "stale")
        self.assertEqual(stale["reasons"], ["anchor-missing src/missing.py"])
        self.assertEqual(
            [(a["anchor"], a["state"], a["exists"], a["reasons"]) for a in stale["anchors"]],
            [
                (
                    "src/missing.py",
                    "missing",
                    False,
                    ["anchor-missing src/missing.py"],
                ),
                (
                    "src/refunds.py",
                    "changed",
                    True,
                    ["anchor-changed src/refunds.py"],
                ),
            ],
        )
        self.assertEqual(
            [section["line"] for section in stale["sections"]], [9, 11, 13, 15]
        )

        review = service.page_detail(self.root, "ops/needs-review")
        self.assertEqual(review["state"], "needs-review")
        self.assertEqual(
            review["reasons"], ["anchor-changed src/ops.py#restart"]
        )
        self.assertEqual(
            review["anchors"][0]["state"], "changed"
        )
        self.assertEqual(
            review["anchors"][0]["reasons"],
            ["anchor-changed src/ops.py#restart"],
        )

    def test_preamble_unknown_heading_and_lint(self):
        root = support.make_temp_repo(
            self,
            {
                "src/a.py": "def f():\n    return 1\n",
                "memory/d/p.md": (
                    "---\n"
                    "title: Mixed\n"
                    "owner: team\n"
                    "status: draft\n"
                    "anchors: src/a.py#f\n"
                    "color: blue\n"
                    "---\n"
                    "Preamble line.\n"
                    "## Facts\n"
                    "- fact.\n"
                    "## Unknown\n"
                    "more text\n"
                    "## Decisions\n"
                ),
            },
        )
        payload = service.page_detail(root, "d/p")
        self.assertEqual(payload["state"], "draft")
        self.assertEqual(
            payload["sections"],
            [
                {
                    "name": None,
                    "heading": None,
                    "line": 8,
                    "lines": [{"line": 8, "text": "Preamble line."}],
                },
                {
                    "name": "Facts",
                    "heading": "## Facts",
                    "line": 9,
                    "lines": [
                        {"line": 10, "text": "- fact."},
                        {"line": 11, "text": "## Unknown"},
                        {"line": 12, "text": "more text"},
                    ],
                },
                {
                    "name": "Decisions",
                    "heading": "## Decisions",
                    "line": 13,
                    "lines": [],
                },
            ],
        )
        self.assertEqual(
            payload["lint"],
            [{"path": "memory/d/p.md", "line": 6, "message": "unknown key: color"}],
        )
        self.assertEqual(payload["anchors"][0]["state"], "draft")
        self.assertTrue(payload["anchors"][0]["exists"])

    def test_unknown_page_errors(self):
        for target in (
            "nope",
            "d/nope",
            "memory/d/nope.md",
            "memory/d/p",
            "d/p.md",
        ):
            with self.subTest(target=target):
                with self.assertRaises(model.OntoError) as raised:
                    service.page_detail(self.root, target)
                self.assertEqual(raised.exception.category, "cannot-judge")
                self.assertEqual(raised.exception.exit_code, 2)
                self.assertEqual(raised.exception.message, "unknown page: %s" % target)
        empty = support.make_temp_dir(self)
        with self.assertRaises(model.OntoError) as raised:
            service.page_detail(empty, "d/p")
        self.assertEqual(raised.exception.message, "memory/ not found (run onto init)")


class AnchorViewGitTests(unittest.TestCase):
    def setUp(self):
        self.code = "def f():\n    return 1\n"
        self.root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/a.py": self.code,
                "memory/d/p.md": support.certified_page(
                    ["src/a.py#f"], {"src/a.py": self.code}, title="P", owner="team"
                ),
            },
        )

    def test_clean_commit_modified_diff_and_deleted_diff(self):
        head = support.git_head(self, self.root)
        clean = service.page_detail(self.root, "d/p")
        self.assertEqual(
            clean["anchors"][0]["anchor_view"],
            {"kind": "commit", "text": head[:7] + " initial"},
        )
        support.write_file(self.root, "src/a.py", "def f():\n    return 2\n")
        modified = service.page_detail(self.root, "d/p")
        self.assertEqual(modified["state"], "needs-review")
        self.assertEqual(modified["anchors"][0]["state"], "changed")
        view = modified["anchors"][0]["anchor_view"]
        self.assertEqual(view["kind"], "diff")
        for fragment in (
            "diff --git a/src/a.py b/src/a.py",
            "--- a/src/a.py",
            "+++ b/src/a.py",
            "-    return 1",
            "+    return 2",
        ):
            self.assertIn(fragment, view["text"])
        self.assertFalse(view["text"].endswith("\n"))

        head2 = support.git_commit(self, self.root, "change code")
        self.assertNotEqual(head2, head)
        committed = service.page_detail(self.root, "d/p")
        self.assertEqual(
            committed["anchors"][0]["anchor_view"],
            {"kind": "commit", "text": head2[:7] + " change code"},
        )
        committed_again = service.page_detail(self.root, "d/p")
        self.assertEqual(committed_again["anchors"][0]["anchor_view"], committed["anchors"][0]["anchor_view"])

        os.remove(os.path.join(self.root, "src", "a.py"))
        deleted = service.page_detail(self.root, "d/p")
        self.assertEqual(deleted["state"], "stale")
        self.assertFalse(deleted["anchors"][0]["exists"])
        view = deleted["anchors"][0]["anchor_view"]
        self.assertEqual(view["kind"], "diff")
        self.assertIn("deleted file mode", view["text"])
        self.assertIn("-def f():", view["text"])
        self.assertIn("-    return 2", view["text"])

    def test_untracked_and_nongit_and_subdirectory_views_are_none(self):
        from ontopunk.core import gitscan

        support.write_file(self.root, "src/untracked.py", "x = 1\n")
        self.assertEqual(
            gitscan.anchor_view(self.root, "src/untracked.py"),
            {"kind": "none", "text": None},
        )
        os.makedirs(os.path.join(self.root, "sub"))
        self.assertEqual(
            gitscan.anchor_view(os.path.join(self.root, "sub"), "src/a.py"),
            {"kind": "none", "text": None},
        )
        nongit = support.make_temp_repo(
            self, {"src/a.py": "def f():\n    return 1\n"}
        )
        self.assertEqual(
            gitscan.anchor_view(nongit, "src/a.py"),
            {"kind": "none", "text": None},
        )
        self.assertEqual(
            gitscan.anchor_view(self.root, "src/missing.py"),
            {"kind": "none", "text": None},
        )

    def test_staged_only_modification_is_a_diff(self):
        env = support.git_env(self)
        support.write_file(self.root, "src/a.py", "def f():\n    return 3\n")
        support.git_run(["add", "src/a.py"], self.root, env)
        detail = service.page_detail(self.root, "d/p")
        self.assertEqual(detail["state"], "needs-review")
        view = detail["anchors"][0]["anchor_view"]
        self.assertEqual(view["kind"], "diff")
        self.assertIn("-    return 1\n", view["text"])
        self.assertIn("+    return 3", view["text"])
        self.assertNotIn("\r", view["text"])

    def test_crlf_diff_is_normalized_and_trailing_spaces_preserved(self):
        from ontopunk.core import gitscan

        root = support.make_git_repo(
            self, {"src/win.py": b"def f():\r\n    return 1\r\n"}
        )
        support.write_file(
            root, "src/win.py", b"def f():\r\n    return 2   \r\n"
        )
        view = gitscan.anchor_view(root, "src/win.py")
        self.assertEqual(view["kind"], "diff")
        text = view["text"]
        self.assertNotIn("\r", text)
        self.assertIn("-    return 1\n", text)
        self.assertTrue(text.endswith("+    return 2   "), repr(text[-40:]))
        self.assertFalse(text.endswith("\n"))

    def test_anchor_path_with_spaces_and_non_ascii(self):
        rel = "src/café file.py"
        code = "def f():\n    return 1\n"
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                rel: code,
                "memory/d/p.md": support.certified_page(
                    [rel + "#f"], {rel: code}, title="Accents", owner="team"
                ),
            },
        )
        clean = service.page_detail(root, "d/p")
        self.assertEqual(clean["state"], "fresh")
        self.assertEqual(clean["anchors"][0]["anchor"], rel + "#f")
        self.assertTrue(clean["anchors"][0]["exists"])
        self.assertEqual(clean["anchors"][0]["anchor_view"]["kind"], "commit")
        support.write_file(root, rel, "def f():\n    return 9\n")
        changed = service.page_detail(root, "d/p")
        self.assertEqual(changed["state"], "needs-review")
        view = changed["anchors"][0]["anchor_view"]
        self.assertEqual(view["kind"], "diff")
        self.assertIn("-    return 1\n", view["text"])
        self.assertIn("+    return 9", view["text"])
        self.assertNotIn("\r", view["text"])


class CandidatesListTests(unittest.TestCase):
    def setUp(self):
        self.root = support.make_m3_repo(self)

    def test_all_candidates_status_state_and_fields(self):
        payload = service.list_candidates(self.root)
        self.assertEqual(payload["schema"], "ontopunk.candidates/1")
        self.assertIsNone(payload["status_filter"])
        self.assertEqual(
            payload["counts"],
            {"pending": 4, "promoted": 1, "dismissed": 1, "total": 6},
        )
        self.assertEqual(
            [item["id"] for item in payload["candidates"]],
            [
                "111111111111",
                "222222222222",
                "aaaaaaaaaaaa",
                "bbbbbbbbbbbb",
                "cccccccccccc",
                "eeeeeeeeeeee",
            ],
        )
        by_id = {item["id"]: item for item in payload["candidates"]}
        self.assertEqual(
            by_id["111111111111"],
            {
                "id": "111111111111",
                "kind": "snippet",
                "status": "pending",
                "state": "fresh",
                "reasons": [],
                "text": "Refund retry delay doubles per attempt",
                "title": "Refund retry delay doubles per attempt",
                "source": "src/refunds.py:6",
                "sources": ["src/refunds.py:6"],
                "domain": None,
                "page": None,
                "promoted_page": None,
                "anchors": [],
                "created_commit": None,
                "term": "retry_delay",
                "source_kind": "comment",
                "source_path": "src/refunds.py",
                "source_ref": "src/refunds.py:6",
            },
        )
        self.assertEqual(
            by_id["222222222222"],
            {
                "id": "222222222222",
                "kind": "snippet",
                "status": "pending",
                "state": "stale",
                "reasons": ["source-missing docs/guide.md"],
                "text": "Stale snippet about refunds is excluded",
                "title": "Stale snippet about refunds is excluded",
                "source": "docs/guide.md:4",
                "sources": ["docs/guide.md:4"],
                "domain": None,
                "page": None,
                "promoted_page": None,
                "anchors": [],
                "created_commit": None,
                "term": "stale",
                "source_kind": "doc",
                "source_path": "docs/guide.md",
                "source_ref": "docs/guide.md:4",
            },
        )
        self.assertEqual(
            by_id["aaaaaaaaaaaa"],
            {
                "id": "aaaaaaaaaaaa",
                "kind": "note",
                "status": "pending",
                "state": "fresh",
                "reasons": [],
                "text": "Refund retries must never exceed sixty seconds",
                "title": "Refund retries must never exceed sixty",
                "source": "uncommitted",
                "sources": ["docs/retry.md"],
                "domain": "billing",
                "page": "billing/refunds",
                "promoted_page": None,
                "anchors": ["src/refunds.py#retry_delay"],
                "created_commit": None,
                "term": None,
                "source_kind": None,
                "source_path": None,
                "source_ref": None,
            },
        )
        self.assertEqual(
            (
                by_id["bbbbbbbbbbbb"]["status"],
                by_id["bbbbbbbbbbbb"]["promoted_page"],
                by_id["bbbbbbbbbbbb"]["domain"],
            ),
            ("promoted", "ops/runbook", "ops"),
        )
        self.assertEqual(
            (by_id["cccccccccccc"]["status"], by_id["cccccccccccc"]["promoted_page"]),
            ("dismissed", None),
        )
        self.assertEqual(by_id["eeeeeeeeeeee"]["status"], "pending")

    def test_status_filters_and_counts(self):
        pending = service.list_candidates(self.root, "pending")
        self.assertEqual(pending["status_filter"], "pending")
        self.assertEqual(
            [item["id"] for item in pending["candidates"]],
            ["111111111111", "222222222222", "aaaaaaaaaaaa", "eeeeeeeeeeee"],
        )
        self.assertEqual(pending["counts"]["total"], 6)
        promoted = service.list_candidates(self.root, "promoted")
        self.assertEqual([item["id"] for item in promoted["candidates"]], ["bbbbbbbbbbbb"])
        dismissed = service.list_candidates(self.root, "dismissed")
        self.assertEqual(
            [item["id"] for item in dismissed["candidates"]], ["cccccccccccc"]
        )
        with self.assertRaises(model.OntoError) as raised:
            service.list_candidates(self.root, "weird")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message, "invalid candidate status: weird"
        )
        empty = support.make_temp_dir(self)
        with self.assertRaises(model.OntoError) as raised:
            service.list_candidates(empty)
        self.assertEqual(raised.exception.message, "memory/ not found (run onto init)")

    def test_malformed_records_skipped_and_commit_domain_derivation(self):
        record = {
            "id": "dddddddddddd",
            "kind": "note",
            "text": "note with commit",
            "page": "billing/refunds",
            "created_commit": "a" * 40,
        }
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                ".onto/notes.jsonl": (
                    json.dumps(record, ensure_ascii=True)
                    + "\n"
                    + "not json\n"
                    + '{"id": "eeeeeeeeeeee", "kind": "note", "text": "   "}\n'
                    + json.dumps(
                        {"id": "ffffffffffff", "kind": "note", "text": "bad\u0001text"},
                        ensure_ascii=True,
                    )
                    + "\n"
                ),
                ".onto/learned/snippets.jsonl": (
                    '{"id": "121212121212", "kind": "snippet", "text": "no source ref"}\n'
                ),
                ".onto/decisions.json": json.dumps(
                    {
                        "promoted": {"dddddddddddd": "billing/refunds"},
                        "dismissed": ["dddddddddddd"],
                    },
                    ensure_ascii=True,
                )
                + "\n",
            },
        )
        payload = service.list_candidates(root)
        self.assertEqual(
            payload["counts"], {"pending": 0, "promoted": 1, "dismissed": 0, "total": 1}
        )
        item = payload["candidates"][0]
        self.assertEqual(item["id"], "dddddddddddd")
        self.assertEqual(item["status"], "promoted")
        self.assertEqual(item["promoted_page"], "billing/refunds")
        self.assertEqual(item["domain"], "billing")
        self.assertEqual(item["page"], "billing/refunds")
        self.assertEqual(item["source"], "commit " + "a" * 40)
        self.assertEqual(item["created_commit"], "a" * 40)

    def test_snippet_without_source_path_reason_has_no_trailing_space(self):
        records = [
            {
                "id": "aaaa00000001",
                "kind": "snippet",
                "text": "No path snippet",
                "source_ref": "docs/a.md:1",
                "source_kind": "doc",
            },
            {
                "id": "aaaa00000002",
                "kind": "snippet",
                "text": "Empty path snippet",
                "source_ref": "docs/b.md:1",
                "source_kind": "doc",
                "source_path": "",
            },
            {
                "id": "aaaa00000003",
                "kind": "snippet",
                "text": "Numeric path snippet",
                "source_ref": "docs/c.md:1",
                "source_kind": "doc",
                "source_path": 5,
            },
            {
                "id": "aaaa00000004",
                "kind": "snippet",
                "text": "Unsafe path snippet",
                "source_ref": "docs/d.md:1",
                "source_kind": "doc",
                "source_path": "../outside.py",
            },
        ]
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                ".onto/learned/snippets.jsonl": "\n".join(
                    json.dumps(record, ensure_ascii=True) for record in records
                )
                + "\n",
            },
        )
        payload = service.list_candidates(root)
        by_id = {item["id"]: item for item in payload["candidates"]}
        for candidate_id in ("aaaa00000001", "aaaa00000002", "aaaa00000003"):
            with self.subTest(candidate_id=candidate_id):
                item = by_id[candidate_id]
                self.assertEqual(item["state"], "stale")
                self.assertEqual(item["reasons"], ["source-missing <unknown>"])
                self.assertNotIn("source-missing \n", item["reasons"])
        self.assertEqual(
            by_id["aaaa00000004"]["reasons"], ["source-missing ../outside.py"]
        )
        self.assertIsNone(by_id["aaaa00000001"]["source_path"])
        self.assertEqual(by_id["aaaa00000002"]["source_path"], "")
        self.assertIsNone(by_id["aaaa00000003"]["source_path"])


class GraphTests(unittest.TestCase):
    def setUp(self):
        self.root = support.make_m3_repo(self)

    def test_graph_nodes_edges_and_shared_anchor(self):
        payload = service.graph(self.root)
        self.assertEqual(payload["schema"], "ontopunk.graph/1")
        self.assertIsNone(payload["domain_filter"])
        nodes = payload["nodes"]
        self.assertEqual(
            [(node["type"], node["id"]) for node in nodes],
            [
                ("domain", "domain:billing"),
                ("domain", "domain:ops"),
                ("page", "page:billing/draft-notes"),
                ("page", "page:billing/refunds"),
                ("page", "page:ops/needs-review"),
                ("page", "page:ops/runbook"),
                ("anchor", "anchor:src/missing.py"),
                ("anchor", "anchor:src/ops.py#restart"),
                ("anchor", "anchor:src/refunds.py"),
                ("anchor", "anchor:src/refunds.py#RefundLedger.apply"),
                ("anchor", "anchor:src/refunds.py#retry_delay"),
            ],
        )
        self.assertEqual(
            nodes[0],
            {
                "id": "domain:billing",
                "type": "domain",
                "label": "billing",
                "name": "billing",
                "steward": "billing-team",
                "scope": "Refunds and ledger posting.",
            },
        )
        self.assertEqual(
            nodes[1],
            {
                "id": "domain:ops",
                "type": "domain",
                "label": "ops",
                "name": "ops",
                "steward": None,
                "scope": None,
            },
        )
        self.assertEqual(
            nodes[3],
            {
                "id": "page:billing/refunds",
                "type": "page",
                "label": "Refund lifecycle",
                "page": "billing/refunds",
                "domain": "billing",
                "slug": "refunds",
                "path": "memory/billing/refunds.md",
                "title": "Refund lifecycle",
                "status": "certified",
                "state": "fresh",
                "reasons": [],
            },
        )
        self.assertEqual(
            (nodes[4]["state"], nodes[4]["reasons"]),
            ("needs-review", ["anchor-changed src/ops.py#restart"]),
        )
        self.assertEqual(
            (nodes[5]["state"], nodes[5]["reasons"]),
            ("stale", ["anchor-missing src/missing.py"]),
        )
        anchor_nodes = {
            node["anchor"]: node for node in nodes if node["type"] == "anchor"
        }
        self.assertEqual(
            anchor_nodes["src/refunds.py"],
            {
                "id": "anchor:src/refunds.py",
                "type": "anchor",
                "label": "src/refunds.py",
                "anchor": "src/refunds.py",
                "path": "src/refunds.py",
                "symbol": None,
                "missing": False,
            },
        )
        self.assertEqual(
            anchor_nodes["src/ops.py#restart"],
            {
                "id": "anchor:src/ops.py#restart",
                "type": "anchor",
                "label": "src/ops.py#restart",
                "anchor": "src/ops.py#restart",
                "path": "src/ops.py",
                "symbol": "restart",
                "missing": False,
            },
        )
        self.assertTrue(anchor_nodes["src/missing.py"]["missing"])
        self.assertEqual(
            [edge["id"] for edge in payload["edges"]],
            [
                "edge:domain:billing->page:billing/draft-notes",
                "edge:domain:billing->page:billing/refunds",
                "edge:domain:ops->page:ops/needs-review",
                "edge:domain:ops->page:ops/runbook",
                "edge:page:billing/draft-notes->anchor:src/refunds.py",
                "edge:page:billing/refunds->anchor:src/refunds.py#RefundLedger.apply",
                "edge:page:billing/refunds->anchor:src/refunds.py#retry_delay",
                "edge:page:ops/needs-review->anchor:src/ops.py#restart",
                "edge:page:ops/runbook->anchor:src/missing.py",
                "edge:page:ops/runbook->anchor:src/refunds.py",
            ],
        )
        self.assertEqual(
            payload["edges"][0],
            {
                "id": "edge:domain:billing->page:billing/draft-notes",
                "source": "domain:billing",
                "target": "page:billing/draft-notes",
                "kind": "domain-page",
            },
        )
        incoming_shared = [
            edge
            for edge in payload["edges"]
            if edge["target"] == "anchor:src/refunds.py"
        ]
        self.assertEqual(
            [edge["source"] for edge in incoming_shared],
            ["page:billing/draft-notes", "page:ops/runbook"],
        )
        self.assertEqual(service.graph(self.root), payload)

    def test_domain_filters_and_errors(self):
        billing = service.graph(self.root, "billing")
        self.assertEqual(billing["domain_filter"], "billing")
        self.assertEqual(
            [node["id"] for node in billing["nodes"]],
            [
                "domain:billing",
                "page:billing/draft-notes",
                "page:billing/refunds",
                "anchor:src/refunds.py",
                "anchor:src/refunds.py#RefundLedger.apply",
                "anchor:src/refunds.py#retry_delay",
            ],
        )
        self.assertEqual(
            [edge["id"] for edge in billing["edges"]],
            [
                "edge:domain:billing->page:billing/draft-notes",
                "edge:domain:billing->page:billing/refunds",
                "edge:page:billing/draft-notes->anchor:src/refunds.py",
                "edge:page:billing/refunds->anchor:src/refunds.py#RefundLedger.apply",
                "edge:page:billing/refunds->anchor:src/refunds.py#retry_delay",
            ],
        )
        ops = service.graph(self.root, "ops")
        self.assertEqual(
            [node["id"] for node in ops["nodes"]],
            [
                "domain:ops",
                "page:ops/needs-review",
                "page:ops/runbook",
                "anchor:src/missing.py",
                "anchor:src/ops.py#restart",
                "anchor:src/refunds.py",
            ],
        )
        self.assertEqual(len(ops["edges"]), 5)
        nope = service.graph(self.root, "nope")
        self.assertEqual(nope["domain_filter"], "nope")
        self.assertEqual(nope["nodes"], [])
        self.assertEqual(nope["edges"], [])
        with self.assertRaises(model.OntoError) as raised:
            service.graph(self.root, "Bad")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(raised.exception.message, "invalid domain name: Bad")
        self.assertEqual(service.graph(self.root, "billing"), billing)

    def test_empty_domain_and_missing_memory(self):
        root = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
        os.makedirs(os.path.join(root, "memory", "empty"))
        payload = service.graph(root)
        self.assertEqual(
            [node["id"] for node in payload["nodes"]], ["domain:empty"]
        )
        self.assertEqual(payload["edges"], [])
        self.assertEqual(
            service.graph(root, "empty")["nodes"][0]["steward"], None
        )
        without = support.make_temp_dir(self)
        with self.assertRaises(model.OntoError) as raised:
            service.graph(without)
        self.assertEqual(raised.exception.message, "memory/ not found (run onto init)")

    def test_symbol_missing_anchor_node_when_file_exists(self):
        code = "def f():\n    return 1\n"
        root = support.make_temp_repo(
            self,
            {
                "src/a.py": code,
                "memory/README.md": "readme\n",
                "memory/d/p.md": support.certified_page(
                    ["src/a.py#f", "src/a.py#missing"],
                    {"src/a.py": code},
                    title="P",
                    owner="team",
                ),
            },
        )
        payload = service.graph(root)
        anchors = {
            node["anchor"]: node
            for node in payload["nodes"]
            if node["type"] == "anchor"
        }
        self.assertFalse(anchors["src/a.py#f"]["missing"])
        self.assertTrue(anchors["src/a.py#missing"]["missing"])
        self.assertEqual(anchors["src/a.py#missing"]["path"], "src/a.py")
        detail = service.page_detail(root, "d/p")
        self.assertEqual(detail["state"], "stale")
        self.assertEqual(detail["reasons"], ["symbol-missing src/a.py#missing"])
        by_anchor = {anchor["anchor"]: anchor for anchor in detail["anchors"]}
        missing = by_anchor["src/a.py#missing"]
        self.assertEqual(missing["state"], "missing")
        self.assertTrue(missing["exists"])
        self.assertEqual(missing["reasons"], ["symbol-missing src/a.py#missing"])


if __name__ == "__main__":
    unittest.main()
