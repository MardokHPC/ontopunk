"""Unit and service tests for note ids, notes.jsonl, decisions.json and discard."""

from __future__ import annotations

import hashlib
import json
import os
import unittest
from pathlib import Path

import support

from ontopunk.core import candidates, gitscan, model, service


class TextAndIdTests(unittest.TestCase):
    def test_normalize_text(self):
        self.assertEqual(candidates.normalize_text("  a\t b\n\nc  "), "a b c")
        self.assertEqual(candidates.normalize_text(" \n\t "), "")

    def test_note_id_formula(self):
        text = "Refund retries are idempotent"
        commit = "a" * 40
        expected_commit = hashlib.sha256(
            ("note\x00" + commit + "\x00" + text).encode("utf-8")
        ).hexdigest()[:12]
        self.assertEqual(candidates.note_id(commit, text), expected_commit)
        expected_uncommitted = hashlib.sha256(
            ("note\x00-\x00" + text).encode("utf-8")
        ).hexdigest()[:12]
        self.assertEqual(candidates.note_id(None, text), expected_uncommitted)
        self.assertEqual(candidates.note_id("", text), expected_uncommitted)
        self.assertNotEqual(
            candidates.note_id("a" * 40, text), candidates.note_id("b" * 40, text)
        )
        self.assertNotEqual(
            candidates.note_id(None, "a"), candidates.note_id(None, "b")
        )
        self.assertRegex(candidates.note_id(None, text), r"^[0-9a-f]{12}$")

    def test_default_title(self):
        self.assertEqual(
            candidates.default_title("one two three four five six seven"),
            "one two three four five six",
        )
        self.assertEqual(candidates.default_title("short"), "short")
        long_word = "x" * 80
        self.assertEqual(candidates.default_title(long_word + " tail words"), "x" * 60)
        spaced = "a" * 55 + " " + "b" * 20
        self.assertEqual(
            candidates.default_title(spaced), spaced[:60].rstrip()
        )
        self.assertLessEqual(len(candidates.default_title(spaced)), 60)


class NotesFileTests(unittest.TestCase):
    def test_write_notes_sorts_and_roundtrips(self):
        root = support.make_temp_dir(self)
        records = [
            {"id": "bbbbbbbbbbbb", "kind": "note", "text": "b", "created_commit": None},
            {
                "id": "aaaaaaaaaaaa",
                "kind": "note",
                "text": "a",
                "created_commit": "c" * 40,
            },
        ]
        candidates.write_notes(root, records)
        path = Path(root) / ".onto" / "notes.jsonl"
        lines = path.read_bytes().decode("utf-8").splitlines()
        self.assertEqual(
            [json.loads(line)["id"] for line in lines],
            ["aaaaaaaaaaaa", "bbbbbbbbbbbb"],
        )
        self.assertEqual(candidates.read_notes(root), [records[1], records[0]])
        self.assertFalse((Path(root) / ".onto" / "notes.jsonl.tmp").exists())

    def test_read_notes_missing_and_empty(self):
        root = support.make_temp_dir(self)
        self.assertEqual(candidates.read_notes(root), [])
        support.write_file(root, ".onto/notes.jsonl", "\n\n")
        self.assertEqual(candidates.read_notes(root), [])

    def test_read_notes_strict_errors(self):
        cases = [
            (b'{"id": "aaaaaaaaaaaa"}\nnot json\n', "line 2 is not JSON"),
            (b'{"id": "aaaaaaaaaaaa"}\n["array"]\n', "line 2 is not a candidate record"),
            (b'{"kind": "note"}\n', "line 1 is not a candidate record"),
            (b'{"id": ""}\n', "line 1 is not a candidate record"),
            (b"\xff\xfe\x00", "not UTF-8"),
        ]
        for data, fragment in cases:
            with self.subTest(fragment=fragment):
                root = support.make_temp_repo(self, {"memory/README.md": "r\n"})
                support.write_file(root, ".onto/notes.jsonl", data)
                with self.assertRaises(model.OntoError) as raised:
                    candidates.read_notes(root)
                self.assertEqual(raised.exception.category, "cannot-judge")
                self.assertEqual(raised.exception.exit_code, 2)
                self.assertIn("invalid .onto/notes.jsonl", raised.exception.message)
                self.assertIn(fragment, raised.exception.message)


