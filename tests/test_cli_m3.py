"""End-to-end CLI tests for M3 commands: brief, search, feedback, page, candidates, graph."""

from __future__ import annotations

import json
import os
import unittest
from pathlib import Path

import support

from ontopunk.core import service, usage


def error_payload(message, exit_code=2, category="cannot-judge"):
    return {
        "schema": "ontopunk.error/1",
        "category": category,
        "message": message,
        "exit_code": exit_code,
    }


def read_usage(root):
    return json.loads((Path(root) / ".onto" / "usage.json").read_text(encoding="utf-8"))


class BriefCliTests(unittest.TestCase):
    def test_brief_text_json_and_usage_writes_on_mini_copy(self):
        repo = support.copy_examples_mini(self)
        expected = service.brief(repo)
        result = support.run_cli(["brief"], repo)
        self.assertEqual(result.code, 0, msg=result.err)
        self.assertEqual(result.err, "")
        self.assertEqual(result.out, expected["markdown"])
        self.assertNotIn("\r", result.out)
        self.assertTrue(result.out.endswith("\n"))
        stored = read_usage(repo)
        self.assertEqual(stored["format"], 1)
        self.assertEqual(
            stored["counts"]["billing/refunds"],
            {"included": 1, "helpful": 0, "unhelpful": 0},
        )
        self.assertEqual(
            stored["counts"]["billing/notes"],
            {"included": 1, "helpful": 0, "unhelpful": 0},
        )
        text = (Path(repo) / ".onto" / "usage.json").read_bytes()
        self.assertTrue(text.endswith(b"\n"))
        self.assertNotIn(b"\r", text)

        second = support.run_cli(["brief", "--json"], repo)
        self.assertEqual(second.code, 0, msg=second.err)
        self.assertEqual(second.err, "")
        payload = json.loads(second.out)
        self.assertEqual(payload["schema"], "ontopunk.brief/1")
        self.assertEqual(payload["markdown"], expected["markdown"])
        self.assertEqual(read_usage(repo)["counts"]["billing/refunds"]["included"], 2)

        tasked = support.run_cli(["brief", "--task", "refund retry"], repo)
        self.assertEqual(tasked.code, 0, msg=tasked.err)
        self.assertEqual(tasked.err, "")
        self.assertIn("Task: refund retry\n", tasked.out)
        self.assertEqual(read_usage(repo)["counts"]["billing/refunds"]["included"], 3)

    def test_brief_no_usage_is_read_only_and_json_matches_service(self):
        repo = support.copy_examples_mini(self)
        before = support.snapshot_tree(repo)
        for args in (
            ["brief", "--no-usage"],
            ["brief", "--no-usage", "--json"],
            ["brief", "--no-usage", "--task", "refund retry", "--json"],
        ):
            with self.subTest(args=args):
                result = support.run_cli(args, repo)
                self.assertEqual(result.code, 0, msg=result.err)
                self.assertEqual(result.err, "")
                self.assertNotIn("\r", result.out)
                self.assertEqual(support.snapshot_tree(repo), before)
        payload = json.loads(
            support.run_cli(
                ["brief", "--no-usage", "--task", "refund retry", "--json"], repo
            ).out
        )
        self.assertEqual(
            payload, service.brief(repo, task="refund retry")
        )
        self.assertFalse(os.path.exists(os.path.join(repo, ".onto")))

    def test_brief_budget_and_domain_on_m3_repo(self):
        root = support.make_m3_repo(self)
        before = support.snapshot_tree(root)
        result = support.run_cli(
            ["brief", "--max-chars", "900", "--no-usage", "--json"], root
        )
        self.assertEqual(result.code, 0, msg=result.err)
        payload = json.loads(result.out)
        self.assertEqual(payload, service.brief(root, max_chars=900))
        self.assertLessEqual(len(payload["markdown"]), 900)
        self.assertTrue(payload["items"][0]["truncated"])
        self.assertIn("[truncated]\n", payload["markdown"])
        self.assertEqual(len(payload["omitted"]), 6)

        tiny = support.run_cli(
            ["brief", "--max-chars", "100", "--no-usage"], root
        )
        self.assertEqual(tiny.code, 0, msg=tiny.err)
        self.assertEqual(tiny.err, "")
        self.assertGreater(len(tiny.out), 100)
        for heading in (
            "## Certified memory",
            "## Draft memory (not certified)",
            "## Learned candidates (unverified)",
            "## Omitted (budget)",
        ):
            self.assertIn(heading, tiny.out)

        billing = support.run_cli(
            ["brief", "--domain", "billing", "--no-usage", "--json"], root
        )
        self.assertEqual(billing.code, 0, msg=billing.err)
        parsed = json.loads(billing.out)
        self.assertEqual(
            [item["id"] for item in parsed["items"]],
            ["billing/refunds", "billing/draft-notes", "aaaaaaaaaaaa", "eeeeeeeeeeee"],
        )
        self.assertEqual(support.snapshot_tree(root), before)

    def test_brief_lint_exit_1_usage_and_corrupt_warning(self):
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
        summary = "onto: brief: 1 lint error(s) in memory (run onto check)\n"
        first = support.run_cli(["brief"], root)
        self.assertEqual(first.code, 1)
        self.assertEqual(first.out, service.brief(root)["markdown"])
        self.assertEqual(first.err, summary)
        self.assertEqual(read_usage(root)["counts"]["d/p"]["included"], 1)

        support.write_file(root, ".onto/usage.json", "corrupt\n")
        second = support.run_cli(["brief", "--json"], root)
        self.assertEqual(second.code, 1)
        payload = json.loads(second.out)
        self.assertEqual(payload["lint_errors"], 1)
        self.assertEqual(payload["warnings"], [usage.CORRUPT_WARNING])
        self.assertEqual(
            second.err,
            "onto: warning: %s\n%s" % (usage.CORRUPT_WARNING, summary),
        )
        self.assertEqual(read_usage(root)["counts"]["d/p"]["included"], 1)

    def test_brief_usage_counts_only_included_items_with_omitted(self):
        root = support.make_m3_repo(self)
        result = support.run_cli(
            ["brief", "--max-chars", "900", "--json"], root
        )
        self.assertEqual(result.code, 0, msg=result.err)
        self.assertEqual(result.err, "")
        payload = json.loads(result.out)
        included_ids = [item["id"] for item in payload["items"]]
        omitted_ids = [entry["id"] for entry in payload["omitted"]]
        self.assertEqual(included_ids, ["billing/refunds"])
        self.assertTrue(omitted_ids)
        stored = read_usage(root)
        self.assertEqual(list(stored["counts"].keys()), sorted(included_ids))
        self.assertEqual(
            stored["counts"]["billing/refunds"],
            {"included": 1, "helpful": 0, "unhelpful": 0},
        )
        for omitted_id in omitted_ids:
            self.assertNotIn(omitted_id, stored["counts"])

    def test_brief_combined_usage_read_and_write_failure_warning(self):
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "memory/d/p.md": support.draft_page(title="Page", body="Body.\n"),
            },
        )
        os.makedirs(os.path.join(root, ".onto", "usage.json"))
        result = support.run_cli(["brief", "--json"], root)
        self.assertEqual(result.code, 0)
        payload = json.loads(result.out)
        self.assertEqual(len(payload["warnings"]), 1)
        self.assertTrue(
            payload["warnings"][0].startswith("cannot read .onto/usage.json: ")
        )
        lines = result.err.splitlines()
        self.assertEqual(len(lines), 1, result.err)
        self.assertTrue(lines[0].startswith("onto: warning: cannot read .onto/usage.json: "))
        self.assertIn("; cannot write .onto/usage.json: ", lines[0])
        self.assertTrue(os.path.isdir(os.path.join(root, ".onto", "usage.json")))
        self.assertFalse(
            os.path.exists(os.path.join(root, ".onto", "usage.json.tmp"))
        )


