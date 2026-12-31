# ontopunk

**A local knowledge graph for repositories worked on by coding agents.** Statements, proofs and signed human doubts live in plain text next to the code; a deterministic offline engine computes what is justified, what is contested and which statements a doubt affects. The same repository also carries anchored memory pages that a human certifies.

> **Proposed by agents. Justified by the engine. Doubted by signed humans.**

<img src="assets/badges/version-2-2-2.svg" alt="version 2.2.2"> <img src="assets/badges/python-3-8-plus.svg" alt="Python 3.8+"> <img src="assets/badges/dependencies-0.svg" alt="dependencies 0"> <img src="assets/badges/mit.svg" alt="MIT">

<img src="assets/hero/loop.gif" width="880" alt="Animated gnosis schema of a doubt cascade: a signed human doubt on a premise turns the premise and its only dependent red (contested); a dual statement that also has a proof from an independent anchor stays justified but turns yellow (affected), and its downstream dependent is affected yellow too; a signed resolution on the doubt returns the statements to justified.">

*Illustrative schema, not a screenshot: red is attacked or contested, yellow is affected (justified but inside the doubt cascade); a doubt propagates to statements derived from the doubted node, never to its premises.*

- **Statements, not notes.** A knowledge page carries a `kind` and an immutable `kp:<kind>:<domain>:<local>` id; six kinds and ten relations; evidence is sealed and cited with selectors.
- **Computed states.** The engine computes `proposed`, `justified`, `contested`, `refuted` and `superseded`, plus the yellow `affected` qualifier. No file declares a state by hand.
- **Humans sign Doubt and Resolve.** A policy human key can doubt any node without a proof; only a signed resolution closes the doubt. Keys live in `gnosis-keys/`, never in the repository.

```bash
pip install "git+https://github.com/MardokHPC/ontopunk.git"   # or: uv tool install "git+https://github.com/MardokHPC/ontopunk.git"
onto --version
onto install-chat
```

