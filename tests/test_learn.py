"""Tests for learn extractors, cache rebuild, limits, suppression and staleness."""

from __future__ import annotations

import datetime
import hashlib
import importlib
import json
import os
import unittest
from pathlib import Path
from unittest import mock

import support

from ontopunk.core import candidates, gitscan, model, service

learn = importlib.import_module("ontopunk.core.learn")

FIXED_TS = int(
    datetime.datetime(
        2026, 1, 2, 3, 4, 5, tzinfo=datetime.timezone.utc
    ).timestamp()
)
LATER_TS = int(
    datetime.datetime(
        2026, 2, 3, 4, 5, 6, tzinfo=datetime.timezone.utc
    ).timestamp()
)
LATER_DATE = "2026-02-03T04:05:06+0000"


def snippets_path(root):
    return Path(root) / ".onto" / "learned" / "snippets.jsonl"


def read_snippets(root):
    data = snippets_path(root).read_bytes()
    if not data:
        return []
    return [json.loads(line) for line in data.decode("utf-8").splitlines()]


def snippets_by_text(payload):
    return {record["text"]: record for record in payload["snippets"]}


class DocExtractorTests(unittest.TestCase):
    def test_doc_patterns_markers_terms_and_line_numbers(self):
        body = (
            "# Guide\n"
            "Retry: delays double per attempt.\n"
            "- **Ledger** - refunds are posted once.\n"
            "> 1. This must never happen.\n"
            "This is an invariant rule.\n"
            "- This is a trap for callers.\n"
            "A decision was made.\n"
            "> Retry because it works.\n"
            "Result -> next step.\n"
            "It never fails.\n"
            "> - Quoted: marker nested.\n"
            "plain line without pattern\n"
        )
        root = support.make_git_repo(
            self,
            {"memory/README.md": "readme\n", "docs/rules.md": body},
            message="chore",
        )
        payload = service.learn(root)
        self.assertEqual(payload["counts"]["doc"], 10)
        self.assertEqual(payload["counts"]["comment"], 0)
        self.assertEqual(payload["counts"]["commit"], 0)
        by_text = snippets_by_text(payload)
        expected = {
            "Retry: delays double per attempt.": ("Retry", 2),
            "**Ledger** - refunds are posted once.": ("Ledger", 3),
            "This must never happen.": ("", 4),
            "This is an invariant rule.": ("", 5),
            "This is a trap for callers.": ("", 6),
            "A decision was made.": ("", 7),
            "Retry because it works.": ("", 8),
            "Result -> next step.": ("", 9),
            "It never fails.": ("", 10),
            "Quoted: marker nested.": ("Quoted", 11),
        }
        self.assertEqual(set(by_text), set(expected))
        for text, (term, line_no) in expected.items():
            with self.subTest(text=text):
                record = by_text[text]
                self.assertEqual(record["kind"], "snippet")
                self.assertEqual(record["source_kind"], "doc")
                self.assertEqual(record["source_path"], "docs/rules.md")
                self.assertEqual(
                    record["source_ref"], "docs/rules.md:%d" % line_no
                )
                self.assertEqual(record["term"], term)
                self.assertEqual(record["source_time"], FIXED_TS)
                self.assertEqual(record["id"], learn.snippet_id(
                    "doc", "docs/rules.md", "docs/rules.md:%d" % line_no, text
                ))
        self.assertNotIn("plain line without pattern", by_text)

    def test_tracked_and_untracked_file_rules(self):
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "docs/tracked.md": "Tracked: doc line.\n",
                "docs/notes.txt": "Tracked text: txt line.\n",
            },
            message="chore",
        )
        support.write_file(root, "docs/untracked.md", "Untracked: md line.\n")
        support.write_file(root, "docs/untracked.txt", "Untracked: txt line.\n")
        support.write_file(root, "src/untracked.py", "# Untracked: comment.\n")
        payload = service.learn(root)
        texts = {record["text"]: record for record in payload["snippets"]}
        self.assertEqual(
            set(texts),
            {
                "Tracked: doc line.",
                "Tracked text: txt line.",
                "Untracked: md line.",
            },
        )
        self.assertEqual(texts["Tracked: doc line."]["source_time"], FIXED_TS)
        self.assertEqual(texts["Tracked text: txt line."]["source_time"], FIXED_TS)
        self.assertEqual(texts["Untracked: md line."]["source_time"], 0)

    def test_non_git_project_untracked_rules_and_source_time_zero(self):
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "docs/guide.md": "Retry: non git.\n",
                "src/a.py": "# Trap: non git comment\n",
            },
        )
        payload = service.learn(root)
        self.assertEqual(
            {record["text"] for record in payload["snippets"]},
            {"Retry: non git."},
        )
        self.assertEqual(payload["counts"]["doc"], 1)
        self.assertEqual(payload["counts"]["comment"], 0)
        self.assertEqual(payload["counts"]["commit"], 0)
        self.assertEqual(payload["snippets"][0]["source_time"], 0)

    def test_untracked_gitignored_markdown_is_skipped(self):
        root = support.make_git_repo(
            self,
            {
                ".gitignore": ".onto/\ndocs/ignored.md\n",
                "memory/README.md": "readme\n",
            },
            message="chore",
        )
        support.write_file(root, "docs/ignored.md", "Ignored: must never scan.\n")
        support.write_file(root, "docs/kept.md", "Kept: untracked scan.\n")
        payload = service.learn(root)
        self.assertEqual(
            {record["text"] for record in payload["snippets"]},
            {"Kept: untracked scan."},
        )

    def test_paths_with_spaces_and_non_ascii_source_time(self):
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "docs/café rules.md": "Retry: unicode path.\n",
            },
            message="chore",
        )
        payload = service.learn(root)
        self.assertEqual(len(payload["snippets"]), 1)
        record = payload["snippets"][0]
        self.assertEqual(record["source_path"], "docs/café rules.md")
        self.assertEqual(record["source_ref"], "docs/café rules.md:1")
        self.assertEqual(record["source_time"], FIXED_TS)

    def test_crlf_source_hash_and_line_numbers(self):
        raw = b"# Title\r\nRetry: crlf rule.\r\nplain\r\n"
        root = support.make_git_repo(
            self,
            {"memory/README.md": "readme\n", "docs/crlf.md": raw},
            message="chore",
        )
        payload = service.learn(root)
        record = payload["snippets"][0]
        self.assertEqual(record["text"], "Retry: crlf rule.")
        self.assertEqual(record["source_ref"], "docs/crlf.md:2")
        expected_sha = hashlib.sha256(
            raw.replace(b"\r\n", b"\n")
        ).hexdigest()
        self.assertEqual(record["source_sha256"], expected_sha)
        self.assertNotIn("\r", record["text"])

    def test_colon_term_label_rules(self):
        label_60 = "a" * 60
        label_61 = "a" * 61
        body = "\n".join(
            [
                "one two three four five six: six tokens.",
                "one two three four five six seven: seven tokens.",
                label_60 + ": sixty chars.",
                label_61 + ": sixty one chars.",
                "`Retry`: backtick prefix.",
                "Retry {v2}: brace prefix.",
                "Retry, policy: comma prefix.",
                "Retry (v2): paren prefix.",
                "_Retry: leading underscore.",
                "retry_policy-v2: allowed punctuation.",
                "Retry: this must never fail.",
                "**Ledger** - this must never post twice.",
                "**Retry: policy** - bold label with colon.",
                "`Retry`: This must never happen.",
            ]
        ) + "\n"
        root = support.make_git_repo(
            self,
            {"memory/README.md": "readme\n", "docs/terms.md": body},
            message="chore",
        )
        payload = service.learn(root)
        by_text = snippets_by_text(payload)
        self.assertEqual(
            set(by_text),
            {
                "one two three four five six: six tokens.",
                label_60 + ": sixty chars.",
                "retry_policy-v2: allowed punctuation.",
                "Retry: this must never fail.",
                "**Ledger** - this must never post twice.",
                "**Retry: policy** - bold label with colon.",
                "`Retry`: This must never happen.",
            },
        )
        self.assertEqual(
            by_text["one two three four five six: six tokens."]["term"],
            "one two three four five six",
        )
        self.assertEqual(
            by_text[label_60 + ": sixty chars."]["term"], label_60
        )
        self.assertEqual(
            by_text["retry_policy-v2: allowed punctuation."]["term"],
            "retry_policy-v2",
        )
        self.assertEqual(
            by_text["Retry: this must never fail."]["term"], "Retry"
        )
        self.assertEqual(
            by_text["**Ledger** - this must never post twice."]["term"],
            "Ledger",
        )
        self.assertEqual(
            by_text["**Retry: policy** - bold label with colon."]["term"],
            "Retry: policy",
        )
        self.assertEqual(
            by_text["`Retry`: This must never happen."]["term"], ""
        )

    def test_id_fields_order_and_no_absolute_paths(self):
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "docs/one.md": "Retry: one line.\n",
            },
            message="chore",
        )
        payload = service.learn(root)
        record = payload["snippets"][0]
        expected_text = "Retry: one line."
        expected_ref = "docs/one.md:1"
        expected_id = hashlib.sha256(
            (
                "snippet\x00doc\x00docs/one.md\x00%s\x00%s"
                % (expected_ref, expected_text)
            ).encode("utf-8")
        ).hexdigest()[:12]
        expected_sha = hashlib.sha256(b"Retry: one line.\n").hexdigest()
        expected = {
            "id": expected_id,
            "kind": "snippet",
            "source_kind": "doc",
            "source_path": "docs/one.md",
            "source_ref": expected_ref,
            "source_sha256": expected_sha,
            "source_time": FIXED_TS,
            "text": expected_text,
            "term": "Retry",
        }
        self.assertEqual(record, expected)
        self.assertEqual(
            list(record.keys()),
            [
                "id",
                "kind",
                "source_kind",
                "source_path",
                "source_ref",
                "source_sha256",
                "source_time",
                "text",
                "term",
            ],
        )
        raw = snippets_path(root).read_bytes()
        self.assertEqual(
            raw, (json.dumps(expected, ensure_ascii=True) + "\n").encode("utf-8")
        )
        self.assertNotIn(root.encode("utf-8"), raw)
        self.assertNotIn("\\", record["source_path"])


