"""End-to-end CLI tests for onto check --staged (text, JSON, exit codes)."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

import support

from ontopunk.core import service

CODE = "def f():\n    return 1\n"
CODE2 = "def f():\n    return 2\n"


def stage(testcase, root, *paths):
    support.git_run(["add", "--"] + list(paths), root, support.git_env(testcase))


def make_repo(testcase):
    return support.make_git_repo(
        testcase,
        {
            "memory/README.md": "readme\n",
            "src/a.py": CODE,
            "memory/d/p.md": support.certified_page(
                ["src/a.py#f"],
                {"src/a.py": CODE},
                body=support.VALID_BODY,
                title="P",
                owner="team",
            ),
        },
    )


class CheckStagedCliTests(unittest.TestCase):
    def test_staged_json_and_text_parity(self):
        root = make_repo(self)
        support.write_file(root, "src/a.py", CODE2)
        stage(self, root, "src/a.py")
        expected = service.check(root, staged=True)
        result = support.run_cli(["check", "--staged", "--json"], root)
        self.assertEqual(result.code, 1)
        self.assertNotIn("\r", result.out)
        self.assertEqual(json.loads(result.out), expected)
        self.assertEqual(
            result.err, "onto: check failed: 1 violation(s), 0 lint error(s)\n"
        )

        text = support.run_cli(["check", "--staged"], root)
        self.assertEqual(text.code, 1)
        self.assertEqual(
            text.out,
            "check failed (index)\n"
            "violations:\n"
            "  d/p needs-review\n"
            "    - anchor-changed src/a.py#f\n",
        )
        self.assertEqual(
            text.err, "onto: check failed: 1 violation(s), 0 lint error(s)\n"
        )

        service.certify_page(root, "d/p")
        stage(self, root, "memory/d/p.md")
        ok = support.run_cli(["check", "--staged"], root)
        self.assertEqual(ok.code, 0, msg=ok.err)
        self.assertEqual(ok.err, "")
        self.assertEqual(ok.out, "check ok (index)\nno violations, no warnings\n")
        as_json = support.run_cli(["check", "--staged", "--json"], root)
        self.assertEqual(as_json.code, 0)
        self.assertEqual(as_json.err, "")
        self.assertEqual(json.loads(as_json.out), service.check(root, staged=True))
        self.assertTrue(json.loads(as_json.out)["ok"])

    def test_staged_warning_only_exits_0_while_full_check_exits_1(self):
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/a.py": CODE2,
                "memory/d/p.md": support.certified_page(
                    ["src/a.py#f"],
                    {"src/a.py": CODE},
                    title="P",
                    owner="team",
                ),
            },
        )
        support.write_file(root, "docs/unrelated.txt", "unrelated\n")
        stage(self, root, "docs/unrelated.txt")
        result = support.run_cli(["check", "--staged"], root)
        self.assertEqual(result.code, 0, msg=result.err)
        self.assertEqual(result.err, "")
        self.assertEqual(
            result.out,
            "check ok (index)\n"
            "warnings:\n"
            "  d/p needs-review\n"
            "    - anchor-changed src/a.py#f\n",
        )
        as_json = support.run_cli(["check", "--staged", "--json"], root)
        self.assertEqual(as_json.code, 0)
        self.assertEqual(as_json.err, "")
        payload = json.loads(as_json.out)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["snapshot"], "index")
        self.assertTrue(payload["committed"])
        self.assertEqual(payload["violations"], [])
        self.assertEqual(
            payload["warnings"],
            [
                {
                    "page": "d/p",
                    "rule": "needs-review",
                    "reasons": ["anchor-changed src/a.py#f"],
                }
            ],
        )
        full = support.run_cli(["check", "--json"], root)
        self.assertEqual(full.code, 1)
        self.assertFalse(json.loads(full.out)["ok"])
        self.assertEqual(full.out and json.loads(full.out)["snapshot"], "worktree")

    def test_staged_lint_only_exit_1(self):
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "memory/d/p.md": support.draft_page(title="Draft", owner="team"),
            },
        )
        support.write_file(
            root,
            "memory/d/p.md",
            (
                "---\n"
                "title: T\n"
                "owner: team\n"
                "status: draft\n"
                "anchors:\n"
                "color: blue\n"
                "---\n"
                "Body.\n"
            ),
        )
        stage(self, root, "memory/d/p.md")
        text = support.run_cli(["check", "--staged"], root)
        self.assertEqual(text.code, 1)
        self.assertEqual(
            text.out,
            "check failed (index)\n"
            "lint:\n"
            "memory/d/p.md:6: unknown key: color\n",
        )
        self.assertEqual(
            text.err, "onto: check failed: 0 violation(s), 1 lint error(s)\n"
        )
        as_json = support.run_cli(["check", "--staged", "--json"], root)
        self.assertEqual(as_json.code, 1)
        payload = json.loads(as_json.out)
        self.assertFalse(payload["ok"])
        self.assertEqual(
            payload["lint"],
            [{"path": "memory/d/p.md", "line": 6, "message": "unknown key: color"}],
        )

    def test_staged_errors_help_and_non_repo(self):
        help_result = support.run_cli(["check", "--help"], support.ROOT)
        self.assertEqual(help_result.code, 0)
        self.assertEqual(help_result.err, "")
        self.assertTrue(help_result.out.startswith("usage: onto "))
        for needle in ("--staged", "--json"):
            self.assertIn(needle, help_result.out)
        unknown = support.run_cli(["check", "--bogus"], support.ROOT)
        self.assertEqual(unknown.code, 2)
        self.assertEqual(unknown.out, "")
        self.assertTrue(unknown.err.strip())

        mini = support.copy_examples_mini(self)
        before = support.snapshot_tree(mini)
        text = support.run_cli(["check", "--staged"], mini)
        self.assertEqual(text.code, 2)
        self.assertEqual(text.out, "")
        self.assertEqual(text.err, "onto: not a git repository\n")
        as_json = support.run_cli(["check", "--staged", "--json"], mini)
        self.assertEqual(as_json.code, 2)
        self.assertEqual(
            json.loads(as_json.out),
            {
                "schema": "ontopunk.error/1",
                "category": "cannot-judge",
                "message": "not a git repository",
                "exit_code": 2,
            },
        )
        self.assertEqual(as_json.err, "onto: not a git repository\n")
        full = support.run_cli(["check"], mini)
        self.assertEqual(full.code, 0)
        self.assertEqual(full.err, "")
        self.assertEqual(support.snapshot_tree(mini), before)
        self.assertFalse(os.path.exists(os.path.join(mini, ".onto")))

        no_memory = support.make_git_repo(self, {"README.md": "readme\n"})
        missing = support.run_cli(["check", "--staged", "--json"], no_memory)
        self.assertEqual(missing.code, 2)
        self.assertEqual(
            json.loads(missing.out),
            {
                "schema": "ontopunk.error/1",
                "category": "cannot-judge",
                "message": "memory/ not found (run onto init)",
                "exit_code": 2,
            },
        )
        self.assertEqual(
            missing.err, "onto: memory/ not found (run onto init)\n"
        )
        missing_text = support.run_cli(["check", "--staged"], no_memory)
        self.assertEqual(missing_text.code, 2)
        self.assertEqual(missing_text.out, "")
        self.assertEqual(
            missing_text.err, "onto: memory/ not found (run onto init)\n"
        )

    def test_staged_git_failure_exit_2(self):
        root = make_repo(self)
        Path(root, ".git", "index").write_bytes(b"not a git index\n")
        result = support.run_cli(["check", "--staged", "--json"], root)
        self.assertEqual(result.code, 2)
        payload = json.loads(result.out)
        self.assertEqual(payload["schema"], "ontopunk.error/1")
        self.assertEqual(payload["category"], "cannot-judge")
        self.assertEqual(payload["exit_code"], 2)
        self.assertTrue(
            payload["message"].startswith("git failed ("), payload["message"]
        )
        self.assertEqual(result.err, "onto: %s\n" % payload["message"])

    def test_git_absent_from_path_exit_2(self):
        root = make_repo(self)
        env = os.environ.copy()
        env["PATH"] = ""
        env["PYTHONPATH"] = str(support.ROOT)
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env.pop("PYTHONIOENCODING", None)
        proc = subprocess.run(
            [sys.executable, "-m", "ontopunk", "check", "--staged", "--json"],
            cwd=root,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=60,
        )
        out = proc.stdout.decode("utf-8", "replace")
        err = proc.stderr.decode("utf-8", "replace")
        self.assertEqual(proc.returncode, 2)
        payload = json.loads(out)
        self.assertEqual(payload["schema"], "ontopunk.error/1")
        self.assertEqual(payload["category"], "cannot-judge")
        self.assertEqual(payload["exit_code"], 2)
        self.assertTrue(
            payload["message"].startswith("git failed (rev-parse): "),
            payload["message"],
        )
        self.assertNotIn(root, payload["message"])
        self.assertEqual(err, "onto: %s\n" % payload["message"])

    def test_staged_check_cli_is_read_only_and_deterministic(self):
        root = make_repo(self)
        support.write_file(root, "src/a.py", CODE2)
        stage(self, root, "src/a.py")
        before = support.snapshot_tree(root)
        first = support.run_cli(["check", "--staged", "--json"], root)
        second = support.run_cli(["check", "--staged", "--json"], root)
        self.assertEqual(first.code, 1)
        self.assertEqual(first.out, second.out)
        self.assertEqual(first.err, second.err)
        self.assertEqual(support.snapshot_tree(root), before)


if __name__ == "__main__":
    unittest.main()
