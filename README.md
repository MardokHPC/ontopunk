# ontopunk

Local plain-text memory scaffold for repositories worked on by coding agents: tracked `memory/` pages anchored to code, human-only certification, a stdlib-only CLI (`onto`), one review inbox, and a desktop app.

> **Your agent's memory rots while the code moves.**

<img src="assets/badges/python-3-8-plus.svg" alt="Python 3.8+"> <img src="assets/badges/dependencies-0.svg" alt="dependencies 0"> <img src="assets/badges/no-network-in-checks.svg" alt="no network in checks"> <img src="assets/badges/mit.svg" alt="MIT"> <img src="assets/badges/version-1-0-0.svg" alt="version 1.0.0">

<img src="assets/hero/loop.gif" width="880" alt="Animation of the ontopunk loop: an agent proposes with onto note; the proposal lands in the inbox; a human certifies it to memory/<domain>/<slug>.md with anchor and body hashes; a code change moves the path#symbol anchor and the page becomes needs-review in the inbox until a human re-certifies it.">

*One loop: `onto note` -> inbox -> human `onto certify` (or edit and certify) -> code change -> `needs-review` in the inbox -> re-certify.*

## What it is / What it is not

| What it is | What it is not |
|---|---|
| A local plain-text memory scaffold in the repository | A documentation platform, wiki or hosted service |
| A stdlib-only Python CLI (`onto`) and a desktop app in `ui/` | An agent runtime, memory API or MCP server |
| Tracked pages anchored to code and certified by a human | A semantic search engine or knowledge graph |
| One inbox "Needs certification": agent proposals, needs-review/stale pages and draft pages | A commit gate, pre-commit hook or hook installer |
| A cited, budgeted brief for any coding agent (`onto brief`) | A guarantee that memory is true |
| A local tool with no account, no keys and no network in checks | An auto-commit or auto-certification system |

Use it when you want project knowledge that lives in the repository as plain text, reviewed like code, with human-only certification and one review inbox on top of your agent, `AGENTS.md` and `pre-commit`.

## The loop

1. `onto note "..." --domain D --anchor A` — an agent records something it learned as a candidate in `.onto/notes.jsonl`; no tracked page is touched.
2. `onto inbox` — one inbox combines pending proposals, certified pages whose anchors or bytes changed (`needs-review`/`stale`) and draft pages ("New pages").
3. `onto certify <target>` or `onto revise <target>` — a human promotes a candidate, edits and certifies, or re-stamps a page to `memory/<domain>/<slug>.md`; the page stores anchor and body hashes.
4. Code change — the anchored `path#symbol` changes; the page becomes `needs-review` (or `stale`) in the inbox and in `onto check` as information. Nothing blocks a commit.

## Why it exists

| Agent failure mode | What ontopunk adds |
|---|---|
| The agent writes memory and the code moves on | Anchors (`path#symbol`) and content hashes flag every certified page whose anchor or bytes changed, and the inbox surfaces it with reasons |
| Nobody reviews what the agent wrote | Human-only certification: notes and snippets are candidates, never facts, until a human certifies them |
| Stale pages go unnoticed | `onto check` and the inbox report needs-review and stale pages as information; nothing blocks a commit |
| A hosted memory API means an account and keys | Plain text in the repository and a stdlib-only CLI; no network in checks |

## Quickstart

From the ontopunk checkout (Python 3.8+ standard library only, no third-party packages):

```bash
pip install -e .
onto --version
```

`python -m ontopunk` is equivalent when the checkout root is on `PYTHONPATH`, and can replace `onto` in every command below. To try the mini example, copy `examples/mini` to a scratch directory first (the commands write `.onto/` local state), then run `onto review`, `onto check` and `onto brief --task "refund retry delay"`.

Start a project in a fresh directory:

```bash
onto init --domain billing
onto note "Refunds post once per refund id" --domain billing --anchor memory/README.md --source memory/README.md
onto certify 6148153e121c --owner billing-team --domain billing --page refunds --anchors memory/README.md
onto inbox
onto check
onto brief --task "refund"
```