class GitRootTests(unittest.TestCase):
    def test_nested_project_inside_parent_repo_behaves_as_non_git(self):
        parent = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "nested/memory/README.md": "readme\n",
                "nested/docs/guide.md": "Retry: nested doc.\n",
                "nested/src/a.py": "# Trap: nested comment.\n",
            },
            message="Retry: parent commit",
        )
        nested = os.path.join(parent, "nested")
        self.assertIsNone(gitscan.head_commit(nested))
        note = service.note(
            nested, "nested note", domain="d", anchors=("src/a.py",)
        )
        self.assertIsNone(note["created_commit"])
        payload = service.learn(nested)
        self.assertEqual(payload["counts"]["doc"], 1)
        self.assertEqual(payload["counts"]["comment"], 0)
        self.assertEqual(payload["counts"]["commit"], 0)
        self.assertEqual(
            {record["text"] for record in payload["snippets"]},
            {"Retry: nested doc."},
        )
        record = payload["snippets"][0]
        self.assertEqual(record["source_path"], "docs/guide.md")
        self.assertEqual(record["source_time"], 0)
        self.assertNotIn("Retry: parent commit", snippets_by_text(payload))


class CommentExtractorTests(unittest.TestCase):
    def test_python_docstring_and_comment_lines(self):
        source = (
            '"""Module summary line.\n'
            "\n"
            "# Trap: inside docstring is not a comment\n"
            'More details."""\n'
            "\n"
            "def f():\n"
            '    """Return the delay."""\n'
            "    # Ledger: post once.\n"
            "    # - This must never happen.\n"
            "    # plain comment\n"
            "    return 1\n"
        )
        root = support.make_git_repo(
            self,
            {"memory/README.md": "readme\n", "src/mod.py": source},
            message="chore",
        )
        payload = service.learn(root)
        self.assertEqual(payload["counts"]["comment"], 2)
        by_text = snippets_by_text(payload)
        self.assertEqual(
            set(by_text),
            {
                "Ledger: post once.",
                "This must never happen.",
            },
        )
        self.assertEqual(by_text["Ledger: post once."]["term"], "Ledger")
        self.assertEqual(
            by_text["Ledger: post once."]["source_ref"], "src/mod.py:8"
        )
        self.assertEqual(
            by_text["This must never happen."]["source_ref"], "src/mod.py:9"
        )
        self.assertNotIn("Module summary line.", by_text)
        self.assertNotIn("Trap: inside docstring is not a comment", by_text)
        self.assertNotIn("Return the delay.", by_text)

    def test_python_docstring_requires_pattern_and_ignores_later_docstrings(self):
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/plain.py": (
                    '"""Module summary without pattern."""\n'
                    "\n"
                    "class Sample:\n"
                    '    """Retry: class docstring matches but is not first."""\n'
                ),
                "src/keyword.py": '"""This must never run twice."""\n',
                "src/colon.py": '"""Retry policy: doubles per attempt."""\n',
                "src/bold.py": '"""**Ledger** - posted once."""\n',
                "src/fake_comment.py": (
                    '"""Module docstring.\n'
                    "\n"
                    "# Trap: inside docstring not a comment\n"
                    '"""\n'
                    "# Trap: real comment line.\n"
                ),
            },
            message="chore",
        )
        payload = service.learn(root)
        by_text = snippets_by_text(payload)
        self.assertEqual(
            set(by_text),
            {
                "This must never run twice.",
                "Retry policy: doubles per attempt.",
                "**Ledger** - posted once.",
                "Trap: real comment line.",
            },
        )
        self.assertEqual(by_text["This must never run twice."]["term"], "")
        self.assertEqual(
            by_text["Retry policy: doubles per attempt."]["term"], "Retry policy"
        )
        self.assertEqual(by_text["**Ledger** - posted once."]["term"], "Ledger")
        self.assertEqual(by_text["Trap: real comment line."]["term"], "Trap")
        self.assertEqual(
            by_text["Trap: real comment line."]["source_ref"],
            "src/fake_comment.py:5",
        )
        self.assertEqual(
            by_text["Retry policy: doubles per attempt."]["source_ref"],
            "src/colon.py:1",
        )
        self.assertEqual(by_text["**Ledger** - posted once."]["source_ref"], "src/bold.py:1")
        self.assertNotIn("Module summary without pattern.", by_text)
        self.assertNotIn("Trap: inside docstring not a comment", by_text)
        for record in payload["snippets"]:
            self.assertNotEqual(record["source_path"], "src/plain.py")

    def test_python_first_docstring_can_be_function_docstring(self):
        source = (
            "def retry():\n"
            '    """Retry: doubles per attempt."""\n'
            "    return 1\n"
        )
        root = support.make_git_repo(
            self,
            {"memory/README.md": "readme\n", "src/mod.py": source},
            message="chore",
        )
        payload = service.learn(root)
        self.assertEqual(len(payload["snippets"]), 1)
        record = payload["snippets"][0]
        self.assertEqual(record["text"], "Retry: doubles per attempt.")
        self.assertEqual(record["term"], "Retry")
        self.assertEqual(record["source_ref"], "src/mod.py:2")

    def test_non_python_line_and_block_comments(self):
        source = (
            "// Ledger: post once.\n"
            "/* Trap: double posting breaks the ledger. */\n"
            "const x = 1; // This must never be a comment line\n"
            "/*\n"
            " * Decision: keep one ledger.\n"
            " * plain\n"
            " */\n"
        )
        root = support.make_git_repo(
            self,
            {"memory/README.md": "readme\n", "web/app.js": source},
            message="chore",
        )
        payload = service.learn(root)
        self.assertEqual(payload["counts"]["comment"], 3)
        by_text = snippets_by_text(payload)
        self.assertEqual(
            set(by_text),
            {
                "Ledger: post once.",
                "Trap: double posting breaks the ledger.",
                "Decision: keep one ledger.",
            },
        )
        self.assertEqual(by_text["Ledger: post once."]["term"], "Ledger")
        self.assertEqual(by_text["Trap: double posting breaks the ledger."]["term"], "Trap")
        self.assertEqual(by_text["Decision: keep one ledger."]["term"], "Decision")
        self.assertEqual(by_text["Decision: keep one ledger."]["source_ref"], "web/app.js:5")

    def test_inline_block_close_and_triple_slash(self):
        source = (
            "/* Ledger: inline block. */ const x = 1;\n"
            "const y = 2;\n"
            "/// Trap: triple slash.\n"
            "/*\n"
            " * Decision: multiline block.\n"
            " */ const z = 3;\n"
        )
        root = support.make_git_repo(
            self,
            {"memory/README.md": "readme\n", "web/app.js": source},
            message="chore",
        )
        payload = service.learn(root)
        self.assertEqual(payload["counts"]["comment"], 3)
        by_text = snippets_by_text(payload)
        self.assertEqual(
            set(by_text),
            {
                "Ledger: inline block.",
                "Trap: triple slash.",
                "Decision: multiline block.",
            },
        )
        self.assertEqual(by_text["Ledger: inline block."]["term"], "Ledger")
        self.assertEqual(by_text["Ledger: inline block."]["source_ref"], "web/app.js:1")
        self.assertEqual(by_text["Trap: triple slash."]["term"], "Trap")
        self.assertEqual(by_text["Decision: multiline block."]["term"], "Decision")
        self.assertNotIn("/*", by_text["Trap: triple slash."]["text"])

    def test_python_docstring_line_length_boundary_600_601(self):
        def doc_line(total):
            inner_len = total - 6
            prefix = "Rule must never "
            inner = prefix + "x" * (inner_len - len(prefix))
            return '"""' + inner + '"""'

        self.assertEqual(len(doc_line(600)), 600)
        self.assertEqual(len(doc_line(601)), 601)
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/ok.py": doc_line(600) + "\n",
                "src/long.py": doc_line(601) + "\n",
            },
            message="chore",
        )
        payload = service.learn(root)
        self.assertEqual(len(payload["snippets"]), 1)
        record = payload["snippets"][0]
        self.assertEqual(record["source_path"], "src/ok.py")
        self.assertEqual(record["source_ref"], "src/ok.py:1")
        self.assertEqual(len(record["text"]), 594)
        self.assertEqual(record["term"], "")


