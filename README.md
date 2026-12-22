# ontopunk

Local plain-text memory for repositories worked on by coding agents: tracked `memory/` pages anchored to code, human-only certification, one review inbox, a stdlib-only CLI (`onto`) and a desktop app.

> **Your agent proposes memory; a human certifies it; code changes bring it back to one inbox.**

<img src="assets/badges/python-3-8-plus.svg" alt="Python 3.8+"> <img src="assets/badges/dependencies-0.svg" alt="dependencies 0"> <img src="assets/badges/no-network-in-checks.svg" alt="no network in checks"> <img src="assets/badges/mit.svg" alt="MIT"> <img src="assets/badges/version-2-0-1.svg" alt="version 2.0.1">

<img src="assets/hero/loop.gif" width="880" alt="Animation of the ontopunk loop: an agent proposes with onto note; the proposal lands in the inbox; a human certifies it to memory/<domain>/<slug>.md with anchor and body hashes; a code change moves the path#symbol anchor and the page becomes needs-review in the inbox until a human re-certifies it.">

*One loop: `onto note` -> inbox -> human `onto certify` (or edit and certify) -> code change -> `needs-review` in the inbox -> re-certify.*

## What it is / What it is not

| What it is | What it is not |
|---|---|
| A local plain-text memory scaffold in the repository | A documentation platform, wiki or hosted service |
| A stdlib-only Python CLI (`onto`) and a desktop app in `ui/` | An agent runtime, memory API or MCP server |
| Tracked pages anchored to code and certified by a human | A semantic search engine or knowledge graph |
| One inbox "Needs certification": agent proposals, needs-review/stale pages and draft pages | A pre-commit hook, hook installer or commit blocker |
| A cited, budgeted brief for any coding agent (`onto brief`) | A guarantee that memory is true |
| A local tool with no account, no keys and no network in checks | An auto-commit or auto-certification system |

Use it when you want project knowledge that lives in the repository as plain text, reviewed like code, with human-only certification and one review inbox on top of your agent and `AGENTS.md`.

## The loop

1. `onto note "..." --domain D --anchor A` — an agent records something it learned as a candidate in `.onto/notes.jsonl`; no tracked page is touched.
2. `onto inbox` — one inbox combines pending proposals, certified pages whose anchors or bytes changed (`needs-review`/`stale`) and draft pages ("New pages").
3. `onto certify <target>` or `onto revise <target>` — a human promotes a candidate, edits and certifies, or re-stamps a page to `memory/<domain>/<slug>.md`; the page stores anchor and body hashes.
4. Code change — the anchored `path#symbol` changes; the page becomes `needs-review` (or `stale`) in the inbox and in `onto check` as information. Nothing blocks a commit, and ontopunk never commits for you.

## Why it exists

| Agent failure mode | What ontopunk adds |
|---|---|
| The agent writes memory and the code moves on | Anchors (`path#symbol`) and content hashes flag every certified page whose anchor or bytes changed, and the inbox surfaces it with reasons |
| Nobody reviews what the agent wrote | Human-only certification: notes and snippets are candidates, never facts, until a human certifies them |
| Stale pages go unnoticed | `onto check` and the inbox report needs-review and stale pages as information; nothing blocks a commit |
| A hosted memory API means an account and keys | Plain text in the repository and a stdlib-only CLI; no network in checks |

## Quickstart

Install from git with pip or uv (Python 3.8+ standard library only, no third-party packages):

```bash
pip install "git+https://github.com/MardokHPC/ontopunk.git"
onto --version
```

```bash
uv tool install "git+https://github.com/MardokHPC/ontopunk.git"
onto --version
```

Then write the six chat slash commands and the auto-discovery rule into your agent configs (user scope only, no project files):

```bash
onto install-chat
```

