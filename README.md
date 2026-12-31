# ontopunk

Local plain-text memory for repositories worked on by coding agents: tracked `memory/` pages anchored to code, human-only certification, one review inbox, a stdlib-only CLI (`onto`), a desktop app and an optional gnosis v0.3 knowledge layer with computed states and signed human doubts.

> **Proposed by agents. Certified by humans. Reopened by code changes.**

<img src="assets/badges/python-3-8-plus.svg" alt="Python 3.8+"> <img src="assets/badges/dependencies-0.svg" alt="dependencies 0"> <img src="assets/badges/no-network-in-checks.svg" alt="no network in checks"> <img src="assets/badges/mit.svg" alt="MIT"> <img src="assets/badges/version-2-2-2.svg" alt="version 2.2.2">

<img src="assets/hero/loop.gif" width="880" alt="Animation of the ontopunk memory loop: onto note adds a proposal to the inbox (Needs certification) as an unverified candidate; a human certifies it with onto certify or Edit and certify into memory/<domain>/<slug>.md; a code change to the anchored path#symbol brings the page back to the inbox as needs-review; a human re-certifies it.">

*The agent proposes; a human certifies; a code change brings the page back to the inbox.*

## What it is / What it is not

| What it is | What it is not |
|---|---|
| A local plain-text memory scaffold in the repository | A documentation platform, wiki or hosted service |
| A stdlib-only Python CLI (`onto`) and a desktop app in `ui/` | An agent runtime, memory API or MCP server |
| Tracked pages anchored to code and certified by a human, plus an optional gnosis v0.3 knowledge layer (knowledge pages, evidence manifests, computed states, signed doubts) | A semantic search engine, LLM reasoner or hosted graph database |
| One inbox "Needs certification": agent proposals, needs-review/stale pages and draft pages | A commit gate, hook installer or commit blocker |
| A cited, budgeted brief for any coding agent (`onto brief`) | A guarantee that memory is true |
| A local tool with no accounts, no hosted services and no network in checks (gnosis signing keys are local files in the user config directory) | An auto-commit or auto-certification system |

Use it when you want project knowledge that lives in the repository as plain text, reviewed like code, with human-only certification and one review inbox on top of your agent and `AGENTS.md`.

## The loop

1. `onto note "..." --domain D --anchor A` — the agent records something it learned as a candidate in `.onto/notes.jsonl`; no tracked page is touched.
2. `onto inbox` — one inbox combines pending proposals, certified pages whose anchors or bytes changed (`needs-review`/`stale`) and draft pages ("New pages").
3. `onto certify <target>` or `onto revise <target>` — a human promotes a candidate, edits and certifies, or re-stamps a page to `memory/<domain>/<slug>.md`; the page stores anchor and body hashes. `onto discard <id>` removes a candidate proposal only; pages are never deleted.
4. Code change — the anchored `path#symbol` changes; the page returns to the inbox as `needs-review` (or `stale`), and `onto check` reports it as information. Nothing blocks a commit, and ontopunk never commits for you.

## Gnosis knowledge layer (v0.3)

Next to anchor pages, ontopunk has an optional deterministic knowledge layer called **gnosis** ([spec/gnosis.md](spec/gnosis.md), [spec/README.md](spec/README.md)). A page with `kind` in its header is a knowledge page (`kp:<kind>:<domain>:<local>` identity, six kinds, ten relations including `derived_from`, `contradicts`, `supersedes`); a page without `kind` is an anchor page and follows the loop above unchanged. Evidence manifests live in `memory/<domain>/<slug>.evidence/manifest.json` with W3C-style text and fragment selectors; sealed objects and the append-only signed event log live under `memory/.gnosis/`.

The stdlib-only kernel verifies canonical JSON, Ed25519 signatures and proof objects; conflict uses Dung grounded semantics, structured rules are ASPIC+-inspired (`derived-from`, `citation`, `defeasible-from`) and `quotes` is a citation reference, not a proof edge. States are computed, never declared: `proposed`, `justified`, `contested`, `refuted`, `superseded`, with a separate yellow `affected` qualifier when an accepted proof sits in an attacked cascade. Any policy human key can **doubt** a statement without a proof (optionally undercutting a defeasible proof); only a signed resolution (withdrawal, decision or evidence) closes the doubt. Nothing is deleted. The six self-contained vectors `a`-`f` in [spec/vectors/README.md](spec/vectors/README.md) pin the semantics offline.

