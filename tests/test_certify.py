"""Service state-machine tests for certify/demote with temporary git repos."""

from __future__ import annotations

import json
import os
import unittest
from pathlib import Path
from unittest import mock

import support

from ontopunk.core import candidates, model, service

CODE_A = "def f():\n    return 1\n"
CODE_B = "def g():\n    return 2\n"


def body_for(text, label):
    return (
        "## Facts\n"
        "- %s (%s)\n"
        "## Decisions\n"
        "None.\n"
        "## Invariants and traps\n"
        "None.\n"
        "## Open questions\n"
        "None.\n"
    ) % (text, label)


class CertifyCandidateTests(unittest.TestCase):
    def test_creates_fresh_certified_page_in_git_repo(self):
        root = support.make_git_repo(
            self,
            {"memory/README.md": "readme\n", "src/refunds.py": CODE_A},
        )
        head = support.git_head(self, root)
        note = service.note(
            root,
            "Refunds are applied once per refund id",
            domain="billing",
            anchors=("src/refunds.py#f",),
            sources=("src/refunds.py",),
        )
        notes_before = (Path(root) / ".onto" / "notes.jsonl").read_bytes()
        result = service.certify_candidate(root, note["id"], "billing-team")
        page_id = "billing/" + note["id"]
        rel_path = "memory/billing/%s.md" % note["id"]
        self.assertEqual(
            result,
            {
                "schema": "ontopunk.certify/1",
                "action": "created",
                "page": page_id,
                "path": rel_path,
                "status": "certified",
                "state": "fresh",
                "candidate_id": note["id"],
                "certified_commit": head[:7],
            },
        )
        body = body_for("Refunds are applied once per refund id", "src/refunds.py")
        anchor_hash = support.anchors.hash_bytes(CODE_A.encode("utf-8"))
        body_hash = support.anchors.hash_bytes(body.encode("utf-8"))
        expected_page = (
            "---\n"
            "title: Refunds are applied once per refund\n"
            "owner: billing-team\n"
            "status: certified\n"
            "anchors: src/refunds.py#f\n"
            "sources: src/refunds.py\n"
            "certified_anchors: src/refunds.py#f=" + anchor_hash + "\n"
            "certified_body: " + body_hash + "\n"
            "certified_commit: " + head[:7] + "\n"
            "---\n" + body
        )
        page_bytes = (Path(root) / rel_path).read_bytes()
        self.assertEqual(page_bytes, expected_page.encode("utf-8"))
        self.assertNotIn(b"\r", page_bytes)
        self.assertEqual(
            (Path(root) / ".onto" / "notes.jsonl").read_bytes(), notes_before
        )
        self.assertEqual(
            (Path(root) / ".onto" / "decisions.json").read_text(encoding="utf-8"),
            json.dumps(
                {"promoted": {note["id"]: page_id}, "dismissed": []},
                ensure_ascii=True,
            )
            + "\n",
        )
        check = service.check(root)
        self.assertTrue(check["ok"])
        self.assertEqual(check["info"], [])
        self.assertEqual(check["lint"], [])
        review = service.review(root)
        self.assertEqual(
            [page["id"] for page in review["by_state"]["fresh"]], [page_id]
        )
        self.assertEqual(
            review["pending_candidates"], {"notes": 0, "snippets": 0, "total": 0}
        )
        with self.assertRaises(model.OntoError) as raised:
            service.certify_candidate(root, note["id"], "billing-team")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message,
            "candidate already promoted: %s -> %s" % (note["id"], page_id),
        )

    def test_titles_overrides_and_defaults(self):
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/a.py": CODE_A,
                "src/b.py": CODE_B,
            },
        )
        first = service.note(
            root,
            "one two three four five six seven eight",
            domain="d",
            anchors=("src/a.py#f",),
            sources=("docs/a.md",),
        )
        result = service.certify_candidate(root, first["id"], "team")
        page = (Path(root) / result["path"]).read_text(encoding="utf-8")
        self.assertIn("title: one two three four five six\n", page)
        self.assertIn("anchors: src/a.py#f\n", page)
        self.assertIn("sources: docs/a.md\n", page)
        self.assertNotIn("certified_commit:", page)
        self.assertIn(
            "- one two three four five six seven eight (docs/a.md)\n", page
        )
        second = service.note(
            root,
            "second note text",
            domain="d",
            anchors=("src/a.py#f",),
        )
        result2 = service.certify_candidate(
            root,
            second["id"],
            "ops",
            domain="other",
            page="custom-page",
            title="Chosen title",
            anchors=("src/b.py#g",),
        )
        self.assertEqual(result2["page"], "other/custom-page")
        self.assertEqual(result2["path"], "memory/other/custom-page.md")
        page2 = (Path(root) / result2["path"]).read_text(encoding="utf-8")
        self.assertIn("title: Chosen title\n", page2)
        self.assertIn("owner: ops\n", page2)
        self.assertIn("anchors: src/b.py#g\n", page2)
        self.assertNotIn("sources:", page2)
        self.assertIn("- second note text (uncommitted)\n", page2)
        long_words = (
            "aaaaaaaaaaaa bbbbbbbbbbbb cccccccccccc dddddddddddd "
            "eeeeeeeeeeee ffffffffffff gggggggggggg"
        )
        third = service.note(
            root, long_words, domain="d", anchors=("src/a.py#f",)
        )
        result3 = service.certify_candidate(
            root, third["id"], "team", anchors=("src/a.py#f",)
        )
        page3 = (Path(root) / result3["path"]).read_text(encoding="utf-8")
        expected_title = "aaaaaaaaaaaa bbbbbbbbbbbb cccccccccccc dddddddddddd eeeeeeee"
        self.assertEqual(len(expected_title), 60)
        self.assertIn("title: " + expected_title + "\n", page3)

    def test_draft_pages(self):
        root = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
        note = service.note(
            root, "draft candidate text", domain="d", anchors=("memory/README.md",)
        )
        result = service.certify_candidate(root, note["id"], "team", draft=True)
        self.assertEqual(
            result,
            {
                "schema": "ontopunk.certify/1",
                "action": "created",
                "page": "d/" + note["id"],
                "path": "memory/d/%s.md" % note["id"],
                "status": "draft",
                "state": "draft",
                "candidate_id": note["id"],
                "certified_commit": None,
            },
        )
        expected = (
            "---\n"
            "title: draft candidate text\n"
            "owner: team\n"
            "status: draft\n"
            "anchors: memory/README.md\n"
            "---\n"
            "## Facts\n"
            "- draft candidate text (uncommitted)\n"
            "## Decisions\n"
            "None.\n"
            "## Invariants and traps\n"
            "None.\n"
            "## Open questions\n"
            "None.\n"
        )
        self.assertEqual(
            (Path(root) / result["path"]).read_bytes(), expected.encode("utf-8")
        )
        check = service.check(root)
        self.assertTrue(check["ok"])
        self.assertEqual(check["info"], [])
        self.assertEqual(check["lint"], [])

        unresolved = service.note(
            root, "draft with missing anchor", domain="d", anchors=("src/missing.py",)
        )
        result2 = service.certify_candidate(
            root, unresolved["id"], "team", draft=True
        )
        self.assertEqual(result2["status"], "draft")
        check2 = service.check(root)
        self.assertTrue(check2["ok"])
        self.assertEqual(
            check2["info"],
            [
                {
                    "page": "d/" + unresolved["id"],
                    "rule": "unresolved-anchor",
                    "reasons": ["anchor-missing src/missing.py"],
                }
            ],
        )
        self.assertEqual(check2["lint"], [])

    def test_missing_anchors_exit_1_without_writing(self):
        root = support.make_temp_repo(
            self,
            {"memory/README.md": "readme\n", "src/a.py": CODE_A},
        )
        notes_path = Path(root) / ".onto" / "notes.jsonl"
        missing_path = service.note(
            root, "missing anchor note", domain="d", anchors=("src/missing.py",)
        )
        missing_symbol = service.note(
            root, "missing symbol note", domain="d", anchors=("src/a.py#missing",)
        )
        before_notes = notes_path.read_bytes()
        cases = [
            (
                missing_path["id"],
                "validation failed: anchor-missing src/missing.py",
            ),
            (
                missing_symbol["id"],
                "validation failed: symbol-missing src/a.py#missing",
            ),
        ]
        for candidate_id, message in cases:
            with self.subTest(candidate_id=candidate_id):
                with self.assertRaises(model.OntoError) as raised:
                    service.certify_candidate(root, candidate_id, "team")
                self.assertEqual(raised.exception.category, "violation")
                self.assertEqual(raised.exception.exit_code, 1)
                self.assertEqual(raised.exception.message, message)
                self.assertFalse(
                    (Path(root) / "memory" / "d").exists(),
                )
                self.assertFalse(
                    (Path(root) / ".onto" / "decisions.json").exists()
                )
                self.assertEqual(notes_path.read_bytes(), before_notes)

    def test_legacy_candidate_without_anchors_exits_2(self):
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/a.py": CODE_A,
                ".onto/notes.jsonl": (
                    '{"id": "eeeeeeeeeeee", "kind": "note", '
                    '"text": "legacy no anchors", "domain": "d"}\n'
                ),
            },
        )
        with self.assertRaises(model.OntoError) as raised:
            service.certify_candidate(root, "eeeeeeeeeeee", "team")
        self.assertEqual(raised.exception.category, "cannot-judge")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message, "at least one anchor is required (use --anchors)"
        )
        self.assertFalse((Path(root) / "memory" / "d").exists())
        self.assertFalse((Path(root) / ".onto" / "decisions.json").exists())

    def test_validation_inputs_and_lookup_errors(self):
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/a.py": CODE_A,
                ".onto/notes.jsonl": (
                    '{"id": "abababababab", "kind": "note", '
                    '"text": "no domain note", "anchors": ["src/a.py#f"]}\n'
                ),
            },
        )
        note = service.note(
            root, "error note", domain="d", anchors=("src/a.py#f",)
        )
        no_domain_note = {"id": "abababababab"}
        error_cases = [
            ({"owner": None}, "owner is required (use --owner)"),
            ({"owner": "   "}, "owner is required (use --owner)"),
            ({"owner": "a\nb"}, "invalid owner: a\nb"),
            ({"owner": "team", "domain": "Bad"}, "invalid domain name: Bad"),
            ({"owner": "team", "page": "Bad_Slug"}, "invalid page name: Bad_Slug"),
            ({"owner": "team", "title": "   "}, "invalid title: " + "   "),
            ({"owner": "team", "title": "a\nb"}, "invalid title: a\nb"),
            (
                {"owner": "team", "anchors": ("../up.py",)},
                "invalid anchor: ../up.py (dot segment)",
            ),
        ]
        for kwargs, message in error_cases:
            with self.subTest(message=message):
                with self.assertRaises(model.OntoError) as raised:
                    service.certify_candidate(root, note["id"], **kwargs)
                self.assertEqual(raised.exception.category, "cannot-judge")
                self.assertEqual(raised.exception.exit_code, 2)
                self.assertEqual(raised.exception.message, message)
        with self.assertRaises(model.OntoError) as raised:
            service.certify_candidate(root, "abcdefabcdef", "team")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message, "unknown candidate: abcdefabcdef"
        )
        with self.assertRaises(model.OntoError) as raised:
            service.certify_candidate(root, no_domain_note["id"], "team")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message, "domain is required (use --domain)"
        )
        self.assertFalse((Path(root) / "memory" / "d").exists())
        empty = support.make_temp_dir(self)
        with self.assertRaises(model.OntoError) as raised:
            service.certify_candidate(empty, "abcdefabcdef", "team")
        self.assertEqual(raised.exception.message, "memory/ not found (run onto init)")

    def test_existing_page_and_corrupt_state_errors(self):
        root = support.make_temp_repo(
            self,
            {"memory/README.md": "readme\n", "src/a.py": CODE_A},
        )
        note = service.note(
            root, "existing page note", domain="d", anchors=("src/a.py#f",)
        )
        target = Path(root) / "memory" / "d" / (note["id"] + ".md")
        support.write_file(root, "memory/d/%s.md" % note["id"], "existing\n")
        with self.assertRaises(model.OntoError) as raised:
            service.certify_candidate(root, note["id"], "team")
        self.assertEqual(raised.exception.category, "violation")
        self.assertEqual(raised.exception.exit_code, 1)
        self.assertEqual(
            raised.exception.message,
            "page already exists: memory/d/%s.md" % note["id"],
        )
        self.assertEqual(target.read_bytes(), b"existing\n")
        self.assertFalse((Path(root) / ".onto" / "decisions.json").exists())

        note2 = service.note(
            root, "directory target note", domain="d", anchors=("src/a.py#f",)
        )
        os.makedirs(os.path.join(root, "memory", "d", note2["id"] + ".md"))
        with self.assertRaises(model.OntoError) as raised:
            service.certify_candidate(root, note2["id"], "team")
        self.assertEqual(raised.exception.exit_code, 1)
        self.assertEqual(
            raised.exception.message,
            "page already exists: memory/d/%s.md" % note2["id"],
        )

        note3 = service.note(
            root, "corrupt decisions note", domain="d", anchors=("src/a.py#f",)
        )
        support.write_file(root, ".onto/decisions.json", "{broken\n")
        with self.assertRaises(model.OntoError) as raised:
            service.certify_candidate(root, note3["id"], "team")
        self.assertEqual(raised.exception.category, "cannot-judge")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertIn("invalid .onto/decisions.json", raised.exception.message)
        self.assertFalse(
            (Path(root) / "memory" / "d" / (note3["id"] + ".md")).exists()
        )
        self.assertEqual(
            (Path(root) / ".onto" / "decisions.json").read_bytes(), b"{broken\n"
        )

    def test_malformed_candidate_records(self):
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/a.py": CODE_A,
                ".onto/notes.jsonl": (
                    '{"id": "eeeeeeeeeeee", "kind": "note", "domain": "d"}\n'
                    '{"id": "ffffffffffff", "kind": "note", "text": "bad anchors", '
                    '"domain": "d", "anchors": "not-a-list"}\n'
                    '{"id": "111111111111", "kind": "note", "text": "bad domain", '
                    '"domain": "Bad"}\n'
                ),
                ".onto/learned/snippets.jsonl": (
                    '{"id": "dddddddddddd", "kind": "snippet", "text": "no ref"}\n'
                ),
            },
        )
        for candidate_id, fragment in (
            ("eeeeeeeeeeee", "invalid candidate record: eeeeeeeeeeee"),
            ("ffffffffffff", "invalid candidate record: ffffffffffff"),
        ):
            with self.subTest(candidate_id=candidate_id):
                with self.assertRaises(model.OntoError) as raised:
                    service.certify_candidate(root, candidate_id, "team")
                self.assertEqual(raised.exception.exit_code, 2)
                self.assertEqual(raised.exception.message, fragment)
        with self.assertRaises(model.OntoError) as raised:
            service.certify_candidate(root, "111111111111", "team")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(raised.exception.message, "invalid domain name: Bad")
        with self.assertRaises(model.OntoError) as raised:
            service.certify_candidate(
                root, "dddddddddddd", "team", domain="d", draft=True
            )
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message, "invalid candidate record: dddddddddddd"
        )

    def test_snippet_candidates(self):
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/a.py": CODE_A,
                ".onto/learned/snippets.jsonl": (
                    '{"id": "dddddddddddd", "kind": "snippet", "source_kind": "doc", '
                    '"source_path": "docs/guide.md", "source_ref": "docs/guide.md:12", '
                    '"source_sha256": "aaaaaaaaaaaa", "source_time": 0, '
                    '"text": "  Snippets   keep   invariants ", "term": "invariant"}\n'
                    '{"id": "cccccccccccc", "kind": "snippet", "source_kind": "commit", '
                    '"source_ref": "commit:abcdef1", "text": "commit snippet"}\n'
                ),
            },
        )
        result = service.certify_candidate(
            root,
            "dddddddddddd",
            "team",
            domain="d",
            anchors=("src/a.py#f",),
        )
        page = (Path(root) / result["path"]).read_text(encoding="utf-8")
        self.assertIn("title: Snippets keep invariants\n", page)
        self.assertIn("anchors: src/a.py#f\n", page)
        self.assertIn("sources: docs/guide.md:12\n", page)
        self.assertIn("- Snippets keep invariants (docs/guide.md:12)\n", page)
        draft = service.certify_candidate(
            root, "cccccccccccc", "team", domain="d", draft=True
        )
        page2 = (Path(root) / draft["path"]).read_text(encoding="utf-8")
        self.assertIn("status: draft\n", page2)
        self.assertIn("anchors:\n", page2)
        self.assertIn("sources: commit:abcdef1\n", page2)
        self.assertIn("- commit snippet (commit:abcdef1)\n", page2)
        self.assertTrue(service.check(root)["ok"])

    def test_certify_candidate_rolls_back_page_when_decisions_write_fails(self):
        root = support.make_temp_repo(
            self,
            {"memory/README.md": "readme\n", "src/a.py": CODE_A},
        )
        note = service.note(
            root, "rollback note", domain="d", anchors=("src/a.py#f",)
        )
        page_path = Path(root) / "memory" / "d" / (note["id"] + ".md")
        failure = model.OntoError(
            "cannot-judge", "cannot write .onto/decisions.json: disk full", 2
        )
        with mock.patch.object(
            service.candidates, "write_decisions", side_effect=failure
        ):
            with self.assertRaises(model.OntoError) as raised:
                service.certify_candidate(root, note["id"], "team")
        self.assertIs(raised.exception, failure)
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertFalse(page_path.exists())
        self.assertFalse((Path(root) / ".onto" / "decisions.json").exists())
        self.assertEqual(
            service.review(root)["pending_candidates"]["notes"], 1
        )
        retried = service.certify_candidate(root, note["id"], "team")
        self.assertEqual(retried["action"], "created")
        self.assertTrue(page_path.is_file())
        self.assertTrue(service.check(root)["ok"])
        self.assertIn(
            note["id"],
            json.loads(
                (Path(root) / ".onto" / "decisions.json").read_text(encoding="utf-8")
            )["promoted"],
        )

    def test_control_characters_rejected_in_note_and_candidate(self):
        root = support.make_temp_repo(
            self,
            {"memory/README.md": "readme\n", "src/a.py": CODE_A},
        )
        for text in ("bad\x00text", "bad\x01text", "bad\x7ftext"):
            with self.subTest(text=repr(text)):
                with self.assertRaises(model.OntoError) as raised:
                    service.note(root, text, domain="d", anchors=("src/a.py#f",))
                self.assertEqual(raised.exception.category, "cannot-judge")
                self.assertEqual(raised.exception.exit_code, 2)
                self.assertEqual(
                    raised.exception.message,
                    "note text must not contain control characters",
                )
                self.assertFalse((Path(root) / ".onto").exists())
        crafted = json.dumps(
            {
                "id": "eeeeeeeeeeee",
                "kind": "note",
                "text": "bad\u0000text\u0001here",
                "domain": "d",
                "anchors": ["src/a.py#f"],
            },
            ensure_ascii=True,
        )
        support.write_file(root, ".onto/notes.jsonl", crafted + "\n")
        with self.assertRaises(model.OntoError) as raised:
            service.certify_candidate(root, "eeeeeeeeeeee", "team")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message, "invalid candidate record: eeeeeeeeeeee"
        )
        self.assertFalse((Path(root) / "memory" / "d").exists())
        self.assertFalse((Path(root) / ".onto" / "decisions.json").exists())

    def test_lookup_order_checks_decisions_before_candidate_records(self):
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                ".onto/decisions.json": json.dumps(
                    {
                        "promoted": {"aaaaaaaaaaaa": "d/p"},
                        "dismissed": ["bbbbbbbbbbbb"],
                    },
                    ensure_ascii=True,
                )
                + "\n",
            },
        )
        with self.assertRaises(model.OntoError) as raised:
            service.certify_candidate(root, "aaaaaaaaaaaa", "team")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message,
            "candidate already promoted: aaaaaaaaaaaa -> d/p",
        )
        with self.assertRaises(model.OntoError) as raised:
            service.certify_candidate(root, "bbbbbbbbbbbb", "team")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message, "candidate is dismissed: bbbbbbbbbbbb"
        )
        with self.assertRaises(model.OntoError) as raised:
            service.certify_candidate(root, "cccccccccccc", "team")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message, "unknown candidate: cccccccccccc"
        )

    def test_note_commit_source_label_in_git_repo(self):
        root = support.make_git_repo(
            self,
            {"memory/README.md": "readme\n", "src/a.py": CODE_A},
        )
        head = support.git_head(self, root)
        note = service.note(
            root, "committed note", domain="d", anchors=("src/a.py#f",)
        )
        result = service.certify_candidate(root, note["id"], "team")
        page = (Path(root) / result["path"]).read_text(encoding="utf-8")
        self.assertNotIn("sources:", page)
        self.assertIn("- committed note (commit %s)\n" % head, page)
        self.assertIn("certified_commit: %s\n" % head[:7], page)