class SearchCliTests(unittest.TestCase):
    def test_search_text_json_filters_and_warnings(self):
        root = support.make_m3_repo(self)
        text = support.run_cli(["search", "refund retry"], root)
        self.assertEqual(text.code, 0, msg=text.err)
        self.assertEqual(text.err, "")
        self.assertNotIn("\r", text.out)
        self.assertIn("query: refund retry\n", text.out)
        self.assertIn(
            "results: 5 of 5 matched (pages 2, candidates 3)\n", text.out
        )
        self.assertIn(
            "page billing/draft-notes — Refund retry policy [draft, draft] score 24\n",
            text.out,
        )
        self.assertIn(
            "candidate aaaaaaaaaaaa — Refund retries must never exceed sixty [pending, fresh] score 16\n",
            text.out,
        )
        self.assertIn(
            "candidate eeeeeeeeeeee — Second pending note about refunds [pending, fresh] score 10\n",
            text.out,
        )
        self.assertLess(
            text.out.index("candidate aaaaaaaaaaaa"), text.out.index("page billing/refunds")
        )
        payload = json.loads(
            support.run_cli(["search", "refund retry", "--json"], root).out
        )
        self.assertEqual(payload, service.search(root, "refund retry"))

        draft = support.run_cli(
            ["search", "refund retry", "--status", "draft"], root
        )
        self.assertEqual(draft.code, 0, msg=draft.err)
        self.assertIn("results: 1 of 1 matched (pages 1, candidates 0)\n", draft.out)
        self.assertNotIn("aaaaaaaaaaaa", draft.out)

        limited = support.run_cli(
            ["search", "refunds", "--kind", "candidate", "--limit", "1", "--json"],
            root,
        )
        self.assertEqual(limited.code, 0, msg=limited.err)
        parsed = json.loads(limited.out)
        self.assertEqual(parsed["counts"], {"pages": 0, "candidates": 4, "total": 4})
        self.assertEqual(len(parsed["results"]), 1)
        self.assertEqual(parsed["results"][0]["id"], "eeeeeeeeeeee")

        empty = support.run_cli(["search", "zzzz"], root)
        self.assertEqual(empty.code, 0)
        self.assertEqual(empty.err, "")
        self.assertIn("results: 0 of 0 matched (pages 0, candidates 0)\n", empty.out)
        self.assertIn("(none)\n", empty.out)

        before = support.snapshot_tree(root)
        untouched = support.run_cli(["search", "refunds"], root)
        self.assertEqual(untouched.code, 0)
        self.assertEqual(support.snapshot_tree(root), before)
        support.write_file(root, ".onto/usage.json", "bad\n")
        warned = support.run_cli(["search", "refund retry"], root)
        self.assertEqual(warned.code, 0)
        self.assertEqual(
            warned.err, "onto: warning: %s\n" % usage.CORRUPT_WARNING
        )
        self.assertTrue(warned.out.startswith("query: refund retry\n"))
        self.assertEqual(
            (Path(root) / ".onto" / "usage.json").read_bytes(), b"bad\n"
        )

    def test_search_errors(self):
        root = support.make_m3_repo(self)
        cases = [
            (["search", "", "--json"], "search query must not be empty"),
            (["search", "x", "--status", "fresh", "--json"], "invalid status filter: fresh"),
            (["search", "x", "--kind", "note", "--json"], "invalid kind: note"),
            (["search", "x", "--limit", "0", "--json"], "limit must be a positive integer"),
            (["search", "x", "--domain", "Bad", "--json"], "invalid domain name: Bad"),
        ]
        for args, message in cases:
            with self.subTest(args=args):
                result = support.run_cli(args, root)
                self.assertEqual(result.code, 2)
                self.assertEqual(json.loads(result.out), error_payload(message))
                self.assertEqual(result.err, "onto: %s\n" % message)
        text = support.run_cli(["search", ""], root)
        self.assertEqual(text.code, 2)
        self.assertEqual(text.out, "")
        self.assertEqual(text.err, "onto: search query must not be empty\n")
        argparse = support.run_cli(["search", "x", "--limit", "abc"], root)
        self.assertEqual(argparse.code, 2)
        self.assertEqual(argparse.out, "")
        self.assertIn("invalid int value", argparse.err)


