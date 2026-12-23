"""End-to-end CLI tests via python -m ontopunk on examples/mini and temp dirs."""

from __future__ import annotations

import contextlib
import io
import json
import os
import unittest
from pathlib import Path
from unittest import mock

import support

from ontopunk.cli import main as cli_main
from ontopunk.core import service, store

MINI = str(support.ROOT / "examples" / "mini")


def assert_no_cr(testcase, text):
    testcase.assertNotIn("\r", text)


def run_ui_main(args):
    stdout = io.StringIO()
    stderr = io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = cli_main.main(args)
    return code, stdout.getvalue(), stderr.getvalue()


class HelpAndUsageTests(unittest.TestCase):
    def test_version(self):
        result = support.run_cli(["--version"], support.ROOT)
        self.assertEqual(result.code, 0)
        self.assertEqual(result.out, "onto 2.1.0\n")
        self.assertEqual(result.err, "")

    def test_top_level_help(self):
        result = support.run_cli(["--help"], support.ROOT)
        self.assertEqual(result.code, 0)
        self.assertEqual(result.err, "")
        self.assertTrue(result.out.startswith("usage: onto "))
        self.assertNotIn("\r", result.out)
        for word in (
            "init",
            "inbox",
            "domain",
            "review",
            "check",
            "brief",
            "search",
            "learn",
            "feedback",
            "page",
            "candidates",
            "graph",
            "note",
            "certify",
            "revise",
            "discard",
            "ui",
            "install-chat",
            "repos",
        ):
            self.assertIn(word, result.out)

    def test_help_for_every_m1_command(self):
        for args in (
            ["init", "--help"],
            ["inbox", "--help"],
            ["domain", "--help"],
            ["domain", "list", "--help"],
            ["domain", "show", "--help"],
            ["review", "--help"],
            ["check", "--help"],
            ["brief", "--help"],
            ["search", "--help"],
            ["learn", "--help"],
            ["feedback", "--help"],
            ["page", "--help"],
            ["candidates", "--help"],
            ["graph", "--help"],
            ["note", "--help"],
            ["certify", "--help"],
            ["revise", "--help"],
            ["discard", "--help"],
            ["ui", "--help"],
            ["install-chat", "--help"],
            ["repos", "--help"],
            ["repos", "list", "--help"],
            ["repos", "add", "--help"],
            ["repos", "remove", "--help"],
        ):
            with self.subTest(args=args):
                result = support.run_cli(args, support.ROOT)
                self.assertEqual(result.code, 0)
                self.assertEqual(result.err, "")
                self.assertTrue(result.out.startswith("usage: onto "))
                self.assertNotIn("\r", result.out)

    def test_unknown_commands_and_options_exit_2(self):
        cases = [
            [],
            ["bogus"],
            ["note"],
            ["certify"],
            ["discard"],
            ["brief", "--max-chars", "abc"],
            ["search"],
            ["search", "query", "--limit", "x"],
            ["learn", "--history", "abc"],
            ["learn", "--include"],
            ["feedback"],
            ["feedback", "target"],
            ["page"],
            ["candidates", "--status"],
            ["graph", "--domain"],
            ["check", "--bogus"],
            ["check", "--staged"],
            ["review", "--bogus"],
            ["domain", "bogus"],
            ["domain", "show"],
            ["ui", "--json"],
            ["install-chat", "--bogus"],
            ["init", "--domain"],
            ["domain", "show", "a", "b"],
            ["repos", "bogus"],
            ["repos", "add"],
            ["repos", "remove"],
            ["repos", "--bogus"],
        ]
        for args in cases:
            with self.subTest(args=args):
                result = support.run_cli(args, MINI)
                self.assertEqual(result.code, 2)
                self.assertEqual(result.out, "")
                self.assertTrue(result.err.strip())
                assert_no_cr(self, result.err)

    def test_ui_launches_detached_without_output(self):
        fake_bin = os.path.join(support.make_temp_dir(self), "ontopunk-desktop")
        with mock.patch.object(service, "resolve_ui_binary", return_value=fake_bin):
            with mock.patch.object(service.subprocess, "Popen") as popen:
                code, out, err = run_ui_main(["ui"])
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertEqual(err, "")
        popen.assert_called_once()
        argv, kwargs = popen.call_args
        self.assertEqual(argv[0], [fake_bin])
        self.assertIs(kwargs.get("shell"), False)
        self.assertEqual(kwargs.get("stdin"), service.subprocess.DEVNULL)
        self.assertEqual(kwargs.get("stdout"), service.subprocess.DEVNULL)
        self.assertEqual(kwargs.get("stderr"), service.subprocess.DEVNULL)

    def test_ui_passes_repo_as_absolute_resolved_path(self):
        parent = support.make_temp_dir(self)
        repo = os.path.join(parent, "repo")
        os.makedirs(repo)
        fake_bin = os.path.join(parent, "ontopunk-desktop")
        expected_repo = os.path.realpath(os.path.abspath(repo))
        with mock.patch.object(service, "resolve_ui_binary", return_value=fake_bin):
            with mock.patch.object(service.subprocess, "Popen") as popen:
                code, out, err = run_ui_main(["ui", "--repo", repo])
        self.assertEqual(code, 0)
        self.assertEqual(out, "")
        self.assertEqual(err, "")
        argv, _kwargs = popen.call_args
        self.assertEqual(argv[0], [fake_bin, "--repo", expected_repo])

    def test_ui_invalid_repo_exits_2_without_spawning(self):
        parent = support.make_temp_dir(self)
        missing = os.path.join(parent, "missing")
        not_dir = os.path.join(parent, "file.txt")
        support.write_file(parent, "file.txt", "x\n")
        for bad in (missing, not_dir):
            with self.subTest(bad=bad):
                with mock.patch.object(service, "resolve_ui_binary") as resolver:
                    with mock.patch.object(service.subprocess, "Popen") as popen:
                        code, out, err = run_ui_main(["ui", "--repo", bad])
                self.assertEqual(code, 2)
                self.assertEqual(out, "")
                self.assertIn("onto: repository path is not a directory: ", err)
                resolver.assert_not_called()
                popen.assert_not_called()

    def test_ui_not_found_exits_2_with_build_instructions(self):
        parent = support.make_temp_dir(self)
        missing_bin = os.path.join(parent, "missing-desktop")
        empty_root = Path(parent) / "empty-package-root"
        empty_root.mkdir()
        with mock.patch.dict(
            os.environ,
            {"ONTOPUNK_UI_BIN": missing_bin, "LOCALAPPDATA": str(empty_root)},
        ):
            with mock.patch.object(service, "UI_PACKAGE_ROOT", empty_root):
                with mock.patch.object(service.shutil, "which", return_value=None):
                    with mock.patch.object(service.subprocess, "Popen") as popen:
                        code, out, err = run_ui_main(["ui"])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("onto: desktop app binary not found", err)
        self.assertIn("npm ci", err)
        self.assertIn("npm run tauri build -- --no-bundle", err)
        self.assertIn("ONTOPUNK_UI_BIN", err)
        self.assertIn("%LOCALAPPDATA%", err)
        popen.assert_not_called()

    def test_ui_spawn_failure_exits_2(self):
        with mock.patch.object(service, "resolve_ui_binary", return_value="fake-bin"):
            with mock.patch.object(
                service.subprocess, "Popen", side_effect=OSError(2, "No such file")
            ):
                code, out, err = run_ui_main(["ui"])
        self.assertEqual(code, 2)
        self.assertEqual(out, "")
        self.assertIn("onto: cannot launch desktop app: ", err)

    def test_resolve_ui_binary_order(self):
        temp = Path(support.make_temp_dir(self))
        env_bin = temp / "env-desktop"
        env_bin.write_bytes(b"x")
        path_bin = str(temp / "path-desktop")
        package_root = temp / "package"
        build_bin = (
            package_root
            / "ui"
            / "src-tauri"
            / "target"
            / "release"
            / service.UI_BIN_NAME
        )
        build_bin.parent.mkdir(parents=True)
        build_bin.write_bytes(b"x")
        queried = []

        def which(name):
            queried.append(name)
            return path_bin

        self.assertEqual(
            service.resolve_ui_binary(
                package_root=package_root,
                env={"ONTOPUNK_UI_BIN": str(env_bin)},
                which=which,
            ),
            str(env_bin),
        )
        self.assertEqual(queried, [])
        self.assertEqual(
            service.resolve_ui_binary(
                package_root=package_root,
                env={"ONTOPUNK_UI_BIN": str(temp / "missing-desktop")},
                which=which,
            ),
            path_bin,
        )
        self.assertEqual(queried, ["ontopunk-desktop"])
        self.assertEqual(
            service.resolve_ui_binary(
                package_root=package_root,
                env={},
                which=lambda name: None,
            ),
            str(build_bin),
        )
        self.assertIsNone(
            service.resolve_ui_binary(
                package_root=temp / "empty-package-root",
                env={},
                which=lambda name: None,
            )
        )

    def test_resolve_ui_binary_prefers_installed_windows_app(self):
        temp = Path(support.make_temp_dir(self))
        package_root = temp / "package"
        build_bin = (
            package_root
            / "ui"
            / "src-tauri"
            / "target"
            / "release"
            / service.UI_BIN_NAME
        )
        build_bin.parent.mkdir(parents=True)
        build_bin.write_bytes(b"x")
        local_appdata = temp / "localappdata"
        installed_bin = local_appdata / "ontopunk" / service.UI_BIN_NAME
        installed_bin.parent.mkdir(parents=True)
        installed_bin.write_bytes(b"x")
        env_bin = temp / "env-desktop"
        env_bin.write_bytes(b"x")
        path_bin = str(temp / "path-desktop")
        with mock.patch.object(service, "UI_IS_WINDOWS", True):
            self.assertEqual(
                service.resolve_ui_binary(
                    package_root=package_root,
                    env={
                        "ONTOPUNK_UI_BIN": str(env_bin),
                        "LOCALAPPDATA": str(local_appdata),
                    },
                    which=lambda name: path_bin,
                ),
                str(env_bin),
            )
            self.assertEqual(
                service.resolve_ui_binary(
                    package_root=package_root,
                    env={"LOCALAPPDATA": str(local_appdata)},
                    which=lambda name: path_bin,
                ),
                path_bin,
            )
            self.assertEqual(
                service.resolve_ui_binary(
                    package_root=package_root,
                    env={"LOCALAPPDATA": str(local_appdata)},
                    which=lambda name: None,
                ),
                str(installed_bin),
            )

    def test_resolve_ui_binary_installed_requires_localappdata(self):
        temp = Path(support.make_temp_dir(self))
        package_root = temp / "package"
        build_bin = (
            package_root
            / "ui"
            / "src-tauri"
            / "target"
            / "release"
            / service.UI_BIN_NAME
        )
        build_bin.parent.mkdir(parents=True)
        build_bin.write_bytes(b"x")
        local_appdata = temp / "localappdata"
        installed_bin = local_appdata / "ontopunk" / service.UI_BIN_NAME
        installed_bin.parent.mkdir(parents=True)
        installed_bin.write_bytes(b"x")
        missing_local = temp / "no-localappdata"
        missing_local.mkdir()
        with mock.patch.object(service, "UI_IS_WINDOWS", True):
            for env in (
                {},
                {"LOCALAPPDATA": ""},
                {"LOCALAPPDATA": str(missing_local)},
            ):
                with self.subTest(env=env):
                    self.assertEqual(
                        service.resolve_ui_binary(
                            package_root=package_root,
                            env=env,
                            which=lambda name: None,
                        ),
                        str(build_bin),
                    )
            self.assertEqual(
                service._installed_ui_binary(
                    {"LOCALAPPDATA": str(local_appdata)}
                ),
                str(installed_bin),
            )
            self.assertIsNone(service._installed_ui_binary({}))
            self.assertIsNone(service._installed_ui_binary({"LOCALAPPDATA": ""}))

    def test_resolve_ui_binary_installed_step_is_windows_only(self):
        temp = Path(support.make_temp_dir(self))
        package_root = temp / "package"
        build_bin = (
            package_root
            / "ui"
            / "src-tauri"
            / "target"
            / "release"
            / service.UI_BIN_NAME
        )
        build_bin.parent.mkdir(parents=True)
        build_bin.write_bytes(b"x")
        local_appdata = temp / "localappdata"
        installed_bin = local_appdata / "ontopunk" / service.UI_BIN_NAME
        installed_bin.parent.mkdir(parents=True)
        installed_bin.write_bytes(b"x")
        with mock.patch.object(service, "UI_IS_WINDOWS", False):
            self.assertEqual(
                service.resolve_ui_binary(
                    package_root=package_root,
                    env={"LOCALAPPDATA": str(local_appdata)},
                    which=lambda name: None,
                ),
                str(build_bin),
            )
            self.assertIsNone(
                service._installed_ui_binary(
                    {"LOCALAPPDATA": str(local_appdata)}
                )
            )