class CertifyPageTests(unittest.TestCase):
    def page_with_anchor(self, root, domain="d", slug="p"):
        return support.write_file(
            root,
            "memory/%s/%s.md" % (domain, slug),
            "---\n"
            "sources: src/a.py\n"
            "anchors: src/a.py#f\n"
            "owner: team\n"
            "title: My page\n"
            "status: draft\n"
            "---\n" + support.VALID_BODY,
        )

    def test_canonical_header_crlf_normalization_and_body_preserved(self):
        root = support.make_git_repo(
            self,
            {"memory/README.md": "readme\n", "src/a.py": CODE_A},
        )
        head = support.git_head(self, root)
        page_text = (
            "---\n"
            "sources: src/a.py\n"
            "anchors: src/a.py#f\n"
            "owner: team\n"
            "title: My page\n"
            "status: draft\n"
            "---\n" + support.VALID_BODY
        )
        crlf = page_text.replace("\n", "\r\n").encode("utf-8")
        support.write_file(root, "memory/d/p.md", crlf)
        result = service.certify_page(root, "d/p")
        self.assertEqual(
            result,
            {
                "schema": "ontopunk.certify/1",
                "action": "certified",
                "page": "d/p",
                "path": "memory/d/p.md",
                "status": "certified",
                "state": "fresh",
                "candidate_id": None,
                "certified_commit": head[:7],
            },
        )
        anchor_hash = support.anchors.hash_bytes(CODE_A.encode("utf-8"))
        body_hash = support.anchors.hash_bytes(support.VALID_BODY.encode("utf-8"))
        expected = (
            "---\n"
            "title: My page\n"
            "owner: team\n"
            "status: certified\n"
            "anchors: src/a.py#f\n"
            "sources: src/a.py\n"
            "certified_anchors: src/a.py#f=" + anchor_hash + "\n"
            "certified_body: " + body_hash + "\n"
            "certified_commit: " + head[:7] + "\n"
            "---\n" + support.VALID_BODY
        )
        data = (Path(root) / "memory/d/p.md").read_bytes()
        self.assertEqual(data, expected.encode("utf-8"))
        self.assertNotIn(b"\r", data)
        self.assertTrue(service.check(root)["ok"])

        trailing = support.page_from_pairs(
            [
                ("title", "No trailing newline"),
                ("owner", "team"),
                ("status", "draft"),
                ("anchors", "src/a.py#f"),
            ],
            support.VALID_BODY.rstrip("\n"),
        )
        support.write_file(root, "memory/d/q.md", trailing)
        service.certify_page(root, "memory/d/q.md")
        raw = (Path(root) / "memory/d/q.md").read_bytes()
        marker = b"\n---\n"
        body_bytes = raw.split(marker, 1)[1]
        self.assertEqual(body_bytes, support.VALID_BODY.rstrip("\n").encode("utf-8"))
        self.assertTrue(service.check(root)["ok"])

    def test_owner_override_and_target_forms(self):
        root = support.make_temp_repo(
            self,
            {"memory/README.md": "readme\n", "src/a.py": CODE_A},
        )
        self.page_with_anchor(root)
        first = service.certify_page(root, "memory/d/p.md", owner="new-team")
        self.assertEqual(first["certified_commit"], None)
        page = (Path(root) / "memory/d/p.md").read_text(encoding="utf-8")
        self.assertIn("owner: new-team\n", page)
        self.assertNotIn("certified_commit:", page)
        second = service.certify_page(root, "d/p")
        self.assertEqual(second["page"], "d/p")
        page = (Path(root) / "memory/d/p.md").read_text(encoding="utf-8")
        self.assertIn("owner: new-team\n", page)
        for target in ("nope", "d/nope", "memory/d/nope.md", "memory/d/p", "d/p.md"):
            with self.subTest(target=target):
                with self.assertRaises(model.OntoError) as raised:
                    service.certify_page(root, target)
                self.assertEqual(raised.exception.category, "cannot-judge")
                self.assertEqual(raised.exception.exit_code, 2)
                self.assertEqual(raised.exception.message, "unknown page: %s" % target)
        os.makedirs(os.path.join(root, "memory", "d", "dir.md"))
        with self.assertRaises(model.OntoError) as raised:
            service.certify_page(root, "d/dir")
        self.assertEqual(raised.exception.exit_code, 2)
        with self.assertRaises(model.OntoError) as raised:
            service.certify_page(root, "d/p", owner="  ")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertIn("invalid owner", raised.exception.message)

    def test_recertify_after_anchor_add_remove_rename(self):
        files = {"src/a.py": CODE_A, "src/b.py": CODE_B}
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/a.py": CODE_A,
                "src/b.py": CODE_B,
                "memory/d/p.md": support.certified_page(["src/a.py#f"], files),
            },
        )
        page_path = Path(root) / "memory" / "d" / "p.md"

        def set_anchors(value):
            lines = page_path.read_text(encoding="utf-8").split("\n")
            for index, line in enumerate(lines):
                if line.startswith("anchors: "):
                    lines[index] = "anchors: " + value
                    break
            else:
                raise AssertionError("no anchors line")
            page_path.write_bytes(("\n".join(lines)).encode("utf-8"))

        def certified_anchors_line():
            header = page_path.read_text(encoding="utf-8").split("---\n")[1]
            for line in header.splitlines():
                if line.startswith("certified_anchors: "):
                    return line
            raise AssertionError("no certified_anchors line")

        hash_a = support.anchors.hash_bytes(CODE_A.encode("utf-8"))
        hash_b = support.anchors.hash_bytes(CODE_B.encode("utf-8"))
        hash_d = support.anchors.hash_bytes(b"def h():\n    return 3\n")
        self.assertTrue(service.check(root)["ok"])

        set_anchors("src/a.py#f, src/b.py#g")
        before = service.check(root)
        self.assertFalse(before["ok"])
        self.assertEqual(
            before["info"][0]["reasons"], ["anchor-changed src/b.py#g"]
        )
        result = service.certify_page(root, "d/p")
        self.assertEqual(result["action"], "certified")
        self.assertTrue(service.check(root)["ok"])
        self.assertEqual(
            certified_anchors_line(),
            "certified_anchors: src/a.py#f=%s, src/b.py#g=%s" % (hash_a, hash_b),
        )

        set_anchors("src/b.py#g")
        before = service.check(root)
        self.assertFalse(before["ok"])
        self.assertEqual(
            [item["message"] for item in before["lint"]],
            ["certified_anchors key is not an anchor: src/a.py#f"],
        )
        self.assertEqual(service.certify_page(root, "memory/d/p.md")["action"], "certified")
        self.assertTrue(service.check(root)["ok"])
        self.assertEqual(
            certified_anchors_line(), "certified_anchors: src/b.py#g=%s" % hash_b
        )

        os.rename(
            os.path.join(root, "src", "b.py"), os.path.join(root, "src", "c.py")
        )
        stale = service.check(root)
        self.assertTrue(stale["ok"])
        self.assertEqual(
            stale["info"],
            [
                {
                    "page": "d/p",
                    "rule": "stale",
                    "reasons": ["anchor-missing src/b.py"],
                }
            ],
        )
        set_anchors("src/c.py#g")
        self.assertEqual(service.certify_page(root, "d/p")["action"], "certified")
        self.assertTrue(service.check(root)["ok"])
        self.assertEqual(
            certified_anchors_line(), "certified_anchors: src/c.py#g=%s" % hash_b
        )

        os.remove(os.path.join(root, "src", "c.py"))
        support.write_file(root, "src/d.py", "def h():\n    return 3\n")
        self.assertEqual(service.check(root)["info"][0]["rule"], "stale")
        set_anchors("src/d.py#h")
        self.assertEqual(service.certify_page(root, "d/p")["action"], "certified")
        final = service.check(root)
        self.assertTrue(final["ok"])
        self.assertEqual(final["lint"], [])
        self.assertEqual(
            certified_anchors_line(), "certified_anchors: src/d.py#h=%s" % hash_d
        )

    def test_recertify_ignores_stale_stamp_format_findings(self):
        root = support.make_temp_repo(
            self,
            {"memory/README.md": "readme\n", "src/a.py": CODE_A},
        )
        support.write_file(
            root,
            "memory/d/p.md",
            "---\n"
            "title: T\n"
            "owner: team\n"
            "status: certified\n"
            "anchors: src/a.py#f\n"
            "certified_anchors: ,\n"
            "certified_body:\n"
            "---\n" + support.VALID_BODY,
        )
        self.assertFalse(service.check(root)["ok"])
        result = service.certify_page(root, "d/p")
        self.assertEqual(result["action"], "certified")
        check = service.check(root)
        self.assertTrue(check["ok"])
        self.assertEqual(check["lint"], [])
        page = (Path(root) / "memory/d/p.md").read_text(encoding="utf-8")
        self.assertIn(
            "certified_anchors: src/a.py#f=%s\n"
            % support.anchors.hash_bytes(CODE_A.encode("utf-8")),
            page,
        )
        self.assertNotIn("certified_anchors: ,", page)
        self.assertNotIn("certified_body:\n", page)

    def test_demote_rejects_structural_errors(self):
        root = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
        cases = [
            (
                "memory/d/status.md",
                "---\ntitle: T\nowner: team\nstatus: weird\nanchors: src/a.py#f\n---\nBody.\n",
                "invalid status: weird",
            ),
            (
                "memory/d/nostatus.md",
                "---\ntitle: T\nowner: team\nanchors: src/a.py#f\n---\nBody.\n",
                "missing key: status",
            ),
            (
                "memory/d/noanchors.md",
                "---\ntitle: T\nowner: team\nstatus: draft\n---\nBody.\n",
                "missing key: anchors",
            ),
            (
                "memory/d/badanchor.md",
                "---\ntitle: T\nowner: team\nstatus: draft\nanchors: ../up.py\n---\nBody.\n",
                "invalid anchor: ../up.py (dot segment)",
            ),
        ]
        for rel_path, content, fragment in cases:
            with self.subTest(rel_path=rel_path):
                support.write_file(root, rel_path, content)
                with self.assertRaises(model.OntoError) as raised:
                    service.demote_page(root, rel_path[len("memory/"):-len(".md")])
                self.assertEqual(raised.exception.category, "violation")
                self.assertEqual(raised.exception.exit_code, 1)
                self.assertIn("validation failed:", raised.exception.message)
                self.assertIn(fragment, raised.exception.message)
                self.assertEqual(
                    (Path(root) / rel_path).read_text(encoding="utf-8"), content
                )
                os.remove(os.path.join(root, rel_path))
        support.write_file(
            root,
            "memory/d/unresolved.md",
            support.certified_page(["src/missing.py"], {}, title="Unresolved"),
        )
        result = service.demote_page(root, "d/unresolved")
        self.assertEqual(result["action"], "demoted")
        check = service.check(root)
        self.assertTrue(check["ok"])
        self.assertEqual(
            check["info"],
            [
                {
                    "page": "d/unresolved",
                    "rule": "unresolved-anchor",
                    "reasons": ["anchor-missing src/missing.py"],
                }
            ],
        )

    def test_validation_failures_exit_1_without_writing(self):
        root = support.make_temp_repo(
            self,
            {"memory/README.md": "readme\n", "src/a.py": CODE_A},
        )
        cases = [
            (
                "memory/d/stale.md",
                support.certified_page(["src/gone.py"], {}, title="Stale"),
                "anchor-missing src/gone.py",
            ),
            (
                "memory/d/symbol.md",
                support.page_from_pairs(
                    [
                        ("title", "T"),
                        ("owner", "team"),
                        ("status", "draft"),
                        ("anchors", "src/a.py#missing"),
                    ],
                    support.VALID_BODY,
                ),
                "symbol-missing src/a.py#missing",
            ),
            (
                "memory/d/invalid.md",
                support.page_from_pairs(
                    [
                        ("title", "T"),
                        ("owner", "team"),
                        ("status", "draft"),
                        ("anchors", "../up.py"),
                    ],
                    support.VALID_BODY,
                ),
                "invalid anchor: ../up.py (dot segment)",
            ),
            (
                "memory/d/empty.md",
                support.page_from_pairs(
                    [
                        ("title", "T"),
                        ("owner", "team"),
                        ("status", "draft"),
                        ("anchors", ""),
                    ],
                    support.VALID_BODY,
                ),
                "certified page requires at least one anchor",
            ),
        ]
        for rel_path, text, fragment in cases:
            with self.subTest(rel_path=rel_path):
                support.write_file(root, rel_path, text)
                before = (Path(root) / rel_path).read_bytes()
                with self.assertRaises(model.OntoError) as raised:
                    service.certify_page(root, rel_path)
                self.assertEqual(raised.exception.category, "violation")
                self.assertEqual(raised.exception.exit_code, 1)
                self.assertIn("validation failed:", raised.exception.message)
                self.assertIn(fragment, raised.exception.message)
                self.assertEqual((Path(root) / rel_path).read_bytes(), before)

    def test_needs_review_recertify_stale_and_restore(self):
        root = support.make_git_repo(
            self,
            {"memory/README.md": "readme\n", "src/a.py": CODE_A},
        )
        note = service.note(
            root, "state machine note", domain="d", anchors=("src/a.py#f",)
        )
        created = service.certify_candidate(root, note["id"], "team")
        page_id = created["page"]
        rel_path = created["path"]
        self.assertTrue(service.check(root)["ok"])
        support.write_file(root, "src/a.py", "def f():\n    return 2\n")
        payload = service.check(root)
        self.assertTrue(payload["ok"])
        self.assertEqual(
            payload["info"],
            [
                {
                    "page": page_id,
                    "rule": "needs-review",
                    "reasons": ["anchor-changed src/a.py#f"],
                }
            ],
        )
        self.assertEqual(
            service.review(root)["by_state"]["needs_review"][0]["state"],
            "needs-review",
        )
        service.certify_page(root, page_id)
        self.assertTrue(service.check(root)["ok"])
        self.assertEqual(service.check(root)["info"], [])
        page_path = Path(root) / rel_path
        edited = page_path.read_text(encoding="utf-8").replace(
            "- state machine note (",
            "- state machine note edited (",
        )
        self.assertNotEqual(
            edited, page_path.read_text(encoding="utf-8")
        )
        page_path.write_bytes(edited.encode("utf-8"))
        payload = service.check(root)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["info"][0]["rule"], "needs-review")
        self.assertEqual(payload["info"][0]["reasons"], ["body-changed"])
        service.certify_page(root, rel_path)
        self.assertTrue(service.check(root)["ok"])
        certified_bytes = page_path.read_bytes()
        os.remove(os.path.join(root, "src", "a.py"))
        payload = service.check(root)
        self.assertTrue(payload["ok"])
        self.assertEqual(
            payload["info"],
            [
                {
                    "page": page_id,
                    "rule": "stale",
                    "reasons": ["anchor-missing src/a.py"],
                }
            ],
        )
        with self.assertRaises(model.OntoError) as raised:
            service.certify_page(root, page_id)
        self.assertEqual(raised.exception.exit_code, 1)
        self.assertEqual(
            raised.exception.message,
            "validation failed: anchor-missing src/a.py",
        )
        self.assertEqual(page_path.read_bytes(), certified_bytes)
        support.write_file(root, "src/a.py", "def f():\n    return 2\n")
        self.assertTrue(service.check(root)["ok"])

    def test_demote_removes_stamps_and_freshness_is_informational(self):
        root = support.make_git_repo(
            self,
            {"memory/README.md": "readme\n", "src/a.py": CODE_A},
        )
        note = service.note(
            root, "demoted note", domain="d", anchors=("src/a.py#f",)
        )
        created = service.certify_candidate(root, note["id"], "team")
        page_id = created["page"]
        rel_path = created["path"]
        page_path = Path(root) / rel_path
        certified_body = page_path.read_text(encoding="utf-8").split("---\n", 2)[2]
        result = service.demote_page(root, rel_path)
        self.assertEqual(
            result,
            {
                "schema": "ontopunk.certify/1",
                "action": "demoted",
                "page": page_id,
                "path": rel_path,
                "status": "draft",
                "state": "draft",
                "candidate_id": None,
                "certified_commit": None,
            },
        )
        page = page_path.read_text(encoding="utf-8")
        self.assertNotIn("certified_", page)
        self.assertIn("status: draft\n", page)
        self.assertIn("anchors: src/a.py#f\n", page)
        self.assertEqual(page.split("---\n", 2)[2], certified_body)
        check = service.check(root)
        self.assertTrue(check["ok"])
        self.assertEqual(check["info"], [])
        self.assertEqual(
            service.review(root)["by_state"]["draft"][0]["id"], page_id
        )
        support.write_file(root, "src/a.py", "def f():\n    return 99\n")
        after_edit = service.check(root)
        self.assertTrue(after_edit["ok"])
        self.assertEqual(after_edit["info"], [])
        again = service.demote_page(root, page_id)
        self.assertEqual(again["action"], "demoted")
        self.assertEqual(again["status"], "draft")
        self.assertEqual(page_path.read_text(encoding="utf-8"), page)

    def test_demote_errors(self):
        root = support.make_temp_repo(
            self,
            {"memory/README.md": "readme\n", "src/a.py": CODE_A},
        )
        with self.assertRaises(model.OntoError) as raised:
            service.demote_page(root, "d/nope")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(raised.exception.message, "unknown page: d/nope")
        unknown_key = (
            "---\n"
            "title: T\n"
            "owner: team\n"
            "status: certified\n"
            "color: blue\n"
            "anchors: src/a.py#f\n"
            "---\n" + support.VALID_BODY
        )
        support.write_file(root, "memory/d/unknown.md", unknown_key)
        with self.assertRaises(model.OntoError) as raised:
            service.demote_page(root, "d/unknown")
        self.assertEqual(raised.exception.exit_code, 1)
        self.assertIn("validation failed:", raised.exception.message)
        self.assertIn("unknown key: color", raised.exception.message)
        self.assertEqual(
            (Path(root) / "memory/d/unknown.md").read_text(encoding="utf-8"),
            unknown_key,
        )
        duplicate_anchor = (
            "---\n"
            "title: T\n"
            "owner: team\n"
            "status: certified\n"
            "anchors: src/a.py#f, src/a.py#f\n"
            "---\n" + support.VALID_BODY
        )
        support.write_file(root, "memory/d/dup.md", duplicate_anchor)
        with self.assertRaises(model.OntoError) as raised:
            service.demote_page(root, "d/dup")
        self.assertEqual(raised.exception.exit_code, 1)
        self.assertIn("duplicate anchor: src/a.py#f", raised.exception.message)
        self.assertEqual(
            (Path(root) / "memory/d/dup.md").read_text(encoding="utf-8"),
            duplicate_anchor,
        )
        empty_body = support.page_from_pairs(
            [
                ("title", "T"),
                ("owner", "team"),
                ("status", "certified"),
                ("anchors", "src/a.py#f"),
            ],
            "",
        )
        support.write_file(root, "memory/d/empty.md", empty_body)
        with self.assertRaises(model.OntoError) as raised:
            service.demote_page(root, "d/empty")
        self.assertEqual(raised.exception.exit_code, 1)
        self.assertIn("draft page requires a non-empty body", raised.exception.message)


if __name__ == "__main__":
    unittest.main()
