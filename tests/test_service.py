"""Service layer tests: init, domain, review, check and local candidate counts."""

from __future__ import annotations

import os
import unittest
from pathlib import Path

import support

from ontopunk import core
from ontopunk.core import model, service, store


class CoreExportsTests(unittest.TestCase):
    def test_public_exports(self):
        for name in (
            "init",
            "learn",
            "review",
            "domain_list",
            "domain_detail",
            "check",
            "inbox",
            "note",
            "certify_candidate",
            "certify_page",
            "revise",
            "demote_page",
            "discard",
            "brief",
            "record_brief",
            "search",
            "feedback",
            "page_detail",
            "list_candidates",
            "list_repos",
            "register_repo",
            "remove_repo",
            "graph",
        ):
            self.assertIs(getattr(core, name), getattr(service, name))
        self.assertIs(core.OntoError, model.OntoError)
        self.assertEqual(
            sorted(core.__all__),
            [
                "OntoError",
                "brief",
                "certify_candidate",
                "certify_page",
                "check",
                "demote_page",
                "discard",
                "domain_detail",
                "domain_list",
                "feedback",
                "graph",
                "inbox",
                "init",
                "learn",
                "list_candidates",
                "list_repos",
                "note",
                "page_detail",
                "record_brief",
                "register_repo",
                "remove_repo",
                "review",
                "revise",
                "search",
            ],
        )