class CommitExtractorTests(unittest.TestCase):
    def commit_at(self, root, message, files=None, date=LATER_DATE):
        env = support.git_env(self)
        env["GIT_AUTHOR_DATE"] = date
        env["GIT_COMMITTER_DATE"] = date
        if files:
            for rel in sorted(files):
                support.write_file(root, rel, files[rel])
        support.git_run(["add", "-A"], root, env)
        support.git_run(["commit", "-q", "--allow-empty", "-m", message], root, env)
        return support.git_run(["rev-parse", "HEAD"], root, env)

    def test_commit_fields_subject_body_term_and_history_limit(self):
        root = support.make_git_repo(
            self,
            {"memory/README.md": "readme\n", "src/a.py": "x = 1\n"},
            message="Initial commit",
        )
        first = self.commit_at(
            root,
            "Retry: delays double\n\n- This must never happen.\n**Ledger** - posted once.\nplain\n",
        )
        second = self.commit_at(
            root,
            "Second: keep one ledger\n\nA decision was made.\n",
            files={"src/b.py": "y = 2\n"},
        )
        one = service.learn(root, history=1)
        self.assertEqual(one["counts"]["commit"], 2)
        self.assertEqual(one["counts"]["doc"], 0)
        self.assertEqual(one["counts"]["comment"], 0)
        by_text = snippets_by_text(one)
        self.assertEqual(
            set(by_text), {"Second: keep one ledger", "A decision was made."}
        )
        for record in one["snippets"]:
            self.assertEqual(record["source_kind"], "commit")
            self.assertEqual(record["source_path"], "")
            self.assertEqual(record["source_ref"], second)
            self.assertEqual(record["source_sha256"], second)
            self.assertEqual(record["source_time"], LATER_TS)
        self.assertEqual(by_text["Second: keep one ledger"]["term"], "Second")
        self.assertEqual(by_text["A decision was made."]["term"], "")

        two = service.learn(root, history=2)
        self.assertEqual(two["counts"]["commit"], 5)
        by_text = snippets_by_text(two)
        self.assertEqual(
            set(by_text),
            {
                "Second: keep one ledger",
                "A decision was made.",
                "Retry: delays double",
                "This must never happen.",
                "**Ledger** - posted once.",
            },
        )
        self.assertEqual(by_text["Retry: delays double"]["term"], "Retry")
        self.assertEqual(by_text["**Ledger** - posted once."]["term"], "Ledger")
        for text in (
            "Retry: delays double",
            "This must never happen.",
            "**Ledger** - posted once.",
        ):
            self.assertEqual(by_text[text]["source_ref"], first)

    def test_merge_commits_are_excluded(self):
        root = support.make_git_repo(
            self,
            {"memory/README.md": "readme\n", "src/a.py": "x = 1\n"},
            message="Initial commit",
        )
        env = support.git_env(self)
        support.git_run(["checkout", "-q", "-b", "feature"], root, env)
        feature = self.commit_at(
            root,
            "Feature: must never be missed",
            files={"src/feature.py": "z = 3\n"},
        )
        support.git_run(["checkout", "-q", "main"], root, env)
        merge_env = support.git_env(self)
        support.git_run(
            ["merge", "-q", "--no-ff", "-m", "Merge: must never be extracted", "feature"],
            root,
            merge_env,
        )
        merge_sha = support.git_run(["rev-parse", "HEAD"], root, merge_env)
        self.assertNotEqual(merge_sha, feature)
        payload = service.learn(root)
        self.assertEqual(payload["counts"]["commit"], 1)
        record = payload["snippets"][0]
        self.assertEqual(record["text"], "Feature: must never be missed")
        self.assertEqual(record["source_ref"], feature)
        self.assertNotIn("Merge: must never be extracted", snippets_by_text(payload))

    def test_commit_cap_fifty_lowest_ids(self):
        root = support.make_git_repo(
            self,
            {"memory/README.md": "readme\n"},
            message="Initial commit",
        )
        lines = ["Rule %02d must never fail." % index for index in range(55)]
        sha = self.commit_at(root, "chore\n\n" + "\n".join(lines))
        payload = service.learn(root, history=1)
        self.assertEqual(payload["counts"]["commit"], 50)
        expected_ids = sorted(
            learn.snippet_id("commit", "", sha, text) for text in lines
        )[:50]
        self.assertEqual([record["id"] for record in payload["snippets"]], expected_ids)