class ExamplesMiniCliTests(unittest.TestCase):
    def test_read_commands_and_json(self):
        repo = support.copy_examples_mini(self)
        before = support.snapshot_tree(repo)

        check = support.run_cli(["check"], repo)
        self.assertEqual(check.code, 0)
        self.assertEqual(check.err, "")
        self.assertEqual(
            check.out, "check ok\nno lint findings, no info\n"
        )
        assert_no_cr(self, check.out)

        check_json = support.run_cli(["check", "--json"], repo)
        self.assertEqual(check_json.code, 0)
        self.assertEqual(check_json.err, "")
        self.assertEqual(json.loads(check_json.out), service.check(repo))
        self.assertEqual(json.loads(check_json.out)["schema"], "ontopunk.check/2")

        inbox = support.run_cli(["inbox"], repo)
        self.assertEqual(inbox.code, 0)
        self.assertEqual(inbox.err, "")
        self.assertIn("inbox: 1 (proposals 0, needs review 0, new pages 1)", inbox.out)
        self.assertIn("new pages:", inbox.out)
        self.assertIn("billing/notes", inbox.out)
        inbox_json = support.run_cli(["inbox", "--json"], repo)
        self.assertEqual(inbox_json.code, 0)
        self.assertEqual(inbox_json.err, "")
        self.assertEqual(json.loads(inbox_json.out), service.inbox(repo))
        self.assertEqual(json.loads(inbox_json.out)["schema"], "ontopunk.inbox/1")

        domains = support.run_cli(["domain"], repo)
        self.assertEqual(domains.code, 0)
        self.assertEqual(domains.err, "")
        self.assertEqual(
            domains.out,
            "domains: 1\n"
            "pages 2 (fresh 1, needs-review 0, stale 0, draft 1)\n"
            "billing | steward: billing-team | scope: Refunds and ledger posting. | "
            "pages 2 (fresh 1, needs-review 0, stale 0, draft 1)\n"
            "lint: clean\n",
        )
        listed = support.run_cli(["domain", "list"], repo)
        self.assertEqual(listed.out, domains.out)
        self.assertEqual(listed.err, "")
        expected_domains = service.domain_list(repo)
        for args in (
            ["domain", "--json"],
            ["domain", "list", "--json"],
            ["domain", "--json", "list"],
        ):
            with self.subTest(args=args):
                result = support.run_cli(args, repo)
                self.assertEqual(result.code, 0)
                self.assertEqual(result.err, "")
                self.assertEqual(json.loads(result.out), expected_domains)
                self.assertEqual(
                    json.loads(result.out)["schema"], "ontopunk.domains/1"
                )

        show = support.run_cli(["domain", "show", "billing"], repo)
        self.assertEqual(show.code, 0)
        self.assertEqual(show.err, "")
        self.assertEqual(
            show.out,
            "domain: billing\n"
            "steward: billing-team\n"
            "scope: Refunds and ledger posting.\n"
            "pages 2 (fresh 1, needs-review 0, stale 0, draft 1)\n"
            "billing/notes | draft | draft | Refund retry policy | "
            "memory/billing/notes.md\n"
            "billing/refunds | certified | fresh | Refund lifecycle | "
            "memory/billing/refunds.md\n"
            "lint: clean\n",
        )
        for args in (
            ["domain", "show", "billing", "--json"],
            ["domain", "--json", "show", "billing"],
        ):
            with self.subTest(args=args):
                result = support.run_cli(args, repo)
                self.assertEqual(result.code, 0)
                self.assertEqual(result.err, "")
                self.assertEqual(
                    json.loads(result.out), service.domain_detail(repo, "billing")
                )

        review = support.run_cli(["review"], repo)
        self.assertEqual(review.code, 0)
        self.assertEqual(review.err, "")
        self.assertEqual(
            review.out,
            "memory: pages 2 (fresh 1, needs-review 0, stale 0, draft 1)\n"
            "domains: 1\n"
            "  billing | steward: billing-team | scope: Refunds and ledger posting. | "
            "pages 2 (fresh 1, needs-review 0, stale 0, draft 1)\n"
            "pages by state:\n"
            "  fresh | billing/refunds | Refund lifecycle | status: certified | "
            "owner: billing-team | memory/billing/refunds.md\n"
            "  needs-review: none\n"
            "  stale: none\n"
            "  draft | billing/notes | Refund retry policy | status: draft | "
            "owner: billing-team | memory/billing/notes.md\n"
            "pending candidates: 0 (notes 0, snippets 0)\n"
            "lint: clean\n",
        )
        review_json = support.run_cli(["review", "--json"], repo)
        self.assertEqual(review_json.code, 0)
        self.assertEqual(review_json.err, "")
        self.assertEqual(json.loads(review_json.out), service.review(repo))
        self.assertEqual(json.loads(review_json.out)["schema"], "ontopunk.review/1")

        self.assertEqual(support.snapshot_tree(repo), before)

    def test_unknown_domain_errors(self):
        text = support.run_cli(["domain", "show", "nope"], MINI)
        self.assertEqual(text.code, 2)
        self.assertEqual(text.out, "")
        self.assertEqual(text.err, "onto: unknown domain: nope\n")
        as_json = support.run_cli(["domain", "show", "nope", "--json"], MINI)
        self.assertEqual(as_json.code, 2)
        self.assertEqual(
            json.loads(as_json.out),
            {
                "schema": "ontopunk.error/1",
                "category": "cannot-judge",
                "message": "unknown domain: nope",
                "exit_code": 2,
            },
        )
        self.assertEqual(as_json.err, "onto: unknown domain: nope\n")
        invalid = support.run_cli(["domain", "show", "Bad"], MINI)
        self.assertEqual(invalid.code, 2)
        self.assertEqual(invalid.out, "")
        self.assertEqual(invalid.err, "onto: unknown domain: Bad\n")