class InitTests(unittest.TestCase):
    def test_init_creates_workspace_and_is_idempotent(self):
        root = support.make_temp_dir(self)
        result = service.init(root)
        self.assertEqual(
            result,
            {
                "schema": "ontopunk.init/1",
                "created": ["memory/", "memory/README.md", ".onto/"],
                "existing": [],
                "gitignore": "created",
                "domain": None,
            },
        )
        readme = (Path(root) / "memory" / "README.md").read_bytes()
        self.assertEqual(readme, store.MEMORY_README.encode("utf-8"))
        self.assertNotIn(b"\r", readme)
        self.assertIn(b"memory/<domain>/<slug>.md", readme)
        self.assertTrue((Path(root) / "memory").is_dir())
        self.assertTrue((Path(root) / ".onto").is_dir())
        self.assertEqual((Path(root) / ".gitignore").read_bytes(), b".onto/\n")
        self.assertFalse((Path(root) / ".git").exists())
        second = service.init(root)
        self.assertEqual(
            second,
            {
                "schema": "ontopunk.init/1",
                "created": [],
                "existing": ["memory/", "memory/README.md", ".onto/"],
                "gitignore": "unchanged",
                "domain": None,
            },
        )
        self.assertEqual((Path(root) / ".gitignore").read_bytes(), b".onto/\n")

    def test_init_with_domain(self):
        root = support.make_temp_dir(self)
        result = service.init(root, domain="billing")
        self.assertEqual(
            result["created"],
            ["memory/", "memory/README.md", ".onto/", "memory/billing/"],
        )
        self.assertEqual(result["domain"], "billing")
        self.assertTrue((Path(root) / "memory" / "billing").is_dir())
        again = service.init(root, domain="billing")
        self.assertEqual(again["created"], [])
        self.assertEqual(
            again["existing"],
            ["memory/", "memory/README.md", ".onto/", "memory/billing/"],
        )
        self.assertEqual(again["gitignore"], "unchanged")
        other = service.init(root, domain="ops")
        self.assertEqual(other["created"], ["memory/ops/"])
        self.assertEqual(
            other["existing"], ["memory/", "memory/README.md", ".onto/"]
        )
        self.assertEqual(other["domain"], "ops")

    def test_init_keeps_existing_readme(self):
        root = support.make_temp_dir(self)
        service.init(root)
        support.write_file(root, "memory/README.md", "custom notes\n")
        result = service.init(root)
        self.assertEqual(result["created"], [])
        self.assertEqual(
            (Path(root) / "memory" / "README.md").read_bytes(), b"custom notes\n"
        )

    def test_gitignore_updated_when_missing_entry(self):
        root = support.make_temp_dir(self)
        support.write_file(root, ".gitignore", "build/")
        result = service.init(root)
        self.assertEqual(result["gitignore"], "updated")
        self.assertEqual(
            (Path(root) / ".gitignore").read_bytes(), b"build/\n.onto/\n"
        )
        again = service.init(root)
        self.assertEqual(again["gitignore"], "unchanged")

    def test_gitignore_equivalent_entries_unchanged(self):
        for content in (b".onto/\n", b".onto\n", b"/.onto/\n", b"/.onto\n"):
            with self.subTest(content=content):
                root = support.make_temp_dir(self)
                support.write_file(root, ".gitignore", content)
                result = service.init(root)
                self.assertEqual(result["gitignore"], "unchanged")
                self.assertEqual((Path(root) / ".gitignore").read_bytes(), content)

    def test_gitignore_comment_does_not_count(self):
        root = support.make_temp_dir(self)
        support.write_file(root, ".gitignore", "# .onto/\n")
        result = service.init(root)
        self.assertEqual(result["gitignore"], "updated")
        self.assertEqual(
            (Path(root) / ".gitignore").read_bytes(), b"# .onto/\n.onto/\n"
        )

    def test_gitignore_utf8_bom_entry_recognized(self):
        root = support.make_temp_dir(self)
        content = b"\xef\xbb\xbf.onto/\n"
        support.write_file(root, ".gitignore", content)
        result = service.init(root)
        self.assertEqual(result["gitignore"], "unchanged")
        self.assertEqual((Path(root) / ".gitignore").read_bytes(), content)

    def test_gitignore_utf8_bom_without_entry_updated_once(self):
        root = support.make_temp_dir(self)
        support.write_file(root, ".gitignore", b"\xef\xbb\xbfbuild/\n")
        result = service.init(root)
        self.assertEqual(result["gitignore"], "updated")
        self.assertEqual(
            (Path(root) / ".gitignore").read_bytes(),
            b"\xef\xbb\xbfbuild/\n.onto/\n",
        )
        again = service.init(root)
        self.assertEqual(again["gitignore"], "unchanged")

    def test_init_does_not_touch_git_info_exclude(self):
        root = support.make_temp_dir(self)
        support.write_file(root, ".git/info/exclude", "Q*\n.onto/\n")
        service.init(root)
        self.assertEqual(
            (Path(root) / ".git" / "info" / "exclude").read_bytes(),
            b"Q*\n.onto/\n",
        )
        self.assertTrue((Path(root) / ".onto").is_dir())

    def test_init_invalid_domain_writes_nothing(self):
        for domain in ("Bad_Name", "", "a/b", "UPPER", "-lead", "a b"):
            with self.subTest(domain=domain):
                root = support.make_temp_dir(self)
                with self.assertRaises(model.OntoError) as raised:
                    service.init(root, domain=domain)
                self.assertEqual(raised.exception.category, "cannot-judge")
                self.assertEqual(raised.exception.exit_code, 2)
                self.assertIn("invalid domain name", raised.exception.message)
                self.assertEqual(os.listdir(root), [])

    def test_init_missing_root(self):
        parent = support.make_temp_dir(self)
        missing = os.path.join(parent, "missing")
        with self.assertRaises(model.OntoError) as raised:
            service.init(missing)
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(raised.exception.category, "cannot-judge")

    def test_init_failure_on_file_in_the_way(self):
        root = support.make_temp_dir(self)
        support.write_file(root, "memory", "not a directory\n")
        with self.assertRaises(model.OntoError) as raised:
            service.init(root)
        self.assertEqual(raised.exception.exit_code, 2)


