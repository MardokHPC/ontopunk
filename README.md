# ontopunk

Local plain-text memory scaffold for repositories worked on by coding agents: tracked `memory/` pages anchored to real code, a stdlib-only Python CLI (`onto`) that serves a cited, budgeted brief, flags pages whose anchors changed and blocks commits that touch anchors of certified pages until the page is reviewed, and a desktop app (Tauri + React + React Flow) in `ui/`.

<img src="assets/badges/python-3-8-plus.svg" alt="Python 3.8+"> <img src="assets/badges/dependencies-0.svg" alt="dependencies 0"> <img src="assets/badges/no-network-in-checks.svg" alt="no network in checks"> <img src="assets/badges/mit.svg" alt="MIT"> <img src="assets/badges/version-1-0-0.svg" alt="version 1.0.0">

## Honesty first

| What you might assume | What is true now |
|---|---|
| It is a finished product | Version `1.0.0` is prepared; the release (tag `v1.0.0`) is pending the owner's explicit go and green CI on that commit (this repository has no remote yet and CI has never run). M1–M8 are delivered: core and CLI, page format, anchors, freshness, candidates and certification, ranking, brief, search, feedback, learn, the commit gate, ontopunk's own memory, docs, packaging, the M7 benchmarks and dogfooding proof, and the M8 desktop app in `ui/`. The owner amended the M7 kill criterion (v4.12, 2026-12-21): the brief is a product feature and the 8-task A/B (arm A 8/8 vs arm B 8/8) stays recorded as measured data. |
| It beats existing tools on capability | No. Swimm (code-coupled docs with a verify gate) plus Letta or Claude Code auto memory already cover the pieces. The bet is packaging and workflow: one repo-local, zero-dependency tool with human-only certification, content-hash freshness and a commit gate, not a capability no one else has. |
| The brief makes agents better | Measured in M7: arm A 8/8 vs arm B 8/8 on 8 tasks, no measured advantage on this small sample. The owner decision v4.12 keeps the brief as a product feature and does not gate release on the A/B; the raw result stays recorded as measured data in [docs/bench/agent_ab.json](docs/bench/agent_ab.json). |
| There is a desktop app | Yes, built in M8: a Tauri + React + React Flow desktop app in `ui/`, launched by `onto ui [--repo PATH]`. Builds are unsigned with no installers or bundles; Node 26 and Rust are needed only to build, not at runtime. As-built notes and screenshots: [docs/ui.md](docs/ui.md). |
| CI is green | The workflow exists and has never run on GitHub (this repository has no remote yet). It defines `check`, a `test` matrix, and a `ui` job (ubuntu-22.04, Node 26, pinned Rust 1.99.0, webkit2gtk-4.1 packages) that runs `npm ci`, typecheck, Vitest, Vite build, `cargo test`, `cargo check` and `tauri build --no-bundle`. Locally the core checks and the UI checks pass; the A/B score check validates the file and reports the outcome without a threshold gate. |
| Python 3.8 is tested | The source is guarded by a Python 3.8 grammar check in `tests/check_repo.py` and CI declares a 3.8 leg, but that leg has not run on GitHub and Python 3.8 is not installed on the development machine. |

## What it is

| Piece | Command | Question it answers |
|---|---|---|
| Memory pages and anchors | `onto check` | Are the tracked pages structurally valid, and do certified pages still match the code they cite? |
| Dashboard | `onto review` | What memory exists by domain and state, with reasons, and what is pending? |
| Domains | `onto domain`, `onto domain show NAME` | Which domains exist, with steward, scope and page counts? |
| Cited brief | `onto brief --task "..."` | What does the project already know about this task, with `path:line` citations? |
| Search | `onto search "..."` | Which pages and pending candidates match a query, ranked by authority and freshness? |
| Agent note | `onto note "..."` | How does an agent propose something it learned without touching tracked pages? |
| Extraction | `onto learn` | What candidate snippets can be extracted from docs, comments and commits? |
| Review queue | `onto candidates` | Which candidate notes and snippets are pending, promoted or dismissed? |
| Human certification | `onto certify <target>` | How does a human promote a candidate or re-stamp a page after review? |
| Discard | `onto discard <id>` | How is a candidate dismissed permanently? |
| Feedback | `onto feedback <target> helpful\|unhelpful` | Did a page help? (local counter) |
| Page detail | `onto page <domain/slug>` | What is in one page: sections with line numbers, anchors, states and anchor diffs? |
| Commit gate | `onto check --staged` | Does this commit touch an anchor of a certified page without the page being re-certified? |
| Memory map data | `onto graph --json` | What is the domain -> page -> anchor structure for the desktop memory map? |
| Desktop app | `onto ui [--repo PATH]` | Opens the Tauri + React + React Flow desktop app for a repository (or shows build instructions when the binary is missing). |

