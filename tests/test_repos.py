"""Tests for the user-level repository registry (repos.json), service and CLI."""

from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest import mock

import support

from ontopunk.cli import main as cli_main
from ontopunk.core import model, repos, service


def fake_os(name):
    return types.SimpleNamespace(name=name, path=os.path, environ=os.environ)


def config_env(testcase):
    return {repos.CONFIG_DIR_ENV: support.make_temp_dir(testcase)}


def registry_file(env):
    return repos.registry_path(env)


def write_registry(env, content):
    target = registry_file(env)
    target.parent.mkdir(parents=True, exist_ok=True)
    data = content if isinstance(content, bytes) else content.encode("utf-8")
    target.write_bytes(data)
    return target


def normalized(path):
    return os.path.realpath(os.path.abspath(path))


def spawn_cli(args, cwd, env):
    proc_env = os.environ.copy()
    existing = proc_env.get("PYTHONPATH")
    proc_env["PYTHONPATH"] = str(support.ROOT) + (
        os.pathsep + existing if existing else ""
    )
    proc_env["PYTHONDONTWRITEBYTECODE"] = "1"
    proc_env.pop("PYTHONIOENCODING", None)
    proc_env[repos.CONFIG_DIR_ENV] = env[repos.CONFIG_DIR_ENV]
    return subprocess.Popen(
        [sys.executable, "-m", "ontopunk"] + list(args),
        cwd=str(cwd),
        env=proc_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )


def wait_cli(proc):
    out, err = proc.communicate(timeout=60)
    return (
        proc.returncode,
        out.decode("utf-8", "replace"),
        err.decode("utf-8", "replace"),
    )


class ConfigDirTests(unittest.TestCase):
    def test_override_env_wins(self):
        env = {
            repos.CONFIG_DIR_ENV: "/srv/override",
            "APPDATA": "/srv/appdata",
            "HOME": "/srv/home",
        }
        self.assertEqual(repos.config_dir(env), Path(os.path.abspath("/srv/override")))
        self.assertEqual(
            repos.registry_path(env),
            Path(os.path.abspath("/srv/override")) / repos.REGISTRY_FILE,
        )
        relative = os.path.join("relative-config", "nested")
        resolved = repos.config_dir({repos.CONFIG_DIR_ENV: "  " + relative + "  "})
        self.assertEqual(
            resolved, Path(os.path.abspath(os.path.expanduser(relative)))
        )
        self.assertTrue(resolved.is_absolute())
        expanded = repos.config_dir({repos.CONFIG_DIR_ENV: "~/onto-registry"})
        self.assertEqual(
            expanded,
            Path(os.path.abspath(os.path.expanduser("~/onto-registry"))),
        )
        self.assertTrue(expanded.is_absolute())

    def test_windows_branch(self):
        with mock.patch.object(repos, "os", fake_os("nt")):
            self.assertEqual(
                repos.config_dir({"APPDATA": "/srv/appdata"}),
                Path("/srv/appdata") / repos.APP_DIR_NAME,
            )
            self.assertEqual(
                repos.config_dir({"USERPROFILE": "/srv/profile"}),
                Path("/srv/profile") / "AppData" / "Roaming" / repos.APP_DIR_NAME,
            )
            self.assertEqual(
                repos.config_dir({}),
                Path.home() / "AppData" / "Roaming" / repos.APP_DIR_NAME,
            )

    def test_macos_branch(self):
        with mock.patch.object(repos, "os", fake_os("posix")), mock.patch.object(
            repos, "sys", types.SimpleNamespace(platform="darwin")
        ):
            self.assertEqual(
                repos.config_dir({"HOME": "/srv/machome"}),
                Path("/srv/machome")
                / "Library"
                / "Application Support"
                / repos.APP_DIR_NAME,
            )
            self.assertEqual(
                repos.config_dir({}),
                Path.home() / "Library" / "Application Support" / repos.APP_DIR_NAME,
            )

    def test_linux_branch(self):
        with mock.patch.object(repos, "os", fake_os("posix")), mock.patch.object(
            repos, "sys", types.SimpleNamespace(platform="linux")
        ):
            self.assertEqual(
                repos.config_dir({"HOME": "/srv/linhome"}),
                Path("/srv/linhome") / ".config" / repos.APP_DIR_NAME,
            )
            self.assertEqual(
                repos.config_dir(
                    {"HOME": "/srv/linhome", "XDG_CONFIG_HOME": "/srv/xdg"}
                ),
                Path("/srv/xdg") / repos.APP_DIR_NAME,
            )
            self.assertEqual(
                repos.config_dir({}),
                Path.home() / ".config" / repos.APP_DIR_NAME,
            )
            self.assertEqual(
                repos.config_dir(
                    {"HOME": "/srv/linhome", repos.CONFIG_DIR_ENV: "   "}
                ),
                Path("/srv/linhome") / ".config" / repos.APP_DIR_NAME,
            )