class MissingMemoryTests(unittest.TestCase):
    def test_all_commands_exit_2_without_memory(self):
        root = support.make_temp_dir(self)
        message = "onto: memory/ not found (run onto init)\n"
        for args in (
            ["review"],
            ["inbox"],
            ["domain"],
            ["domain", "list"],
            ["domain", "show", "billing"],
            ["check"],
            ["learn"],
        ):
            with self.subTest(args=args):
                result = support.run_cli(args, root)
                self.assertEqual(result.code, 2)
                self.assertEqual(result.out, "")
                self.assertEqual(result.err, message)
        envelope = {
            "schema": "ontopunk.error/1",
            "category": "cannot-judge",
            "message": "memory/ not found (run onto init)",
            "exit_code": 2,
        }
        for args in (
            ["review", "--json"],
            ["inbox", "--json"],
            ["domain", "--json"],
            ["domain", "list", "--json"],
            ["domain", "show", "billing", "--json"],
            ["check", "--json"],
            ["learn", "--json"],
        ):
            with self.subTest(args=args):
                result = support.run_cli(args, root)
                self.assertEqual(result.code, 2)
                self.assertEqual(json.loads(result.out), envelope)
                self.assertEqual(result.err, message)


class InitCliTests(unittest.TestCase):
    def test_init_flow(self):
        root = support.make_temp_dir(self)
        first = support.run_cli(["init"], root)
        self.assertEqual(first.code, 0)
        self.assertEqual(first.err, "")
        self.assertEqual(
            first.out,
            "created memory/\n"
            "created memory/README.md\n"
            "created .onto/\n"
            "created .gitignore\n",
        )
        self.assertTrue(os.path.isdir(os.path.join(root, "memory")))
        self.assertTrue(os.path.isdir(os.path.join(root, ".onto")))
        with open(os.path.join(root, ".gitignore"), "rb") as handle:
            self.assertEqual(handle.read(), b".onto/\n")
        with open(os.path.join(root, "memory", "README.md"), "rb") as handle:
            self.assertEqual(handle.read(), store.MEMORY_README.encode("utf-8"))

        second = support.run_cli(["init"], root)
        self.assertEqual(second.code, 0)
        self.assertEqual(second.err, "")
        self.assertEqual(
            second.out,
            "existing memory/\n"
            "existing memory/README.md\n"
            "existing .onto/\n"
            ".gitignore already ignores .onto/\n",
        )

        with_domain = support.run_cli(["init", "--domain", "billing"], root)
        self.assertEqual(with_domain.code, 0)
        self.assertEqual(with_domain.err, "")
        self.assertEqual(
            with_domain.out,
            "created memory/billing/\n"
            "existing memory/\n"
            "existing memory/README.md\n"
            "existing .onto/\n"
            ".gitignore already ignores .onto/\n",
        )
        domains = support.run_cli(["domain", "--json"], root)
        self.assertEqual(domains.code, 0)
        self.assertEqual(domains.err, "")
        self.assertEqual(
            json.loads(domains.out),
            {
                "schema": "ontopunk.domains/1",
                "counts": {
                    "pages": 0,
                    "fresh": 0,
                    "needs_review": 0,
                    "stale": 0,
                    "draft": 0,
                },
                "domains": [
                    {
                        "name": "billing",
                        "steward": None,
                        "scope": None,
                        "counts": {
                            "pages": 0,
                            "fresh": 0,
                            "needs_review": 0,
                            "stale": 0,
                            "draft": 0,
                        },
                    }
                ],
                "lint": [],
            },
        )
        review = support.run_cli(["review", "--json"], root)
        self.assertEqual(review.code, 0)
        self.assertEqual(json.loads(review.out)["counts"]["pages"], 0)
        check = support.run_cli(["check"], root)
        self.assertEqual(check.code, 0)
        self.assertEqual(check.out, "check ok\nno lint findings, no info\n")

    def test_init_json_envelope(self):
        root = support.make_temp_dir(self)
        result = support.run_cli(["init", "--json"], root)
        self.assertEqual(result.code, 0, msg=result.err)
        payload = json.loads(result.out)
        self.assertEqual(
            payload,
            {
                "schema": "ontopunk.init/1",
                "created": ["memory/", "memory/README.md", ".onto/"],
                "existing": [],
                "gitignore": "created",
                "domain": None,
            },
        )

    def test_init_invalid_domain_exit_2(self):
        root = support.make_temp_dir(self)
        result = support.run_cli(["init", "--domain", "Bad_Name"], root)
        self.assertEqual(result.code, 2)
        self.assertEqual(result.out, "")
        self.assertEqual(result.err, "onto: invalid domain name: Bad_Name\n")
        self.assertEqual(os.listdir(root), [])

    def test_init_updates_existing_gitignore(self):
        root = support.make_temp_dir(self)
        support.write_file(root, ".gitignore", "notes/")
        result = support.run_cli(["init"], root)
        self.assertEqual(result.code, 0)
        self.assertIn("updated .gitignore\n", result.out)
        with open(os.path.join(root, ".gitignore"), "rb") as handle:
            self.assertEqual(handle.read(), b"notes/\n.onto/\n")


