"""Tests for the staged commit gate (onto check --staged)."""

from __future__ import annotations

import os
import subprocess
import unittest
from pathlib import Path
from unittest import mock

import support

from ontopunk.core import gitscan, model, service

CODE = "def f():\n    return 1\n"
CODE2 = "def f():\n    return 2\n"


def stage_all(testcase, root):
    support.git_run(["add", "-A"], root, support.git_env(testcase))


def stage(testcase, root, *paths):
    support.git_run(["add", "--"] + list(paths), root, support.git_env(testcase))


class GateServiceTests(unittest.TestCase):
    def make_repo(self, files=None, page_id="d/p", anchors=("src/a.py#f",), code=CODE):
        merged = {
            "memory/README.md": "readme\n",
            "src/a.py": code,
            "memory/%s.md" % page_id: support.certified_page(
                list(anchors),
                {"src/a.py": code},
                body=support.VALID_BODY,
                title="P",
                owner="team",
            ),
        }
        if files:
            merged.update(files)
        return support.make_git_repo(self, merged)

    def test_fresh_page_and_non_anchor_change_pass(self):
        root = self.make_repo()
        payload = service.check(root, staged=True)
        self.assertEqual(payload["schema"], "ontopunk.check/1")
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["snapshot"], "index")
        self.assertTrue(payload["committed"])
        self.assertEqual(payload["violations"], [])
        self.assertEqual(payload["warnings"], [])
        self.assertEqual(payload["lint"], [])

        support.write_file(root, "src/other.py", "x = 1\n")
        support.write_file(root, "docs/note.txt", "note\n")
        stage_all(self, root)
        payload = service.check(root, staged=True)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["violations"], [])

    def test_draft_page_anchor_change_never_gates(self):
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/a.py": CODE,
                "memory/d/p.md": support.draft_page(
                    title="Draft", owner="team", anchor_texts=["src/a.py"]
                ),
            },
        )
        support.write_file(root, "src/a.py", CODE2)
        stage_all(self, root)
        payload = service.check(root, staged=True)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["violations"], [])
        self.assertEqual(payload["warnings"], [])

    def test_anchor_edit_page_untouched_is_rule_1_needs_review(self):
        root = self.make_repo()
        support.write_file(root, "src/a.py", CODE2)
        stage(self, root, "src/a.py")
        payload = service.check(root, staged=True)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["snapshot"], "index")
        self.assertTrue(payload["committed"])
        self.assertEqual(
            payload["violations"],
            [
                {
                    "page": "d/p",
                    "rule": "needs-review",
                    "reasons": ["anchor-changed src/a.py#f"],
                }
            ],
        )
        self.assertEqual(payload["warnings"], [])
        self.assertEqual(payload["lint"], [])

    def test_rule_1_multiple_changed_anchors_use_freshness_reasons(self):
        code_a = "def f():\n    return 1\n"
        code_b = "def g():\n    return 1\n"
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/a.py": code_a,
                "src/b.py": code_b,
                "memory/d/p.md": support.certified_page(
                    ["src/a.py#f", "src/b.py#g"],
                    {"src/a.py": code_a, "src/b.py": code_b},
                    title="P",
                    owner="team",
                ),
            },
        )
        support.write_file(root, "src/a.py", "def f():\n    return 2\n")
        support.write_file(root, "src/b.py", "def g():\n    return 2\n")
        stage_all(self, root)
        payload = service.check(root, staged=True)
        self.assertFalse(payload["ok"])
        self.assertEqual(
            payload["violations"],
            [
                {
                    "page": "d/p",
                    "rule": "needs-review",
                    "reasons": [
                        "anchor-changed src/a.py#f",
                        "anchor-changed src/b.py#g",
                    ],
                }
            ],
        )

    def test_anchor_delete_and_rename_gate_and_recertify(self):
        root = self.make_repo()
        os.remove(os.path.join(root, "src", "a.py"))
        stage_all(self, root)
        payload = service.check(root, staged=True)
        self.assertFalse(payload["ok"])
        self.assertEqual(
            payload["violations"],
            [
                {
                    "page": "d/p",
                    "rule": "stale",
                    "reasons": ["anchor-missing src/a.py"],
                }
            ],
        )
        full = service.check(root)
        self.assertFalse(full["ok"])
        self.assertEqual(
            full["violations"],
            [
                {
                    "page": "d/p",
                    "rule": "stale",
                    "reasons": ["anchor-missing src/a.py"],
                }
            ],
        )

        root = self.make_repo()
        env = support.git_env(self)
        support.git_run(["mv", "src/a.py", "src/b.py"], root, env)
        self.assertEqual(
            gitscan.staged_changed_paths(root), ["src/a.py", "src/b.py"]
        )
        payload = service.check(root, staged=True)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["violations"][0]["rule"], "stale")
        self.assertEqual(
            payload["violations"][0]["reasons"], ["anchor-missing src/a.py"]
        )

        support.write_file(
            root,
            "memory/d/p.md",
            support.certified_page(
                ["src/b.py#f"], {"src/b.py": CODE}, title="P", owner="team"
            ),
        )
        stage_all(self, root)
        payload = service.check(root, staged=True)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["violations"], [])

    def test_recertify_and_stage_same_commit_passes(self):
        root = self.make_repo()
        support.write_file(root, "src/a.py", CODE2)
        service.certify_page(root, "d/p")
        stage_all(self, root)
        payload = service.check(root, staged=True)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["violations"], [])
        self.assertEqual(payload["lint"], [])

    def test_staged_page_not_fresh_rule_1b(self):
        root = self.make_repo()
        support.write_file(root, "src/a.py", CODE2)
        page_text = support.certified_page(
            ["src/a.py#f"], {"src/a.py": CODE}, body=support.VALID_BODY, title="P", owner="team"
        ).replace("- Fact one.", "- Fact one edited.")
        support.write_file(root, "memory/d/p.md", page_text)
        stage_all(self, root)
        payload = service.check(root, staged=True)
        self.assertFalse(payload["ok"])
        self.assertEqual(
            payload["violations"],
            [
                {
                    "page": "d/p",
                    "rule": "needs-review",
                    "reasons": ["anchor-changed src/a.py#f", "body-changed"],
                }
            ],
        )

    def test_staged_page_in_changed_set_and_fresh_passes(self):
        root = self.make_repo()
        support.write_file(root, "src/a.py", CODE2)
        support.write_file(
            root,
            "memory/d/p.md",
            support.certified_page(
                ["src/a.py#f"], {"src/a.py": CODE2}, title="P", owner="team"
            ),
        )
        stage_all(self, root)
        payload = service.check(root, staged=True)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["violations"], [])
        self.assertEqual(payload["warnings"], [])
        self.assertEqual(payload["lint"], [])

    def test_restored_anchor_with_page_untouched_passes(self):
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/a.py": CODE2,
                "memory/d/p.md": support.certified_page(
                    ["src/a.py#f"], {"src/a.py": CODE}, title="P", owner="team"
                ),
            },
        )
        before = service.check(root, staged=True)
        self.assertTrue(before["ok"])
        self.assertEqual(
            before["warnings"],
            [
                {
                    "page": "d/p",
                    "rule": "needs-review",
                    "reasons": ["anchor-changed src/a.py#f"],
                }
            ],
        )
        support.write_file(root, "src/a.py", CODE)
        stage(self, root, "src/a.py")
        payload = service.check(root, staged=True)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["violations"], [])
        self.assertEqual(payload["warnings"], [])
        self.assertEqual(payload["lint"], [])

    def test_body_edit_without_certify_rule_2_and_recertify_passes(self):
        root = self.make_repo()
        page_text = support.certified_page(
            ["src/a.py#f"], {"src/a.py": CODE}, body=support.VALID_BODY, title="P", owner="team"
        ).replace("- Fact one.", "- Fact one edited.")
        support.write_file(root, "memory/d/p.md", page_text)
        stage(self, root, "memory/d/p.md")
        payload = service.check(root, staged=True)
        self.assertFalse(payload["ok"])
        self.assertEqual(
            payload["violations"],
            [
                {
                    "page": "d/p",
                    "rule": "needs-review",
                    "reasons": ["body-changed"],
                }
            ],
        )
        service.certify_page(root, "d/p")
        stage(self, root, "memory/d/p.md")
        payload = service.check(root, staged=True)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["violations"], [])

    def test_deleted_page_domain_change_and_memory_non_pages_do_not_gate(self):
        root = self.make_repo(
            files={
                "memory/d/_domain.md": (
                    "---\nsteward: team\nscope: Domain scope.\n---\nProse.\n"
                ),
            }
        )
        os.remove(os.path.join(root, "memory", "d", "p.md"))
        stage_all(self, root)
        payload = service.check(root, staged=True)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["violations"], [])

        root = self.make_repo(
            files={
                "memory/d/_domain.md": (
                    "---\nsteward: team\nscope: Domain scope.\n---\nProse.\n"
                ),
            }
        )
        support.write_file(
            root,
            "memory/d/_domain.md",
            "---\nsteward: team\nscope: New scope.\n---\nProse.\n",
        )
        support.write_file(root, "memory/d/notes.txt", "not a page\n")
        stage_all(self, root)
        payload = service.check(root, staged=True)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["violations"], [])
        self.assertEqual(payload["lint"], [])

    def test_rule_4_preexisting_warning_and_staging_page_brings_gate_back(self):
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/a.py": CODE2,
                "memory/d/review.md": support.certified_page(
                    ["src/a.py#f"], {"src/a.py": CODE}, title="Review", owner="team"
                ),
                "memory/d/stale.md": support.certified_page(
                    ["src/gone.py"], {}, title="Stale", owner="team"
                ),
            },
        )
        support.write_file(root, "docs/unrelated.txt", "unrelated\n")
        stage_all(self, root)
        payload = service.check(root, staged=True)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["violations"], [])
        self.assertEqual(
            payload["warnings"],
            [
                {
                    "page": "d/review",
                    "rule": "needs-review",
                    "reasons": ["anchor-changed src/a.py#f"],
                },
                {
                    "page": "d/stale",
                    "rule": "stale",
                    "reasons": ["anchor-missing src/gone.py"],
                },
            ],
        )
        full = service.check(root)
        self.assertFalse(full["ok"])
        self.assertEqual(
            full["violations"],
            [
                {
                    "page": "d/review",
                    "rule": "needs-review",
                    "reasons": ["anchor-changed src/a.py#f"],
                },
                {
                    "page": "d/stale",
                    "rule": "stale",
                    "reasons": ["anchor-missing src/gone.py"],
                },
            ],
        )

        review_edited = support.certified_page(
            ["src/a.py#f"], {"src/a.py": CODE}, body=support.VALID_BODY, title="Review", owner="team"
        ).replace("- Fact one.", "- Fact one edited.")
        support.write_file(root, "memory/d/review.md", review_edited)
        stage(self, root, "memory/d/review.md")
        payload = service.check(root, staged=True)
        self.assertFalse(payload["ok"])
        self.assertEqual(
            payload["violations"],
            [
                {
                    "page": "d/review",
                    "rule": "needs-review",
                    "reasons": ["anchor-changed src/a.py#f", "body-changed"],
                }
            ],
        )
        self.assertEqual(
            payload["warnings"],
            [
                {
                    "page": "d/stale",
                    "rule": "stale",
                    "reasons": ["anchor-missing src/gone.py"],
                }
            ],
        )

    def test_malformed_page_in_index_is_lint_exit_1(self):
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
        stage_all(self, root)
        payload = service.check(root, staged=True)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["violations"], [])
        self.assertEqual(
            payload["lint"],
            [{"path": "memory/d/p.md", "line": 6, "message": "unknown key: color"}],
        )

    def test_errors_non_repo_missing_memory_nested_and_git_failure(self):
        nongit = support.make_temp_repo(
            self, {"memory/README.md": "readme\n"}
        )
        with self.assertRaises(model.OntoError) as raised:
            service.check(nongit, staged=True)
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(raised.exception.message, "not a git repository")

        no_memory_repo = support.make_git_repo(
            self, {"README.md": "readme\n"}
        )
        with self.assertRaises(model.OntoError) as raised:
            service.check(no_memory_repo, staged=True)
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message, "memory/ not found (run onto init)"
        )

        parent = support.make_git_repo(
            self,
            {
                "README.md": "readme\n",
                "nested/memory/README.md": "readme\n",
                "nested/src/a.py": CODE,
            },
        )
        nested = os.path.join(parent, "nested")
        with self.assertRaises(model.OntoError) as raised:
            service.check(nested, staged=True)
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(raised.exception.message, "not a git repository")

        broken = self.make_repo()
        Path(broken, ".git", "index").write_bytes(b"not a git index\n")
        with self.assertRaises(model.OntoError) as raised:
            service.check(broken, staged=True)
        self.assertEqual(raised.exception.category, "cannot-judge")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertTrue(
            raised.exception.message.startswith("git failed ("),
            raised.exception.message,
        )

    def test_worktree_index_mismatch_reports_needs_review(self):
        root = self.make_repo()
        support.write_file(root, "src/a.py", CODE2)
        service.certify_page(root, "d/p")
        stage(self, root, "memory/d/p.md")
        payload = service.check(root, staged=True)
        self.assertFalse(payload["ok"])
        self.assertEqual(
            payload["violations"],
            [
                {
                    "page": "d/p",
                    "rule": "needs-review",
                    "reasons": ["anchor-changed src/a.py#f"],
                }
            ],
        )
        stage(self, root, "src/a.py")
        payload = service.check(root, staged=True)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["violations"], [])

    def test_paths_with_spaces_and_non_ascii(self):
        rel = "src/café file.py"
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                rel: CODE,
                "memory/d/p.md": support.certified_page(
                    [rel + "#f"], {rel: CODE}, title="P", owner="team"
                ),
            },
        )
        support.write_file(root, rel, CODE2)
        stage_all(self, root)
        self.assertEqual(gitscan.staged_changed_paths(root), [rel])
        payload = service.check(root, staged=True)
        self.assertFalse(payload["ok"])
        self.assertEqual(
            payload["violations"],
            [
                {
                    "page": "d/p",
                    "rule": "needs-review",
                    "reasons": ["anchor-changed %s#f" % rel],
                }
            ],
        )

    def test_staged_draft_unresolved_anchor_warning(self):
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "memory/d/p.md": support.draft_page(
                    title="Draft",
                    owner="team",
                    anchor_texts=["src/missing.py"],
                    body="Draft body.\n",
                ),
            },
        )
        support.write_file(
            root,
            "memory/d/p.md",
            support.draft_page(
                title="Draft",
                owner="team",
                anchor_texts=["src/missing.py"],
                body="Draft body edited.\n",
            ),
        )
        stage(self, root, "memory/d/p.md")
        payload = service.check(root, staged=True)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["violations"], [])
        self.assertEqual(
            payload["warnings"],
            [
                {
                    "page": "d/p",
                    "rule": "unresolved-anchor",
                    "reasons": ["anchor-missing src/missing.py"],
                }
            ],
        )
        self.assertEqual(payload["lint"], [])

    def test_rule_2_stale_state_violation(self):
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "memory/d/p.md": support.certified_page(
                    ["src/gone.py"], {}, title="P", owner="team"
                ),
            },
        )
        page_text = support.certified_page(
            ["src/gone.py"], {}, title="P", owner="team"
        ).replace("- Fact one.", "- Fact one edited.")
        support.write_file(root, "memory/d/p.md", page_text)
        stage(self, root, "memory/d/p.md")
        payload = service.check(root, staged=True)
        self.assertFalse(payload["ok"])
        self.assertEqual(
            payload["violations"],
            [
                {
                    "page": "d/p",
                    "rule": "stale",
                    "reasons": ["anchor-missing src/gone.py"],
                }
            ],
        )

    def test_multiple_violations_sorted_by_page_id(self):
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/a.py": CODE,
                "memory/d/z.md": support.certified_page(
                    ["src/a.py#f"], {"src/a.py": CODE}, title="Z", owner="team"
                ),
                "memory/d/a.md": support.certified_page(
                    ["src/a.py#f"], {"src/a.py": CODE}, title="A", owner="team"
                ),
            },
        )
        support.write_file(root, "src/a.py", CODE2)
        stage(self, root, "src/a.py")
        payload = service.check(root, staged=True)
        self.assertFalse(payload["ok"])
        self.assertEqual(
            [item["page"] for item in payload["violations"]],
            ["d/a", "d/z"],
        )

    def test_rule_1_reasons_follow_header_anchor_order(self):
        code_b = "def f():\n    return 1\n\n\ndef g():\n    return 2\n"
        code_a = "def h():\n    return 3\n"
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/b.py": code_b,
                "src/a.py": code_a,
                "memory/d/p.md": support.certified_page(
                    ["src/b.py#f", "src/b.py#g", "src/a.py#h"],
                    {"src/b.py": code_b, "src/a.py": code_a},
                    title="P",
                    owner="team",
                ),
            },
        )
        support.write_file(
            root,
            "src/b.py",
            "def f():\n    return 10\n\n\ndef g():\n    return 20\n",
        )
        support.write_file(root, "src/a.py", "def h():\n    return 30\n")
        stage_all(self, root)
        payload = service.check(root, staged=True)
        self.assertFalse(payload["ok"])
        self.assertEqual(
            payload["violations"],
            [
                {
                    "page": "d/p",
                    "rule": "needs-review",
                    "reasons": [
                        "anchor-changed src/b.py#f",
                        "anchor-changed src/b.py#g",
                        "anchor-changed src/a.py#h",
                    ],
                }
            ],
        )

    def test_crlf_index_blobs_use_lf_normalized_hashes(self):
        code_crlf = CODE.replace("\n", "\r\n").encode("utf-8")
        page_crlf = (
            support.certified_page(
                ["src/a.py#f"], {"src/a.py": CODE}, title="P", owner="team"
            )
            .replace("\n", "\r\n")
            .encode("utf-8")
        )
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/a.py": code_crlf,
                "memory/d/p.md": page_crlf,
            },
        )
        self.assertIn(b"\r\n", gitscan.index_file(root, "src/a.py"))
        self.assertIn(b"\r\n", gitscan.index_file(root, "memory/d/p.md"))
        payload = service.check(root, staged=True)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["violations"], [])
        self.assertEqual(payload["warnings"], [])
        self.assertEqual(payload["lint"], [])

    def test_malformed_domain_file_staged_is_lint(self):
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "memory/d/_domain.md": (
                    "---\nsteward: team\nscope: Scope.\n---\nProse.\n"
                ),
            },
        )
        support.write_file(
            root,
            "memory/d/_domain.md",
            "---\nscope: Scope.\n---\nProse.\n",
        )
        stage(self, root, "memory/d/_domain.md")
        payload = service.check(root, staged=True)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["violations"], [])
        self.assertEqual(
            payload["lint"],
            [
                {
                    "path": "memory/d/_domain.md",
                    "line": 1,
                    "message": "missing key: steward",
                }
            ],
        )

    def test_git_timeout_message_has_no_argv_or_path(self):
        root = self.make_repo()
        timeout = subprocess.TimeoutExpired(
            ["git", "-C", str(root), "rev-parse", "--show-toplevel"], 30
        )
        with mock.patch.object(gitscan.subprocess, "run", side_effect=timeout):
            with self.assertRaises(model.OntoError) as raised:
                service.check(root, staged=True)
            self.assertEqual(raised.exception.exit_code, 2)
            self.assertEqual(
                raised.exception.message,
                "git failed (rev-parse): timed out after 30 seconds",
            )
            self.assertNotIn(str(root), raised.exception.message)
            self.assertNotIn("git -C", raised.exception.message)
            self.assertEqual(gitscan.tracked_files(root), [])
            self.assertIsNone(gitscan.head_commit(root))

    def test_staged_check_is_read_only(self):
        root = self.make_repo()
        support.write_file(root, "src/a.py", CODE2)
        stage(self, root, "src/a.py")
        before = support.snapshot_tree(root)
        service.check(root, staged=True)
        self.assertEqual(support.snapshot_tree(root), before)


