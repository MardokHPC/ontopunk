"""Architecture tests: core/cli boundaries, no prints or exits, read-only CLI."""

from __future__ import annotations

import ast
import contextlib
import io
import subprocess
import sys
import unittest
from pathlib import Path

import support

from ontopunk.core import model, service

CORE_DIR = support.ROOT / "ontopunk" / "core"
CLI_DIR = support.ROOT / "ontopunk" / "cli"

CORE_MODULES = {
    "model",
    "format",
    "anchors",
    "store",
    "freshness",
    "checks",
    "jsonfmt",
    "service",
    "candidates",
    "gitscan",
    "ranking",
    "brief",
    "graph",
    "usage",
    "learn",
    "inbox",
    "repos",
    "gnosis",
    "ed25519",
    "gnosis_verify",
    "gnosis_workspace",
    "gnosis_keys",
    "gnosis_write",
    "gnosis_grounded",
    "gnosis_service",
    "gnosis_init",
}
FORBIDDEN_CORE_ROOTS = {
    "argparse",
    "getopt",
    "optparse",
    "tkinter",
    "click",
    "webview",
    "cli",
    "ui",
    "warnings",
    "logging",
}
ALLOWED_CLI_CORE_MODULES = {
    "ontopunk.core",
    "ontopunk.core.service",
    "ontopunk.core.model",
    "ontopunk.core.jsonfmt",
}
FORBIDDEN_CLI_ROOTS = {
    "shutil",
    "subprocess",
    "socket",
    "http",
    "urllib",
    "sqlite3",
    "pickle",
    "ctypes",
}
FILE_METHODS = {
    "open",
    "write_text",
    "write_bytes",
    "mkdir",
    "touch",
    "unlink",
    "rename",
    "rmtree",
    "makedirs",
    "rmdir",
    "removedirs",
    "copytree",
    "copyfile",
    "move",
}
OS_WRITE_FUNCTIONS = {
    "os.remove",
    "os.unlink",
    "os.rename",
    "os.replace",
    "os.mkdir",
    "os.makedirs",
    "os.rmdir",
    "os.removedirs",
    "os.chmod",
    "os.chown",
    "os.symlink",
    "os.link",
    "os.truncate",
    "os.open",
    "os.write",
    "io.open",
    "codecs.open",
}
WARNINGS_CALLS = {
    "warn",
    "warn_explicit",
    "showwarning",
    "formatwarning",
    "filterwarnings",
    "simplefilter",
    "catch_warnings",
}
LOGGING_CALLS = {
    "debug",
    "info",
    "warning",
    "error",
    "critical",
    "fatal",
    "exception",
    "log",
    "basicConfig",
    "getLogger",
    "shutdown",
}


def python_files(directory):
    return sorted(Path(directory).glob("*.py"))


def parse_file(path):
    return ast.parse(Path(path).read_text(encoding="utf-8"), filename=str(path))


def dotted_name(node):
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return None


def core_import_issues_for_source(source, name="<snippet>"):
    issues = []
    tree = ast.parse(source, filename=name)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                module = alias.name
                root = module.split(".")[0]
                if root in FORBIDDEN_CORE_ROOTS:
                    issues.append("%s: forbidden import %s" % (name, module))
                if module.startswith("ontopunk.cli") or module.startswith("ontopunk.ui"):
                    issues.append("%s: forbidden import %s" % (name, module))
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            root = module.split(".")[0] if module else ""
            if node.level > 1:
                issues.append("%s: core import outside core package" % name)
            elif node.level == 1:
                if module and root not in CORE_MODULES:
                    issues.append("%s: unexpected core import .%s" % (name, module))
                if not module:
                    for alias in node.names:
                        if alias.name not in CORE_MODULES:
                            issues.append("%s: unexpected core import .%s" % (name, alias.name))
            else:
                if root in FORBIDDEN_CORE_ROOTS:
                    issues.append("%s: forbidden import %s" % (name, module))
                if module.startswith("ontopunk.cli") or module.startswith("ontopunk.ui"):
                    issues.append("%s: forbidden import %s" % (name, module))
                if module == "ontopunk":
                    for alias in node.names:
                        if alias.name in ("cli", "ui"):
                            issues.append(
                                "%s: forbidden import ontopunk.%s" % (name, alias.name)
                            )
                elif root == "ontopunk" and not module.startswith("ontopunk.core"):
                    issues.append("%s: forbidden import %s" % (name, module))
    return issues


