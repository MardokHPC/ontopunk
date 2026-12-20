"""Tests for the repository hygiene checker (tests/check_repo.py)."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import support

if str(support.TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(support.TESTS_DIR))

import check_repo  # noqa: E402


class CheckRepoScriptTests(unittest.TestCase):
    def test_standalone_script_exits_0_from_repo_and_other_cwd(self):
        script = str(support.TESTS_DIR / "check_repo.py")
        other = support.make_temp_dir(self)
        for cwd in (str(support.ROOT), other):
            with self.subTest(cwd=cwd):
                proc = subprocess.run(
                    [sys.executable, script],
                    cwd=cwd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=120,
                )
                detail = proc.stdout.decode("utf-8", "replace") + proc.stderr.decode(
                    "utf-8", "replace"
                )
                self.assertEqual(proc.returncode, 0, msg=detail)
                self.assertIn("check_repo: ok", proc.stdout.decode("utf-8", "replace"))


class TextScanTests(unittest.TestCase):
    def test_allowed_text(self):
        allowed = "\n".join(
            [
                "Author: Mardok <322588107+MardokHPC@users.noreply.github.com>",
                "Copy" + "right (c) 2026 " + "MardokHPC",
                "No paths, no addresses, plain prose.",
            ]
        )
        self.assertEqual(check_repo.scan_tracked_text("README.md", allowed), [])

    def test_forbidden_text_kinds_and_line_numbers(self):
        drive = "C" + ":/Users/someone"
        drive_backslash = "D" + ":" + "\\" + "repo"
        email = "someone" + "@" + "example.com"
        copyright_line = "Copy" + "right (c) 2026 " + "Mallory"
        text = "\n".join(
            [
                "clean line",
                "path " + drive,
                "win " + drive_backslash,
                "mail " + email,
                copyright_line,
            ]
        )
        found = check_repo.scan_tracked_text("notes.md", text)
        self.assertEqual(len(found), 4, found)
        self.assertIn("notes.md:2: drive-letter path", found[0])
        self.assertIn("notes.md:3: drive-letter path", found[1])
        self.assertIn("notes.md:4: non-noreply email", found[2])
        self.assertIn(email, found[2])
        self.assertIn("notes.md:5: copyright holder must be the public handle", found[3])

    def test_noreply_address_is_allowed(self):
        address = "x" + "@" + "users.noreply.github.com"
        self.assertEqual(check_repo.scan_tracked_text("a.txt", "mail " + address), [])

    def test_public_handle_copyright_allowed_and_other_holder_fails(self):
        self.assertEqual(
            check_repo.scan_tracked_text(
                "a.txt", "Copy" + "right (c) 2026 " + "MardokHPC"
            ),
            [],
        )
        problems = check_repo.scan_tracked_text(
            "a.txt", "Copy" + "right (c) 2026 " + "Some Person"
        )
        self.assertEqual(len(problems), 1)
        self.assertIn("copyright holder", problems[0])


class TrackedNamesTests(unittest.TestCase):
    def test_layer_and_state_names_rejected(self):
        self.assertEqual(
            check_repo.check_tracked_names(["README.md", "ontopunk/__init__.py"]),
            [],
        )
        for rel in (
            "QAGENTS.md",
            "QDEVhandoff.md",
            "QSTATE.md",
            "QVERSION",
            "QPROJECT.json",
            "sub/QHANDOFF.md",
            ".onto/notes.jsonl",
            "Qbench/x.json",
        ):
            with self.subTest(rel=rel):
                problems = check_repo.check_tracked_names([rel])
                self.assertEqual(len(problems), 1)
                self.assertIn(rel, problems[0])


class PythonSyntaxTests(unittest.TestCase):
    def test_feature_version_3_8_guard(self):
        root = support.make_temp_dir(self)
        support.write_file(root, "tests/ok.py", "def f(x):\n    return [x]\n")
        self.assertEqual(check_repo.check_python_syntax(root), [])
        modern_source = (
            "def f(x):" + chr(10)
            + "    match x:" + chr(10)
            + "        case 1:" + chr(10)
            + "            return 1" + chr(10)
        )
        support.write_file(root, "tests/modern.py", modern_source)
        issues = check_repo.check_python_syntax(root)
        self.assertTrue(
            any("tests/modern.py" in item and "3.8" in item for item in issues),
            issues,
        )
        support.write_file(root, "tests/binary.py", b"\xff\xfe\x00")
        issues = check_repo.check_python_syntax(root)
        self.assertTrue(
            any("tests/binary.py" in item and "UTF-8" in item for item in issues),
            issues,
        )

    def test_compile_error_detected(self):
        root = support.make_temp_dir(self)
        support.write_file(root, "tests/bad.py", "return 1\n")
        issues = check_repo.check_python_syntax(root)
        self.assertTrue(any("tests/bad.py" in item for item in issues), issues)


class MarkdownLinkTests(unittest.TestCase):
    def test_relative_links_resolve(self):
        root = support.make_temp_dir(self)
        support.write_file(root, "docs/guide.md", "# Guide\n")
        support.write_file(
            root,
            "README.md",
            "See [guide](docs/guide.md#section), [web](https://example.com) and "
            "[self](#top).\n",
        )
        support.write_file(
            root,
            "docs/index.md",
            "Back to [readme](../README.md) and [broken](missing.md).\n",
        )
        problems = check_repo.check_markdown_links(root)
        self.assertEqual(len(problems), 1, problems)
        self.assertIn("docs/index.md:1", problems[0])
        self.assertIn("missing.md", problems[0])

    def test_links_ok_when_all_resolve(self):
        root = support.make_temp_dir(self)
        support.write_file(root, "docs/guide.md", "[up](../README.md)\n")
        support.write_file(root, "README.md", "[guide](docs/guide.md)\n")
        self.assertEqual(check_repo.check_markdown_links(root), [])


def git_env(case):
    config_dir = support.make_temp_dir(case)
    support.write_file(config_dir, "empty.gitconfig", "")
    env = os.environ.copy()
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.path.join(config_dir, "empty.gitconfig")
    return env


def init_git_repo(case, root):
    if shutil.which("git") is None:
        case.skipTest("git is not available")
    env = git_env(case)
    proc = subprocess.run(
        ["git", "init", "-q", root],
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=60,
    )
    if proc.returncode != 0:
        case.skipTest("git init failed: %s" % proc.stderr.decode("utf-8", "replace"))
    return env


class RunAllTests(unittest.TestCase):
    def test_no_tracked_files_skips_tracked_scans(self):
        root = support.make_temp_dir(self)
        init_git_repo(self, root)
        support.write_file(root, "tests/ok.py", "x = 1\n")
        support.write_file(root, "docs/contracts.md", "# Contracts\n")
        problems, notes = check_repo.run_all(root)
        self.assertEqual(problems, [])
        self.assertTrue(any("no tracked files" in note for note in notes), notes)

    def test_syntax_failure_reported_even_without_tracked_files(self):
        root = support.make_temp_dir(self)
        init_git_repo(self, root)
        support.write_file(root, "tests/bad.py", "def broken(:\n")
        problems, notes = check_repo.run_all(root)
        self.assertTrue(any("tests/bad.py" in item for item in problems), problems)
        self.assertTrue(any("no tracked files" in note for note in notes), notes)

    def test_git_failure_is_reported_not_silently_skipped(self):
        root = support.make_temp_dir(self)
        support.write_file(root, "tests/ok.py", "x = 1\n")
        problems, notes = check_repo.run_all(root)
        self.assertTrue(
            any("git ls-files failed" in item for item in problems), problems
        )
        self.assertFalse(any("no tracked files" in note for note in notes), notes)

    def test_broken_git_dir_reported_and_missing_git_is_an_error(self):
        root = support.make_temp_dir(self)
        (Path(root) / ".git").mkdir()
        support.write_file(root, "tests/ok.py", "x = 1\n")
        problems, notes = check_repo.run_all(root)
        self.assertTrue(
            any("git ls-files failed" in item for item in problems), problems
        )
        self.assertFalse(any("no tracked files" in note for note in notes), notes)
        with mock.patch.object(
            check_repo.subprocess, "run", side_effect=OSError("git missing")
        ):
            tracked, error = check_repo.tracked_files(root)
        self.assertEqual(tracked, [])
        self.assertIn("cannot run git ls-files", error)

    def test_tracked_text_scanned_with_git(self):
        root = support.make_temp_dir(self)
        env = init_git_repo(self, root)
        support.write_file(
            root, "notes.txt", "contact " + "user" + "@" + "example.com" + "\n"
        )
        add = subprocess.run(
            ["git", "-C", root, "add", "-A"],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=60,
        )
        self.assertEqual(add.returncode, 0, msg=add.stderr.decode("utf-8", "replace"))
        tracked, error = check_repo.tracked_files(root)
        self.assertIsNone(error)
        self.assertEqual(tracked, ["notes.txt"])
        problems, notes = check_repo.run_all(root)
        self.assertEqual(notes, [])
        self.assertTrue(
            any("notes.txt" in item and "non-noreply email" in item for item in problems),
            problems,
        )


if __name__ == "__main__":
    unittest.main()