From a checkout, `python install_onto.py` runs the same installer with the same flags (`--home`, `--no-agent-rules`, `--no-agent-commands`, `--rules-only`), and `pip install -e .` works the same; `python -m ontopunk` is equivalent when the checkout root is on `PYTHONPATH` and can replace `onto` in every command below. To try the mini example, copy `examples/mini` to a scratch directory first (the commands write `.onto/` local state), then run `onto review`, `onto check` and `onto brief --task "refund retry delay"`.

Start a project in a fresh directory:

```bash
onto init --domain billing
onto note "Refunds post once per refund id" --domain billing --anchor memory/README.md --source memory/README.md
onto inbox
onto certify 6148153e121c --owner billing-team --domain billing --page refunds --anchors memory/README.md
onto revise billing/refunds --text "Refunds post once per refund id." --owner billing-team
onto check
onto brief --task "refund"
```

`onto note` prints `created note <id>`; `6148153e121c` is the id it prints for that text in a folder with no commits — use the printed id if your folder already has commits. The certified page is written to `memory/billing/refunds.md`. `onto certify <candidate-id>` uses defaults: the owner comes from the domain steward in `memory/<domain>/_domain.md` when `--owner` is omitted, anchors come from the candidate when `--anchors` is omitted, and the slug defaults to the candidate id; one-click Certify in the app uses the same defaults. `onto revise <target>` edits fields and body and certifies in one step (or keeps a draft with `--draft`).

## Commands

| Piece | Command | Question it answers |
|---|---|---|
| Inbox | `onto inbox` | What waits for a human decision: proposals, needs-review/stale pages and draft pages, with count N? |
| Memory pages and anchors | `onto check` | Are the tracked pages structurally valid, and which certified pages are needs-review or stale (informational)? |
| Dashboard | `onto review` | What memory exists by domain and state, with reasons, and what is pending? |
| Domains | `onto domain`, `onto domain show NAME` | Which domains exist, with steward, scope and page counts? |
| Cited brief | `onto brief --task "..."` | What does the project already know about this task, with `path:line` citations? |
| Search | `onto search "..."` | Which pages and pending candidates match a query, ranked by authority and freshness? |
| Agent note | `onto note "..."` | How does an agent propose something it learned without touching tracked pages? |
| Extraction | `onto learn` | What candidate snippets can be extracted from docs, comments and commits? |
| Review queue | `onto candidates` | Which candidate notes and snippets are pending, promoted or dismissed? |
| Human certification | `onto certify <target>` | How does a human promote a candidate or re-stamp a page after review? |
| Edit and certify | `onto revise <target>` | How does a human edit fields or body and certify in one step? |
| Discard | `onto discard <id>` | How is a candidate proposal dismissed permanently (candidate-only)? |
| Feedback | `onto feedback <target> helpful\|unhelpful` | Did a page help? (local counter) |
| Page detail | `onto page <domain/slug>` | What is in one page: sections with line numbers, anchors, states and anchor diffs? |
| Memory map data | `onto graph --json` | What is the domain -> page -> anchor structure for the desktop memory map? |
| Desktop app | `onto ui [--repo PATH]` | Opens the Tauri + React + React Flow desktop app for a repository (or shows build instructions when the binary is missing). |
| Chat commands | `onto install-chat` | How are the six slash commands and the auto-discovery rule written to user agent configs (offline, user scope)? |

Every command except `ui` accepts `--json` and prints one versioned envelope; the payloads are documented in [docs/contracts.md](docs/contracts.md). Exit codes are 0 success/clean, 1 validation failure or structural lint, and 2 cannot judge.

## Chat slash commands

Coding agents can use six chat slash commands that wrap the same CLI from the repository root: `/onto-note`, `/onto-status` (reads the inbox envelope), `/onto-page`, `/onto-search`, `/onto-brief` and `/onto-check`. There is no chat command to certify, revise or discard: certifying and editing memory are human actions in the CLI or the desktop app. `onto install-chat` (after a pip/uv install) or `python install_onto.py` from a checkout writes the six commands and an auto-discovery rule to the user configuration of OpenCode, Claude Code, Cursor, Google Antigravity and Grok Build (user scope only, no project files, no network); `onto install-chat --json` prints the `ontopunk.install_chat/1` envelope. Details and the exact invocation mapping: [docs/chat.md](docs/chat.md).