class DeterminismAndCacheTests(unittest.TestCase):
    def test_byte_identical_rebuild_and_mtime_touch(self):
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "docs/guide.md": "Retry: delays double.\n",
                "src/a.py": "# Trap: never post twice\n",
            },
            message="Retry: initial commit",
        )
        first = service.learn(root)
        first_bytes = snippets_path(root).read_bytes()
        self.assertEqual(len(first["snippets"]), 3)
        records = read_snippets(root)
        self.assertEqual(records, first["snippets"])
        self.assertEqual([record["id"] for record in records], sorted(record["id"] for record in records))
        self.assertTrue(first_bytes.endswith(b"\n"))
        self.assertNotIn(b"\r", first_bytes)

        second = service.learn(root)
        self.assertEqual(snippets_path(root).read_bytes(), first_bytes)
        self.assertEqual(second, first)

        os.utime(os.path.join(root, "docs", "guide.md"), (2000000000, 2000000000))
        os.utime(os.path.join(root, "src", "a.py"), (2000000000, 2000000000))
        third = service.learn(root)
        self.assertEqual(snippets_path(root).read_bytes(), first_bytes)
        self.assertEqual(third, first)

    def test_empty_repo_missing_onto_and_atomic_replace(self):
        root = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
        self.assertFalse(os.path.exists(os.path.join(root, ".onto")))
        payload = service.learn(root)
        self.assertEqual(payload["snippets"], [])
        self.assertEqual(
            payload["counts"],
            {"total": 0, "doc": 0, "comment": 0, "commit": 0, "suppressed": 0},
        )
        self.assertEqual(snippets_path(root).read_bytes(), b"")
        self.assertFalse(
            os.path.exists(os.path.join(root, ".onto", "learned", "snippets.jsonl.tmp"))
        )

        support.write_file(root, "docs/keep.md", "Kept: one line.\n")
        service.learn(root)
        support.write_file(
            root, ".onto/learned/snippets.jsonl", "stale content that is longer\n"
        )
        payload = service.learn(root)
        self.assertEqual(payload["counts"]["total"], 1)
        records = read_snippets(root)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["text"], "Kept: one line.")

    def test_source_time_looked_up_only_for_files_with_records(self):
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "docs/plain.md": "plain line\n",
                "docs/rule.md": "Retry: one.\n",
                "src/plain.py": "x = 1\n",
                "src/rule.py": "# Trap: two\n",
            },
            message="chore",
        )
        calls = []
        original = gitscan.last_commit_time

        def spy(root_arg, rel_path):
            calls.append(rel_path)
            return original(root_arg, rel_path)

        with mock.patch.object(gitscan, "last_commit_time", side_effect=spy):
            payload = service.learn(root)
        self.assertEqual(sorted(calls), ["docs/rule.md", "src/rule.py"])
        self.assertEqual(payload["counts"]["total"], 2)

    def test_write_failure_raises_cannot_judge(self):
        root = support.make_temp_repo(
            self, {"memory/README.md": "readme\n", ".onto/learned": "file\n"}
        )
        with self.assertRaises(model.OntoError) as raised:
            service.learn(root)
        self.assertEqual(raised.exception.category, "cannot-judge")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertTrue(
            raised.exception.message.startswith(
                "cannot write .onto/learned/snippets.jsonl: "
            ),
            raised.exception.message,
        )

    def test_missing_memory_raises(self):
        empty = support.make_temp_dir(self)
        with self.assertRaises(model.OntoError) as raised:
            service.learn(empty)
        self.assertEqual(raised.exception.message, "memory/ not found (run onto init)")