class CheckExitTests(unittest.TestCase):
    def test_check_exit_1_text_and_json(self):
        root = support.make_rich_repo(self)
        before = support.snapshot_tree(root)
        text = support.run_cli(["check"], root)
        self.assertEqual(text.code, 1)
        self.assertEqual(
            text.out,
            "check failed\n"
            "lint:\n"
            "memory/billing/Bad.md:1: invalid page name: Bad\n"
            "info:\n"
            "  billing/changed needs-review\n"
            "    - anchor-changed src/changed.py#changed\n"
            "  billing/draft unresolved-anchor\n"
            "    - anchor-missing src/missing.py\n"
            "  billing/stale stale\n"
            "    - anchor-missing src/gone.py\n",
        )
        self.assertEqual(
            text.err, "onto: check failed: 1 lint error(s)\n"
        )
        as_json = support.run_cli(["check", "--json"], root)
        self.assertEqual(as_json.code, 1)
        payload = json.loads(as_json.out)
        self.assertEqual(payload, service.check(root))
        self.assertFalse(payload["ok"])
        self.assertEqual(len(payload["info"]), 3)
        self.assertEqual(len(payload["lint"]), 1)
        self.assertEqual(
            as_json.err, "onto: check failed: 1 lint error(s)\n"
        )
        assert_no_cr(self, text.out + text.err + as_json.out + as_json.err)
        self.assertEqual(support.snapshot_tree(root), before)

    def test_check_lint_only_exit_1(self):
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
        text = support.run_cli(["check"], root)
        self.assertEqual(text.code, 1)
        self.assertEqual(
            text.out,
            "check failed\n"
            "lint:\n"
            "memory/d/p.md:6: unknown key: color\n",
        )
        self.assertEqual(
            text.err, "onto: check failed: 1 lint error(s)\n"
        )
        as_json = support.run_cli(["check", "--json"], root)
        self.assertEqual(as_json.code, 1)
        payload = json.loads(as_json.out)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["info"], [])
        self.assertEqual(
            payload["lint"],
            [{"path": "memory/d/p.md", "line": 6, "message": "unknown key: color"}],
        )

    def test_check_draft_info_only_exits_0(self):
        root = support.make_temp_repo(
            self,
            {"memory/d/p.md": support.draft_page(anchor_texts=["src/missing.py"])},
        )
        text = support.run_cli(["check"], root)
        self.assertEqual(text.code, 0)
        self.assertEqual(text.err, "")
        self.assertEqual(
            text.out,
            "check ok\n"
            "info:\n"
            "  d/p unresolved-anchor\n"
            "    - anchor-missing src/missing.py\n",
        )
        as_json = support.run_cli(["check", "--json"], root)
        self.assertEqual(as_json.code, 0)
        self.assertEqual(as_json.err, "")
        payload = json.loads(as_json.out)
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


