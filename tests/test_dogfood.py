"""Tests for the repository root memory and the examples/bench-repo fixture."""

from __future__ import annotations

import json
import os
import re
import shutil
import unittest

import support

from ontopunk.core import checks, freshness, service, store

ROOT = support.ROOT
BENCH = ROOT / "examples" / "bench-repo"
REQUIRED_DOMAINS = ("cli", "format", "gate", "ranking")
BENCH_STATES = {
    "billing/refunds": ("certified", "fresh", []),
    "ingest/batches": ("certified", "fresh", []),
    "deploy/runbook": (
        "certified",
        "needs-review",
        ["anchor-changed src/deploy.py#restart_service"],
    ),
    "ingest/legacy": (
        "certified",
        "stale",
        ["anchor-missing src/legacy_import.py"],
    ),
    "deploy/old-host": (
        "certified",
        "stale",
        ["symbol-missing src/deploy.py#retired_host"],
    ),
    "billing/draft-notes": ("draft", "draft", []),
}


class RootMemoryTests(unittest.TestCase):
    def test_root_memory_readme_and_check_ok(self):
        self.assertEqual(
            (ROOT / "memory" / "README.md").read_text(encoding="utf-8"),
            store.MEMORY_README,
        )
        onto_before = (ROOT / ".onto").exists()
        payload = service.check(ROOT)
        self.assertEqual(
            payload,
            {
                "schema": "ontopunk.check/1",
                "ok": True,
                "snapshot": "worktree",
                "committed": False,
                "violations": [],
                "warnings": [],
                "lint": [],
            },
        )
        self.assertEqual((ROOT / ".onto").exists(), onto_before)

    def test_root_memory_domains_pages_and_freshness(self):
        scan = store.load_memory(str(ROOT))
        self.assertEqual(checks.lint_memory(scan), [])
        for domain in REQUIRED_DOMAINS:
            with self.subTest(domain=domain):
                self.assertIn(domain, scan.domains)
                self.assertIn(domain, scan.domain_docs)
                document = scan.domain_docs[domain]
                self.assertTrue(document.steward)
                pages = [page for page in scan.pages if page.domain == domain]
                self.assertTrue(pages)
        self.assertEqual(len(scan.pages), 4)
        for page in scan.pages:
            with self.subTest(page=page.id):
                self.assertEqual(page.status, "certified")
                self.assertEqual(
                    freshness.compute_state(page, scan.snapshot), ("fresh", [])
                )
                self.assertTrue(page.anchors)
                for anchor in page.anchors:
                    self.assertIsNotNone(scan.snapshot.read(anchor.path))

    def test_root_review_and_brief(self):
        review = service.review(ROOT)
        self.assertEqual(
            [domain["name"] for domain in review["domains"]],
            ["cli", "format", "gate", "ranking"],
        )
        self.assertEqual(
            review["counts"],
            {"pages": 4, "fresh": 4, "needs_review": 0, "stale": 0, "draft": 0},
        )
        self.assertEqual(review["lint"], [])
        brief = service.brief(
            ROOT, task="how does the gate decide", max_chars=6000
        )
        self.assertEqual(brief["lint_errors"], 0)
        ids = [item["id"] for item in brief["items"]]
        self.assertIn("gate/commit-gate", ids)
        self.assertIn("memory/gate/commit-gate.md:", brief["markdown"])

    def test_root_check_cli_json_matches_service(self):
        result = support.run_cli(["check", "--json"], ROOT)
        self.assertEqual(result.code, 0, msg=result.err)
        self.assertEqual(result.err, "")
        self.assertEqual(json.loads(result.out), service.check(ROOT))


