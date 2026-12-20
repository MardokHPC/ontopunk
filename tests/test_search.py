"""Tests for search ranking, filters, usage tie-breakers and validation."""

from __future__ import annotations

import json
import os
import unittest
from pathlib import Path

import support

from ontopunk.core import model, service, usage

ZERO = {
    "phrase": 0,
    "title": 0,
    "body": 0,
    "anchors": 0,
    "tokens": 0,
    "note_reference": 0,
}


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.root = support.make_m3_repo(self)

    def test_search_refund_retry_ranking_and_fields(self):
        payload = service.search(self.root, "refund retry")
        self.assertEqual(payload["schema"], "ontopunk.search/1")
        self.assertEqual(payload["query"], "refund retry")
        self.assertEqual(payload["tokens"], ["refund", "retry"])
        self.assertIsNone(payload["domain"])
        self.assertIsNone(payload["status"])
        self.assertIsNone(payload["kind"])
        self.assertEqual(payload["limit"], 20)
        self.assertEqual(
            payload["counts"], {"pages": 2, "candidates": 3, "total": 5}
        )
        self.assertEqual(payload["warnings"], [])
        self.assertEqual(
            [result["id"] for result in payload["results"]],
            [
                "billing/draft-notes",
                "aaaaaaaaaaaa",
                "billing/refunds",
                "111111111111",
                "eeeeeeeeeeee",
            ],
        )
        self.assertEqual(
            payload["results"][0],
            {
                "kind": "page",
                "id": "billing/draft-notes",
                "title": "Refund retry policy",
                "status": "draft",
                "state": "draft",
                "domain": "billing",
                "path": "memory/billing/draft-notes.md",
                "source": "memory/billing/draft-notes.md",
                "score": 24,
                "components": {
                    "phrase": 0,
                    "title": 20,
                    "body": 4,
                    "anchors": 0,
                    "tokens": 0,
                    "note_reference": 0,
                },
                "tier": 1,
                "freshness": 1,
                "helpful_net": 0,
                "included": 0,
                "reasons": [],
                "unverified": False,
            },
        )
        self.assertEqual(
            payload["results"][1],
            {
                "kind": "candidate",
                "id": "aaaaaaaaaaaa",
                "title": "Refund retries must never exceed sixty",
                "status": "pending",
                "state": "fresh",
                "domain": "billing",
                "path": None,
                "source": "uncommitted",
                "score": 16,
                "components": {
                    "phrase": 0,
                    "title": 0,
                    "body": 0,
                    "anchors": 0,
                    "tokens": 6,
                    "note_reference": 10,
                },
                "tier": 0,
                "freshness": 2,
                "helpful_net": 0,
                "included": 0,
                "reasons": [],
                "unverified": True,
            },
        )
        by_id = {result["id"]: result for result in payload["results"]}
        self.assertEqual(by_id["billing/refunds"]["score"], 14)
        self.assertLess(
            [result["id"] for result in payload["results"]].index("aaaaaaaaaaaa"),
            [result["id"] for result in payload["results"]].index("billing/refunds"),
        )
        self.assertGreater(
            by_id["aaaaaaaaaaaa"]["score"], by_id["billing/refunds"]["score"]
        )
        self.assertEqual(
            by_id["eeeeeeeeeeee"]["components"],
            {
                "phrase": 0,
                "title": 0,
                "body": 0,
                "anchors": 0,
                "tokens": 0,
                "note_reference": 10,
            },
        )
        self.assertEqual(by_id["eeeeeeeeeeee"]["score"], 10)

    def test_pending_status_filter_never_matches_malformed_page(self):
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "memory/d/p.md": support.page_from_pairs(
                    [
                        ("title", "Refund page"),
                        ("owner", "team"),
                        ("status", "pending"),
                        ("anchors", ""),
                    ],
                    "Refund body text.\n",
                ),
                ".onto/notes.jsonl": (
                    '{"id": "aaaaaaaaaaaa", "kind": "note", '
                    '"text": "Refund note", "domain": "d"}\n'
                ),
            },
        )
        pending = service.search(root, "refund", status="pending")
        self.assertEqual(
            [result["id"] for result in pending["results"]], ["aaaaaaaaaaaa"]
        )
        self.assertEqual(
            pending["counts"], {"pages": 0, "candidates": 1, "total": 1}
        )
        for status in ("certified", "draft"):
            with self.subTest(status=status):
                filtered = service.search(root, "refund", status=status)
                self.assertEqual(filtered["results"], [])
        pending_pages = service.search(
            root, "refund", status="pending", kind="page"
        )
        self.assertEqual(pending_pages["results"], [])
        unfiltered = service.search(root, "refund")
        self.assertEqual(
            [result["id"] for result in unfiltered["results"]],
            ["aaaaaaaaaaaa", "d/p"],
        )
        unfiltered_by_id = {
            result["id"]: result for result in unfiltered["results"]
        }
        self.assertEqual(
            unfiltered_by_id["aaaaaaaaaaaa"]["components"]["note_reference"], 10
        )
        self.assertEqual(unfiltered_by_id["d/p"]["status"], "pending")

    def test_search_refunds_includes_stale_snippet_with_freshness_zero(self):
        payload = service.search(self.root, "refunds")
        self.assertEqual(
            payload["counts"], {"pages": 3, "candidates": 4, "total": 7}
        )
        self.assertEqual(
            [(result["id"], result["score"], result["freshness"]) for result in payload["results"]],
            [
                ("billing/refunds", 16, 2),
                ("eeeeeeeeeeee", 16, 2),
                ("aaaaaaaaaaaa", 10, 2),
                ("111111111111", 6, 2),
                ("222222222222", 6, 0),
                ("ops/runbook", 2, 0),
                ("billing/draft-notes", 2, 1),
            ],
        )
        by_id = {result["id"]: result for result in payload["results"]}
        self.assertEqual(by_id["eeeeeeeeeeee"]["components"]["tokens"], 6)
        self.assertEqual(
            by_id["eeeeeeeeeeee"]["components"]["note_reference"], 10
        )
        self.assertEqual(by_id["aaaaaaaaaaaa"]["components"]["tokens"], 0)
        self.assertEqual(
            by_id["aaaaaaaaaaaa"]["components"]["note_reference"], 10
        )
        stale = by_id["222222222222"]
        self.assertEqual(stale["state"], "stale")
        self.assertEqual(stale["status"], "pending")
        self.assertEqual(stale["reasons"], ["source-missing docs/guide.md"])
        self.assertTrue(stale["unverified"])
        runbook = by_id["ops/runbook"]
        self.assertEqual(runbook["status"], "certified")
        self.assertEqual(runbook["state"], "stale")
        self.assertEqual(runbook["reasons"], ["anchor-missing src/missing.py"])

    def test_search_phrase_and_id_bonus(self):
        phrase = service.search(self.root, "Refund lifecycle")
        self.assertEqual(
            [(r["id"], r["score"], r["components"]) for r in phrase["results"]],
            [
                (
                    "billing/refunds",
                    44,
                    {"phrase": 20, "title": 20, "body": 4, "anchors": 0, "tokens": 0, "note_reference": 0},
                ),
                (
                    "aaaaaaaaaaaa",
                    16,
                    {"phrase": 0, "title": 0, "body": 0, "anchors": 0, "tokens": 6, "note_reference": 10},
                ),
                (
                    "billing/draft-notes",
                    10,
                    {"phrase": 0, "title": 10, "body": 0, "anchors": 0, "tokens": 0, "note_reference": 0},
                ),
                (
                    "eeeeeeeeeeee",
                    10,
                    {"phrase": 0, "title": 0, "body": 0, "anchors": 0, "tokens": 0, "note_reference": 10},
                ),
                (
                    "111111111111",
                    6,
                    {"phrase": 0, "title": 0, "body": 0, "anchors": 0, "tokens": 6, "note_reference": 0},
                ),
            ],
        )
        by_id = service.search(self.root, "billing/refunds")
        self.assertEqual(by_id["tokens"], ["billing", "refunds"])
        self.assertEqual(
            by_id["results"][0]["id"], "billing/refunds"
        )
        self.assertEqual(by_id["results"][0]["score"], 46)
        note_ref = {
            result["id"]: result["components"]["note_reference"]
            for result in by_id["results"]
        }
        self.assertEqual(note_ref["eeeeeeeeeeee"], 10)
        self.assertEqual(note_ref["aaaaaaaaaaaa"], 10)
        self.assertEqual(note_ref["111111111111"], 0)

    def test_promoted_and_dismissed_candidates_are_never_returned(self):
        for query in (
            "promoted ops runbook",
            "dismissed note about refunds",
            "refund retry",
            "refunds",
        ):
            payload = service.search(self.root, query)
            ids = [result["id"] for result in payload["results"]]
            self.assertNotIn("bbbbbbbbbbbb", ids)
            self.assertNotIn("cccccccccccc", ids)

    def test_filters_domain_status_kind_and_limit(self):
        draft = service.search(self.root, "refund retry", status="draft")
        self.assertEqual([r["id"] for r in draft["results"]], ["billing/draft-notes"])
        self.assertEqual(draft["counts"], {"pages": 1, "candidates": 0, "total": 1})
        certified = service.search(self.root, "refund retry", status="certified")
        self.assertEqual([r["id"] for r in certified["results"]], ["billing/refunds"])
        pending = service.search(self.root, "refund retry", status="pending")
        self.assertEqual(
            [r["id"] for r in pending["results"]],
            ["111111111111", "aaaaaaaaaaaa"],
        )
        self.assertEqual(pending["counts"], {"pages": 0, "candidates": 2, "total": 2})
        pending_by_id = {r["id"]: r for r in pending["results"]}
        self.assertEqual(
            pending_by_id["aaaaaaaaaaaa"]["components"]["note_reference"], 0
        )
        only_candidates = service.search(self.root, "refunds", kind="candidate")
        self.assertEqual(
            [r["id"] for r in only_candidates["results"]],
            [
                "eeeeeeeeeeee",
                "aaaaaaaaaaaa",
                "111111111111",
                "222222222222",
            ],
        )
        self.assertEqual(only_candidates["counts"], {"pages": 0, "candidates": 4, "total": 4})
        only_pages = service.search(self.root, "refunds", kind="page")
        self.assertEqual(
            [r["id"] for r in only_pages["results"]],
            ["billing/refunds", "ops/runbook", "billing/draft-notes"],
        )
        self.assertEqual(only_pages["counts"], {"pages": 3, "candidates": 0, "total": 3})
        billing = service.search(self.root, "refunds", domain="billing")
        self.assertEqual(
            [r["id"] for r in billing["results"]],
            [
                "billing/refunds",
                "eeeeeeeeeeee",
                "aaaaaaaaaaaa",
                "billing/draft-notes",
            ],
        )
        self.assertEqual(billing["counts"], {"pages": 2, "candidates": 2, "total": 4})
        self.assertEqual(billing["domain"], "billing")
        ops = service.search(self.root, "restart", domain="ops")
        self.assertEqual(
            [r["id"] for r in ops["results"]], ["ops/needs-review"]
        )
        limited = service.search(self.root, "refund retry", limit=2)
        self.assertEqual(
            [r["id"] for r in limited["results"]],
            ["billing/draft-notes", "aaaaaaaaaaaa"],
        )
        self.assertEqual(limited["counts"], {"pages": 2, "candidates": 3, "total": 5})
        self.assertEqual(limited["limit"], 2)

    def test_matched_page_set_rules_and_filters(self):
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "memory/billing/p.md": support.draft_page(
                    title="Unrelated billing",
                    owner="team",
                    body="billing prose\n",
                ),
                "memory/ops/runbook.md": support.draft_page(
                    title="Opsdeploy runbook",
                    owner="team",
                    body="opsdeploy body\n",
                ),
                ".onto/notes.jsonl": "\n".join(
                    json.dumps(record, ensure_ascii=True)
                    for record in [
                        {
                            "id": "aaaaaaaaaaaa",
                            "kind": "note",
                            "text": "opsdeploy page ref",
                            "page": "ops/runbook",
                            "domain": "billing",
                        },
                        {
                            "id": "bbbbbbbbbbbb",
                            "kind": "note",
                            "text": "opsdeploy domain ref",
                            "domain": "ops",
                        },
                        {
                            "id": "cccccccccccc",
                            "kind": "note",
                            "text": "opsdeploy both ref",
                            "page": "ops/runbook",
                            "domain": "ops",
                        },
                        {
                            "id": "dddddddddddd",
                            "kind": "note",
                            "text": "opsdeploy dangling ref",
                            "page": "ops/missing",
                            "domain": "ghost",
                        },
                        {
                            "id": "eeeeeeeeeeee",
                            "kind": "note",
                            "text": "opsdeploy unmatched ref",
                            "page": "billing/p",
                        },
                    ]
                )
                + "\n",
                ".onto/learned/snippets.jsonl": json.dumps(
                    {
                        "id": "111111111111",
                        "kind": "snippet",
                        "text": "opsdeploy snippet",
                        "source_ref": "src/ops.py:1",
                        "source_kind": "commit",
                        "source_path": "src/ops.py",
                        "source_sha256": "0" * 64,
                        "source_time": 0,
                        "term": "opsdeploy",
                    },
                    ensure_ascii=True,
                )
                + "\n",
            },
        )
        payload = service.search(root, "opsdeploy")
        self.assertEqual(
            payload["counts"], {"pages": 1, "candidates": 6, "total": 7}
        )
        self.assertEqual(
            [result["id"] for result in payload["results"]],
            [
                "aaaaaaaaaaaa",
                "bbbbbbbbbbbb",
                "cccccccccccc",
                "ops/runbook",
                "111111111111",
                "dddddddddddd",
                "eeeeeeeeeeee",
            ],
        )
        by_id = {result["id"]: result for result in payload["results"]}
        self.assertEqual(by_id["ops/runbook"]["score"], 14)
        for candidate_id in ("aaaaaaaaaaaa", "bbbbbbbbbbbb", "cccccccccccc"):
            with self.subTest(candidate_id=candidate_id):
                result = by_id[candidate_id]
                self.assertEqual(result["score"], 16)
                self.assertEqual(result["components"]["tokens"], 6)
                self.assertEqual(result["components"]["note_reference"], 10)
                self.assertGreater(result["score"], by_id["ops/runbook"]["score"])
        for candidate_id in (
            "111111111111",
            "dddddddddddd",
            "eeeeeeeeeeee",
        ):
            with self.subTest(candidate_id=candidate_id):
                result = by_id[candidate_id]
                self.assertEqual(result["score"], 6)
                self.assertEqual(result["components"]["note_reference"], 0)

        filtered = service.search(root, "opsdeploy", domain="billing")
        self.assertEqual(filtered["counts"], {"pages": 0, "candidates": 2, "total": 2})
        self.assertEqual(
            [result["id"] for result in filtered["results"]],
            ["aaaaaaaaaaaa", "eeeeeeeeeeee"],
        )
        for result in filtered["results"]:
            self.assertEqual(result["score"], 6)
            self.assertEqual(result["components"]["note_reference"], 0)

        pending = service.search(root, "opsdeploy", status="pending")
        self.assertEqual(
            pending["counts"], {"pages": 0, "candidates": 6, "total": 6}
        )
        self.assertEqual(
            [result["id"] for result in pending["results"]],
            [
                "111111111111",
                "aaaaaaaaaaaa",
                "bbbbbbbbbbbb",
                "cccccccccccc",
                "dddddddddddd",
                "eeeeeeeeeeee",
            ],
        )
        for result in pending["results"]:
            self.assertEqual(result["score"], 6)
            self.assertEqual(result["components"]["note_reference"], 0)

        by_kind = service.search(root, "opsdeploy", kind="candidate")
        self.assertEqual(
            by_kind["counts"], {"pages": 0, "candidates": 6, "total": 6}
        )
        by_kind_id = {result["id"]: result for result in by_kind["results"]}
        self.assertEqual(by_kind_id["aaaaaaaaaaaa"]["score"], 16)
        self.assertEqual(
            by_kind_id["aaaaaaaaaaaa"]["components"]["note_reference"], 10
        )
        self.assertEqual(
            [result["id"] for result in by_kind["results"]],
            [
                "aaaaaaaaaaaa",
                "bbbbbbbbbbbb",
                "cccccccccccc",
                "111111111111",
                "dddddddddddd",
                "eeeeeeeeeeee",
            ],
        )
        pages_only = service.search(root, "opsdeploy", kind="page")
        self.assertEqual(
            [result["id"] for result in pages_only["results"]], ["ops/runbook"]
        )
        self.assertEqual(
            pages_only["counts"], {"pages": 1, "candidates": 0, "total": 1}
        )
        draft = service.search(root, "opsdeploy", status="draft")
        self.assertEqual(
            [result["id"] for result in draft["results"]], ["ops/runbook"]
        )

    def test_relevance_zero_excluded_and_no_results(self):
        payload = service.search(self.root, "zzzz")
        self.assertEqual(payload["results"], [])
        self.assertEqual(payload["counts"], {"pages": 0, "candidates": 0, "total": 0})
        self.assertEqual(payload["tokens"], ["zzzz"])

    def test_validation_errors(self):
        cases = [
            ("", {}, "search query must not be empty"),
            ("   ", {}, "search query must not be empty"),
            (None, {}, "search query must not be empty"),
            ("x", {"domain": "Bad"}, "invalid domain name: Bad"),
            ("x", {"status": "fresh"}, "invalid status filter: fresh"),
            ("x", {"status": "pending"}, None),
            ("x", {"kind": "note"}, "invalid kind: note"),
            ("x", {"limit": 0}, "limit must be a positive integer"),
            ("x", {"limit": -1}, "limit must be a positive integer"),
            ("x", {"limit": True}, "limit must be a positive integer"),
            ("x", {"limit": 1.5}, "limit must be a positive integer"),
            ("x", {"limit": "20"}, "limit must be a positive integer"),
        ]
        for query, kwargs, message in cases:
            with self.subTest(query=query, kwargs=kwargs):
                if message is None:
                    payload = service.search(self.root, query, **kwargs)
                    self.assertEqual(payload["results"], [])
                    continue
                with self.assertRaises(model.OntoError) as raised:
                    service.search(self.root, query, **kwargs)
                self.assertEqual(raised.exception.category, "cannot-judge")
                self.assertEqual(raised.exception.exit_code, 2)
                self.assertEqual(raised.exception.message, message)
        empty = support.make_temp_dir(self)
        with self.assertRaises(model.OntoError) as raised:
            service.search(empty, "x")
        self.assertEqual(raised.exception.message, "memory/ not found (run onto init)")

    def test_search_warns_on_corrupt_usage_and_is_read_only(self):
        support.write_file(self.root, ".onto/usage.json", "bad\n")
        before = support.snapshot_tree(self.root)
        payload = service.search(self.root, "refund")
        self.assertEqual(payload["warnings"], [usage.CORRUPT_WARNING])
        self.assertEqual(support.snapshot_tree(self.root), before)

    def test_search_tie_breakers_never_beat_tier_or_freshness(self):
        code = "def f():\n    return 1\n"
        old = "def g():\n    return 1\n"
        new = "def g():\n    return 2\n"
        body = (
            "## Facts\n"
            "- alpha beta gamma\n"
            "## Decisions\n"
            "None.\n"
            "## Invariants and traps\n"
            "None.\n"
            "## Open questions\n"
            "None.\n"
        )
        root = support.make_temp_repo(
            self,
            {
                "src/a.py": code,
                "src/ops.py": new,
                "memory/README.md": "readme\n",
                "memory/d/fresh.md": support.certified_page(
                    ["src/a.py#f"], {"src/a.py": code}, body=body, title="Zed"
                ),
                "memory/d/fresh2.md": support.certified_page(
                    ["src/a.py#f"], {"src/a.py": code}, body=body, title="Zed"
                ),
                "memory/d/review.md": support.certified_page(
                    ["src/ops.py#g"], {"src/ops.py": old}, body=body, title="Zed"
                ),
                "memory/d/draft.md": support.draft_page(
                    title="Zed", anchor_texts=["src/a.py#f"], body="alpha beta gamma\n"
                ),
                ".onto/notes.jsonl": (
                    '{"id": "111111111111", "kind": "note", "text": "alpha beta", "created_commit": null}\n'
                ),
                ".onto/usage.json": json.dumps(
                    {
                        "format": 1,
                        "counts": {
                            "d/fresh2": {"included": 0, "helpful": 1, "unhelpful": 0},
                            "d/fresh": {"included": 5, "helpful": 0, "unhelpful": 0},
                            "d/review": {"included": 10, "helpful": 10, "unhelpful": 0},
                            "d/draft": {"included": 10, "helpful": 10, "unhelpful": 0},
                            "111111111111": {"included": 10, "helpful": 10, "unhelpful": 0},
                        },
                    }
                )
                + "\n",
            },
        )
        payload = service.search(root, "alpha beta gamma")
        self.assertEqual(
            [
                (
                    r["id"],
                    r["kind"],
                    r["score"],
                    r["tier"],
                    r["freshness"],
                    r["state"],
                    r["helpful_net"],
                    r["included"],
                )
                for r in payload["results"]
            ],
            [
                ("d/fresh2", "page", 12, 2, 2, "fresh", 1, 0),
                ("d/fresh", "page", 12, 2, 2, "fresh", 0, 5),
                ("d/review", "page", 12, 2, 1, "needs-review", 10, 10),
                ("d/draft", "page", 12, 1, 1, "draft", 10, 10),
                ("111111111111", "candidate", 12, 0, 2, "fresh", 10, 10),
            ],
        )
        self.assertEqual(payload["results"][0]["components"]["body"], 12)
        self.assertEqual(payload["results"][4]["components"]["tokens"], 12)


if __name__ == "__main__":
    unittest.main()