def core_import_issues(path):
    return core_import_issues_for_source(
        Path(path).read_text(encoding="utf-8"), Path(path).name
    )


def core_behavior_issues_for_source(source, name="<snippet>"):
    issues = []
    tree = ast.parse(source, filename=name)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            called = dotted_name(func)
            if isinstance(func, ast.Name) and func.id in ("print", "exit", "quit", "input"):
                issues.append("%s:%d: call to %s" % (name, node.lineno, func.id))
            if called and (called == "sys.exit" or called.startswith("sys.exit")):
                issues.append("%s:%d: call to sys.exit" % (name, node.lineno))
        if isinstance(node, ast.Attribute):
            if (
                isinstance(node.value, ast.Name)
                and node.value.id == "sys"
                and node.attr in ("stdout", "stderr", "stdin", "argv")
            ):
                issues.append("%s:%d: core touches sys.%s" % (name, node.lineno, node.attr))
            if isinstance(node.value, ast.Name) and (
                (node.value.id == "warnings" and node.attr in WARNINGS_CALLS)
                or (node.value.id == "logging" and node.attr in LOGGING_CALLS)
            ):
                issues.append(
                    "%s:%d: core uses %s.%s"
                    % (name, node.lineno, node.value.id, node.attr)
                )
        if isinstance(node, ast.Name) and node.id == "SystemExit":
            issues.append("%s:%d: SystemExit in core" % (name, node.lineno))
    return issues


def core_behavior_issues(path):
    return core_behavior_issues_for_source(
        Path(path).read_text(encoding="utf-8"), Path(path).name
    )


def cli_import_issues(path):
    issues = []
    tree = parse_file(path)
    name = Path(path).name
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                module = alias.name
                root = module.split(".")[0]
                if root in FORBIDDEN_CLI_ROOTS:
                    issues.append("%s: forbidden cli import %s" % (name, module))
                if module.startswith("ontopunk.core") and module not in ALLOWED_CLI_CORE_MODULES:
                    issues.append("%s: cli imports core logic %s" % (name, module))
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            root = module.split(".")[0] if module else ""
            if root in FORBIDDEN_CLI_ROOTS:
                issues.append("%s: forbidden cli import %s" % (name, module))
            if module == "ontopunk.core":
                for alias in node.names:
                    if "ontopunk.core." + alias.name not in ALLOWED_CLI_CORE_MODULES:
                        issues.append("%s: cli imports core logic %s" % (name, alias.name))
            elif module.startswith("ontopunk.core.") and module not in ALLOWED_CLI_CORE_MODULES:
                issues.append("%s: cli imports core logic %s" % (name, module))
            if node.level > 0:
                issues.append("%s:%d: cli uses relative import" % (name, node.lineno))
    return issues


def cli_write_issues_for_source(source, name="<snippet>"):
    issues = []
    tree = ast.parse(source, filename=name)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        called = dotted_name(func)
        if called in ("open", "io.open", "codecs.open"):
            issues.append("%s:%d: cli opens a file" % (name, node.lineno))
        if called in OS_WRITE_FUNCTIONS:
            issues.append("%s:%d: cli calls %s" % (name, node.lineno, called))
        if isinstance(func, ast.Attribute):
            if func.attr in FILE_METHODS:
                issues.append("%s:%d: cli calls .%s" % (name, node.lineno, func.attr))
            if func.attr == "write":
                receiver = dotted_name(func.value)
                if receiver not in ("sys.stdout", "sys.stderr"):
                    issues.append(
                        "%s:%d: cli writes to %s" % (name, node.lineno, receiver)
                    )
    return issues


