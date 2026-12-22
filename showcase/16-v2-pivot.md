# 16 — v2.0.0 pivot: ordered memory (inbox, human certification, no commit gate)

Date: 2026-12-22. State: contract v2.0.0 (phase two); versions bumped to `2.0.0`;
F1–F4 implemented and committed, F5 docs/release prep done; tag `v2.0.0` and
GitHub release done on 2026-12-22 with green CI on the tagged commit, owner go
and v2 inbox visual sign-off given. Follow-up v2.0.1 released on 2026-12-22
(tag `v2.0.1` at `7e1cb37`, GitHub release with the unsigned Windows NSIS
installer asset, green CI); the 11 v2 screenshots were refreshed from the
2.0.1 build with the same file names.

On 2026-12-22 the owner replaced the v1/v4 product body with **ordered memory**:
the agent proposes through the CLI or chat, the human decides in the desktop
app (or CLI), and everything waiting for a decision lands in one inbox.

## What changed

- **Commit gate removed from the product.** No pre-commit delegate, no
  `onto check --staged`, no `--no-verify` story, no index-versus-working-tree
  split, no gate rules 1–4. `onto check` is structural lint only
  (`ontopunk.check/2`: `ok` true iff `lint` is empty, `info` carries
  `needs-review`, `stale` and draft `unresolved-anchor` rows). Freshness is
  informational and never blocks a commit. The gate benchmark
  (`docs/bench/gate.json`, `examples/bench-repo/bench/gate_cases.json`),
  `docs/gate.md`, `memory/gate/*`, `tests/test_gate.py` and
  `tests/test_cli_m5.py` are removed; the brief benchmark stays as
  `tests/bench_brief.py` and the agent A/B data stays recorded.
- **One inbox, one count, one envelope.** `service.inbox(root)` and
  `ontopunk.inbox/1` produce N = pending usable candidate proposals (notes +
  snippets) + certified pages in `needs-review`/`stale` + draft pages
  ("New pages"), with card fields `text`, `anchors`, `files`, `diff` and
  certify defaults. CLI `onto inbox`, the UI bridge method `inbox` and chat
  `/onto-status` consume the same envelope; no surface recomputes N.
- **Human-only certifying.** `onto certify` and a new `onto revise` (edit and
  certify, `ontopunk.revise/1`, Rust bridge method `revise`) are human actions
  in the CLI or app. `Discard` applies to proposal candidates only; there is
  no page deletion. Candidate certify defaults resolve domain/anchors/slug and
  the owner from `--owner` or the domain steward in
  `memory/<domain>/_domain.md`; unresolvable defaults exit 2 and the UI
  disables one-click Certify with a reason.
- **Notes require domain and anchor.** `onto note` needs `--domain` and at
  least one `--anchor`; legacy stored notes without them stay readable,
  listable and discardable, and Edit and certify can supply the fields.
- **Sections recommended, not linted.** `Facts`, `Decisions`,
  `Invariants and traps`, `Open questions` stay the documented page shape, but
  missing, duplicate or out-of-order headings are no longer lint findings.
- **Desktop app opens on the inbox.** Initial route `#/` has Proposals /
  Needs review / New pages tabs, Certify / Edit and certify / Discard
  (proposal only), a minimal editor submitting one `revise` call, Refresh
  snippets (`learn`) and Run check. No tray badge or popup; the app still
  writes no repository files and commits nothing.
- **Six chat slash commands.** `install_onto.py` installs `/onto-note`,
  `/onto-status`, `/onto-page`, `/onto-search`, `/onto-brief` and
  `/onto-check` plus an auto-discovery rule for OpenCode, Claude Code,
  Cursor, Google Antigravity and Grok Build in user scope; `docs/chat.md`
  documents the CLI `--json` mapping. There is no chat certify, revise or
  discard command.
- **Unsigned Windows installer.** `ui/src-tauri/tauri.conf.json` activates the
  bundle with the Windows `nsis` target (icons `icon.png` + `icon.ico` kept);
  `npm run tauri build` writes the unsigned NSIS installer under
  `ui/src-tauri/target/release/bundle/nsis/`. CI adds a `windows-latest`
  `ui-bundle` job that builds the installer and uploads it as the
  `ontopunk-windows-nsis` artifact (no signing, no release).
- **Version 2.0.0 and docs.** Core, CLI, UI manifests and lockfiles, Tauri
  config, version badge (`assets/badges/version-2-0-0.svg`), README (rewritten
  for v2), CHANGELOG (with the 1.0.0 migration note), docs/chat.md link and
  `docs/ui.md` are updated. README documents git quickstart via pip/uv, the
  unsigned installer, limits and verified numbers.

