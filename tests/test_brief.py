"""Brief assembly, ranking integration, budget/truncation, Markdown/JSON snapshots."""

from __future__ import annotations

import json
import os
import unittest
from pathlib import Path

import support

from ontopunk.core import model, service, usage

ZERO_COMPONENTS = {
    "phrase": 0,
    "title": 0,
    "body": 0,
    "anchors": 0,
    "tokens": 0,
    "note_reference": 0,
}

MINI_MARKDOWN = (
    "# ontopunk brief\n"
    "\n"
    "Task: (none)\n"
    "Memory: 2 pages (1 certified, 1 draft, 0 needs-review, 0 stale), 0 pending candidates\n"
    "\n"
    "## Certified memory\n"
    "### billing/refunds \u2014 Refund lifecycle [certified, fresh]\n"
    "Owner: billing-team | Anchors: src/refunds.py#RefundLedger.apply, src/refunds.py#retry_delay\n"
    "## Facts\n"
    "Source: memory/billing/refunds.md:10\n"
    "- Refunds are posted through `RefundLedger.apply`; the ledger is the source of truth.\n"
    "Source: memory/billing/refunds.md:11\n"
    "- Retries wait through `retry_delay`, capped at 60 seconds per attempt.\n"
    "Source: memory/billing/refunds.md:12\n"
    "## Decisions\n"
    "Source: memory/billing/refunds.md:13\n"
    "- A refund is posted exactly once per refund id.\n"
    "Source: memory/billing/refunds.md:14\n"
    "## Invariants and traps\n"
    "Source: memory/billing/refunds.md:15\n"
    "- `RefundLedger.apply` must stay safe to call twice with the same refund id.\n"
    "Source: memory/billing/refunds.md:16\n"
    "## Open questions\n"
    "Source: memory/billing/refunds.md:17\n"
    "- Whether refunds older than 180 days need manual approval (owner: finance).\n"
    "Source: memory/billing/refunds.md:18\n"
    "\n"
    "## Draft memory (not certified)\n"
    "### billing/notes \u2014 Refund retry policy [draft, draft]\n"
    "Owner: billing-team | Anchors: src/refunds.py\n"
    "Retry delays double per attempt and cap at 60 seconds. Confirm this against the queue configuration before certifying.\n"
    "Source: memory/billing/notes.md:7\n"
    "\n"
    "## Learned candidates (unverified)\n"
    "(none)\n"
    "\n"
    "## Omitted (budget)\n"
    "(none)\n"
)

MINI_ITEMS = [
    {
        "id": "billing/refunds",
        "kind": "page",
        "status": "certified",
        "tier": 2,
        "state": "fresh",
        "title": "Refund lifecycle",
        "body": (
            "## Facts\n"
            "- Refunds are posted through `RefundLedger.apply`; the ledger is the source of truth.\n"
            "- Retries wait through `retry_delay`, capped at 60 seconds per attempt.\n"
            "## Decisions\n"
            "- A refund is posted exactly once per refund id.\n"
            "## Invariants and traps\n"
            "- `RefundLedger.apply` must stay safe to call twice with the same refund id.\n"
            "## Open questions\n"
            "- Whether refunds older than 180 days need manual approval (owner: finance)."
        ),
        "source": "memory/billing/refunds.md",
        "anchors": [
            "src/refunds.py#RefundLedger.apply",
            "src/refunds.py#retry_delay",
        ],
        "reasons": [],
        "score": 0,
        "components": dict(ZERO_COMPONENTS),
        "citations": [
            "memory/billing/refunds.md:10",
            "memory/billing/refunds.md:11",
            "memory/billing/refunds.md:12",
            "memory/billing/refunds.md:13",
            "memory/billing/refunds.md:14",
            "memory/billing/refunds.md:15",
            "memory/billing/refunds.md:16",
            "memory/billing/refunds.md:17",
            "memory/billing/refunds.md:18",
        ],
        "unverified": False,
        "truncated": False,
    },
    {
        "id": "billing/notes",
        "kind": "page",
        "status": "draft",
        "tier": 1,
        "state": "draft",
        "title": "Refund retry policy",
        "body": "Retry delays double per attempt and cap at 60 seconds. Confirm this against the queue configuration before certifying.",
        "source": "memory/billing/notes.md",
        "anchors": ["src/refunds.py"],
        "reasons": [],
        "score": 0,
        "components": dict(ZERO_COMPONENTS),
        "citations": ["memory/billing/notes.md:7"],
        "unverified": False,
        "truncated": False,
    },
]