class RegistryFileTests(unittest.TestCase):
    def test_missing_registry_is_empty_and_remove_is_noop(self):
        env = config_env(self)
        self.assertEqual(repos.REPO_STATES, ("ready", "missing", "uninitialized"))
        self.assertEqual(repos.list_repos(env), ([], None))
        outcome = repos.unregister("/srv/never/there", env=env)
        self.assertEqual(
            outcome, {"path": normalized("/srv/never/there"), "changed": False}
        )
        self.assertFalse(registry_file(env).exists())

    def test_register_writes_canonical_bytes_and_is_idempotent(self):
        env = config_env(self)
        parent = support.make_temp_dir(self)
        beta = os.path.join(parent, "beta")
        alpha = os.path.join(parent, "alpha")
        os.mkdir(beta)
        os.mkdir(alpha)
        first = repos.register(beta, env=env)
        self.assertEqual(first, {"path": normalized(beta), "changed": True})
        second = repos.register(alpha + os.sep, env=env)
        self.assertEqual(second, {"path": normalized(alpha), "changed": True})
        expected_paths = sorted(
            [normalized(alpha), normalized(beta)], key=os.path.normcase
        )
        document = {
            "format": repos.REGISTRY_FORMAT,
            "repos": [{"path": path} for path in expected_paths],
        }
        data = registry_file(env).read_bytes()
        self.assertEqual(
            data,
            (json.dumps(document, ensure_ascii=True, indent=2) + "\n").encode("utf-8"),
        )
        self.assertNotIn(b"\r", data)
        self.assertTrue(data.endswith(b"\n"))
        again = repos.register(beta, env=env)
        self.assertEqual(again, {"path": normalized(beta), "changed": False})
        self.assertEqual(registry_file(env).read_bytes(), data)
        entries, warning = repos.list_repos(env)
        self.assertIsNone(warning)
        self.assertEqual([entry["path"] for entry in entries], expected_paths)
        self.assertEqual(
            [entry["name"] for entry in entries],
            [os.path.basename(path) for path in expected_paths],
        )
        self.assertEqual(
            [entry["state"] for entry in entries],
            ["uninitialized", "uninitialized"],
        )

    def test_relative_path_normalizes_to_real_path(self):
        env = config_env(self)
        parent = support.make_temp_dir(self)
        repo = os.path.join(parent, "repo")
        os.mkdir(repo)
        relative = os.path.relpath(repo, parent)
        previous = os.getcwd()
        os.chdir(parent)
        try:
            outcome = repos.register(relative, env=env)
        finally:
            os.chdir(previous)
        self.assertEqual(outcome, {"path": normalized(repo), "changed": True})
        absolute = repos.register(repo, env=env)
        self.assertEqual(absolute, {"path": normalized(repo), "changed": False})

    def test_dedupe_is_case_insensitive_on_windows(self):
        if os.name != "nt":
            self.skipTest("Windows normcase dedupe")
        env = config_env(self)
        parent = support.make_temp_dir(self)
        upper = os.path.join(parent, "Repo")
        lower = os.path.join(parent, "repo")
        with mock.patch.object(repos, "normalize_path", side_effect=lambda raw: raw):
            first = repos.register(upper, env=env)
            second = repos.register(lower, env=env)
        self.assertEqual(first, {"path": upper, "changed": True})
        self.assertEqual(second, {"path": upper, "changed": False})
        entries, warning = repos.list_repos(env)
        self.assertIsNone(warning)
        self.assertEqual([entry["path"] for entry in entries], [upper])

    def test_register_dereferences_symlinks_when_available(self):
        env = config_env(self)
        parent = support.make_temp_dir(self)
        real = os.path.join(parent, "real")
        os.mkdir(real)
        link = os.path.join(parent, "link")
        try:
            os.symlink(real, link, target_is_directory=True)
        except (AttributeError, NotImplementedError, OSError):
            self.skipTest("cannot create symlinks here")
        outcome = repos.register(link, env=env)
        self.assertEqual(outcome, {"path": normalized(real), "changed": True})
        self.assertEqual(
            repos.register(real, env=env),
            {"path": normalized(real), "changed": False},
        )

    def test_states_and_entries_order(self):
        env = config_env(self)
        parent = support.make_temp_dir(self)
        ready = os.path.join(parent, "ready-repo")
        os.makedirs(os.path.join(ready, "memory"))
        uninit = os.path.join(parent, "uninit-repo")
        os.mkdir(uninit)
        missing = os.path.join(parent, "missing-repo")
        os.mkdir(missing)
        for path in (ready, uninit, missing):
            repos.register(path, env=env)
        os.rmdir(missing)
        entries, warning = repos.list_repos(env)
        self.assertIsNone(warning)
        by_path = {entry["path"]: entry for entry in entries}
        self.assertEqual(
            by_path[normalized(ready)],
            {"path": normalized(ready), "name": "ready-repo", "state": "ready"},
        )
        self.assertEqual(
            by_path[normalized(uninit)],
            {"path": normalized(uninit), "name": "uninit-repo", "state": "uninitialized"},
        )
        self.assertEqual(
            by_path[normalized(missing)],
            {"path": normalized(missing), "name": "missing-repo", "state": "missing"},
        )
        self.assertEqual(
            [entry["path"] for entry in entries],
            sorted(by_path, key=os.path.normcase),
        )
        self.assertEqual(repos.repo_state(normalized(ready)), "ready")
        self.assertEqual(repos.repo_state(normalized(uninit)), "uninitialized")
        self.assertEqual(repos.repo_state(normalized(missing)), "missing")

    def test_parse_dedupes_and_sorts(self):
        env = config_env(self)
        parent = support.make_temp_dir(self)
        first = normalized(os.path.join(parent, "b"))
        second = normalized(os.path.join(parent, "a"))
        write_registry(
            env,
            json.dumps(
                {
                    "format": 1,
                    "repos": [{"path": first}, {"path": second}, {"path": first}],
                }
            ),
        )
        entries, warning = repos.list_repos(env)
        self.assertIsNone(warning)
        self.assertEqual(
            [entry["path"] for entry in entries],
            sorted([first, second], key=os.path.normcase),
        )

    def test_registry_is_ascii_escaped_utf8(self):
        env = config_env(self)
        parent = support.make_temp_dir(self)
        name = "caf\u00e9"
        repo = os.path.join(parent, name)
        os.mkdir(repo)
        repos.register(repo, env=env)
        data = registry_file(env).read_bytes()
        self.assertNotIn(name.encode("utf-8"), data)
        self.assertIn(b"\\u00e9", data)
        entries, warning = repos.list_repos(env)
        self.assertIsNone(warning)
        self.assertEqual(entries[0]["path"], normalized(repo))
        self.assertEqual(entries[0]["name"], name)

    def test_corrupt_registry_is_tolerant_on_list(self):
        parent = support.make_temp_dir(self)
        absolute_missing = os.path.join(parent, "repo")
        cases = [
            b"\xff\xfe",
            "{",
            "[]",
            json.dumps({"format": 2, "repos": []}),
            json.dumps({"format": "1", "repos": []}),
            json.dumps({"format": True, "repos": []}),
            json.dumps({"format": 1}),
            json.dumps({"format": 1, "repos": {}}),
            json.dumps({"format": 1, "repos": ["x"]}),
            json.dumps({"format": 1, "repos": [{"name": "x"}]}),
            json.dumps({"format": 1, "repos": [{"path": ""}]}),
            json.dumps({"format": 1, "repos": [{"path": 5}]}),
            json.dumps({"format": 1, "repos": [{"path": "relative/path"}]}),
            json.dumps({"format": 1, "repos": [{"path": absolute_missing + "\n"}]}),
            json.dumps({"format": 1, "repos": [{"path": absolute_missing + "\t"}]}),
        ]
        for content in cases:
            with self.subTest(content=content):
                env = config_env(self)
                write_registry(env, content)
                self.assertEqual(repos.list_repos(env), ([], repos.CORRUPT_WARNING))

    def test_corrupt_registry_is_strict_on_write(self):
        parent = support.make_temp_dir(self)
        target = os.path.join(parent, "repo")
        cases = [
            ("{", "invalid JSON"),
            ("[]", "not a JSON object"),
            (json.dumps({"format": 2, "repos": []}), "format is not 1"),
            (json.dumps({"format": "1", "repos": []}), "format is not 1"),
            (json.dumps({"format": True, "repos": []}), "format is not 1"),
            (json.dumps({"format": 1, "repos": {}}), "repos is not a list"),
            (json.dumps({"format": 1, "repos": [{}]}), "entry has no valid path"),
            (
                json.dumps({"format": 1, "repos": [{"path": ""}]}),
                "entry has no valid path",
            ),
            (
                json.dumps({"format": 1, "repos": [{"path": "relative/path"}]}),
                "path is not absolute",
            ),
            (
                json.dumps({"format": 1, "repos": [{"path": target + "\n"}]}),
                "entry has no valid path",
            ),
        ]
        for content, detail in cases:
            with self.subTest(detail=detail):
                env = config_env(self)
                write_registry(env, content)
                for call in (
                    lambda: repos.register(target, env=env),
                    lambda: repos.unregister(target, env=env),
                ):
                    with self.assertRaises(model.OntoError) as raised:
                        call()
                    self.assertEqual(raised.exception.category, "cannot-judge")
                    self.assertEqual(raised.exception.exit_code, 2)
                    self.assertEqual(
                        raised.exception.message,
                        "invalid repos.json: " + detail,
                    )
                self.assertEqual(
                    registry_file(env).read_text(encoding="utf-8"), content
                )
        env = config_env(self)
        write_registry(env, b"\xff\xfe")
        with self.assertRaises(model.OntoError) as raised:
            repos.register(target, env=env)
        self.assertEqual(raised.exception.message, "invalid repos.json: not UTF-8")

    def test_unique_temp_files_and_cleanup(self):
        env = config_env(self)
        parent = support.make_temp_dir(self)
        first = os.path.join(parent, "first")
        second = os.path.join(parent, "second")
        os.mkdir(first)
        os.mkdir(second)
        names = []
        real_mkstemp = tempfile.mkstemp

        def recording_mkstemp(*args, **kwargs):
            fd, name = real_mkstemp(*args, **kwargs)
            names.append(name)
            return fd, name

        with mock.patch.object(
            repos.tempfile, "mkstemp", side_effect=recording_mkstemp
        ):
            repos.register(first, env=env)
            repos.register(second, env=env)
        self.assertEqual(len(names), 2)
        self.assertNotEqual(names[0], names[1])
        config = registry_file(env).parent
        for name in names:
            self.assertFalse(os.path.exists(name))
            self.assertEqual(os.path.dirname(name), str(config))
        self.assertEqual(os.listdir(str(config)), [repos.REGISTRY_FILE])
        before = registry_file(env).read_bytes()
        third = os.path.join(parent, "third")
        os.mkdir(third)
        with mock.patch.object(
            repos.os, "replace", side_effect=OSError(13, "denied")
        ):
            with self.assertRaises(model.OntoError) as raised:
                repos.register(third, env=env)
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(raised.exception.message, "cannot write repos.json: denied")
        self.assertEqual(os.listdir(str(config)), [repos.REGISTRY_FILE])
        self.assertEqual(registry_file(env).read_bytes(), before)
        self.assertEqual(
            len([name for name in os.listdir(str(config)) if name.endswith(".tmp")]),
            0,
        )

    def test_lock_timeout_and_stale_lock_recovery(self):
        env = config_env(self)
        target = registry_file(env)
        target.parent.mkdir(parents=True, exist_ok=True)
        lock = target.with_name(repos.LOCK_FILE)
        lock.write_text("other\n", encoding="ascii")
        with mock.patch.object(repos, "LOCK_TIMEOUT", 0.08), mock.patch.object(
            repos, "LOCK_RETRY", 0.01
        ):
            for call in (
                lambda: repos.register("/srv/locked", env=env),
                lambda: repos.unregister("/srv/locked", env=env),
            ):
                with self.assertRaises(model.OntoError) as raised:
                    call()
                self.assertEqual(raised.exception.category, "cannot-judge")
                self.assertEqual(raised.exception.exit_code, 2)
                self.assertEqual(
                    raised.exception.message, "cannot lock repos.json: timed out"
                )
        self.assertTrue(lock.is_file())
        self.assertEqual(lock.read_text(encoding="ascii"), "other\n")
        self.assertFalse(target.exists())
        old = time.time() - repos.LOCK_STALE_SECONDS - 10
        os.utime(str(lock), (old, old))
        outcome = repos.register("/srv/stale", env=env)
        self.assertTrue(outcome["changed"])
        self.assertFalse(lock.exists())
        entries, warning = repos.list_repos(env)
        self.assertIsNone(warning)
        self.assertEqual(
            [entry["path"] for entry in entries], [normalized("/srv/stale")]
        )
        cli_env = config_env(self)
        cli_dir = repos.registry_path(cli_env).parent
        cli_dir.mkdir(parents=True, exist_ok=True)
        (cli_dir / repos.LOCK_FILE).write_text("other\n", encoding="ascii")
        root = support.make_temp_dir(self)
        previous = os.getcwd()
        os.chdir(root)
        try:
            with mock.patch.dict(
                os.environ, {repos.CONFIG_DIR_ENV: cli_dir.as_posix()}
            ):
                with mock.patch.object(repos, "LOCK_TIMEOUT", 0.05), mock.patch.object(
                    repos, "LOCK_RETRY", 0.01
                ):
                    stdout = io.StringIO()
                    stderr = io.StringIO()
                    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(
                        stderr
                    ):
                        code = cli_main.main(["init"])
                    self.assertEqual(code, 0)
                    self.assertIn("created memory/\n", stdout.getvalue())
                    self.assertEqual(
                        stderr.getvalue(),
                        "onto: warning: cannot lock repos.json: timed out\n",
                    )
                    self.assertTrue(os.path.isdir(os.path.join(root, "memory")))
                    stdout = io.StringIO()
                    stderr = io.StringIO()
                    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(
                        stderr
                    ):
                        code = cli_main.main(["repos", "add", root])
                    self.assertEqual(code, 2)
                    self.assertEqual(stdout.getvalue(), "")
                    self.assertEqual(
                        stderr.getvalue(),
                        "onto: cannot lock repos.json: timed out\n",
                    )
        finally:
            os.chdir(previous)

    def test_concurrent_init_registers_all_repositories(self):
        config = support.make_temp_dir(self)
        env = {repos.CONFIG_DIR_ENV: config}
        roots = [support.make_temp_dir(self) for _ in range(8)]
        procs = [spawn_cli(["init"], root, env) for root in roots]
        results = [wait_cli(proc) for proc in procs]
        for root, (code, out, err) in zip(roots, results):
            self.assertEqual(code, 0, msg="%s: %s" % (root, err))
            self.assertEqual(err, "")
            self.assertIn("created memory/\n", out)
        entries, warning = repos.list_repos(env)
        self.assertIsNone(warning)
        self.assertEqual(len(entries), 8)
        self.assertEqual(
            {entry["path"] for entry in entries},
            {normalized(root) for root in roots},
        )
        self.assertTrue(all(entry["state"] == "ready" for entry in entries))
        document = json.loads(registry_file(env).read_bytes().decode("utf-8"))
        self.assertEqual(document["format"], 1)
        self.assertEqual(len(document["repos"]), 8)
        self.assertEqual(sorted(os.listdir(config)), [repos.REGISTRY_FILE])

    def test_concurrent_add_remove_preserves_entries(self):
        config = support.make_temp_dir(self)
        env = {repos.CONFIG_DIR_ENV: config}
        parent = support.make_temp_dir(self)
        seed = os.path.join(parent, "seed")
        os.makedirs(os.path.join(seed, "memory"))
        self.assertTrue(repos.register(seed, env=env)["changed"])
        repos_to_add = []
        for name in ("alpha", "beta", "gamma", "delta"):
            path = os.path.join(parent, name)
            os.makedirs(os.path.join(path, "memory"))
            repos_to_add.append(path)
        procs = [spawn_cli(["repos", "add", path], parent, env) for path in repos_to_add]
        procs.append(spawn_cli(["repos", "add", "alpha"], parent, env))
        procs.append(spawn_cli(["repos", "remove", seed], parent, env))
        procs.append(spawn_cli(["repos", "remove", seed], parent, env))
        for code, out, err in (wait_cli(proc) for proc in procs):
            self.assertEqual(code, 0, msg="%s / %s" % (out, err))
            self.assertEqual(err, "")
        entries, warning = repos.list_repos(env)
        self.assertIsNone(warning)
        expected = sorted(
            (normalized(path) for path in repos_to_add), key=os.path.normcase
        )
        self.assertEqual([entry["path"] for entry in entries], expected)
        self.assertEqual(sorted(os.listdir(config)), [repos.REGISTRY_FILE])
        document = json.loads(registry_file(env).read_bytes().decode("utf-8"))
        self.assertEqual(len(document["repos"]), len(repos_to_add))

    def test_registry_path_as_directory(self):
        env = config_env(self)
        target = registry_file(env)
        target.mkdir(parents=True)
        entries, warning = repos.list_repos(env)
        self.assertEqual(entries, [])
        self.assertIsNotNone(warning)
        self.assertNotEqual(warning, repos.CORRUPT_WARNING)
        self.assertTrue(warning.startswith("cannot read repos.json:"))
        for call in (
            lambda: repos.register("/srv/repo", env=env),
            lambda: repos.unregister("/srv/repo", env=env),
        ):
            with self.assertRaises(model.OntoError) as raised:
                call()
            self.assertEqual(raised.exception.category, "cannot-judge")
            self.assertEqual(raised.exception.exit_code, 2)
            self.assertTrue(
                raised.exception.message.startswith("cannot read repos.json:")
            )