## Screenshots (Brass Gate, 2026-12-22)

Recaptured on 2026-12-22 from the 2.0.1 built desktop app (same file names as
the 2.0.0 capture, neutral checkout path with no drive-letter path; 1280x860,
theme "system", light except the dark one) on a demo copy of
`examples/bench-repo` with two extra pending notes (inbox N=6: 2 proposals,
3 needs review, 1 new page).

![Inbox / Needs certification, Proposals tab](screenshots/16-desktop-inbox.png)
![Inbox, Needs review tab](screenshots/16-desktop-inbox-needs-review.png)
![Inbox, New pages tab](screenshots/16-desktop-inbox-new-pages.png)
![Edit and certify editor](screenshots/16-desktop-edit-and-certify.png)
![Discard proposal confirmation](screenshots/16-desktop-discard-confirm.png)
![Inbox, dark theme](screenshots/16-desktop-inbox-dark.png)
![Pages and domains](screenshots/16-desktop-pages.png)
![Review queue with promote form](screenshots/16-desktop-review.png)
![Brief preview](screenshots/16-desktop-brief.png)
![Search results](screenshots/16-desktop-search.png)
![Memory map](screenshots/16-desktop-graph.png)

## Migration from 1.0.0 (docs only)

ontopunk never wrote `.git/hooks` or `.git/qprotocol`, so there is nothing to
uninstall. A user who wired a pre-commit delegate by hand to call
`onto check --staged` removes that hook entry; `--staged` is no longer an
option (exit 2). Pages need no rewrite; `ontopunk.check/1` consumers move to
`/2` (`ok` + `lint` + informational `info`).

## Local protocol note

The local Q-PROTOKOL layer stays protocol `QDev-1` with the same file names
(`QDEVhandoff.md`, `QHANDOFF.md`, `QSTATE.md`, `QPROJECT.json`, `QVERSION`,
`QAGENTS.md`); the Q-PROTOKOL family-name rename (`11133da`) does not rename
this layer or require re-init.

## Commits and verification

- Commits: `dbc2ad6` core gate removal, `inbox/1`, `revise/1`, `check/2`,
  dogfood re-certification and fixtures; `069b9a3` UI inbox/revise/bridge;
  `9857c7a` chat slash commands + `install_onto.py` + `docs/chat.md`;
  `9767fea` F5 release prep with version 2.0.0, NSIS bundle/CI artifact, README
  and docs; `b9a96f7` final-review fixes (validation parity, draft check info
  rows, exact envelope keys, contract/docs corrections).
- Verified on Windows: core `unittest` suite 473 tests OK (Python 3.14.8);
  `python tests/check_repo.py` OK; `python tests/bench_brief.py` and
  `python tests/bench_agent_score.py` OK; UI `npm run typecheck`, `npm test`
  (173 Vitest tests in 12 files), `npm run build` (CSS 55.95 kB, JS 595.23 kB /
  184.37 kB gzip), `cargo test` (28 tests: 8 unit + 20 integration),
  `cargo check`, `npm run tauri build -- --no-bundle` and `npm run tauri build`
  (unsigned NSIS installer).
- Released on 2026-12-22: tag `v2.0.0` and the GitHub release on a commit
  with green CI, after the owner go and the v2 inbox visual sign-off
  (screenshots first captured on 2026-12-22 from the 2.0.0 build, later
  refreshed from the 2.0.1 build with the same file names). Limits that
  remain: the Windows installer is unsigned and Windows-only; Python 3.8 is
  covered by CI only (not installed on the development machine). Past entries
  `01`–`15` are unchanged history.

## Follow-up (2026-12-22, v2.0.1 released)

After the v2.0.0 release the owner found two defects: the unsigned Windows
NSIS installer existed only as a CI artifact (not on the GitHub release), and
`install_onto.py` lived only in the repository root, so a pip/uv install could
not write the six chat slash commands. Version 2.0.1 was released on
2026-12-22: tag `v2.0.1` at `7e1cb37` with green CI and the GitHub release
"ontopunk v2.0.1" carrying the unsigned Windows NSIS installer
`ontopunk_2.0.1_x64-setup.exe` (1,328,105 bytes) as an asset. It moved the
installer into `ontopunk/install_chat.py`, exposed it as `onto install-chat`
(same options plus `--json` and the `ontopunk.install_chat/1` envelope) while
keeping the root `install_onto.py` as a thin wrapper; README, `docs/chat.md`,
`docs/ui.md` and CHANGELOG document both paths. The 11 v2 screenshots were
recaptured on 2026-12-22 from the 2.0.1 build with the same file names and a
neutral checkout path; the v2.0.0 text above and past entries `01`–`15` are
unchanged history.
