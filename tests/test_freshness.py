"""Unit tests for freshness states and reasons (core.freshness)."""

from __future__ import annotations

import os
import unittest

import support

from ontopunk.core import freshness, store

CODE = "def helper():\n    return 1\n\nclass Calc:\n    def add(self, a, b):\n        return a + b\n"
CODE_V2 = CODE.replace("return 1", "return 2")
OTHER_CODE = "def other():\n    return 3\n"


class FreshnessTests(unittest.TestCase):
    def load(self, files):
        root = support.make_temp_repo(self, files)
        return store.load_memory(root)

    def state_of(self, files, page_id="d/p"):
        scan = self.load(files)
        for page in scan.pages:
            if page.id == page_id:
                return freshness.compute_state(page, scan.snapshot)
        raise AssertionError("page not found: " + page_id)

    def test_fresh_page(self):
        files = {"src/calc.py": CODE}
        page = support.certified_page(
            ["src/calc.py#Calc.add", "src/calc.py#helper"], files
        )
        state, reasons = self.state_of({"src/calc.py": CODE, "memory/d/p.md": page})
        self.assertEqual(state, "fresh")
        self.assertEqual(reasons, [])

    def test_anchor_changed(self):
        files = {"src/calc.py": CODE}
        page = support.certified_page(["src/calc.py#Calc.add"], files)
        state, reasons = self.state_of(
            {"src/calc.py": CODE_V2, "memory/d/p.md": page}
        )
        self.assertEqual(state, "needs-review")
        self.assertEqual(reasons, ["anchor-changed src/calc.py#Calc.add"])

    def test_all_changed_anchors_in_page_order(self):
        files = {"src/b.py": OTHER_CODE, "src/calc.py": CODE}
        page = support.certified_page(
            ["src/b.py#other", "src/calc.py#Calc.add", "src/calc.py#helper"], files
        )
        state, reasons = self.state_of(
            {
                "src/b.py": "def other():\n    return 4\n",
                "src/calc.py": CODE_V2,
                "memory/d/p.md": page,
            }
        )
        self.assertEqual(state, "needs-review")
        self.assertEqual(
            reasons,
            [
                "anchor-changed src/b.py#other",
                "anchor-changed src/calc.py#Calc.add",
                "anchor-changed src/calc.py#helper",
            ],
        )

    def test_body_changed(self):
        files = {"src/calc.py": CODE}
        page = support.certified_page(["src/calc.py#Calc.add"], files)
        edited = page.replace("- Fact one.", "- Fact one edited.")
        state, reasons = self.state_of({"src/calc.py": CODE, "memory/d/p.md": edited})
        self.assertEqual(state, "needs-review")
        self.assertEqual(reasons, ["body-changed"])

    def test_anchor_changed_and_body_changed_order(self):
        files = {"src/calc.py": CODE}
        page = support.certified_page(["src/calc.py#Calc.add"], files)
        edited = page.replace("- Fact one.", "- Fact one edited.")
        state, reasons = self.state_of(
            {"src/calc.py": CODE_V2, "memory/d/p.md": edited}
        )
        self.assertEqual(state, "needs-review")
        self.assertEqual(
            reasons, ["anchor-changed src/calc.py#Calc.add", "body-changed"]
        )

    def test_crlf_anchor_file_and_crlf_page_are_equivalent(self):
        files = {"src/calc.py": CODE}
        page = support.certified_page(["src/calc.py#Calc.add"], files)
        crlf_code = CODE.replace("\n", "\r\n")
        crlf_page = page.replace("\n", "\r\n")
        state, reasons = self.state_of(
            {"src/calc.py": crlf_code, "memory/d/p.md": crlf_page}
        )
        self.assertEqual(state, "fresh")
        self.assertEqual(reasons, [])

    def test_anchor_missing_wins_over_needs_review(self):
        files = {"src/calc.py": CODE}
        page = support.certified_page(["src/calc.py#Calc.add"], files)
        state, reasons = self.state_of({"memory/d/p.md": page})
        self.assertEqual(state, "stale")
        self.assertEqual(reasons, ["anchor-missing src/calc.py"])

    def test_anchor_missing_deduplicated_per_path(self):
        files = {"src/calc.py": CODE}
        page = support.certified_page(
            ["src/calc.py", "src/calc.py#Calc.add"], files
        )
        state, reasons = self.state_of({"memory/d/p.md": page})
        self.assertEqual(state, "stale")
        self.assertEqual(reasons, ["anchor-missing src/calc.py"])

    def test_symbol_missing_is_stale_even_if_hash_changed(self):
        files = {"src/calc.py": CODE}
        page = support.certified_page(["src/calc.py#helper"], files)
        without_helper = "class Calc:\n    def add(self, a, b):\n        return a + b\n"
        state, reasons = self.state_of(
            {"src/calc.py": without_helper, "memory/d/p.md": page}
        )
        self.assertEqual(state, "stale")
        self.assertEqual(reasons, ["symbol-missing src/calc.py#helper"])

    def test_symbol_missing_beats_body_changed(self):
        files = {"src/calc.py": CODE}
        page = support.certified_page(["src/calc.py#helper"], files)
        edited = page.replace("- Fact one.", "- Fact one edited.")
        without_helper = "class Calc:\n    pass\n"
        state, reasons = self.state_of(
            {"src/calc.py": without_helper, "memory/d/p.md": edited}
        )
        self.assertEqual(state, "stale")
        self.assertEqual(reasons, ["symbol-missing src/calc.py#helper"])

    def test_stale_with_anchor_missing_and_symbol_missing_ordering(self):
        files = {"src/b.py": OTHER_CODE, "src/calc.py": CODE}
        page = support.certified_page(
            ["src/b.py", "src/calc.py#helper", "src/gone.py"], files
        )
        without_helper = "class Calc:\n    pass\n"
        state, reasons = self.state_of(
            {"src/calc.py": without_helper, "memory/d/p.md": page}
        )
        self.assertEqual(state, "stale")
        self.assertEqual(
            reasons,
            ["anchor-missing src/b.py", "symbol-missing src/calc.py#helper", "anchor-missing src/gone.py"],
        )

    def test_malformed_stamp_counts_as_anchor_changed(self):
        files = {"src/calc.py": CODE}
        page = support.certified_page(["src/calc.py#Calc.add"], files)
        broken = page.replace(
            "certified_anchors: src/calc.py#Calc.add=", "certified_anchors: src/calc.py#Calc.add=0"
        )
        state, reasons = self.state_of({"src/calc.py": CODE, "memory/d/p.md": broken})
        self.assertEqual(state, "needs-review")
        self.assertEqual(reasons, ["anchor-changed src/calc.py#Calc.add"])

    def test_missing_stamp_keys_treated_as_changed(self):
        files = {"src/calc.py": CODE}
        page = support.certified_page(["src/calc.py#Calc.add"], files)
        lines = [line for line in page.split("\n") if not line.startswith("certified_anchors:")]
        stripped = "\n".join(lines)
        state, reasons = self.state_of({"src/calc.py": CODE, "memory/d/p.md": stripped})
        self.assertEqual(state, "needs-review")
        self.assertEqual(reasons, ["anchor-changed src/calc.py#Calc.add"])

    def test_directory_anchor_is_stale(self):
        page = support.certified_page(["src/pkg"], {})
        root = support.make_temp_repo(self, {"memory/d/p.md": page})
        os.makedirs(os.path.join(root, "src", "pkg"))
        scan = store.load_memory(root)
        state, reasons = freshness.compute_state(scan.pages[0], scan.snapshot)
        self.assertEqual(state, "stale")
        self.assertEqual(reasons, ["anchor-missing src/pkg"])

    def test_wildcard_anchor_is_stale(self):
        page = support.certified_page(["src/a*b.py"], {})
        root = support.make_temp_repo(self, {"memory/d/p.md": page})
        os.makedirs(os.path.join(root, "src"))
        scan = store.load_memory(root)
        state, reasons = freshness.compute_state(scan.pages[0], scan.snapshot)
        self.assertEqual(state, "stale")
        self.assertEqual(reasons, ["anchor-missing src/a*b.py"])

    def test_certified_page_without_anchors(self):
        page = support.certified_page([], {})
        state, reasons = self.state_of({"memory/d/p.md": page})
        self.assertEqual(state, "fresh")
        self.assertEqual(reasons, [])
        edited = page.replace("- Fact one.", "- Fact one edited.")
        state, reasons = self.state_of({"memory/d/p.md": edited})
        self.assertEqual(state, "needs-review")
        self.assertEqual(reasons, ["body-changed"])

    def test_draft_has_no_reasons_and_reports_unresolved(self):
        page = support.draft_page(
            anchor_texts=["src/missing.py", "src/calc.py#gone"]
        )
        root = support.make_temp_repo(
            self,
            {"src/calc.py": CODE, "memory/d/p.md": page},
        )
        scan = store.load_memory(root)
        target = scan.pages[0]
        state, reasons = freshness.compute_state(target, scan.snapshot)
        self.assertEqual(state, "draft")
        self.assertEqual(reasons, [])
        self.assertEqual(
            freshness.unresolved_anchor_reasons(target, scan.snapshot),
            ["anchor-missing src/missing.py", "symbol-missing src/calc.py#gone"],
        )
        resolved_page = support.draft_page(
            anchor_texts=["src/calc.py", "src/calc.py#helper"]
        )
        resolved_root = support.make_temp_repo(
            self, {"src/calc.py": CODE, "memory/d/p.md": resolved_page}
        )
        resolved_scan = store.load_memory(resolved_root)
        self.assertEqual(
            freshness.unresolved_anchor_reasons(
                resolved_scan.pages[0], resolved_scan.snapshot
            ),
            [],
        )

    def test_page_with_invalid_status_is_draft_state(self):
        page = support.page_from_pairs(
            [
                ("title", "T"),
                ("owner", "team"),
                ("status", "Certified"),
                ("anchors", "src/calc.py"),
            ],
            "Body.\n",
        )
        state, reasons = self.state_of(
            {"src/calc.py": CODE, "memory/d/p.md": page}
        )
        self.assertEqual(state, "draft")
        self.assertEqual(reasons, [])

    def test_three_anchors_two_files(self):
        files = {"src/calc.py": CODE, "src/b.py": OTHER_CODE}
        page = support.certified_page(
            ["src/calc.py#Calc.add", "src/b.py", "src/calc.py"], files
        )
        state, reasons = self.state_of(
            {"src/calc.py": CODE_V2, "src/b.py": OTHER_CODE, "memory/d/p.md": page}
        )
        self.assertEqual(state, "needs-review")
        self.assertEqual(
            reasons,
            ["anchor-changed src/calc.py#Calc.add", "anchor-changed src/calc.py"],
        )


if __name__ == "__main__":
    unittest.main()
