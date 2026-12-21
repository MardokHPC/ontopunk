"""Tests for the M7 gate benchmark and the agent A/B scorer."""

from __future__ import annotations

import contextlib
import copy
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path

import support
import bench_agent_score
import bench_gate


def _read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _write_json(path, document):
    Path(path).write_bytes(
        (json.dumps(document, indent=2, ensure_ascii=True) + "\n").encode("utf-8")
    )


def _run_main(main_func, argv):
    out = io.StringIO()
    err = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main_func(argv)
    return code, out.getvalue(), err.getvalue()


def _check_payload(ok, violations=(), warnings=(), lint=()):
    return {
        "schema": "ontopunk.check/1",
        "ok": bool(ok),
        "snapshot": "index",
        "committed": True,
        "violations": list(violations),
        "warnings": list(warnings),
        "lint": list(lint),
    }


def _agent_document(arm_a_correct, arm_b_correct):
    categories = [
        "memory-only",
        "memory-only",
        "doc-contradiction",
        "doc-contradiction",
        "stale-page",
        "stale-page",
        "draft-unverified",
        "needs-review",
    ]
    tasks = []
    for index, category in enumerate(categories):
        task_id = "T%d" % (index + 1)
        tasks.append(
            {
                "id": task_id,
                "category": category,
                "answer_key": "Answer key for %s." % task_id,
                "arm_a": {
                    "answer": "Arm A %s answer." % task_id,
                    "correct": index < arm_a_correct,
                },
                "arm_b": {
                    "answer": "Arm B %s answer." % task_id,
                    "correct": index < arm_b_correct,
                },
            }
        )
    at_least_7 = arm_a_correct >= 7
    strictly_better = arm_a_correct > arm_b_correct
    return {
        "schema": "ontopunk.agent_ab/1",
        "tasks": tasks,
        "summary": {
            "tasks_total": 8,
            "arm_a_correct": arm_a_correct,
            "arm_b_correct": arm_b_correct,
            "arm_a_at_least_7": at_least_7,
            "arm_a_strictly_better": strictly_better,
            "kill_rule_pass": at_least_7 and strictly_better,
        },
    }