class SuppressionAndStalenessTests(unittest.TestCase):
    def test_suppression_promoted_dismissed_and_corrupt_decisions(self):
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "docs/one.md": "Retry: one line.\n",
                "docs/two.md": "Trap: second line.\n",
            },
            message="chore",
        )
        first = service.learn(root)
        self.assertEqual(first["counts"]["total"], 2)
        ids = {record["text"]: record["id"] for record in first["snippets"]}
        one_id = ids["Retry: one line."]
        two_id = ids["Trap: second line."]

        service.discard(root, one_id)
        dismissed = service.learn(root)
        self.assertEqual(dismissed["counts"]["total"], 1)
        self.assertEqual(dismissed["counts"]["suppressed"], 1)
        self.assertEqual(
            [record["text"] for record in dismissed["snippets"]],
            ["Trap: second line."],
        )
        self.assertEqual(read_snippets(root), dismissed["snippets"])

        support.write_file(
            root,
            ".onto/decisions.json",
            json.dumps(
                {"promoted": {two_id: "docs/page"}, "dismissed": [one_id]}
            )
            + "\n",
        )
        promoted = service.learn(root)
        self.assertEqual(promoted["snippets"], [])
        self.assertEqual(promoted["counts"]["total"], 0)
        self.assertEqual(promoted["counts"]["suppressed"], 2)

        support.write_file(root, ".onto/decisions.json", "not json\n")
        corrupt = service.learn(root)
        self.assertEqual(corrupt["counts"]["total"], 2)
        self.assertEqual(corrupt["counts"]["suppressed"], 0)
        self.assertEqual(
            {record["text"] for record in corrupt["snippets"]},
            {"Retry: one line.", "Trap: second line."},
        )

        support.write_file(
            root,
            ".onto/decisions.json",
            json.dumps({"promoted": [], "dismissed": "bad"}) + "\n",
        )
        wrong_types = service.learn(root)
        self.assertEqual(wrong_types["counts"]["total"], 2)

    def test_suppression_happens_before_total_cap(self):
        lines = ["Rule %04d must never fail." % index for index in range(1, 2003)]
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "docs/rules.md": "\n".join(lines) + "\n",
            },
            message="chore",
        )
        payload = service.learn(root)
        self.assertEqual(payload["counts"]["total"], 2000)
        all_ids = sorted(
            learn.snippet_id(
                "doc", "docs/rules.md", "docs/rules.md:%d" % line_no, text
            )
            for line_no, text in enumerate(lines, 1)
        )
        self.assertEqual([record["id"] for record in payload["snippets"]], all_ids[:2000])
        suppressed_id = all_ids[0]
        support.write_file(
            root,
            ".onto/decisions.json",
            json.dumps({"promoted": {}, "dismissed": [suppressed_id]}) + "\n",
        )
        filtered = service.learn(root)
        self.assertEqual(filtered["counts"]["total"], 2000)
        self.assertEqual(filtered["counts"]["suppressed"], 1)
        self.assertEqual(
            [record["id"] for record in filtered["snippets"]],
            all_ids[1:2001],
        )

    def test_suppressed_counts_duplicate_ids(self):
        root = support.make_git_repo(
            self,
            {"memory/README.md": "readme\n"},
            message="Initial commit",
        )
        message = (
            "chore\n\n"
            "Rule must never repeat.\n"
            "Rule must never repeat.\n"
        )
        sha = support.git_commit(self, root, message)
        payload = service.learn(root)
        self.assertEqual(payload["counts"]["total"], 1)
        self.assertEqual(payload["counts"]["commit"], 1)
        record = payload["snippets"][0]
        self.assertEqual(record["source_ref"], sha)
        support.write_file(
            root,
            ".onto/decisions.json",
            json.dumps({"promoted": {}, "dismissed": [record["id"]]}) + "\n",
        )
        suppressed = service.learn(root)
        self.assertEqual(suppressed["snippets"], [])
        self.assertEqual(suppressed["counts"]["total"], 0)
        self.assertEqual(suppressed["counts"]["suppressed"], 2)

    def test_staleness_fresh_changed_missing_and_commit_always_fresh(self):
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "docs/guide.md": "Retry: delays double.\n",
                "src/a.py": "# Trap: never post twice\n",
            },
            message="Retry: initial commit",
        )
        service.learn(root)
        by_id = {
            item["id"]: item for item in service.list_candidates(root)["candidates"]
        }
        self.assertEqual(len(by_id), 3)
        for item in by_id.values():
            self.assertEqual(item["state"], "fresh")
            self.assertEqual(item["reasons"], [])
        doc_record = [r for r in read_snippets(root) if r["source_kind"] == "doc"][0]
        comment_record = [r for r in read_snippets(root) if r["source_kind"] == "comment"][0]
        commit_record = [r for r in read_snippets(root) if r["source_kind"] == "commit"][0]

        support.write_file(root, "docs/guide.md", "Retry: changed text.\n")
        after_doc = {
            item["id"]: item for item in service.list_candidates(root)["candidates"]
        }
        self.assertEqual(after_doc[doc_record["id"]]["state"], "stale")
        self.assertEqual(
            after_doc[doc_record["id"]]["reasons"], ["source-changed docs/guide.md"]
        )
        self.assertEqual(after_doc[comment_record["id"]]["state"], "fresh")
        self.assertEqual(after_doc[commit_record["id"]]["state"], "fresh")

        os.remove(os.path.join(root, "src", "a.py"))
        after_remove = {
            item["id"]: item for item in service.list_candidates(root)["candidates"]
        }
        self.assertEqual(after_remove[comment_record["id"]]["state"], "stale")
        self.assertEqual(
            after_remove[comment_record["id"]]["reasons"], ["source-missing src/a.py"]
        )
        self.assertEqual(after_remove[commit_record["id"]]["state"], "fresh")

    def test_source_time_is_last_commit_time_touching_source(self):
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "docs/guide.md": "Retry: delays double.\n",
            },
            message="Initial commit",
        )
        first = service.learn(root)
        self.assertEqual(first["snippets"][0]["source_time"], FIXED_TS)

        env = support.git_env(self)
        env["GIT_AUTHOR_DATE"] = LATER_DATE
        env["GIT_COMMITTER_DATE"] = LATER_DATE
        support.write_file(root, "docs/other.md", "Other: no guide touch.\n")
        support.git_run(["add", "-A"], root, env)
        support.git_run(["commit", "-q", "-m", "chore"], root, env)
        untouched = service.learn(root)
        guide = [r for r in untouched["snippets"] if r["source_path"] == "docs/guide.md"][0]
        self.assertEqual(guide["source_time"], FIXED_TS)

        support.write_file(root, "docs/guide.md", "Retry: changed.\n")
        support.git_run(["add", "-A"], root, env)
        support.git_run(["commit", "-q", "-m", "chore"], root, env)
        updated = service.learn(root)
        guide = [r for r in updated["snippets"] if r["source_path"] == "docs/guide.md"][0]
        self.assertEqual(guide["source_time"], LATER_TS)