class PendingCandidateTests(unittest.TestCase):
    def test_absent_files_count_zero(self):
        root = support.make_temp_dir(self)
        self.assertEqual(
            store.pending_candidates(root),
            {"notes": 0, "snippets": 0, "total": 0},
        )

    def test_counts_skip_decisions_and_corrupt_lines(self):
        root = support.make_temp_repo(
            self,
            {
                ".onto/notes.jsonl": (
                    '{"id": "aaaaaaaaaaaa", "kind": "note", "text": "one"}\n'
                    '{"id": "bbbbbbbbbbbb", "kind": "note", "text": "two"}\n'
                    "not json\n"
                    "\n"
                    '{"kind": "note"}\n'
                    '{"id": "", "text": "empty"}\n'
                    '{"id": 5, "text": "number id"}\n'
                    '{"id": "cccccccccccc", "kind": "note", "text": "three"}\n'
                ),
                ".onto/learned/snippets.jsonl": (
                    '{"id": "dddddddddddd", "kind": "snippet", "text": "s"}\n'
                    '{"id": "bbbbbbbbbbbb", "kind": "snippet", "text": "s2"}\n'
                    '["not", "an", "object"]\n'
                ),
                ".onto/decisions.json": (
                    '{"promoted": {"bbbbbbbbbbbb": "billing/x"}, '
                    '"dismissed": ["cccccccccccc"]}\n'
                ),
            },
        )
        self.assertEqual(
            store.pending_candidates(root),
            {"notes": 1, "snippets": 1, "total": 2},
        )

    def test_corrupt_decisions_treated_as_empty(self):
        root = support.make_temp_repo(
            self,
            {
                ".onto/notes.jsonl": (
                    '{"id": "aaaaaaaaaaaa"}\n'
                    '{"id": "bbbbbbbbbbbb"}\n'
                    '{"id": "cccccccccccc"}\n'
                ),
                ".onto/learned/snippets.jsonl": (
                    '{"id": "dddddddddddd"}\n{"id": "eeeeeeeeeeee"}\n'
                ),
                ".onto/decisions.json": "not json\n",
            },
        )
        self.assertEqual(
            store.pending_candidates(root),
            {"notes": 3, "snippets": 2, "total": 5},
        )
        support.write_file(
            root, ".onto/decisions.json", '{"promoted": [], "dismissed": "x"}\n'
        )
        self.assertEqual(
            store.pending_candidates(root),
            {"notes": 3, "snippets": 2, "total": 5},
        )


