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
        drive = "C" + ":" + "/" + "Users/someone"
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

    def test_legal_holder_allowed_only_in_license_file(self):
        holder = "Tai" + "ola " + "Simo" + "ne (MardokHPC)"
        line = "Copy" + "right (c) 2026 " + holder
        self.assertEqual(check_repo.scan_tracked_text("LICENSE", line), [])
        problems = check_repo.scan_tracked_text("README.md", line)
        self.assertEqual(len(problems), 1)
        self.assertIn("copyright holder", problems[0])

    def test_secret_like_patterns_detected(self):
        github_token = "ghp_" + "A" * 24
        openai_key = "sk-" + "B" * 24
        aws_key = "AKIA" + "C" * 16
        text = "\n".join(
            [
                "clean line",
                "token " + github_token,
                "key " + openai_key,
                "aws " + aws_key,
            ]
        )
        found = check_repo.scan_tracked_text("notes.txt", text)
        self.assertEqual(len(found), 3, found)
        self.assertIn("notes.txt:2: secret-like GitHub token pattern", found[0])
        self.assertIn("notes.txt:3: secret-like OpenAI-style key pattern", found[1])
        self.assertIn("notes.txt:4: secret-like AWS access key id pattern", found[2])
        self.assertEqual(
            check_repo.scan_tracked_text("notes.txt", "plain text, no secrets"), []
        )

    def test_private_key_armor_and_test_learn_allowlist(self):
        armor = "-----BEGIN RSA " + "PRIVATE KEY-----"
        block_armor = "-----BEGIN PGP " + "PRIVATE KEY BLOCK-----"
        self.assertEqual(
            check_repo.scan_tracked_text("tests/test_learn.py", armor), []
        )
        self.assertEqual(
            check_repo.scan_tracked_text("tests/test_learn.py", block_armor), []
        )
        for rel in ("notes.txt", "tests/test_check_repo.py"):
            with self.subTest(rel=rel):
                found = check_repo.scan_tracked_text(rel, armor)
                self.assertTrue(
                    any("private-key armor is not allowed" in item for item in found),
                    found,
                )

    def test_unix_home_patterns_and_generic_fixture_allowlist(self):
        users_path = "/" + "Users/someone/file.txt"
        home_path = "/" + "home/someone/file.txt"
        generic = "/" + "home/dev/repo"
        found = check_repo.scan_tracked_text(
            "notes.txt", "a " + users_path + "\nb " + home_path
        )
        self.assertEqual(len(found), 2, found)
        self.assertIn("notes.txt:1: unix home path is not allowed", found[0])
        self.assertIn(users_path, found[0])
        self.assertIn("notes.txt:2: unix home path is not allowed", found[1])
        self.assertIn(home_path, found[1])
        self.assertEqual(
            check_repo.scan_tracked_text(
                "ui/src/lib/format.test.ts",
                "expect(basename('" + generic + "')).toBe('repo');",
            ),
            [],
        )
        other = check_repo.scan_tracked_text("notes.txt", generic)
        self.assertTrue(any("unix home path" in item for item in other), other)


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

    def test_ignorable_paths_rejected(self):
        self.assertEqual(
            check_repo.check_tracked_names(
                ["README.md", "ontopunk/__init__.py", "ui/src/App.tsx"]
            ),
            [],
        )
        for rel in (
            "module.pyc",
            "pkg/__pycache__/module.py",
            "ui/node_modules/react/index.js",
            "ui/src-tauri/target/release/ontopunk-desktop.exe",
            "dist/app.js",
            ".env",
            ".onto/usage.json",
        ):
            with self.subTest(rel=rel):
                problems = check_repo.check_tracked_names([rel])
                self.assertEqual(len(problems), 1, problems)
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

    def test_root_install_script_is_scanned(self):
        root = support.make_temp_dir(self)
        support.write_file(root, "install_onto.py", "def ok():\n    return 1\n")
        self.assertIn("install_onto.py", check_repo.iter_python_sources(root))
        self.assertEqual(check_repo.check_python_syntax(root), [])
        support.write_file(root, "install_onto.py", "def broken(:\n")
        issues = check_repo.check_python_syntax(root)
        self.assertTrue(any("install_onto.py" in item for item in issues), issues)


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