## Quickstart

```bash
# from the ontopunk checkout: Python 3.8+ standard library only, no third-party packages
pip install -e .
onto --version
```

`python -m ontopunk` is equivalent when the checkout root is on `PYTHONPATH`, and can replace `onto` in every command below.

Try the mini example: copy the `examples/mini` folder to a scratch directory first (the commands write `.onto/` local state), then run:

```bash
onto review
onto check
onto brief --task "refund retry delay"
```

Start a project in a fresh directory:

```bash
onto init --domain billing
onto note "Refunds post once per refund id" --domain billing --anchor memory/README.md --source memory/README.md
onto certify 6148153e121c --owner billing-team --domain billing --page refunds --anchors memory/README.md
onto check
onto brief --task "refund"
```

`onto note` prints `created note <id>`; `6148153e121c` is the id it prints for that text in a folder with no commits. Use the printed id if your folder already has commits. The certified page is written to `memory/billing/refunds.md`; edit it with real content and run `onto certify billing/refunds` to re-stamp it.

With the pre-commit delegate installed ([docs/gate.md](docs/gate.md)), every commit runs `onto check --staged`: a staged change to an anchor of a certified page blocks the commit until the page is re-certified and staged.

### Desktop app (optional)

The desktop app is a separate Tauri program in `ui/`; the CLI itself needs neither Node nor Rust. To build it and open a repository:

```bash
cd ui
npm ci
npm run tauri build -- --no-bundle
cd ..
onto ui --repo .
```

`python -m ontopunk ui --repo .` is equivalent. `--repo <path>` is the repository folder to open; `onto ui` looks for the binary in `ONTOPUNK_UI_BIN`, then `ontopunk-desktop` on `PATH`, then `ui/src-tauri/target/release/ontopunk-desktop(.exe)`, and exits 2 with build instructions when it is missing. Node 26 and the Rust toolchain (pinned in `ui/src-tauri/rust-toolchain.toml`) are needed only to build the app, not at runtime; the app still requires the installed `onto` CLI and Python 3.8+. As-built notes: [docs/ui.md](docs/ui.md).

![ontopunk desktop dashboard: memory counts by state and domain, needs-attention list, draft pages and pending candidates](showcase/screenshots/15-desktop-dashboard.png)

*Desktop dashboard: counts by state and domain, stale and needs-review pages first with reasons, pending candidates.*

![ontopunk memory map: domains to pages to anchors as a read-only React Flow graph with state shapes and a legend](showcase/screenshots/15-desktop-graph.png)

*Memory map: domains -> pages -> anchors, shared anchors merged, state colours and shapes, legend and filters; read-only.*

## What it is not / When to use it

| What it is not | When to use it |
|---|---|
| A documentation platform, wiki or hosted service | You want project knowledge that lives in the repository as plain text and is reviewed like code |
| An agent runtime, memory API or MCP server | You already run any coding agent and want it to read a cited brief and propose notes through a CLI |
| A semantic search engine or knowledge graph | You want deterministic, offline ranking over a small set of owned pages anchored to code |
| A replacement for `AGENTS.md`, your agent's own memory or `pre-commit` | You want a commit gate on memory and a human review loop on top of them |
| A guarantee that memory is true | You want a conservative check that says which certified pages need a human look, and why |

## Limits