class SpecialAnchorPathTests(unittest.TestCase):
    def test_special_anchor_paths_are_stale_without_hanging(self):
        code = "def f():\n    return 1\n"
        files = {
            "src/a.py": code,
            "memory/d/fresh.md": support.certified_page(
                ["src/a.py#f"], {"src/a.py": code}, title="Fresh"
            ),
            "memory/d/dir.md": support.certified_page(
                ["src/pkg"], {}, title="Dir"
            ),
            "memory/d/wild.md": support.certified_page(
                ["src/a*b.py"], {}, title="Wild"
            ),
            "memory/d/dev.md": support.certified_page(
                ["con", "nul.py"], {}, title="Device"
            ),
        }
        root = support.make_temp_repo(self, files)
        os.makedirs(os.path.join(root, "src", "pkg"))
        result = support.run_cli(["check", "--json"], root)
        self.assertEqual(result.code, 0, msg=result.err)
        payload = json.loads(result.out)
        self.assertEqual(payload["schema"], "ontopunk.check/2")
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["lint"], [])
        self.assertEqual(
            payload["info"],
            [
                {
                    "page": "d/dev",
                    "rule": "stale",
                    "reasons": ["anchor-missing con", "anchor-missing nul.py"],
                },
                {
                    "page": "d/dir",
                    "rule": "stale",
                    "reasons": ["anchor-missing src/pkg"],
                },
                {
                    "page": "d/wild",
                    "rule": "stale",
                    "reasons": ["anchor-missing src/a*b.py"],
                },
            ],
        )
        review = support.run_cli(["review", "--json"], root)
        self.assertEqual(review.code, 0)
        review_payload = json.loads(review.out)
        self.assertEqual(
            [page["id"] for page in review_payload["by_state"]["stale"]],
            ["d/dev", "d/dir", "d/wild"],
        )
        self.assertEqual(
            [page["id"] for page in review_payload["by_state"]["fresh"]],
            ["d/fresh"],
        )