class ExclusionTests(unittest.TestCase):
    def test_mandatory_exclusions_and_limits(self):
        big = "This must never be scanned big.\n" + "x" * (1024 * 1024)
        long_line = "Rule must never " + "x" * 600
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "This must never be scanned memory.\n",
                "memory/d/page.md": "Retry: memory page must never.\n",
                "ui/readme.md": "This must never be scanned ui.\n",
                "showcase/notes.md": "This must never be scanned showcase.\n",
                ".hidden/notes.md": "This must never be scanned hidden.\n",
                "QAGENTS.md": "This must never be scanned Q md.\n",
                "QPROJECT.json": '{"x": "This must never be scanned Q json"}\n',
                "QVERSION": "This must never be scanned Q version.\n",
                "Qbench/notes.md": "This must never be scanned Qbench.\n",
                "docs/secret-plan.md": "This must never be scanned secret.\n",
                "src/credential_helper.py": "# Trap: must never scanned credential\n",
                "docs/token-guide.md": "This must never be scanned token.\n",
                "config/.env": "This must never be scanned env.\n",
                "config/.env.local": "This must never be scanned env local.\n",
                "docs/binary.md": b"prefix\x00This must never be scanned binary.\n",
                "docs/big.md": big,
                "docs/private.md": (
                    "This must never be scanned private.\n"
                    "-----BEGIN RSA PRIVATE KEY-----\n"
                    "abc\n"
                    "-----END RSA PRIVATE KEY-----\n"
                ),
                "docs/long.md": long_line + "\nShort: kept.\n",
                "docs/keep.md": "Kept: valid doc line.\n",
                "src/keep.py": "# Kept: valid comment line.\n",
            },
            message="chore",
        )
        support.write_file(root, "docs/untracked.md", "Untracked: kept.\n")
        support.write_file(root, "docs/untracked.txt", "Untracked: txt not scanned.\n")
        support.write_file(root, "src/untracked.py", "# Trap: not scanned.\n")
        support.write_file(root, ".onto/notes.md", "This must never be scanned onto.\n")
        payload = service.learn(root)
        self.assertEqual(
            {record["text"] for record in payload["snippets"]},
            {
                "Kept: valid doc line.",
                "Short: kept.",
                "Kept: valid comment line.",
                "Untracked: kept.",
            },
        )
        self.assertEqual(payload["counts"]["doc"], 3)
        self.assertEqual(payload["counts"]["comment"], 1)
        self.assertEqual(payload["counts"]["commit"], 0)

    def test_private_key_pgp_files_and_commit_messages(self):
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "docs/pgp.md": (
                    "Retry: normal line.\n"
                    "-----BEGIN PGP PRIVATE KEY BLOCK-----\n"
                    "This must never be scanned pgp.\n"
                    "-----END PGP PRIVATE KEY BLOCK-----\n"
                ),
                "docs/ok.md": "Kept: ok line.\n",
            },
            message="chore",
        )
        support.git_commit(
            self,
            root,
            "Retry: commit before key\n\n"
            "-----BEGIN PGP PRIVATE KEY BLOCK-----\n"
            "This must never leak commit.\n"
            "-----END PGP PRIVATE KEY BLOCK-----",
        )
        payload = service.learn(root)
        self.assertEqual(
            {record["text"] for record in payload["snippets"]},
            {"Kept: ok line."},
        )
        self.assertEqual(payload["counts"]["commit"], 0)

    def test_file_size_and_binary_boundaries(self):
        prefix_line = "Retry: boundary.\n"
        size_ok = prefix_line.encode("utf-8") + b"x" * (
            1048576 - len(prefix_line)
        )
        size_big = prefix_line.encode("utf-8") + b"x" * (
            1048577 - len(prefix_line)
        )
        self.assertEqual(len(size_ok), 1048576)
        self.assertEqual(len(size_big), 1048577)
        nul_in_prefix = b"Retry: nul inside.\n"
        nul_in = (
            nul_in_prefix
            + b"x" * (8191 - len(nul_in_prefix))
            + b"\x00"
            + b"tail\n"
        )
        self.assertEqual(nul_in.index(b"\x00"), 8191)
        nul_out_prefix = b"Retry: nul outside.\n"
        nul_out = (
            nul_out_prefix
            + b"x" * (8192 - len(nul_out_prefix))
            + b"\x00"
            + b"tail\n"
        )
        self.assertEqual(nul_out.index(b"\x00"), 8192)
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "docs/ok.md": size_ok,
                "docs/big.md": size_big,
                "docs/nul-in.md": nul_in,
                "docs/nul-out.md": nul_out,
            },
            message="chore",
        )
        payload = service.learn(root)
        self.assertEqual(
            {record["text"] for record in payload["snippets"]},
            {"Retry: boundary.", "Retry: nul outside."},
        )

    def test_line_length_boundary_600_kept_601_skipped(self):
        prefix = "Rule must never "
        line_600 = prefix + "x" * (600 - len(prefix))
        line_601 = prefix + "x" * (601 - len(prefix))
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "docs/lines.md": line_600 + "\n" + line_601 + "\n",
            },
            message="chore",
        )
        payload = service.learn(root)
        self.assertEqual(len(payload["snippets"]), 1)
        record = payload["snippets"][0]
        self.assertEqual(len(record["text"]), 600)
        self.assertEqual(record["source_ref"], "docs/lines.md:1")