- **Truth is not verified.** Certification records owner, anchor bytes and body hashes; whether a page is correct is a human judgement. Any content change to an anchored file that changes its LF-normalized bytes makes the page `needs-review` (comments and whitespace count too; a CRLF-to-LF-only change keeps the same hash). A removed anchor path or symbol makes the page `stale`. A symbol anchor proves the name still resolves, not that its behaviour is unchanged; renames outside the anchored file are not seen.
- **Only hashes are stored, not snapshots.** The anchor panel shows the current `git diff HEAD -- <path>` or the last commit, not a diff against the certified bytes.
- **Index and working tree differ.** `onto check --staged` judges the git index; `onto check` and the app show the working tree. `git commit --no-verify` bypasses the gate and is not logged. Installing the pre-commit delegate is a local human step; ontopunk never writes `.git/hooks` or `.git/qprotocol`.
- **The learned layer is regex extraction, not understanding.** Snippets and notes are candidates, never facts, until a human certifies them. `included` counts what a brief printed and `feedback` what a human reported; nothing observes the model.
- **The brief did not show an advantage in the M7 A/B.** 8 tasks on `examples/bench-repo`, one fresh session per arm per task: arm A (starts with `onto brief --task "<prompt>"`) 8/8, arm B (same task text, no brief) 8/8. Arm B had full read access to the repository copy, including `memory/`, and flagged stale, draft and needs-review pages itself. One agent (dev subagent, model `opencode-go/deepseek-v4.1-flash`), one fixture, one run per arm per task: small N, no statistical claims. The owner decision v4.12 (2026-12-21) amended the kill criterion: the brief stays a product feature and the A/B result is recorded data, not a release gate (the old threshold arm A >= 7/8 and strictly better than arm B is not met; [docs/bench/agent_ab.json](docs/bench/agent_ab.json)). Legs (a) and (c) remain quality evidence and passed: the gate benchmark matched 23/23 with 0 wrong blocks and 0 wrong allows, and a real commit (`fcc93b6`, deduplicating git subprocess error handling in `ontopunk/core/gitscan.py`) was blocked by `onto check --staged` (`gate/commit-gate` needs-review, `anchor-changed ontopunk/core/gitscan.py#staged_changed_paths`), fixed by re-certifying the page and staging it, then committed.
- **Python 3.8 and other operating systems are not verified locally.** The 3.8 grammar check and the CI matrix exist; the CI workflow has never run on GitHub, and only Windows was exercised on the development machine.
- **Desktop app limits.** The app was built and run on Windows only; macOS and Linux are not verified locally, and the CI `ui` job has never run (no remote). Builds are unsigned, with no installers or bundles (`bundle.active` is false). Node 26 and Rust 1.99.0 are needed only to build; the app still requires the installed `onto` CLI and Python 3.8+. The owner's visual sign-off is pending. The app renders working-tree state on demand (no file watcher), the memory map is read-only, and there is no prose editor or page deletion; see [docs/ui.md](docs/ui.md).
- **`onto learn` is not a secret scanner.** It skips binary files, files over 1 MiB, `.env*`, secret-like paths and private-key blocks, but review what you commit.
- **Declared cuts for v1.0:** no regex vocabulary rules, page-to-page semantic link graph, automatic anchor extraction, line-range anchors, semantic search, MCP, LLM or embeddings, cross-repo memory, hook installer.

## Quality

```bash
python -m compileall -q ontopunk tests
python tests/check_repo.py
python -m unittest discover -s tests -p "test_*.py"
python tests/bench_gate.py
python tests/bench_agent_score.py
```

Desktop app, from `ui/`:

```bash
npm ci
npm run typecheck
npm test
npm run build
cargo test --manifest-path src-tauri/Cargo.toml
cargo check --manifest-path src-tauri/Cargo.toml
npm run tauri build -- --no-bundle
```

- **Tests:** core is stdlib `unittest`, offline and deterministic (no wall-clock, no unseeded randomness, no network); contract tests lock every JSON envelope; architecture tests keep `core/` free of `cli/` and UI imports and keep `cli/` from writing project files. The desktop app has 154 Vitest tests in 11 files and 27 Rust tests (8 unit + 19 integration); `tests/test_ui_fixtures.py` proves the 16 committed UI fixtures match core envelopes.
- **Hygiene:** `tests/check_repo.py` compiles every Python source under `ontopunk/`, `tests/` and `examples/` against the Python 3.8 grammar, checks tracked file names for local-layer names and `.onto/`/`Qbench/` paths, scans tracked text for drive-letter paths, non-noreply email addresses and copyright holders other than the public handle, verifies relative Markdown links in `README.md` and `docs/`, and scans `ui/src/` and `ui/src-tauri/src/` for forbidden remote/network patterns and required lockfiles.
- **CI:** `.github/workflows/ci.yml` defines a `check` job, a `test` matrix (ubuntu-latest, windows-latest and macos-latest on Python 3.12; ubuntu-22.04 on Python 3.8) running the unittest suite, `python tests/bench_gate.py` and `python tests/bench_agent_score.py`, and a `ui` job (ubuntu-22.04, Node 26, pinned Rust, `webkit2gtk-4.1` packages) running `npm ci`, `npm run typecheck`, `npm test`, `npm run build`, `cargo test`, `cargo check` and `npm run tauri build -- --no-bundle`; a commented `ui-bundle` job records the unsigned bundles cut from `v1.0.0`. The workflow has never run on GitHub (no remote); locally the core checks and the UI checks pass.
- **Measured numbers (M7–M8, raw data in `docs/bench/` and the UI build):** gate benchmark 23/23 matched (13 anchor-touch, 6 benign, 4 re-certify; 0 wrong blocks, 0 wrong allows) — [docs/bench/gate.json](docs/bench/gate.json). Brief benchmark: 8 tasks at `max_chars` 6000, rendered 1250..3151 chars, memory 351..1212 chars, 0 truncated, 0 omitted — [docs/bench/brief.json](docs/bench/brief.json). Agent A/B: arm A 8/8 vs arm B 8/8 (old threshold not met; recorded data, not a release gate) — [docs/bench/agent_ab.json](docs/bench/agent_ab.json). Core: 480 unittest tests OK. UI: 154 Vitest tests in 11 files, 27 Rust tests (8 unit + 19 integration), `tsc -b` and Vite build OK (CSS 54.82 kB, JS 571.97 kB / 179.92 kB gzip), `cargo check` OK, `npm run tauri build -- --no-bundle` OK (unsigned exe about 3.39 MB).
- **Bench commands:** `python tests/bench_gate.py` rebuilds the gate benchmark from `examples/bench-repo` in temporary repositories and passes (23/23 matched, exit 0); with `--brief` it also rebuilds `docs/bench/brief.json`. `python tests/bench_agent_score.py` validates the schema and consistency of `docs/bench/agent_ab.json`, reports arm A 8/8 vs arm B 8/8 (old threshold not met; informational) and exits 0 when the file is valid; there is no threshold gate.

