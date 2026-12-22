"""Tests for install_onto.py: user-scope slash commands, rule and determinism."""

from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import unittest
from pathlib import Path

import support

import install_onto
from ontopunk import install_chat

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
        for rel in ("install_onto.py", "ontopunk/install_chat.py"):
            source = (support.ROOT / rel).read_text(encoding="utf-8")
            for module in ("urllib", "socket", "http.client", "requests", "ftplib"):
                self.assertNotIn("import " + module, source)

    def test_root_wrapper_delegates_to_package(self):
        self.assertIs(install_onto.install, install_chat.install)
        self.assertIs(install_onto.main, install_chat.main)
        self.assertIs(install_onto.run_install, install_chat.run_install)
        self.assertIs(install_onto.RULE_TARGETS, install_chat.RULE_TARGETS)
        self.assertIs(install_onto.COMMANDS, install_chat.COMMANDS)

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

    def test_onto_install_chat_writes_to_home_not_project(self):
        home = self.home()
        project = self.home()
        first = support.run_cli(["install-chat", "--home", str(home)], project)
        self.assertEqual(first.code, 0, first.err)
        self.assertEqual(first.err, "")
        self.assertIn("agent command wrote", first.out)
        self.assertNotIn("\r", first.out)
        self.assertEqual(support.snapshot_tree(project), {})
        self.assertTrue((home / ".config/opencode/AGENTS.md").is_file())
        for pattern in COMMAND_FILES:
            for name in SLASH_COMMANDS:
                rel = pattern % name
                self.assertTrue(home.joinpath(*rel.split("/")).is_file(), rel)
        snapshot = support.snapshot_tree(home)

        second = support.run_cli(["install-chat", "--home", str(home)], project)
        self.assertEqual(second.code, 0, second.err)
        self.assertEqual(second.err, "")
        self.assertNotIn("wrote", second.out)
        self.assertIn("up to date", second.out)
        self.assertEqual(support.snapshot_tree(home), snapshot)
        self.assertEqual(support.snapshot_tree(project), {})

    def test_onto_install_chat_json_envelope(self):
        home = self.home()
        project = self.home()
        first = support.run_cli(
            ["install-chat", "--home", str(home), "--json"], project
        )
        self.assertEqual(first.code, 0, first.err)
        self.assertEqual(first.err, "")
        self.assertNotIn("\r", first.out)
        payload = json.loads(first.out)
        self.assertEqual(payload["schema"], "ontopunk.install_chat/1")
        self.assertEqual(payload["home"], str(home))
        self.assertIsNone(payload["message"])
        self.assertEqual(len(payload["entries"]), 35)
        self.assertEqual(
            payload["counts"], {"wrote": 35, "up_to_date": 0, "skipped": 0}
        )
        kinds = [entry["kind"] for entry in payload["entries"]]
        self.assertEqual(kinds.count("rule"), 5)
        self.assertEqual(kinds.count("command"), 30)
        for entry in payload["entries"]:
            self.assertEqual(entry["status"], "wrote")
            self.assertTrue(Path(entry["path"]).is_file())
        rule_entries = [e for e in payload["entries"] if e["kind"] == "rule"]
        self.assertTrue(all(entry["name"] is None for entry in rule_entries))
        command_entries = [e for e in payload["entries"] if e["kind"] == "command"]
        self.assertEqual(
            sorted({entry["name"] for entry in command_entries}),
            sorted(SLASH_COMMANDS),
        )
        self.assertEqual(support.snapshot_tree(project), {})

        second = support.run_cli(
            ["install-chat", "--home", str(home), "--json"], project
        )
        self.assertEqual(second.code, 0, second.err)
        again = json.loads(second.out)
        self.assertEqual(
            again["counts"], {"wrote": 0, "up_to_date": 35, "skipped": 0}
        )

    def test_onto_install_chat_json_toggles_and_noop(self):
        home = self.home()
        rules_only = support.run_cli(
            ["install-chat", "--home", str(home), "--rules-only", "--json"],
            support.ROOT,
        )
        self.assertEqual(rules_only.code, 0, rules_only.err)
        payload = json.loads(rules_only.out)
        self.assertEqual(len(payload["entries"]), 5)
        self.assertTrue(all(e["kind"] == "rule" for e in payload["entries"]))
        self.assertFalse((home / ".claude/commands").exists())

        home2 = self.home()
        no_commands = support.run_cli(
            ["install-chat", "--home", str(home2), "--no-agent-commands", "--json"],
            support.ROOT,
        )
        self.assertEqual(no_commands.code, 0, no_commands.err)
        payload2 = json.loads(no_commands.out)
        self.assertEqual(len(payload2["entries"]), 5)
        self.assertTrue(all(e["kind"] == "rule" for e in payload2["entries"]))
        self.assertFalse((home2 / ".grok/skills").exists())

        home3 = self.home()
        no_rules = support.run_cli(
            ["install-chat", "--home", str(home3), "--no-agent-rules", "--json"],
            support.ROOT,
        )
        self.assertEqual(no_rules.code, 0, no_rules.err)
        payload3 = json.loads(no_rules.out)
        self.assertEqual(len(payload3["entries"]), 30)
        self.assertTrue(all(e["kind"] == "command" for e in payload3["entries"]))
        self.assertFalse((home3 / ".cursor/rules").exists())

        home4 = self.home()
        noop = support.run_cli(
            [
                "install-chat",
                "--home",
                str(home4),
                "--rules-only",
                "--no-agent-rules",
                "--json",
            ],
            support.ROOT,
        )
        self.assertEqual(noop.code, 0, noop.err)
        payload4 = json.loads(noop.out)
        self.assertEqual(payload4["entries"], [])
        self.assertEqual(
            payload4["counts"], {"wrote": 0, "up_to_date": 0, "skipped": 0}
        )
        self.assertEqual(payload4["message"], install_chat.NOOP_MESSAGE)
        self.assertEqual(support.snapshot_tree(home4), {})

        noop_text = support.run_cli(
            [
                "install-chat",
                "--home",
                str(home4),
                "--rules-only",
                "--no-agent-rules",
            ],
            support.ROOT,
        )
        self.assertEqual(noop_text.code, 0, noop_text.err)
        self.assertEqual(noop_text.out, install_chat.NOOP_MESSAGE + "\n")

    def test_onto_install_chat_error_exits_2(self):
        blocker = Path(support.make_temp_dir(self)) / "not-a-directory"
        blocker.write_text("x\n", encoding="utf-8")
        text = support.run_cli(["install-chat", "--home", str(blocker)], support.ROOT)
        self.assertEqual(text.code, 2)
        self.assertEqual(text.out, "")
        self.assertTrue(text.err.startswith("onto: cannot write "))
        as_json = support.run_cli(
            ["install-chat", "--home", str(blocker), "--json"], support.ROOT
        )
        self.assertEqual(as_json.code, 2)
        payload = json.loads(as_json.out)
        self.assertEqual(payload["schema"], "ontopunk.error/1")
        self.assertEqual(payload["category"], "cannot-judge")
        self.assertEqual(payload["exit_code"], 2)
        self.assertTrue(payload["message"].startswith("cannot write "))
        self.assertIn("onto: cannot write ", as_json.err)

    def test_onto_install_chat_matches_root_wrapper_output(self):
        home_cli = self.home()
        home_wrapper = self.home()
        cli = support.run_cli(
            ["install-chat", "--home", str(home_cli)], support.ROOT
        )
        self.assertEqual(cli.code, 0, cli.err)
        wrapper = subprocess.run(
            [sys.executable, str(support.ROOT / "install_onto.py"),
             "--home", str(home_wrapper)],
            cwd=str(support.ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=60,
        )
        self.assertEqual(
            wrapper.returncode, 0, wrapper.stderr.decode("utf-8", "replace")
        )
        wrapper_out = wrapper.stdout.decode("utf-8", "replace")
        self.assertEqual(
            cli.out.replace(str(home_cli), "<home>"),
            wrapper_out.replace("\r\n", "\n").replace(str(home_wrapper), "<home>"),
        )
        self.assertEqual(
            support.snapshot_tree(home_cli), support.snapshot_tree(home_wrapper)
        )


if __name__ == "__main__":
    unittest.main()
