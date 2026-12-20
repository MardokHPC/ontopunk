"""Contract tests: schema templates, CLI parity and error envelopes."""

from __future__ import annotations

import contextlib
import copy
import io
import json
import unittest
from unittest import mock

import support

from ontopunk.cli import main as cli_main
from ontopunk.core import jsonfmt, model, service

STR = ("str",)
NULLABLE_STR = ("str", "null")
INT = ("int",)
BOOL = ("bool",)


def ENUM(*values):
    return ("enum", tuple(values))


COUNTS = {
    "pages": INT,
    "fresh": INT,
    "needs_review": INT,
    "stale": INT,
    "draft": INT,
}
DOMAIN_SUMMARY = {
    "name": STR,
    "steward": NULLABLE_STR,
    "scope": NULLABLE_STR,
    "counts": COUNTS,
}
PAGE_SUMMARY = {
    "id": STR,
    "domain": STR,
    "slug": STR,
    "path": STR,
    "title": NULLABLE_STR,
    "owner": NULLABLE_STR,
    "status": NULLABLE_STR,
    "state": ENUM("fresh", "needs-review", "stale", "draft"),
    "reasons": [STR],
}
LINT_FINDING = {"path": STR, "line": INT, "message": STR}
VIOLATION = {"page": STR, "rule": ENUM("needs-review", "stale"), "reasons": [STR]}
WARNING = {"page": STR, "rule": ENUM("unresolved-anchor"), "reasons": [STR]}
PENDING = {"notes": INT, "snippets": INT, "total": INT}

SCHEMAS = {
    "ontopunk.review/1": {
        "schema": ("const", "ontopunk.review/1"),
        "counts": COUNTS,
        "domains": [DOMAIN_SUMMARY],
        "by_state": {
            "fresh": [PAGE_SUMMARY],
            "needs_review": [PAGE_SUMMARY],
            "stale": [PAGE_SUMMARY],
            "draft": [PAGE_SUMMARY],
        },
        "pending_candidates": PENDING,
        "lint": [LINT_FINDING],
    },
    "ontopunk.domains/1": {
        "schema": ("const", "ontopunk.domains/1"),
        "counts": COUNTS,
        "domains": [DOMAIN_SUMMARY],
        "lint": [LINT_FINDING],
    },
    "ontopunk.domain/1": {
        "schema": ("const", "ontopunk.domain/1"),
        "domain": DOMAIN_SUMMARY,
        "pages": [PAGE_SUMMARY],
        "lint": [LINT_FINDING],
    },
    "ontopunk.check/1": {
        "schema": ("const", "ontopunk.check/1"),
        "ok": BOOL,
        "snapshot": STR,
        "committed": BOOL,
        "violations": [VIOLATION],
        "warnings": [WARNING],
        "lint": [LINT_FINDING],
    },
    "ontopunk.error/1": {
        "schema": ("const", "ontopunk.error/1"),
        "category": ENUM("violation", "cannot-judge"),
        "message": STR,
        "exit_code": INT,
    },
}

INIT_RESULT = {
    "created": [STR],
    "existing": [STR],
    "gitignore": ENUM("created", "updated", "unchanged"),
    "domain": NULLABLE_STR,
}


class SchemaError(ValueError):
    pass


def json_type(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, str):
        return "str"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def check_schema(value, template, path="payload"):
    if isinstance(template, dict):
        if not isinstance(value, dict):
            raise SchemaError("%s: expected object, got %s" % (path, json_type(value)))
        for key, sub in template.items():
            if key not in value:
                raise SchemaError("%s.%s: missing field" % (path, key))
            check_schema(value[key], sub, "%s.%s" % (path, key))
        return
    if isinstance(template, list):
        if not isinstance(value, list):
            raise SchemaError("%s: expected array, got %s" % (path, json_type(value)))
        for index, item in enumerate(value):
            check_schema(item, template[0], "%s[%d]" % (path, index))
        return
    if isinstance(template, tuple):
        kind = template[0]
        if kind == "const":
            if value != template[1] or json_type(value) != json_type(template[1]):
                raise SchemaError(
                    "%s: expected constant %r, got %r"
                    % (path, template[1], value)
                )
            return
        if kind == "enum":
            if not any(value == allowed and json_type(value) == json_type(allowed) for allowed in template[1]):
                raise SchemaError(
                    "%s: value %r is not one of %r" % (path, value, template[1])
                )
            return
        got = json_type(value)
        if got not in template:
            raise SchemaError(
                "%s: expected %s, got %s" % (path, " or ".join(template), got)
            )
        return
    raise AssertionError("bad template at %s" % path)