def cli_write_issues(path):
    return cli_write_issues_for_source(
        Path(path).read_text(encoding="utf-8"), Path(path).name
    )


class StaticArchitectureTests(unittest.TestCase):
    def test_required_core_modules_present(self):
        names = {path.name for path in python_files(CORE_DIR)}
        required = {name + ".py" for name in CORE_MODULES} | {"__init__.py"}
        self.assertEqual(required - names, set())

    def test_core_imports_stay_in_core_and_stdlib(self):
        issues = []
        for path in python_files(CORE_DIR):
            issues.extend(core_import_issues(path))
        self.assertEqual(issues, [])

    def test_core_never_prints_or_exits(self):
        issues = []
        for path in python_files(CORE_DIR):
            issues.extend(core_behavior_issues(path))
        self.assertEqual(issues, [])

    def test_core_source_rules_catch_cli_and_logging(self):
        for source in (
            "from ontopunk import cli\n",
            "from ontopunk import ui\n",
            "from ontopunk import cli as c\n",
            "import ontopunk.cli\n",
            "import warnings\n",
            "from warnings import warn\n",
            "import logging\n",
            "import logging.handlers\n",
        ):
            with self.subTest(source=source):
                self.assertTrue(core_import_issues_for_source(source), source)
        self.assertEqual(core_import_issues_for_source("import os\nimport sys\n"), [])
        for source in ("warnings.warn('x')\n", "logging.warning('x')\n"):
            with self.subTest(source=source):
                self.assertTrue(core_behavior_issues_for_source(source), source)
        self.assertEqual(core_behavior_issues_for_source("value = 1\n"), [])

    def test_cli_never_imports_core_logic_or_writer_libraries(self):
        issues = []
        for path in python_files(CLI_DIR):
            issues.extend(cli_import_issues(path))
        self.assertEqual(issues, [])

    def test_cli_never_opens_project_files_for_writing(self):
        issues = []
        for path in python_files(CLI_DIR):
            issues.extend(cli_write_issues(path))
        self.assertEqual(issues, [])

    def test_cli_write_check_allows_string_and_collection_methods(self):
        allowed = (
            'value = "a-b".replace("-", "_")\n'
            "items = []\n"
            "items.remove(1)\n"
            "mapping = {}\n"
            "mapping.copy()\n"
            'sys.stdout.write("ok\\n")\n'
            'sys.stderr.write("err\\n")\n'
        )
        self.assertEqual(cli_write_issues_for_source(allowed), [])
        self.assertTrue(
            cli_write_issues_for_source('path.write_text("x")\n', "snippet.py")
        )
        self.assertTrue(cli_write_issues_for_source('open("x", "w")\n', "snippet.py"))
        self.assertTrue(
            cli_write_issues_for_source('target.write("x")\n', "snippet.py")
        )

    def test_service_module_has_no_output_calls(self):
        tree = parse_file(CORE_DIR / "service.py")
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                called = dotted_name(node.func)
                self.assertNotIn(called, ("print", "sys.exit"))


