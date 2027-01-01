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
            'requires = ["setuptools>=77"]',
            'build-backend = "setuptools.build_meta"',
            'name = "ontopunk"',
            'version = "2.3.1"',
            'description = "A local knowledge graph for repositories worked on by coding agents: statements, proofs, signed human doubts and computed states."',
            'readme = "docs/pypi.md"',
            'requires-python = ">=3.8"',
            'license = "MIT"',
            'license-files = ["LICENSE"]',
            "dependencies = []",
            'onto = "ontopunk.cli.main:main"',
            'authors = [{ name = "MardokHPC" }]',
            'Homepage = "https://github.com/MardokHPC/ontopunk#readme"',
            "classifiers = [",
            "keywords = [",
        ):
            self.assertIn(line, text)
        self.assertNotIn("license = { text", text)
        pypi_doc = self.read("docs/pypi.md")
        for needle in (
            "pip install ontopunk",
            "uv tool install ontopunk",
            "onto init --gnosis",
            "https://github.com/MardokHPC/ontopunk",
            "MIT",
        ):
            self.assertIn(needle, pypi_doc)

    def test_package_version_and_entrypoint(self):
        import ontopunk
        from ontopunk.cli.main import main

        self.assertEqual(ontopunk.__version__, "2.3.1")
        self.assertTrue(callable(main))
        main_module = self.read("ontopunk/__main__.py")
        self.assertIn("from ontopunk.cli.main import main", main_module)
        self.assertIn("sys.exit(main())", main_module)
        init_text = self.read("ontopunk/__init__.py")
        self.assertIn('__version__ = "2.3.1"', init_text)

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
            "python tests/bench_brief.py",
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
            "# ui-bundle: unsigned Windows NSIS installer artifact only",
            "ui-bundle:",
            "runs-on: windows-latest",
            "actions/upload-artifact@v6",
            "Build unsigned Windows NSIS installer",
            "run: npm run tauri build",
            "Upload unsigned Windows installer",
            "name: ontopunk-windows-nsis",
            "path: ui/src-tauri/target/release/bundle/nsis/*.exe",
            "if-no-files-found: error",
            "  ui-bundle-linux:",
            "runs-on: macos-latest",
            "libfuse2",
            "patchelf",
            "Build unsigned Linux bundles",
            "npm run tauri build -- --bundles deb,appimage",
            "Upload unsigned Linux bundles",
            "name: ontopunk-linux-bundles",
            "ui/src-tauri/target/release/bundle/deb/*.deb",
            "ui/src-tauri/target/release/bundle/appimage/*.AppImage",
            "  ui-bundle-macos:",
            "timeout-minutes: 60",
            "Build unsigned macOS dmg",
            "npm run tauri build -- --bundles dmg",
            "Upload unsigned macOS dmg",
            "name: ontopunk-macos-dmg",
            "ui/src-tauri/target/release/bundle/dmg/*.dmg",
            "# integration-e2e (not defined):",
        ):
            self.assertIn(needle, text)
        self.assertEqual(text.count("actions/upload-artifact@v6"), 3)
        self.assertEqual(text.count("if-no-files-found: error"), 3)
        self.assertNotIn("secrets.", text)
        self.assertNotIn("password", text.lower())
        self.assertIn("no signing, no release", " ".join(text.split()))
        test_step = text.index('python -m unittest discover -s tests -p "test_*.py"')
        bench_step = text.index("python tests/bench_brief.py")
        score_step = text.index("python tests/bench_agent_score.py")
        self.assertLess(test_step, bench_step)
        self.assertLess(bench_step, score_step)

    def test_publish_workflow(self):
        text = self.read(".github/workflows/publish.yml")
        for needle in (
            "name: publish",
            "tags:",
            '- "v*"',
            "contents: read",
            "environment: pypi",
            "id-token: write",
            "actions/checkout@v7",
            "actions/setup-python@v7",
            'python-version: "3.12"',
            "python -m build",
            "pypa/gh-action-pypi-publish@release/v1",
        ):
            self.assertIn(needle, text)
        self.assertNotIn("secrets.", text)
        self.assertNotIn("password", text.lower())
        self.assertNotIn("pypi_api_token", text.lower())

    def test_issue_templates(self):
        install = self.read(".github/ISSUE_TEMPLATE/install-problem.yml")
        for needle in (
            "name: Install problem",
            "label: Operating system",
            "label: python --version",
            "label: onto --version",
            "label: Command you ran",
            "label: Output or error",
            "label: Where did you hear about ontopunk?",
        ):
            self.assertIn(needle, install)
        bug = self.read(".github/ISSUE_TEMPLATE/bug.yml")
        for needle in (
            "name: Bug report",
            "label: What happened",
            "label: What you expected",
            "label: Steps to reproduce",
            "label: Area",
        ):
            self.assertIn(needle, bug)

    def test_contracts_document(self):
        text = self.read("docs/contracts.md")
        for needle in (
            "ontopunk.review/1",
            "ontopunk.domains/1",
            "ontopunk.domain/1",
            "ontopunk.check/2",
            "ontopunk.inbox/1",
            "ontopunk.init/1",
            "ontopunk.revise/1",
            "ontopunk.install_chat/1",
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
            "ontopunk.repos/1",
            "ontopunk.repos_change/1",
            "ontopunk.knowledge_state/1",
            "ontopunk.knowledge_inbox/1",
            "ontopunk.knowledge_event/1",
            "ontopunk.knowledge_graph/1",
            "ontopunk.knowledge_keys/1",
            "onto knowledge state",
            "onto knowledge inbox",
            "onto knowledge graph",
            "onto knowledge keys",
            "onto knowledge doubt",
            "onto knowledge resolve",
            "ontopunk.error/1",
            "init(root, domain=None)",
            "inbox(root)",
            "review(root)",
            "domain_list(root)",
            "domain_detail(root, name)",
            "check(root)",
            "note(root, text, domain=None, page=None, anchors=(), sources=())",
            "certify_candidate(root, candidate_id, owner=None, domain=None, page=None, title=None, anchors=(), draft=False)",
            "certify_page(root, page_id, owner=None)",
            "revise(root, target,",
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
            "list_repos(env=None)",
            "register_repo(root, env=None)",
            "remove_repo(path, env=None)",
            "onto learn",
            "onto inbox",
            "onto revise",
            "onto check",
            "onto brief",
            "onto search --status",
            "onto feedback <target>",
            "onto page <domain/slug>",
            "onto candidates",
            "onto graph",
            "onto ui [--repo PATH]",
            "onto install-chat",
            "onto repos",
            "ONTOPUNK_CONFIG_DIR",
            "repos.json.lock",
            "cannot lock repos.json: timed out",
            "ONTOPUNK_UI_BIN",
            "ontopunk-desktop",
            "%LOCALAPPDATA%\\ontopunk\\ontopunk-desktop.exe",
            "Windows-only",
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
            "version-2-3-1.svg",
            "python-3-8-plus.svg",
            "dependencies-0.svg",
            "mit.svg",
        )
        for name in badges:
            self.assertIn("assets/badges/" + name, readme)
        for name in badges + ("no-network-in-checks.svg",):
            self.assertTrue((support.ROOT / "assets" / "badges" / name).is_file(), name)
        self.assertNotIn("assets/badges/no-network-in-checks.svg", readme)
        self.assertIn("no network in checks", readme)
        self.assertFalse(
            (support.ROOT / "assets" / "badges" / "version-2-0-1.svg").exists()
        )
        self.assertFalse(
            (support.ROOT / "assets" / "badges" / "version-2-1-0.svg").exists()
        )
        self.assertFalse(
            (support.ROOT / "assets" / "badges" / "version-2-1-1.svg").exists()
        )
        self.assertFalse(
            (support.ROOT / "assets" / "badges" / "version-2-2-0.svg").exists()
        )
        self.assertFalse(
            (support.ROOT / "assets" / "badges" / "version-2-2-1.svg").exists()
        )
        self.assertFalse(
            (support.ROOT / "assets" / "badges" / "version-2-2-2.svg").exists()
        )
        self.assertFalse(
            (support.ROOT / "assets" / "badges" / "version-2-3-0.svg").exists()
        )
        self.assertIn("version-2-3-1.svg", readme)
        for needle in (
            "## What it is / What it is not",
            "## The loop",
            "## Quickstart",
            "## Commands",
            "## Chat slash commands",
            "## Desktop app",
            "## Research foundations",
            "Repository structure",
            "assets/hero/loop.gif",
            "v2.0.0",
            "v2.0.1",
            "2.1.0",
            "2.1.1",
            "docs/chat.md",
            "onto install-chat",
            "onto repos",
            "ontopunk_2.0.1_x64-setup.exe",
            "ontopunk_2.1.0_x64-setup.exe",
            "ontopunk_2.1.1_x64-setup.exe",
            "ontopunk_2.2.0_x64-setup.exe",
            "ontopunk_2.2.1_x64-setup.exe",
            "ontopunk_2.2.2_x64-setup.exe",
            "ontopunk_2.3.0_x64-setup.exe",
            "ontopunk_2.3.0_amd64.deb",
            "ontopunk_2.3.0_amd64.AppImage",
            "ontopunk_2.3.0_aarch64.dmg",
            "1,329,182 bytes",
            "1,339,865 bytes",
            "1,340,234 bytes",
            "1,341,011 bytes",
            "1,339,661 bytes",
            "1,803,506 bytes",
            "80,349,688 bytes",
            "1,558,627 bytes",
            "tag `v2.3.0` at `1aeb45b`",
            "6628329cf406decfb5b2f9939cb0dc9372826d04b97e8e614dbc2ecb3b6cb525",
            "showcase/17-repo-selector.md",
            "showcase/18-gnosis-v0-3.md",
            "showcase/19-first-run-wizard.md",
            "assets/hero/demo.gif",
            "assets/hero/demo.mp4",
            "assets/hero/demo-poster.png",
            "How it fits with AGENTS.md and CLAUDE.md",
            "First launch of an unsigned build",
            "pip install ontopunk",
            "uv tool install ontopunk",
            'pip install "git+https://github.com/MardokHPC/ontopunk.git"',
            "ontopunk_2.3.1_x64-setup.exe",
            "ontopunk_2.3.1_amd64.deb",
            "ontopunk_2.3.1_amd64.AppImage",
            "ontopunk_2.3.1_aarch64.dmg",
            "1,340,181 bytes",
            "1,803,616 bytes",
            "1,558,602 bytes",
            "tag `v2.3.1` at `490dabd`",
            "Version 2.3.1 was released on 2027-01-01",
            "334273774324ce702cc9e356bf8301997eb54bb05737d13a65ded6f988b100f9",
            "53151064628",
            "Version 2.2.0",
            "Version 2.2.1",
            "Version 2.2.2",
            "Version 2.3.0 was released on 2026-12-31",
            "tag `v2.2.1` at `cf77ebc`",
            "tag `v2.2.2` at `65abfda`",
            "spec/gnosis.md",
            "spec/README.md",
            "onto knowledge state",
            "onto knowledge doubt",
            "onto knowledge graph",
            "Knowledge map",
            "18-desktop-knowledge-map.png",
            "18-desktop-knowledge.png",
            "18-desktop-inbox-dark.png",
        ):
            self.assertIn(needle, readme)
        self.assertNotIn("check " + "--staged", readme)
        self.assertNotIn("--no-verify", readme)
        self.assertNotIn("docs/gate.md", readme)
        self.assertIn("install_onto.py", self.read("CONTRIBUTING.md") + readme)
        for rel in (
            "docs/ui.md",
            "docs/format.md",
            "docs/freshness.md",
            "docs/ranking.md",
            "CONTRIBUTING.md",
            "CHANGELOG.md",
            "LICENSE",
            "assets/hero/demo.mp4",
            "assets/hero/demo.gif",
            "assets/hero/demo-poster.png",
            "showcase/19-first-run-wizard.md",
        ):
            self.assertTrue((support.ROOT / rel).is_file(), rel)
        entry19 = " ".join(
            (support.ROOT / "showcase" / "19-first-run-wizard.md")
            .read_text(encoding="utf-8")
            .split()
        )
        for needle in (
            "onto init --gnosis",
            "ontopunk-core",
            "first-evidence",
            "ui-bundle-linux",
            "ui-bundle-macos",
            "576 Python",
            "assets/hero/demo.mp4",
            "assets/hero/demo.gif",
            "demo-poster.png",
            "Release (2026-12-31, v2.3.0)",
            "tag `v2.3.0` at `1aeb45b`",
            "ontopunk_2.3.0_x64-setup.exe",
            "53035964124",
            "Follow-up (2027-01-01, v2.3.1)",
            "tag `v2.3.1` at `490dabd`",
            "ontopunk_2.3.1_x64-setup.exe",
            "1,340,181 bytes",
            "53151064628",
            "2c8035791a51617837726934deeb79275be7cab7f86df1aa0fa0aa0416e62cce",
        ):
            self.assertIn(needle, entry19)
        ui = self.read("docs/ui.md")
        for needle in (
            "As built (M8)",
            "CLI bridge",
            "App security",
            "Design bar",
            "Repository selector (2.1.0)",
            "RepoList",
            "repos.json",
            "26-method allowlist",
            "knowledge_state",
            "knowledge_inbox",
            "knowledge_graph",
            "knowledge_keys",
            "knowledge_doubt",
            "knowledge_resolve",
            "Knowledge view (gnosis v0.3)",
            "Knowledge map (gnosis v0.3)",
            "planRepoOpen",
            "aria-disabled",
            "569",
            "204",
            "Launcher (`onto ui`)",
            "%LOCALAPPDATA%\\ontopunk\\ontopunk-desktop.exe",
            "Version 2.1.0 was released on 2026-12-23",
            "Version 2.1.1 was released on 2026-12-24",
            "Version 2.2.0 was released on 2026-12-30",
            "Version 2.2.1 was released on 2026-12-31",
            "Version `2.2.1`",
            "Version `2.2.2`",
            "tag `v2.1.1` at `368b2c5`",
            "tag `v2.2.0` at `35f6043`",
            "ontopunk_2.1.0_x64-setup.exe",
            "1,329,181 bytes",
            "ontopunk_2.1.1_x64-setup.exe",
            "1,329,182 bytes",
            "ontopunk_2.2.0_x64-setup.exe",
            "1,339,865 bytes",
            "tag `v2.2.1` at `cf77ebc`",
            "ontopunk_2.2.1_x64-setup.exe",
            "1,340,234 bytes",
            "b61b9df7fdcca02fbcdf6a19d8a1d07b0074d82968e57d7d8adb80b52bf51fba",
            "52860277628",
            "Version 2.2.2 was released on 2026-12-31",
            "tag `v2.2.2` at `65abfda`",
            "ontopunk_2.2.2_x64-setup.exe",
            "1,341,011 bytes",
            "61abd136318653bf6ac095f33237a788b55f5bbefe867d88ba3cf5f5f4fd7a25",
            "52989044629",
            "Version 2.3.0 was released on 2026-12-31",
            "tag `v2.3.0` at `1aeb45b`",
            "ontopunk_2.3.0_x64-setup.exe",
            "1,339,661 bytes",
            "6628329cf406decfb5b2f9939cb0dc9372826d04b97e8e614dbc2ecb3b6cb525",
            "53035964124",
            "Version 2.3.1 was released on 2027-01-01",
            "tag `v2.3.1` at `490dabd`",
            "ontopunk_2.3.1_x64-setup.exe",
            "1,340,181 bytes",
            "334273774324ce702cc9e356bf8301997eb54bb05737d13a65ded6f988b100f9",
            "53151064628",
            "53151064651",
        ):
            self.assertIn(needle, ui)
        showcase = self.read("showcase/README.md")
        self.assertIn("17-repo-selector.md", showcase)
        self.assertIn("18-gnosis-v0-3.md", showcase)
        self.assertIn("19-first-run-wizard.md", showcase)
        showcase_entry = support.ROOT / "showcase" / "17-repo-selector.md"
        self.assertTrue(showcase_entry.is_file())
        entry_text = " ".join(showcase_entry.read_text(encoding="utf-8").split())
        for needle in (
            "released on 2026-12-23",
            "tag `v2.1.0` at `25fee9e`",
            "ontopunk_2.1.0_x64-setup.exe",
            "1,329,181 bytes",
            "Follow-up (2026-12-24, v2.1.1 released)",
            "released on 2026-12-24",
            "tag `v2.1.1` at `368b2c5`",
            "ontopunk_2.1.1_x64-setup.exe",
            "1,329,182 bytes",
            "%LOCALAPPDATA%\\ontopunk\\ontopunk-desktop.exe",
        ):
            self.assertIn(needle, entry_text)
        for needle in (
            "version 2.1.0 released 2026-12-23",
            "tag `v2.1.0` at `25fee9e`",
            "ontopunk_2.1.0_x64-setup.exe",
            "1,329,181 bytes",
            "follow-up version 2.1.1 released 2026-12-24",
            "tag `v2.1.1` at `368b2c5`",
            "ontopunk_2.1.1_x64-setup.exe",
            "1,329,182 bytes",
            "18-gnosis-v0-3.md",
            "version 2.2.0",
            "released 2026-12-30",
            "tag `v2.2.0` at `35f6043`",
            "ontopunk_2.2.0_x64-setup.exe",
            "1,339,865 bytes",
            "follow-up version 2.2.1 released 2026-12-31",
            "tag `v2.2.1` at `cf77ebc`",
            "ontopunk_2.2.1_x64-setup.exe",
            "1,340,234 bytes",
            "follow-up version 2.2.2 released 2026-12-31",
            "tag `v2.2.2` at `65abfda`",
            "ontopunk_2.2.2_x64-setup.exe",
            "1,341,011 bytes",
            "version 2.3.0 released 2026-12-31",
            "tag `v2.3.0` at `1aeb45b`",
            "ontopunk_2.3.0_x64-setup.exe",
            "1,339,661 bytes",
            "follow-up version 2.3.1 released 2027-01-01",
            "tag `v2.3.1` at `490dabd`",
            "ontopunk_2.3.1_x64-setup.exe",
            "1,340,181 bytes",
        ):
            self.assertIn(needle, showcase)
        showcase18 = support.ROOT / "showcase" / "18-gnosis-v0-3.md"
        self.assertTrue(showcase18.is_file())
        entry18 = " ".join(showcase18.read_text(encoding="utf-8").split())
        for needle in (
            "gnosis v0.3",
            "Knowledge map",
            "onto knowledge state|inbox|graph|keys|doubt|resolve",
            "569 Python",
            "204 Vitest",
            "30 Rust",
            "Released on 2026-12-30",
            "tag `v2.2.0` at `35f6043`",
            "ontopunk_2.2.0_x64-setup.exe",
            "1,339,865 bytes",
            "d1574c02480db7dabbd62322d40d8401213b6c979f0fe42717eea3588eaa2227",
            "Follow-up (2026-12-31, v2.2.1)",
            "tag `v2.2.1` at `cf77ebc`",
            "ontopunk_2.2.1_x64-setup.exe",
            "1,340,234 bytes",
            "b61b9df7fdcca02fbcdf6a19d8a1d07b0074d82968e57d7d8adb80b52bf51fba",
            "52860277628",
            "Follow-up (2026-12-31, v2.2.2)",
            "Knowledge map",
            "default route stays the inbox",
            "tag `v2.2.2` at `65abfda`",
            "ontopunk_2.2.2_x64-setup.exe",
            "1,341,011 bytes",
            "61abd136318653bf6ac095f33237a788b55f5bbefe867d88ba3cf5f5f4fd7a25",
            "52989044629",
        ):
            self.assertIn(needle, entry18)
        license_text = self.read("LICENSE")
        self.assertIn("MIT License", license_text)
        holder = "Tai" + "ola " + "Simo" + "ne (MardokHPC)"
        copyright_line = "Copyright (c) " + "2026 " + holder
        self.assertIn(copyright_line, license_text)
        changelog = self.read("CHANGELOG.md")
        for needle in (
            "# Changelog",
            "Keep a Changelog",
            "## [2.3.1] - 2027-01-01",
            "Released on 2027-01-01: tag `v2.3.1` at `490dabd` with green CI",
            "## [2.3.0] - 2026-12-31",
            "Released on 2026-12-31: tag `v2.3.0` at `1aeb45b` with green CI",
            "onto init --gnosis",
            "## [2.2.2] - 2026-12-31",
            "Desktop tab order",
            "Released on 2026-12-31: tag `v2.2.2` at `65abfda` with green CI",
            "## [2.2.1] - 2026-12-31",
            "Repeated gnosis Doubt after a resolution",
            "nonce",
            "Released on 2026-12-31: tag `v2.2.1` at `cf77ebc` with green CI "
            "on the tagged",
            "## [2.2.0] - 2026-12-30",
            "Released on 2026-12-30: tag `v2.2.0` at `35f6043` and the GitHub",
            "gnosis v0.3 knowledge ontology",
            "Knowledge map",
            "knowledge_graph",
            "knowledge_keys",
            "version-2-2-0.svg",
            "version-2-2-1.svg",
            "version-2-2-2.svg",
            "version-2-3-0.svg",
            "version-2-3-1.svg",
            "docs/pypi.md",
            "publish.yml",
            "ISSUE_TEMPLATE",
            "## [2.1.1] - 2026-12-24",
            "Released on 2026-12-24: tag `v2.1.1` at `368b2c5` with green CI "
            "and the GitHub",
            "## [2.1.0]",
            "## [2.0.1]",
            "## [2.0.0]",
            "## [1.0.0]",
            "### Migration from 1.0.0",
        ):
            self.assertIn(needle, changelog)
        compact_changelog = " ".join(changelog.split())
        self.assertIn(
            "Version `2.3.1` was released on 2027-01-01 (tag `v2.3.1` at "
            "`490dabd` with green CI on the tagged commit and on main, and "
            'the GitHub release "ontopunk v2.3.1" with the unsigned Windows '
            "NSIS installer `ontopunk_2.3.1_x64-setup.exe` plus the Linux "
            "`.deb`/`.AppImage` and macOS `.dmg` builds as assets, 1,340,181, "
            "1,803,616, 80,349,688 and 1,558,602 bytes, and the first PyPI "
            "release `ontopunk` 2.3.1); it publishes the package on PyPI "
            "(`pip install ontopunk`) with complete metadata and trusted "
            "publishing, moves the README install block above the demo media, "
            "and adds first-launch notes for the unsigned builds, the "
            "AGENTS.md/CLAUDE.md comparison and issue templates.",
            compact_changelog,
        )
        self.assertIn(
            "Released on 2027-01-01: tag `v2.3.1` at `490dabd` with green CI "
            "on the tagged commit (run 53151064628) and on main (run "
            "53151048922), the publish workflow (run 53151064651) uploading "
            "`ontopunk-2.3.1-py3-none-any.whl` (97,041 bytes, sha256 "
            "`2c8035791a51617837726934deeb79275be7cab7f86df1aa0fa0aa0416e62cce`) "
            "and `ontopunk-2.3.1.tar.gz` (220,128 bytes, sha256 "
            "`387b5c8efdc40a72b799dc6745bfc6abf2a1860e5d2509d06e551309f147e968`) "
            "to PyPI, and the GitHub release carrying four unsigned assets: "
            "`ontopunk_2.3.1_x64-setup.exe` (1,340,181 bytes, sha256 "
            "`334273774324ce702cc9e356bf8301997eb54bb05737d13a65ded6f988b100f9`),",
            compact_changelog,
        )
        self.assertIn(
            "Version `2.3.0` was released on 2026-12-31 (tag `v2.3.0` at "
            "`1aeb45b` with green CI on the tagged commit and on main, and "
            'the GitHub release "ontopunk v2.3.0" with the unsigned Windows '
            "NSIS installer `ontopunk_2.3.0_x64-setup.exe` plus the Linux "
            "`.deb`/`.AppImage` and macOS `.dmg` builds as assets, 1,339,661, "
            "1,803,506, 80,349,688 and 1,558,627 bytes); it adds the `onto "
            "init --gnosis` first-run wizard, the Linux and macOS bundles "
            "and the 30-second demo.",
            compact_changelog,
        )
        self.assertIn(
            "Released on 2026-12-31: tag `v2.3.0` at `1aeb45b` with green CI "
            "on the tagged commit (run 53035964124) and on main (run "
            "53035938025), and the GitHub release carrying four unsigned "
            "assets: `ontopunk_2.3.0_x64-setup.exe` (1,339,661 bytes, sha256 "
            "`6628329cf406decfb5b2f9939cb0dc9372826d04b97e8e614dbc2ecb3b6cb525`),",
            compact_changelog,
        )
        self.assertIn(
            "Version `2.2.2` was released on 2026-12-31 (tag `v2.2.2` at "
            "`65abfda` with green CI on the tagged commit and on main, and "
            'the GitHub release "ontopunk v2.2.2" with the unsigned Windows '
            "NSIS installer `ontopunk_2.2.2_x64-setup.exe` as an asset, "
            "1,341,011 bytes); it reorders the desktop tabs: Knowledge map "
            "first on the left, Knowledge second, and the initial route stays "
            "the inbox.",
            compact_changelog,
        )
        self.assertIn(
            "Released on 2026-12-31: tag `v2.2.2` at `65abfda` with green CI "
            "on the tagged commit and on main, and the GitHub release "
            "carrying the unsigned Windows installer asset "
            "`ontopunk_2.2.2_x64-setup.exe` (1,341,011 bytes, sha256 "
            "`61abd136318653bf6ac095f33237a788b55f5bbefe867d88ba3cf5f5f4fd7a25`).",
            compact_changelog,
        )
        self.assertIn(
            "Version `2.2.0` was released on 2026-12-30 (tag `v2.2.0`; the "
            "tagged CI run had every job green except the macOS test leg, "
            'which was cancelled, and the GitHub release "ontopunk v2.2.0" '
            "with the unsigned Windows NSIS installer "
            "`ontopunk_2.2.0_x64-setup.exe` as an asset).",
            compact_changelog,
        )
        self.assertIn(
            "Released on 2026-12-30: tag `v2.2.0` at `35f6043` and the GitHub "
            "release carrying the unsigned Windows installer asset "
            "`ontopunk_2.2.0_x64-setup.exe` (1,339,865 bytes, sha256 "
            "`d1574c02480db7dabbd62322d40d8401213b6c979f0fe42717eea3588eaa2227`).",
            compact_changelog,
        )
        self.assertIn(
            "Version `2.2.1` was released on 2026-12-31 (tag `v2.2.1` at "
            "`cf77ebc` with green CI on the tagged commit and on main, and "
            'the GitHub release "ontopunk v2.2.1" with the unsigned Windows '
            "NSIS installer `ontopunk_2.2.1_x64-setup.exe` as an asset, "
            "1,340,234 bytes)",
            compact_changelog,
        )
        self.assertIn(
            "Released on 2026-12-31: tag `v2.2.1` at `cf77ebc` with green CI "
            "on the tagged commit and on main, and the GitHub release "
            "carrying the unsigned Windows installer asset "
            "`ontopunk_2.2.1_x64-setup.exe` (1,340,234 bytes, sha256 "
            "`b61b9df7fdcca02fbcdf6a19d8a1d07b0074d82968e57d7d8adb80b52bf51fba`).",
            compact_changelog,
        )
        self.assertIn(
            "Version `2.1.1` was released on 2026-12-24 (tag `v2.1.1` on a "
            'commit with green CI, and the GitHub release "ontopunk v2.1.1" '
            "with the unsigned Windows NSIS installer "
            "`ontopunk_2.1.1_x64-setup.exe` as an asset).",
            compact_changelog,
        )
        self.assertIn(
            "Released on 2026-12-24: tag `v2.1.1` at `368b2c5` with green CI "
            "and the GitHub release carrying the unsigned Windows installer "
            "asset `ontopunk_2.1.1_x64-setup.exe` (1,329,182 bytes).",
            compact_changelog,
        )
        self.assertIn(
            "Released on 2026-12-23: tag `v2.1.0` at `25fee9e` with green CI and "
            "the GitHub release carrying the unsigned Windows installer asset "
            "`ontopunk_2.1.0_x64-setup.exe` (1,329,181 bytes).",
            compact_changelog,
        )
        self.assertIn("Version `2.1.0` was released on 2026-12-23", compact_changelog)
        self.assertIn("never wrote `.git/hooks`", compact_changelog)
        self.assertIn("# Contributing", self.read("CONTRIBUTING.md"))
        self.assertIn("docs/chat.md", self.read("CONTRIBUTING.md"))
        for rel in ("docs/format.md", "docs/freshness.md", "docs/ranking.md"):
            self.assertTrue(self.read(rel).strip(), rel)
        self.assert_readme_above_the_fold()
        self.assert_readme_section_order()
        self.assert_readme_gnosis_and_research()
        self.assert_gnosis_docs_contract()
        self.assert_ui_release_contract()

    def assert_gnosis_docs_contract(self):
        fmt = self.read("docs/format.md")
        for needle in (
            "## Knowledge pages (gnosis v0.3)",
            "kp:<kind>:<domain>:<local>",
            "memory/<domain>/<slug>.evidence/",
            "memory/.gnosis/events.jsonl",
            "spec/gnosis.md",
        ):
            self.assertIn(needle, fmt)
        spec_readme = self.read("spec/README.md")
        for needle in (
            "six test vectors",
            "onto knowledge state|inbox|graph|keys|doubt|resolve",
            "desktop Knowledge view",
            "Knowledge map",
            "Out of scope for v0.3",
        ):
            self.assertIn(needle, spec_readme)
        chat = self.read("docs/chat.md")
        self.assertIn("onto knowledge ...", chat)
        self.assertIn("chat stays at six", " ".join(chat.split()))

    def assert_readme_above_the_fold(self):
        lines = self.read("README.md").splitlines()
        head = "\n".join(lines[:25])
        self.assertTrue(head.startswith("# ontopunk\n"))
        for needle in (
            "A local knowledge graph for repositories worked on by coding agents",
            "Proposed by agents. Justified by the engine. Doubted by signed humans.",
            "assets/badges/version-2-3-1.svg",
            "assets/badges/python-3-8-plus.svg",
            "assets/badges/dependencies-0.svg",
            "assets/badges/mit.svg",
            "assets/hero/loop.gif",
            "pip install ontopunk",
            "uv tool install ontopunk",
            "onto --version",
            "onto install-chat",
            "ontopunk_2.3.1_x64-setup.exe",
            "onto ui --repo .",
            "does not bundle Python",
        ):
            self.assertIn(needle, head)
        self.assertLess(
            head.index("pip install ontopunk"), head.index("assets/hero/demo.gif")
        )
        self.assertLess(
            head.index("assets/hero/demo.gif"), head.index("assets/hero/loop.gif")
        )
        self.assertNotIn("no-network-in-checks.svg", head)
        self.assertNotIn("\n## ", head)

    def assert_readme_section_order(self):
        headings = [
            line.strip()
            for line in self.read("README.md").splitlines()
            if line.startswith("## ")
        ]
        self.assertEqual(
            headings,
            [
                "## Gnosis: the knowledge graph",
                "## What it is / What it is not",
                "## Quickstart",
                "## The loop",
                "## Commands",
                "## Chat slash commands",
                "## Desktop app",
                "## Research foundations",
                "## Status",
                "## Development showcase",
                "## Requirements, license and docs",
                "## Repository structure",
            ],
        )

    def assert_readme_gnosis_and_research(self):
        readme = self.read("README.md")
        for needle in (
            "signed human doubt",
            "its only dependent red (contested)",
            "independent anchor stays justified but turns yellow (affected)",
            "downstream dependent is affected yellow too",
            "signed resolution on the doubt returns the statements to justified",
            "Illustrative schema, not a screenshot",
            "never to its premises",
            "gnosis-keys/",
            "six kinds",
            "ten relations",
            "grounded semantics",
            "grounded argumentation graph",
            "Dung, P. M. (1995)",
            "*Artificial Intelligence* 77(2), 321–357",
            "doi:10.1016/0004-3702(94)00041-X",
            "Modgil, S. & Prakken, H. (2014)",
            "*Argument & Computation* 5(1), 31–62",
            "doi:10.1080/19462166.2013.869766",
            "ASPIC+-inspired",
            "not full ASPIC+",
            "preference orderings and rule transposition",
            "Toni 2014",
            "decision D6",
            "The agent proposes; a human certifies; a code change reopens.",
            "`#/knowledge-map`, first tab",
            "`#/knowledge`, second tab",
            "onto knowledge state",
            "onto knowledge inbox",
            "onto knowledge graph",
            "onto knowledge keys",
            "onto knowledge doubt",
            "onto knowledge resolve",
            "https://github.com/MardokHPC/ontopunk/releases",
            "onto ui --repo .",
            "does not bundle Python",
            "Knowledge map** (`#/knowledge-map`, first tab)",
            "Knowledge** (`#/knowledge`, second tab)",
            "18-desktop-knowledge-map.png",
            "18-desktop-knowledge.png",
            "18-desktop-inbox-dark.png",
            "Real 30-second demo",
            "Screenshots from the 2.2.2 build (dark theme, 2026-12-31)",
            "61abd136318653bf6ac095f33237a788b55f5bbefe867d88ba3cf5f5f4fd7a25",
        ):
            self.assertIn(needle, readme)
        for absent in ("## Proof", "## Limits", "## Truth, stated plainly"):
            self.assertNotIn(absent, readme)
        for old_shot in (
            "showcase/screenshots/16-desktop-",
            "showcase/screenshots/15-desktop-",
        ):
            self.assertNotIn(old_shot, readme)

    def test_readme_release_truth(self):
        readme = self.read("README.md")
        self.assertIn(
            "Proposed by agents. Justified by the engine. Doubted by signed humans.",
            readme,
        )
        self.assertNotIn(
            "Proposed by agents. Certified by humans. Reopened by code changes.",
            readme,
        )
        self.assertIn(
            "The agent proposes; a human certifies; a code change reopens.",
            readme,
        )
        self.assertIn("showcase/screenshots/18-desktop-knowledge-map.png", readme)
        self.assertIn("showcase/screenshots/18-desktop-knowledge.png", readme)
        self.assertIn("showcase/screenshots/18-desktop-inbox-dark.png", readme)
        self.assertNotIn("16-desktop-", readme)
        self.assertNotIn("15-desktop-", readme)
        self.assertNotIn("not released yet", readme)
        self.assertIn("`v2.1.0` was released on 2026-12-23", readme)
        self.assertIn("`v2.3.1` (2027-01-01) is the current release", readme)
        self.assertIn("tag `v2.3.1` at `490dabd`", readme)
        self.assertIn("334273774324ce702cc9e356bf8301997eb54bb05737d13a65ded6f988b100f9", readme)
        self.assertIn("tag `v2.3.0` at `1aeb45b`", readme)
        self.assertIn("ontopunk_2.1.0_x64-setup.exe", readme)
        self.assertIn("1,329,181 bytes", readme)
        self.assertIn(
            "`v2.1.1` was released on 2026-12-24 (tag `v2.1.1`, GitHub release "
            "with the unsigned Windows installer asset "
            "`ontopunk_2.1.1_x64-setup.exe`, 1,329,182 bytes): `onto ui` now "
            "finds the Windows installed app "
            "(`%LOCALAPPDATA%\\ontopunk\\ontopunk-desktop.exe`) before the "
            "repository build.",
            readme,
        )
        self.assertNotIn("is prepared on main", readme)
        self.assertNotIn("not tagged or released", readme)
        self.assertIn(
            "Version 2.2.0 was released on 2026-12-30 (tag `v2.2.0`, GitHub "
            "release with the unsigned Windows installer asset "
            "`ontopunk_2.2.0_x64-setup.exe`, 1,339,865 bytes)",
            readme,
        )
        for rel in (
            "README.md",
            "CHANGELOG.md",
            "docs/ui.md",
            "docs/contracts.md",
            "showcase/README.md",
            "showcase/17-repo-selector.md",
        ):
            text = " ".join(self.read(rel).split())
            self.assertNotIn("version 2.1.0 prepared (not tagged/released)", text, rel)
            self.assertNotIn("2.1.0 prepared on main", text, rel)
            self.assertNotIn("version 2.1.1 prepared (not tagged/released)", text, rel)
            self.assertNotIn("not tagged or released", text, rel)
            self.assertNotIn("2.1.1 prepared", text, rel)
            self.assertNotIn("is prepared on main", text, rel)
            self.assertNotIn("Prepared on 2026-12-24", text, rel)

    def assert_ui_release_contract(self):
        package = json.loads(self.read("ui/package.json"))
        self.assertEqual(package["version"], "2.3.1")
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
        self.assertEqual(lock["version"], "2.3.1")
        self.assertEqual(lock["packages"][""]["version"], "2.3.1")
        cargo_toml = self.read("ui/src-tauri/Cargo.toml")
        self.assertIn('name = "ontopunk-desktop"\nversion = "2.3.1"', cargo_toml)
        for needle in (
            'tauri = { version = "=2.13.1"',
            'tauri-build = { version = "=2.8.1"',
            'serde = { version = "=1.0.230"',
            'serde_json = "=1.0.157"',
        ):
            self.assertIn(needle, cargo_toml)
        cargo_lock = self.read("ui/src-tauri/Cargo.lock")
        self.assertIn('name = "ontopunk-desktop"\nversion = "2.3.1"', cargo_lock)
        toolchain = self.read("ui/src-tauri/rust-toolchain.toml")
        self.assertIn('channel = "1.99.0"', toolchain)
        capabilities = json.loads(self.read("ui/src-tauri/capabilities/default.json"))
        self.assertEqual(capabilities["permissions"], ["core:default"])
        tauri = json.loads(self.read("ui/src-tauri/tauri.conf.json"))
        self.assertEqual(tauri["version"], "2.3.1")
        self.assertEqual(tauri["bundle"]["active"], True)
        self.assertEqual(tauri["bundle"]["targets"], ["nsis"])
        self.assertEqual(
            tauri["bundle"]["icon"], ["icons/icon.png", "icons/icon.ico"]
        )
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
            "memory/ranking/_domain.md",
            "memory/ranking/relevance.md",
            "examples/bench-repo/bench/tasks.md",
            "examples/bench-repo/memory/billing/refunds.md",
            "examples/bench-repo/memory/deploy/runbook.md",
            "examples/bench-repo/memory/ingest/legacy.md",
            "examples/bench-repo/src/deploy.py",
        ):
            self.assertTrue((support.ROOT / rel).is_file(), rel)
        self.assertFalse((support.ROOT / "memory" / "gate").exists())
        self.assertFalse(
            (support.ROOT / "examples" / "bench-repo" / "bench" / "gate_cases.json").exists()
        )

    def test_chat_commands_and_installer_presence(self):
        script = support.ROOT / "install_onto.py"
        self.assertTrue(script.is_file())
        installer = self.read("ontopunk/install_chat.py")
        self.assertIn("ontopunk.install_chat", self.read("install_onto.py"))
        for name in (
            "onto-note",
            "onto-status",
            "onto-page",
            "onto-search",
            "onto-brief",
            "onto-check",
        ):
            self.assertIn(name, installer)
            self.assertIn("/" + name, self.read("docs/chat.md"))
        for tool in (
            "OpenCode",
            "Claude Code",
            "Cursor",
            "Google Antigravity",
            "Grok Build",
        ):
            self.assertIn(tool, installer)
        chat_doc = self.read("docs/chat.md")
        for needle in (
            "onto inbox --json",
            "onto page <domain/slug> --json",
            "onto search <query>",
            "onto check --json",
            "Human-only decisions",
            "/onto-certify",
            "onto install-chat",
            "python install_onto.py",
        ):
            self.assertIn(needle, chat_doc)
        compact = " ".join(chat_doc.split())
        self.assertIn(
            "There is no `/onto-certify`, `/onto-revise` or `/onto-discard` command",
            compact,
        )

    def test_m7_bench_outputs_presence(self):
        for rel in (
            "tests/bench_brief.py",
            "tests/bench_agent_score.py",
            "docs/bench/brief.json",
        ):
            self.assertTrue((support.ROOT / rel).is_file(), rel)
        self.assertFalse((support.ROOT / "tests" / "bench_gate.py").exists())
        self.assertFalse((support.ROOT / "docs" / "bench" / "gate.json").exists())
        brief = json.loads(self.read("docs/bench/brief.json"))
        self.assertEqual(brief["schema"], "ontopunk.bench_brief/1")
        self.assertEqual(
            [task["id"] for task in brief["tasks"]],
            ["T%d" % index for index in range(1, 9)],
        )


if __name__ == "__main__":
    unittest.main()