def validate(payload, testcase):
    schema = payload.get("schema")
    if not isinstance(schema, str) or schema not in SCHEMAS:
        raise SchemaError("payload.schema: unknown schema %r" % (schema,))
    check_schema(payload, SCHEMAS[schema])


def round_trip(payload):
    return json.loads(json.dumps(payload))


class ContractRegistryTests(unittest.TestCase):
    def test_schema_registry_matches_jsonfmt_and_major_version(self):
        expected = {
            jsonfmt.SCHEMA_REVIEW,
            jsonfmt.SCHEMA_DOMAINS,
            jsonfmt.SCHEMA_DOMAIN,
            jsonfmt.SCHEMA_CHECK,
            jsonfmt.SCHEMA_ERROR,
        }
        self.assertEqual(set(SCHEMAS), expected)
        for schema in expected:
            self.assertRegex(schema, r"^ontopunk\.[a-z]+/1$")
        self.assertEqual(
            expected,
            {
                "ontopunk.review/1",
                "ontopunk.domains/1",
                "ontopunk.domain/1",
                "ontopunk.check/1",
                "ontopunk.error/1",
            },
        )

    def test_builders_produce_schema_names(self):
        counts = model.empty_counts()
        self.assertEqual(
            jsonfmt.review(counts, [], {}, {}, [])["schema"], "ontopunk.review/1"
        )
        self.assertEqual(
            jsonfmt.domains(counts, [], [])["schema"], "ontopunk.domains/1"
        )
        self.assertEqual(
            jsonfmt.domain({}, [], [])["schema"], "ontopunk.domain/1"
        )
        self.assertEqual(
            jsonfmt.check(True, "worktree", False, [], [], [])["schema"],
            "ontopunk.check/1",
        )
        self.assertEqual(
            jsonfmt.error("violation", "x", 1)["schema"], "ontopunk.error/1"
        )