M3_TASK_MARKDOWN = (
    "# ontopunk brief\n"
    "\n"
    "Task: refund retry\n"
    "Memory: 4 pages (3 certified, 1 draft, 1 needs-review, 1 stale), 4 pending candidates\n"
    "\n"
    "## Certified memory\n"
    "### billing/refunds \u2014 Refund lifecycle [certified, fresh]\n"
    "Owner: billing-team | Anchors: src/refunds.py#RefundLedger.apply, src/refunds.py#retry_delay\n"
    "## Facts\n"
    "Source: memory/billing/refunds.md:10\n"
    "- Refunds are posted through `RefundLedger.apply`; the ledger is the source of truth.\n"
    "Source: memory/billing/refunds.md:11\n"
    "## Decisions\n"
    "Source: memory/billing/refunds.md:12\n"
    "- A refund is posted exactly once per refund id.\n"
    "Source: memory/billing/refunds.md:13\n"
    "## Invariants and traps\n"
    "Source: memory/billing/refunds.md:14\n"
    "- `RefundLedger.apply` must stay safe to call twice with the same refund id.\n"
    "Source: memory/billing/refunds.md:15\n"
    "## Open questions\n"
    "Source: memory/billing/refunds.md:16\n"
    "- Whether refunds older than 180 days need manual approval (owner: finance).\n"
    "Source: memory/billing/refunds.md:17\n"
    "\n"
    "## Draft memory (not certified)\n"
    "### billing/draft-notes \u2014 Refund retry policy [draft, draft]\n"
    "Owner: billing-team | Anchors: src/refunds.py\n"
    "Retry delays double per attempt and cap at 60 seconds.\n"
    "Source: memory/billing/draft-notes.md:7\n"
    "\n"
    "## Learned candidates (unverified)\n"
    "- [aaaaaaaaaaaa] Refund retries must never exceed sixty seconds (uncommitted)\n"
    "\n"
    "- [111111111111] Refund retry delay doubles per attempt (src/refunds.py:6)\n"
    "\n"
    "- [eeeeeeeeeeee] Second pending note about refunds (uncommitted)\n"
    "\n"
    "## Omitted (budget)\n"
    "(none)\n"
)

M3_BILLING_MARKDOWN = (
    "# ontopunk brief\n"
    "\n"
    "Task: (none)\n"
    "Memory: 2 pages (1 certified, 1 draft, 0 needs-review, 0 stale), 2 pending candidates\n"
    "\n"
    "## Certified memory\n"
    "### billing/refunds \u2014 Refund lifecycle [certified, fresh]\n"
    "Owner: billing-team | Anchors: src/refunds.py#RefundLedger.apply, src/refunds.py#retry_delay\n"
    "## Facts\n"
    "Source: memory/billing/refunds.md:10\n"
    "- Refunds are posted through `RefundLedger.apply`; the ledger is the source of truth.\n"
    "Source: memory/billing/refunds.md:11\n"
    "## Decisions\n"
    "Source: memory/billing/refunds.md:12\n"
    "- A refund is posted exactly once per refund id.\n"
    "Source: memory/billing/refunds.md:13\n"
    "## Invariants and traps\n"
    "Source: memory/billing/refunds.md:14\n"
    "- `RefundLedger.apply` must stay safe to call twice with the same refund id.\n"
    "Source: memory/billing/refunds.md:15\n"
    "## Open questions\n"
    "Source: memory/billing/refunds.md:16\n"
    "- Whether refunds older than 180 days need manual approval (owner: finance).\n"
    "Source: memory/billing/refunds.md:17\n"
    "\n"
    "## Draft memory (not certified)\n"
    "### billing/draft-notes \u2014 Refund retry policy [draft, draft]\n"
    "Owner: billing-team | Anchors: src/refunds.py\n"
    "Retry delays double per attempt and cap at 60 seconds.\n"
    "Source: memory/billing/draft-notes.md:7\n"
    "\n"
    "## Learned candidates (unverified)\n"
    "- [aaaaaaaaaaaa] Refund retries must never exceed sixty seconds (uncommitted)\n"
    "\n"
    "- [eeeeeeeeeeee] Second pending note about refunds (uncommitted)\n"
    "\n"
    "## Omitted (budget)\n"
    "(none)\n"
)