## Desktop app

The desktop app is a separate Tauri 2 + React + React Flow program in `ui/`; the CLI needs neither Node nor Rust. It opens on the inbox ("Needs certification") with Proposals, Needs review and New pages, and shows each card's text, anchors, files and diff with **Certify**, **Edit and certify** and (proposals only) **Discard** actions.

Prebuilt unsigned Windows installers are available from the GitHub release assets for this version (`ontopunk_2.0.1_x64-setup.exe`) and from the CI `ontopunk-windows-nsis` artifact on the `ui-bundle` job; both are the same unsigned NSIS bundle (no Python is bundled). To build it yourself (Node 26 and the Rust toolchain pinned in `ui/src-tauri/rust-toolchain.toml` are needed only to build):

```bash
cd ui
npm ci
npm run tauri build
```

This writes the unsigned NSIS installer under `ui/src-tauri/target/release/bundle/nsis/` (`ontopunk_2.0.1_x64-setup.exe`) and the executable `ui/src-tauri/target/release/ontopunk-desktop.exe`. `npm run tauri build -- --no-bundle` skips the installer when you only need the executable. Then open a repository with `onto ui --repo .` (`python -m ontopunk ui --repo .` is equivalent). `--repo <path>` is the repository folder to open; `onto ui` looks for the binary in `ONTOPUNK_UI_BIN`, then `ontopunk-desktop` on `PATH`, then `ui/src-tauri/target/release/ontopunk-desktop(.exe)`, and exits 2 with build instructions when it is missing.

CI's `ui-bundle` job on `windows-latest` builds the same unsigned NSIS installer and uploads it as the `ontopunk-windows-nsis` artifact; the workflow itself has no code signing, notarization, auto-update or release step (the release asset is attached separately). The installer and the executable still require the installed `onto` CLI and Python 3.8+ (no Python is bundled). As-built notes: [docs/ui.md](docs/ui.md).

![ontopunk desktop dashboard (v1.0.0 capture): memory counts by state and domain, needs-attention list, draft pages and pending candidates](showcase/screenshots/15-desktop-dashboard.png)

*Desktop dashboard (v1.0.0 capture; the v2.0.0 inbox is the initial screen).*

![ontopunk memory map (v1.0.0 capture): domains to pages to anchors as a read-only React Flow graph with state shapes and a legend](showcase/screenshots/15-desktop-graph.png)

*Memory map (v1.0.0 capture): domains -> pages -> anchors, shared anchors merged, state colours and shapes, legend and filters; read-only.*

## Proof

```bash
python -m compileall -q ontopunk tests
python tests/check_repo.py
python -m unittest discover -s tests -p "test_*.py"
python tests/bench_brief.py
python tests/bench_agent_score.py
```

Measured numbers (raw data in `docs/bench/` and the UI build; UI and installer sizes from the v2.0.0 build): 480 unittest tests OK (Python 3.14.8, including the 2.0.1 `onto install-chat` tests); 173 Vitest tests in 12 files and 28 Rust tests (8 unit + 20 integration); Vite build CSS 55.95 kB, JS 595.23 kB (184.37 kB gzip); unsigned Windows NSIS installer `ontopunk_2.0.0_x64-setup.exe` 1.27 MiB (1,327,379 bytes), `--no-bundle` executable 3,403,264 bytes (3.40 MB). Brief benchmark: 8 tasks at `max_chars` 6000, rendered 1250..3151 chars, memory 351..1212 chars, 0 truncated, 0 omitted — [docs/bench/brief.json](docs/bench/brief.json); agent A/B arm A 8/8 vs arm B 8/8 (old threshold not met; recorded data, not a release blocker) — [docs/bench/agent_ab.json](docs/bench/agent_ab.json).