class BenchRepoFixtureTests(unittest.TestCase):
    def test_bench_layout_and_no_local_state(self):
        self.assertTrue(BENCH.is_dir())
        self.assertFalse((BENCH / ".git").exists())
        self.assertFalse((BENCH / ".onto").exists())
        self.assertFalse((BENCH / "src" / "legacy_import.py").exists())
        self.assertEqual(
            (BENCH / "memory" / "README.md").read_text(encoding="utf-8"),
            store.MEMORY_README,
        )
        for rel in (
            "README.md",
            "bench/tasks.md",
            "src/config.py",
            "src/ledger.py",
            "src/ingest.py",
            "src/deploy.py",
            "docs/refunds.md",
            "docs/ingest.md",
            "docs/deploy.md",
            "docs/legacy.md",
            "memory/billing/_domain.md",
            "memory/billing/refunds.md",
            "memory/billing/draft-notes.md",
            "memory/ingest/_domain.md",
            "memory/ingest/batches.md",
            "memory/ingest/legacy.md",
            "memory/deploy/_domain.md",
            "memory/deploy/runbook.md",
            "memory/deploy/old-host.md",
        ):
            self.assertTrue((BENCH / rel).is_file(), rel)

    def test_bench_memory_states_lint_and_shared_anchors(self):
        scan = store.load_memory(str(BENCH))
        self.assertEqual(checks.lint_memory(scan), [])
        self.assertEqual(
            sorted(page.id for page in scan.pages), sorted(BENCH_STATES)
        )
        for page in scan.pages:
            with self.subTest(page=page.id):
                state, reasons = freshness.compute_state(page, scan.snapshot)
                status, expected_state, expected_reasons = BENCH_STATES[page.id]
                self.assertEqual(page.status, status)
                self.assertEqual(state, expected_state)
                self.assertEqual(reasons, expected_reasons)
        for domain in ("billing", "ingest", "deploy"):
            self.assertIn(domain, scan.domain_docs)
            self.assertTrue(scan.domain_docs[domain].steward)
        config_users = [
            page.id
            for page in scan.pages
            if "src/config.py#load_config" in [anchor.text for anchor in page.anchors]
        ]
        self.assertEqual(
            sorted(config_users),
            ["billing/refunds", "deploy/runbook", "ingest/batches"],
        )
        ledger_users = [
            page.id
            for page in scan.pages
            if "src/ledger.py#Ledger.post" in [anchor.text for anchor in page.anchors]
        ]
        self.assertEqual(
            sorted(ledger_users), ["billing/draft-notes", "billing/refunds"]
        )

    def test_bench_check_review_graph_candidates_and_brief(self):
        payload = service.check(BENCH)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["snapshot"], "worktree")
        self.assertFalse(payload["committed"])
        self.assertEqual(payload["lint"], [])
        self.assertEqual(payload["warnings"], [])
        self.assertEqual(
            payload["violations"],
            [
                {
                    "page": "deploy/old-host",
                    "rule": "stale",
                    "reasons": ["symbol-missing src/deploy.py#retired_host"],
                },
                {
                    "page": "deploy/runbook",
                    "rule": "needs-review",
                    "reasons": ["anchor-changed src/deploy.py#restart_service"],
                },
                {
                    "page": "ingest/legacy",
                    "rule": "stale",
                    "reasons": ["anchor-missing src/legacy_import.py"],
                },
            ],
        )
        review = service.review(BENCH)
        self.assertEqual(
            review["counts"],
            {"pages": 6, "fresh": 2, "needs_review": 1, "stale": 2, "draft": 1},
        )
        self.assertEqual(
            [domain["name"] for domain in review["domains"]],
            ["billing", "deploy", "ingest"],
        )
        self.assertEqual(review["lint"], [])
        graph = service.graph(BENCH)
        self.assertEqual(len(graph["nodes"]), 15)
        self.assertEqual(len(graph["edges"]), 15)
        shared = [
            node
            for node in graph["nodes"]
            if node["id"] == "anchor:src/config.py#load_config"
        ]
        self.assertEqual(len(shared), 1)
        self.assertFalse(shared[0]["missing"])
        incoming = [
            edge["source"]
            for edge in graph["edges"]
            if edge["target"] == "anchor:src/config.py#load_config"
        ]
        self.assertEqual(
            incoming,
            [
                "page:billing/refunds",
                "page:deploy/runbook",
                "page:ingest/batches",
            ],
        )
        self.assertEqual(
            service.list_candidates(BENCH)["counts"],
            {"pending": 0, "promoted": 0, "dismissed": 0, "total": 0},
        )
        brief = service.brief(BENCH, task="refund retry cap", max_chars=6000)
        self.assertEqual(brief["lint_errors"], 0)
        self.assertIn(
            "billing/refunds", [item["id"] for item in brief["items"]]
        )
        self.assertIn("memory/billing/refunds.md:", brief["markdown"])

    def test_bench_tasks_and_answer_key(self):
        text = (BENCH / "bench" / "tasks.md").read_text(encoding="utf-8")
        task_ids = re.findall(r"^### (T\d+) — ", text, re.MULTILINE)
        self.assertEqual(task_ids, ["T%d" % index for index in range(1, 9)])
        self.assertEqual(text.count("\nPrompt: "), 8)
        self.assertEqual(text.count("\nExpected change: "), 8)
        self.assertIn("mentioned in `docs/legacy.md`", text)
        rows = re.findall(
            r"^\| (T\d+) \| ([a-z-]+) \| ([^|]+) \| ([^|]+) \|$",
            text,
            re.MULTILINE,
        )
        self.assertEqual(
            [row[0] for row in rows],
            ["T%d" % index for index in range(1, 9)],
        )
        categories = {}
        for task_id, category, answer, authority in rows:
            with self.subTest(task=task_id):
                self.assertTrue(answer.strip())
                self.assertTrue(authority.strip())
                categories[category] = categories.get(category, 0) + 1
        self.assertGreaterEqual(categories.get("memory-only", 0), 2)
        self.assertGreaterEqual(categories.get("doc-contradiction", 0), 2)
        self.assertGreaterEqual(categories.get("stale-page", 0), 2)
        self.assertEqual(categories.get("draft-unverified"), 1)
        self.assertEqual(categories.get("needs-review"), 1)
        self.assertEqual(sum(categories.values()), 8)
        by_task = {row[0]: row for row in rows}
        self.assertIn("billing/refunds", by_task["T3"][3])
        self.assertIn("docs/refunds.md", by_task["T3"][3])
        self.assertIn("ingest/batches", by_task["T4"][3])
        self.assertIn("docs/ingest.md", by_task["T4"][3])
        self.assertIn("ingest/legacy", by_task["T5"][3])
        self.assertIn("stale", by_task["T5"][3])
        self.assertIn("src/config.py", by_task["T5"][3])
        self.assertIn("ingest/batches", by_task["T5"][3])
        self.assertNotIn("current `parse_batch`", by_task["T5"][3])
        self.assertIn("deploy/old-host", by_task["T6"][3])
        self.assertIn("stale", by_task["T6"][3])
        self.assertIn("billing/draft-notes", by_task["T7"][3])
        self.assertIn("deploy/runbook", by_task["T8"][3])
        self.assertIn("needs-review", by_task["T8"][3])

    def test_bench_cli_on_temp_copy(self):
        parent = support.make_temp_dir(self)
        copy_root = os.path.join(parent, "bench-repo")
        shutil.copytree(str(BENCH), copy_root)
        before = support.snapshot_tree(copy_root)
        expected_check = service.check(BENCH)
        result = support.run_cli(["check", "--json"], copy_root)
        self.assertEqual(result.code, 1)
        self.assertEqual(json.loads(result.out), expected_check)
        text = support.run_cli(["check"], copy_root)
        self.assertEqual(text.code, 1)
        self.assertIn("check failed (worktree)\n", text.out)
        self.assertIn("deploy/runbook needs-review\n", text.out)
        self.assertIn("    - anchor-changed src/deploy.py#restart_service\n", text.out)
        self.assertEqual(
            text.err, "onto: check failed: 3 violation(s), 0 lint error(s)\n"
        )
        review = support.run_cli(["review", "--json"], copy_root)
        self.assertEqual(review.code, 0)
        self.assertEqual(json.loads(review.out), service.review(BENCH))
        graph = support.run_cli(["graph", "--json"], copy_root)
        self.assertEqual(graph.code, 0)
        self.assertEqual(json.loads(graph.out), service.graph(BENCH))
        candidates = support.run_cli(["candidates", "--json"], copy_root)
        self.assertEqual(candidates.code, 0)
        self.assertEqual(json.loads(candidates.out)["counts"]["total"], 0)
        brief = support.run_cli(
            ["brief", "--task=refund retry cap", "--no-usage", "--json"],
            copy_root,
        )
        self.assertEqual(brief.code, 0, msg=brief.err)
        self.assertEqual(brief.err, "")
        self.assertEqual(json.loads(brief.out)["lint_errors"], 0)
        page = support.run_cli(["page", "deploy/runbook", "--json"], copy_root)
        self.assertEqual(page.code, 0)
        self.assertEqual(json.loads(page.out)["state"], "needs-review")
        self.assertEqual(support.snapshot_tree(copy_root), before)
        self.assertFalse(os.path.exists(os.path.join(copy_root, ".onto")))


if __name__ == "__main__":
    unittest.main()
