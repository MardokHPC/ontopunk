"""Tests for install_onto.py: user-scope slash commands, rule and determinism."""

from __future__ import annotations

import contextlib
import io
import subprocess
import sys
import unittest
from pathlib import Path

import support

import install_onto

SLASH_COMMANDS = (
    "onto-note",
    "onto-status",
    "onto-page",
    "onto-search",
    "onto-brief",
    "onto-check",
)

EXPECTED_CLI = {
    "onto-note": "onto note <text> --domain <domain> --anchor <anchor>",
    "onto-status": "onto inbox --json",
    "onto-page": "onto page <domain/slug> --json",
    "onto-search": "onto search <query>",
    "onto-brief": "onto brief",
    "onto-check": "onto check --json",
}

COMMAND_FILES = (
    ".config/opencode/commands/%s.md",
    ".claude/commands/%s.md",
    ".cursor/skills/%s/SKILL.md",
    ".gemini/config/skills/%s/SKILL.md",
    ".grok/skills/%s/SKILL.md",
)

RULE_FILES = (
    ".config/opencode/AGENTS.md",
    ".claude/CLAUDE.md",
    ".cursor/rules/onto-auto-discovery.mdc",
    ".gemini/config/rules/onto.md",
    ".grok/rules/onto.md",
)

FORBIDDEN = (
    "/onto-certify",
    "/onto-revise",
    "/onto-discard",
    "onto certify",
    "onto revise",
    "onto discard",
)