class DomainAndWorkingDirectoryTests(unittest.TestCase):
    def test_domain_on_empty_memory(self):
        root = support.make_temp_dir(self)
        os.makedirs(os.path.join(root, "memory"))
        result = support.run_cli(["domain"], root)
        self.assertEqual(result.code, 0)
        self.assertEqual(result.err, "")
        self.assertEqual(
            result.out,
            "domains: 0\n"
            "pages 0 (fresh 0, needs-review 0, stale 0, draft 0)\n"
            "no domains (run onto init --domain NAME)\n"
            "lint: clean\n",
        )
        as_json = support.run_cli(["domain", "--json"], root)
        self.assertEqual(as_json.code, 0)
        self.assertEqual(json.loads(as_json.out), service.domain_list(root))
        invalid = support.run_cli(["domain", "show", "Bad"], root)
        self.assertEqual(invalid.code, 2)
        self.assertEqual(invalid.out, "")
        self.assertEqual(invalid.err, "onto: unknown domain: Bad\n")

    def test_working_directory_independence_and_relative_paths(self):
        copy_dir = support.copy_examples_mini(self)
        result = support.run_cli(["check", "--json"], copy_dir)
        self.assertEqual(result.code, 0)
        self.assertEqual(result.err, "")
        self.assertTrue(json.loads(result.out)["ok"])
        self.assertNotIn(copy_dir, result.out)
        self.assertNotIn(str(support.ROOT), result.out)
        self.assertNotIn("\\", result.out)

        empty = support.make_temp_dir(self)
        version = support.run_cli(["--version"], empty)
        self.assertEqual(version.code, 0)
        self.assertEqual(version.out, "onto 2.1.0\n")
        missing = support.run_cli(["check"], empty)
        self.assertEqual(missing.code, 2)
        self.assertIn("memory/ not found", missing.err)

        rich = support.make_rich_repo(self)
        review = support.run_cli(["review", "--json"], rich)
        self.assertEqual(review.code, 0)
        self.assertEqual(review.err, "")
        self.assertNotIn(rich, review.out)
        self.assertNotIn(str(support.ROOT), review.out)
        self.assertIn('"path": "memory/billing/fresh.md"', review.out)
        self.assertNotIn("\\", review.out)

    def test_json_stdout_is_lf_single_object(self):
        for args in (
            ["review", "--json"],
            ["domain", "--json"],
            ["check", "--json"],
        ):
            with self.subTest(args=args):
                result = support.run_cli(args, MINI)
                self.assertEqual(result.code, 0)
                self.assertEqual(result.err, "")
                self.assertNotIn("\r", result.out)
                self.assertTrue(result.out.endswith("}\n"))
                self.assertTrue(result.out.startswith("{\n"))
                self.assertIsInstance(json.loads(result.out), dict)
        for args in (["review"], ["domain"], ["check"]):
            result = support.run_cli(args, MINI)
            self.assertNotIn("\r", result.out)
            self.assertEqual(result.err, "")


if __name__ == "__main__":
    unittest.main()
