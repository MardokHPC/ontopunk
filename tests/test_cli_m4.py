"""End-to-end CLI tests for onto learn (text, JSON, exit codes, isolation)."""

from __future__ import annotations

import json
import os
import unittest
from pathlib import Path

import support

from ontopunk.core import service


def snippets_path(root):
    return Path(root) / ".onto" / "learned" / "snippets.jsonl"


def read_snippets(root):
    data = snippets_path(root).read_bytes()
    if not data:
        return []
    return [json.loads(line) for line in data.decode("utf-8").splitlines()]


def error_payload(message):
    return {
        "schema": "ontopunk.error/1",
        "category": "cannot-judge",
        "message": message,
        "exit_code": 2,
    }


class LearnCliTests(unittest.TestCase):
    def make_repo(self):
        return support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "docs/guide.md": "Retry: delays double.\n",
                "src/a.py": "# Trap: never post twice\n",
            },
            message="Retry: initial commit",
        )

    def test_learn_text_json_byte_identical_and_only_learned_written(self):
        root = self.make_repo()
        before = support.snapshot_tree(root)
        text = support.run_cli(["learn"], root)
        self.assertEqual(text.code, 0, msg=text.err)
        self.assertEqual(text.err, "")
        self.assertEqual(
            text.out,
            "learned 3 snippets (doc 1, comment 1, commit 1) -> "
            ".onto/learned/snippets.jsonl\n",
        )
        self.assertNotIn("\r", text.out)
        first_bytes = snippets_path(root).read_bytes()
        records = read_snippets(root)
        self.assertEqual(len(records), 3)
        self.assertEqual([r["id"] for r in records], sorted(r["id"] for r in records))

        after = support.snapshot_tree(root)
        changed = {
            key
            for key in set(before) | set(after)
            if before.get(key) != after.get(key)
        }
        self.assertEqual(
            changed,
            {".onto/", ".onto/learned/", ".onto/learned/snippets.jsonl"},
        )

        result = support.run_cli(["learn", "--json"], root)
        self.assertEqual(result.code, 0, msg=result.err)
        self.assertEqual(result.err, "")
        self.assertNotIn("\r", result.out)
        payload = json.loads(result.out)
        self.assertEqual(payload["schema"], "ontopunk.learn/1")
        self.assertEqual(payload["history"], 200)
        self.assertEqual(payload["include"], [])
        self.assertEqual(payload["exclude"], [])
        self.assertEqual(payload["path"], ".onto/learned/snippets.jsonl")
        self.assertEqual(
            payload["counts"],
            {"total": 3, "doc": 1, "comment": 1, "commit": 1, "suppressed": 0},
        )
        self.assertEqual(payload["snippets"], records)
        self.assertEqual(snippets_path(root).read_bytes(), first_bytes)
        self.assertEqual(payload, service.learn(root))
        self.assertEqual(snippets_path(root).read_bytes(), first_bytes)

        candidates = json.loads(
            support.run_cli(["candidates", "--json"], root).out
        )
        self.assertEqual(
            [item["id"] for item in candidates["candidates"]],
            [record["id"] for record in records],
        )
        self.assertTrue(
            all(
                item["kind"] == "snippet" and item["state"] == "fresh"
                for item in candidates["candidates"]
            )
        )

    def test_learn_include_exclude_and_history_options(self):
        root = self.make_repo()
        result = support.run_cli(
            [
                "learn",
                "--include",
                "docs/**",
                "--include",
                "src/**",
                "--exclude",
                "src/**",
                "--json",
            ],
            root,
        )
        self.assertEqual(result.code, 0, msg=result.err)
        self.assertEqual(result.err, "")
        payload = json.loads(result.out)
        self.assertEqual(payload["include"], ["docs/**", "src/**"])
        self.assertEqual(payload["exclude"], ["src/**"])
        self.assertEqual(
            payload["counts"],
            {"total": 2, "doc": 1, "comment": 0, "commit": 1, "suppressed": 0},
        )
        self.assertEqual(
            {record["text"] for record in payload["snippets"]},
            {"Retry: delays double.", "Retry: initial commit"},
        )

        support.git_commit(self, root, "Second: must never miss")
        limited = support.run_cli(["learn", "--history", "1", "--json"], root)
        self.assertEqual(limited.code, 0, msg=limited.err)
        self.assertEqual(limited.err, "")
        payload = json.loads(limited.out)
        self.assertEqual(payload["history"], 1)
        self.assertEqual(payload["counts"]["commit"], 1)
        commit_texts = {
            record["text"]
            for record in payload["snippets"]
            if record["source_kind"] == "commit"
        }
        self.assertEqual(commit_texts, {"Second: must never miss"})

        all_history = support.run_cli(["learn", "--json"], root)
        self.assertEqual(all_history.code, 0, msg=all_history.err)
        self.assertEqual(json.loads(all_history.out)["counts"]["commit"], 2)

    def test_learn_exit_codes_help_and_never_exit_1(self):
        empty = support.make_temp_dir(self)
        text = support.run_cli(["learn"], empty)
        self.assertEqual(text.code, 2)
        self.assertEqual(text.out, "")
        self.assertEqual(text.err, "onto: memory/ not found (run onto init)\n")
        missing = support.run_cli(["learn", "--json"], empty)
        self.assertEqual(missing.code, 2)
        self.assertEqual(
            json.loads(missing.out),
            error_payload("memory/ not found (run onto init)"),
        )
        self.assertEqual(
            missing.err, "onto: memory/ not found (run onto init)\n"
        )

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
                "docs/guide.md": "Retry: delays double.\n",
            },
        )
        lint_repo = support.run_cli(["learn", "--json"], root)
        self.assertEqual(lint_repo.code, 0, msg=lint_repo.err)
        self.assertEqual(lint_repo.err, "")
        self.assertEqual(json.loads(lint_repo.out)["counts"]["doc"], 1)

        cases = [
            (
                ["learn", "--history", "0", "--json"],
                "history must be a positive integer",
            ),
            (["learn", "--include", "", "--json"], "invalid include glob: ''"),
            (["learn", "--exclude", "", "--json"], "invalid exclude glob: ''"),
        ]
        for args, message in cases:
            with self.subTest(args=args):
                result = support.run_cli(args, root)
                self.assertEqual(result.code, 2)
                self.assertEqual(json.loads(result.out), error_payload(message))
                self.assertEqual(result.err, "onto: %s\n" % message)

        text_error = support.run_cli(["learn", "--history", "0"], root)
        self.assertEqual(text_error.code, 2)
        self.assertEqual(text_error.out, "")
        self.assertEqual(
            text_error.err, "onto: history must be a positive integer\n"
        )
        argparse = support.run_cli(["learn", "--history", "abc"], root)
        self.assertEqual(argparse.code, 2)
        self.assertEqual(argparse.out, "")
        self.assertIn("invalid int value", argparse.err)
        unknown = support.run_cli(["learn", "--bogus"], root)
        self.assertEqual(unknown.code, 2)
        self.assertEqual(unknown.out, "")
        self.assertTrue(unknown.err.strip())

        help_result = support.run_cli(["learn", "--help"], support.ROOT)
        self.assertEqual(help_result.code, 0)
        self.assertEqual(help_result.err, "")
        self.assertTrue(help_result.out.startswith("usage: onto "))
        for needle in ("--history", "--include", "--exclude", "--json"):
            self.assertIn(needle, help_result.out)
        self.assertNotIn("\r", help_result.out)

    def test_learn_write_failure_exit_2(self):
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "docs/guide.md": "Retry: delays double.\n",
                ".onto/learned": "blocking file\n",
            },
        )
        result = support.run_cli(["learn", "--json"], root)
        self.assertEqual(result.code, 2)
        payload = json.loads(result.out)
        self.assertEqual(payload["schema"], "ontopunk.error/1")
        self.assertEqual(payload["category"], "cannot-judge")
        self.assertEqual(payload["exit_code"], 2)
        self.assertTrue(
            payload["message"].startswith(
                "cannot write .onto/learned/snippets.jsonl: "
            ),
            payload["message"],
        )
        self.assertEqual(result.err, "onto: %s\n" % payload["message"])

    def test_learn_on_examples_mini_copy_is_isolated(self):
        mini = str(support.ROOT / "examples" / "mini")
        original_before = support.snapshot_tree(mini)
        repo = support.copy_examples_mini(self)
        before = support.snapshot_tree(repo)
        result = support.run_cli(["learn", "--json"], repo)
        self.assertEqual(result.code, 0, msg=result.err)
        self.assertEqual(result.err, "")
        payload = json.loads(result.out)
        self.assertEqual(payload["schema"], "ontopunk.learn/1")
        records = read_snippets(repo)
        self.assertEqual(payload["snippets"], records)
        self.assertEqual(payload["counts"]["total"], len(records))
        first_bytes = snippets_path(repo).read_bytes()
        second = support.run_cli(["learn"], repo)
        self.assertEqual(second.code, 0, msg=second.err)
        self.assertEqual(second.err, "")
        self.assertEqual(snippets_path(repo).read_bytes(), first_bytes)
        after = support.snapshot_tree(repo)
        changed = {
            key
            for key in set(before) | set(after)
            if before.get(key) != after.get(key)
        }
        self.assertTrue(
            changed <= {".onto/", ".onto/learned/", ".onto/learned/snippets.jsonl"},
            changed,
        )
        self.assertEqual(support.snapshot_tree(mini), original_before)
        self.assertFalse(os.path.exists(os.path.join(mini, ".onto")))


if __name__ == "__main__":
    unittest.main()