class DecisionsFileTests(unittest.TestCase):
    def test_load_decisions_missing_and_valid(self):
        root = support.make_temp_dir(self)
        self.assertEqual(
            candidates.load_decisions(root), {"promoted": {}, "dismissed": []}
        )
        support.write_file(
            root,
            ".onto/decisions.json",
            '{"promoted": {"bbbbbbbbbbbb": "d/p"}, "dismissed": ["aaaaaaaaaaaa"], "extra": 1}\n',
        )
        self.assertEqual(
            candidates.load_decisions(root),
            {"promoted": {"bbbbbbbbbbbb": "d/p"}, "dismissed": ["aaaaaaaaaaaa"]},
        )

    def test_load_decisions_invalid(self):
        cases = [
            ("not json\n", "not valid JSON"),
            ("[]\n", "not an object"),
            ('{"promoted": [], "dismissed": []}\n', "promoted must be an object"),
            ('{"promoted": {"a": 5}}\n', "promoted entries"),
            ('{"promoted": {"": "x"}}\n', "promoted entries"),
            ('{"promoted": {"a": ""}}\n', "promoted entries"),
            ('{"promoted": {}, "dismissed": "x"}\n', "dismissed must be an array"),
            ('{"promoted": {}, "dismissed": [""]}\n', "dismissed must be an array"),
            ('{"promoted": {}, "dismissed": [1]}\n', "dismissed must be an array"),
        ]
        for content, fragment in cases:
            with self.subTest(content=content):
                root = support.make_temp_dir(self)
                support.write_file(root, ".onto/decisions.json", content)
                with self.assertRaises(model.OntoError) as raised:
                    candidates.load_decisions(root)
                self.assertEqual(raised.exception.category, "cannot-judge")
                self.assertEqual(raised.exception.exit_code, 2)
                self.assertIn("invalid .onto/decisions.json", raised.exception.message)
                self.assertIn(fragment, raised.exception.message)

    def test_write_decisions_canonical_and_atomic(self):
        root = support.make_temp_dir(self)
        candidates.write_decisions(
            root,
            {
                "promoted": {"bbbbbbbbbbbb": "d/q", "aaaaaaaaaaaa": "d/p"},
                "dismissed": ["zzzzzzzzzzzz", "aaaaaaaaaaaa", "zzzzzzzzzzzz"],
            },
        )
        path = Path(root) / ".onto" / "decisions.json"
        expected = (
            json.dumps(
                {
                    "promoted": {
                        "aaaaaaaaaaaa": "d/p",
                        "bbbbbbbbbbbb": "d/q",
                    },
                    "dismissed": ["aaaaaaaaaaaa", "zzzzzzzzzzzz"],
                },
                ensure_ascii=True,
            )
            + "\n"
        ).encode("utf-8")
        self.assertEqual(path.read_bytes(), expected)
        self.assertFalse((Path(root) / ".onto" / "decisions.json.tmp").exists())


