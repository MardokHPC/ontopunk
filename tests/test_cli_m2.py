"""End-to-end CLI tests for note, certify and discard (text, JSON, exit codes)."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

import support

from ontopunk.core import candidates

CODE_A = "def f():\n    return 1\n"
CODE_B = "def g():\n    return 2\n"


def copy_mini(testcase):
    return support.copy_examples_mini(testcase)


def error_payload(category, message, exit_code):
    return {
        "schema": "ontopunk.error/1",
        "category": category,
        "message": message,
        "exit_code": exit_code,
    }


class ExamplesMiniCliFlowTests(unittest.TestCase):
    def test_note_review_certify_check_discard_on_mini_copy(self):
        repo = copy_mini(self)
        note_result = support.run_cli(
            [
                "note",
                "  Refunds   are idempotent per id ",
                "--domain",
                "billing",
                "--anchor",
                "src/refunds.py#RefundLedger.apply",
                "--source",
                "src/refunds.py",
                "--json",
            ],
            repo,
        )
        self.assertEqual(note_result.code, 0, msg=note_result.err)
        self.assertEqual(note_result.err, "")
        note = json.loads(note_result.out)
        expected_id = candidates.note_id(None, "Refunds are idempotent per id")
        self.assertEqual(
            note,
            {
                "schema": "ontopunk.note/1",
                "id": expected_id,
                "kind": "note",
                "text": "Refunds are idempotent per id",
                "domain": "billing",
                "page": None,
                "anchors": ["src/refunds.py#RefundLedger.apply"],
                "sources": ["src/refunds.py"],
                "created_commit": None,
                "created": True,
            },
        )
        pending_review = json.loads(
            support.run_cli(["review", "--json"], repo).out
        )
        self.assertEqual(
            pending_review["pending_candidates"],
            {"notes": 1, "snippets": 0, "total": 1},
        )
        certify = support.run_cli(
            ["certify", expected_id, "--owner", "billing-team", "--json"], repo
        )
        self.assertEqual(certify.code, 0, msg=certify.err)
        self.assertEqual(certify.err, "")
        self.assertEqual(
            json.loads(certify.out),
            {
                "schema": "ontopunk.certify/1",
                "action": "created",
                "page": "billing/" + expected_id,
                "path": "memory/billing/%s.md" % expected_id,
                "status": "certified",
                "state": "fresh",
                "candidate_id": expected_id,
                "certified_commit": None,
            },
        )
        page_path = Path(repo) / "memory" / "billing" / (expected_id + ".md")
        self.assertTrue(page_path.is_file())
        page_text = page_path.read_text(encoding="utf-8")
        self.assertIn("owner: billing-team\n", page_text)
        self.assertIn(
            "anchors: src/refunds.py#RefundLedger.apply\n", page_text
        )
        self.assertIn(
            "certified_anchors: src/refunds.py#RefundLedger.apply=", page_text
        )
        self.assertIn(
            "- Refunds are idempotent per id (src/refunds.py)\n", page_text
        )
        check_text = support.run_cli(["check"], repo)
        self.assertEqual(check_text.code, 0)
        self.assertEqual(check_text.err, "")
        self.assertEqual(check_text.out, "check ok\nno lint findings, no info\n")
        check_json = support.run_cli(["check", "--json"], repo)
        self.assertEqual(check_json.code, 0)
        self.assertTrue(json.loads(check_json.out)["ok"])
        review = json.loads(support.run_cli(["review", "--json"], repo).out)
        self.assertEqual(
            review["pending_candidates"], {"notes": 0, "snippets": 0, "total": 0}
        )
        self.assertEqual(review["counts"]["pages"], 3)
        self.assertEqual(review["counts"]["fresh"], 2)
        self.assertEqual(review["counts"]["draft"], 1)
        self.assertIn(
            "billing/" + expected_id,
            [page["id"] for page in review["by_state"]["fresh"]],
        )
        promoted = support.run_cli(
            ["discard", expected_id, "--json"], repo
        )
        self.assertEqual(promoted.code, 2)
        self.assertEqual(
            json.loads(promoted.out),
            error_payload(
                "cannot-judge",
                "candidate already promoted: %s -> billing/%s"
                % (expected_id, expected_id),
                2,
            ),
        )
        self.assertIn("candidate already promoted", promoted.err)
        second_note = json.loads(
            support.run_cli(
                [
                    "note",
                    "Temporary note",
                    "--domain",
                    "billing",
                    "--anchor",
                    "src/refunds.py",
                    "--json",
                ],
                repo,
            ).out
        )
        discard = support.run_cli(["discard", second_note["id"]], repo)
        self.assertEqual(discard.code, 0)
        self.assertEqual(discard.err, "")
        self.assertEqual(
            discard.out,
            "dismissed note candidate %s\n" % second_note["id"],
        )
        again = support.run_cli(["discard", second_note["id"]], repo)
        self.assertEqual(again.code, 0)
        self.assertEqual(again.out, "candidate %s already dismissed\n" % second_note["id"])
        again_json = support.run_cli(["discard", second_note["id"], "--json"], repo)
        self.assertEqual(
            json.loads(again_json.out),
            {
                "schema": "ontopunk.discard/1",
                "id": second_note["id"],
                "kind": "note",
                "newly_dismissed": False,
            },
        )
        decisions = json.loads(
            (Path(repo) / ".onto" / "decisions.json").read_text(encoding="utf-8")
        )
        self.assertEqual(decisions["promoted"], {expected_id: "billing/" + expected_id})
        self.assertEqual(decisions["dismissed"], [second_note["id"]])
        final_review = json.loads(support.run_cli(["review", "--json"], repo).out)
        self.assertEqual(
            final_review["pending_candidates"],
            {"notes": 0, "snippets": 0, "total": 0},
        )


class NoteCertifyDiscardTextTests(unittest.TestCase):
    def setUp(self):
        self.root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/a.py": CODE_A,
                "src/b.py": CODE_B,
            },
        )

    def test_note_text_output_and_idempotence(self):
        result = support.run_cli(
            [
                "note",
                "  Multi   word\n note ",
                "--domain",
                "billing",
                "--page",
                "refunds",
                "--anchor",
                "src/a.py#f",
                "--anchor",
                "src/a.py#f",
                "--source",
                "src/a.py",
                "--source",
                "docs/a.md",
            ],
            self.root,
        )
        expected_id = candidates.note_id(None, "Multi word note")
        self.assertEqual(result.code, 0, msg=result.err)
        self.assertEqual(result.err, "")
        self.assertEqual(
            result.out,
            "created note %s\n"
            "text: Multi word note\n"
            "domain: billing\n"
            "page: billing/refunds\n"
            "anchors: src/a.py#f\n"
            "sources: src/a.py, docs/a.md\n"
            "commit: uncommitted\n" % expected_id,
        )
        self.assertNotIn("\r", result.out)
        again = support.run_cli(
            [
                "note",
                "Multi word note",
                "--domain",
                "billing",
                "--page",
                "refunds",
                "--anchor",
                "src/a.py#f",
            ],
            self.root,
        )
        self.assertEqual(again.code, 0)
        self.assertEqual(again.err, "")
        self.assertEqual(
            again.out,
            "existing note %s\n"
            "text: Multi word note\n"
            "domain: billing\n"
            "page: billing/refunds\n"
            "anchors: src/a.py#f\n"
            "sources: src/a.py, docs/a.md\n"
            "commit: uncommitted\n" % expected_id,
        )
        minimal = support.run_cli(
            [
                "note",
                "Just text",
                "--domain",
                "d",
                "--anchor",
                "src/a.py#f",
            ],
            self.root,
        )
        minimal_id = candidates.note_id(None, "Just text")
        self.assertEqual(
            minimal.out,
            "created note %s\ntext: Just text\ndomain: d\n"
            "anchors: src/a.py#f\ncommit: uncommitted\n" % minimal_id,
        )
        self.assertEqual(minimal.err, "")

    def test_certify_and_demote_text_outputs(self):
        note = json.loads(
            support.run_cli(
                [
                    "note",
                    "gate note",
                    "--domain",
                    "d",
                    "--anchor",
                    "src/a.py#f",
                    "--json",
                ],
                self.root,
            ).out
        )
        created = support.run_cli(
            ["certify", note["id"], "--owner", "team"], self.root
        )
        self.assertEqual(created.code, 0, msg=created.err)
        self.assertEqual(created.err, "")
        self.assertEqual(
            created.out,
            "created page d/%s (certified, fresh) at memory/d/%s.md\n"
            "candidate: %s\n" % (note["id"], note["id"], note["id"]),
        )
        page_cert = support.run_cli(["certify", "d/" + note["id"]], self.root)
        self.assertEqual(page_cert.code, 0)
        self.assertEqual(
            page_cert.out,
            "certified page d/%s (certified, fresh) at memory/d/%s.md\n"
            % (note["id"], note["id"]),
        )
        demoted = support.run_cli(
            ["certify", "memory/d/%s.md" % note["id"], "--draft"], self.root
        )
        self.assertEqual(demoted.code, 0)
        self.assertEqual(
            demoted.out,
            "demoted page d/%s (draft, draft) at memory/d/%s.md\n"
            % (note["id"], note["id"]),
        )
        page = (Path(self.root) / "memory" / "d" / (note["id"] + ".md")).read_text(
            encoding="utf-8"
        )
        self.assertIn("status: draft\n", page)
        self.assertNotIn("certified_", page)

    def test_certify_candidate_flags_and_overrides(self):
        note = json.loads(
            support.run_cli(
                [
                    "note",
                    "one two three four five six seven",
                    "--domain",
                    "d",
                    "--anchor",
                    "src/a.py#f",
                    "--json",
                ],
                self.root,
            ).out
        )
        result = support.run_cli(
            [
                "certify",
                note["id"],
                "--owner",
                "ops",
                "--domain",
                "other",
                "--page",
                "custom",
                "--title",
                "Chosen title",
                "--anchors",
                "src/b.py#g, src/a.py#f",
                "--json",
            ],
            self.root,
        )
        self.assertEqual(result.code, 0, msg=result.err)
        payload = json.loads(result.out)
        self.assertEqual(payload["page"], "other/custom")
        self.assertEqual(payload["path"], "memory/other/custom.md")
        page = (Path(self.root) / "memory" / "other" / "custom.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("title: Chosen title\n", page)
        self.assertIn("owner: ops\n", page)
        self.assertIn("anchors: src/b.py#g, src/a.py#f\n", page)
        self.assertIn(
            "- one two three four five six seven (uncommitted)\n", page
        )
        second = json.loads(
            support.run_cli(
                [
                    "note",
                    "draft candidate",
                    "--domain",
                    "d",
                    "--anchor",
                    "src/missing.py",
                    "--json",
                ],
                self.root,
            ).out
        )
        draft = support.run_cli(
            [
                "certify",
                second["id"],
                "--owner",
                "team",
                "--page",
                "my-draft",
                "--draft",
            ],
            self.root,
        )
        self.assertEqual(draft.code, 0, msg=draft.err)
        self.assertEqual(
            draft.out,
            "created page d/my-draft (draft, draft) at memory/d/my-draft.md\n"
            "candidate: %s\n" % second["id"],
        )
        check = json.loads(support.run_cli(["check", "--json"], self.root).out)
        self.assertTrue(check["ok"])
        self.assertEqual(
            check["info"],
            [
                {
                    "page": "d/my-draft",
                    "rule": "unresolved-anchor",
                    "reasons": ["anchor-missing src/missing.py"],
                }
            ],
        )

    def test_git_commit_stamps_in_cli(self):
        root = support.make_git_repo(
            self,
            {"memory/README.md": "readme\n", "src/a.py": CODE_A},
        )
        head = support.git_head(self, root)
        note_result = support.run_cli(
            [
                "note",
                "git note",
                "--domain",
                "d",
                "--anchor",
                "src/a.py#f",
                "--json",
            ],
            root,
        )
        self.assertEqual(note_result.code, 0, msg=note_result.err)
        note = json.loads(note_result.out)
        self.assertEqual(note["created_commit"], head)
        certify = support.run_cli(
            ["certify", note["id"], "--owner", "team"], root
        )
        self.assertEqual(certify.code, 0, msg=certify.err)
        self.assertEqual(
            certify.out,
            "created page d/%s (certified, fresh) at memory/d/%s.md\n"
            "candidate: %s\n"
            "certified_commit: %s\n"
            % (note["id"], note["id"], note["id"], head[:7]),
        )
        page = (Path(root) / "memory" / "d" / (note["id"] + ".md")).read_text(
            encoding="utf-8"
        )
        self.assertIn("certified_commit: %s\n" % head[:7], page)
        self.assertIn("- git note (commit %s)\n" % head, page)
        recert = support.run_cli(["certify", "d/" + note["id"]], root)
        self.assertEqual(
            recert.out,
            "certified page d/%s (certified, fresh) at memory/d/%s.md\n"
            "certified_commit: %s\n" % (note["id"], note["id"], head[:7]),
        )
        again = support.run_cli(
            [
                "note",
                "git note",
                "--domain",
                "d",
                "--anchor",
                "src/a.py#f",
                "--json",
            ],
            root,
        )
        self.assertFalse(json.loads(again.out)["created"])


class WriteCliErrorTests(unittest.TestCase):
    def test_missing_memory_exit_2(self):
        root = support.make_temp_dir(self)
        for args in (
            ["note", "text"],
            ["note", "text", "--json"],
            ["certify", "abcdefabcdef", "--owner", "team", "--json"],
            ["discard", "abcdefabcdef", "--json"],
        ):
            with self.subTest(args=args):
                result = support.run_cli(args, root)
                self.assertEqual(result.code, 2)
                self.assertIn("memory/ not found (run onto init)", result.err)
                if "--json" in args:
                    self.assertEqual(
                        json.loads(result.out),
                        error_payload(
                            "cannot-judge", "memory/ not found (run onto init)", 2
                        ),
                    )
                else:
                    self.assertEqual(result.out, "")

    def test_input_and_target_errors(self):
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/a.py": CODE_A,
                "memory/d/bad.md": "---\ntitle: T\nowner: team\nstatus: draft\nanchors: src/a.py#f\ncolor: blue\n---\nPlain prose only.\n",
            },
        )
        cases = [
            (
                ["note", "x", "--anchor", "../up.py", "--json"],
                2,
                error_payload(
                    "cannot-judge", "domain is required (use --domain)", 2
                ),
            ),
            (
                ["note", "x", "--domain", "d", "--anchor", "../up.py", "--json"],
                2,
                error_payload(
                    "cannot-judge", "invalid anchor: ../up.py (dot segment)", 2
                ),
            ),
            (
                ["note", "x", "--domain", "Bad", "--json"],
                2,
                error_payload("cannot-judge", "invalid domain name: Bad", 2),
            ),
            (
                ["note", "x", "--domain", "d", "--json"],
                2,
                error_payload(
                    "cannot-judge",
                    "at least one anchor is required (use --anchor)",
                    2,
                ),
            ),
            (
                ["note", "x", "--page", "refunds", "--json"],
                2,
                error_payload("cannot-judge", "domain is required (use --domain)", 2),
            ),
            (
                ["certify", "abcdefabcdef", "--owner", "team", "--json"],
                2,
                error_payload("cannot-judge", "unknown candidate: abcdefabcdef", 2),
            ),
            (
                ["discard", "abcdefabcdef", "--json"],
                2,
                error_payload("cannot-judge", "unknown candidate: abcdefabcdef", 2),
            ),
            (
                ["certify", "d/nope", "--json"],
                2,
                error_payload("cannot-judge", "unknown page: d/nope", 2),
            ),
            (
                ["certify", "d/p", "--title", "X", "--json"],
                2,
                error_payload(
                    "cannot-judge",
                    "--domain, --page, --title and --anchors apply to candidate targets only",
                    2,
                ),
            ),
            (
                ["certify", "d/p", "--draft", "--owner", "team", "--json"],
                2,
                error_payload(
                    "cannot-judge",
                    "--owner cannot be combined with --draft on a page target",
                    2,
                ),
            ),
        ]
        for args, code, envelope in cases:
            with self.subTest(args=args):
                result = support.run_cli(args, root)
                self.assertEqual(result.code, code, msg=result.err)
                self.assertEqual(json.loads(result.out), envelope)
                self.assertTrue(result.err.startswith("onto: "))
                self.assertNotIn("\r", result.out + result.err)
        self.assertFalse((Path(root) / ".onto").exists())
        certify_page = support.run_cli(["certify", "d/bad", "--json"], root)
        self.assertEqual(certify_page.code, 1)
        payload = json.loads(certify_page.out)
        self.assertEqual(payload["schema"], "ontopunk.error/1")
        self.assertEqual(payload["category"], "violation")
        self.assertEqual(payload["exit_code"], 1)
        self.assertIn("validation failed:", payload["message"])
        self.assertIn("unknown key: color", payload["message"])
        self.assertEqual(
            certify_page.err, "onto: " + payload["message"] + "\n"
        )
        text_mode = support.run_cli(["certify", "d/bad"], root)
        self.assertEqual(text_mode.code, 1)
        self.assertEqual(text_mode.out, "")
        self.assertEqual(text_mode.err, "onto: " + payload["message"] + "\n")

    def test_certify_validation_exit_1_and_missing_owner_exit_2(self):
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/a.py": CODE_A,
            },
        )
        note = json.loads(
            support.run_cli(
                [
                    "note",
                    "needs missing anchor",
                    "--domain",
                    "d",
                    "--anchor",
                    "src/missing.py",
                    "--json",
                ],
                root,
            ).out
        )
        no_owner = support.run_cli(["certify", note["id"], "--json"], root)
        self.assertEqual(no_owner.code, 2)
        self.assertEqual(
            json.loads(no_owner.out),
            error_payload("cannot-judge", "owner is required (use --owner)", 2),
        )
        self.assertEqual(no_owner.err, "onto: owner is required (use --owner)\n")
        missing_anchor = support.run_cli(
            ["certify", note["id"], "--owner", "team", "--json"], root
        )
        self.assertEqual(missing_anchor.code, 1)
        expected = error_payload(
            "violation", "validation failed: anchor-missing src/missing.py", 1
        )
        self.assertEqual(json.loads(missing_anchor.out), expected)
        self.assertEqual(
            missing_anchor.err,
            "onto: validation failed: anchor-missing src/missing.py\n",
        )
        text_mode = support.run_cli(
            ["certify", note["id"], "--owner", "team"], root
        )
        self.assertEqual(text_mode.code, 1)
        self.assertEqual(text_mode.out, "")
        self.assertEqual(text_mode.err, missing_anchor.err)
        self.assertFalse(
            (Path(root) / "memory" / "d" / (note["id"] + ".md")).exists()
        )
        self.assertFalse((Path(root) / ".onto" / "decisions.json").exists())
        empty_anchors = support.run_cli(
            [
                "certify",
                note["id"],
                "--owner",
                "team",
                "--anchors",
                "",
                "--json",
            ],
            root,
        )
        self.assertEqual(empty_anchors.code, 2)
        self.assertIn("invalid anchor", json.loads(empty_anchors.out)["message"])


if __name__ == "__main__":
    unittest.main()
