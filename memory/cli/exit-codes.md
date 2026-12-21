---
title: CLI exit codes and JSON envelopes
owner: cli-team
status: certified
anchors: ontopunk/cli/main.py#main, ontopunk/core/jsonfmt.py
sources: docs/contracts.md
certified_anchors: ontopunk/cli/main.py#main=1b158751c451, ontopunk/core/jsonfmt.py=48310d36abcb
certified_body: 96e61ca3bc29
certified_commit: 8356a14
---
## Facts
- `onto` dispatches through `ontopunk.cli.main.main` to `ontopunk.core.service`; CLI handlers parse arguments and render payloads without opening project files for writing.
- Exit codes are 0 success, 1 violation (check failure, validation failure or `onto brief` lint errors) and 2 cannot judge (usage error, missing `memory/`, unknown target, git failure).
- `--json` prints exactly one JSON object with a top-level `"schema": "ontopunk.<name>/1"` built by `ontopunk/core/jsonfmt.py`; text mode renders the same payload.
## Decisions
- `onto check --staged` is the commit gate; `onto brief` is the one read command that exits 1 for structural lint errors.
- `onto ui [--repo PATH]` launches the desktop app (`ONTOPUNK_UI_BIN`, then `ontopunk-desktop` on PATH, then the built `ui/src-tauri/target/release/ontopunk-desktop(.exe)`); exits 2 with build instructions when the app is not found.
## Invariants and traps
- Core modules never print, parse argv or call `sys.exit`; only `core.service` writes project files.
- An unknown command or option exits 2 through argparse with empty stdout.
## Open questions
- Whether later versions add more CLI commands beyond the documented list.