class RuntimeArchitectureTests(unittest.TestCase):
    def test_core_read_services_do_not_print_or_write(self):
        root = support.make_rich_repo(self)
        before = support.snapshot_tree(root)
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            service.review(root)
            service.domain_list(root)
            service.domain_detail(root, "billing")
            service.domain_detail(root, "empty")
            service.check(root)
            service.inbox(root)
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(stderr.getvalue(), "")
        self.assertEqual(support.snapshot_tree(root), before)

    def test_m3_read_services_do_not_print_or_write(self):
        root = support.make_m3_repo(self)
        before = support.snapshot_tree(root)
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            service.brief(root)
            service.brief(root, task="refund retry", domain="billing", max_chars=900)
            service.search(root, "refund retry")
            service.search(root, "refunds", domain="billing", status="pending")
            service.page_detail(root, "billing/refunds")
            service.page_detail(root, "ops/runbook")
            service.list_candidates(root)
            service.list_candidates(root, "promoted")
            service.graph(root)
            service.graph(root, "ops")
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(stderr.getvalue(), "")
        self.assertEqual(support.snapshot_tree(root), before)

    def test_core_errors_do_not_print_or_write(self):
        root = support.make_temp_dir(self)
        before = support.snapshot_tree(root)
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            with self.assertRaises(model.OntoError):
                service.review(root)
            with self.assertRaises(model.OntoError):
                service.domain_detail(root, "billing")
            with self.assertRaises(model.OntoError):
                service.check(root)
            with self.assertRaises(model.OntoError):
                service.inbox(root)
            with self.assertRaises(model.OntoError):
                service.revise(root, "d/p", title="x")
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(stderr.getvalue(), "")
        self.assertEqual(support.snapshot_tree(root), before)

    def test_cli_read_commands_never_write_in_project(self):
        root = support.make_rich_repo(self)
        before = support.snapshot_tree(root)
        commands = (
            ["review"],
            ["review", "--json"],
            ["domain"],
            ["domain", "--json"],
            ["domain", "show", "billing"],
            ["domain", "show", "billing", "--json"],
            ["check"],
            ["check", "--json"],
            ["inbox"],
            ["inbox", "--json"],
            ["brief", "--no-usage"],
            ["brief", "--no-usage", "--json"],
            ["search", "fresh"],
            ["search", "fresh", "--json"],
            ["page", "billing/fresh"],
            ["page", "billing/fresh", "--json"],
            ["candidates"],
            ["candidates", "--json"],
            ["graph"],
            ["graph", "--json"],
        )
        for args in commands:
            with self.subTest(args=args):
                result = support.run_cli(args, root)
                self.assertIn(result.code, (0, 1))
        self.assertEqual(support.snapshot_tree(root), before)

    def test_core_write_services_do_not_print(self):
        root = support.make_temp_repo(
            self,
            {
                "memory/README.md": "readme\n",
                "src/a.py": "def f():\n    return 1\n",
            },
        )
        before = support.snapshot_tree(root)
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            first = service.note(root, "a note", domain="d", anchors=("src/a.py#f",))
            service.discard(root, first["id"])
            second = service.note(
                root, "another note", domain="d", anchors=("src/a.py#f",)
            )
            service.certify_candidate(root, second["id"], "team")
            service.certify_page(root, "d/" + second["id"])
            service.revise(root, "d/" + second["id"], title="Revised title")
            service.demote_page(root, "d/" + second["id"])
            service.learn(root)
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(stderr.getvalue(), "")
        self.assertNotEqual(before, support.snapshot_tree(root))

    def test_usage_writers_do_not_print(self):
        root = support.make_m3_repo(self)
        stdout = io.StringIO()
        stderr = io.StringIO()
        before = support.snapshot_tree(root)
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            recorded = service.record_brief(root, ["billing/refunds", "111111111111"])
            service.feedback(root, "billing/refunds", "helpful")
            service.feedback(root, "111111111111", "unhelpful")
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(stderr.getvalue(), "")
        self.assertTrue(recorded["written"])
        self.assertNotEqual(before, support.snapshot_tree(root))

    def test_core_public_module_imports_without_cli(self):
        code = (
            "import sys; sys.path.insert(0, %r); "
            "import ontopunk.core as core; "
            "assert 'ontopunk.cli' not in sys.modules; "
            "assert callable(core.review); "
            "assert callable(core.check); "
            "assert callable(core.brief); "
            "assert callable(core.record_brief); "
            "assert callable(core.search); "
            "assert callable(core.feedback); "
            "assert callable(core.page_detail); "
            "assert callable(core.list_candidates); "
            "assert callable(core.list_repos); "
            "assert callable(core.register_repo); "
            "assert callable(core.remove_repo); "
            "assert callable(core.graph); "
            "assert callable(core.learn); "
            "assert callable(core.inbox); "
            "assert callable(core.revise)" % str(support.ROOT)
        )
        proc = subprocess.run(
            [sys.executable, "-c", code],
            cwd=str(support.ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr.decode("utf-8", "replace"))


if __name__ == "__main__":
    unittest.main()
