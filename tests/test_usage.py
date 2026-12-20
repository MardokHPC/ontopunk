"""Tests for .onto/usage.json, record_brief and feedback."""

from __future__ import annotations

import json
import os
import unittest
from pathlib import Path
from unittest import mock

import support

from ontopunk.core import model, service, usage

CODE = "def f():\n    return 1\n"


class UsageFileTests(unittest.TestCase):
    def test_load_missing_and_valid(self):
        root = support.make_temp_dir(self)
        self.assertEqual(usage.load_usage(root), (usage.empty_usage(), None))
        support.write_file(
            root,
            ".onto/usage.json",
            json.dumps(
                {
                    "format": 1,
                    "counts": {
                        "a": {"included": 2, "helpful": 1, "unhelpful": 0},
                        "b": {"helpful": 3},
                    },
                    "extra": 1,
                }
            ),
        )
        loaded, warning = usage.load_usage(root)
        self.assertIsNone(warning)
        self.assertEqual(
            loaded,
            {
                "format": 1,
                "counts": {
                    "a": {"included": 2, "helpful": 1, "unhelpful": 0},
                    "b": {"included": 0, "helpful": 3, "unhelpful": 0},
                },
            },
        )

    def test_load_corrupt_cases(self):
        cases = [
            b"not json",
            b"[]",
            b'{"format": 2, "counts": {}}',
            b'{"format": true, "counts": {}}',
            b'{"format": 1, "counts": []}',
            b'{"counts": {}}',
            b'{"format": 1, "counts": {"": {"included": 0}}}',
            b'{"format": 1, "counts": {"a": []}}',
            b'{"format": 1, "counts": {"a": {"included": -1}}}',
            b'{"format": 1, "counts": {"a": {"included": true}}}',
            b'{"format": 1, "counts": {"a": {"helpful": "2"}}}',
            b"\xff\xfe\x00",
        ]
        for data in cases:
            with self.subTest(data=data[:40]):
                root = support.make_temp_dir(self)
                support.write_file(root, ".onto/usage.json", data)
                loaded, warning = usage.load_usage(root)
                self.assertEqual(loaded, usage.empty_usage())
                self.assertEqual(warning, usage.CORRUPT_WARNING)

    def test_load_unreadable_file_warns(self):
        root = support.make_temp_dir(self)
        os.makedirs(os.path.join(root, ".onto", "usage.json"))
        loaded, warning = usage.load_usage(root)
        self.assertEqual(loaded, usage.empty_usage())
        self.assertTrue(warning.startswith("cannot read .onto/usage.json: "), warning)

    def test_canonical_usage_and_bytes(self):
        raw = {
            "format": 1,
            "counts": {
                "b": {"helpful": 2},
                "a": {"included": 1, "unhelpful": 3},
            },
        }
        canonical = usage.canonical_usage(raw)
        self.assertEqual(list(canonical["counts"].keys()), ["a", "b"])
        self.assertEqual(
            canonical["counts"]["b"],
            {"included": 0, "helpful": 2, "unhelpful": 0},
        )
        self.assertEqual(list(raw["counts"].keys()), ["b", "a"])
        self.assertEqual(
            usage.canonical_bytes(raw),
            (
                json.dumps(
                    {
                        "format": 1,
                        "counts": {
                            "a": {"included": 1, "helpful": 0, "unhelpful": 3},
                            "b": {"included": 0, "helpful": 2, "unhelpful": 0},
                        },
                    },
                    ensure_ascii=True,
                )
                + "\n"
            ).encode("utf-8"),
        )

    def test_write_usage_atomic_and_sorted(self):
        root = support.make_temp_dir(self)
        usage.write_usage(
            root, {"format": 1, "counts": {"b": {"included": 1}, "a": {"helpful": 2}}}
        )
        path = Path(root) / ".onto" / "usage.json"
        self.assertEqual(
            path.read_bytes(),
            (
                json.dumps(
                    {
                        "format": 1,
                        "counts": {
                            "a": {"included": 0, "helpful": 2, "unhelpful": 0},
                            "b": {"included": 1, "helpful": 0, "unhelpful": 0},
                        },
                    },
                    ensure_ascii=True,
                )
                + "\n"
            ).encode("utf-8"),
        )
        self.assertFalse((Path(root) / ".onto" / "usage.json.tmp").exists())

    def test_increment_helpers(self):
        current = usage.empty_usage()
        updated = usage.increment_included(current, ["b", "a"])
        self.assertEqual(current["counts"], {})
        self.assertEqual(
            usage.counters_for(updated, "a"),
            {"included": 1, "helpful": 0, "unhelpful": 0},
        )
        updated2 = usage.increment_counter(updated, "a", "helpful")
        self.assertEqual(
            usage.counters_for(updated2, "a"),
            {"included": 1, "helpful": 1, "unhelpful": 0},
        )
        self.assertEqual(
            usage.counters_for(updated2, "missing"),
            {"included": 0, "helpful": 0, "unhelpful": 0},
        )


