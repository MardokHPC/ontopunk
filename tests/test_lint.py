"""Structural lint tests: every rule with exact path:line findings."""

from __future__ import annotations

import os
import unittest

import support

from ontopunk.core import checks, model, store

P = "memory/d/p.md"
D = "memory/d/_domain.md"


def lint_files(case, files):
    root = support.make_temp_repo(case, files)
    scan = store.load_memory(root)
    return [
        (issue.path, issue.line, issue.message)
        for issue in checks.lint_memory(scan)
    ]


def lint_page(case, text, extra=None):
    files = {P: text}
    if extra:
        files.update(extra)
    return lint_files(case, files)


class LintRuleTests(unittest.TestCase):
    def test_valid_draft_page(self):
        text = "---\ntitle: Draft page\nowner: team\nstatus: draft\nanchors: src/a.py\n---\nDraft body.\n"
        self.assertEqual(lint_page(self, text), [])

    def test_valid_certified_page(self):
        code = "class Calc:\n    def add(self):\n        return 1\n"
        page = support.certified_page(["src/a.py#Calc.add"], {"src/a.py": code})
        self.assertEqual(
            lint_page(self, page, {"src/a.py": code}), []
        )

    def test_valid_certified_page_with_commit(self):
        pairs = [
            ("title", "T"),
            ("owner", "team"),
            ("status", "certified"),
            ("anchors", "src/a.py"),
            ("certified_anchors", "src/a.py=000000000000"),
            ("certified_body", "000000000000"),
            ("certified_commit", "3f2a1c9"),
        ]
        text = support.page_from_pairs(pairs, support.VALID_BODY)
        self.assertEqual(lint_page(self, text), [])
        pairs[-1] = (
            "certified_commit",
            "0123456789abcdef0123456789abcdef01234567",
        )
        longest = support.page_from_pairs(pairs, support.VALID_BODY)
        self.assertEqual(lint_page(self, longest), [])

    def test_certified_page_with_empty_anchors_fails_lint(self):
        text = support.page_from_pairs(
            [
                ("title", "T"),
                ("owner", "team"),
                ("status", "certified"),
                ("anchors", ""),
                ("certified_anchors", ""),
                ("certified_body", "000000000000"),
            ],
            support.VALID_BODY,
        )
        self.assertEqual(
            lint_page(self, text),
            [(P, 1, "certified page requires at least one anchor")],
        )
        self.assertEqual(
            lint_page(self, support.draft_page(anchor_texts=[])), []
        )
        invalid_only = support.page_from_pairs(
            [
                ("title", "T"),
                ("owner", "team"),
                ("status", "certified"),
                ("anchors", "/abs.py"),
                ("certified_anchors", ""),
                ("certified_body", "000000000000"),
            ],
            support.VALID_BODY,
        )
        self.assertEqual(
            lint_page(self, invalid_only),
            [
                (P, 1, "certified page requires at least one anchor"),
                (P, 5, "invalid anchor: /abs.py (leading slash)"),
            ],
        )

    def test_valid_domain_doc(self):
        self.assertEqual(
            lint_files(
                self,
                {
                    D: "---\nsteward: billing-team\nscope: Refunds.\n---\nProse.\n"
                },
            ),
            [],
        )
        self.assertEqual(
            lint_files(self, {D: "---\nsteward: billing-team\n---\n"}), []
        )

    def test_page_path_rules(self):
        cases = [
            ("memory/top.md", "page must live at memory/<domain>/<slug>.md"),
            ("memory/d/sub/deep.md", "page must live at memory/<domain>/<slug>.md"),
            ("memory/Bad/p.md", "invalid domain name: Bad"),
            ("memory/d/Bad.md", "invalid page name: Bad"),
            ("memory/d/bad_name.md", "invalid page name: bad_name"),
            ("memory/d/-lead.md", "invalid page name: -lead"),
        ]
        for path, message in cases:
            with self.subTest(path=path):
                self.assertEqual(
                    lint_files(self, {path: "any content\n"}), [(path, 1, message)]
                )

    def test_ignored_files_produce_no_lint(self):
        files = {
            "memory/README.md": "not a page\n",
            "memory/_domain.md": "anything\n",
            "memory/d/_draft.md": "anything\n",
            "memory/Bad/_notes.md": "anything\n",
            "memory/d/sub/_domain.md": "anything\n",
            "memory/d/notes.txt": "anything\n",
            "memory/d/notes.MD": "anything\n",
            "memory/d/.hidden.md": "anything\n",
            "memory/.hidden/x.md": "anything\n",
        }
        self.assertEqual(lint_files(self, files), [])

    def test_invalid_domain_domain_doc_is_lint(self):
        self.assertEqual(
            lint_files(self, {"memory/Bad/_domain.md": "anything\n"}),
            [("memory/Bad/_domain.md", 1, "invalid domain name: Bad")],
        )

    def test_missing_opening_and_closing(self):
        no_open = "title: x\nowner: t\nstatus: draft\nanchors:\n---\nbody\n"
        self.assertEqual(
            lint_page(self, no_open), [(P, 1, "missing opening ---")]
        )
        no_close = "---\ntitle: x\n"
        self.assertEqual(
            lint_page(self, no_close), [(P, 1, "missing closing ---")]
        )

    def test_invalid_header_line_and_duplicate_key(self):
        text = (
            "---\n"
            "title: Fine\n"
            "this is not a header\n"
            "owner: team\n"
            "status: draft\n"
            "anchors: src/a.py\n"
            "title: Again\n"
            "---\n"
            "body\n"
        )
        self.assertEqual(
            lint_page(self, text),
            [
                (P, 3, "invalid header line"),
                (P, 7, "duplicate key: title"),
            ],
        )

    def test_unknown_key(self):
        text = (
            "---\n"
            "title: T\n"
            "owner: team\n"
            "status: draft\n"
            "anchors: src/a.py\n"
            "color: blue\n"
            "---\n"
            "body\n"
        )
        self.assertEqual(lint_page(self, text), [(P, 6, "unknown key: color")])

    def test_empty_scalar_value(self):
        text = (
            "---\n"
            "title:\n"
            "owner: team\n"
            "status: draft\n"
            "anchors: src/a.py\n"
            "sources:\n"
            "---\n"
            "body\n"
        )
        self.assertEqual(
            lint_page(self, text), [(P, 2, "empty value for key: title")]
        )

    def test_missing_required_keys(self):
        text = "---\nstatus: draft\n---\nbody\n"
        self.assertEqual(
            lint_page(self, text),
            [
                (P, 1, "missing key: anchors"),
                (P, 1, "missing key: owner"),
                (P, 1, "missing key: title"),
            ],
        )

    def test_invalid_status(self):
        text = (
            "---\n"
            "title: T\n"
            "owner: team\n"
            "status: Certified\n"
            "anchors: src/a.py\n"
            "---\n"
            "body\n"
        )
        self.assertEqual(
            lint_page(self, text), [(P, 4, "invalid status: Certified")]
        )

    def test_empty_list_items(self):
        text = (
            "---\n"
            "title: T\n"
            "owner: team\n"
            "status: draft\n"
            "anchors: src/a.py, , src/b.py\n"
            "sources: docs/a.md,\n"
            "---\n"
            "body\n"
        )
        self.assertEqual(
            lint_page(self, text),
            [
                (P, 5, "empty item in anchors"),
                (P, 6, "empty item in sources"),
            ],
        )

    def test_anchor_syntax_errors_and_duplicates(self):
        anchors_value = (
            "src/ok.py, /abs.py, ../up.py, bad\\win.py, drive:c.py, src/ok.py, "
            "src/x.py#1bad, src/x.py#Outer.inner, src/x.py#A.B.C, src/x.py#"
        )
        text = (
            "---\n"
            "title: T\n"
            "owner: team\n"
            "status: draft\n"
            "anchors: " + anchors_value + "\n"
            "---\n"
            "body\n"
        )
        expected = [
            (P, 5, "duplicate anchor: src/ok.py"),
            (P, 5, "invalid anchor: /abs.py (leading slash)"),
            (P, 5, "invalid anchor: ../up.py (dot segment)"),
            (P, 5, "invalid anchor: bad\\win.py (backslash)"),
            (P, 5, "invalid anchor: drive:c.py (colon in path)"),
            (P, 5, "invalid anchor: src/x.py# (empty symbol)"),
            (P, 5, "invalid anchor: src/x.py#1bad (invalid symbol)"),
            (P, 5, "invalid anchor: src/x.py#A.B.C (invalid symbol)"),
        ]
        expected.sort()
        self.assertEqual(lint_page(self, text), expected)

    def test_draft_stamps_forbidden_and_empty_body(self):
        text = (
            "---\n"
            "title: Draft\n"
            "owner: team\n"
            "status: draft\n"
            "anchors:\n"
            "certified_anchors: src/a.py=0123456789ab\n"
            "certified_body: 0123456789ab\n"
            "certified_commit: 3f2a1c9\n"
            "---\n"
        )
        expected = [
            (P, 6, "draft page must not carry certified_anchors"),
            (P, 7, "draft page must not carry certified_body"),
            (P, 8, "draft page must not carry certified_commit"),
            (P, 10, "draft page requires a non-empty body"),
        ]
        self.assertEqual(lint_page(self, text), expected)
        whitespace_body = text + "   \n"
        self.assertEqual(lint_page(self, whitespace_body), expected)

    def test_certified_missing_stamps_and_headings(self):
        text = (
            "---\n"
            "title: Cert\n"
            "owner: team\n"
            "status: certified\n"
            "anchors: src/a.py\n"
            "---\n"
            "Intro only.\n"
        )
        expected = [
            (P, 1, "certified page requires certified_anchors"),
            (P, 1, "certified page requires certified_body"),
            (P, 7, "missing heading: ## Decisions"),
            (P, 7, "missing heading: ## Facts"),
            (P, 7, "missing heading: ## Invariants and traps"),
            (P, 7, "missing heading: ## Open questions"),
        ]
        self.assertEqual(lint_page(self, text), expected)

    def test_certified_heading_order_and_duplicate(self):
        body = (
            "## Decisions\n"
            "- d\n"
            "## Facts\n"
            "- f\n"
            "## Facts\n"
            "## Invariants and traps\n"
            "## Open questions\n"
        )
        text = support.page_from_pairs(
            [
                ("title", "Cert"),
                ("owner", "team"),
                ("status", "certified"),
                ("anchors", "src/a.py"),
                ("certified_anchors", "src/a.py=000000000000"),
                ("certified_body", "000000000000"),
            ],
            body,
        )
        self.assertEqual(
            lint_page(self, text),
            [
                (P, 11, "heading out of order: ## Facts"),
                (P, 13, "duplicate heading: ## Facts"),
            ],
        )

    def test_certified_stamps_formats(self):
        base = (
            "---\n"
            "title: T\n"
            "owner: team\n"
            "status: certified\n"
            "anchors: src/a.py, src/b.py\n"
            "certified_anchors: {stamps}\n"
            "certified_body: {body}\n"
            "---\n"
            + support.VALID_BODY
        )

        def page(stamps="src/a.py=0123456789ab, src/b.py=fedcba987654", body="000000000000", anchors=None):
            text = base.format(stamps=stamps, body=body)
            if anchors is not None:
                text = text.replace("anchors: src/a.py, src/b.py", "anchors: " + anchors, 1)
            return text

        cases = [
            (
                page(stamps="src/a.py=XYZ, src/b.py=fedcba987654"),
                [(P, 6, "invalid certified_anchors entry: src/a.py=XYZ")],
            ),
            (
                page(stamps="src/a.py, src/b.py=fedcba987654"),
                [(P, 6, "invalid certified_anchors entry: src/a.py")],
            ),
            (
                page(stamps="src/a.py=0123456789ab, src/c.py=fedcba987654"),
                [(P, 6, "certified_anchors key is not an anchor: src/c.py")],
            ),
            (
                page(
                    stamps="src/a.py=0123456789ab, src/a.py=0123456789ab",
                    anchors="src/a.py",
                ),
                [(P, 6, "duplicate certified_anchors entry: src/a.py")],
            ),
            (
                page(stamps="src/b.py=fedcba987654, src/a.py=0123456789ab"),
                [(P, 6, "certified_anchors must match anchors in order")],
            ),
            (
                page(stamps="src/a.py=0123456789ab"),
                [(P, 6, "certified_anchors must match anchors in order")],
            ),
            (
                page(stamps="src/a.py=0123456789AB, src/b.py=fedcba987654"),
                [
                    (
                        P,
                        6,
                        "invalid certified_anchors entry: src/a.py=0123456789AB",
                    )
                ],
            ),
            (
                page(body="ABC"),
                [(P, 7, "invalid certified_body hash")],
            ),
            (
                page(body="0123456789abc"),
                [(P, 7, "invalid certified_body hash")],
            ),
            (
                page(stamps="src/a.py=0123456789ab, ../bad.py=fedcba987654"),
                [
                    (
                        P,
                        6,
                        "invalid certified_anchors entry: ../bad.py=fedcba987654",
                    )
                ],
            ),
        ]
        for text, expected in cases:
            with self.subTest(expected=expected):
                self.assertEqual(lint_page(self, text), expected)

    def test_certified_commit_format(self):
        template = (
            "---\n"
            "title: T\n"
            "owner: team\n"
            "status: certified\n"
            "anchors: src/a.py\n"
            "certified_anchors: src/a.py=000000000000\n"
            "certified_body: 000000000000\n"
            "certified_commit: {commit}\n"
            "---\n"
            + support.VALID_BODY
        )
        for commit in ("3f2a1c", "3F2A1C9", "3f2a1c9z", "x" * 41):
            with self.subTest(commit=commit):
                self.assertEqual(
                    lint_page(self, template.format(commit=commit)),
                    [(P, 8, "invalid certified_commit: %s" % commit)],
                )
        for commit in ("3f2a1c9", "0123456789abcdef0123456789abcdef01234567"):
            with self.subTest(commit=commit):
                self.assertEqual(lint_page(self, template.format(commit=commit)), [])

    def test_missing_status_still_validates_stamp_formats(self):
        text = (
            "---\n"
            "title: T\n"
            "owner: team\n"
            "anchors:\n"
            "certified_body: nothex\n"
            "---\n"
            "body\n"
        )
        self.assertEqual(
            lint_page(self, text),
            [
                (P, 1, "missing key: status"),
                (P, 5, "invalid certified_body hash"),
            ],
        )

    def test_domain_doc_rules(self):
        cases = [
            (
                "---\nscope: Scope.\n---\n",
                [(D, 1, "missing key: steward")],
            ),
            (
                "---\nsteward: team\nstatus: draft\n---\n",
                [(D, 3, "unknown key: status")],
            ),
            (
                "---\nsteward:\n---\n",
                [(D, 2, "empty value for key: steward")],
            ),
            (
                "---\nsteward: team\nscope:\n---\n",
                [(D, 3, "empty value for key: scope")],
            ),
            (
                "---\nsteward: team\nscope: A\nscope: B\n---\n",
                [(D, 4, "duplicate key: scope")],
            ),
            (
                "steward: team\n",
                [(D, 1, "missing opening ---")],
            ),
        ]
        for text, expected in cases:
            with self.subTest(expected=expected):
                self.assertEqual(lint_files(self, {D: text}), expected)
        self.assertEqual(
            lint_files(self, {"memory/Bad/_domain.md": "---\nsteward: team\n---\n"}),
            [("memory/Bad/_domain.md", 1, "invalid domain name: Bad")],
        )

    def test_findings_sorted_across_files(self):
        files = {
            "memory/b/x.md": "---\nstatus: draft\n---\nbody\n",
            "memory/a/y.md": "---\nstatus: draft\n---\nbody\n",
            D: "---\nscope: only\n---\n",
        }
        findings = lint_files(self, files)
        paths = [path for path, _line, _message in findings]
        self.assertEqual(paths, sorted(paths))
        self.assertEqual(
            findings[:2],
            [
                ("memory/a/y.md", 1, "missing key: anchors"),
                ("memory/a/y.md", 1, "missing key: owner"),
            ],
        )

    def test_issue_dict_and_text(self):
        issue = model.Issue("memory/a/p.md", 3, "boom")
        self.assertEqual(
            issue.as_dict(), {"path": "memory/a/p.md", "line": 3, "message": "boom"}
        )
        self.assertEqual(issue.as_text(), "memory/a/p.md:3: boom")
        self.assertEqual(issue.key(), ("memory/a/p.md", 3, "boom"))

    def test_examples_mini_is_lint_clean(self):
        scan = store.load_memory(os.path.join(str(support.ROOT), "examples", "mini"))
        self.assertEqual(
            [(i.path, i.line, i.message) for i in checks.lint_memory(scan)], []
        )


if __name__ == "__main__":
    unittest.main()