class IncludeExcludeTests(unittest.TestCase):
    def make_repo(self):
        return support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "memory/d/page.md": "Memory: must never scan.\n",
                "docs/a.md": "Alpha: doc a.\n",
                "docs/sub/b.md": "Beta: doc b.\n",
                "docs/c.txt": "Gamma: tracked txt.\n",
                "src/x.py": "# Delta: comment x.\n",
                "tests/test_x.py": "# Epsilon: comment test.\n",
            },
            message="Retry: commit subject",
        )

    def texts(self, root, **kwargs):
        payload = service.learn(root, **kwargs)
        return payload, {record["text"] for record in payload["snippets"]}

    def test_glob_matching_semantics(self):
        self.assertTrue(learn.glob_matches("docs/a.md", "docs/*.md"))
        self.assertFalse(learn.glob_matches("docs/sub/b.md", "docs/*.md"))
        self.assertTrue(learn.glob_matches("docs/sub/b.md", "docs/**"))
        self.assertTrue(learn.glob_matches("docs/a.md", "docs/**"))
        self.assertTrue(learn.glob_matches("a.md", "**/*.md"))
        self.assertTrue(learn.glob_matches("docs/sub/a.md", "**/*.md"))
        self.assertTrue(learn.glob_matches("docs/a.md", "docs/?.md"))
        self.assertFalse(learn.glob_matches("docs/ab.md", "docs/?.md"))
        self.assertTrue(learn.glob_matches("docs/a.md", "docs/[ab].md"))
        self.assertFalse(learn.glob_matches("Docs/a.md", "docs/*.md"))

    def test_include_exclude_rules_and_commit_unaffected(self):
        root = self.make_repo()
        _, all_texts = self.texts(root)
        self.assertEqual(
            all_texts,
            {
                "Alpha: doc a.",
                "Beta: doc b.",
                "Gamma: tracked txt.",
                "Delta: comment x.",
                "Epsilon: comment test.",
                "Retry: commit subject",
            },
        )

        _, included = self.texts(root, include=("docs/*.md",))
        self.assertEqual(included, {"Alpha: doc a.", "Retry: commit subject"})

        _, deep = self.texts(root, include=("docs/**",))
        self.assertEqual(
            deep,
            {
                "Alpha: doc a.",
                "Beta: doc b.",
                "Gamma: tracked txt.",
                "Retry: commit subject",
            },
        )

        _, excluded = self.texts(
            root, include=("docs/**",), exclude=("docs/sub/**",)
        )
        self.assertEqual(
            excluded,
            {
                "Alpha: doc a.",
                "Gamma: tracked txt.",
                "Retry: commit subject",
            },
        )

        _, without_tests = self.texts(
            root, exclude=("tests/**", "src/**")
        )
        self.assertEqual(
            without_tests,
            {
                "Alpha: doc a.",
                "Beta: doc b.",
                "Gamma: tracked txt.",
                "Retry: commit subject",
            },
        )

        payload, only_commit = self.texts(root, include=("memory/**",))
        self.assertEqual(only_commit, {"Retry: commit subject"})
        self.assertEqual(payload["counts"]["doc"], 0)
        self.assertEqual(payload["counts"]["comment"], 0)
        self.assertEqual(payload["counts"]["commit"], 1)

        _, exclude_all = self.texts(root, exclude=("**",))
        self.assertEqual(exclude_all, {"Retry: commit subject"})

    def test_include_exclude_apply_to_untracked_files(self):
        root = support.make_git_repo(
            self,
            {"memory/README.md": "readme\n"},
            message="chore",
        )
        support.write_file(root, "docs/untracked-a.md", "Untracked: a.\n")
        support.write_file(root, "docs/untracked-b.md", "Untracked: b.\n")
        included = service.learn(root, include=("docs/untracked-a.md",))
        self.assertEqual(
            {record["text"] for record in included["snippets"]},
            {"Untracked: a."},
        )
        excluded = service.learn(root, exclude=("docs/untracked-a.md",))
        self.assertEqual(
            {record["text"] for record in excluded["snippets"]},
            {"Untracked: b."},
        )

    def test_include_exclude_validation_errors(self):
        root = self.make_repo()
        cases = [
            ({"history": 0}, "history must be a positive integer"),
            ({"history": -1}, "history must be a positive integer"),
            ({"history": True}, "history must be a positive integer"),
            ({"history": "5"}, "history must be a positive integer"),
            ({"history": 1.5}, "history must be a positive integer"),
            ({"include": "docs/*"}, "include must be a sequence of glob patterns"),
            ({"exclude": "docs/*"}, "exclude must be a sequence of glob patterns"),
            ({"include": {"docs/*": True}}, "include must be a sequence of glob patterns"),
            ({"exclude": {"docs/*": True}}, "exclude must be a sequence of glob patterns"),
            ({"include": 5}, "include must be a sequence of glob patterns"),
            ({"include": ("",)}, "invalid include glob: ''"),
            ({"include": ("   ",)}, "invalid include glob: '   '"),
            ({"include": (5,)}, "invalid include glob: 5"),
            ({"exclude": ("",)}, "invalid exclude glob: ''"),
        ]
        for kwargs, message in cases:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(model.OntoError) as raised:
                    service.learn(root, **kwargs)
                self.assertEqual(raised.exception.category, "cannot-judge")
                self.assertEqual(raised.exception.exit_code, 2)
                self.assertEqual(raised.exception.message, message)


if __name__ == "__main__":
    unittest.main()