CI: [.github/workflows/ci.yml](.github/workflows/ci.yml) defines a `check` job (compileall, repository hygiene), a `test` matrix (ubuntu-latest, windows-latest and macos-latest on Python 3.12; ubuntu-22.04 on Python 3.8) running the unittest suite, the brief benchmark and the agent score check, a `ui` job (ubuntu-22.04, Node 26, pinned Rust 1.99.0, `webkit2gtk-4.1` packages) running `npm ci`, `npm run typecheck`, `npm test`, `npm run build`, `cargo test`, `cargo check` and `npm run tauri build -- --no-bundle`, and a `ui-bundle` job (windows-latest, Node 26, pinned Rust) running `npm ci` and `npm run tauri build` and uploading the unsigned installer as the `ontopunk-windows-nsis` artifact.

- **Tests:** core is stdlib `unittest`, offline and deterministic (no wall-clock, no unseeded randomness, no network); contract tests lock every JSON envelope; architecture tests keep `core/` free of `cli/` and UI imports and keep `cli/` from writing project files. `tests/test_ui_fixtures.py` proves the committed UI fixtures match core envelopes. Desktop checks, from `ui/`: `npm ci`, `npm run typecheck`, `npm test`, `npm run build`, `cargo test --manifest-path src-tauri/Cargo.toml`, `cargo check --manifest-path src-tauri/Cargo.toml`, `npm run tauri build -- --no-bundle`, `npm run tauri build`.
- **Hygiene:** `tests/check_repo.py` compiles every Python source under `ontopunk/`, `tests/` and `examples/` against the Python 3.8 grammar, checks tracked file names for local-layer names and `.onto/` paths, scans tracked text for drive-letter paths, non-noreply email addresses and copyright holders other than the public handle, verifies relative Markdown links in `README.md` and `docs/`, and scans `ui/src/` and `ui/src-tauri/src/` for forbidden remote/network patterns and required lockfiles.
- **Bench commands:** `python tests/bench_brief.py` rebuilds `docs/bench/brief.json` from `examples/bench-repo` in temporary repositories and passes. `python tests/bench_agent_score.py` validates the schema and consistency of `docs/bench/agent_ab.json`, reports arm A 8/8 vs arm B 8/8 and exits 0 when the file is valid; there is no threshold blocker.

## Limits

- **Truth is not verified; only hashes are stored, not snapshots.** Certification records owner, anchor bytes and body hashes; whether a page is correct is a human judgement. Any content change to an anchored file that changes its LF-normalized bytes makes the page `needs-review` (comments and whitespace count too; a CRLF-to-LF-only change keeps the same hash). A removed anchor path or symbol makes the page `stale`. A symbol anchor proves the name still resolves, not that its behaviour is unchanged; renames outside the anchored file are not seen. The anchor panel shows the current `git diff HEAD -- <path>` or the last commit, not a diff against the certified bytes.
- **Freshness is informational.** `onto check` is structural lint plus informational `info` rows for `needs-review`, `stale` and draft unresolved-anchor pages; it never blocks a commit. ontopunk has no pre-commit hook, no hook installer, no pre-commit blocker, no index snapshot mode, no index-versus-working-tree split and no auto-commit; the app commits nothing. Certification is human-only: no chat or agent command certifies, edits or deletes a page.
- **The learned layer is regex extraction, not understanding.** Snippets and notes are candidates, never facts, until a human certifies them. `included` counts what a brief printed and `feedback` what a human reported; nothing observes the model.
- **The brief did not show an advantage in the M7 A/B.** 8 tasks on `examples/bench-repo`, one fresh session per arm per task: arm A (starts with `onto brief --task "<prompt>"`) 8/8, arm B (same task text, no brief) 8/8; arm B had full read access to the repository copy, including `memory/`, and flagged stale, draft and needs-review pages itself. One agent (dev subagent, model `opencode-go/deepseek-v4.1-flash`), one fixture, one run per arm per task: small N, no statistical claims. The owner decision v4.12 (2026-12-21) amended the kill criterion: the brief stays a product feature and the A/B result is recorded data, not a release blocker (the old threshold arm A >= 7/8 and strictly better than arm B is not met; [docs/bench/agent_ab.json](docs/bench/agent_ab.json)).
- **Python 3.8, other operating systems and the desktop app are verified in CI only.** The 3.8 grammar check exists and CI runs Python 3.8 on ubuntu-22.04 plus Python 3.12 on Linux, Windows and macOS; on the development machine only Windows was exercised. The desktop app, the `--no-bundle` executable and the NSIS installer were built on Windows only; macOS and Linux are not verified locally, and the CI `ui` job builds and tests the app on ubuntu-22.04 while `ui-bundle` builds the Windows installer. Builds are unsigned, with no code signing, notarization or auto-update; Windows NSIS is the only bundle target. Node 26 and Rust 1.99.0 are needed only to build; the app still requires the installed `onto` CLI and Python 3.8+. The v1.0.0 visual sign-off was given on 2026-12-21; the v2.0.0 inbox visual sign-off was given on 2026-12-22. The app renders working-tree state on demand (no file watcher), the memory map is read-only, and there is no prose editor beyond the minimal edit-and-certify editor and no page deletion; see [docs/ui.md](docs/ui.md).
- **Scope and cuts.** `onto learn` is not a secret scanner: it skips binary files, files over 1 MiB, `.env*`, secret-like paths and private-key blocks, but review what you commit. Declared cuts for v2.0.0: no pre-commit hook or hook installer, no tray badge or popup, no auto-commit or auto-certification, no chat certify/revise/discard command, no page deletion, no regex vocabulary rules, page-to-page semantic link graph, automatic anchor extraction, line-range anchors, semantic search, MCP, LLM, embeddings, cross-repo memory, signed installers or auto-update.