class BriefSnapshotTests(unittest.TestCase):
    def test_examples_mini_snapshot(self):
        mini = support.copy_examples_mini(self)
        payload = service.brief(mini)
        self.assertEqual(
            payload,
            {
                "schema": "ontopunk.brief/1",
                "task": None,
                "domain": None,
                "max_chars": 6000,
                "counts": {
                    "pages": 2,
                    "certified": 1,
                    "draft": 1,
                    "needs_review": 0,
                    "stale": 0,
                    "candidates": 0,
                },
                "markdown": MINI_MARKDOWN,
                "items": MINI_ITEMS,
                "omitted": [],
                "warnings": [],
                "lint_errors": 0,
            },
        )

    def test_m3_repo_no_task_snapshot_fields(self):
        root = support.make_m3_repo(self)
        payload = service.brief(root)
        self.assertEqual(
            payload["counts"],
            {
                "pages": 4,
                "certified": 3,
                "draft": 1,
                "needs_review": 1,
                "stale": 1,
                "candidates": 4,
            },
        )
        self.assertEqual(
            [
                (
                    item["id"],
                    item["kind"],
                    item["status"],
                    item["tier"],
                    item["state"],
                    item["score"],
                    item["unverified"],
                    item["truncated"],
                )
                for item in payload["items"]
            ],
            [
                ("billing/refunds", "page", "certified", 2, "fresh", 0, False, False),
                ("ops/needs-review", "page", "certified", 2, "needs-review", 0, False, False),
                ("ops/runbook", "page", "certified", 2, "stale", 0, False, False),
                ("billing/draft-notes", "page", "draft", 1, "draft", 0, False, False),
                ("111111111111", "candidate", "pending", 0, "fresh", 0, True, False),
                ("aaaaaaaaaaaa", "candidate", "pending", 0, "fresh", 0, True, False),
                ("eeeeeeeeeeee", "candidate", "pending", 0, "fresh", 0, True, False),
            ],
        )
        candidate = payload["items"][4]
        self.assertEqual(
            candidate,
            {
                "id": "111111111111",
                "kind": "candidate",
                "status": "pending",
                "tier": 0,
                "state": "fresh",
                "title": "Refund retry delay doubles per attempt",
                "body": "Refund retry delay doubles per attempt",
                "source": "src/refunds.py:6",
                "anchors": [],
                "reasons": [],
                "score": 0,
                "components": dict(ZERO_COMPONENTS),
                "citations": [],
                "unverified": True,
                "truncated": False,
            },
        )
        needs_review = payload["items"][1]
        self.assertEqual(
            needs_review["reasons"], ["anchor-changed src/ops.py#restart"]
        )
        self.assertEqual(
            payload["items"][2]["reasons"], ["anchor-missing src/missing.py"]
        )
        self.assertEqual(
            payload["items"][0]["citations"],
            ["memory/billing/refunds.md:%d" % line for line in range(10, 18)],
        )
        markdown = payload["markdown"]
        self.assertIn(
            "### ops/needs-review \u2014 Ops restart [certified, needs-review]\n",
            markdown,
        )
        self.assertIn(
            "Warning: anchor-changed src/ops.py#restart\n", markdown
        )
        self.assertIn("Warning: anchor-missing src/missing.py\n", markdown)
        self.assertNotIn("222222222222", markdown)
        self.assertNotIn("bbbbbbbbbbbb", markdown)
        self.assertNotIn("cccccccccccc", markdown)
        self.assertIn(
            "- [111111111111] Refund retry delay doubles per attempt (src/refunds.py:6)\n",
            markdown,
        )
        self.assertIn(
            "- [aaaaaaaaaaaa] Refund retries must never exceed sixty seconds (uncommitted)\n",
            markdown,
        )
        self.assertIn(
            "- [eeeeeeeeeeee] Second pending note about refunds (uncommitted)\n",
            markdown,
        )
        self.assertTrue(markdown.endswith("## Omitted (budget)\n(none)\n"))

    def test_m3_task_markdown_and_ranking_snapshot(self):
        root = support.make_m3_repo(self)
        payload = service.brief(root, task="  refund   retry ")
        self.assertEqual(payload["task"], "refund retry")
        self.assertEqual(payload["markdown"], M3_TASK_MARKDOWN)
        self.assertEqual(
            [
                (item["id"], item["score"], item["components"], item["tier"], item["state"])
                for item in payload["items"]
            ],
            [
                (
                    "billing/draft-notes",
                    24,
                    {"phrase": 0, "title": 20, "body": 4, "anchors": 0, "tokens": 0, "note_reference": 0},
                    1,
                    "draft",
                ),
                (
                    "billing/refunds",
                    14,
                    {"phrase": 0, "title": 10, "body": 4, "anchors": 0, "tokens": 0, "note_reference": 0},
                    2,
                    "fresh",
                ),
                (
                    "aaaaaaaaaaaa",
                    16,
                    {"phrase": 0, "title": 0, "body": 0, "anchors": 0, "tokens": 6, "note_reference": 10},
                    0,
                    "fresh",
                ),
                (
                    "111111111111",
                    12,
                    {"phrase": 0, "title": 0, "body": 0, "anchors": 0, "tokens": 12, "note_reference": 0},
                    0,
                    "fresh",
                ),
                (
                    "eeeeeeeeeeee",
                    10,
                    {"phrase": 0, "title": 0, "body": 0, "anchors": 0, "tokens": 0, "note_reference": 10},
                    0,
                    "fresh",
                ),
            ],
        )
        ids = [item["id"] for item in payload["items"]]
        self.assertLess(ids.index("billing/refunds"), ids.index("aaaaaaaaaaaa"))
        self.assertGreater(
            payload["items"][ids.index("aaaaaaaaaaaa")]["score"],
            payload["items"][ids.index("billing/refunds")]["score"],
        )
        self.assertLess(
            payload["markdown"].index("### billing/refunds"),
            payload["markdown"].index("- [aaaaaaaaaaaa]"),
        )
        self.assertEqual(payload["omitted"], [])
        self.assertEqual(payload["counts"], {
            "pages": 4,
            "certified": 3,
            "draft": 1,
            "needs_review": 1,
            "stale": 1,
            "candidates": 4,
        })

    def test_m3_phrase_and_note_reference_snapshot(self):
        root = support.make_m3_repo(self)
        payload = service.brief(root, task="billing/refunds")
        self.assertEqual(payload["task"], "billing/refunds")
        self.assertEqual(
            [(item["id"], item["score"], item["components"]) for item in payload["items"]],
            [
                (
                    "billing/refunds",
                    46,
                    {"phrase": 20, "title": 20, "body": 4, "anchors": 2, "tokens": 0, "note_reference": 0},
                ),
                (
                    "billing/draft-notes",
                    12,
                    {"phrase": 0, "title": 10, "body": 0, "anchors": 2, "tokens": 0, "note_reference": 0},
                ),
                (
                    "ops/runbook",
                    2,
                    {"phrase": 0, "title": 0, "body": 0, "anchors": 2, "tokens": 0, "note_reference": 0},
                ),
                (
                    "eeeeeeeeeeee",
                    16,
                    {"phrase": 0, "title": 0, "body": 0, "anchors": 0, "tokens": 6, "note_reference": 10},
                ),
                (
                    "aaaaaaaaaaaa",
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

    def test_domain_filter_snapshot(self):
        root = support.make_m3_repo(self)
        payload = service.brief(root, domain="billing")
        self.assertEqual(payload["domain"], "billing")
        self.assertEqual(
            payload["counts"],
            {
                "pages": 2,
                "certified": 1,
                "draft": 1,
                "needs_review": 0,
                "stale": 0,
                "candidates": 2,
            },
        )
        self.assertEqual(payload["markdown"], M3_BILLING_MARKDOWN)
        ops = service.brief(root, domain="ops")
        self.assertEqual(
            ops["counts"],
            {
                "pages": 2,
                "certified": 2,
                "draft": 0,
                "needs_review": 1,
                "stale": 1,
                "candidates": 0,
            },
        )
        self.assertEqual(
            [item["id"] for item in ops["items"]],
            ["ops/needs-review", "ops/runbook"],
        )
        self.assertIn("(none)", ops["markdown"])
        nope = service.brief(root, domain="nope")
        self.assertEqual(nope["counts"]["pages"], 0)
        self.assertEqual(nope["items"], [])
        self.assertIn("Memory: 0 pages (0 certified, 0 draft, 0 needs-review, 0 stale), 0 pending candidates", nope["markdown"])
        with self.assertRaises(model.OntoError) as raised:
            service.brief(root, domain="Bad")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(raised.exception.message, "invalid domain name: Bad")


class BriefEligibilityTests(unittest.TestCase):
    def test_stale_promoted_dismissed_excluded(self):
        root = support.make_m3_repo(self)
        payload = service.brief(root)
        ids = [item["id"] for item in payload["items"]]
        self.assertNotIn("222222222222", ids)
        self.assertNotIn("bbbbbbbbbbbb", ids)
        self.assertNotIn("cccccccccccc", ids)
        self.assertEqual(payload["counts"]["candidates"], 4)

    def test_verbatim_duplicate_of_modeled_bullet_skipped(self):
        root = support.make_m3_repo(self)
        notes_path = Path(root) / ".onto" / "notes.jsonl"
        duplicate = {
            "id": "333333333333",
            "kind": "note",
            "text": "Refunds are posted through `RefundLedger.apply`; the ledger is the source of truth.",
            "domain": "billing",
            "created_commit": None,
        }
        with open(str(notes_path), "ab") as handle:
            handle.write((json.dumps(duplicate, ensure_ascii=True) + "\n").encode("utf-8"))
        payload = service.brief(root)
        self.assertEqual(payload["counts"]["candidates"], 5)
        self.assertEqual(
            [item["id"] for item in payload["items"] if item["kind"] == "candidate"],
            ["111111111111", "aaaaaaaaaaaa", "eeeeeeeeeeee"],
        )
        self.assertNotIn("333333333333", payload["markdown"])
        self.assertEqual(payload["omitted"], [])

    def test_candidate_cap_five_after_dedupe(self):
        notes = []
        for index in range(1, 7):
            notes.append(
                json.dumps(
                    {
                        "id": "30000000000%d" % index,
                        "kind": "note",
                        "text": "unique candidate text number %d" % index,
                        "domain": "d",
                        "created_commit": None,
                    },
                    ensure_ascii=True,
                )
            )
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                ".onto/notes.jsonl": "\n".join(notes) + "\n",
            },
        )
        payload = service.brief(root)
        self.assertEqual(payload["counts"]["candidates"], 6)
        self.assertEqual(
            [item["id"] for item in payload["items"]],
            [
                "300000000001",
                "300000000002",
                "300000000003",
                "300000000004",
                "300000000005",
            ],
        )
        self.assertEqual(payload["omitted"], [])

    def test_relevance_zero_excluded_with_task(self):
        root = support.make_m3_repo(self)
        payload = service.brief(root, task="zzzz")
        self.assertEqual(payload["items"], [])
        self.assertEqual(payload["omitted"], [])
        self.assertEqual(payload["counts"]["candidates"], 4)

    def test_without_task_all_fresh_candidates_eligible_pages_first_cap_five(self):
        notes = [
            {
                "id": "30000000000%d" % index,
                "kind": "note",
                "text": "Pending note %d" % index,
                "created_commit": None,
            }
            for index in range(1, 5)
        ]
        snippets = [
            {
                "id": "40000000000%d" % index,
                "kind": "snippet",
                "text": "Fresh snippet %d" % index,
                "source_ref": "src/ops.py:%d" % index,
                "source_kind": "commit",
                "source_path": "src/ops.py",
                "source_sha256": "0" * 64,
                "source_time": 0,
                "term": "snippet",
            }
            for index in range(1, 3)
        ]
        stale = {
            "id": "500000000001",
            "kind": "snippet",
            "text": "Stale snippet",
            "source_ref": "docs/missing.md:1",
            "source_kind": "doc",
            "source_path": "docs/missing.md",
            "source_sha256": "0" * 64,
            "source_time": 0,
            "term": "stale",
        }
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "memory/d/p.md": support.draft_page(
                    title="Page first", owner="team", body="Page body.\n"
                ),
                ".onto/notes.jsonl": "\n".join(
                    json.dumps(record, ensure_ascii=True) for record in notes
                )
                + "\n",
                ".onto/learned/snippets.jsonl": "\n".join(
                    json.dumps(record, ensure_ascii=True)
                    for record in snippets + [stale]
                )
                + "\n",
            },
        )
        payload = service.brief(root)
        self.assertIsNone(payload["task"])
        self.assertEqual(
            [item["id"] for item in payload["items"]],
            [
                "d/p",
                "300000000001",
                "300000000002",
                "300000000003",
                "300000000004",
                "400000000001",
            ],
        )
        for item in payload["items"]:
            self.assertEqual(item["score"], 0)
            self.assertEqual(item["components"], ZERO_COMPONENTS)
        self.assertEqual(payload["omitted"], [])
        self.assertEqual(payload["counts"]["candidates"], 7)
        self.assertNotIn("400000000002", payload["markdown"])
        self.assertNotIn("500000000001", payload["markdown"])

    def test_note_reference_matched_pages_in_brief(self):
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
                            "text": "opsdeploy page reference",
                            "page": "ops/runbook",
                            "domain": "billing",
                        },
                        {
                            "id": "bbbbbbbbbbbb",
                            "kind": "note",
                            "text": "opsdeploy dangling reference",
                            "page": "ops/missing",
                            "domain": "ghost",
                        },
                        {
                            "id": "cccccccccccc",
                            "kind": "note",
                            "text": "opsdeploy unmatched reference",
                            "page": "billing/p",
                        },
                        {
                            "id": "dddddddddddd",
                            "kind": "note",
                            "text": "opsdeploy domain reference",
                            "domain": "ops",
                        },
                        {
                            "id": "eeeeeeeeeeee",
                            "kind": "note",
                            "text": "opsdeploy both reference",
                            "page": "ops/runbook",
                            "domain": "ops",
                        },
                    ]
                )
                + "\n",
            },
        )
        payload = service.brief(root, task="opsdeploy")
        self.assertEqual(
            [item["id"] for item in payload["items"]],
            [
                "ops/runbook",
                "aaaaaaaaaaaa",
                "dddddddddddd",
                "eeeeeeeeeeee",
                "bbbbbbbbbbbb",
                "cccccccccccc",
            ],
        )
        by_id = {item["id"]: item for item in payload["items"]}
        self.assertEqual(by_id["ops/runbook"]["score"], 14)
        for candidate_id in ("aaaaaaaaaaaa", "dddddddddddd", "eeeeeeeeeeee"):
            with self.subTest(candidate_id=candidate_id):
                item = by_id[candidate_id]
                self.assertEqual(item["score"], 16)
                self.assertEqual(item["components"]["tokens"], 6)
                self.assertEqual(item["components"]["note_reference"], 10)
                self.assertGreater(item["score"], by_id["ops/runbook"]["score"])
        for candidate_id in ("bbbbbbbbbbbb", "cccccccccccc"):
            with self.subTest(candidate_id=candidate_id):
                item = by_id[candidate_id]
                self.assertEqual(item["score"], 6)
                self.assertEqual(item["components"]["note_reference"], 0)
        self.assertLess(
            payload["markdown"].index("### ops/runbook"),
            payload["markdown"].index("- [aaaaaaaaaaaa]"),
        )

        filtered = service.brief(root, task="opsdeploy", domain="billing")
        self.assertEqual(
            [item["id"] for item in filtered["items"]],
            ["aaaaaaaaaaaa", "cccccccccccc"],
        )
        for item in filtered["items"]:
            self.assertEqual(item["score"], 6)
            self.assertEqual(item["components"]["note_reference"], 0)

    def test_blank_task_is_no_task(self):
        root = support.make_m3_repo(self)
        baseline = service.brief(root)
        blank = service.brief(root, task="   \n\t ")
        self.assertIsNone(blank["task"])
        self.assertEqual(blank, baseline)