class ServiceReposTests(unittest.TestCase):
    def test_envelopes_and_validation(self):
        env = config_env(self)
        self.assertEqual(
            service.list_repos(env),
            {
                "schema": "ontopunk.repos/1",
                "counts": {"total": 0, "ready": 0, "missing": 0, "uninitialized": 0},
                "repos": [],
                "warning": None,
            },
        )
        root = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
        added = service.register_repo(root, env=env)
        self.assertEqual(
            added,
            {
                "schema": "ontopunk.repos_change/1",
                "action": "added",
                "path": normalized(root),
                "changed": True,
            },
        )
        again = service.register_repo(root, env=env)
        self.assertEqual(
            again,
            {
                "schema": "ontopunk.repos_change/1",
                "action": "added",
                "path": normalized(root),
                "changed": False,
            },
        )
        listed = service.list_repos(env)
        self.assertEqual(
            listed,
            {
                "schema": "ontopunk.repos/1",
                "counts": {"total": 1, "ready": 1, "missing": 0, "uninitialized": 0},
                "repos": [
                    {
                        "path": normalized(root),
                        "name": os.path.basename(root),
                        "state": "ready",
                    }
                ],
                "warning": None,
            },
        )
        removed = service.remove_repo(root, env=env)
        self.assertEqual(
            removed,
            {
                "schema": "ontopunk.repos_change/1",
                "action": "removed",
                "path": normalized(root),
                "changed": True,
            },
        )
        gone = service.remove_repo(root, env=env)
        self.assertEqual(
            gone,
            {
                "schema": "ontopunk.repos_change/1",
                "action": "removed",
                "path": normalized(root),
                "changed": False,
            },
        )

    def test_validation_and_missing_memory(self):
        env = config_env(self)
        root = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
        for bad in ("", "   "):
            for call in (
                lambda: service.register_repo(bad, env=env),
                lambda: service.remove_repo(bad, env=env),
            ):
                with self.assertRaises(model.OntoError) as raised:
                    call()
                self.assertEqual(raised.exception.category, "cannot-judge")
                self.assertEqual(raised.exception.exit_code, 2)
                self.assertEqual(raised.exception.message, "repository path is empty")
        for bad in (root + "\n", root + "\t"):
            for call in (
                lambda: service.register_repo(bad, env=env),
                lambda: service.remove_repo(bad, env=env),
            ):
                with self.assertRaises(model.OntoError) as raised:
                    call()
                self.assertEqual(raised.exception.category, "cannot-judge")
                self.assertEqual(raised.exception.exit_code, 2)
                self.assertEqual(
                    raised.exception.message,
                    "repository path contains control characters",
                )
        uninitialized = support.make_temp_dir(self)
        with self.assertRaises(model.OntoError) as raised:
            service.register_repo(uninitialized, env=env)
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(raised.exception.message, "memory/ not found (run onto init)")
        missing = os.path.join(support.make_temp_dir(self), "missing")
        with self.assertRaises(model.OntoError) as raised:
            service.register_repo(missing, env=env)
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertEqual(raised.exception.message, "project directory not found")

    def test_list_counts_states_and_warning(self):
        env = config_env(self)
        parent = support.make_temp_dir(self)
        ready = os.path.join(parent, "alpha")
        os.makedirs(os.path.join(ready, "memory"))
        uninit = os.path.join(parent, "beta")
        os.mkdir(uninit)
        gone = os.path.join(parent, "gamma")
        os.mkdir(gone)
        service.register_repo(ready, env=env)
        repos.register(uninit, env=env)
        repos.register(gone, env=env)
        os.rmdir(gone)
        listed = service.list_repos(env)
        self.assertEqual(
            listed["counts"],
            {"total": 3, "ready": 1, "missing": 1, "uninitialized": 1},
        )
        self.assertEqual(
            {entry["path"]: entry["state"] for entry in listed["repos"]},
            {
                normalized(ready): "ready",
                normalized(uninit): "uninitialized",
                normalized(gone): "missing",
            },
        )
        self.assertIsNone(listed["warning"])
        env2 = config_env(self)
        write_registry(env2, "not json")
        corrupt = service.list_repos(env2)
        self.assertEqual(corrupt["repos"], [])
        self.assertEqual(corrupt["warning"], repos.CORRUPT_WARNING)
        with self.assertRaises(model.OntoError) as raised:
            service.register_repo(ready, env=env2)
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertTrue(raised.exception.message.startswith("invalid repos.json:"))
        with self.assertRaises(model.OntoError) as raised:
            service.remove_repo(ready, env=env2)
        self.assertEqual(raised.exception.exit_code, 2)
        self.assertTrue(raised.exception.message.startswith("invalid repos.json:"))