`onto note` prints `created note <id>`; `6148153e121c` is the id it prints for that text in a folder with no commits — use the printed id if your folder already has commits. The certified page is written to `memory/billing/refunds.md`; edit it with real content and run `onto certify billing/refunds` to re-stamp it, or use `onto revise billing/refunds --body-file body.md` to edit and certify in one step. `onto certify <candidate-id>` uses defaults: the owner comes from a domain steward in `memory/<domain>/_domain.md` when `--owner` is omitted, and anchors come from the candidate when `--anchors` is omitted. One-click Certify in the app uses the same defaults.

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

## Desktop app

The desktop app is a separate Tauri 2 + React + React Flow program in `ui/`; the CLI needs neither Node nor Rust. Build with `cd ui && npm ci && npm run tauri build -- --no-bundle`, then open a repository with `onto ui --repo .` (`python -m ontopunk ui --repo .` is equivalent). `--repo <path>` is the repository folder to open; `onto ui` looks for the binary in `ONTOPUNK_UI_BIN`, then `ontopunk-desktop` on `PATH`, then `ui/src-tauri/target/release/ontopunk-desktop(.exe)`, and exits 2 with build instructions when it is missing. Node 26 and the Rust toolchain (pinned in `ui/src-tauri/rust-toolchain.toml`) are needed only to build; the app still requires the installed `onto` CLI and Python 3.8+. As-built notes and screenshots: [docs/ui.md](docs/ui.md).

![ontopunk desktop dashboard: memory counts by state and domain, needs-attention list, draft pages and pending candidates](showcase/screenshots/15-desktop-dashboard.png)

*Desktop dashboard: counts by state and domain, stale and needs-review pages first with reasons, pending candidates.*

![ontopunk memory map: domains to pages to anchors as a read-only React Flow graph with state shapes and a legend](showcase/screenshots/15-desktop-graph.png)

*Memory map: domains -> pages -> anchors, shared anchors merged, state colours and shapes, legend and filters; read-only.*

## Proof

```bash
python -m compileall -q ontopunk tests
python tests/check_repo.py
python -m unittest discover -s tests -p "test_*.py"
python tests/bench_brief.py
python tests/bench_agent_score.py
```

Measured numbers (raw data in `docs/bench/` and the UI build): 458 unittest tests OK (v2 core); 154 Vitest tests in 11 files and 27 Rust tests (8 unit + 19 integration) at `v1.0.0`; brief benchmark 8 tasks at `max_chars` 6000, rendered 1250..3151 chars, memory 351..1212 chars, 0 truncated, 0 omitted — [docs/bench/brief.json](docs/bench/brief.json); agent A/B arm A 8/8 vs arm B 8/8 (old threshold not met; recorded data, not a release gate) — [docs/bench/agent_ab.json](docs/bench/agent_ab.json).

CI: [.github/workflows/ci.yml](.github/workflows/ci.yml) defines a `check` job, a `test` matrix (ubuntu-latest, windows-latest and macos-latest on Python 3.12; ubuntu-22.04 on Python 3.8) running the unittest suite, the brief benchmark and the agent score check, and a `ui` job (ubuntu-22.04, Node 26, pinned Rust 1.99.0, `webkit2gtk-4.1` packages) running `npm ci`, `npm run typecheck`, `npm test`, `npm run build`, `cargo test`, `cargo check` and `npm run tauri build -- --no-bundle`; a commented `ui-bundle` job records the unsigned bundles cut from `v1.0.0`.

- **Tests:** core is stdlib `unittest`, offline and deterministic (no wall-clock, no unseeded randomness, no network); contract tests lock every JSON envelope; architecture tests keep `core/` free of `cli/` and UI imports and keep `cli/` from writing project files. `tests/test_ui_fixtures.py` proves the committed UI fixtures match core envelopes. Desktop checks, from `ui/`: `npm ci`, `npm run typecheck`, `npm test`, `npm run build`, `cargo test --manifest-path src-tauri/Cargo.toml`, `cargo check --manifest-path src-tauri/Cargo.toml`, `npm run tauri build -- --no-bundle`.
- **Hygiene:** `tests/check_repo.py` compiles every Python source under `ontopunk/`, `tests/` and `examples/` against the Python 3.8 grammar, checks tracked file names for local-layer names and `.onto/`/`Qbench/` paths, scans tracked text for drive-letter paths, non-noreply email addresses and copyright holders other than the public handle, verifies relative Markdown links in `README.md` and `docs/`, and scans `ui/src/` and `ui/src-tauri/src/` for forbidden remote/network patterns and required lockfiles.
- **Bench commands:** `python tests/bench_brief.py` rebuilds `docs/bench/brief.json` from `examples/bench-repo` in temporary repositories and passes. `python tests/bench_agent_score.py` validates the schema and consistency of `docs/bench/agent_ab.json`, reports arm A 8/8 vs arm B 8/8 and exits 0 when the file is valid; there is no threshold gate.