```bash
onto knowledge state --json     # computed states, affected list, proof handles, split impact
onto knowledge inbox --json     # separate attention lists: contested, refuted, affected, proposed
onto knowledge graph --json     # statements, relation edges and impact for the Knowledge map
onto knowledge keys --json      # local public key metadata (role, label, fingerprint)
onto knowledge doubt <kp-id> --actor <fingerprint> --reason "..." --json
onto knowledge resolve <doubt-id> --actor <fingerprint> --outcome cleared --basis decision --json
```

Keys live in the user config directory under `gnosis-keys/` (never in the repository); the local verifier policy is built from those keys plus workspace vocabulary objects signed by a `vocab` key. The Knowledge tab has a gnosis-key selector (human keys only, last choice remembered) and the separate **Knowledge map** tab draws statements, proof links and the red/yellow doubt propagation as a React Flow graph. The gnosis inbox is separate from the anchor-page inbox N, and chat stays at six commands. The full CLI and envelope contracts are in [docs/contracts.md](docs/contracts.md) and the page/manifest format in [docs/format.md](docs/format.md).

## Why it exists

| Agent failure mode | What ontopunk adds |
|---|---|
| The agent writes memory and the code moves on | Anchors (`path#symbol`) and content hashes flag every certified page whose anchor or bytes changed, and the inbox surfaces it with reasons |
| Nobody reviews what the agent wrote | Human-only certification: notes and snippets are candidates, never facts, until a human certifies them |
| Stale pages go unnoticed | The inbox and `onto check` report needs-review and stale pages as information; nothing blocks a commit |
| A hosted memory API means an account and keys | Plain text in the repository and a stdlib-only CLI; no hosted accounts and no network in checks (gnosis signing keys stay local, outside the repository) |

## Quickstart

Install from git with pip or uv (Python 3.8+ standard library only, no third-party packages), then write the six chat slash commands and the auto-discovery rule into your agent configs (user scope only, no project files):
```bash
pip install "git+https://github.com/MardokHPC/ontopunk.git"   # or: uv tool install "git+https://github.com/MardokHPC/ontopunk.git"
onto --version
onto install-chat
```
From a checkout, `python install_onto.py` runs the same installer with the same flags (`--home`, `--no-agent-rules`, `--no-agent-commands`, `--rules-only`), and `pip install -e .` works the same; `python -m ontopunk` is equivalent when the checkout root is on `PYTHONPATH` and can replace `onto` in every command below. To try the mini example, copy `examples/mini` to a scratch directory first (the commands write `.onto/` local state), then run `onto review`, `onto check` and `onto brief --task "refund retry delay"`. Start a project in a fresh directory:
```bash
onto init --domain billing
onto repos
onto note "Refunds post once per refund id" --domain billing --anchor memory/README.md --source memory/README.md
onto inbox
onto certify 6148153e121c --owner billing-team --domain billing --page refunds --anchors memory/README.md
onto revise billing/refunds --text "Refunds post once per refund id." --owner billing-team
onto check
onto brief --task "refund"
```
`onto note` prints `created note <id>`; `6148153e121c` is the id it prints for that text in a folder with no commits — use the printed id if your folder already has commits. The certified page is written to `memory/billing/refunds.md`. `onto certify <candidate-id>` uses defaults: the owner comes from the domain steward in `memory/<domain>/_domain.md` when `--owner` is omitted, anchors come from the candidate when `--anchors` is omitted, and the slug defaults to the candidate id; one-click Certify in the app uses the same defaults. `onto revise <target>` edits fields and body and certifies in one step (or keeps a draft with `--draft`). `onto repos` lists the repositories initialized with `onto init` (the user-level registry lives in the app config directory, not in the repository).

## Commands