## Truth, stated plainly

- **`v2.0.0` was released on 2026-12-22, on a commit with green CI, and `v2.0.1` is prepared (not released yet).** The version is bumped across the package, desktop app, manifests and docs on 2026-12-22, the test suite and docs match v2, and the unsigned Windows installer is built; tag `v2.0.0` and the GitHub release were published on 2026-12-22 (owner go; v2 inbox visual sign-off given on 2026-12-22). `v2.0.1` adds `onto install-chat` and attaches the unsigned Windows installer (`ontopunk_2.0.1_x64-setup.exe`) to the release assets; it has no tag, release or CI run yet. `v1.0.0` was released on 2026-12-21 (tag `v1.0.0`, GitHub release on a commit with green CI).
- **The product is ordered memory, not a commit blocker.** The agent proposes through the CLI or six chat commands; the human decides in the desktop app or CLI; one inbox combines pending proposals, certified pages needing review and draft pages. Freshness states are informational and never block a commit. The v1.0.0 history included a commit gate; v2.0.0 removes it from the product.
- **It does not beat existing tools on capability.** Code-coupled documentation and agent-memory tools already cover the pieces. The bet is packaging and workflow, not a capability no one else has.
- **The brief did not prove agents better.** Measured in M7: arm A 8/8 vs arm B 8/8 on 8 tasks, no measured advantage on this small sample. The owner decision v4.12 keeps the brief as a product feature and does not block release on the A/B; the raw result stays recorded as measured data in [docs/bench/agent_ab.json](docs/bench/agent_ab.json).
- **CI is green for v1.0.0 and v2.0.0, and Python 3.8 is tested in CI.** The first full run passed on 2026-12-21; CI runs a Python 3.8 leg (ubuntu-22.04) guarded by a Python 3.8 grammar check in `tests/check_repo.py`; Python 3.8 is not installed on the development machine. The v2.0.0 changes are verified locally on Windows; CI on main passed on 2026-12-22 (check, test on ubuntu/windows/macos 3.12 and ubuntu-22.04 3.8, ui, ui-bundle).
- **It is not a guarantee.** A conservative check that says which certified pages need a human look, and why.

## Things to keep in mind

