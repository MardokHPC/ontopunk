"""Revise (edit and certify) and certify-defaults tests."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import support

from ontopunk.core import model, service

CODE_A = "def f():\n    return 1\n"
CODE_B = "def g():\n    return 2\n"


def make_repo(testcase, extra=None, git=False):
    files = {
        "memory/README.md": "readme\n",
        "memory/billing/_domain.md": (
            "---\nsteward: billing-team\nscope: Billing rules.\n---\nProse.\n"
        ),
        "memory/plain/.keep": "not a page\n",
        "src/a.py": CODE_A,
        "src/b.py": CODE_B,
    }
    if extra:
        files.update(extra)
    if git:
        return support.make_git_repo(testcase, files)
    return support.make_temp_repo(testcase, files)


def run_cli_stdin(args, cwd, data):
    env = os.environ.copy()
    existing = env.get("PYTHONPATH")
    env["PYTHONPATH"] = str(support.ROOT) + (os.pathsep + existing if existing else "")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.run(
        [sys.executable, "-m", "ontopunk"] + list(args),
        cwd=str(cwd),
        env=env,
        input=data,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=60,
    )


class CertifyDefaultsTests(unittest.TestCase):
    def test_certify_candidate_uses_steward_and_explicit_owner_wins(self):
        root = make_repo(self)
        note = service.note(
            root, "refunds post once", domain="billing", anchors=("src/a.py#f",)
        )
        result = service.certify_candidate(root, note["id"])
        self.assertEqual(result["action"], "created")
        self.assertEqual(result["status"], "certified")
        page = (Path(root) / result["path"]).read_text(encoding="utf-8")
        self.assertIn("owner: billing-team\n", page)
        self.assertIn("anchors: src/a.py#f\n", page)

        other = service.note(
            root, "explicit owner note", domain="billing", anchors=("src/a.py#f",)
        )
        explicit = service.certify_candidate(root, other["id"], "ops")
        self.assertEqual(explicit["action"], "created")
        page2 = (Path(root) / explicit["path"]).read_text(encoding="utf-8")
        self.assertIn("owner: ops\n", page2)

        plain = service.note(
            root, "no steward note", domain="plain", anchors=("src/a.py#f",)
        )
        with self.assertRaises(model.OntoError) as raised:
            service.certify_candidate(root, plain["id"])
        self.assertEqual(raised.exception.category, "cannot-judge")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message, "owner is required (use --owner)"
        )
        works = service.certify_candidate(root, plain["id"], "ops")
        self.assertEqual(works["action"], "created")

    def test_certify_candidate_missing_anchors_exits_2(self):
        root = make_repo(
            self,
            extra={
                ".onto/notes.jsonl": (
                    '{"id": "dddddddddddd", "kind": "note", '
                    '"text": "legacy note", "domain": "billing"}\n'
                )
            },
        )
        with self.assertRaises(model.OntoError) as raised:
            service.certify_candidate(root, "dddddddddddd")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message,
            "at least one anchor is required (use --anchors)",
        )

    def test_cli_certify_uses_steward_default(self):
        root = make_repo(self)
        note_result = support.run_cli(
            [
                "note",
                "cli default owner",
                "--domain",
                "billing",
                "--anchor",
                "src/a.py#f",
                "--json",
            ],
            root,
        )
        self.assertEqual(note_result.code, 0, msg=note_result.err)
        note = json.loads(note_result.out)
        certified = support.run_cli(["certify", note["id"], "--json"], root)
        self.assertEqual(certified.code, 0, msg=certified.err)
        self.assertEqual(certified.err, "")
        payload = json.loads(certified.out)
        self.assertEqual(payload["status"], "certified")
        page = (Path(root) / payload["path"]).read_text(encoding="utf-8")
        self.assertIn("owner: billing-team\n", page)


class ReviseCandidateTests(unittest.TestCase):
    def test_revise_candidate_creates_certified_page_with_defaults(self):
        root = make_repo(self)
        note = service.note(
            root, "original note text", domain="billing", anchors=("src/a.py#f",)
        )
        revised = service.revise(root, note["id"], text="replacement note text")
        page_id = "billing/" + note["id"]
        self.assertEqual(
            revised,
            {
                "schema": "ontopunk.revise/1",
                "action": "revised",
                "target": note["id"],
                "page": page_id,
                "path": "memory/billing/%s.md" % note["id"],
                "status": "certified",
                "state": "fresh",
                "candidate_id": note["id"],
                "certified_commit": None,
            },
        )
        page = (Path(root) / revised["path"]).read_text(encoding="utf-8")
        self.assertIn("title: replacement note text\n", page)
        self.assertIn("owner: billing-team\n", page)
        self.assertIn("anchors: src/a.py#f\n", page)
        self.assertIn("- replacement note text (uncommitted)\n", page)
        check = service.check(root)
        self.assertTrue(check["ok"])
        self.assertEqual(check["info"], [])
        decisions = json.loads(
            (Path(root) / ".onto" / "decisions.json").read_text(encoding="utf-8")
        )
        self.assertEqual(decisions["promoted"], {note["id"]: page_id})
        with self.assertRaises(model.OntoError) as raised:
            service.revise(root, note["id"], title="Again")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message,
            "candidate already promoted: %s -> %s" % (note["id"], page_id),
        )

    def test_revise_candidate_body_file_and_stdin(self):
        root = make_repo(self)
        note = service.note(
            root, "candidate body", domain="billing", anchors=("src/a.py#f",)
        )
        body_dir = Path(support.make_temp_dir(self))
        body_path = body_dir / "body.md"
        body_path.write_bytes(b"# Custom body\r\n- full replacement\r\n")
        revised = service.revise(root, note["id"], body_file=str(body_path))
        self.assertEqual(revised["status"], "certified")
        page_bytes = (Path(root) / revised["path"]).read_bytes()
        self.assertNotIn(b"\r", page_bytes)
        self.assertTrue(
            page_bytes.endswith(b"---\n# Custom body\n- full replacement\n"),
            page_bytes,
        )

        root2 = make_repo(self)
        note2 = service.note(
            root2, "stdin body candidate", domain="billing", anchors=("src/a.py#f",)
        )
        proc = run_cli_stdin(
            ["revise", note2["id"], "--body-file", "-", "--json"],
            root2,
            b"## Facts\n- from stdin\n",
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr.decode("utf-8", "replace"))
        payload = json.loads(proc.stdout.decode("utf-8"))
        self.assertEqual(payload["schema"], "ontopunk.revise/1")
        self.assertEqual(payload["status"], "certified")
        page = (Path(root2) / payload["path"]).read_text(encoding="utf-8")
        self.assertTrue(page.endswith("## Facts\n- from stdin\n"))

    def test_revise_candidate_draft_and_rollback(self):
        root = make_repo(self)
        note = service.note(
            root, "draft revise", domain="billing", anchors=("src/a.py#f",)
        )
        drafted = service.revise(root, note["id"], draft=True)
        self.assertEqual(drafted["status"], "draft")
        self.assertEqual(drafted["state"], "draft")
        self.assertIsNone(drafted["certified_commit"])
        page = (Path(root) / drafted["path"]).read_text(encoding="utf-8")
        self.assertIn("status: draft\n", page)
        self.assertNotIn("certified_", page)

        other = service.note(
            root, "rollback revise", domain="billing", anchors=("src/a.py#f",)
        )
        failure = model.OntoError(
            "cannot-judge", "cannot write .onto/decisions.json: disk full", 2
        )
        with mock.patch.object(
            service.candidates, "write_decisions", side_effect=failure
        ):
            with self.assertRaises(model.OntoError) as raised:
                service.revise(root, other["id"], title="Rollback")
        self.assertIs(raised.exception, failure)
        self.assertFalse(
            (Path(root) / "memory" / "billing" / (other["id"] + ".md")).exists()
        )
        self.assertFalse(
            (Path(root) / ".onto" / "decisions.json")
            .read_text(encoding="utf-8")
            .count(other["id"])
        )

    def test_revise_candidate_missing_defaults_and_invalid_inputs(self):
        root = make_repo(
            self,
            extra={
                ".onto/learned/snippets.jsonl": (
                    '{"id": "cccccccccccc", "kind": "snippet", "text": "snippet text", '
                    '"source_ref": "docs/guide.md:1"}\n'
                )
            },
        )
        with self.assertRaises(model.OntoError) as raised:
            service.revise(
                root, "cccccccccccc", domain="plain", anchors=("src/a.py#f",)
            )
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message, "owner is required (use --owner)"
        )
        with self.assertRaises(model.OntoError) as raised:
            service.revise(root, "cccccccccccc", owner="ops", domain="billing")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message,
            "at least one anchor is required (use --anchors)",
        )
        revised = service.revise(
            root,
            "cccccccccccc",
            owner="ops",
            domain="billing",
            anchors=("src/a.py#f",),
        )
        self.assertEqual(revised["page"], "billing/cccccccccccc")
        self.assertEqual(revised["candidate_id"], "cccccccccccc")
        with self.assertRaises(model.OntoError) as raised:
            service.revise(root, "ffffffffffff", owner="ops")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message, "unknown candidate: ffffffffffff"
        )
        with self.assertRaises(model.OntoError) as raised:
            service.revise(root, "cccccccccccc", text="x", body="body")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message, "--text and --body-file are mutually exclusive"
        )


class RevisePageTests(unittest.TestCase):
    def page_fixture(self):
        return support.draft_page(
            title="Old title",
            owner="old-team",
            anchor_texts=["src/a.py#f"],
            body=support.VALID_BODY,
        )

    def test_revise_page_edits_fields_body_and_certifies(self):
        root = make_repo(
            self, extra={"memory/d/p.md": self.page_fixture()}
        )
        revised = service.revise(
            root,
            "d/p",
            title="New title",
            owner="new-team",
            anchors=("src/b.py#g",),
            text="One paragraph body.",
        )
        self.assertEqual(
            revised,
            {
                "schema": "ontopunk.revise/1",
                "action": "revised",
                "target": "d/p",
                "page": "d/p",
                "path": "memory/d/p.md",
                "status": "certified",
                "state": "fresh",
                "candidate_id": None,
                "certified_commit": None,
            },
        )
        page = (Path(root) / "memory" / "d" / "p.md").read_bytes()
        text = page.decode("utf-8")
        self.assertIn("title: New title\n", text)
        self.assertIn("owner: new-team\n", text)
        self.assertIn("anchors: src/b.py#g\n", text)
        self.assertNotIn("src/a.py#f", text)
        self.assertTrue(text.endswith("---\nOne paragraph body.\n"))
        self.assertNotIn(b"\r", page)
        check = service.check(root)
        self.assertTrue(check["ok"])
        self.assertEqual(check["info"], [])

        body_dir = Path(support.make_temp_dir(self))
        body_path = body_dir / "body.md"
        body_path.write_text("## Facts\n- replaced body\n", encoding="utf-8")
        again = service.revise(root, "d/p", body_file=str(body_path))
        self.assertEqual(again["status"], "certified")
        text2 = (Path(root) / "memory" / "d" / "p.md").read_text(encoding="utf-8")
        self.assertTrue(text2.endswith("## Facts\n- replaced body\n"))
        self.assertIn("owner: new-team\n", text2)

        demoted = service.revise(root, "memory/d/p.md", draft=True)
        self.assertEqual(demoted["status"], "draft")
        self.assertEqual(demoted["state"], "draft")
        text3 = (Path(root) / "memory" / "d" / "p.md").read_text(encoding="utf-8")
        self.assertIn("status: draft\n", text3)
        self.assertNotIn("certified_", text3)

    def test_revise_page_errors_write_nothing(self):
        original = self.page_fixture()
        root = make_repo(self, extra={"memory/d/p.md": original})
        page_path = Path(root) / "memory" / "d" / "p.md"
        cases = [
            ({"anchors": ("src/missing.py",)}, 1, "anchor-missing src/missing.py"),
            ({"text": "   "}, 1, "body must not be empty"),
            ({"anchors": ("../up.py",)}, 1, "validation failed:"),
            ({"domain": "billing"}, 2, "--domain and --page apply to candidate targets only"),
            ({"page": "slug"}, 2, "--domain and --page apply to candidate targets only"),
            ({"text": "x", "body_file": "ignored.md"}, 2, "mutually exclusive"),
        ]
        for kwargs, code, fragment in cases:
            with self.subTest(kwargs=kwargs):
                body_file = kwargs.pop("body_file", None)
                if body_file is not None:
                    kwargs["body_file"] = body_file
                with self.assertRaises(model.OntoError) as raised:
                    service.revise(root, "d/p", **kwargs)
                self.assertEqual(raised.exception.exit_code, code)
                self.assertIn(fragment, raised.exception.message)
                self.assertEqual(page_path.read_text(encoding="utf-8"), original)
        with self.assertRaises(model.OntoError) as raised:
            service.revise(root, "d/nope", title="x")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(raised.exception.message, "unknown page: d/nope")

    def test_revise_cli_text_and_parity(self):
        root = make_repo(self, extra={"memory/d/p.md": self.page_fixture()})
        result = support.run_cli(
            ["revise", "d/p", "--title", "CLI title", "--text", "CLI paragraph", "--json"],
            root,
        )
        self.assertEqual(result.code, 0, msg=result.err)
        self.assertEqual(result.err, "")
        payload = json.loads(result.out)
        self.assertEqual(payload["schema"], "ontopunk.revise/1")
        self.assertEqual(payload["page"], "d/p")
        self.assertEqual(payload["status"], "certified")
        page = (Path(root) / "memory" / "d" / "p.md").read_text(encoding="utf-8")
        self.assertIn("title: CLI title\n", page)
        self.assertTrue(page.endswith("CLI paragraph\n"))
        text_mode = support.run_cli(["revise", "d/p", "--draft"], root)
        self.assertEqual(text_mode.code, 0, msg=text_mode.err)
        self.assertEqual(
            text_mode.out,
            "revised page d/p (draft, draft) at memory/d/p.md\n",
        )


class ValidationParityTests(unittest.TestCase):
    def test_owner_and_title_limits_match_documented_tokens(self):
        root = make_repo(self)
        note = service.note(
            root, "parity note", domain="billing", anchors=("src/a.py#f",)
        )
        rejected = [
            {"owner": "a" * 81},
            {"owner": "team:core"},
            {"owner": "-team"},
            {"owner": "team;rm"},
            {"title": "t" * 201},
            {"title": "-title"},
        ]
        for kwargs in rejected:
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(model.OntoError) as raised:
                    service.certify_candidate(root, note["id"], **kwargs)
                self.assertEqual(raised.exception.exit_code, 2)
                self.assertEqual(raised.exception.category, "cannot-judge")
        owner = "a" + "b" * 79
        title = "t" * 200
        created = service.certify_candidate(
            root, note["id"], owner=owner, title=title
        )
        self.assertEqual(created["status"], "certified")
        page = (Path(root) / created["path"]).read_text(encoding="utf-8")
        self.assertIn("owner: %s\n" % owner, page)
        self.assertIn("title: %s\n" % title, page)

    def test_revise_text_and_field_limits_on_both_targets(self):
        page_text = support.draft_page(
            title="Old title",
            owner="old-team",
            anchor_texts=["src/a.py#f"],
            body=support.VALID_BODY,
        )
        root = make_repo(self, extra={"memory/d/p.md": page_text})
        page_path = Path(root) / "memory" / "d" / "p.md"
        for kwargs in (
            {"owner": "a" * 81},
            {"owner": "team:core"},
            {"title": "t" * 201},
            {"title": "-title"},
            {"text": "x" * 1001},
            {"text": "- leading dash"},
        ):
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(model.OntoError) as raised:
                    service.revise(root, "d/p", **kwargs)
                self.assertEqual(raised.exception.exit_code, 2)
                self.assertEqual(page_path.read_text(encoding="utf-8"), page_text)
        note = service.note(
            root, "candidate text limits", domain="billing", anchors=("src/a.py#f",)
        )
        for bad_text in ("y" * 1001, "- leading dash"):
            with self.subTest(text=bad_text[:12]):
                with self.assertRaises(model.OntoError) as raised:
                    service.revise(root, note["id"], text=bad_text)
                self.assertEqual(raised.exception.exit_code, 2)
        accepted = service.revise(
            root,
            "d/p",
            owner="ops @ team",
            title=" " + "T" * 200 + " ",
            text="x" * 1000,
        )
        self.assertEqual(accepted["status"], "certified")
        updated = page_path.read_text(encoding="utf-8")
        self.assertIn("owner: ops @ team\n", updated)
        self.assertIn("title: %s\n" % ("T" * 200), updated)
        self.assertTrue(updated.endswith("x" * 1000 + "\n"))
        draft = service.revise(root, note["id"], text="y" * 1000, draft=True)
        self.assertEqual(draft["status"], "draft")

    def test_cli_rejects_unsafe_owner_long_title_and_dashed_text(self):
        original = support.draft_page(
            title="Old title",
            owner="old-team",
            anchor_texts=["src/a.py#f"],
            body=support.VALID_BODY,
        )
        root = make_repo(self, extra={"memory/d/p.md": original})
        cases = [
            (["revise", "d/p", "--owner", "team:core", "--json"], "invalid owner"),
            (["revise", "d/p", "--title", "t" * 201, "--json"], "invalid title"),
            (["revise", "d/p", "--text=-leading", "--json"], "must not start"),
        ]
        for args, fragment in cases:
            with self.subTest(args=args[:2]):
                result = support.run_cli(args, root)
                self.assertEqual(result.code, 2)
                payload = json.loads(result.out)
                self.assertEqual(payload["schema"], "ontopunk.error/1")
                self.assertEqual(payload["exit_code"], 2)
                self.assertIn(fragment, payload["message"])
                self.assertIn("onto: ", result.err)
        self.assertEqual(
            (Path(root) / "memory" / "d" / "p.md").read_text(encoding="utf-8"),
            original,
        )


if __name__ == "__main__":
    unittest.main()