| Piece | Command | Question it answers |
|---|---|---|
| Setup and overview | `onto init --domain NAME`, `onto review`, `onto domain`, `onto domain show NAME` | How is a repository initialized with `memory/` and one domain, and what memory exists by domain and state, with reasons? |
| Inbox and check | `onto inbox`, `onto check` | What waits for a human decision (proposals, needs-review/stale pages, draft pages, count N), and are tracked pages structurally valid, with needs-review/stale pages as information? |
| Brief and search | `onto brief --task "..."`, `onto search "..."` | What does the project already know about this task, with `path:line` citations, and which pages and pending candidates match a query? |
| Propose and extract | `onto note "..."`, `onto learn` | How does an agent propose something it learned without touching tracked pages, and what candidate snippets can be extracted from docs, comments and commits? |
| Queue and page | `onto candidates`, `onto page <domain/slug>` | Which candidates are pending, promoted or dismissed, and what is in one page (sections, anchors, states, anchor diffs)? |
| Human decisions | `onto certify <target>`, `onto revise <target>`, `onto discard <id>` | How does a human promote a candidate, edit and certify a page, or dismiss a candidate proposal (candidate-only)? |
| Desktop app and map data | `onto ui [--repo PATH]`, `onto graph --json` | Opens the Tauri + React + React Flow desktop app for a repository (or shows build instructions), and what is the domain -> page -> anchor graph payload? |
| Installed repositories | `onto repos [add\|remove PATH]` | Which repositories initialized with `onto init` are registered for the desktop app selector, and how to add or remove one? |
| Knowledge layer (gnosis v0.3) | `onto knowledge state`, `onto knowledge inbox`, `onto knowledge graph`, `onto knowledge keys`, `onto knowledge doubt <kp-id> ...`, `onto knowledge resolve <doubt-id> ...` | What is justified, contested, refuted, superseded or affected in the knowledge layer, what is the statement/link graph and the doubt cascade, which local keys exist, and how does a human sign a doubt or a resolution? |
| Chat commands | `onto install-chat` | How are the six slash commands and the auto-discovery rule written to user agent configs (offline, user scope)? |
Every command except `ui` accepts `--json` and prints one versioned envelope; the payloads are documented in [docs/contracts.md](docs/contracts.md). Exit codes are 0 success/clean, 1 validation failure or structural lint, and 2 cannot judge.

## Chat slash commands

Coding agents get six chat slash commands that wrap the same CLI from the repository root: `/onto-note`, `/onto-status` (reads the inbox envelope), `/onto-page`, `/onto-search`, `/onto-brief` and `/onto-check`. There is no chat command to certify, revise or discard: certifying and editing memory are human actions in the CLI or the desktop app. `onto install-chat` (after a pip/uv install) or `python install_onto.py` from a checkout writes the six commands and an auto-discovery rule to the user configuration of OpenCode, Claude Code, Cursor, Google Antigravity and Grok Build (user scope only, no project files, no network); `onto install-chat --json` prints the `ontopunk.install_chat/1` envelope. Details and the exact invocation mapping: [docs/chat.md](docs/chat.md).

## Desktop app