- Hashes are not snapshots: the anchor panel shows the current `git diff HEAD -- <path>` or the last commit, not a diff against the certified bytes.
- Freshness is informational: `onto check` and the inbox show `needs-review` and `stale` pages as information, never as a blocker; ontopunk never writes hooks or commits.
- One inbox, one count: `onto inbox`, the desktop app and chat `/onto-status` all read the same `ontopunk.inbox/1` envelope.
- A symbol anchor proves the name still resolves, not that the behaviour is unchanged; renames outside the anchored file are not seen.
- `onto learn` is regex, not understanding: snippets and notes are candidates until a human certifies them.
- Whitespace changes the hash: any content change to an anchored file that changes its LF-normalized bytes makes the page `needs-review`; a CRLF-to-LF-only change keeps the same hash.

## Development showcase

The dated [development showcase](showcase/README.md) records the project loop as it happened: contract versions, milestone entries, the desktop app screenshots and entry 16 for the v2.0.0 pivot.

## Status

`v1.0.0` was released on 2026-12-21 (tag `v1.0.0`, GitHub release). `v2.0.0` was released on 2026-12-22 (tag `v2.0.0`, GitHub release; ordered memory: commit gate removed from the product, one inbox, human-only certification, `onto revise`, six chat slash commands and the unsigned Windows NSIS installer). `v2.0.1` is prepared on 2026-12-22 and not tagged or released yet: it adds `onto install-chat` for pip/uv installs, keeps `python install_onto.py` for clones, and attaches the unsigned Windows NSIS installer (`ontopunk_2.0.1_x64-setup.exe`) to the GitHub release assets.

## Requirements, license and docs

Python 3.8+ standard library and git; no network and no third-party dependencies; the checks never run your tests or benchmarks. License: MIT ([LICENSE](LICENSE)); Copyright (c) 2026 MardokHPC

Docs map: [contracts](docs/contracts.md) (service API and JSON payloads), [format](docs/format.md), [freshness](docs/freshness.md), [ranking](docs/ranking.md), [learn](docs/learn.md), [chat slash commands](docs/chat.md), [desktop app (as built)](docs/ui.md); benchmarks [brief.json](docs/bench/brief.json), [agent_ab.json](docs/bench/agent_ab.json); example [examples/mini/README.md](examples/mini/README.md); memory format notes [memory/README.md](memory/README.md); showcase [showcase/README.md](showcase/README.md); packaging [CHANGELOG.md](CHANGELOG.md), [CONTRIBUTING.md](CONTRIBUTING.md).

<details>
<summary>Repository structure</summary>

```text
ontopunk/
├── ontopunk/               # core/ service layer (format, anchors, freshness, store, ranking, brief, graph, learn, usage, checks, gitscan, inbox, service, jsonfmt), cli/ argparse front end and install_chat.py (chat slash command installer)
├── ui/                     # desktop app: Tauri 2 + React 19 + React Flow; src/ views, components, graph, lib, styles, fixtures; src-tauri/ Rust bridge, tests, lockfiles, icons, NSIS bundle config
├── memory/                 # ontopunk's own tracked memory pages (dogfooding)
├── examples/               # mini/ copy-paste project; bench-repo/ benchmark fixture (tasks, answer key)
├── docs/                   # contracts, format, freshness, ranking, learn, chat, ui; bench/ (brief.json, agent_ab.json)
├── showcase/               # dated development showcase: README.md index, entries, screenshots
├── assets/                 # badges/ static SVG badges; hero/ (loop.gif, loop-poster.png)
├── tests/                  # unittest suite, contract and architecture tests, check_repo.py, bench_brief.py, bench_agent_score.py, fixtures
├── install_onto.py         # thin checkout wrapper for ontopunk.install_chat (`onto install-chat`)
├── .github/workflows/ci.yml  pyproject.toml  # CI (check, test, ui, ui-bundle); setuptools, requires-python >= 3.8, dependencies = [], script onto
└── README.md  CHANGELOG.md  CONTRIBUTING.md  LICENSE  .gitignore  .gitattributes
```

</details>