class NoteServiceTests(unittest.TestCase):
    def test_note_writes_canonical_record_and_payload(self):
        root = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
        payload = service.note(
            root,
            "  Refund   apply\n once  ",
            domain="billing",
            page="refunds",
            anchors=("src/a.py", "src/a.py"),
            sources=("src/a.py", "docs/a.md"),
        )
        expected_id = candidates.note_id(None, "Refund apply once")
        self.assertEqual(
            payload,
            {
                "schema": "ontopunk.note/1",
                "id": expected_id,
                "kind": "note",
                "text": "Refund apply once",
                "domain": "billing",
                "page": "billing/refunds",
                "anchors": ["src/a.py"],
                "sources": ["src/a.py", "docs/a.md"],
                "created_commit": None,
                "created": True,
            },
        )
        expected_record = {
            "id": expected_id,
            "kind": "note",
            "text": "Refund apply once",
            "domain": "billing",
            "page": "billing/refunds",
            "anchors": ["src/a.py"],
            "sources": ["src/a.py", "docs/a.md"],
            "created_commit": None,
        }
        self.assertEqual(
            (Path(root) / ".onto" / "notes.jsonl").read_bytes(),
            (json.dumps(expected_record, ensure_ascii=True) + "\n").encode("utf-8"),
        )
        self.assertEqual(
            service.review(root)["pending_candidates"],
            {"notes": 1, "snippets": 0, "total": 1},
        )

    def test_note_minimal_record_has_domain_and_anchors(self):
        root = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
        payload = service.note(
            root, "only text", domain="d", anchors=("src/a.py",)
        )
        self.assertEqual(payload["domain"], "d")
        self.assertEqual(payload["page"], None)
        self.assertEqual(payload["anchors"], ["src/a.py"])
        self.assertEqual(payload["sources"], [])
        line = (Path(root) / ".onto" / "notes.jsonl").read_text(encoding="utf-8")
        record = json.loads(line)
        self.assertEqual(
            list(record.keys()),
            ["id", "kind", "text", "domain", "anchors", "created_commit"],
        )
        self.assertIsNone(record["created_commit"])

    def test_note_requires_domain_and_anchor(self):
        root = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
        with self.assertRaises(model.OntoError) as raised:
            service.note(root, "no domain")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message, "domain is required (use --domain)"
        )
        with self.assertRaises(model.OntoError) as raised:
            service.note(root, "no anchor", domain="d")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message, "at least one anchor is required (use --anchor)"
        )
        self.assertFalse((Path(root) / ".onto").exists())

    def test_note_idempotent_same_text_same_commit_noop(self):
        root = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
        first = service.note(root, "Same note", domain="d", anchors=("src/a.py",))
        path = Path(root) / ".onto" / "notes.jsonl"
        before = path.read_bytes()
        again = service.note(
            root,
            "  Same\n note ",
            domain="other",
            anchors=("src/b.py",),
            sources=("docs/a.md",),
        )
        self.assertEqual(path.read_bytes(), before)
        self.assertFalse(again["created"])
        self.assertEqual(again["id"], first["id"])
        self.assertEqual(again["text"], "Same note")
        self.assertEqual(again["domain"], "d")
        self.assertEqual(again["anchors"], ["src/a.py"])
        self.assertEqual(again["sources"], [])
        review = service.review(root)
        self.assertEqual(review["pending_candidates"]["notes"], 1)

    def test_note_different_text_new_id_and_sorted_lines(self):
        root = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
        support.write_file(
            root,
            ".onto/notes.jsonl",
            '{"id": "000000000000", "kind": "note", "text": "legacy", "extra": 1}\n',
        )
        first = service.note(root, "alpha note", domain="d", anchors=("src/a.py",))
        second = service.note(root, "beta note", domain="d", anchors=("src/a.py",))
        lines = (Path(root) / ".onto" / "notes.jsonl").read_text(
            encoding="utf-8"
        ).splitlines()
        records = [json.loads(line) for line in lines]
        ids = [record["id"] for record in records]
        self.assertEqual(ids, sorted(ids))
        self.assertEqual(len(ids), 3)
        self.assertIn(first["id"], ids)
        self.assertIn(second["id"], ids)
        legacy = [record for record in records if record["id"] == "000000000000"][0]
        self.assertEqual(legacy["extra"], 1)

    def test_note_page_forms(self):
        root = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
        full = service.note(
            root,
            "with page",
            domain="billing",
            page="billing/refunds",
            anchors=("src/a.py",),
        )
        self.assertEqual(full["domain"], "billing")
        self.assertEqual(full["page"], "billing/refunds")
        other = service.note(
            root,
            "slug with domain",
            domain="ops",
            page="runbook",
            anchors=("src/a.py",),
        )
        self.assertEqual(other["domain"], "ops")
        self.assertEqual(other["page"], "ops/runbook")
        errors = [
            (
                {"domain": "ops", "page": "billing/refunds"},
                "page domain does not match domain: billing/refunds",
            ),
            (
                {"domain": "ops", "page": "Bad!/x"},
                "invalid page target: Bad!/x",
            ),
            (
                {"domain": "ops", "page": "billing/Bad_Slug"},
                "invalid page target: billing/Bad_Slug",
            ),
            (
                {"domain": "ops", "page": ""},
                "invalid page target: ",
            ),
        ]
        for overrides, fragment in errors:
            kwargs = {"text": "page error", "anchors": ("src/a.py",)}
            kwargs.update(overrides)
            with self.subTest(fragment=fragment):
                with self.assertRaises(model.OntoError) as raised:
                    service.note(root, **kwargs)
                self.assertEqual(raised.exception.exit_code, 2)
                self.assertIn(fragment, raised.exception.message)

    def test_note_validation_errors_write_nothing(self):
        cases = [
            (
                {"text": "bad\x00text"},
                "note text must not contain control characters",
            ),
            (
                {"text": "bad\x01text"},
                "note text must not contain control characters",
            ),
            (
                {"text": "bad\x7ftext"},
                "note text must not contain control characters",
            ),
            ({"text": "   "}, "note text must be 1..1000"),
            ({"text": "x" * 1001}, "note text must be 1..1000"),
            ({"text": "word " * 300}, "note text must be 1..1000"),
            ({"domain": "Billing"}, "invalid domain name: Billing"),
            ({"anchors": ()}, "at least one anchor is required (use --anchor)"),
            ({"anchors": ("../up.py",)}, "invalid anchor: ../up.py (dot segment)"),
            ({"anchors": ("src/a.py,src/b.py",)}, "invalid anchor"),
            ({"anchors": ("",)}, "invalid anchor"),
            ({"sources": ("a,b",)}, "invalid source: a,b"),
            ({"sources": ("",)}, "invalid source"),
            ({"sources": ("line\nbreak",)}, "invalid source"),
        ]
        for overrides, fragment in cases:
            with self.subTest(fragment=fragment):
                root = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
                kwargs = {"text": "ok", "domain": "d", "anchors": ("src/a.py",)}
                kwargs.update(overrides)
                with self.assertRaises(model.OntoError) as raised:
                    service.note(root, **kwargs)
                self.assertEqual(raised.exception.category, "cannot-judge")
                self.assertEqual(raised.exception.exit_code, 2)
                self.assertIn(fragment, raised.exception.message)
                self.assertFalse((Path(root) / ".onto").exists())

    def test_note_length_boundaries(self):
        root = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
        max_ok = service.note(
            root, "x" * 1000, domain="d", anchors=("src/a.py",)
        )
        self.assertEqual(len(max_ok["text"]), 1000)
        with self.assertRaises(model.OntoError) as raised:
            service.note(root, "x" * 1001, domain="d", anchors=("src/a.py",))
        self.assertEqual(raised.exception.exit_code, 2)

    def test_note_requires_memory(self):
        root = support.make_temp_dir(self)
        with self.assertRaises(model.OntoError) as raised:
            service.note(root, "hello", domain="d", anchors=("src/a.py",))
        self.assertEqual(raised.exception.category, "cannot-judge")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message, "memory/ not found (run onto init)"
        )

    def test_note_corrupt_notes_file_fails_without_write(self):
        root = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
        support.write_file(root, ".onto/notes.jsonl", "not json\n")
        with self.assertRaises(model.OntoError) as raised:
            service.note(root, "text", domain="d", anchors=("src/a.py",))
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertIn("invalid .onto/notes.jsonl: line 1", raised.exception.message)
        self.assertEqual(
            (Path(root) / ".onto" / "notes.jsonl").read_bytes(), b"not json\n"
        )

    def test_note_in_git_repo_uses_head_and_idempotence(self):
        root = support.make_git_repo(
            self,
            {"memory/README.md": "readme\n", "src/a.py": "x = 1\n"},
        )
        head = support.git_head(self, root)
        first = service.note(root, "same text", domain="d", anchors=("src/a.py",))
        self.assertTrue(first["created"])
        self.assertEqual(first["created_commit"], head)
        self.assertEqual(first["id"], candidates.note_id(head, "same text"))
        again = service.note(root, "same text", domain="d", anchors=("src/a.py",))
        self.assertFalse(again["created"])
        self.assertEqual(again["id"], first["id"])
        second_head = support.git_commit(
            self, root, "second", files={"src/b.py": "y = 2\n"}
        )
        self.assertNotEqual(second_head, head)
        newer = service.note(root, "same text", domain="d", anchors=("src/a.py",))
        self.assertTrue(newer["created"])
        self.assertEqual(newer["created_commit"], second_head)
        self.assertEqual(newer["id"], candidates.note_id(second_head, "same text"))
        self.assertNotEqual(newer["id"], first["id"])
        lines = (Path(root) / ".onto" / "notes.jsonl").read_text(
            encoding="utf-8"
        ).splitlines()
        ids = [json.loads(line)["id"] for line in lines]
        self.assertEqual(len(ids), 2)
        self.assertEqual(ids, sorted(ids))

    def test_note_in_git_repo_without_commits_is_uncommitted(self):
        root = support.make_git_repo(
            self,
            {"memory/README.md": "readme\n"},
            commit=False,
        )
        payload = service.note(
            root, "uncommitted note", domain="d", anchors=("src/a.py",)
        )
        self.assertIsNone(payload["created_commit"])
        self.assertEqual(payload["id"], candidates.note_id(None, "uncommitted note"))