A separate Tauri 2 + React + React Flow program in `ui/`; the CLI needs neither Node nor Rust. The app opens on the inbox ("Needs certification") with Proposals, Needs review and New pages, and shows each card's text, anchors, files and diff with **Certify**, **Edit and certify** and (proposals only) **Discard** actions. Prebuilt unsigned Windows installers come from the GitHub release assets (`ontopunk_2.2.2_x64-setup.exe`) and the CI `ontopunk-windows-nsis` artifact; both are the same unsigned NSIS bundle (no Python is bundled). To build it yourself (Node 26 and the Rust toolchain pinned in `ui/src-tauri/rust-toolchain.toml` are needed only to build):
```bash
cd ui
npm ci
npm run tauri build
```
This writes the unsigned NSIS installer under `ui/src-tauri/target/release/bundle/nsis/` (`ontopunk_2.2.2_x64-setup.exe` in the 2.2.2 build) and the executable `ui/src-tauri/target/release/ontopunk-desktop.exe`; `npm run tauri build -- --no-bundle` produces only the executable. Open a repository with `onto ui --repo .`: `onto ui` looks for the binary in `ONTOPUNK_UI_BIN`, then `ontopunk-desktop` on `PATH`, then on Windows the per-user NSIS install `%LOCALAPPDATA%\ontopunk\ontopunk-desktop.exe` when it exists, then `ui/src-tauri/target/release/ontopunk-desktop(.exe)`, and exits 2 with build instructions when it is missing. The app requires the installed `onto` CLI and Python 3.8+; builds are unsigned, with no code signing, notarization, auto-update or release step (the release asset is attached separately). The app includes a repository selector: the repository name in the header opens a list of repositories registered with `onto init` (stored in the CLI-owned `repos.json` in the OS app config directory), and Setup shows the same **Installed repositories** panel; ready entries open on click, `missing`/`uninitialized` entries stay non-openable with `aria-disabled` and their state label, and the typed path field remains as fallback. Without an open repository (including a saved directory that vanished), the app opens Setup with the selector. The registry is written only by the CLI (`onto init`, `onto repos add`/`remove`), never by the app; the app still writes only `settings.json` and never writes into repositories. The first tab **Knowledge map** (`#/knowledge-map`) is a full-width dedicated React Flow map of gnosis statements and links with a deterministic dependency layout, state cards, proof handles, relation-toned edges and animated red/yellow doubt propagation, a collapsible **Legend** rail on the left, active-cascade and inspector panels, and **Sign a doubt**/**Resolve a doubt** quick actions on the right; the second tab **Knowledge** (`#/knowledge`) shows the gnosis inbox attention sections, computed states with the yellow `affected` flag, proof handles, split red/yellow doubt impact, an automatic gnosis-key selection (fingerprints never shown) and signed human Doubt/Resolve forms with Resolve prefilled after a signed Doubt. As-built notes: [docs/ui.md](docs/ui.md). Screenshots from the 2.0.1 build (2026-12-22):

<img src="showcase/screenshots/16-desktop-inbox.png" width="880" alt="Inbox (start view): one inbox, one count.">
<img src="showcase/screenshots/16-desktop-edit-and-certify.png" width="880" alt="Edit and certify: a human edits fields and body and certifies in one action.">
<img src="showcase/screenshots/16-desktop-inbox-needs-review.png" width="880" alt="Needs review after a code change moved the anchored path#symbol: the page came back to the inbox.">
<img src="showcase/screenshots/16-desktop-graph.png" width="880" alt="Memory map: domains to pages to anchors, shared anchors merged, read-only.">

## Proof

```bash
python -m compileall -q ontopunk tests
python tests/check_repo.py
python -m unittest discover -s tests -p "test_*.py"
python tests/bench_brief.py
python tests/bench_agent_score.py
```
Measured numbers (raw data in `docs/bench/` and the UI build; suite counts and UI build sizes from the 2.2.2 tree, installer size from the v2.2.2 CI build, `--no-bundle` executable size from the v2.0.0 build): 569 unittest tests OK (Python 3.14.8, 1 skipped: symlink creation without privilege on Windows; including the 2.1.0 `onto repos` tests, the 2.1.1 `onto ui` launcher resolution tests and 56 gnosis v0.3 tests); 204 Vitest tests in 16 files and 30 Rust tests (9 unit + 21 integration); Vite build CSS 69.66 kB, JS 643.68 kB (195.77 kB gzip); unsigned Windows NSIS installer 1.28 MiB (1,341,011 bytes, `ontopunk_2.2.2_x64-setup.exe` from the CI `ui-bundle` artifact), `--no-bundle` executable 3,403,264 bytes (3.40 MB, v2.0.0 build). Brief benchmark: 8 tasks at `max_chars` 6000, rendered 1250..3151 chars, 0 truncated, 0 omitted — [docs/bench/brief.json](docs/bench/brief.json); agent A/B arm A 8/8 vs arm B 8/8 — [docs/bench/agent_ab.json](docs/bench/agent_ab.json). CI ([.github/workflows/ci.yml](.github/workflows/ci.yml)): `check` (compileall, repository hygiene), `test` (Python 3.12 on ubuntu-latest, windows-latest and macos-latest; Python 3.8 on ubuntu-22.04; unittest suite, brief benchmark, agent score check), `ui` (ubuntu-22.04, Node 26, pinned Rust 1.99.0, `webkit2gtk-4.1`: typecheck, Vitest, Vite build, `cargo test`, `cargo check`, `tauri build -- --no-bundle`) and `ui-bundle` (windows-latest: `npm ci`, `npm run tauri build`, upload of the unsigned `ontopunk-windows-nsis` artifact; no signing or release step). Core is stdlib `unittest`, offline and deterministic; contract tests lock every JSON envelope; architecture tests keep `core/` free of `cli/` and UI imports and keep `cli/` from writing project files; `tests/test_ui_fixtures.py` proves the committed UI fixtures match core envelopes; `tests/check_repo.py` checks the Python 3.8 grammar, tracked names and text, relative Markdown links in `README.md` and `docs/`, and UI sources.

## Limits

- **Truth is not verified; only hashes are stored, not snapshots.** Certification records owner, anchor bytes and body hashes; whether a page is correct is a human judgement. Any content change to an anchored file that changes its LF-normalized bytes makes the page `needs-review` (comments and whitespace count too; a CRLF-to-LF-only change keeps the same hash). A removed anchor path or symbol makes the page `stale`. A symbol anchor proves the name still resolves, not that its behaviour is unchanged; renames outside the anchored file are not seen. The anchor panel shows the current `git diff HEAD -- <path>` or the last commit, not a diff against the certified bytes. Might change in the future to a more elastic approach.
- **Freshness is informational.** `onto check` is structural lint plus informational `info` rows for `needs-review`, `stale` and draft unresolved-anchor pages; it never blocks a commit. ontopunk has no commit gate, no pre-commit hook, no hook installer and no auto-commit; the app commits nothing. Certification is human-only for now: no chat or agent command certifies, edits or deletes a page.
- **The learned layer is regex extraction, not understanding; scope and cuts.** Snippets and notes are candidates, never facts, until a human certifies them; `included` counts what a brief printed and `feedback` what a human reported, and nothing observes the model. `onto learn` is not a secret scanner: it skips binary files, files over 1 MiB, `.env*`, secret-like paths and private-key blocks, but review what you commit. Declared cuts for v2.0.0: no commit gate or hook installer, no tray badge or popup, no auto-commit or auto-certification, no chat certify/revise/discard command, no page deletion, no regex vocabulary rules, page-to-page semantic link graph, automatic anchor extraction, line-range anchors, semantic search, MCP, LLM, embeddings, cross-repo memory, signed installers or auto-update.
- **Gnosis v0.3 is an optional layer with local operational limits.** Knowledge pages, evidence manifests, sealed objects and signed events are tracked plain text; the kernel is deterministic and offline. Key creation, vocabulary/root/proof object authoring and knowledge page/evidence writing exist as core service functions only: there is no CLI or UI authoring for them and no bundle export CLI yet. `onto check` and the anchor-page inbox ignore knowledge pages, so their states come only from `onto knowledge state` (and the Knowledge tab); the Knowledge tab selects a local human key and signs Doubt/Resolve, and the Knowledge map is a read-only React Flow graph of statements, links and the red/yellow doubt cascade. Keys live in the user config directory `gnosis-keys/` and are never tracked; losing them loses that signing identity. The layer is not a theorem prover, has no LLM, embeddings or network, and never auto-resolves contradictions.
- **Python 3.8, other operating systems and the desktop app are verified in CI only.** The 3.8 grammar check exists and CI runs Python 3.8 on ubuntu-22.04 plus Python 3.12 on Linux, Windows and macOS; on the development machine only Windows was exercised. The desktop app, the `--no-bundle` executable and the NSIS installer were built on Windows only; macOS and Linux are not verified locally, and the CI `ui` job builds and tests the app on ubuntu-22.04 while `ui-bundle` builds the Windows installer. Builds are unsigned, with no code signing, notarization or auto-update; Windows NSIS is the only bundle target. Node 26 and Rust 1.99.0 are needed only to build; the app still requires the installed `onto` CLI and Python 3.8+. The v1.0.0 visual sign-off was given on 2026-12-21; the v2.0.0 inbox visual sign-off was given on 2026-12-22, and the v2 screenshots were refreshed from the 2.0.1 build. The 2.1.0 repository selector is covered by SSR markup tests, not by a new visual sign-off or screenshots; the 2.1.1 launcher fix records no new visual sign-off or screenshots either. The app renders working-tree state on demand (no file watcher), the memory map is read-only, and there is no prose editor beyond the minimal edit-and-certify editor and no page deletion; see [docs/ui.md](docs/ui.md).

## Truth, stated plainly

**It is not a guarantee.** A conservative check that says which certified pages need a human look, and why.

- **Releases and CI.** `v1.0.0` (2026-12-21), `v2.0.0` (2026-12-22), `v2.0.1` (2026-12-22), `v2.1.0` (2026-12-23), `v2.1.1` (2026-12-24), `v2.2.0` (2026-12-30), `v2.2.1` (2026-12-31) and `v2.2.2` (2026-12-31) are tagged GitHub releases; what each carries is in [Status](#status). The `v2.2.0` tagged run 52855998230 had every job green except the macOS test leg, which was cancelled; the `v2.2.1` runs 52860277628 (tag) and 52860272067 (main) and the `v2.2.2` runs 52989044629 (tag) and 52989040599 (main) are fully green on every job. CI runs a Python 3.8 leg (ubuntu-22.04) guarded by the Python 3.8 grammar check in `tests/check_repo.py`; Python 3.8 is not installed on the development machine, and the 2.1.0, 2.1.1, 2.2.0, 2.2.1 and 2.2.2 changes are verified locally on Windows (569 unittest tests OK).
- **The product is ordered memory, not a commit blocker.** The agent proposes through the CLI or six chat commands; the human decides in the desktop app or CLI; one inbox combines pending proposals, certified pages needing review and draft pages. Freshness states are informational and never block a commit. The v1.0.0 history included a commit gate; v2.0.0 removed it from the product.
- **It does not beat existing tools on capability, and the brief did not prove agents better.** Code-coupled documentation and agent-memory tools already cover the pieces; the bet is packaging and workflow, not a capability no one else has. Measured in M7: arm A 8/8 vs arm B 8/8 on 8 tasks, no measured advantage on this small sample. The owner decision v4.12 keeps the brief as a product feature and does not block release on the A/B; the raw result stays recorded as measured data in [docs/bench/agent_ab.json](docs/bench/agent_ab.json).

## Things to keep in mind

- Freshness is informational: `onto check` and the inbox show `needs-review` and `stale` pages as information, never as a blocker; ontopunk never writes hooks or commits.
- One inbox, one count: `onto inbox`, the desktop app and chat `/onto-status` all read the same `ontopunk.inbox/1` envelope.
- Hashes are not snapshots: the anchor panel shows the current `git diff HEAD -- <path>` or the last commit, not a diff against the certified bytes.
- A symbol anchor proves the name still resolves, not that the behaviour is unchanged; renames outside the anchored file are not seen.
- Whitespace changes the hash: any content change to an anchored file that changes its LF-normalized bytes makes the page `needs-review`; a CRLF-to-LF-only change keeps the same hash.

## Development showcase

The dated [development showcase](showcase/README.md) records the loop and implementation of QDev from Q-Protokol as it happened: contract versions, milestone entries 01-15 as history, [entry 16](showcase/16-v2-pivot.md) for the v2.0.0 pivot and its v2.0.1 follow-up, [entry 17](showcase/17-repo-selector.md) for the 2.1.0 repository selector and its 2.1.1 launcher follow-up, [entry 18](showcase/18-gnosis-v0-3.md) for the gnosis v0.3 knowledge layer and Knowledge map, and the desktop screenshots.

## Status

`v1.0.0` was released on 2026-12-21 (tag `v1.0.0`, GitHub release). `v2.0.0` was released on 2026-12-22 (tag `v2.0.0`, GitHub release; ordered memory: commit gate removed from the product, one inbox, human-only certification, `onto revise`, six chat slash commands, unsigned Windows NSIS installer). `v2.0.1` was released on 2026-12-22 (tag `v2.0.1`, GitHub release with the unsigned Windows installer asset `ontopunk_2.0.1_x64-setup.exe`, 1,328,105 bytes): it adds `onto install-chat` for pip/uv installs and keeps `python install_onto.py` for clones. `v2.1.0` was released on 2026-12-23 (tag `v2.1.0`, GitHub release with the unsigned Windows installer asset `ontopunk_2.1.0_x64-setup.exe`, 1,329,181 bytes): it adds `onto repos`, the user-level `repos.json` registry and the repository selector in the desktop app. `v2.1.1` was released on 2026-12-24 (tag `v2.1.1`, GitHub release with the unsigned Windows installer asset `ontopunk_2.1.1_x64-setup.exe`, 1,329,182 bytes): `onto ui` now finds the Windows installed app (`%LOCALAPPDATA%\ontopunk\ontopunk-desktop.exe`) before the repository build. Version 2.2.0 was released on 2026-12-30 (tag `v2.2.0`, GitHub release with the unsigned Windows installer asset `ontopunk_2.2.0_x64-setup.exe`, 1,339,865 bytes): it adds the optional gnosis v0.3 knowledge layer, the `onto knowledge state|inbox|graph|keys|doubt|resolve` commands, the desktop **Knowledge** view and **Knowledge map** with signed human Doubt/Resolve actions, and a 26-method bridge allowlist. Version 2.2.1 was released on 2026-12-31 (tag `v2.2.1` at `cf77ebc`, green CI on the tagged commit and on main, GitHub release with the unsigned Windows installer asset `ontopunk_2.2.1_x64-setup.exe`, 1,340,234 bytes, sha256 `b61b9df7fdcca02fbcdf6a19d8a1d07b0074d82968e57d7d8adb80b52bf51fba`): it fixes repeated gnosis Doubt after a resolution (a second Doubt reopens the statement). Version 2.2.2 was released on 2026-12-31 (tag `v2.2.2` at `65abfda`, green CI on the tagged commit and on main, GitHub release with the unsigned Windows installer asset `ontopunk_2.2.2_x64-setup.exe`, 1,341,011 bytes, sha256 `61abd136318653bf6ac095f33237a788b55f5bbefe867d88ba3cf5f5f4fd7a25`): it reorders the desktop tabs: Knowledge map first on the left and Knowledge second; the initial route stays the inbox.

## Requirements, license and docs

Python 3.8+ standard library and git; no network and no third-party dependencies; the checks never run your tests or benchmarks. License: MIT ([LICENSE](LICENSE)); Copyright (c) 2026 MardokHPC

Docs map: [contracts](docs/contracts.md) (service API and JSON payloads), [format](docs/format.md), [freshness](docs/freshness.md), [ranking](docs/ranking.md), [learn](docs/learn.md), [chat slash commands](docs/chat.md), [desktop app (as built)](docs/ui.md), [gnosis specification](spec/README.md) and [gnosis v0.3](spec/gnosis.md); benchmarks [brief.json](docs/bench/brief.json), [agent_ab.json](docs/bench/agent_ab.json); example [examples/mini/README.md](examples/mini/README.md); memory format notes [memory/README.md](memory/README.md); showcase [showcase/README.md](showcase/README.md); packaging [CHANGELOG.md](CHANGELOG.md), [CONTRIBUTING.md](CONTRIBUTING.md).

<details>
<summary>Repository structure</summary>

```text
ontopunk/
├── ontopunk/               # core/ service layer (format, anchors, freshness, store, ranking, brief, graph, learn, usage, checks, gitscan, inbox, repos, gnosis*, service, jsonfmt), cli/ front end, install_chat.py (chat installer)
├── ui/                     # desktop app: Tauri 2 + React 19 + React Flow; src/; src-tauri/ Rust bridge, tests, lockfiles, icons, NSIS bundle config
├── spec/                   # gnosis v0.3 charter, decisions, normative spec and offline test vectors (a-f)
├── memory/ examples/       # own tracked memory pages (dogfooding); mini/ copy-paste example and bench-repo/ benchmark fixture
├── docs/ showcase/ assets/ # contracts, format, freshness, ranking, learn, chat, ui, bench/; showcase entries and screenshots; badges/ and hero/
├── tests/                  # unittest suite, contract and architecture tests, check_repo.py, bench scripts, fixtures
├── install_onto.py  .github/workflows/ci.yml  pyproject.toml
└── README.md  CHANGELOG.md  CONTRIBUTING.md  LICENSE  .gitignore  .gitattributes
```

</details>
