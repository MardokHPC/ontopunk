"""Inbox service and CLI tests: exact N, categories, ordering and card defaults."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

import support

from ontopunk.core import model, service


def make_inbox_repo(testcase):
    code = "def f():\n    return 1\n"
    changed_code = "def f():\n    return 2\n"
    old_code = "def f():\n    return 0\n"
    files = {
        "src/a.py": changed_code,
        "src/fresh.py": code,
        "memory/README.md": "readme\n",
        "memory/billing/_domain.md": (
            "---\nsteward: billing-team\nscope: Billing rules.\n---\nProse.\n"
        ),
        "memory/billing/fresh.md": support.certified_page(
            ["src/fresh.py#f"], {"src/fresh.py": code}, title="Fresh page"
        ),
        "memory/billing/changed.md": support.certified_page(
            ["src/a.py#f"],
            {"src/a.py": old_code},
            title="Changed page",
            owner="billing-team",
        ),
        "memory/billing/stale.md": support.certified_page(
            ["src/gone.py"], {}, title="Stale page"
        ),
        "memory/alpha/draft.md": support.draft_page(
            title="Draft page", owner="draft-team", anchor_texts=["src/a.py"]
        ),
        ".onto/notes.jsonl": (
            '{"id": "aaaaaaaaaaaa", "kind": "note", "text": "ready note", '
            '"domain": "billing", "anchors": ["src/a.py#f"]}\n'
            '{"id": "bbbbbbbbbbbb", "kind": "note", "text": "legacy note"}\n'
        ),
        ".onto/learned/snippets.jsonl": (
            '{"id": "cccccccccccc", "kind": "snippet", "text": "snippet text", '
            '"source_kind": "doc", "source_path": "docs/guide.md", '
            '"source_ref": "docs/guide.md:1", "source_sha256": "000000000000"}\n'
        ),
    }
    files["docs/guide.md"] = "guide\n"
    return support.make_temp_repo(testcase, files)


class InboxServiceTests(unittest.TestCase):
    def test_exact_n_categories_ordering_and_card_fields(self):
        root = make_inbox_repo(self)
        payload = service.inbox(root)
        self.assertEqual(payload["schema"], "ontopunk.inbox/1")
        self.assertEqual(
            payload["counts"],
            {"proposals": 3, "needs_review": 2, "new_pages": 1, "total": 6},
        )
        sections = payload["sections"]
        self.assertEqual(
            [card["id"] for card in sections["proposals"]],
            ["aaaaaaaaaaaa", "bbbbbbbbbbbb", "cccccccccccc"],
        )
        self.assertEqual(
            [(card["id"], card["state"]) for card in sections["needs_review"]],
            [("billing/stale", "stale"), ("billing/changed", "needs-review")],
        )
        self.assertEqual(
            [card["id"] for card in sections["new_pages"]], ["alpha/draft"]
        )
        self.assertEqual(payload["lint"], [])
        for section in ("proposals", "needs_review", "new_pages"):
            for card in sections[section]:
                for field in ("text", "anchors", "files", "diff"):
                    self.assertIn(field, card)
        fresh_ids = [
            card["id"]
            for section in sections.values()
            for card in section
        ]
        self.assertNotIn("billing/fresh", fresh_ids)

    def test_proposal_defaults_ready_and_missing(self):
        root = make_inbox_repo(self)
        cards = {card["id"]: card for card in service.inbox(root)["sections"]["proposals"]}
        ready = cards["aaaaaaaaaaaa"]
        self.assertEqual(ready["kind"], "note")
        self.assertEqual(ready["domain"], "billing")
        self.assertEqual(ready["anchors"], ["src/a.py#f"])
        self.assertEqual(ready["files"], ["src/a.py"])
        self.assertEqual(ready["diff"], [])
        self.assertEqual(ready["defaults"]["domain"], "billing")
        self.assertEqual(ready["defaults"]["slug"], "aaaaaaaaaaaa")
        self.assertEqual(ready["defaults"]["owner"], "billing-team")
        self.assertEqual(ready["defaults"]["title"], "ready note")
        self.assertEqual(ready["defaults"]["anchors"], ["src/a.py#f"])
        self.assertTrue(ready["defaults"]["ready"])
        self.assertEqual(ready["defaults"]["missing"], [])

        legacy = cards["bbbbbbbbbbbb"]
        self.assertFalse(legacy["defaults"]["ready"])
        self.assertIn("domain is required", legacy["defaults"]["missing"])
        self.assertIn(
            "owner is required (no domain steward)", legacy["defaults"]["missing"]
        )
        self.assertIn("at least one anchor is required", legacy["defaults"]["missing"])
        self.assertIsNone(legacy["defaults"]["domain"])
        self.assertIsNone(legacy["defaults"]["owner"])

        snippet = cards["cccccccccccc"]
        self.assertEqual(snippet["kind"], "snippet")
        self.assertEqual(snippet["files"], ["docs/guide.md"])
        self.assertEqual(snippet["anchors"], [])
        self.assertFalse(snippet["defaults"]["ready"])
        self.assertEqual(snippet["state"], "stale")
        self.assertTrue(snippet["reasons"])

    def test_page_card_fields_anchors_diff_and_defaults(self):
        root = make_inbox_repo(self)
        sections = service.inbox(root)["sections"]
        changed = sections["needs_review"][1]
        self.assertEqual(changed["kind"], "page")
        self.assertEqual(changed["path"], "memory/billing/changed.md")
        self.assertEqual(changed["status"], "certified")
        self.assertEqual(changed["state"], "needs-review")
        self.assertIn("## Facts", changed["text"])
        self.assertEqual(changed["files"], ["src/a.py"])
        self.assertEqual(
            changed["diff"],
            [{"path": "src/a.py", "kind": "none", "text": None}],
        )
        anchor = changed["anchors"][0]
        self.assertEqual(anchor["text"], "src/a.py#f")
        self.assertEqual(anchor["path"], "src/a.py")
        self.assertEqual(anchor["symbol"], "f")
        self.assertEqual(anchor["state"], "changed")
        self.assertTrue(anchor["exists"])
        self.assertEqual(anchor["reasons"], ["anchor-changed src/a.py#f"])
        self.assertEqual(changed["defaults"]["owner"], "billing-team")
        self.assertTrue(changed["defaults"]["ready"])
        self.assertEqual(changed["defaults"]["missing"], [])
        stale = sections["needs_review"][0]
        self.assertFalse(stale["defaults"]["ready"])
        self.assertIn("anchor-missing src/gone.py", stale["defaults"]["missing"])
        draft = sections["new_pages"][0]
        self.assertEqual(draft["state"], "draft")
        self.assertEqual(draft["anchors"][0]["state"], "draft")
        self.assertEqual(draft["defaults"]["owner"], "draft-team")

    def test_inbox_missing_memory_exits_2(self):
        root = support.make_temp_dir(self)
        with self.assertRaises(model.OntoError) as raised:
            service.inbox(root)
        self.assertEqual(raised.exception.category, "cannot-judge")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message, "memory/ not found (run onto init)"
        )

    def test_inbox_is_read_only_and_cli_parity(self):
        root = make_inbox_repo(self)
        before = support.snapshot_tree(root)
        expected = service.inbox(root)
        as_json = support.run_cli(["inbox", "--json"], root)
        self.assertEqual(as_json.code, 0, msg=as_json.err)
        self.assertEqual(as_json.err, "")
        self.assertEqual(json.loads(as_json.out), expected)
        text = support.run_cli(["inbox"], root)
        self.assertEqual(text.code, 0, msg=text.err)
        self.assertIn("inbox: 6 (proposals 3, needs review 2, new pages 1)", text.out)
        self.assertIn("proposals:", text.out)
        self.assertIn("needs review:", text.out)
        self.assertIn("new pages:", text.out)
        self.assertEqual(support.snapshot_tree(root), before)


if __name__ == "__main__":
    unittest.main()
