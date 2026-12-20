"""Unit tests for the strict document reader (core.format)."""

from __future__ import annotations

import unittest

import support

from ontopunk.core import format as fmt


def issue_tuples(issues):
    return [(issue.path, issue.line, issue.message) for issue in issues]


class SplitHeaderTests(unittest.TestCase):
    def test_basic_header_and_body(self):
        text = (
            "---\n"
            "title: Hello world\n"
            "owner: team-a\n"
            "status: draft\n"
            "anchors: src/a.py, src/b.py#Foo.bar\n"
            "sources: docs/a.md, commit:3f2a1c9\n"
            "---\n"
            "Body line\n"
        )
        header = fmt.split_header("memory/d/p.md", text.encode("utf-8"))
        self.assertTrue(header["ok"])
        self.assertEqual(
            header["entries"],
            [
                ("title", "Hello world", 2),
                ("owner", "team-a", 3),
                ("status", "draft", 4),
                ("anchors", "src/a.py, src/b.py#Foo.bar", 5),
                ("sources", "docs/a.md, commit:3f2a1c9", 6),
            ],
        )
        self.assertEqual(header["key_lines"]["title"], 2)
        self.assertEqual(header["key_lines"]["sources"], 6)
        self.assertEqual(header["body"], "Body line\n")
        self.assertEqual(header["body_bytes"], b"Body line\n")
        self.assertEqual(header["body_line"], 8)
        self.assertEqual(header["issues"], [])

    def test_missing_opening(self):
        header = fmt.split_header("memory/d/p.md", b"title: x\n---\nbody\n")
        self.assertFalse(header["ok"])
        self.assertEqual(
            issue_tuples(header["issues"]),
            [("memory/d/p.md", 1, "missing opening ---")],
        )

    def test_missing_closing(self):
        header = fmt.split_header("memory/d/p.md", b"---\ntitle: x\nbody\n")
        self.assertFalse(header["ok"])
        self.assertEqual(
            issue_tuples(header["issues"]),
            [("memory/d/p.md", 1, "missing closing ---")],
        )

    def test_opening_only(self):
        header = fmt.split_header("memory/d/p.md", b"---\n")
        self.assertFalse(header["ok"])
        self.assertEqual(
            issue_tuples(header["issues"]),
            [("memory/d/p.md", 1, "missing closing ---")],
        )

    def test_invalid_header_lines_and_duplicates(self):
        text = (
            "---\n"
            "title: Good\n"
            "not a header\n"
            "Title: Caps\n"
            "title: Second\n"
            "owner: team\n"
            "status: draft\n"
            "anchors: src/a.py\n"
            "---\n"
            "body\n"
        )
        header = fmt.split_header("memory/d/p.md", text.encode("utf-8"))
        self.assertTrue(header["ok"])
        self.assertEqual(
            issue_tuples(header["issues"]),
            [
                ("memory/d/p.md", 3, "invalid header line"),
                ("memory/d/p.md", 4, "invalid header line"),
                ("memory/d/p.md", 5, "duplicate key: title"),
            ],
        )
        self.assertEqual(
            [(key, value) for key, value, _line in header["entries"]],
            [
                ("title", "Good"),
                ("owner", "team"),
                ("status", "draft"),
                ("anchors", "src/a.py"),
            ],
        )
        self.assertEqual(header["key_lines"]["title"], 2)

    def test_colon_without_space_is_invalid(self):
        header = fmt.split_header("memory/d/p.md", b"---\ntitle:NoSpace\n---\nbody\n")
        self.assertEqual(
            issue_tuples(header["issues"]),
            [("memory/d/p.md", 2, "invalid header line")],
        )

    def test_body_bytes_after_closing_line(self):
        cases = [
            (b"---\nstatus: draft\n---", b""),
            (b"---\nstatus: draft\n---\n", b""),
            (b"---\nstatus: draft\n---\n\n", b"\n"),
            (b"---\nstatus: draft\n---\nBody\n", b"Body\n"),
        ]
        for data, expected in cases:
            with self.subTest(data=data):
                header = fmt.split_header("memory/d/p.md", data)
                self.assertTrue(header["ok"])
                self.assertEqual(header["body_bytes"], expected)
        header = fmt.split_header("memory/d/p.md", b"---\nstatus: draft\n---\nBody\n")
        self.assertEqual(header["body_line"], 4)

    def test_crlf_normalized(self):
        lf = b"---\ntitle: T\nowner: o\nstatus: draft\nanchors: src/a.py\n---\nBody\nline two\n"
        crlf = lf.replace(b"\n", b"\r\n")
        left = fmt.split_header("memory/d/p.md", lf)
        right = fmt.split_header("memory/d/p.md", crlf)
        self.assertEqual(left["entries"], right["entries"])
        self.assertEqual(left["key_lines"], right["key_lines"])
        self.assertEqual(left["body_bytes"], right["body_bytes"])
        self.assertEqual(left["body"], right["body"])
        self.assertEqual(left["body_line"], right["body_line"])
        self.assertEqual(left["issues"], [])