## Limits

- **Truth is not verified; only hashes are stored, not snapshots.** Certification records owner, anchor bytes and body hashes; whether a page is correct is a human judgement. Any content change to an anchored file that changes its LF-normalized bytes makes the page `needs-review` (comments and whitespace count too; a CRLF-to-LF-only change keeps the same hash). A removed anchor path or symbol makes the page `stale`. A symbol anchor proves the name still resolves, not that its behaviour is unchanged; renames outside the anchored file are not seen. The anchor panel shows the current `git diff HEAD -- <path>` or the last commit, not a diff against the certified bytes.
- **Freshness is informational.** `onto check` is structural lint plus informational `info` rows for `needs-review`, `stale` and draft unresolved-anchor pages; it never blocks a commit. ontopunk has no commit gate, no pre-commit hook or delegate, no `--staged` mode, no index-versus-working-tree split and no `--no-verify` story; the app commits nothing. Certification is human-only: no chat or agent command certifies, edits or deletes a page.
- **The learned layer is regex extraction, not understanding.** Snippets and notes are candidates, never facts, until a human certifies them. `included` counts what a brief printed and `feedback` what a human reported; nothing observes the model.
- **The brief did not show an advantage in the M7 A/B.** 8 tasks on `examples/bench-repo`, one fresh session per arm per task: arm A (starts with `onto brief --task "<prompt>"`) 8/8, arm B (same task text, no brief) 8/8; arm B had full read access to the repository copy, including `memory/`, and flagged stale, draft and needs-review pages itself. One agent (dev subagent, model `opencode-go/deepseek-v4.1-flash`), one fixture, one run per arm per task: small N, no statistical claims. The owner decision v4.12 (2026-12-21) amended the kill criterion: the brief stays a product feature and the A/B result is recorded data, not a release gate (the old threshold arm A >= 7/8 and strictly better than arm B is not met; [docs/bench/agent_ab.json](docs/bench/agent_ab.json)).
- **Python 3.8, other operating systems and the desktop app are verified in CI only.** The 3.8 grammar check exists and CI runs Python 3.8 on ubuntu-22.04 plus Python 3.12 on Linux, Windows and macOS; on the development machine only Windows was exercised. The desktop app was built and run on Windows only; macOS and Linux are not verified locally, and the CI `ui` job builds and tests the app on ubuntu-22.04. Builds are unsigned, with no installers or bundles (`bundle.active` is false). Node 26 and Rust 1.99.0 are needed only to build; the app still requires the installed `onto` CLI and Python 3.8+. The owner's visual sign-off was given on 2026-12-21. The app renders working-tree state on demand (no file watcher), the memory map is read-only, and there is no prose editor or page deletion; see [docs/ui.md](docs/ui.md).
- **Scope and cuts.** `onto learn` is not a secret scanner: it skips binary files, files over 1 MiB, `.env*`, secret-like paths and private-key blocks, but review what you commit. Declared cuts for v1.0: no regex vocabulary rules, page-to-page semantic link graph, automatic anchor extraction, line-range anchors, semantic search, MCP, LLM or embeddings, cross-repo memory, hook installer.

## Truth, stated plainly