class InstallOntoTests(unittest.TestCase):
    def home(self):
        return Path(support.make_temp_dir(self))

    def run_install(self, home):
        out = io.StringIO()
        code = install_onto.install(home=home, out=out)
        self.assertEqual(code, 0)
        return out.getvalue()

    def run_main(self, argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = install_onto.main(argv)
        return code, out.getvalue()

    def test_installer_is_offline(self):
        source = (support.ROOT / "install_onto.py").read_text(encoding="utf-8")
        for module in ("urllib", "socket", "http.client", "requests", "ftplib"):
            self.assertNotIn("import " + module, source)

    def test_writes_six_commands_and_rules_for_five_tools(self):
        home = self.home()
        output = self.run_install(home)
        self.assertIn("wrote", output)
        for _tool, parts, _header, _dedicated in install_onto.RULE_TARGETS:
            path = home.joinpath(*parts)
            self.assertTrue(path.is_file(), str(path))
            text = path.read_text(encoding="utf-8")
            self.assertIn(install_onto.AUTO_RULE_BEGIN, text)
            self.assertIn(install_onto.AUTO_RULE_END, text)
            self.assertIn("If `memory/` exists at the repository root", text)
            for name in SLASH_COMMANDS:
                self.assertIn("/" + name, text)
        for pattern in COMMAND_FILES:
            for name in SLASH_COMMANDS:
                rel = pattern % name
                path = home.joinpath(*rel.split("/"))
                self.assertTrue(path.is_file(), str(path))
                text = path.read_text(encoding="utf-8")
                self.assertIn(install_onto.COMMAND_MARKER, text)
                self.assertIn(EXPECTED_CLI[name], text)
                for forbidden in FORBIDDEN:
                    self.assertNotIn(forbidden, text)

    def test_frontmatter_matches_tool_conventions(self):
        home = self.home()
        self.run_install(home)
        opencode = (home / ".config/opencode/commands/onto-note.md").read_text(encoding="utf-8")
        self.assertTrue(opencode.startswith("---\ndescription: "))
        self.assertNotIn("name:", opencode.split("---", 2)[1])
        self.assertNotIn("disable-model-invocation", opencode)
        claude = (home / ".claude/commands/onto-note.md").read_text(encoding="utf-8")
        self.assertIn("disable-model-invocation: true", claude)
        cursor = (home / ".cursor/skills/onto-note/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("name: onto-note", cursor)
        self.assertIn("disable-model-invocation: true", cursor)
        antigravity = (
            home / ".gemini/config/skills/onto-note/SKILL.md"
        ).read_text(encoding="utf-8")
        self.assertIn("name: onto-note", antigravity)
        self.assertNotIn("disable-model-invocation", antigravity)
        grok = (home / ".grok/skills/onto-note/SKILL.md").read_text(encoding="utf-8")
        self.assertIn("name: onto-note", grok)
        self.assertIn("disable-model-invocation: true", grok)

    def test_second_run_is_up_to_date_and_output_is_deterministic(self):
        home1 = self.home()
        self.run_install(home1)
        first_snapshot = support.snapshot_tree(home1)
        out = self.run_install(home1)
        self.assertNotIn("wrote", out)
        self.assertIn("up to date", out)
        self.assertEqual(support.snapshot_tree(home1), first_snapshot)
        home2 = self.home()
        self.run_install(home2)
        self.assertEqual(support.snapshot_tree(home2), first_snapshot)

    def test_foreign_files_are_preserved_and_skipped(self):
        home = self.home()
        shared = home / ".config/opencode/AGENTS.md"
        shared.parent.mkdir(parents=True)
        shared.write_text("my project rules\n", encoding="utf-8")
        cursor_rule = home / ".cursor/rules/onto-auto-discovery.mdc"
        cursor_rule.parent.mkdir(parents=True)
        cursor_rule.write_text("foreign rule\n", encoding="utf-8")
        claude_command = home / ".claude/commands/onto-status.md"
        claude_command.parent.mkdir(parents=True)
        claude_command.write_text("foreign command\n", encoding="utf-8")
        out = io.StringIO()
        code = install_onto.install(home=home, out=out)
        self.assertEqual(code, 0)
        merged = shared.read_text(encoding="utf-8")
        self.assertTrue(merged.startswith("my project rules\n"))
        self.assertIn(install_onto.AUTO_RULE_BEGIN, merged)
        self.assertEqual(cursor_rule.read_text(encoding="utf-8"), "foreign rule\n")
        self.assertEqual(
            claude_command.read_text(encoding="utf-8"), "foreign command\n"
        )
        text = out.getvalue()
        self.assertIn("skipped (foreign file, missing onto marker)", text)
        second = self.run_install(home)
        self.assertIn("skipped (foreign file, missing onto marker)", second)
        self.assertNotIn("wrote", second)
        self.assertEqual(shared.read_text(encoding="utf-8"), merged)
        self.assertEqual(cursor_rule.read_text(encoding="utf-8"), "foreign rule\n")
        self.assertEqual(
            claude_command.read_text(encoding="utf-8"), "foreign command\n"
        )

    def test_rule_and_command_toggles(self):
        home = self.home()
        self.assertEqual(
            self.run_main(["--home", str(home), "--rules-only"])[0],
            0,
        )
        self.assertTrue((home / ".claude/CLAUDE.md").is_file())
        self.assertFalse((home / ".claude/commands").exists())

        home2 = self.home()
        self.assertEqual(
            self.run_main(["--home", str(home2), "--no-agent-commands"])[0],
            0,
        )
        self.assertTrue((home2 / ".grok/rules/onto.md").is_file())
        self.assertFalse((home2 / ".grok/skills").exists())

        home3 = self.home()
        self.assertEqual(
            self.run_main(["--home", str(home3), "--no-agent-rules"])[0],
            0,
        )
        self.assertFalse((home3 / ".cursor/rules").exists())
        self.assertTrue((home3 / ".cursor/skills/onto-check/SKILL.md").is_file())

    def test_cli_writes_only_under_home_not_project(self):
        home = self.home()
        project = self.home()
        proc = subprocess.run(
            [
                sys.executable,
                str(support.ROOT / "install_onto.py"),
                "--home",
                str(home),
            ],
            cwd=str(project),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
        self.assertIn("agent command wrote", proc.stdout.decode("utf-8", "replace"))
        self.assertEqual(support.snapshot_tree(project), {})
        self.assertTrue((home / ".config/opencode/AGENTS.md").is_file())

    def test_rules_only_with_no_agent_rules_is_a_noop(self):
        home = self.home()
        out = io.StringIO()
        code = install_onto.install(
            home=home, agent_rules=False, rules_only=True, out=out
        )
        self.assertEqual(code, 0)
        self.assertIn("does nothing", out.getvalue())
        self.assertEqual(support.snapshot_tree(home), {})


if __name__ == "__main__":
    unittest.main()
