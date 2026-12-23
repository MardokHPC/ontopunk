---
title: CLI exit codes and JSON envelopes
owner: cli-team
status: certified
anchors: ontopunk/cli/main.py#main, ontopunk/core/jsonfmt.py
sources: docs/contracts.md
certified_anchors: ontopunk/cli/main.py#main=4aa08ab7f0b4, ontopunk/core/jsonfmt.py=4d0d60d03ecd
certified_body: c0d7e0acbcd1
certified_commit: d2eaa0a
---
## Facts
- `onto` dispatches through `ontopunk.cli.main.main` to `ontopunk.core.service`; CLI handlers parse arguments and render payloads without opening project files for writing.
- Exit codes are 0 success, 1 violation (structural lint, validation failure or `onto brief` lint errors) and 2 cannot judge (usage error, missing `memory/`, unknown target, unresolvable certify defaults, corrupt state, installer read/write failure).
- `--json` prints exactly one JSON object with a top-level `"schema": "ontopunk.<name>/1"` (or `/2` for check) built by `ontopunk/core/jsonfmt.py`; text mode renders the same payload.
## Decisions
- `onto check` is structural lint only with informational freshness in `ontopunk.check/2`; `onto inbox` is the single producer of count N (`ontopunk.inbox/1`); `onto revise` implements edit and certify (`ontopunk.revise/1`). There is no commit gate and no `--staged` option.
- `onto ui [--repo PATH]` launches the desktop app (`ONTOPUNK_UI_BIN`, then `ontopunk-desktop` on PATH, then on Windows the per-user install `%LOCALAPPDATA%\ontopunk\ontopunk-desktop.exe` when it exists, then the built `ui/src-tauri/target/release/ontopunk-desktop(.exe)`); exits 2 with build instructions when the app is not found.
- `onto install-chat` writes the six chat slash commands and the auto-discovery rule to user agent configs (offline, user scope only, never repository files) and prints `ontopunk.install_chat/1` with `--json`; the root `install_onto.py` is a thin wrapper with the same flags.
## Invariants and traps
- Core modules never print, parse argv or call `sys.exit`; only `core.service` writes project files, and `ontopunk/install_chat.py` writes only under the user home.
- An unknown command or option exits 2 through argparse with empty stdout.
## Open questions
- Whether later versions add more CLI commands beyond the documented list.