class GateCasesTests(unittest.TestCase):
    def test_gate_cases_validation_and_minimums(self):
        document = _read_json(bench_gate.CASES_PATH)
        self.assertEqual(bench_gate.validate_cases(document), [])
        cases = document["cases"]
        counts = {}
        ids = []
        ops = set()
        for case in cases:
            counts[case["category"]] = counts.get(case["category"], 0) + 1
            ids.append(case["id"])
            self.assertEqual(case["expected_exit"], bench_gate.EXPECTED_EXIT[case["category"]])
            for operation in case["operations"]:
                ops.add(operation["op"])
        self.assertEqual(len(ids), len(set(ids)))
        for category, minimum in bench_gate.MIN_COUNTS.items():
            self.assertGreaterEqual(counts.get(category, 0), minimum, category)
        self.assertTrue({"replace", "delete", "rename", "write", "certify"} <= ops)
        anchor_ops = set()
        for case in cases:
            if case["category"] == "anchor-touch":
                for operation in case["operations"]:
                    anchor_ops.add(operation["op"])
        self.assertIn("replace", anchor_ops)
        self.assertIn("delete", anchor_ops)
        self.assertIn("rename", anchor_ops)

        bad = copy.deepcopy(document)
        bad["schema"] = "wrong"
        self.assertTrue(bench_gate.validate_cases(bad))
        bad = copy.deepcopy(document)
        bad["cases"] = [bad["cases"][0]]
        self.assertTrue(any("minimum" in error for error in bench_gate.validate_cases(bad)))
        bad = copy.deepcopy(document)
        bad["cases"][0]["expected_exit"] = 0
        self.assertTrue(bench_gate.validate_cases(bad))
        bad = copy.deepcopy(document)
        bad["cases"][1]["id"] = bad["cases"][0]["id"]
        self.assertTrue(bench_gate.validate_cases(bad))
        bad = copy.deepcopy(document)
        bad["cases"][0]["operations"][0]["path"] = "../escape.py"
        self.assertTrue(bench_gate.validate_cases(bad))
        bad = copy.deepcopy(document)
        bad["cases"][0]["operations"][0]["op"] = "explode"
        self.assertTrue(bench_gate.validate_cases(bad))

    def test_parse_tasks_and_answer_key(self):
        text = bench_gate.TASKS_PATH.read_text(encoding="utf-8")
        tasks = bench_gate.parse_tasks(text)
        self.assertEqual([task["id"] for task in tasks], bench_gate.TASK_IDS)
        categories = {}
        for task in tasks:
            self.assertTrue(task["title"])
            self.assertTrue(task["prompt"])
            self.assertTrue(task["expected_change"])
            self.assertTrue(task["answer_key"])
            self.assertTrue(task["authority"])
            categories[task["category"]] = categories.get(task["category"], 0) + 1
        self.assertEqual(categories, bench_gate.EXPECTED_CATEGORY_COUNTS)
        with self.assertRaises(bench_gate.BenchError):
            bench_gate.parse_tasks(
                text.replace("### T8 — Restart drain window", "### T8 Restart drain window")
            )
        with self.assertRaises(bench_gate.BenchError):
            bench_gate.parse_tasks(
                text.replace("| T1 | memory-only |", "| T1 | stale-page |")
            )

    def test_synthetic_wrong_block_and_allow_exit_1(self):
        benign = {
            "id": "benign-synthetic",
            "category": "benign",
            "description": "synthetic benign case",
            "expected_exit": 0,
        }
        anchor = {
            "id": "anchor-synthetic",
            "category": "anchor-touch",
            "description": "synthetic anchor case",
            "expected_exit": 1,
        }
        violation = {
            "page": "billing/refunds",
            "rule": "needs-review",
            "reasons": ["anchor-changed src/ledger.py#Ledger.post"],
        }
        blocked = bench_gate.evaluate_result(
            benign, 1, _check_payload(False, violations=[violation])
        )
        self.assertFalse(blocked["match"])
        blocked_doc = bench_gate.build_gate_document([blocked])
        self.assertEqual(blocked_doc["summary"]["wrong_blocks"], 1)
        self.assertEqual(blocked_doc["summary"]["wrong_allows"], 0)
        self.assertFalse(blocked_doc["summary"]["all_matched"])
        self.assertEqual(bench_gate.gate_exit_code(blocked_doc), 1)

        allowed = bench_gate.evaluate_result(anchor, 0, _check_payload(True))
        self.assertFalse(allowed["match"])
        allowed_doc = bench_gate.build_gate_document([allowed])
        self.assertEqual(allowed_doc["summary"]["wrong_blocks"], 0)
        self.assertEqual(allowed_doc["summary"]["wrong_allows"], 1)
        self.assertFalse(allowed_doc["summary"]["all_matched"])
        self.assertEqual(bench_gate.gate_exit_code(allowed_doc), 1)

        malformed = bench_gate.evaluate_result(anchor, 1, None)
        self.assertFalse(malformed["match"])
        self.assertIsNone(malformed["ok"])

        good_benign = bench_gate.evaluate_result(
            benign,
            0,
            _check_payload(
                True,
                warnings=[
                    {
                        "page": "deploy/runbook",
                        "rule": "needs-review",
                        "reasons": ["anchor-changed src/deploy.py#restart_service"],
                    }
                ],
            ),
        )
        good_anchor = bench_gate.evaluate_result(
            anchor, 1, _check_payload(False, violations=[violation])
        )
        good_doc = bench_gate.build_gate_document([good_benign, good_anchor])
        self.assertTrue(good_doc["summary"]["all_matched"])
        self.assertEqual(good_doc["summary"]["matched"], 2)
        self.assertEqual(bench_gate.gate_exit_code(good_doc), 0)

    def test_committed_gate_and_brief_match_regeneration(self):
        committed_gate = (support.ROOT / "docs" / "bench" / "gate.json").read_bytes()
        committed_brief = (support.ROOT / "docs" / "bench" / "brief.json").read_bytes()
        for label, data in (("gate", committed_gate), ("brief", committed_brief)):
            self.assertTrue(data.endswith(b"\n"), label)
            self.assertNotIn(b"\r\n", data, label)
        fixture_before = support.snapshot_tree(str(bench_gate.BENCH_REPO))
        temp_dir = Path(support.make_temp_dir(self))
        gate_out = temp_dir / "gate.json"
        code, out, err = _run_main(bench_gate.main, ["--out", str(gate_out)])
        self.assertEqual(code, 0, msg=err)
        self.assertIn("cases matched", out)
        self.assertEqual(gate_out.read_bytes(), committed_gate)
        brief_out = temp_dir / "brief.json"
        code, out, err = _run_main(bench_gate.main, ["--brief", "--out", str(brief_out)])
        self.assertEqual(code, 0, msg=err)
        self.assertIn("bench_brief:", out)
        self.assertEqual(brief_out.read_bytes(), committed_brief)
        self.assertEqual(support.snapshot_tree(str(bench_gate.BENCH_REPO)), fixture_before)

    def test_committed_gate_json_contract(self):
        document = _read_json(support.ROOT / "docs" / "bench" / "gate.json")
        self.assertEqual(document["schema"], "ontopunk.bench_gate/1")
        self.assertEqual(document["fixture"], "examples/bench-repo")
        summary = document["summary"]
        cases = document["cases"]
        self.assertEqual(summary["total"], len(cases))
        self.assertEqual(summary["matched"], len(cases))
        self.assertEqual(summary["wrong_blocks"], 0)
        self.assertEqual(summary["wrong_allows"], 0)
        self.assertTrue(summary["all_matched"])
        counts = summary["category_counts"]
        for category, minimum in bench_gate.MIN_COUNTS.items():
            self.assertGreaterEqual(counts[category], minimum)
            actual = sum(1 for case in cases if case["category"] == category)
            self.assertEqual(counts[category], actual)
        for case in cases:
            with self.subTest(case=case["id"]):
                self.assertTrue(case["match"])
                self.assertEqual(case["expected_exit"], bench_gate.EXPECTED_EXIT[case["category"]])
                self.assertEqual(case["actual_exit"], case["expected_exit"])
                self.assertEqual(case["lint_errors"], 0)
                if case["expected_exit"] == 0:
                    self.assertTrue(case["ok"])
                    self.assertEqual(case["violations"], [])
                else:
                    self.assertFalse(case["ok"])
                    self.assertTrue(case["violations"])
        benign = {case["id"]: case for case in cases}["benign-docs-refunds"]
        warning_pages = [item["page"] for item in benign["warnings"]]
        for page in ("deploy/old-host", "deploy/runbook", "ingest/legacy"):
            self.assertIn(page, warning_pages)

    def test_committed_brief_json_contract(self):
        document = _read_json(support.ROOT / "docs" / "bench" / "brief.json")
        self.assertEqual(document["schema"], "ontopunk.bench_brief/1")
        self.assertEqual(document["fixture"], "examples/bench-repo")
        self.assertEqual(document["max_chars"], 6000)
        tasks = bench_gate.parse_tasks(
            bench_gate.TASKS_PATH.read_text(encoding="utf-8")
        )
        rows = document["tasks"]
        self.assertEqual([row["id"] for row in rows], bench_gate.TASK_IDS)
        self.assertEqual(len(rows), 8)
        categories = {}
        for row, task in zip(rows, tasks):
            with self.subTest(task=row["id"]):
                self.assertEqual(row["category"], task["category"])
                self.assertEqual(row["title"], task["title"])
                self.assertEqual(row["task"], task["prompt"])
                self.assertGreater(row["rendered_chars"], 0)
                self.assertLessEqual(row["rendered_chars"], 6000)
                self.assertGreater(row["memory_chars"], 0)
                self.assertGreaterEqual(row["included_items"], 1)
                self.assertEqual(row["included_items"], len(row["included_ids"]))
                self.assertGreaterEqual(row["omitted_items"], 0)
                self.assertGreaterEqual(row["truncated_items"], 0)
                categories[row["category"]] = categories.get(row["category"], 0) + 1
        self.assertEqual(categories, bench_gate.EXPECTED_CATEGORY_COUNTS)
        by_id = {row["id"]: row for row in rows}
        self.assertIn("billing/refunds", by_id["T1"]["included_ids"])
        self.assertIn("deploy/runbook", by_id["T8"]["included_ids"])

    def test_brief_summary_counts_truncation(self):
        task = {
            "id": "T1",
            "category": "memory-only",
            "title": "Title",
            "prompt": "Prompt",
        }
        payload = {
            "schema": "ontopunk.brief/1",
            "lint_errors": 0,
            "markdown": "abc",
            "items": [
                {"id": "a/one", "body": "12345", "truncated": True},
                {"id": "a/two", "body": "1234567", "truncated": False},
            ],
            "omitted": [{"id": "a/three", "reason": "budget"}],
        }
        summary = bench_gate.summarize_brief_task(task, payload)
        self.assertEqual(summary["rendered_chars"], 3)
        self.assertEqual(summary["memory_chars"], 12)
        self.assertEqual(summary["included_items"], 2)
        self.assertEqual(summary["omitted_items"], 1)
        self.assertEqual(summary["truncated_items"], 1)
        self.assertEqual(summary["included_ids"], ["a/one", "a/two"])
        bad = dict(payload)
        bad["schema"] = "wrong"
        with self.assertRaises(bench_gate.BenchError):
            bench_gate.summarize_brief_task(task, bad)
        bad = dict(payload)
        bad["lint_errors"] = 1
        with self.assertRaises(bench_gate.BenchError):
            bench_gate.summarize_brief_task(task, bad)