class PageCandidatesGraphCliTests(unittest.TestCase):
    def setUp(self):
        self.root = support.make_m3_repo(self)

    def test_page_text_and_json(self):
        text = support.run_cli(["page", "billing/refunds"], self.root)
        self.assertEqual(text.code, 0, msg=text.err)
        self.assertEqual(text.err, "")
        self.assertNotIn("\r", text.out)
        self.assertIn(
            "page: billing/refunds — Refund lifecycle [certified, fresh]\n",
            text.out,
        )
        self.assertIn("path: memory/billing/refunds.md\n", text.out)
        self.assertIn("owner: billing-team\n", text.out)
        self.assertIn(
            "anchors: src/refunds.py#RefundLedger.apply, src/refunds.py#retry_delay\n",
            text.out,
        )
        self.assertIn("  ## Facts (line 10)\n", text.out)
        self.assertIn(
            "    11: - Refunds are posted through `RefundLedger.apply`; the ledger is the source of truth.\n",
            text.out,
        )
        self.assertIn("  src/refunds.py#RefundLedger.apply [fresh]\n", text.out)
        self.assertIn("    view: none\n", text.out)
        self.assertIn("lint: clean\n", text.out)
        payload = json.loads(
            support.run_cli(["page", "memory/billing/refunds.md", "--json"], self.root).out
        )
        self.assertEqual(payload, service.page_detail(self.root, "billing/refunds"))

        stale = support.run_cli(["page", "ops/runbook"], self.root)
        self.assertEqual(stale.code, 0, msg=stale.err)
        self.assertEqual(stale.err, "")
        self.assertIn(
            "page: ops/runbook — Deploy runbook [certified, stale]\n", stale.out
        )
        self.assertIn("reason: anchor-missing src/missing.py\n", stale.out)
        self.assertIn("  src/missing.py [missing] (missing file)\n", stale.out)
        self.assertIn("    - anchor-missing src/missing.py\n", stale.out)
        self.assertIn("  src/refunds.py [changed]\n", stale.out)
        self.assertIn("    - anchor-changed src/refunds.py\n", stale.out)
        self.assertIn("lint: clean\n", stale.out)

    def test_page_with_lint_does_not_exit_1_and_errors(self):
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
        result = support.run_cli(["page", "d/p", "--json"], root)
        self.assertEqual(result.code, 0, msg=result.err)
        self.assertEqual(result.err, "")
        self.assertEqual(
            json.loads(result.out)["lint"],
            [{"path": "memory/d/p.md", "line": 6, "message": "unknown key: color"}],
        )
        text = support.run_cli(["page", "d/p"], root)
        self.assertEqual(text.code, 0)
        self.assertIn("lint:\nmemory/d/p.md:6: unknown key: color\n", text.out)
        for args, message in (
            (["page", "billing/nope"], "unknown page: billing/nope"),
            (["page", "billing/nope", "--json"], "unknown page: billing/nope"),
        ):
            with self.subTest(args=args):
                missing = support.run_cli(args, self.root)
                self.assertEqual(missing.code, 2)
                self.assertEqual(missing.err, "onto: %s\n" % message)
                if "--json" in args:
                    self.assertEqual(json.loads(missing.out), error_payload(message))
                else:
                    self.assertEqual(missing.out, "")

    def test_candidates_text_json_and_filter(self):
        text = support.run_cli(["candidates"], self.root)
        self.assertEqual(text.code, 0, msg=text.err)
        self.assertEqual(text.err, "")
        self.assertNotIn("\r", text.out)
        self.assertIn(
            "candidates: 6 (pending 4, promoted 1, dismissed 1)\n", text.out
        )
        self.assertIn(
            "snippet 111111111111 [pending, fresh] Refund retry delay doubles per attempt (src/refunds.py:6)\n",
            text.out,
        )
        self.assertIn(
            "snippet 222222222222 [pending, stale] Stale snippet about refunds is excluded (docs/guide.md:4)\n",
            text.out,
        )
        self.assertIn("  - source-missing docs/guide.md\n", text.out)
        payload = json.loads(support.run_cli(["candidates", "--json"], self.root).out)
        self.assertEqual(payload, service.list_candidates(self.root))
        promoted = support.run_cli(["candidates", "--status", "promoted"], self.root)
        self.assertEqual(promoted.code, 0, msg=promoted.err)
        self.assertIn(
            "candidates: 6 (pending 4, promoted 1, dismissed 1)\n", promoted.out
        )
        self.assertIn("note bbbbbbbbbbbb [promoted, fresh]", promoted.out)
        self.assertNotIn("111111111111", promoted.out)
        invalid = support.run_cli(
            ["candidates", "--status", "weird", "--json"], self.root
        )
        self.assertEqual(invalid.code, 2)
        self.assertEqual(
            json.loads(invalid.out),
            error_payload("invalid candidate status: weird"),
        )
        self.assertEqual(invalid.err, "onto: invalid candidate status: weird\n")

    def test_graph_text_json_filter_and_errors(self):
        text = support.run_cli(["graph"], self.root)
        self.assertEqual(text.code, 0, msg=text.err)
        self.assertEqual(text.err, "")
        self.assertNotIn("\r", text.out)
        self.assertIn("graph: 2 domains, 4 pages, 5 anchors, 10 edges\n", text.out)
        self.assertIn("filter: (none)\n", text.out)
        self.assertIn(
            "domain billing | steward: billing-team | scope: Refunds and ledger posting.\n",
            text.out,
        )
        self.assertIn("domain ops | steward: - | scope: -\n", text.out)
        self.assertIn(
            "page billing/refunds — Refund lifecycle [certified, fresh]\n",
            text.out,
        )
        self.assertIn("anchor src/missing.py [missing]\n", text.out)
        self.assertIn("edge domain:billing -> page:billing/refunds (domain-page)\n", text.out)
        self.assertIn(
            "edge page:billing/refunds -> anchor:src/refunds.py#RefundLedger.apply (page-anchor)\n",
            text.out,
        )
        payload = json.loads(support.run_cli(["graph", "--json"], self.root).out)
        self.assertEqual(payload, service.graph(self.root))
        ops = support.run_cli(["graph", "--domain", "ops"], self.root)
        self.assertEqual(ops.code, 0, msg=ops.err)
        self.assertIn("graph: 1 domains, 2 pages, 3 anchors, 5 edges\n", ops.out)
        self.assertIn("filter: ops\n", ops.out)
        nope = support.run_cli(["graph", "--domain", "nope", "--json"], self.root)
        self.assertEqual(nope.code, 0)
        self.assertEqual(nope.err, "")
        parsed = json.loads(nope.out)
        self.assertEqual(parsed["nodes"], [])
        self.assertEqual(parsed["edges"], [])
        self.assertEqual(parsed["domain_filter"], "nope")
        invalid = support.run_cli(["graph", "--domain", "Bad", "--json"], self.root)
        self.assertEqual(invalid.code, 2)
        self.assertEqual(
            json.loads(invalid.out), error_payload("invalid domain name: Bad")
        )
        self.assertEqual(invalid.err, "onto: invalid domain name: Bad\n")