- **`v1.0.0` is released.** Tag `v1.0.0` and GitHub release on a commit with green CI (owner go and visual sign-off, 2026-12-21). M1–M8 are delivered: core and CLI, page format, anchors, freshness, candidates and certification, ranking, brief, search, feedback, learn, ontopunk's own memory, docs, packaging, the M7 benchmarks and dogfooding proof, and the M8 desktop app in `ui/`. The v1.0.0 history included a commit gate; the v2.0.0 line removes it and moves to one review inbox.
- **It does not beat existing tools on capability.** Code-coupled documentation with verify gates and agent-memory tools already cover the pieces. The bet is packaging and workflow, not a capability no one else has.
- **The brief did not prove agents better.** Measured in M7: arm A 8/8 vs arm B 8/8 on 8 tasks, no measured advantage on this small sample. The owner decision v4.12 keeps the brief as a product feature and does not gate release on the A/B; the raw result stays recorded as measured data in [docs/bench/agent_ab.json](docs/bench/agent_ab.json).
- **CI is green, and Python 3.8 is tested in CI.** The first full run passed on 2026-12-21; CI runs a Python 3.8 leg (ubuntu-22.04) and it passes, guarded by a Python 3.8 grammar check in `tests/check_repo.py`; Python 3.8 is not installed on the development machine.
- **It is not a guarantee.** A conservative check that says which certified pages need a human look, and why.

## Things to keep in mind

- Hashes are not snapshots: the anchor panel shows the current `git diff HEAD -- <path>` or the last commit, not a diff against the certified bytes.
- Freshness is informational: `onto check` and the inbox show `needs-review` and `stale` pages as information, never as a commit blocker; ontopunk never writes hooks or commits.
- One inbox, one count: `onto inbox`, the desktop app and chat `/onto-status` all read the same `ontopunk.inbox/1` envelope.
- A symbol anchor proves the name still resolves, not that the behaviour is unchanged; renames outside the anchored file are not seen.
- `onto learn` is regex, not understanding: snippets and notes are candidates until a human certifies them.
- Whitespace changes the hash: any content change to an anchored file that changes its LF-normalized bytes makes the page `needs-review`; a CRLF-to-LF-only change keeps the same hash.

## Development showcase

The dated [development showcase](showcase/README.md) records the project loop as it happened: contract versions, milestone entries, the blocked commit and the desktop app screenshots.

## Status

`v1.0.0` is released (tag `v1.0.0`, GitHub release, 2026-12-21); the `v2.0.0` line (ordered memory: commit gate removed, one inbox, human-only certification, `onto revise`) is in progress.

## Requirements, license and docs

Python 3.8+ standard library and git; no network and no third-party dependencies; the checks never run your tests or benchmarks. License: MIT ([LICENSE](LICENSE)); Copyright (c) 2026 MardokHPC

Docs map: [contracts](docs/contracts.md) (service API and JSON payloads), [format](docs/format.md), [freshness](docs/freshness.md), [ranking](docs/ranking.md), [learn](docs/learn.md), [desktop app (as built)](docs/ui.md); benchmarks [brief.json](docs/bench/brief.json), [agent_ab.json](docs/bench/agent_ab.json); example [examples/mini/README.md](examples/mini/README.md); memory format notes [memory/README.md](memory/README.md); showcase [showcase/README.md](showcase/README.md); packaging [CHANGELOG.md](CHANGELOG.md), [CONTRIBUTING.md](CONTRIBUTING.md).

<details>
<summary>Repository structure</summary>

```text
ontopunk/
├── ontopunk/               # core/ service layer (format, anchors, freshness, store, ranking, brief, graph, learn, usage, checks, gitscan, inbox, service, jsonfmt) and cli/ argparse front end
├── ui/                     # M8 desktop app: Tauri 2 + React 19 + React Flow; src/ views, components, graph, lib, styles, fixtures; src-tauri/ Rust bridge, tests, lockfiles
├── memory/                 # ontopunk's own tracked memory pages (dogfooding)
├── examples/               # mini/ copy-paste project; bench-repo/ benchmark fixture (tasks, answer key)
├── docs/                   # contracts, format, freshness, ranking, learn, ui; bench/ (brief.json, agent_ab.json)
├── showcase/               # dated development showcase: README.md index, entries, screenshots
├── assets/                 # badges/ static SVG badges; hero/ (loop.gif, loop-poster.png)
├── tests/                  # unittest suite, contract and architecture tests, check_repo.py, bench_brief.py, bench_agent_score.py, fixtures
├── .github/workflows/ci.yml  pyproject.toml  # CI; setuptools, requires-python >= 3.8, dependencies = [], script onto
└── README.md  CHANGELOG.md  CONTRIBUTING.md  LICENSE  .gitignore  .gitattributes
```

</details>