class PayloadSchemaTests(unittest.TestCase):
    def test_rich_repo_payloads_match_schema(self):
        root = support.make_rich_repo(self)
        payloads = [
            service.review(root),
            service.domain_list(root),
            service.domain_detail(root, "billing"),
            service.domain_detail(root, "empty"),
            service.check(root),
        ]
        for payload in payloads:
            with self.subTest(schema=payload.get("schema")):
                validate(payload, self)
        self.assertEqual(payloads[4]["snapshot"], "worktree")
        self.assertFalse(payloads[4]["committed"])

    def test_examples_mini_payloads_match_schema(self):
        mini = str(support.ROOT / "examples" / "mini")
        for payload in (
            service.review(mini),
            service.domain_list(mini),
            service.domain_detail(mini, "billing"),
            service.check(mini),
        ):
            with self.subTest(schema=payload.get("schema")):
                validate(payload, self)
        self.assertEqual(service.check(mini)["snapshot"], "worktree")

    def test_error_envelopes_match_schema(self):
        for category, message, exit_code in (
            ("violation", "boom", 1),
            ("cannot-judge", "nope", 2),
        ):
            payload = jsonfmt.error(category, message, exit_code)
            self.assertEqual(
                payload,
                {
                    "schema": "ontopunk.error/1",
                    "category": category,
                    "message": message,
                    "exit_code": exit_code,
                },
            )
            validate(payload, self)
        for bad in (
            ("violation", "x", 2),
            ("cannot-judge", "x", 1),
            ("other", "x", 1),
            ("cannot-judge", "x", 0),
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    jsonfmt.error(*bad)

    def test_init_result_matches_template(self):
        root = support.make_temp_dir(self)
        first = service.init(root, domain="billing")
        second = service.init(root)
        for result in (first, second):
            check_schema(result, INIT_RESULT, "result")
        self.assertEqual(first["created"][-1], "memory/billing/")
        self.assertIsNone(second["domain"])

    def test_states_are_locked_to_four_values(self):
        root = support.make_rich_repo(self)
        review = service.review(root)
        for key, items in review["by_state"].items():
            for page in items:
                self.assertIn(page["state"], ("fresh", "needs-review", "stale", "draft"))
                self.assertIn(key, ("fresh", "needs_review", "stale", "draft"))


class CliParityTests(unittest.TestCase):
    def assert_cli_equals(self, args, cwd, expected, code):
        result = support.run_cli(args, cwd)
        self.assertEqual(result.code, code, msg=result.err)
        self.assertNotIn("\r", result.out)
        self.assertTrue(result.out.endswith("\n"))
        parsed = json.loads(result.out)
        self.assertEqual(parsed, expected)
        validate(parsed, self)
        if code == 0:
            self.assertEqual(result.err, "")
        else:
            self.assertTrue(result.err.strip())
        return parsed

    def test_cli_json_equals_service_payload_on_rich_repo(self):
        root = support.make_rich_repo(self)
        cases = [
            (["review", "--json"], service.review(root), 0),
            (["domain", "--json"], service.domain_list(root), 0),
            (["domain", "list", "--json"], service.domain_list(root), 0),
            (["domain", "--json", "list"], service.domain_list(root), 0),
            (["domain", "--json", "show", "billing"], service.domain_detail(root, "billing"), 0),
            (["domain", "show", "billing", "--json"], service.domain_detail(root, "billing"), 0),
            (["check", "--json"], service.check(root), 1),
        ]
        for args, expected, code in cases:
            with self.subTest(args=args):
                self.assert_cli_equals(args, root, expected, code)

    def test_cli_json_equals_service_payload_on_examples_mini(self):
        mini = str(support.ROOT / "examples" / "mini")
        cases = [
            (["review", "--json"], service.review(mini)),
            (["domain", "--json"], service.domain_list(mini)),
            (["domain", "list", "--json"], service.domain_list(mini)),
            (["domain", "show", "billing", "--json"], service.domain_detail(mini, "billing")),
            (["check", "--json"], service.check(mini)),
        ]
        for args, expected in cases:
            with self.subTest(args=args):
                self.assert_cli_equals(args, mini, expected, 0)

    def test_cli_error_envelope_exit_2(self):
        root = support.make_temp_dir(self)
        expected = {
            "schema": "ontopunk.error/1",
            "category": "cannot-judge",
            "message": "memory/ not found (run onto init)",
            "exit_code": 2,
        }
        for args in (
            ["review", "--json"],
            ["domain", "--json"],
            ["domain", "list", "--json"],
            ["check", "--json"],
        ):
            with self.subTest(args=args):
                result = support.run_cli(args, root)
                self.assertEqual(result.code, 2)
                self.assertEqual(json.loads(result.out), expected)
                validate(expected, self)
                self.assertIn("onto: memory/ not found (run onto init)", result.err)
        mini = str(support.ROOT / "examples" / "mini")
        result = support.run_cli(["domain", "show", "nope", "--json"], mini)
        self.assertEqual(result.code, 2)
        self.assertEqual(
            json.loads(result.out),
            {
                "schema": "ontopunk.error/1",
                "category": "cannot-judge",
                "message": "unknown domain: nope",
                "exit_code": 2,
            },
        )
        self.assertIn("onto: unknown domain: nope", result.err)

    def test_cli_error_envelope_exit_1_in_process(self):
        def boom(root):
            raise model.OntoError("violation", "answer is not 42", 1)

        stdout = io.StringIO()
        stderr = io.StringIO()
        with mock.patch.object(cli_main.service, "review", boom):
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                code = cli_main.main(["review", "--json"])
        self.assertEqual(code, 1)
        payload = json.loads(stdout.getvalue())
        self.assertEqual(
            payload,
            {
                "schema": "ontopunk.error/1",
                "category": "violation",
                "message": "answer is not 42",
                "exit_code": 1,
            },
        )
        validate(payload, self)
        self.assertIn("answer is not 42", stderr.getvalue())

        stdout = io.StringIO()
        stderr = io.StringIO()
        with mock.patch.object(cli_main.service, "review", boom):
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                code = cli_main.main(["review"])
        self.assertEqual(code, 1)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("onto: answer is not 42", stderr.getvalue())

    def test_error_envelopes_exit_code_matches_category(self):
        for payload in (
            jsonfmt.error("violation", "v", 1),
            jsonfmt.error("cannot-judge", "c", 2),
        ):
            if payload["category"] == "violation":
                self.assertEqual(payload["exit_code"], 1)
            else:
                self.assertEqual(payload["exit_code"], 2)
            validate(payload, self)


class SchemaDriftTests(unittest.TestCase):
    def setUp(self):
        root = support.make_rich_repo(self)
        self.payload = round_trip(service.review(root))
        validate(self.payload, self)

    def assert_fails(self, payload, fragment):
        with self.assertRaises(SchemaError) as raised:
            validate(payload, self)
        self.assertIn(fragment, str(raised.exception))

    def test_added_keys_pass(self):
        payload = copy.deepcopy(self.payload)
        payload["added_top"] = {"anything": True}
        payload["counts"]["added_count"] = 7
        payload["domains"][0]["added_field"] = None
        payload["by_state"]["fresh"][0]["added_field"] = [1, 2, 3]
        payload["by_state"]["fresh"][0]["reasons"] = ["extra reason"]
        payload["pending_candidates"]["added"] = 1
        payload["lint"][0]["added"] = "x"
        validate(payload, self)

    def test_missing_fields_fail_naming_field(self):
        payload = copy.deepcopy(self.payload)
        del payload["lint"]
        self.assert_fails(payload, "lint")
        payload = copy.deepcopy(self.payload)
        del payload["counts"]["fresh"]
        self.assert_fails(payload, "counts.fresh")
        payload = copy.deepcopy(self.payload)
        del payload["by_state"]["draft"]
        self.assert_fails(payload, "by_state.draft")
        payload = copy.deepcopy(self.payload)
        del payload["by_state"]["fresh"][0]["status"]
        self.assert_fails(payload, "by_state.fresh[0].status")
        payload = copy.deepcopy(self.payload)
        del payload["domains"][0]["counts"]["stale"]
        self.assert_fails(payload, "domains[0].counts.stale")
        payload = copy.deepcopy(self.payload)
        del payload["pending_candidates"]["total"]
        self.assert_fails(payload, "pending_candidates.total")

    def test_retyped_fields_fail_naming_field(self):
        payload = copy.deepcopy(self.payload)
        payload["counts"]["pages"] = "4"
        self.assert_fails(payload, "counts.pages")
        payload = copy.deepcopy(self.payload)
        payload["counts"]["pages"] = True
        self.assert_fails(payload, "counts.pages")
        payload = copy.deepcopy(self.payload)
        payload["counts"]["pages"] = 4.0
        self.assert_fails(payload, "counts.pages")
        payload = copy.deepcopy(self.payload)
        payload["by_state"]["fresh"][0]["title"] = 5
        self.assert_fails(payload, "by_state.fresh[0].title")
        payload = copy.deepcopy(self.payload)
        payload["by_state"]["fresh"][0]["reasons"] = "none"
        self.assert_fails(payload, "by_state.fresh[0].reasons")
        payload = copy.deepcopy(self.payload)
        payload["lint"][0]["line"] = "1"
        self.assert_fails(payload, "lint[0].line")
        payload = copy.deepcopy(self.payload)
        payload["domains"] = {}
        self.assert_fails(payload, "domains")
        payload = copy.deepcopy(self.payload)
        payload["domains"][0] = "billing"
        self.assert_fails(payload, "domains[0]")

    def test_schema_and_enum_changes_fail(self):
        payload = copy.deepcopy(self.payload)
        payload["schema"] = "ontopunk.review/2"
        self.assert_fails(payload, "schema")
        payload = copy.deepcopy(self.payload)
        payload["by_state"]["fresh"][0]["state"] = "gone"
        self.assert_fails(payload, "by_state.fresh[0].state")
        payload = copy.deepcopy(self.payload)
        payload["by_state"]["fresh"][0]["state"] = None
        self.assert_fails(payload, "by_state.fresh[0].state")

    def test_check_schema_locks_types(self):
        root = support.make_temp_repo(
            self,
            {
                "src/a.py": "def f():\n    return 1\n",
                "memory/d/p.md": support.certified_page(
                    ["src/a.py#f"], {"src/a.py": "def f():\n    return 1\n"}
                ),
            },
        )
        payload = round_trip(service.check(root))
        validate(payload, self)
        self.assertTrue(payload["ok"])
        payload["ok"] = "yes"
        with self.assertRaises(SchemaError) as raised:
            validate(payload, self)
        self.assertIn("ok", str(raised.exception))
        payload = round_trip(service.check(root))
        payload["snapshot"] = 7
        with self.assertRaises(SchemaError) as raised:
            validate(payload, self)
        self.assertIn("snapshot", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