class RecordBriefTests(unittest.TestCase):
    def test_record_brief_increments_included_once_per_unique_id(self):
        root = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
        payload = service.record_brief(root, ["b", "a", "a"])
        self.assertEqual(
            payload,
            {
                "schema": "ontopunk.usage/1",
                "ids": ["a", "b"],
                "written": True,
                "warning": None,
                "counts": {
                    "a": {"included": 1, "helpful": 0, "unhelpful": 0},
                    "b": {"included": 1, "helpful": 0, "unhelpful": 0},
                },
            },
        )
        file_bytes = (Path(root) / ".onto" / "usage.json").read_bytes()
        self.assertEqual(
            file_bytes,
            (
                json.dumps(
                    {
                        "format": 1,
                        "counts": {
                            "a": {"included": 1, "helpful": 0, "unhelpful": 0},
                            "b": {"included": 1, "helpful": 0, "unhelpful": 0},
                        },
                    },
                    ensure_ascii=True,
                )
                + "\n"
            ).encode("utf-8"),
        )
        again = service.record_brief(root, ["b", "a"])
        self.assertEqual(again["counts"]["a"]["included"], 2)
        self.assertEqual(again["counts"]["b"]["included"], 2)

    def test_record_brief_preserves_feedback_counters(self):
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                ".onto/usage.json": json.dumps(
                    {
                        "format": 1,
                        "counts": {
                            "a": {"included": 1, "helpful": 2, "unhelpful": 1}
                        },
                    }
                )
                + "\n",
            },
        )
        payload = service.record_brief(root, ["a"])
        self.assertEqual(
            payload["counts"]["a"],
            {"included": 2, "helpful": 2, "unhelpful": 1},
        )

    def test_record_brief_empty_ids_and_validation(self):
        root = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
        empty = service.record_brief(root, [])
        self.assertEqual(
            empty,
            {
                "schema": "ontopunk.usage/1",
                "ids": [],
                "written": False,
                "warning": None,
                "counts": {},
            },
        )
        self.assertFalse((Path(root) / ".onto" / "usage.json").exists())
        self.assertFalse((Path(root) / ".onto").exists())
        for bad_ids, fragment in (
            ("abcdefabcdef", "ids must be a sequence of ids"),
            ([5], "invalid usage id: 5"),
            ([""], "invalid usage id: ''"),
            (None, "ids must be a sequence of ids"),
        ):
            with self.subTest(bad_ids=bad_ids):
                with self.assertRaises(model.OntoError) as raised:
                    service.record_brief(root, bad_ids)
                self.assertEqual(raised.exception.exit_code, 2)
                self.assertIn(fragment, raised.exception.message)
                self.assertFalse((Path(root) / ".onto" / "usage.json").exists())
        empty_root = support.make_temp_dir(self)
        with self.assertRaises(model.OntoError) as raised:
            service.record_brief(empty_root, ["a"])
        self.assertEqual(raised.exception.message, "memory/ not found (run onto init)")

    def test_record_brief_corrupt_usage_rewritten_with_warning(self):
        root = support.make_temp_repo(
            self,
            {"memory/README.md": "readme\n", ".onto/usage.json": "bad json\n"},
        )
        payload = service.record_brief(root, ["x"])
        self.assertTrue(payload["written"])
        self.assertEqual(payload["warning"], usage.CORRUPT_WARNING)
        self.assertEqual(payload["counts"]["x"]["included"], 1)
        loaded, warning = usage.load_usage(root)
        self.assertIsNone(warning)
        self.assertEqual(loaded["counts"]["x"]["included"], 1)

    def test_record_brief_write_failure_returns_warning(self):
        root = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
        failure = model.OntoError(
            "cannot-judge", "cannot write .onto/usage.json: disk full", 2
        )
        with mock.patch.object(
            service.usage_lib, "write_usage", side_effect=failure
        ):
            payload = service.record_brief(root, ["b", "a"])
        self.assertEqual(
            payload,
            {
                "schema": "ontopunk.usage/1",
                "ids": ["a", "b"],
                "written": False,
                "warning": "cannot write .onto/usage.json: disk full",
                "counts": {},
            },
        )
        self.assertFalse((Path(root) / ".onto" / "usage.json").exists())

    def test_record_brief_corrupt_and_write_failure_combined_warning(self):
        root = support.make_temp_repo(
            self,
            {"memory/README.md": "readme\n", ".onto/usage.json": "bad\n"},
        )
        failure = model.OntoError(
            "cannot-judge", "cannot write .onto/usage.json: disk full", 2
        )
        with mock.patch.object(
            service.usage_lib, "write_usage", side_effect=failure
        ):
            payload = service.record_brief(root, ["a"])
        self.assertFalse(payload["written"])
        self.assertEqual(
            payload["warning"],
            "corrupt .onto/usage.json: treated as empty; "
            "cannot write .onto/usage.json: disk full",
        )
        self.assertEqual(payload["counts"], {})