class RichFixtureTests(unittest.TestCase):
    def setUp(self):
        self.root = support.make_rich_repo(self)

    def test_review_payload(self):
        payload = service.review(self.root)
        self.assertEqual(payload["schema"], "ontopunk.review/1")
        self.assertEqual(
            payload["counts"],
            {"pages": 4, "fresh": 1, "needs_review": 1, "stale": 1, "draft": 1},
        )
        self.assertEqual(
            payload["domains"],
            [
                {
                    "name": "billing",
                    "steward": "billing-team",
                    "scope": "Billing rules.",
                    "counts": {
                        "pages": 4,
                        "fresh": 1,
                        "needs_review": 1,
                        "stale": 1,
                        "draft": 1,
                    },
                },
                {
                    "name": "empty",
                    "steward": None,
                    "scope": None,
                    "counts": {
                        "pages": 0,
                        "fresh": 0,
                        "needs_review": 0,
                        "stale": 0,
                        "draft": 0,
                    },
                },
            ],
        )
        self.assertEqual(
            payload["by_state"]["fresh"],
            [
                {
                    "id": "billing/fresh",
                    "domain": "billing",
                    "slug": "fresh",
                    "path": "memory/billing/fresh.md",
                    "title": "Fresh page",
                    "owner": "team",
                    "status": "certified",
                    "state": "fresh",
                    "reasons": [],
                }
            ],
        )
        self.assertEqual(
            [p["id"] for p in payload["by_state"]["needs_review"]],
            ["billing/changed"],
        )
        self.assertEqual(
            payload["by_state"]["needs_review"][0]["reasons"],
            ["anchor-changed src/changed.py#changed"],
        )
        self.assertEqual(
            payload["by_state"]["needs_review"][0]["state"], "needs-review"
        )
        self.assertEqual(
            [p["id"] for p in payload["by_state"]["stale"]], ["billing/stale"]
        )
        self.assertEqual(
            payload["by_state"]["stale"][0]["reasons"],
            ["anchor-missing src/gone.py"],
        )
        self.assertEqual(
            [p["id"] for p in payload["by_state"]["draft"]], ["billing/draft"]
        )
        self.assertEqual(payload["by_state"]["draft"][0]["reasons"], [])
        self.assertEqual(
            payload["pending_candidates"],
            {"notes": 1, "snippets": 1, "total": 2},
        )
        self.assertEqual(
            payload["lint"],
            [
                {
                    "path": "memory/billing/Bad.md",
                    "line": 1,
                    "message": "invalid page name: Bad",
                }
            ],
        )

    def test_domain_list_payload(self):
        payload = service.domain_list(self.root)
        self.assertEqual(payload["schema"], "ontopunk.domains/1")
        self.assertEqual(
            payload["counts"],
            {"pages": 4, "fresh": 1, "needs_review": 1, "stale": 1, "draft": 1},
        )
        self.assertEqual(
            [d["name"] for d in payload["domains"]], ["billing", "empty"]
        )
        self.assertIsNone(payload["domains"][1]["steward"])
        self.assertEqual(len(payload["lint"]), 1)

    def test_domain_detail_payload(self):
        payload = service.domain_detail(self.root, "billing")
        self.assertEqual(payload["schema"], "ontopunk.domain/1")
        self.assertEqual(payload["domain"]["name"], "billing")
        self.assertEqual(payload["domain"]["steward"], "billing-team")
        self.assertEqual(payload["domain"]["scope"], "Billing rules.")
        self.assertEqual(
            [p["id"] for p in payload["pages"]],
            ["billing/changed", "billing/draft", "billing/fresh", "billing/stale"],
        )
        self.assertEqual(
            [p["state"] for p in payload["pages"]],
            ["needs-review", "draft", "fresh", "stale"],
        )
        self.assertEqual(
            payload["lint"],
            [
                {
                    "path": "memory/billing/Bad.md",
                    "line": 1,
                    "message": "invalid page name: Bad",
                }
            ],
        )
        empty = service.domain_detail(self.root, "empty")
        self.assertEqual(empty["domain"]["steward"], None)
        self.assertEqual(empty["domain"]["scope"], None)
        self.assertEqual(empty["pages"], [])
        self.assertEqual(empty["lint"], [])

    def test_domain_detail_errors(self):
        for name in ("nope", "Bad", "", "billing/extra"):
            with self.subTest(name=name):
                with self.assertRaises(model.OntoError) as raised:
                    service.domain_detail(self.root, name)
                self.assertEqual(raised.exception.category, "cannot-judge")
                self.assertEqual(raised.exception.exit_code, 2)
                self.assertEqual(
                    raised.exception.message, "unknown domain: %s" % name
                )

    def test_check_payload(self):
        payload = service.check(self.root)
        self.assertEqual(payload["schema"], "ontopunk.check/2")
        self.assertFalse(payload["ok"])
        self.assertEqual(
            payload["info"],
            [
                {
                    "page": "billing/changed",
                    "rule": "needs-review",
                    "reasons": ["anchor-changed src/changed.py#changed"],
                },
                {
                    "page": "billing/draft",
                    "rule": "unresolved-anchor",
                    "reasons": ["anchor-missing src/missing.py"],
                },
                {
                    "page": "billing/stale",
                    "rule": "stale",
                    "reasons": ["anchor-missing src/gone.py"],
                },
            ],
        )
        self.assertEqual(
            payload["lint"],
            [
                {
                    "path": "memory/billing/Bad.md",
                    "line": 1,
                    "message": "invalid page name: Bad",
                }
            ],
        )