class AgentScoreTests(unittest.TestCase):
    def test_good_documents_pass(self):
        temp_dir = Path(support.make_temp_dir(self))
        for arm_a, arm_b in ((8, 0), (7, 6), (8, 7)):
            with self.subTest(arm_a=arm_a, arm_b=arm_b):
                document = _agent_document(arm_a, arm_b)
                self.assertEqual(bench_agent_score.validate_document(document), [])
                path = temp_dir / ("good-%d-%d.json" % (arm_a, arm_b))
                _write_json(path, document)
                ok, errors, counts = bench_agent_score.score_path(path)
                self.assertTrue(ok, msg=errors)
                self.assertEqual(counts["arm_a_correct"], arm_a)
                self.assertEqual(counts["arm_b_correct"], arm_b)
                code, out, err = _run_main(bench_agent_score.main, [str(path)])
                self.assertEqual(code, 0, msg=err)
                self.assertIn("PASS", out)
                self.assertIn(
                    "old threshold (arm A >= 7/8 and arm A > arm B) met", out
                )
                self.assertIn("kill_rule_pass=true", out)
        path = temp_dir / "cli-good.json"
        _write_json(path, _agent_document(8, 2))
        proc = subprocess.run(
            [sys.executable, str(support.ROOT / "tests" / "bench_agent_score.py"), str(path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stdout.decode("utf-8", "replace"))
        self.assertIn("PASS", proc.stdout.decode("utf-8", "replace"))

    def test_threshold_outcomes_reported_without_failing(self):
        temp_dir = Path(support.make_temp_dir(self))
        for arm_a, arm_b in ((6, 0), (5, 1), (7, 7), (8, 8)):
            with self.subTest(arm_a=arm_a, arm_b=arm_b):
                document = _agent_document(arm_a, arm_b)
                self.assertEqual(bench_agent_score.validate_document(document), [])
                path = temp_dir / ("below-threshold-%d-%d.json" % (arm_a, arm_b))
                _write_json(path, document)
                ok, errors, counts = bench_agent_score.score_path(path)
                self.assertTrue(ok, msg=errors)
                self.assertEqual(errors, [])
                self.assertEqual(counts["arm_a_correct"], arm_a)
                self.assertEqual(counts["arm_b_correct"], arm_b)
                code, out, _err = _run_main(bench_agent_score.main, [str(path)])
                self.assertEqual(code, 0)
                self.assertIn("PASS", out)
                self.assertIn("arm A %d/8" % arm_a, out)
                self.assertIn("arm B %d/8" % arm_b, out)
                self.assertIn(
                    "old threshold (arm A >= 7/8 and arm A > arm B) not met", out
                )
                self.assertIn("kill_rule_pass=false", out)

    def test_committed_agent_ab_validates_and_reports_threshold(self):
        path = support.ROOT / "docs" / "bench" / "agent_ab.json"
        self.assertTrue(path.is_file())
        ok, errors, counts = bench_agent_score.score_path(path)
        self.assertTrue(ok, msg=errors)
        self.assertEqual(counts["tasks_total"], 8)
        code, out, err = _run_main(bench_agent_score.main, [str(path)])
        self.assertEqual(code, 0, msg=err)
        self.assertIn("PASS", out)
        self.assertIn("arm A %d/8" % counts["arm_a_correct"], out)
        self.assertIn("arm B %d/8" % counts["arm_b_correct"], out)
        self.assertIn("old threshold", out)

    def test_invalid_documents_rejected(self):
        good = _agent_document(8, 0)
        mutations = []

        bad = copy.deepcopy(good)
        bad["schema"] = "wrong"
        mutations.append(("schema", bad))

        bad = copy.deepcopy(good)
        del bad["summary"]
        mutations.append(("summary", bad))

        bad = copy.deepcopy(good)
        bad["tasks"] = bad["tasks"][:7]
        mutations.append(("task-count", bad))

        bad = copy.deepcopy(good)
        bad["tasks"][0]["id"] = "T9"
        mutations.append(("task-id", bad))

        bad = copy.deepcopy(good)
        bad["tasks"][0]["category"] = "doc-contradiction"
        mutations.append(("category-counts", bad))

        bad = copy.deepcopy(good)
        bad["tasks"][0]["answer_key"] = "   "
        mutations.append(("answer-key", bad))

        bad = copy.deepcopy(good)
        bad["tasks"][0]["arm_a"]["answer"] = "   "
        mutations.append(("empty-answer", bad))

        bad = copy.deepcopy(good)
        bad["tasks"][0]["arm_b"].pop("answer")
        bad["tasks"][0]["arm_b"]["answers"] = ["legacy", "list"]
        mutations.append(("legacy-answers-list", bad))

        bad = copy.deepcopy(good)
        bad["tasks"][0]["arm_a"]["answer"] = ["not", "a", "string"]
        mutations.append(("answer-type", bad))

        bad = copy.deepcopy(good)
        bad["tasks"][0]["arm_a"]["correct"] = 1
        mutations.append(("correct-type", bad))

        bad = copy.deepcopy(good)
        bad["summary"]["arm_a_correct"] = 7
        mutations.append(("summary-count", bad))

        bad = copy.deepcopy(good)
        bad["summary"]["kill_rule_pass"] = False
        mutations.append(("summary-kill", bad))

        bad = _agent_document(6, 0)
        bad["summary"]["arm_a_at_least_7"] = True
        bad["summary"]["kill_rule_pass"] = True
        mutations.append(("kill-rule-lie", bad))

        bad = copy.deepcopy(good)
        bad["tasks"][0]["arm_b"]["answer"] = (
            "see " + "C:" + "/" + "Users/example/file.txt"
        )
        mutations.append(("machine-path", bad))

        temp_dir = Path(support.make_temp_dir(self))
        for name, document in mutations:
            with self.subTest(mutation=name):
                self.assertTrue(bench_agent_score.validate_document(document), name)
                path = temp_dir / ("invalid-%s.json" % name)
                _write_json(path, document)
                ok, errors, _counts = bench_agent_score.score_path(path)
                self.assertFalse(ok, name)
                self.assertTrue(errors, name)
        broken = temp_dir / "broken.json"
        broken.write_bytes(b"{not json")
        ok, errors, _counts = bench_agent_score.score_path(broken)
        self.assertFalse(ok)
        self.assertTrue(errors)
        missing = temp_dir / "missing.json"
        ok, errors, _counts = bench_agent_score.score_path(missing)
        self.assertFalse(ok)
        self.assertTrue(errors)
        code, _out, _err = _run_main(bench_agent_score.main, [str(broken)])
        self.assertEqual(code, 1)

    def test_default_path_constant(self):
        self.assertEqual(
            bench_agent_score.DEFAULT_PATH,
            support.ROOT / "docs" / "bench" / "agent_ab.json",
        )


if __name__ == "__main__":
    unittest.main()