class SplitListTests(unittest.TestCase):
    def test_split_list(self):
        self.assertEqual(fmt.split_list(""), ([], False))
        self.assertEqual(fmt.split_list("a, b"), (["a", "b"], False))
        self.assertEqual(fmt.split_list(" a ,b#C.m "), (["a", "b#C.m"], False))
        self.assertEqual(fmt.split_list("a, , b"), (["a", "b"], True))
        self.assertEqual(fmt.split_list("a,"), (["a"], True))
        self.assertEqual(fmt.split_list(","), ([], True))


class ParsePageTests(unittest.TestCase):
    def test_draft_fields(self):
        text = (
            "---\n"
            "title:  Spaced title  \n"
            "owner: team-a\n"
            "status: draft\n"
            "anchors: src/a.py, src/b.py#Foo.bar\n"
            "sources: docs/a.md, commit:3f2a1c9\n"
            "---\n"
            "Draft body.\n"
        )
        page = fmt.parse_page("memory/d/p.md", "d", "p", text.encode("utf-8"))
        self.assertTrue(page.has_header)
        self.assertEqual(page.id, "d/p")
        self.assertEqual(page.path, "memory/d/p.md")
        self.assertEqual(page.title, "Spaced title")
        self.assertEqual(page.owner, "team-a")
        self.assertEqual(page.status, "draft")
        self.assertEqual([a.text for a in page.anchors], ["src/a.py", "src/b.py#Foo.bar"])
        self.assertEqual([a.path for a in page.anchors], ["src/a.py", "src/b.py"])
        self.assertEqual([a.symbol for a in page.anchors], [None, "Foo.bar"])
        self.assertEqual(page.sources, ["docs/a.md", "commit:3f2a1c9"])
        self.assertEqual(page.body, "Draft body.\n")
        self.assertEqual(page.body_bytes, b"Draft body.\n")
        self.assertEqual(page.body_line, 8)
        self.assertEqual(page.format_issues, [])
        self.assertEqual(page.certified_anchors_map, {})
        self.assertIsNone(page.certified_body)
        self.assertIsNone(page.certified_commit)

    def test_empty_scalar_and_empty_list_items(self):
        text = (
            "---\n"
            "title:\n"
            "owner: team\n"
            "status: draft\n"
            "anchors: src/a.py, , src/b.py\n"
            "sources: docs/a.md,\n"
            "---\n"
            "body\n"
        )
        page = fmt.parse_page("memory/d/p.md", "d", "p", text.encode("utf-8"))
        self.assertEqual(
            issue_tuples(page.format_issues),
            [
                ("memory/d/p.md", 2, "empty value for key: title"),
                ("memory/d/p.md", 5, "empty item in anchors"),
                ("memory/d/p.md", 6, "empty item in sources"),
            ],
        )
        self.assertIsNone(page.title)
        self.assertEqual(page.anchor_items, ["src/a.py", "src/b.py"])
        self.assertEqual(page.sources, ["docs/a.md"])

    def test_empty_list_keys_are_empty_lists(self):
        text = "---\ntitle: T\nowner: o\nstatus: draft\nanchors:\nsources:\n---\nbody\n"
        page = fmt.parse_page("memory/d/p.md", "d", "p", text.encode("utf-8"))
        self.assertEqual(page.format_issues, [])
        self.assertEqual(page.anchors, [])
        self.assertEqual(page.anchor_items, [])
        self.assertEqual(page.sources, [])

    def test_certified_fields_and_stamp_map(self):
        text = (
            "---\n"
            "title: T\n"
            "owner: o\n"
            "status: certified\n"
            "anchors: src/a.py#Foo.bar, src/b.py\n"
            "certified_anchors: src/a.py#Foo.bar=0123456789ab, src/b.py=fedcba987654\n"
            "certified_body: aaaaaaaaaaaa\n"
            "certified_commit: 3f2a1c9\n"
            "---\n"
            "## Facts\n"
        )
        page = fmt.parse_page("memory/d/p.md", "d", "p", text.encode("utf-8"))
        self.assertEqual(page.format_issues, [])
        self.assertEqual(page.status, "certified")
        self.assertEqual(
            page.certified_anchors_items,
            ["src/a.py#Foo.bar=0123456789ab", "src/b.py=fedcba987654"],
        )
        self.assertEqual(
            page.certified_anchors_map,
            {"src/a.py#Foo.bar": "0123456789ab", "src/b.py": "fedcba987654"},
        )
        self.assertEqual(page.certified_body, "aaaaaaaaaaaa")
        self.assertEqual(page.certified_commit, "3f2a1c9")

    def test_invalid_anchor_items_not_in_anchors(self):
        text = (
            "---\n"
            "title: T\n"
            "owner: o\n"
            "status: draft\n"
            "anchors: /abs.py, src/ok.py#A.b, ../up.py\n"
            "---\n"
            "body\n"
        )
        page = fmt.parse_page("memory/d/p.md", "d", "p", text.encode("utf-8"))
        self.assertEqual([a.text for a in page.anchors], ["src/ok.py#A.b"])
        self.assertEqual(
            page.anchor_items, ["/abs.py", "src/ok.py#A.b", "../up.py"]
        )

    def test_missing_header_returns_empty_page(self):
        page = fmt.parse_page("memory/d/p.md", "d", "p", b"title: x\n")
        self.assertFalse(page.has_header)
        self.assertIsNone(page.title)
        self.assertIsNone(page.status)
        self.assertEqual(page.id, "d/p")
        self.assertEqual(
            issue_tuples(page.format_issues),
            [("memory/d/p.md", 1, "missing opening ---")],
        )

    def test_parse_domain_doc(self):
        text = "---\nsteward: billing-team\nscope: Refunds and ledger.\n---\nSteward prose.\n"
        doc = fmt.parse_domain_doc("memory/billing/_domain.md", "billing", text.encode("utf-8"))
        self.assertTrue(doc.has_header)
        self.assertEqual(doc.steward, "billing-team")
        self.assertEqual(doc.scope, "Refunds and ledger.")
        self.assertEqual(doc.body, "Steward prose.\n")
        self.assertEqual(doc.body_line, 5)
        self.assertEqual(doc.format_issues, [])
        self.assertEqual(
            [(key, value) for key, value, _line in doc.entries],
            [("steward", "billing-team"), ("scope", "Refunds and ledger.")],
        )

    def test_parse_domain_doc_unknown_key_kept_for_lint(self):
        text = "---\nsteward: team\nstatus: draft\n---\n"
        doc = fmt.parse_domain_doc("memory/billing/_domain.md", "billing", text.encode("utf-8"))
        self.assertEqual(doc.format_issues, [])
        self.assertEqual(
            [(key, value, line) for key, value, line in doc.entries],
            [("steward", "team", 2), ("status", "draft", 3)],
        )

    def test_parse_domain_doc_empty_steward(self):
        doc = fmt.parse_domain_doc(
            "memory/billing/_domain.md", "billing", b"---\nsteward:\n---\n"
        )
        self.assertIsNone(doc.steward)
        self.assertEqual(
            issue_tuples(doc.format_issues),
            [("memory/billing/_domain.md", 2, "empty value for key: steward")],
        )


if __name__ == "__main__":
    unittest.main()