class ExamplesMiniTests(unittest.TestCase):
    def setUp(self):
        self.mini = support.copy_examples_mini(self)

    def test_review_and_domain(self):
        review = service.review(self.mini)
        self.assertEqual(
            review["counts"],
            {"pages": 2, "fresh": 1, "needs_review": 0, "stale": 0, "draft": 1},
        )
        self.assertEqual(
            review["domains"],
            [
                {
                    "name": "billing",
                    "steward": "billing-team",
                    "scope": "Refunds and ledger posting.",
                    "counts": {
                        "pages": 2,
                        "fresh": 1,
                        "needs_review": 0,
                        "stale": 0,
                        "draft": 1,
                    },
                }
            ],
        )
        self.assertEqual(
            [p["id"] for p in review["by_state"]["fresh"]],
            ["billing/refunds"],
        )
        self.assertEqual(
            [p["id"] for p in review["by_state"]["draft"]], ["billing/notes"]
        )
        self.assertEqual(review["pending_candidates"]["total"], 0)
        self.assertEqual(review["lint"], [])
        domains = service.domain_list(self.mini)
        self.assertEqual(domains["domains"], review["domains"])
        detail = service.domain_detail(self.mini, "billing")
        self.assertEqual(
            [p["id"] for p in detail["pages"]],
            ["billing/notes", "billing/refunds"],
        )
        self.assertEqual([p["state"] for p in detail["pages"]], ["draft", "fresh"])

    def test_check_ok(self):
        payload = service.check(self.mini)
        self.assertEqual(
            payload,
            {
                "schema": "ontopunk.check/2",
                "ok": True,
                "lint": [],
                "info": [],
            },
        )