class FeedbackCliTests(unittest.TestCase):
    def test_feedback_text_json_corrupt_and_directory_warning(self):
        root = support.make_m3_repo(self)
        first = support.run_cli(["feedback", "billing/refunds", "helpful"], root)
        self.assertEqual(first.code, 0, msg=first.err)
        self.assertEqual(first.err, "")
        self.assertEqual(
            first.out,
            "feedback: helpful for billing/refunds [page] (included 0, helpful 1, unhelpful 0)\n",
        )
        self.assertEqual(
            read_usage(root)["counts"]["billing/refunds"],
            {"included": 0, "helpful": 1, "unhelpful": 0},
        )
        second = support.run_cli(
            ["feedback", "111111111111", "unhelpful", "--json"], root
        )
        self.assertEqual(second.code, 0, msg=second.err)
        self.assertEqual(second.err, "")
        parsed = json.loads(second.out)
        self.assertEqual(
            parsed,
            {
                "schema": "ontopunk.feedback/1",
                "target": "111111111111",
                "target_kind": "candidate",
                "kind": "unhelpful",
                "written": True,
                "warning": None,
                "counters": {"included": 0, "helpful": 0, "unhelpful": 1},
            },
        )

        support.write_file(root, ".onto/usage.json", "garbage\n")
        corrupt = support.run_cli(["feedback", "billing/refunds", "helpful"], root)
        self.assertEqual(corrupt.code, 0)
        self.assertEqual(
            corrupt.err,
            "onto: warning: %s\n" % usage.CORRUPT_WARNING,
        )
        self.assertEqual(
            corrupt.out,
            "feedback: helpful for billing/refunds [page] (included 0, helpful 1, unhelpful 0)\n",
        )
        self.assertEqual(read_usage(root)["counts"]["billing/refunds"]["helpful"], 1)

        usage_path = Path(root) / ".onto" / "usage.json"
        usage_path.unlink()
        usage_path.mkdir()
        failed = support.run_cli(
            ["feedback", "billing/refunds", "helpful", "--json"], root
        )
        self.assertEqual(failed.code, 0)
        self.assertEqual(len(failed.err.splitlines()), 1, failed.err)
        self.assertTrue(failed.err.startswith("onto: warning: cannot read .onto/usage.json: "))
        self.assertIn("; cannot write .onto/usage.json: ", failed.err)
        payload = json.loads(failed.out)
        self.assertEqual(
            payload,
            {
                "schema": "ontopunk.feedback/1",
                "target": "billing/refunds",
                "target_kind": "page",
                "kind": "helpful",
                "written": False,
                "warning": payload["warning"],
                "counters": {"included": 0, "helpful": 0, "unhelpful": 0},
            },
        )
        self.assertTrue(payload["warning"].startswith("cannot read .onto/usage.json: "))
        self.assertIn("; cannot write .onto/usage.json: ", payload["warning"])
        failed_text = support.run_cli(
            ["feedback", "billing/refunds", "helpful"], root
        )
        self.assertEqual(failed_text.code, 0)
        self.assertEqual(
            failed_text.out,
            "feedback: helpful for billing/refunds [page] (included 0, helpful 0, unhelpful 0) [not saved]\n",
        )
        self.assertTrue(failed_text.err.startswith("onto: warning: cannot read .onto/usage.json: "))

    def test_feedback_errors(self):
        root = support.make_m3_repo(self)
        before = support.snapshot_tree(root)
        for args, message in (
            (["feedback", "billing/refunds", "maybe", "--json"], "invalid feedback kind: maybe"),
            (["feedback", "nope", "helpful"], "unknown target: nope"),
            (["feedback", "nope", "helpful", "--json"], "unknown target: nope"),
        ):
            with self.subTest(args=args):
                result = support.run_cli(args, root)
                self.assertEqual(result.code, 2)
                self.assertEqual(result.err, "onto: %s\n" % message)
                if "--json" in args:
                    self.assertEqual(json.loads(result.out), error_payload(message))
                else:
                    self.assertEqual(result.out, "")
        self.assertEqual(support.snapshot_tree(root), before)