class FeedbackTests(unittest.TestCase):
    def setUp(self):
        self.root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/a.py": CODE,
                "memory/d/p.md": support.certified_page(
                    ["src/a.py#f"], {"src/a.py": CODE}
                ),
                "memory/d/draft.md": support.draft_page(
                    title="Draft", anchor_texts=["src/a.py"]
                ),
                ".onto/notes.jsonl": (
                    '{"id": "aaaaaaaaaaaa", "kind": "note", "text": "a note", '
                    '"domain": "d", "created_commit": null}\n'
                ),
            },
        )

    def test_feedback_page_and_candidate(self):
        first = service.feedback(self.root, "d/p", "helpful")
        self.assertEqual(
            first,
            {
                "schema": "ontopunk.feedback/1",
                "target": "d/p",
                "target_kind": "page",
                "kind": "helpful",
                "written": True,
                "warning": None,
                "counters": {"included": 0, "helpful": 1, "unhelpful": 0},
            },
        )
        second = service.feedback(self.root, "d/p", "unhelpful")
        self.assertEqual(
            second["counters"], {"included": 0, "helpful": 1, "unhelpful": 1}
        )
        candidate = service.feedback(self.root, "aaaaaaaaaaaa", "helpful")
        self.assertEqual(candidate["target_kind"], "candidate")
        self.assertEqual(
            candidate["counters"], {"included": 0, "helpful": 1, "unhelpful": 0}
        )
        loaded, warning = usage.load_usage(self.root)
        self.assertIsNone(warning)
        self.assertEqual(
            loaded["counts"]["d/p"],
            {"included": 0, "helpful": 1, "unhelpful": 1},
        )
        self.assertEqual(
            loaded["counts"]["aaaaaaaaaaaa"],
            {"included": 0, "helpful": 1, "unhelpful": 0},
        )
        service.record_brief(self.root, ["d/p"])
        after = service.feedback(self.root, "d/p", "helpful")
        self.assertEqual(
            after["counters"], {"included": 1, "helpful": 2, "unhelpful": 1}
        )

    def test_feedback_errors(self):
        for target, kind, fragment in (
            ("d/p", "maybe", "invalid feedback kind: maybe"),
            ("nope", "helpful", "unknown target: nope"),
            ("d/nope", "helpful", "unknown target: d/nope"),
            ("ffffffffffff", "unhelpful", "unknown target: ffffffffffff"),
        ):
            with self.subTest(target=target, kind=kind):
                with self.assertRaises(model.OntoError) as raised:
                    service.feedback(self.root, target, kind)
                self.assertEqual(raised.exception.category, "cannot-judge")
                self.assertEqual(raised.exception.exit_code, 2)
                self.assertEqual(raised.exception.message, fragment)
        self.assertFalse((Path(self.root) / ".onto" / "usage.json").exists())
        empty = support.make_temp_dir(self)
        with self.assertRaises(model.OntoError) as raised:
            service.feedback(empty, "d/p", "helpful")
        self.assertEqual(raised.exception.message, "memory/ not found (run onto init)")

    def test_feedback_corrupt_usage_and_write_failure(self):
        support.write_file(self.root, ".onto/usage.json", "garbage\n")
        payload = service.feedback(self.root, "d/p", "helpful")
        self.assertTrue(payload["written"])
        self.assertEqual(payload["warning"], usage.CORRUPT_WARNING)
        self.assertEqual(payload["counters"]["helpful"], 1)
        support.write_file(self.root, ".onto/usage.json", "garbage\n")
        failure = model.OntoError(
            "cannot-judge", "cannot write .onto/usage.json: disk full", 2
        )
        with mock.patch.object(
            service.usage_lib, "write_usage", side_effect=failure
        ):
            failed = service.feedback(self.root, "d/p", "unhelpful")
        self.assertFalse(failed["written"])
        self.assertEqual(
            failed["warning"],
            "corrupt .onto/usage.json: treated as empty; "
            "cannot write .onto/usage.json: disk full",
        )
        self.assertEqual(
            failed["counters"], {"included": 0, "helpful": 0, "unhelpful": 0}
        )
        self.assertEqual(
            (Path(self.root) / ".onto" / "usage.json").read_bytes(), b"garbage\n"
        )

    def test_feedback_write_failure_clean_load(self):
        failure = model.OntoError(
            "cannot-judge", "cannot write .onto/usage.json: disk full", 2
        )
        with mock.patch.object(
            service.usage_lib, "write_usage", side_effect=failure
        ):
            failed = service.feedback(self.root, "d/p", "helpful")
        self.assertEqual(
            failed,
            {
                "schema": "ontopunk.feedback/1",
                "target": "d/p",
                "target_kind": "page",
                "kind": "helpful",
                "written": False,
                "warning": "cannot write .onto/usage.json: disk full",
                "counters": {"included": 0, "helpful": 0, "unhelpful": 0},
            },
        )


if __name__ == "__main__":
    unittest.main()