**Windows desktop (unsigned):** download `ontopunk_2.2.2_x64-setup.exe` from [Releases](https://github.com/MardokHPC/ontopunk/releases), install it, then run `onto ui --repo .`. The desktop app requires the `onto` CLI and Python 3.8+; it does not bundle Python.

Docs: [gnosis specification](spec/README.md) · [gnosis v0.3](spec/gnosis.md) · [CLI contracts](docs/contracts.md) · [format](docs/format.md) · [freshness](docs/freshness.md) · [desktop app](docs/ui.md) · [chat commands](docs/chat.md).

## Gnosis: the knowledge graph

Gnosis is the heart of ontopunk: a deterministic, offline knowledge layer over the same tracked `memory/` pages. A page with `kind` in its header is a **knowledge page**; a page without `kind` is an anchor page and keeps the loop below. The specification is [spec/gnosis.md](spec/gnosis.md) with [spec/README.md](spec/README.md), and six self-contained vectors `a`-`f` in [spec/vectors/README.md](spec/vectors/README.md) pin the semantics offline.

- **Statements and identity.** `kp:<kind>:<domain>:<local>` is immutable in the header; the six kinds are `concept`, `claim`, `argument`, `issue`, `decision` and `structure-note`; the ten relations are `about`, `supports`, `objects_to`, `answers`, `contradicts`, `derived_from`, `quotes`, `broader`, `part_of` and `supersedes`. Evidence manifests live in `memory/<domain>/<slug>.evidence/manifest.json` with W3C-style text and fragment selectors; sealed objects and the append-only signed event log live under `memory/.gnosis/`.
- **Proof.** A statement is `justified` only when a finite proof tree exists whose leaves are admitted roots of trust (sealed artifacts, reproducible computations, signed human attestations, signed vocabulary axioms), the tree is accepted by the grounded argumentation graph (Dung 1995), and the node has no open doubt and no active contradiction. `supports` is corroboration and `quotes` is a reference, never a proof edge; `derived_from`, `citation` and `defeasible-from` rules form proof arguments. A `proposed` statement is staging only. Nothing is true because a file says so.
- **Signed human doubt.** Any policy human key can **doubt** any node without having to prove anything; the doubt is a signed event, not removable by a script or machine, and a direct doubt attacks every proof of its target. `--proof` undercuts one defeasible rule application instead. Keys live in the local user config directory under `gnosis-keys/` (never in the repository); the verifier policy is built from those keys plus workspace vocabulary objects signed by a `vocab` key.
- **Propagation.** **Red** is `contested` or `refuted`: no accepted proof argument, or a resolution rejected it. **Yellow** is `justified` with the `affected` qualifier: at least one accepted proof exists, but the node sits in the cascade of an open doubt, refutation or contradiction along `derived_from`, so it depends on something attacked while an independent proof still holds it. A doubt propagates to statements **derived from** the doubted node, never to its premises; a dual statement with an independent anchor therefore stays `justified` but turns yellow, while its downstream dependents are affected too.
- **Resolve.** A doubt is closed only by a signed **resolution node**: `outcome` `withdrawn` (signed by the doubt's author), `cleared` or `refuted`, with `basis` `withdrawal`, `decision` or `evidence`. Conflicting resolutions leave the doubt open, deterministically. Nothing is deleted: `supersedes` is explicit and history stays citable.
- **Computed states.** `proposed`, `justified`, `contested`, `refuted`, `superseded` (an active `supersedes` link from a green statement); `affected` is a separate boolean qualifier, not a sixth state. States are a pure function of admitted statements, objects, events and policy; no page may declare a justified state by hand. Contradictions are non-explosive: both sides stay `contested` and are never auto-resolved.

```bash
onto knowledge state --json     # computed states, affected list, proof handles, split impact
onto knowledge inbox --json     # separate attention lists: contested, refuted, affected, proposed
onto knowledge graph --json     # statements, relation edges and impact for the Knowledge map
onto knowledge keys --json      # local public key metadata (role, label, fingerprint)
onto knowledge doubt <kp-id> --actor <fingerprint> --reason "..." --json
onto knowledge resolve <doubt-id> --actor <fingerprint> --outcome cleared --basis decision --json
```

The desktop **Knowledge map** (`#/knowledge-map`, first tab) is a read-only React Flow graph of statements, links and the animated red/yellow doubt cascade, with a legend rail, inspector, active-cascade panel and **Sign a doubt**/**Resolve a doubt** quick actions. The **Knowledge** tab (`#/knowledge`, second tab) shows the separate gnosis inbox, computed states with the `affected` flag, proof handles, split impact and signed Doubt/Resolve forms, with a gnosis-key selector (human keys only, last choice remembered; fingerprints are never rendered) and Resolve prefilled after a signed Doubt. Knowledge pages are excluded from `onto check` and the anchor-page inbox N; chat stays at six commands. Payloads are in [docs/contracts.md](docs/contracts.md) and the page/manifest format in [docs/format.md](docs/format.md).

## What it is / What it is not

| What it is | What it is not |
|---|---|
| A local knowledge graph: gnosis statements with immutable `kp:` ids, proofs, signed human doubts and computed states | A hosted graph database, theorem prover, semantic search engine or LLM reasoner |
| A deterministic, stdlib-only kernel (Python 3.8+, Ed25519, grounded semantics) behind an offline CLI (`onto`) | A knowledge authoring studio: key creation, knowledge/evidence/vocabulary authoring and bundle export are core functions only, with no CLI or UI yet |
| A plain-text memory layer for coding agents: anchored `memory/` pages, human-only certification, one review inbox, six chat slash commands, a cited brief (`onto brief`) | A commit gate, hook installer, auto-commit or auto-certification system |
| A Tauri 2 + React desktop app in `ui/` that renders the same versioned JSON envelopes | A second implementation of any rule, or a web server; the app spawns `onto` and writes no project files |
| A local tool with no accounts, no hosted services and no network in checks | A guarantee that memory is true: hashes prove bytes, signatures prove key possession, a human judges meaning |

Gnosis is a layer of the product, but it is the heart of ontopunk's identity; the anchor-page loop is the smaller, older loop and stays byte-for-byte unchanged for repositories that do not use knowledge pages. Use it when you want project knowledge that lives in the repository as plain text, reviewed like code, with human-only certification and one review inbox on top of your agent and `AGENTS.md`.

## Quickstart

Install from git with pip or uv (Python 3.8+ standard library only, no third-party packages), then write the six chat slash commands and the auto-discovery rule into your agent configs (user scope only, no project files):

```bash
pip install "git+https://github.com/MardokHPC/ontopunk.git"   # or: uv tool install "git+https://github.com/MardokHPC/ontopunk.git"
onto --version
onto install-chat
```

From a checkout, `python install_onto.py` runs the same installer with the same flags (`--home`, `--no-agent-rules`, `--no-agent-commands`, `--rules-only`), and `pip install -e .` works the same; `python -m ontopunk` is equivalent when the checkout root is on `PYTHONPATH` and can replace `onto` in every command below. To try the mini example, copy `examples/mini` to a scratch directory first (the commands write `.onto/` local state), then run `onto review`, `onto check` and `onto brief --task "refund retry delay"`.

Start a project in a fresh directory:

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

**Desktop on Windows (unsigned).** Download `ontopunk_2.2.2_x64-setup.exe` from [Releases](https://github.com/MardokHPC/ontopunk/releases), install it, then open a repository with `onto ui --repo .`. The desktop app requires the installed `onto` CLI and Python 3.8+; it does not bundle Python.

## The loop

Anchor pages are the smaller loop: a page without `kind` in `memory/<domain>/<slug>.md` stores anchors (`path#symbol`) and body hashes. **The agent proposes; a human certifies; a code change reopens.**

1. `onto note "..." --domain D --anchor A` — the agent records something it learned as a candidate in `.onto/notes.jsonl`; no tracked page is touched.
2. `onto inbox` — one inbox combines pending proposals, certified pages whose anchors or bytes changed (`needs-review`/`stale`) and draft pages ("New pages").
3. `onto certify <target>` or `onto revise <target>` — a human promotes a candidate, edits and certifies, or re-stamps a page to `memory/<domain>/<slug>.md`. `onto discard <id>` removes a candidate proposal only; pages are never deleted.
4. Code change — the anchored `path#symbol` changes; the page returns to the inbox as `needs-review` (or `stale`) and `onto check` reports it as information. Nothing blocks a commit and ontopunk never commits for you. See [docs/freshness.md](docs/freshness.md).

## Commands

| Piece | Command | Question it answers |
|---|---|---|
| Setup and overview | `onto init --domain NAME`, `onto review`, `onto domain`, `onto domain show NAME` | How is a repository initialized with `memory/` and one domain, and what memory exists by domain and state, with reasons? |
| Inbox and check | `onto inbox`, `onto check` | What waits for a human decision (proposals, needs-review/stale pages, draft pages, count N), and are tracked pages structurally valid? |
| Brief and search | `onto brief --task "..."`, `onto search "..."` | What does the project already know about this task, with `path:line` citations, and which pages and pending candidates match a query? |
| Propose and extract | `onto note "..."`, `onto learn` | How does an agent propose something it learned without touching tracked pages, and what candidate snippets can be extracted from docs, comments and commits? |
| Queue and page | `onto candidates`, `onto page <domain/slug>` | Which candidates are pending, promoted or dismissed, and what is in one page (sections, anchors, states, anchor diffs)? |
| Human decisions | `onto certify <target>`, `onto revise <target>`, `onto discard <id>` | How does a human promote a candidate, edit and certify a page, or dismiss a candidate proposal (candidate-only)? |
| Desktop app and map data | `onto ui [--repo PATH]`, `onto graph --json`, `onto repos [add\|remove PATH]` | Opens the Tauri + React + React Flow desktop app for a repository, what is the domain -> page -> anchor graph payload, and which repositories are registered for the selector? |
| Knowledge layer (gnosis v0.3) | `onto knowledge state\|inbox\|graph\|keys`, `onto knowledge doubt <kp-id> ...`, `onto knowledge resolve <doubt-id> ...` | What is justified, contested, refuted, superseded or affected, what is the statement/link graph and the doubt cascade, which local keys exist, and how does a human sign a doubt or a resolution? |
| Chat commands | `onto install-chat` | How are the six slash commands and the auto-discovery rule written to user agent configs (offline, user scope)? |

Every command except `ui` accepts `--json` and prints one versioned envelope; payloads are documented in [docs/contracts.md](docs/contracts.md). Exit codes are 0 success/clean, 1 validation failure or structural lint, and 2 cannot judge.

## Chat slash commands

Coding agents get six chat slash commands that wrap the same CLI from the repository root: `/onto-note`, `/onto-status` (reads the inbox envelope), `/onto-page`, `/onto-search`, `/onto-brief` and `/onto-check`. **No chat command certifies, modifies, revises, discards or deletes memory, and the gnosis `onto knowledge ...` commands are not chat commands; chat stays at six.** `onto install-chat` (after a pip/uv install) or `python install_onto.py` from a checkout writes the six commands and an auto-discovery rule to the user configuration of OpenCode, Claude Code, Cursor, Google Antigravity and Grok Build (user scope only, no project files, no network). Details and the exact invocation mapping: [docs/chat.md](docs/chat.md).

## Desktop app

A separate Tauri 2 + React + React Flow program in `ui/`; the CLI needs neither Node nor Rust. Tabs: **Knowledge map** (`#/knowledge-map`) first, **Knowledge** (`#/knowledge`) second, then Inbox, Pages & domains, Review queue, Brief, Search and Memory map; the default route stays the inbox ("Needs certification") with Proposals, Needs review and New pages, and each card has **Certify**, **Edit and certify** and (proposals only) **Discard**. Gnosis-key selection is automatic (human keys only, fingerprints never rendered); the **Sign a doubt**/**Resolve a doubt** actions append signed events through the same CLI.

Prebuilt unsigned Windows installers come from the GitHub release assets (`ontopunk_2.2.2_x64-setup.exe`) and the CI `ontopunk-windows-nsis` artifact; both are the same unsigned NSIS bundle (no Python is bundled). Open a repository with `onto ui --repo .`: the launcher looks in `ONTOPUNK_UI_BIN`, then `ontopunk-desktop` on `PATH`, then on Windows the per-user NSIS install `%LOCALAPPDATA%\ontopunk\ontopunk-desktop.exe`, then `ui/src-tauri/target/release/ontopunk-desktop(.exe)`, and exits 2 with build instructions when it is missing. The app requires the installed `onto` CLI and Python 3.8+; builds are unsigned, with no code signing, notarization, auto-update or release step. The repository selector (header name or Setup panel) lists repositories registered with `onto init` (CLI-owned `repos.json` in the OS app config directory); the app writes only `settings.json` and never writes into repositories.

<details>
<summary>Build the desktop app yourself (Node 26 and the pinned Rust toolchain are needed only to build)</summary>

```bash
cd ui
npm ci
npm run tauri build
```

This writes the unsigned NSIS installer under `ui/src-tauri/target/release/bundle/nsis/` (`ontopunk_2.2.2_x64-setup.exe` in the 2.2.2 build) and the executable `ui/src-tauri/target/release/ontopunk-desktop.exe`; `npm run tauri build -- --no-bundle` produces only the executable. As-built notes: [docs/ui.md](docs/ui.md).

</details>

Screenshots from the 2.0.1 build (2026-12-22):

<img src="showcase/screenshots/16-desktop-inbox.png" width="880" alt="Inbox (start view): one inbox, one count.">
<img src="showcase/screenshots/16-desktop-edit-and-certify.png" width="880" alt="Edit and certify: a human edits fields and body and certifies in one action.">
<img src="showcase/screenshots/16-desktop-inbox-needs-review.png" width="880" alt="Needs review after a code change moved the anchored path#symbol: the page came back to the inbox.">
<img src="showcase/screenshots/16-desktop-graph.png" width="880" alt="Memory map: domains to pages to anchors, shared anchors merged, read-only.">

## Research foundations

The conflict semantics is not improvised. It takes **Dung's grounded semantics** — Dung, P. M. (1995), "On the acceptability of arguments and its fundamental role in nonmonotonic reasoning, logic programming and n-person games", *Artificial Intelligence* 77(2), 321–357, [doi:10.1016/0004-3702(94)00041-X](https://doi.org/10.1016/0004-3702(94)00041-X): valid proof objects are arguments, open doubts, refutations and contradictions add attacks, and the unique grounded labelling into `in` (accepted), `out` (rejected) and `undecided` decides which proof arguments are accepted, non-explosively and deterministically. Structured arguments follow an **ASPIC+-inspired subset** — Modgil, S. & Prakken, H. (2014), "The ASPIC+ framework for structured argumentation: a tutorial", *Argument & Computation* 5(1), 31–62, [doi:10.1080/19462166.2013.869766](https://doi.org/10.1080/19462166.2013.869766): strict and defeasible rules are declared in the signed vocabulary package, and `onto knowledge doubt <kp-id> --proof <proof-id>` undercuts one defeasible rule application.

Taken: grounded semantics only (the unique least-fixed-point labelling); proof objects as arguments; attacks from doubts, refutations and `contradicts` links; strict/defeasible vocabulary rules with defeasible undercut; a JTMS-inspired justification graph (Doyle 1979) for dependency-directed retraction. Not taken: ASPIC+ preference orderings and rule transposition, Datalog engines (Soufflé/Datomic), ATMS multi-context labels, and ABA (Bondarenko et al. 1997; Toni 2014 appears only as a theoretical reference in decision D6). There is no LLM, no embedding, no network and no MCP in the kernel: this is grounded semantics with an ASPIC+-inspired rule layer, not full ASPIC+.

## Proof

```bash
python -m compileall -q ontopunk tests
python tests/check_repo.py
python -m unittest discover -s tests -p "test_*.py"
python tests/bench_brief.py
python tests/bench_agent_score.py
```

Measured numbers (raw data in `docs/bench/` and the UI build; suite counts and UI build sizes from the 2.2.2 tree, installer size from the v2.2.2 CI build, `--no-bundle` executable size from the v2.0.0 build): **569 unittest tests OK** (Python 3.14.8, 1 skipped: symlink creation without privilege on Windows; including the 2.1.0 `onto repos` tests, the 2.1.1 `onto ui` launcher resolution tests and 56 gnosis v0.3 tests); **204 Vitest tests in 16 files** and **30 Rust tests (9 unit + 21 integration)**; Vite build CSS 69.66 kB, JS 643.68 kB (195.77 kB gzip); unsigned Windows NSIS installer 1.28 MiB (**1,341,011 bytes**, `ontopunk_2.2.2_x64-setup.exe` from the CI `ui-bundle` artifact), `--no-bundle` executable 3,403,264 bytes (3.40 MB, v2.0.0 build); six gnosis vectors `a`-`f` **6/6**. Brief benchmark: 8 tasks at `max_chars` 6000, rendered 1250..3151 chars, 0 truncated, 0 omitted — [docs/bench/brief.json](docs/bench/brief.json); agent A/B arm A 8/8 vs arm B 8/8 — [docs/bench/agent_ab.json](docs/bench/agent_ab.json).

CI ([.github/workflows/ci.yml](.github/workflows/ci.yml)): `check` (compileall, repository hygiene), `test` (Python 3.12 on ubuntu-latest, windows-latest and macos-latest; Python 3.8 on ubuntu-22.04; unittest suite, brief benchmark, agent score check), `ui` (ubuntu-22.04, Node 26, pinned Rust 1.99.0, `webkit2gtk-4.1`: typecheck, Vitest, Vite build, `cargo test`, `cargo check`, `tauri build -- --no-bundle`) and `ui-bundle` (windows-latest: `npm ci`, `npm run tauri build`, upload of the unsigned `ontopunk-windows-nsis` artifact; no signing or release step). Core is stdlib `unittest`, offline and deterministic; contract tests lock every JSON envelope; architecture tests keep `core/` free of `cli/` and UI imports and keep `cli/` from writing project files; `tests/test_ui_fixtures.py` proves the committed UI fixtures match core envelopes; `tests/check_repo.py` checks the Python 3.8 grammar, tracked names and text, relative Markdown links in `README.md` and `docs/`, and UI sources.

## Limits

- **Gnosis is a layer, optional for repositories that do not use knowledge pages.** Anchor pages, the anchor inbox N and the six chat commands are untouched; knowledge pages are excluded from `onto check` and the anchor inbox N, so their states come only from `onto knowledge state`, the Knowledge tab and the Knowledge map.
- **Keys and authoring.** Signing keys live only in the local user config directory `gnosis-keys/`, never in the repository; losing them loses that signing identity, and a fingerprint identifies a key, not a person. Key creation/editing, vocabulary/root/proof authoring, knowledge page/evidence writing and bundle export exist as core service functions only: there is no CLI or UI authoring for them yet, and the Knowledge tab/map only sign Doubt and Resolve.
- **No auto-resolve, no deletion.** Contradictions are never auto-resolved and conflicting resolutions leave the doubt open; nothing is deleted, `supersedes` is explicit and the event log is append-only. The kernel is not a theorem prover: it checks structure, rules, provenance and conflict labels, not the natural-language meaning of premises; hashes prove bytes and signatures prove key possession, not truth. No LLM, embeddings, network, MCP, Datalog engine, semantic search or remote verification.
- **Anchor pages.** Hashes are not snapshots: certification stores owner, anchor bytes and body hashes; any LF-normalized byte change to an anchored file makes a page `needs-review` (whitespace and comments count; CRLF-to-LF only keeps the hash), and a removed path or symbol makes it `stale`. A symbol anchor proves the name resolves, not that behaviour is unchanged; renames outside the anchored file are not seen. The anchor panel shows `git diff HEAD -- <path>` or the last commit, not a diff against certified bytes. Freshness is informational: `onto check` never blocks a commit; there is no commit gate, hook installer, auto-commit, page deletion or prose editor beyond edit-and-certify, and the app renders working-tree state on demand (no file watcher). `onto learn` is regex extraction, not understanding, and not a secret scanner (it skips binary files, files over 1 MiB, `.env*`, secret-like paths and private-key blocks — review what you commit).
- **Declared cuts.** No automatic anchor extraction, line-range anchors, regex vocabulary rules, page-to-page semantic link graph, cross-repo memory, signed installers or auto-update.
- **Builds and verification.** Builds are unsigned, with no code signing, notarization or auto-update; Windows NSIS is the only bundle target and Node 26 + Rust 1.99.0 are needed only to build; the app still requires the installed `onto` CLI and Python 3.8+. Python 3.8, Linux and macOS are verified in CI only (Python 3.8 on ubuntu-22.04; Python 3.12 on Linux, Windows and macOS; the `ui` job on ubuntu-22.04; `ui-bundle` on windows-latest); locally only Windows was exercised. Visual sign-off: v1.0.0 on 2026-12-21 and the v2.0.0 inbox on 2026-12-22; v2 screenshots are from the 2.0.1 build; 2.1.0 and 2.1.1 added no new visual sign-off, and the gnosis Knowledge view and Knowledge map have **no visual sign-off and no screenshots yet** (covered by SSR markup/guard tests, graph tests, route/schema tests and Rust bridge tests) — the hero animation is an illustrative schema, not a screenshot. See [docs/ui.md](docs/ui.md).

## Truth, stated plainly

**It is not a guarantee.** A conservative check that says which certified pages or gnosis statements need a human look, and why.

- **Release status: v2.2.2** (2026-12-31, tag `v2.2.2` at `65abfda`), green CI on the tagged commit (run 52989044629) and on main (run 52989040599). The GitHub release carries the unsigned Windows NSIS installer `ontopunk_2.2.2_x64-setup.exe` (1,341,011 bytes, sha256 `61abd136318653bf6ac095f33237a788b55f5bbefe867d88ba3cf5f5f4fd7a25`). It reorders the desktop tabs: Knowledge map first on the left and Knowledge second; the initial route stays the inbox.
- **Releases and CI.** `v1.0.0` (2026-12-21), `v2.0.0` (2026-12-22), `v2.0.1` (2026-12-22), `v2.1.0` (2026-12-23), `v2.1.1` (2026-12-24), `v2.2.0` (2026-12-30), `v2.2.1` (2026-12-31) and `v2.2.2` (2026-12-31) are tagged GitHub releases; what each carries is in [Status](#status). The `v2.2.0` tagged run 52855998230 had every job green except the macOS test leg, which was cancelled; the `v2.2.1` runs 52860277628 (tag) and 52860272067 (main) and the `v2.2.2` runs 52989044629 (tag) and 52989040599 (main) are fully green on every job. The Python 3.8 leg runs on ubuntu-22.04 behind the grammar check in `tests/check_repo.py`; Python 3.8 is not installed on the development machine, and the 2.1.0, 2.1.1, 2.2.0, 2.2.1 and 2.2.2 changes are verified locally on Windows (569 unittest tests OK).
- **The product is ordered memory, not a commit blocker.** The agent proposes through the CLI or six chat commands; the human decides in the desktop app or CLI; one inbox combines pending proposals, certified pages needing review and draft pages. Freshness states are informational and never block a commit. The v1.0.0 history included a commit gate; v2.0.0 removed it from the product.
- **It does not beat existing tools on capability, and the brief did not prove agents better.** Code-coupled documentation and agent-memory tools already cover the pieces; the bet is packaging and workflow, not a capability no one else has. Measured in M7: arm A 8/8 vs arm B 8/8 on 8 tasks, no measured advantage on this small sample. The owner decision v4.12 keeps the brief as a product feature and does not block release on the A/B; the raw result stays recorded as measured data in [docs/bench/agent_ab.json](docs/bench/agent_ab.json).

## Status

`v2.2.2` (2026-12-31) is the current release: tag `v2.2.2` at `65abfda`, green CI on tag and main, unsigned Windows installer `ontopunk_2.2.2_x64-setup.exe` (1,341,011 bytes, sha256 above); it puts **Knowledge map** first and **Knowledge** second among the desktop tabs and keeps the inbox as the initial route.

<details>
<summary>Release history (v1.0.0 to v2.2.2)</summary>

`v1.0.0` was released on 2026-12-21 (tag `v1.0.0`, GitHub release). `v2.0.0` was released on 2026-12-22 (tag `v2.0.0`, GitHub release; ordered memory: commit gate removed from the product, one inbox, human-only certification, `onto revise`, six chat slash commands, unsigned Windows NSIS installer). `v2.0.1` was released on 2026-12-22 (tag `v2.0.1`, GitHub release with the unsigned Windows installer asset `ontopunk_2.0.1_x64-setup.exe`, 1,328,105 bytes): it adds `onto install-chat` for pip/uv installs and keeps `python install_onto.py` for clones. `v2.1.0` was released on 2026-12-23 (tag `v2.1.0`, GitHub release with the unsigned Windows installer asset `ontopunk_2.1.0_x64-setup.exe`, 1,329,181 bytes): it adds `onto repos`, the user-level `repos.json` registry and the repository selector in the desktop app. `v2.1.1` was released on 2026-12-24 (tag `v2.1.1`, GitHub release with the unsigned Windows installer asset `ontopunk_2.1.1_x64-setup.exe`, 1,329,182 bytes): `onto ui` now finds the Windows installed app (`%LOCALAPPDATA%\ontopunk\ontopunk-desktop.exe`) before the repository build. Version 2.2.0 was released on 2026-12-30 (tag `v2.2.0`, GitHub release with the unsigned Windows installer asset `ontopunk_2.2.0_x64-setup.exe`, 1,339,865 bytes): it adds the optional gnosis v0.3 knowledge layer, the `onto knowledge state|inbox|graph|keys|doubt|resolve` commands, the desktop **Knowledge** view and **Knowledge map** with signed human Doubt/Resolve actions, and a 26-method bridge allowlist. Version 2.2.1 was released on 2026-12-31 (tag `v2.2.1` at `cf77ebc`, green CI on the tagged commit and on main, GitHub release with the unsigned Windows installer asset `ontopunk_2.2.1_x64-setup.exe`, 1,340,234 bytes, sha256 `b61b9df7fdcca02fbcdf6a19d8a1d07b0074d82968e57d7d8adb80b52bf51fba`): it fixes repeated gnosis Doubt after a resolution (a second Doubt reopens the statement). Version 2.2.2 was released on 2026-12-31 (tag `v2.2.2` at `65abfda`, green CI on the tagged commit and on main, GitHub release with the unsigned Windows installer asset `ontopunk_2.2.2_x64-setup.exe`, 1,341,011 bytes, sha256 `61abd136318653bf6ac095f33237a788b55f5bbefe867d88ba3cf5f5f4fd7a25`): it reorders the desktop tabs: Knowledge map first on the left and Knowledge second; the initial route stays the inbox.

</details>

## Development showcase

The dated [development showcase](showcase/README.md) records the loop and implementation of QDev from Q-Protokol as it happened: contract versions, milestone entries 01-15 as history, [entry 16](showcase/16-v2-pivot.md) for the v2.0.0 pivot and its v2.0.1 follow-up, [entry 17](showcase/17-repo-selector.md) for the 2.1.0 repository selector and its 2.1.1 launcher follow-up, [entry 18](showcase/18-gnosis-v0-3.md) for the gnosis v0.3 knowledge layer and Knowledge map, and the desktop screenshots.

## Requirements, license and docs

Python 3.8+ standard library and git; no network and no third-party dependencies; the checks never run your tests or benchmarks. License: MIT ([LICENSE](LICENSE)); Copyright (c) 2026 MardokHPC

Docs map: [contracts](docs/contracts.md) (service API and JSON payloads), [format](docs/format.md), [freshness](docs/freshness.md), [ranking](docs/ranking.md), [learn](docs/learn.md), [chat slash commands](docs/chat.md), [desktop app (as built)](docs/ui.md), [gnosis specification](spec/README.md) and [gnosis v0.3](spec/gnosis.md); benchmarks [brief.json](docs/bench/brief.json), [agent_ab.json](docs/bench/agent_ab.json); example [examples/mini/README.md](examples/mini/README.md); memory format notes [memory/README.md](memory/README.md); showcase [showcase/README.md](showcase/README.md); packaging [CHANGELOG.md](CHANGELOG.md), [CONTRIBUTING.md](CONTRIBUTING.md).

## Repository structure

<details>
<summary>Show the tree</summary>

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