class CheckAndReadSemanticsTests(unittest.TestCase):
    def test_missing_memory_raises_cannot_judge(self):
        root = support.make_temp_dir(self)
        for call in (
            lambda: service.review(root),
            lambda: service.domain_list(root),
            lambda: service.domain_detail(root, "billing"),
            lambda: service.check(root),
        ):
            with self.assertRaises(model.OntoError) as raised:
                call()
            self.assertEqual(raised.exception.category, "cannot-judge")
            self.assertEqual(raised.exception.exit_code, 2)
            self.assertEqual(
                raised.exception.message, "memory/ not found (run onto init)"
            )

    def test_empty_memory_passes(self):
        root = support.make_temp_dir(self)
        (Path(root) / "memory").mkdir()
        review = service.review(root)
        self.assertEqual(
            review["counts"],
            {"pages": 0, "fresh": 0, "needs_review": 0, "stale": 0, "draft": 0},
        )
        self.assertEqual(review["domains"], [])
        self.assertEqual(review["by_state"]["fresh"], [])
        self.assertEqual(review["lint"], [])
        self.assertTrue(service.check(root)["ok"])
        self.assertEqual(service.domain_list(root)["domains"], [])

    def test_lint_error_fails_check_and_review_still_reads(self):
        root = support.make_temp_repo(
            self,
            {
                "memory/d/p.md": (
                    "---\n"
                    "title: T\n"
                    "owner: team\n"
                    "status: draft\n"
                    "anchors:\n"
                    "color: blue\n"
                    "---\n"
                    "Body.\n"
                )
            },
        )
        review = service.review(root)
        self.assertEqual(
            review["lint"],
            [{"path": "memory/d/p.md", "line": 6, "message": "unknown key: color"}],
        )
        payload = service.check(root)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["info"], [])
        self.assertEqual(payload["lint"], review["lint"])

    def test_draft_unresolved_anchor_is_info_only(self):
        root = support.make_temp_repo(
            self,
            {"memory/d/p.md": support.draft_page(anchor_texts=["src/missing.py"])},
        )
        payload = service.check(root)
        self.assertTrue(payload["ok"])
        self.assertEqual(
            payload["info"],
            [
                {
                    "page": "d/p",
                    "rule": "unresolved-anchor",
                    "reasons": ["anchor-missing src/missing.py"],
                }
            ],
        )
        self.assertEqual(payload["lint"], [])

    def test_invalid_and_missing_status_draft_unresolved_anchor_is_info_only(self):
        root = support.make_temp_repo(
            self,
            {
                "memory/d/no-status.md": support.page_from_pairs(
                    [
                        ("title", "T"),
                        ("owner", "team"),
                        ("anchors", "src/missing.py"),
                    ],
                    "Body.\n",
                ),
                "memory/d/pending.md": support.page_from_pairs(
                    [
                        ("title", "T"),
                        ("owner", "team"),
                        ("status", "pending"),
                        ("anchors", "src/missing.py"),
                    ],
                    "Body.\n",
                ),
            },
        )
        payload = service.check(root)
        self.assertFalse(payload["ok"])
        self.assertEqual(
            payload["info"],
            [
                {
                    "page": "d/no-status",
                    "rule": "unresolved-anchor",
                    "reasons": ["anchor-missing src/missing.py"],
                },
                {
                    "page": "d/pending",
                    "rule": "unresolved-anchor",
                    "reasons": ["anchor-missing src/missing.py"],
                },
            ],
        )
        self.assertEqual(
            payload["lint"],
            [
                {
                    "path": "memory/d/no-status.md",
                    "line": 1,
                    "message": "missing key: status",
                },
                {
                    "path": "memory/d/pending.md",
                    "line": 4,
                    "message": "invalid status: pending",
                },
            ],
        )

    def test_stale_wins_over_body_change_in_check(self):
        code = "def helper():\n    return 1\n"
        page = support.certified_page(["src/calc.py#helper"], {"src/calc.py": code})
        edited = page.replace("- Fact one.", "- Fact one edited.")
        root = support.make_temp_repo(
            self,
            {"src/calc.py": "def other():\n    return 1\n", "memory/d/p.md": edited},
        )
        payload = service.check(root)
        self.assertTrue(payload["ok"])
        self.assertEqual(
            payload["info"],
            [
                {
                    "page": "d/p",
                    "rule": "stale",
                    "reasons": ["symbol-missing src/calc.py#helper"],
                }
            ],
        )

    def test_hidden_and_non_page_paths_ignored_silently(self):
        root = support.make_temp_repo(
            self,
            {
                "memory/d/.hidden.md": "x\n",
                "memory/.hidden/x.md": "x\n",
                "memory/d/notes.MD": "x\n",
                "memory/_domain.md": "x\n",
                "memory/d/notes.txt": "x\n",
            },
        )
        payload = service.review(root)
        self.assertEqual(payload["counts"]["pages"], 0)
        self.assertEqual(payload["lint"], [])
        self.assertEqual([d["name"] for d in payload["domains"]], ["d"])
        self.assertEqual(payload["domains"][0]["counts"]["pages"], 0)

    def test_page_without_header_is_summarized_as_draft(self):
        root = support.make_temp_repo(self, {"memory/d/p.md": "no header here\n"})
        review = service.review(root)
        self.assertEqual(review["counts"]["pages"], 1)
        self.assertEqual(review["counts"]["draft"], 1)
        page = review["by_state"]["draft"][0]
        self.assertEqual(
            page,
            {
                "id": "d/p",
                "domain": "d",
                "slug": "p",
                "path": "memory/d/p.md",
                "title": None,
                "owner": None,
                "status": None,
                "state": "draft",
                "reasons": [],
            },
        )
        self.assertEqual(
            review["lint"],
            [{"path": "memory/d/p.md", "line": 1, "message": "missing opening ---"}],
        )

    def test_domain_without_domain_file_has_null_fields(self):
        root = support.make_temp_repo(
            self, {"memory/ops/p.md": support.draft_page()}
        )
        payload = service.domain_detail(root, "ops")
        self.assertEqual(
            payload["domain"],
            {
                "name": "ops",
                "steward": None,
                "scope": None,
                "counts": {
                    "pages": 1,
                    "fresh": 0,
                    "needs_review": 0,
                    "stale": 0,
                    "draft": 1,
                },
            },
        )


if __name__ == "__main__":
    unittest.main()