class MissingMemoryCliTests(unittest.TestCase):
    def test_m3_commands_exit_2_without_memory(self):
        empty = support.make_temp_dir(self)
        for args in (
            ["brief", "--json"],
            ["search", "x", "--json"],
            ["feedback", "d/p", "helpful", "--json"],
            ["page", "d/p", "--json"],
            ["candidates", "--json"],
            ["graph", "--json"],
        ):
            with self.subTest(args=args):
                result = support.run_cli(args, empty)
                self.assertEqual(result.code, 2)
                self.assertEqual(
                    json.loads(result.out),
                    error_payload("memory/ not found (run onto init)"),
                )
                self.assertEqual(
                    result.err, "onto: memory/ not found (run onto init)\n"
                )
        for args in (
            ["brief"],
            ["search", "x"],
            ["feedback", "d/p", "helpful"],
            ["page", "d/p"],
            ["candidates"],
            ["graph"],
        ):
            with self.subTest(args=args):
                result = support.run_cli(args, empty)
                self.assertEqual(result.code, 2)
                self.assertEqual(result.out, "")
                self.assertEqual(
                    result.err, "onto: memory/ not found (run onto init)\n"
                )
        self.assertEqual(support.snapshot_tree(empty), {})


if __name__ == "__main__":
    unittest.main()