## Repository structure

```text
ontopunk/
├── ontopunk/core/          # service layer: format, anchors, freshness, store, ranking, brief, graph, learn, usage, checks, gitscan, service, jsonfmt
├── ontopunk/cli/           # thin argparse front end and text renderers
├── ui/                     # M8 desktop app: Tauri 2 + React 19 + React Flow
│   ├── src/                # views, components, graph (buildGraph, layout), lib, styles, fixtures
│   ├── src-tauri/          # Rust shell (onto_call / onto_ping bridge), capabilities, tests, lockfiles
│   └── package.json  package-lock.json  vite.config.ts  tsconfig*.json
├── memory/                 # ontopunk's own tracked memory pages (dogfooding)
├── examples/mini/          # smallest copy-paste project with memory/ and code anchors
├── examples/bench-repo/    # M7 benchmark fixture: tasks, answer key and seeded gate cases (bench/gate_cases.json)
├── docs/                   # contracts.md, format.md, freshness.md, ranking.md, learn.md, gate.md, ui.md; bench/ (gate.json, brief.json, agent_ab.json)
├── showcase/               # dated development showcase: README.md index, entries, screenshots
├── assets/badges/          # local static SVG badges used by this README
├── tests/                  # unittest suite, contract and architecture tests, check_repo.py, bench_gate.py, bench_agent_score.py, fixtures
├── .github/workflows/ci.yml
├── pyproject.toml          # setuptools, requires-python >= 3.8, dependencies = [], script onto
├── README.md  CHANGELOG.md  CONTRIBUTING.md  LICENSE
└── .gitignore .gitattributes
```

- Docs: [contracts](docs/contracts.md) (service API and JSON payloads), [format](docs/format.md), [freshness](docs/freshness.md), [ranking](docs/ranking.md), [learn](docs/learn.md), [gate](docs/gate.md), [desktop app (as built)](docs/ui.md). M7 benchmarks: [gate.json](docs/bench/gate.json), [brief.json](docs/bench/brief.json), [agent_ab.json](docs/bench/agent_ab.json).
- Example: [examples/mini/README.md](examples/mini/README.md). Memory format notes: [memory/README.md](memory/README.md). Development showcase: [showcase/README.md](showcase/README.md).
- Packaging: [CHANGELOG.md](CHANGELOG.md), [CONTRIBUTING.md](CONTRIBUTING.md), [LICENSE](LICENSE) (MIT).
  Copyright (c) 2026 MardokHPC
- Desktop app: `ui/` (Tauri + React + React Flow, built in M8); as-built notes and screenshots: [docs/ui.md](docs/ui.md).

## Development showcase

The dated [development showcase](showcase/README.md) records the project loop as it happened — contract versions, milestone entries, the blocked commit and the desktop app screenshots. [showcase/USE-CASE.md](showcase/USE-CASE.md) collects three recorded moments for launch posts.

## Roadmap

`1.0.0` is the current line: M1–M8 are delivered. M7 closed with legs (a) and (c) passed (gate 23/23, 0 wrong blocks and 0 wrong allows; dogfood commit block fixed) and the owner decisions of 2026-12-21 (v4.12): the kill criterion is amended (the brief is a product feature and the 8-task A/B stays recorded data, not a release gate) and the milestone order is swapped. M8 delivered the desktop app — Tauri + React + React Flow in `ui/` — and prepared release `v1.0.0` (as-built notes and screenshots: [docs/ui.md](docs/ui.md)). The tag `v1.0.0` and the release are published only with the owner's explicit go and green CI on that commit; CI has never run (no remote) and the owner's visual sign-off is pending. `v1.1.0` is not planned.
