"""Repository metadata tests: pyproject, ignore rules, CI workflow and docs."""

from __future__ import annotations

import json
import unittest

import support


class RootFileTests(unittest.TestCase):
    def read(self, rel):
        return (support.ROOT / rel).read_text(encoding="utf-8")

    def test_pyproject_metadata(self):
        text = self.read("pyproject.toml")
        for line in (
            'requires = ["setuptools>=61"]',
            'build-backend = "setuptools.build_meta"',
            'name = "ontopunk"',
            'version = "1.0.0"',
            'requires-python = ">=3.8"',
            "dependencies = []",
            'onto = "ontopunk.cli.main:main"',
            'authors = [{ name = "MardokHPC" }]',
            'license = { text = "MIT" }',
        ):
            self.assertIn(line, text)
        self.assertNotIn("readme", text)

    def test_package_version_and_entrypoint(self):
        import ontopunk
        from ontopunk.cli.main import main

        self.assertEqual(ontopunk.__version__, "1.0.0")
        self.assertTrue(callable(main))
        main_module = self.read("ontopunk/__main__.py")
        self.assertIn("from ontopunk.cli.main import main", main_module)
        self.assertIn("sys.exit(main())", main_module)
        init_text = self.read("ontopunk/__init__.py")
        self.assertIn('__version__ = "1.0.0"', init_text)

    def test_gitignore_entries(self):
        lines = [line.strip() for line in self.read(".gitignore").split("\n")]
        for entry in (
            "__pycache__/",
            "*.pyc",
            "*.pyo",
            "build/",
            "dist/",
            "*.egg-info/",
            ".venv/",
            ".onto/",
            ".env",
        ):
            self.assertIn(entry, lines)
        self.assertNotIn("memory/", lines)

    def test_gitattributes(self):
        self.assertEqual(self.read(".gitattributes"), "* text=auto eol=lf\n")

    def test_ci_workflow(self):
        text = self.read(".github/workflows/ci.yml")
        for needle in (
            "actions/checkout@v7",
            "actions/setup-python@v7",
            "cancel-in-progress: true",
            "ubuntu-latest",
            "windows-latest",
            "macos-latest",
            "ubuntu-22.04",
            'python-version: "3.12"',
            'python-version: "3.8"',
            "python -m compileall -q ontopunk tests",
            "python tests/check_repo.py",
            'python -m unittest discover -s tests -p "test_*.py"',
            "python tests/bench_gate.py",
            "python tests/bench_agent_score.py",
            "  ui:",
            "runs-on: ubuntu-22.04",
            "actions/setup-node@v7",
            'node-version: "26"',
            "rust-toolchain.toml",
            "rustup toolchain install",
            "libwebkit2gtk-4.1-dev",
            "build-essential",
            "libssl-dev",
            "libayatana-appindicator3-dev",
            "librsvg2-dev",
            "working-directory: ui",
            "npm ci",
            "npm run typecheck",
            "npm test",
            "npm run build",
            "cargo test --manifest-path src-tauri/Cargo.toml",
            "cargo check --manifest-path src-tauri/Cargo.toml",
            "npm run tauri build -- --no-bundle",
            "# ui-bundle (commented, cut from v1.0.0)",
            "#   windows-latest -> nsis, msi",
            "#   macos-latest -> app, dmg",
            "#   ubuntu-22.04 -> deb, rpm, appimage",
            "# No signing certificates, no notarization, no auto-update.",
            "# integration-e2e (not defined):",
        ):
            self.assertIn(needle, text)
        self.assertNotIn("secrets.", text)
        self.assertNotIn("password", text.lower())
        test_step = text.index('python -m unittest discover -s tests -p "test_*.py"')
        gate_step = text.index("python tests/bench_gate.py")
        score_step = text.index("python tests/bench_agent_score.py")
        self.assertLess(test_step, gate_step)
        self.assertLess(gate_step, score_step)

    def test_contracts_document(self):
        text = self.read("docs/contracts.md")
        for needle in (
            "ontopunk.review/1",
            "ontopunk.domains/1",
            "ontopunk.domain/1",
            "ontopunk.check/1",
            "ontopunk.note/1",
            "ontopunk.certify/1",
            "ontopunk.discard/1",
            "ontopunk.page/1",
            "ontopunk.candidates/1",
            "ontopunk.graph/1",
            "ontopunk.brief/1",
            "ontopunk.search/1",
            "ontopunk.feedback/1",
            "ontopunk.usage/1",
            "ontopunk.learn/1",
            "ontopunk.error/1",
            "init(root, domain=None)",
            "review(root)",
            "domain_list(root)",
            "domain_detail(root, name)",
            "check(root, staged=False)",
            "note(root, text, domain=None, page=None, anchors=(), sources=())",
            "certify_candidate(root, candidate_id, owner, domain=None, page=None, title=None, anchors=(), draft=False)",
            "certify_page(root, page_id, owner=None)",
            "demote_page(root, page_id)",
            "discard(root, candidate_id)",
            "page_detail(root, page_id)",
            "list_candidates(root, status=None)",
            "graph(root, domain=None)",
            "brief(root, task=None, domain=None, max_chars=6000)",
            "record_brief(root, ids)",
            "search(root, query, domain=None, status=None, kind=None, limit=20)",
            "feedback(root, target, kind)",
            "learn(root, history=200, include=(), exclude=())",
            "onto learn",
            "onto check --staged",
            "not a git repository",
            "docs/gate.md",
            "onto brief",
            "onto search --status",
            "onto feedback <target>",
            "onto page <domain/slug>",
            "onto candidates",
            "onto graph",
            "onto ui [--repo PATH]",
            "ONTOPUNK_UI_BIN",
            "ontopunk-desktop",
            "npm run tauri build -- --no-bundle",
        ):
            self.assertIn(needle, text)

    def test_learn_document(self):
        learn_doc = self.read("docs/learn.md")
        for needle in (
            "snippet\\0<source_kind>\\0<source_path>\\0<source_ref>\\0<normalized_text>",
            "`git ls-files -z`",
            "`git ls-files -z --others --exclude-standard`",
            "`^([A-Za-z0-9][A-Za-z0-9_-]*(?: [A-Za-z0-9][A-Za-z0-9_-]*){0,5}):\\s+(\\S.*)$`",
            "at most 60 characters",
            "only the first docstring of the file",
            "emitted only when it matches",
            "`^\\*\\*([^*]{1,60})\\*\\*\\s*-\\s*(\\S.*)$`",
            "`\" must \"`",
            "`\" never \"`",
            "`\" invariant\"`",
            "`\" trap\"`",
            "`\" decision\"`",
            "`\" because \"`",
            "`\" -> \"`",
            "`--include GLOB`",
            "`--exclude GLOB`",
            "-----BEGIN [A-Z0-9 ]*PRIVATE KEY( BLOCK)?-----",
            "1048576",
            "2000",
            "50",
            "600",
        ):
            self.assertIn(needle, learn_doc)

    def test_gate_document(self):
        gate_doc = self.read("docs/gate.md")
        for needle in (
            "onto check --staged",
            "python -m ontopunk check --staged",
            "set -eu",
            ".git/hooks/pre-commit",
            ".git/qprotocol/hooks",
            "qp check --staged",
            "--no-verify",
            "never writes",
        ):
            self.assertIn(needle, gate_doc)

    def test_examples_mini_layout(self):
        mini = support.ROOT / "examples" / "mini"
        for rel in (
            "README.md",
            "src/refunds.py",
            "memory/billing/_domain.md",
            "memory/billing/refunds.md",
            "memory/billing/notes.md",
        ):
            self.assertTrue((mini / rel).is_file(), rel)

    def test_m6_docs_and_packaging_presence(self):
        readme = self.read("README.md")
        badges = (
            "python-3-8-plus.svg",
            "dependencies-0.svg",
            "no-network-in-checks.svg",
            "mit.svg",
            "version-1-0-0.svg",
        )
        for name in badges:
            self.assertIn("assets/badges/" + name, readme)
            self.assertTrue((support.ROOT / "assets" / "badges" / name).is_file(), name)
        for needle in (
            "## Honesty first",
            "## What it is",
            "## Quickstart",
            "## Limits",
            "## Quality",
            "## Repository structure",
            "## Roadmap",
            "M8",
            "v1.0.0",
        ):
            self.assertIn(needle, readme)
        for rel in (
            "docs/ui.md",
            "docs/format.md",
            "docs/freshness.md",
            "docs/ranking.md",
            "CONTRIBUTING.md",
            "CHANGELOG.md",
            "LICENSE",
        ):
            self.assertTrue((support.ROOT / rel).is_file(), rel)
        ui = self.read("docs/ui.md")
        for needle in ("As built (M8)", "CLI bridge", "App security", "Design bar"):
            self.assertIn(needle, ui)
        license_text = self.read("LICENSE")
        self.assertIn("MIT License", license_text)
        holder = "Tai" + "ola " + "Simo" + "ne (MardokHPC)"
        copyright_line = "Copyright (c) " + "2026 " + holder
        self.assertIn(copyright_line, license_text)
        changelog = self.read("CHANGELOG.md")
        for needle in ("# Changelog", "Keep a Changelog", "## [1.0.0]"):
            self.assertIn(needle, changelog)
        self.assertIn("# Contributing", self.read("CONTRIBUTING.md"))
        for rel in ("docs/format.md", "docs/freshness.md", "docs/ranking.md"):
            self.assertTrue(self.read(rel).strip(), rel)
        self.assert_ui_release_contract()

    def assert_ui_release_contract(self):
        package = json.loads(self.read("ui/package.json"))
        self.assertEqual(package["version"], "1.0.0")
        self.assertEqual(package["engines"]["node"], ">=26 <27")
        dependencies = {
            "@tauri-apps/api": "2.13.0",
            "@xyflow/react": "13.1.0",
            "react": "19.3.1",
            "react-dom": "19.3.1",
        }
        dev_dependencies = {
            "@tauri-apps/cli": "2.13.1",
            "@types/node": "26.6.12",
            "@types/react": "19.3.4",
            "@types/react-dom": "19.3.0",
            "@vitejs/plugin-react": "6.3.1",
            "typescript": "5.9.3",
            "vite": "8.4.4",
            "vitest": "5.1.2",
        }
        self.assertEqual(package["dependencies"], dependencies)
        self.assertEqual(package["devDependencies"], dev_dependencies)
        for version in list(dependencies.values()) + list(dev_dependencies.values()):
            self.assertFalse(version.startswith(("^", "~")), version)
        lock = json.loads(self.read("ui/package-lock.json"))
        self.assertEqual(lock["version"], "1.0.0")
        self.assertEqual(lock["packages"][""]["version"], "1.0.0")
        cargo_toml = self.read("ui/src-tauri/Cargo.toml")
        self.assertIn('name = "ontopunk-desktop"\nversion = "1.0.0"', cargo_toml)
        for needle in (
            'tauri = { version = "=2.13.1"',
            'tauri-build = { version = "=2.8.1"',
            'serde = { version = "=1.0.230"',
            'serde_json = "=1.0.157"',
        ):
            self.assertIn(needle, cargo_toml)
        cargo_lock = self.read("ui/src-tauri/Cargo.lock")
        self.assertIn('name = "ontopunk-desktop"\nversion = "1.0.0"', cargo_lock)
        toolchain = self.read("ui/src-tauri/rust-toolchain.toml")
        self.assertIn('channel = "1.99.0"', toolchain)
        capabilities = json.loads(self.read("ui/src-tauri/capabilities/default.json"))
        self.assertEqual(capabilities["permissions"], ["core:default"])
        tauri = json.loads(self.read("ui/src-tauri/tauri.conf.json"))
        self.assertEqual(tauri["version"], "1.0.0")
        self.assertEqual(tauri["bundle"]["active"], False)
        self.assertEqual(
            tauri["app"]["security"]["csp"],
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
            "font-src 'self'; connect-src 'ipc: http://ipc.localhost'; frame-ancestors 'none'; "
            "base-uri 'none'",
        )
        for rel in (
            "ui/package-lock.json",
            "ui/src-tauri/Cargo.lock",
            "ui/src-tauri/rust-toolchain.toml",
        ):
            self.assertTrue((support.ROOT / rel).is_file(), rel)

    def test_root_memory_and_bench_repo_layout(self):
        for rel in (
            "memory/README.md",
            "memory/cli/_domain.md",
            "memory/cli/exit-codes.md",
            "memory/format/_domain.md",
            "memory/format/page-format.md",
            "memory/gate/_domain.md",
            "memory/gate/commit-gate.md",
            "memory/ranking/_domain.md",
            "memory/ranking/relevance.md",
            "examples/bench-repo/bench/tasks.md",
            "examples/bench-repo/bench/gate_cases.json",
            "examples/bench-repo/memory/billing/refunds.md",
            "examples/bench-repo/memory/deploy/runbook.md",
            "examples/bench-repo/memory/ingest/legacy.md",
            "examples/bench-repo/src/deploy.py",
        ):
            self.assertTrue((support.ROOT / rel).is_file(), rel)

    def test_m7_bench_outputs_presence(self):
        for rel in (
            "tests/bench_gate.py",
            "tests/bench_agent_score.py",
            "docs/bench/gate.json",
            "docs/bench/brief.json",
            "examples/bench-repo/bench/gate_cases.json",
        ):
            self.assertTrue((support.ROOT / rel).is_file(), rel)
        gate = json.loads(self.read("docs/bench/gate.json"))
        brief = json.loads(self.read("docs/bench/brief.json"))
        cases = json.loads(self.read("examples/bench-repo/bench/gate_cases.json"))
        self.assertEqual(gate["schema"], "ontopunk.bench_gate/1")
        self.assertEqual(brief["schema"], "ontopunk.bench_brief/1")
        self.assertEqual(cases["schema"], "ontopunk.bench_gate_cases/1")
        self.assertTrue(gate["summary"]["all_matched"])
        self.assertEqual(gate["summary"]["wrong_blocks"], 0)
        self.assertEqual(gate["summary"]["wrong_allows"], 0)
        self.assertEqual(
            [task["id"] for task in brief["tasks"]],
            ["T%d" % index for index in range(1, 9)],
        )


if __name__ == "__main__":
    unittest.main()