class ReposCliTests(unittest.TestCase):
    def env(self):
        return {repos.CONFIG_DIR_ENV: support.make_temp_dir(self)}

    def test_empty_list_text_and_json(self):
        env = self.env()
        cwd = support.make_temp_dir(self)
        text = (
            "repos: 0 (ready 0, missing 0, uninitialized 0)\n"
            "no repositories registered (run onto init in a repository, or onto repos add PATH)\n"
        )
        for args in (["repos"], ["repos", "list"]):
            with self.subTest(args=args):
                result = support.run_cli(args, cwd, env=env)
                self.assertEqual(result.code, 0, msg=result.err)
                self.assertEqual(result.err, "")
                self.assertEqual(result.out, text)
                self.assertNotIn("\r", result.out)
        expected = {
            "schema": "ontopunk.repos/1",
            "counts": {"total": 0, "ready": 0, "missing": 0, "uninitialized": 0},
            "repos": [],
            "warning": None,
        }
        for args in (
            ["repos", "--json"],
            ["repos", "list", "--json"],
            ["repos", "--json", "list"],
        ):
            with self.subTest(args=args):
                result = support.run_cli(args, cwd, env=env)
                self.assertEqual(result.code, 0, msg=result.err)
                self.assertEqual(result.err, "")
                self.assertEqual(json.loads(result.out), expected)
                self.assertNotIn("\r", result.out)

    def test_init_registers_repository(self):
        env = self.env()
        root = support.make_temp_dir(self)
        first = support.run_cli(["init"], root, env=env)
        self.assertEqual(first.code, 0, msg=first.err)
        self.assertEqual(first.err, "")
        self.assertIn("created memory/\n", first.out)
        self.assertTrue(os.path.isdir(os.path.join(root, "memory")))
        listed = support.run_cli(["repos", "--json"], root, env=env)
        self.assertEqual(listed.code, 0)
        self.assertEqual(listed.err, "")
        payload = json.loads(listed.out)
        self.assertEqual(
            payload,
            {
                "schema": "ontopunk.repos/1",
                "counts": {"total": 1, "ready": 1, "missing": 0, "uninitialized": 0},
                "repos": [
                    {
                        "path": normalized(root),
                        "name": os.path.basename(root),
                        "state": "ready",
                    }
                ],
                "warning": None,
            },
        )
        second = support.run_cli(["init", "--json"], root, env=env)
        self.assertEqual(second.code, 0, msg=second.err)
        self.assertEqual(second.err, "")
        second_payload = json.loads(second.out)
        self.assertEqual(second_payload["schema"], "ontopunk.init/1")
        self.assertEqual(second_payload["created"], [])
        self.assertNotIn("repos", second_payload)
        listed_again = support.run_cli(["repos", "--json"], root, env=env)
        self.assertEqual(listed_again.code, 0)
        self.assertEqual(listed_again.err, "")
        self.assertEqual(json.loads(listed_again.out)["counts"]["total"], 1)

    def test_list_text_with_states(self):
        env = self.env()
        parent = support.make_temp_dir(self)
        ready = os.path.join(parent, "alpha")
        missing = os.path.join(parent, "beta")
        uninit = os.path.join(parent, "gamma")
        for path in (ready, missing, uninit):
            os.makedirs(os.path.join(path, "memory"))
            added = support.run_cli(["repos", "add", path], parent, env=env)
            self.assertEqual(added.code, 0, msg=added.err)
        shutil.rmtree(missing)
        os.rmdir(os.path.join(uninit, "memory"))
        result = support.run_cli(["repos"], parent, env=env)
        self.assertEqual(result.code, 0, msg=result.err)
        self.assertEqual(result.err, "")
        self.assertNotIn("\r", result.out)
        entries = [
            (normalized(ready), "  ready | alpha | " + normalized(ready)),
            (normalized(missing), "  missing | beta | " + normalized(missing)),
            (normalized(uninit), "  uninitialized | gamma | " + normalized(uninit)),
        ]
        entries.sort(key=lambda item: os.path.normcase(item[0]))
        self.assertEqual(
            result.out.splitlines(),
            ["repos: 3 (ready 1, missing 1, uninitialized 1)"]
            + [line for _path, line in entries],
        )

    def test_add_and_remove_text_and_json(self):
        env = self.env()
        parent = support.make_temp_dir(self)
        repo = os.path.join(parent, "repo")
        os.makedirs(os.path.join(repo, "memory"))
        uninitialized = os.path.join(parent, "uninit")
        os.mkdir(uninitialized)
        missing = os.path.join(parent, "missing")
        before = support.snapshot_tree(repo)
        added = support.run_cli(["repos", "add", repo], parent, env=env)
        self.assertEqual(added.code, 0, msg=added.err)
        self.assertEqual(added.err, "")
        self.assertEqual(added.out, "added %s\n" % normalized(repo))
        self.assertEqual(support.snapshot_tree(repo), before)
        again = support.run_cli(["repos", "add", repo], parent, env=env)
        self.assertEqual(again.code, 0, msg=again.err)
        self.assertEqual(again.err, "")
        self.assertEqual(again.out, "already registered %s\n" % normalized(repo))
        again_json = support.run_cli(["repos", "add", repo, "--json"], parent, env=env)
        self.assertEqual(again_json.code, 0, msg=again_json.err)
        self.assertEqual(again_json.err, "")
        self.assertEqual(
            json.loads(again_json.out),
            {
                "schema": "ontopunk.repos_change/1",
                "action": "added",
                "path": normalized(repo),
                "changed": False,
            },
        )
        removed = support.run_cli(["repos", "remove", repo], parent, env=env)
        self.assertEqual(removed.code, 0, msg=removed.err)
        self.assertEqual(removed.err, "")
        self.assertEqual(removed.out, "removed %s\n" % normalized(repo))
        removed_json = support.run_cli(["repos", "--json", "remove", repo], parent, env=env)
        self.assertEqual(removed_json.code, 0, msg=removed_json.err)
        self.assertEqual(removed_json.err, "")
        self.assertEqual(
            json.loads(removed_json.out),
            {
                "schema": "ontopunk.repos_change/1",
                "action": "removed",
                "path": normalized(repo),
                "changed": False,
            },
        )
        absent = support.run_cli(["repos", "remove", missing], parent, env=env)
        self.assertEqual(absent.code, 0, msg=absent.err)
        self.assertEqual(absent.err, "")
        self.assertEqual(absent.out, "not registered %s\n" % normalized(missing))
        relative = support.run_cli(["repos", "add", "repo"], parent, env=env)
        self.assertEqual(relative.code, 0, msg=relative.err)
        self.assertEqual(relative.err, "")
        self.assertEqual(relative.out, "added %s\n" % normalized(repo))
        bad = support.run_cli(["repos", "add", uninitialized], parent, env=env)
        self.assertEqual(bad.code, 2)
        self.assertEqual(bad.out, "")
        self.assertEqual(bad.err, "onto: memory/ not found (run onto init)\n")
        bad_json = support.run_cli(
            ["repos", "add", uninitialized, "--json"], parent, env=env
        )
        self.assertEqual(bad_json.code, 2)
        self.assertEqual(
            json.loads(bad_json.out),
            {
                "schema": "ontopunk.error/1",
                "category": "cannot-judge",
                "message": "memory/ not found (run onto init)",
                "exit_code": 2,
            },
        )
        self.assertEqual(bad_json.err, "onto: memory/ not found (run onto init)\n")
        bad_missing = support.run_cli(["repos", "add", missing], parent, env=env)
        self.assertEqual(bad_missing.code, 2)
        self.assertEqual(bad_missing.out, "")
        self.assertEqual(bad_missing.err, "onto: project directory not found\n")

    def test_init_keeps_exit_zero_when_registry_is_corrupt(self):
        env = self.env()
        write_registry(env, "{")
        root = support.make_temp_dir(self)
        result = support.run_cli(["init"], root, env=env)
        self.assertEqual(result.code, 0, msg=result.err)
        self.assertEqual(result.err, "onto: warning: invalid repos.json: invalid JSON\n")
        self.assertIn("created memory/\n", result.out)
        self.assertTrue(os.path.isdir(os.path.join(root, "memory")))
        self.assertTrue(os.path.isfile(os.path.join(root, "memory", "README.md")))
        with open(os.path.join(root, ".gitignore"), "rb") as handle:
            self.assertEqual(handle.read(), b".onto/\n")
        as_json = support.run_cli(["init", "--json"], root, env=env)
        self.assertEqual(as_json.code, 0, msg=as_json.err)
        self.assertEqual(
            as_json.err, "onto: warning: invalid repos.json: invalid JSON\n"
        )
        payload = json.loads(as_json.out)
        self.assertEqual(payload["schema"], "ontopunk.init/1")
        self.assertEqual(payload["created"], [])
        self.assertNotIn("repos", payload)

    def test_corrupt_registry_list_warns_and_writes_exit_2(self):
        env = self.env()
        write_registry(env, "not json")
        cwd = support.make_temp_dir(self)
        listing = support.run_cli(["repos"], cwd, env=env)
        self.assertEqual(listing.code, 0, msg=listing.err)
        self.assertEqual(
            listing.out,
            "repos: 0 (ready 0, missing 0, uninitialized 0)\n"
            "no repositories registered (run onto init in a repository, or onto repos add PATH)\n",
        )
        self.assertEqual(
            listing.err, "onto: warning: corrupt repos.json: treated as empty\n"
        )
        as_json = support.run_cli(["repos", "--json"], cwd, env=env)
        self.assertEqual(as_json.code, 0, msg=as_json.err)
        self.assertEqual(
            json.loads(as_json.out),
            {
                "schema": "ontopunk.repos/1",
                "counts": {"total": 0, "ready": 0, "missing": 0, "uninitialized": 0},
                "repos": [],
                "warning": repos.CORRUPT_WARNING,
            },
        )
        self.assertEqual(
            as_json.err, "onto: warning: corrupt repos.json: treated as empty\n"
        )
        repo = support.make_temp_repo(self, {"memory/README.md": "readme\n"})
        for args in (
            ["repos", "add", repo],
            ["repos", "add", repo, "--json"],
            ["repos", "remove", repo],
            ["repos", "remove", repo, "--json"],
        ):
            with self.subTest(args=args):
                result = support.run_cli(args, cwd, env=env)
                self.assertEqual(result.code, 2)
                if "--json" in args:
                    payload = json.loads(result.out)
                    self.assertEqual(
                        payload["schema"], "ontopunk.error/1"
                    )
                    self.assertEqual(payload["category"], "cannot-judge")
                    self.assertEqual(payload["exit_code"], 2)
                    self.assertTrue(
                        payload["message"].startswith("invalid repos.json:")
                    )
                else:
                    self.assertEqual(result.out, "")
                self.assertTrue(result.err.startswith("onto: invalid repos.json:"))


if __name__ == "__main__":
    unittest.main()