class BriefBudgetTests(unittest.TestCase):
    def setUp(self):
        self.root = support.make_m3_repo(self)

    def test_omitted_items_and_budget_bound(self):
        payload = service.brief(self.root, max_chars=1600)
        self.assertLessEqual(len(payload["markdown"]), 1600)
        self.assertEqual(
            [item["id"] for item in payload["items"]],
            [
                "billing/refunds",
                "billing/draft-notes",
                "111111111111",
                "aaaaaaaaaaaa",
                "eeeeeeeeeeee",
            ],
        )
        self.assertEqual(
            payload["omitted"],
            [
                {"id": "ops/needs-review", "reason": "budget"},
                {"id": "ops/runbook", "reason": "budget"},
            ],
        )
        self.assertIn("- ops/needs-review [needs-review]\n", payload["markdown"])
        self.assertIn("- ops/runbook [stale]\n", payload["markdown"])
        self.assertNotIn("### ops/needs-review", payload["markdown"])

    def test_oversized_item_truncated_at_line_boundary(self):
        payload = service.brief(self.root, max_chars=900)
        self.assertLessEqual(len(payload["markdown"]), 900)
        self.assertEqual(len(payload["items"]), 1)
        item = payload["items"][0]
        self.assertEqual(item["id"], "billing/refunds")
        self.assertTrue(item["truncated"])
        self.assertEqual(len(item["citations"]), 8)
        self.assertIn("[truncated]\n", payload["markdown"])
        self.assertIn("### billing/refunds", payload["markdown"])
        self.assertNotIn("### ops/needs-review", payload["markdown"])
        self.assertEqual(
            [entry["id"] for entry in payload["omitted"]],
            [
                "ops/needs-review",
                "ops/runbook",
                "billing/draft-notes",
                "111111111111",
                "aaaaaaaaaaaa",
                "eeeeeeeeeeee",
            ],
        )

    def test_budget_1200_keeps_only_first_item(self):
        payload = service.brief(self.root, max_chars=1200)
        self.assertLessEqual(len(payload["markdown"]), 1200)
        self.assertEqual([item["id"] for item in payload["items"]], ["billing/refunds"])
        self.assertEqual(len(payload["omitted"]), 6)

    def test_tiny_budget_keeps_header_counts_sections_and_omitted(self):
        payload = service.brief(self.root, max_chars=100)
        self.assertEqual(payload["items"], [])
        self.assertEqual(len(payload["omitted"]), 7)
        markdown = payload["markdown"]
        self.assertTrue(markdown.startswith("# ontopunk brief\n\nTask: (none)\nMemory: 4 pages"))
        for heading in (
            "## Certified memory",
            "## Draft memory (not certified)",
            "## Learned candidates (unverified)",
            "## Omitted (budget)",
        ):
            self.assertIn(heading, markdown)
        self.assertIn("- billing/refunds [fresh]\n", markdown)
        self.assertIn("- ops/runbook [stale]\n", markdown)
        self.assertGreater(len(markdown), 100)

    def test_first_fit_includes_later_small_item_after_big_omitted(self):
        big_lines = [
            "Big fact line %02d with enough words." % index
            for index in range(1, 16)
        ]
        small_lines = ["Small fact line."]
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "memory/d/big.md": support.draft_page(
                    title="Big page",
                    owner="team",
                    body="\n".join(big_lines) + "\n",
                ),
                "memory/d/small.md": support.draft_page(
                    title="Small page",
                    owner="team",
                    body="\n".join(small_lines) + "\n",
                ),
            },
        )

        def block(page_id, title, lines):
            result = [
                "### %s — %s [draft, draft]" % (page_id, title),
                "Owner: team | Anchors: none",
            ]
            for offset, text in enumerate(lines):
                result.append(text)
                result.append(
                    "Source: memory/%s.md:%d" % (page_id, 7 + offset)
                )
            return "\n".join(result)

        big_block = block("d/big", "Big page", big_lines)
        small_block = block("d/small", "Small page", small_lines)
        full = service.brief(root, max_chars=100000)
        self.assertEqual(full["omitted"], [])
        self.assertEqual(
            [item["id"] for item in full["items"]], ["d/big", "d/small"]
        )
        self.assertIn(big_block, full["markdown"])
        self.assertIn(small_block, full["markdown"])
        alone_big = len(full["markdown"]) - len(small_block) - 2
        payload = service.brief(root, max_chars=alone_big)
        self.assertLessEqual(len(payload["markdown"]), alone_big)
        self.assertEqual(
            [item["id"] for item in payload["items"]], ["d/small"]
        )
        self.assertEqual(
            payload["omitted"], [{"id": "d/big", "reason": "budget"}]
        )
        self.assertIn(small_block, payload["markdown"])
        self.assertNotIn("### d/big", payload["markdown"])
        self.assertIn("- d/big [draft]\n", payload["markdown"])

    def test_oversized_candidate_stays_omitted(self):
        long_text = "refund " + " ".join(
            "word%02d" % index for index in range(30)
        )
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                ".onto/notes.jsonl": json.dumps(
                    {
                        "id": "aaaaaaaaaaaa",
                        "kind": "note",
                        "text": long_text,
                        "domain": "d",
                        "created_commit": None,
                    },
                    ensure_ascii=True,
                )
                + "\n",
            },
        )
        included = service.brief(root, max_chars=100000)
        self.assertEqual(
            [item["id"] for item in included["items"]], ["aaaaaaaaaaaa"]
        )
        payload = service.brief(root, max_chars=300)
        self.assertEqual(payload["items"], [])
        self.assertEqual(
            payload["omitted"], [{"id": "aaaaaaaaaaaa", "reason": "budget"}]
        )
        self.assertIn("- aaaaaaaaaaaa [fresh]\n", payload["markdown"])
        self.assertNotIn("[truncated]", payload["markdown"])

    def test_budget_validation(self):
        for value in (0, -5, True, "6000", 1.5, None):
            with self.subTest(value=value):
                with self.assertRaises(model.OntoError) as raised:
                    service.brief(self.root, max_chars=value)
                self.assertEqual(raised.exception.exit_code, 2)
                self.assertEqual(
                    raised.exception.message, "max_chars must be a positive integer"
                )
        with self.assertRaises(model.OntoError) as raised:
            service.brief(self.root, task=123)
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(raised.exception.message, "task must be a string")