class UiChecksTests(unittest.TestCase):
    def make_ui_tree(self):
        root = support.make_temp_dir(self)
        support.write_file(root, "ui/package-lock.json", "{}\n")
        support.write_file(root, "ui/src-tauri/Cargo.lock", "# lock\n")
        support.write_file(
            root,
            "ui/src-tauri/rust-toolchain.toml",
            '[toolchain]\nchannel = "1.99.0"\nprofile = "minimal"\n',
        )
        support.write_file(
            root,
            "ui/src/App.tsx",
            "export function App() { return <main>ok</main>; }\n",
        )
        support.write_file(root, "ui/src/styles/app.css", ".app { color: black; }\n")
        support.write_file(root, "ui/src-tauri/src/main.rs", "fn main() {}\n")
        return root

    def test_clean_ui_tree_passes(self):
        root = self.make_ui_tree()
        self.assertEqual(check_repo.check_ui(root), [])
        self.assertEqual(check_repo.check_ui_required_files(root), [])
        self.assertEqual(check_repo.check_ui_sources(root), [])

    def test_missing_ui_tree_is_ignored(self):
        root = support.make_temp_dir(self)
        self.assertEqual(check_repo.check_ui(root), [])

    def test_ui_source_patterns_detected(self):
        cases = (
            ("ui/src/App.tsx", 'const url = "http://example.com";\n', "remote-url"),
            ("ui/src/App.tsx", 'const url = "https://example.com";\n', "remote-url"),
            (
                "ui/src/App.tsx",
                'const x = <div dangerouslySetInnerHTML={{__html: "x"}} />;\n',
                "dangerouslySetInnerHTML",
            ),
            ("ui/src/lib/net.ts", "const req = new XMLHttpRequest();\n", "XMLHttpRequest"),
            ("ui/src/lib/net.ts", "const ws = new WebSocket(url);\n", "WebSocket"),
            ("ui/src/lib/net.ts", "const es = new EventSource(url);\n", "EventSource"),
            ("ui/src/lib/net.ts", "navigator.sendBeacon(url, data);\n", "sendBeacon"),
            ("ui/src/lib/net.ts", "const r = await fetch(url);\n", "fetch("),
            (
                "ui/src-tauri/src/onto.rs",
                'let url = "https://example.com";\n',
                "remote-url",
            ),
            (
                "ui/src/styles/app.css",
                '@import "https://example.com/x.css";\n',
                "remote-url",
            ),
        )
        for rel, content, label in cases:
            with self.subTest(rel=rel, label=label):
                root = self.make_ui_tree()
                support.write_file(root, rel, content)
                problems = check_repo.check_ui(root)
                self.assertTrue(
                    any(
                        rel in problem
                        and ":1:" in problem
                        and "forbidden UI pattern: " + label in problem
                        for problem in problems
                    ),
                    problems,
                )

    def test_clean_ui_text_does_not_trigger(self):
        root = self.make_ui_tree()
        support.write_file(
            root,
            "ui/src/lib/plain.ts",
            'export const label = "plain text";\n'
            "export function helper(value: number): number { return value + 1; }\n",
        )
        support.write_file(
            root,
            "ui/src-tauri/src/plain.rs",
            "pub fn helper(value: u32) -> u32 { value + 1 }\n",
        )
        self.assertEqual(check_repo.check_ui(root), [])

    def test_missing_ui_required_files_reported(self):
        for rel in check_repo.UI_REQUIRED_FILES:
            with self.subTest(rel=rel):
                root = self.make_ui_tree()
                os.remove(os.path.join(root, *rel.split("/")))
                problems = check_repo.check_ui(root)
                self.assertTrue(
                    any(
                        rel in problem and "missing UI required file" in problem
                        for problem in problems
                    ),
                    problems,
                )

    def test_run_all_includes_ui_checks(self):
        root = self.make_ui_tree()
        init_git_repo(self, root)
        support.write_file(
            root,
            "ui/src/App.tsx",
            'export const url = "https://example.com";\n',
        )
        problems, notes = check_repo.run_all(root)
        self.assertTrue(
            any("ui/src/App.tsx" in problem and "remote-url" in problem for problem in problems),
            problems,
        )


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