class NameStatusParserTests(unittest.TestCase):
    def test_parse_all_statuses(self):
        data = (
            b"A\x00docs/new file.md\x00"
            b"M\x00src/mod.py\x00"
            b"D\x00docs/deleted.md\x00"
            b"R100\x00src/old name.py\x00src/new name.py\x00"
            b"C075\x00docs/source.md\x00docs/caf\xc3\xa9 copy.md\x00"
            b"T\x00docs/typechange.md\x00"
        )
        self.assertEqual(
            gitscan.parse_name_status_z(data),
            [
                ("A", ["docs/new file.md"]),
                ("M", ["src/mod.py"]),
                ("D", ["docs/deleted.md"]),
                ("R100", ["src/old name.py", "src/new name.py"]),
                ("C075", ["docs/source.md", "docs/caf\u00e9 copy.md"]),
                ("T", ["docs/typechange.md"]),
            ],
        )

    def test_parse_rejects_malformed_output(self):
        for data in (b"R100\x00only-old\x00", b"M\x00", b"\x00A\x00"):
            with self.subTest(data=data):
                with self.assertRaises(ValueError):
                    gitscan.parse_name_status_z(data)

    def test_staged_changed_paths_rename_counts_both(self):
        root = support.make_git_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/old.py": "def f():\n    return 1\n",
            },
        )
        env = support.git_env(self)
        support.git_run(["mv", "src/old.py", "src/new.py"], root, env)
        self.assertEqual(
            gitscan.staged_changed_paths(root), ["src/new.py", "src/old.py"]
        )


if __name__ == "__main__":
    unittest.main()