class BriefUsageTests(unittest.TestCase):
    def _tie_repo(self):
        code = "def f():\n    return 1\n"
        files = {
            "src/a.py": code,
            "memory/README.md": "readme\n",
            "memory/d/a.md": support.certified_page(
                ["src/a.py#f"], {"src/a.py": code}, title="Same", owner="team"
            ),
            "memory/d/b.md": support.certified_page(
                ["src/a.py#f"], {"src/a.py": code}, title="Same", owner="team"
            ),
            "memory/d/draft.md": support.draft_page(
                title="Same", owner="team", anchor_texts=["src/a.py"]
            ),
        }
        return support.make_temp_repo(self, files)

    def test_feedback_and_usage_break_ties_only_within_tier_and_freshness(self):
        root = self._tie_repo()
        support.write_file(
            root,
            ".onto/usage.json",
            json.dumps(
                {
                    "format": 1,
                    "counts": {
                        "d/a": {"included": 1, "helpful": 0, "unhelpful": 0},
                        "d/b": {"included": 0, "helpful": 1, "unhelpful": 0},
                        "d/draft": {"included": 10, "helpful": 10, "unhelpful": 0},
                    },
                }
            )
            + "\n",
        )
        payload = service.brief(root)
        self.assertEqual(
            [item["id"] for item in payload["items"]],
            ["d/b", "d/a", "d/draft"],
        )
        support.write_file(
            root,
            ".onto/usage.json",
            json.dumps(
                {
                    "format": 1,
                    "counts": {
                        "d/a": {"included": 1, "helpful": 0, "unhelpful": 0},
                        "d/b": {"included": 5, "helpful": 0, "unhelpful": 0},
                    },
                }
            )
            + "\n",
        )
        payload = service.brief(root)
        self.assertEqual(
            [item["id"] for item in payload["items"]],
            ["d/b", "d/a", "d/draft"],
        )
        payload = service.brief(root, domain="d")
        self.assertEqual(payload["task"], None)

    def test_freshness_beats_feedback_within_tier(self):
        code = "def f():\n    return 1\n"
        old = "def g():\n    return 1\n"
        new = "def g():\n    return 2\n"
        root = support.make_temp_repo(
            self,
            {
                "src/a.py": code,
                "src/ops.py": new,
                "memory/README.md": "readme\n",
                "memory/d/fresh.md": support.certified_page(
                    ["src/a.py#f"], {"src/a.py": code}, title="Same", owner="team"
                ),
                "memory/d/changed.md": support.certified_page(
                    ["src/ops.py#g"], {"src/ops.py": old}, title="Same", owner="team"
                ),
            },
        )
        support.write_file(
            root,
            ".onto/usage.json",
            json.dumps(
                {
                    "format": 1,
                    "counts": {
                        "d/changed": {"included": 9, "helpful": 9, "unhelpful": 0}
                    },
                }
            )
            + "\n",
        )
        payload = service.brief(root)
        self.assertEqual(
            [item["id"] for item in payload["items"]], ["d/fresh", "d/changed"]
        )
        self.assertEqual(payload["items"][0]["score"], payload["items"][1]["score"])

    def test_candidate_tie_breakers_with_usage(self):
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                ".onto/notes.jsonl": (
                    '{"id": "aaaaaaaaaaaa", "kind": "note", "text": "alpha candidate", "domain": "d"}\n'
                    '{"id": "bbbbbbbbbbbb", "kind": "note", "text": "beta candidate", "domain": "d"}\n'
                ),
            },
        )
        baseline = service.brief(root)
        self.assertEqual(
            [item["id"] for item in baseline["items"]],
            ["aaaaaaaaaaaa", "bbbbbbbbbbbb"],
        )
        support.write_file(
            root,
            ".onto/usage.json",
            json.dumps(
                {
                    "format": 1,
                    "counts": {
                        "bbbbbbbbbbbb": {"included": 0, "helpful": 1, "unhelpful": 0}
                    },
                }
            )
            + "\n",
        )
        helped = service.brief(root)
        self.assertEqual(
            [item["id"] for item in helped["items"]],
            ["bbbbbbbbbbbb", "aaaaaaaaaaaa"],
        )
        support.write_file(
            root,
            ".onto/usage.json",
            json.dumps(
                {
                    "format": 1,
                    "counts": {
                        "bbbbbbbbbbbb": {"included": 2, "helpful": 0, "unhelpful": 0}
                    },
                }
            )
            + "\n",
        )
        included = service.brief(root)
        self.assertEqual(
            [item["id"] for item in included["items"]],
            ["bbbbbbbbbbbb", "aaaaaaaaaaaa"],
        )

    def test_brief_is_pure_and_reports_corrupt_usage(self):
        root = support.make_m3_repo(self)
        support.write_file(
            root,
            ".onto/usage.json",
            json.dumps(
                {
                    "format": 1,
                    "counts": {"billing/refunds": {"included": 2, "helpful": 1, "unhelpful": 0}},
                }
            )
            + "\n",
        )
        before = support.snapshot_tree(root)
        payload = service.brief(root, task="refund retry")
        self.assertEqual(support.snapshot_tree(root), before)
        self.assertEqual(payload["warnings"], [])
        support.write_file(root, ".onto/usage.json", "corrupt\n")
        before = support.snapshot_tree(root)
        corrupt = service.brief(root)
        self.assertEqual(
            corrupt["warnings"], ["corrupt .onto/usage.json: treated as empty"]
        )
        self.assertEqual(support.snapshot_tree(root), before)
        self.assertEqual(
            (Path(root) / ".onto" / "usage.json").read_bytes(), b"corrupt\n"
        )
        self.assertEqual(
            [item["id"] for item in corrupt["items"] if item["kind"] == "candidate"],
            ["111111111111", "aaaaaaaaaaaa", "eeeeeeeeeeee"],
        )

    def test_brief_counts_lint_errors_without_failing(self):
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
        self.assertEqual(payload["items"][0]["id"], "d/p")
        self.assertIn("### d/p \u2014 T [draft, draft]", payload["markdown"])

    def test_brief_requires_memory(self):
        empty = support.make_temp_dir(self)
        with self.assertRaises(model.OntoError) as raised:
            service.brief(empty)
        self.assertEqual(raised.exception.message, "memory/ not found (run onto init)")


if __name__ == "__main__":
    unittest.main()