class DiscardServiceTests(unittest.TestCase):
    def test_discard_note_and_idempotence(self):
        root = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
        first = service.note(root, "first note", domain="d", anchors=("src/a.py",))
        second = service.note(root, "second note", domain="d", anchors=("src/a.py",))
        result = service.discard(root, first["id"])
        self.assertEqual(
            result,
            {
                "schema": "ontopunk.discard/1",
                "id": first["id"],
                "kind": "note",
                "newly_dismissed": True,
            },
        )
        decisions_path = Path(root) / ".onto" / "decisions.json"
        expected = (
            json.dumps({"promoted": {}, "dismissed": [first["id"]]}, ensure_ascii=True)
            + "\n"
        ).encode("utf-8")
        self.assertEqual(decisions_path.read_bytes(), expected)
        before = decisions_path.read_bytes()
        again = service.discard(root, first["id"])
        self.assertFalse(again["newly_dismissed"])
        self.assertEqual(decisions_path.read_bytes(), before)
        review = service.review(root)
        self.assertEqual(
            review["pending_candidates"], {"notes": 1, "snippets": 0, "total": 1}
        )
        second_result = service.discard(root, second["id"])
        self.assertTrue(second_result["newly_dismissed"])
        review = service.review(root)
        self.assertEqual(
            review["pending_candidates"], {"notes": 0, "snippets": 0, "total": 0}
        )
        self.assertEqual(
            json.loads(decisions_path.read_text(encoding="utf-8"))["dismissed"],
            sorted([first["id"], second["id"]]),
        )

    def test_load_candidates_tolerant_on_corrupt_lines_and_notes_win(self):
        root = support.make_temp_repo(
            self,
            {
                ".onto/notes.jsonl": (
                    "not json\n"
                    '{"id": "aaaaaaaaaaaa", "kind": "note", "text": "note text"}\n'
                    '{"id": "bbbbbbbbbbbb", "text": "kind defaults to file"}\n'
                    '{"id": ""}\n'
                    '["array"]\n'
                ),
                ".onto/learned/snippets.jsonl": (
                    '{"id": "aaaaaaaaaaaa", "kind": "snippet", "text": "duplicate"}'
                    "\n"
                    '{"id": "dddddddddddd", "kind": "snippet", "text": "snippet text", '
                    '"source_ref": "docs/a.md:1"}\n'
                    "broken line\n"
                ),
            },
        )
        found = candidates.load_candidates(root)
        self.assertEqual(
            set(found), {"aaaaaaaaaaaa", "bbbbbbbbbbbb", "dddddddddddd"}
        )
        self.assertEqual(found["aaaaaaaaaaaa"][0], "note")
        self.assertEqual(found["aaaaaaaaaaaa"][1]["text"], "note text")
        self.assertEqual(found["bbbbbbbbbbbb"][0], "note")
        self.assertEqual(found["dddddddddddd"][0], "snippet")
        self.assertEqual(found["dddddddddddd"][1]["source_ref"], "docs/a.md:1")

    def test_discard_promoted_record_removed_still_reports_promoted(self):
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                ".onto/decisions.json": json.dumps(
                    {"promoted": {"aaaaaaaaaaaa": "d/p"}, "dismissed": []},
                    ensure_ascii=True,
                )
                + "\n",
            },
        )
        with self.assertRaises(model.OntoError) as raised:
            service.discard(root, "aaaaaaaaaaaa")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message,
            "candidate already promoted: aaaaaaaaaaaa -> d/p",
        )
        with self.assertRaises(model.OntoError) as raised:
            service.discard(root, "cccccccccccc")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message, "unknown candidate: cccccccccccc"
        )

    def test_discard_snippet_candidate(self):
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                ".onto/learned/snippets.jsonl": (
                    '{"id": "dddddddddddd", "kind": "snippet", '
                    '"source_ref": "docs/a.md:12", "text": "snippet text"}\n'
                ),
            },
        )
        result = service.discard(root, "dddddddddddd")
        self.assertEqual(result["kind"], "snippet")
        self.assertTrue(result["newly_dismissed"])
        self.assertEqual(service.review(root)["pending_candidates"]["snippets"], 0)

    def test_discard_unknown_and_promoted(self):
        root = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
        with self.assertRaises(model.OntoError) as raised:
            service.discard(root, "ffffffffffff")
        self.assertEqual(raised.exception.category, "cannot-judge")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message, "unknown candidate: ffffffffffff"
        )
        note = service.note(
            root, "promoted note", domain="d", anchors=("src/a.py",)
        )
        support.write_file(
            root,
            ".onto/decisions.json",
            json.dumps({"promoted": {note["id"]: "d/page"}, "dismissed": []}) + "\n",
        )
        with self.assertRaises(model.OntoError) as raised:
            service.discard(root, note["id"])
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message,
            "candidate already promoted: %s -> d/page" % note["id"],
        )
        self.assertEqual(
            json.loads(
                (Path(root) / ".onto" / "decisions.json").read_text(encoding="utf-8")
            ),
            {"promoted": {note["id"]: "d/page"}, "dismissed": []},
        )

    def test_discard_rejects_dismissed_candidate_certification(self):
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/a.py": "def f():\n    return 1\n",
            },
        )
        note = service.note(
            root, "dismissed note", domain="d", anchors=("src/a.py#f",)
        )
        service.discard(root, note["id"])
        with self.assertRaises(model.OntoError) as raised:
            service.certify_candidate(root, note["id"], "team")
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(
            raised.exception.message, "candidate is dismissed: %s" % note["id"]
        )
        self.assertFalse((Path(root) / "memory" / "d").exists())

    def test_discard_corrupt_decisions_and_missing_memory(self):
        root = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
        note = service.note(root, "some note", domain="d", anchors=("src/a.py",))
        support.write_file(root, ".onto/decisions.json", "{broken\n")
        with self.assertRaises(model.OntoError) as raised:
            service.discard(root, note["id"])
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertIn("invalid .onto/decisions.json", raised.exception.message)
        self.assertEqual(
            (Path(root) / ".onto" / "decisions.json").read_bytes(), b"{broken\n"
        )
        empty = support.make_temp_dir(self)
        with self.assertRaises(model.OntoError) as raised:
            service.discard(empty, note["id"])
        self.assertEqual(raised.exception.message, "memory/ not found (run onto init)")


class GitscanTests(unittest.TestCase):
    def test_head_commit_requires_repo_root(self):
        root = support.make_git_repo(self, {"sub/file.txt": "x\n"})
        head = support.git_head(self, root)
        self.assertEqual(gitscan.head_commit(root), head)
        self.assertEqual(gitscan.short_commit(root), head[:7])
        self.assertIsNone(gitscan.head_commit(os.path.join(root, "sub")))
        self.assertIsNone(gitscan.short_commit(os.path.join(root, "sub")))
        self.assertIsNone(gitscan.head_commit(os.path.join(root, "missing")))
        self.assertIsNone(gitscan.head_commit(support.make_temp_dir(self)))

    def test_note_in_repo_subdirectory_is_uncommitted(self):
        root = support.make_git_repo(
            self,
            {
                "sub/memory/README.md": "readme\n",
                "sub/src/a.py": "def f():\n    return 1\n",
            },
        )
        sub = os.path.join(root, "sub")
        payload = service.note(
            sub, "subdir note", domain="d", anchors=("src/a.py#f",)
        )
        self.assertIsNone(payload["created_commit"])
        self.assertEqual(
            payload["id"], candidates.note_id(None, "subdir note")
        )


if __name__ == "__main__":
    unittest.main()
