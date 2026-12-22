# Chat slash commands (v2.0.0)

ontopunk gives coding agents six chat slash commands that wrap the `onto` CLI
from the repository root. They are a documented surface over the same
`--json` envelopes as the CLI and the desktop app; no agent definition is
tracked in this repository and no second count or memory rule lives in chat.

| slash command | CLI invocation | purpose |
|---|---|---|
| `/onto-note` | `onto note "<text>" --domain D --anchor A [--anchor A]... [--page P] [--source S]... --json` | propose a memory note candidate; domain and at least one anchor are required |
| `/onto-status` | `onto inbox --json` | show inbox counts and the three categories from `ontopunk.inbox/1` |
| `/onto-page` | `onto page <domain/slug> --json` | show one page, its sections, anchors and anchor views |
| `/onto-search` | `onto search <query> [--domain D] [--status S] [--kind page\|candidate] [--limit N] --json` | rank pages and pending candidates |
| `/onto-brief` | `onto brief [--task T] [--domain D] [--max-chars N] --json` | assemble a cited, budgeted brief (records usage like the CLI) |
| `/onto-check` | `onto check --json` | structural lint plus informational freshness (`ontopunk.check/2`) |

**Human-only decisions.** There is no `/onto-certify`, `/onto-revise` or
`/onto-discard` command. Certifying and editing memory are human actions in
`onto certify`, `onto revise` or the desktop app; discarding a proposal is
`onto discard` and applies only to candidates. Chat commands never write
project files directly and never promote, certify or delete a page. The
inbox count N comes from the `counts` block of `ontopunk.inbox/1`; chat does
not recompute it.

`/onto-check` reports structural findings and informational rows. Freshness
states (`needs-review`, `stale`) and draft unresolved anchors are
informational and never block a commit; `onto check` exits 0 on clean lint
even when `info` is non-empty, 1 on structural lint findings, and 2 when it
cannot judge. See [contracts.md](contracts.md) for the envelopes and
[ui.md](ui.md) for the desktop app that consumes the same payloads.

## Install the slash commands

`install_onto.py` writes the six commands and the auto-discovery rule to the
user configuration of OpenCode, Claude Code, Cursor, Google Antigravity and
Grok Build. It is offline, deterministic and idempotent, writes only under the
user home directory (never into a repository or project scope), marks every
generated file, and leaves foreign files alone.

```bash
python install_onto.py                      # current user home
python install_onto.py --home <directory>   # test or custom home
python install_onto.py --rules-only         # auto-discovery rule only
python install_onto.py --no-agent-rules     # slash commands only
python install_onto.py --no-agent-commands  # auto-discovery rule only
```

User-scope paths written (each generated file carries an `onto` marker):

| tool | slash commands | auto-discovery rule |
|---|---|---|
| OpenCode | `~/.config/opencode/commands/onto-*.md` | `~/.config/opencode/AGENTS.md` (marked block appended) |
| Claude Code | `~/.claude/commands/onto-*.md` | `~/.claude/CLAUDE.md` (marked block appended) |
| Cursor | `~/.cursor/skills/onto-*/SKILL.md` | `~/.cursor/rules/onto-auto-discovery.mdc` |
| Google Antigravity | `~/.gemini/config/skills/onto-*/SKILL.md` | `~/.gemini/config/rules/onto.md` |
| Grok Build | `~/.grok/skills/onto-*/SKILL.md` | `~/.grok/rules/onto.md` |

The six command names are `/onto-note`, `/onto-status`, `/onto-page`,
`/onto-search`, `/onto-brief` and `/onto-check`. A second run reports
`up to date` without rewriting identical files. A pre-existing file without
the generated marker is skipped, not overwritten.

## Auto-discovery rule

The installer writes a small rule to the five user configs:

> If `memory/` exists at the repository root, use the onto commands for
> repository memory: `/onto-status`, `/onto-note`, `/onto-page`,
> `/onto-search`, `/onto-brief` and `/onto-check`. Run `onto` from the
> repository root. Only a human accepts proposals or edits `memory/` in the
> onto CLI or the desktop app.

The rule is additive and marked in shared files (`AGENTS.md`, `CLAUDE.md`) and
dedicated in Cursor, Antigravity and Grok rule files. It does not create or
modify any repository file.

## Scope and limits

- The templates invoke the `onto` CLI with `--json`; they never call internal
  service functions and never certify, revise or discard.
- Only the CLI/JSON contract and the six-command mapping are verified here.
  Behaviour of a particular agent framework is outside the repository; agent
  definitions stay in user scope and are not committed.
- No network, daemon, LLM, embeddings or MCP is involved. The command
  templates contain no project paths; they resolve the repository from the
  session working directory.
