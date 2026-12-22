"""Tests for committed UI fixtures exported from core service envelopes."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

import support
import export_ui_fixtures

EXPECTED_SCHEMAS = {
    "mini-review.json": "ontopunk.review/1",
    "mini-inbox.json": "ontopunk.inbox/1",
    "mini-page.json": "ontopunk.page/1",
    "mini-candidates.json": "ontopunk.candidates/1",
    "mini-graph.json": "ontopunk.graph/1",
    "mini-brief.json": "ontopunk.brief/1",
    "mini-search.json": "ontopunk.search/1",
    "mini-check.json": "ontopunk.check/2",
    "bench-review.json": "ontopunk.review/1",
    "bench-inbox.json": "ontopunk.inbox/1",
    "bench-page.json": "ontopunk.page/1",
    "bench-candidates.json": "ontopunk.candidates/1",
    "bench-graph.json": "ontopunk.graph/1",
    "bench-brief.json": "ontopunk.brief/1",
    "bench-search.json": "ontopunk.search/1",
    "bench-check.json": "ontopunk.check/2",
    "error-exit1.json": "ontopunk.error/1",
    "error-exit2.json": "ontopunk.error/1",
}
FIXTURES_DIR = support.ROOT / "ui" / "src" / "fixtures"


class UiFixturesTests(unittest.TestCase):
    def test_fixture_names_are_fixed(self):
        self.assertEqual(
            list(export_ui_fixtures.FIXTURE_NAMES), list(EXPECTED_SCHEMAS.keys())
        )
        self.assertEqual(len(export_ui_fixtures.FIXTURE_NAMES), 18)

    def test_committed_fixtures_match_regeneration(self):
        mini_before = support.snapshot_tree(str(support.ROOT / "examples" / "mini"))
        bench_before = support.snapshot_tree(
            str(support.ROOT / "examples" / "bench-repo")
        )
        temp_dir = Path(support.make_temp_dir(self))
        generated_dir = temp_dir / "fixtures"
        names = export_ui_fixtures.write_fixtures(generated_dir)
        self.assertEqual(names, list(export_ui_fixtures.FIXTURE_NAMES))
        self.assertTrue(FIXTURES_DIR.is_dir())
        for name in export_ui_fixtures.FIXTURE_NAMES:
            with self.subTest(fixture=name):
                generated = (generated_dir / name).read_bytes()
                committed_path = FIXTURES_DIR / name
                self.assertTrue(committed_path.is_file(), name)
                committed = committed_path.read_bytes()
                self.assertEqual(committed, generated, name)
                self.assertTrue(committed.endswith(b"\n"), name)
                self.assertNotIn(b"\r\n", committed, name)
        second_dir = temp_dir / "fixtures-again"
        export_ui_fixtures.write_fixtures(second_dir)
        for name in export_ui_fixtures.FIXTURE_NAMES:
            self.assertEqual(
                (second_dir / name).read_bytes(),
                (generated_dir / name).read_bytes(),
                name,
            )
        self.assertEqual(
            support.snapshot_tree(str(support.ROOT / "examples" / "mini")),
            mini_before,
        )
        self.assertEqual(
            support.snapshot_tree(str(support.ROOT / "examples" / "bench-repo")),
            bench_before,
        )

    def test_fixture_payloads_and_parameters(self):
        payloads = {}
        for name in export_ui_fixtures.FIXTURE_NAMES:
            path = FIXTURES_DIR / name
            self.assertTrue(path.is_file(), name)
            text = path.read_text(encoding="utf-8")
            self.assertNotIn(str(support.ROOT), text)
            self.assertNotIn(str(support.ROOT).replace("\\", "/"), text)
            payload = json.loads(text)
            self.assertIsInstance(payload, dict, name)
            self.assertEqual(payload.get("schema"), EXPECTED_SCHEMAS[name], name)
            payloads[name] = payload
        self.assertEqual(payloads["mini-page.json"]["id"], "billing/refunds")
        self.assertEqual(payloads["bench-page.json"]["id"], "deploy/runbook")
        self.assertEqual(payloads["mini-brief.json"]["task"], "refund retry delay")
        self.assertEqual(
            payloads["bench-brief.json"]["task"], "refund posting idempotency"
        )
        self.assertEqual(payloads["mini-search.json"]["query"], "refund")
        self.assertEqual(payloads["bench-search.json"]["query"], "refund")
        self.assertTrue(payloads["mini-check.json"]["ok"])
        self.assertEqual(payloads["mini-check.json"]["lint"], [])
        self.assertTrue(payloads["bench-check.json"]["ok"])
        self.assertEqual(payloads["bench-check.json"]["lint"], [])
        self.assertTrue(payloads["bench-check.json"]["info"])
        for name in ("mini-inbox.json", "bench-inbox.json"):
            inbox = payloads[name]
            counts = inbox["counts"]
            self.assertEqual(
                counts["total"],
                counts["proposals"] + counts["needs_review"] + counts["new_pages"],
                name,
            )
            self.assertEqual(counts["total"], len(inbox["sections"]["proposals"])
                             + len(inbox["sections"]["needs_review"])
                             + len(inbox["sections"]["new_pages"]))
            for section in ("proposals", "needs_review", "new_pages"):
                for card in inbox["sections"][section]:
                    for field in ("text", "anchors", "files", "diff"):
                        self.assertIn(field, card, name)
        self.assertEqual(payloads["mini-review.json"]["counts"]["pages"], 2)
        self.assertEqual(payloads["bench-review.json"]["counts"]["pages"], 6)
        exit1 = payloads["error-exit1.json"]
        self.assertEqual(exit1["category"], "violation")
        self.assertEqual(exit1["exit_code"], 1)
        self.assertTrue(exit1["message"])
        exit2 = payloads["error-exit2.json"]
        self.assertEqual(exit2["category"], "cannot-judge")
        self.assertEqual(exit2["exit_code"], 2)
        self.assertTrue(exit2["message"])


if __name__ == "__main__":
    unittest.main()
