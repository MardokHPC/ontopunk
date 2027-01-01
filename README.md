# ontopunk

**A local knowledge graph for repositories worked on by coding agents.** Statements, proofs and signed human doubts live in plain text next to the code; a deterministic offline engine computes what is justified, what is contested and which statements a doubt affects. The same repository also carries anchored memory pages that a human certifies.

> **Proposed by agents. Justified by the engine. Doubted by signed humans.**

<img src="assets/badges/version-2-3-1.svg" alt="version 2.3.1"> <img src="assets/badges/python-3-8-plus.svg" alt="Python 3.8+"> <img src="assets/badges/dependencies-0.svg" alt="dependencies 0"> <img src="assets/badges/mit.svg" alt="MIT">

```bash
pip install ontopunk   # or: uv tool install ontopunk
onto --version
onto install-chat
```

**Desktop (unsigned):** Windows `ontopunk_2.3.1_x64-setup.exe`, Linux `.deb`/`.AppImage` and macOS `.dmg` (arm64) are in [Releases](https://github.com/MardokHPC/ontopunk/releases); install, then run `onto ui --repo .`. The app requires the `onto` CLI and Python 3.8+; it does not bundle Python. First-launch notes for the unsigned builds are in [Desktop app](#desktop-app).

<a href="assets/hero/demo.mp4"><img src="assets/hero/demo.gif" width="880" alt="Real 30-second demo: onto init --gnosis in a terminal; an agent script proposes claims from the run log; a human signs a Doubt on the wrong claim in the Knowledge map and the cascade turns red and yellow; the agent's next prompt reads the doubt, supersedes the wrong claim and writes a justified corrected one."></a> — **Real 30-second demo** ([mp4](assets/hero/demo.mp4), [GIF](assets/hero/demo.gif), [poster](assets/hero/demo-poster.png)): a real terminal and the real desktop app. `onto init --gnosis` creates keys, vocabulary and the first justified claim; an agent script proposes claims from the run log; a human signs a Doubt and the graph turns red and yellow; the agent's next prompt reads the signed doubt and corrects the claim. Nothing is deleted.

<img src="assets/hero/loop.gif" width="880" alt="Animated gnosis schema of a doubt cascade: a signed human doubt on a premise turns the premise and its only dependent red (contested); a dual statement that also has a proof from an independent anchor stays justified but turns yellow (affected), and its downstream dependent is affected yellow too; a signed resolution on the doubt returns the statements to justified.">

*Illustrative schema, not a screenshot: red is attacked or contested, yellow is affected (justified but inside the doubt cascade); a doubt propagates to statements derived from the doubted node, never to its premises.*

- **Statements, not notes.** A knowledge page carries a `kind` and an immutable `kp:<kind>:<domain>:<local>` id; six kinds and ten relations; evidence is sealed and cited with selectors.
- **Computed states.** The engine computes `proposed`, `justified`, `contested`, `refuted` and `superseded`, plus the yellow `affected` qualifier. No file declares a state by hand.
- **Humans sign Doubt and Resolve.** A policy human key can doubt any node without a proof; only a signed resolution closes the doubt. Keys live in `gnosis-keys/`, never in the repository.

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
onto init --gnosis --domain core # local keys, signed vocabulary, first justified statement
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
| A deterministic, stdlib-only kernel (Python 3.8+, Ed25519, grounded semantics) behind an offline CLI (`onto`) | A full knowledge authoring studio: `onto init --gnosis` creates the local keys, the signed core vocabulary and a first justified claim, while authoring new statements, evidence pages and bundle export stay core functions without a CLI or UI |
| A plain-text memory layer for coding agents: anchored `memory/` pages, human-only certification, one review inbox, six chat slash commands, a cited brief (`onto brief`) | A commit gate, hook installer, auto-commit or auto-certification system |
| A Tauri 2 + React desktop app in `ui/` that renders the same versioned JSON envelopes | A second implementation of any rule, or a web server; the app spawns `onto` and writes no project files |
| A local tool with no accounts, no hosted services and no network in checks | A guarantee that memory is true: hashes prove bytes, signatures prove key possession, a human judges meaning |

Gnosis is a layer of the product, but it is the heart of ontopunk's identity; the anchor-page loop is the smaller, older loop and stays byte-for-byte unchanged for repositories that do not use knowledge pages. Use it when you want project knowledge that lives in the repository as plain text, reviewed like code, with human-only certification and one review inbox on top of your agent and `AGENTS.md`.

### How it fits with AGENTS.md and CLAUDE.md

| | Instruction files (`AGENTS.md`, `CLAUDE.md`) | Memory-bank style file sets | ontopunk `memory/` + gnosis |
|---|---|---|---|
| What it is for | Telling the agent how to work: conventions, commands, style | Persisting notes about the project across sessions | Persisting *claims* with evidence, freshness and an auditable state |
| Who writes it | Human (mostly) | Agent (mostly), human occasionally | Agent proposes (`onto note`), **human certifies** (`onto certify` / `onto revise`); knowledge pages carry a `kind` and an immutable `kp:` id |
| Is it loaded every session? | Yes, it is in the prompt | Usually yes, by convention | No: `onto brief --task "..."` assembles a cited, budgeted brief; `onto search` finds pages on demand |
| Staleness | Invisible; a stale sentence looks like a fresh one | Invisible | Content hashes per anchor (`path#symbol`) and body: fresh / needs-review / stale / draft, reported in one inbox and by `onto check` (informational, never a commit gate) |
| Contradiction | The reader notices | Nobody notices | `contradicts` links leave both sides `contested`; a signed human **Doubt** attacks every proof of its target; a signed **Resolve** closes it |
| Evidence | Text | Text | Sealed bytes + W3C-style selectors (text quote / fragment); proof trees from admitted roots, accepted under Dung grounded semantics |
| Deletion | Free editing | Free editing | Nothing is deleted; `supersedes` is explicit and history stays citable |
| Cost | Zero | Zero | A Python 3.8+ CLI, a `memory/` directory to maintain, and a human in the loop: real friction |
| When **not** to use it | - | - | If one instruction file is enough for your repo, keep it. ontopunk adds files to review and does not claim better agent accuracy: 8/8 vs 8/8 in its own small A/B |

## Quickstart

Install from PyPI with pip or uv (Python 3.8+ standard library only, no third-party packages), then write the six chat slash commands and the auto-discovery rule into your agent configs (user scope only, no project files):

```bash
pip install ontopunk   # or: uv tool install ontopunk
onto --version
onto install-chat
```

From a git checkout instead: `pip install "git+https://github.com/MardokHPC/ontopunk.git"` (or `uv tool install "git+https://github.com/MardokHPC/ontopunk.git"`).

**First run, one command.** `onto init --gnosis --domain billing` creates or reuses the local `human`, `sealer` and `vocab` keys in `gnosis-keys/` (never in the repository), signs the `ontopunk-core` vocabulary package and writes `kp:claim:<domain>:first-evidence`, justified by the sealed bytes of `README.md` (or `memory/README.md`). It is idempotent, prints the fingerprints and the next commands, and `onto ui --repo .` opens the Knowledge map on that justified statement.

```bash
onto init --gnosis --domain billing
onto ui --repo .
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

**Desktop (unsigned).** Download `ontopunk_2.3.1_x64-setup.exe` (Windows), the Linux `.deb` or `.AppImage`, or the macOS `.dmg` (arm64) from [Releases](https://github.com/MardokHPC/ontopunk/releases), install it, then open a repository with `onto ui --repo .`. The desktop app requires the installed `onto` CLI and Python 3.8+; it does not bundle Python.

## The loop

Anchor pages are the smaller loop: a page without `kind` in `memory/<domain>/<slug>.md` stores anchors (`path#symbol`) and body hashes. **The agent proposes; a human certifies; a code change reopens.**

1. `onto note "..." --domain D --anchor A` — the agent records something it learned as a candidate in `.onto/notes.jsonl`; no tracked page is touched.
2. `onto inbox` — one inbox combines pending proposals, certified pages whose anchors or bytes changed (`needs-review`/`stale`) and draft pages ("New pages").
3. `onto certify <target>` or `onto revise <target>` — a human promotes a candidate, edits and certifies, or re-stamps a page to `memory/<domain>/<slug>.md`. `onto discard <id>` removes a candidate proposal only; pages are never deleted.
4. Code change — the anchored `path#symbol` changes; the page returns to the inbox as `needs-review` (or `stale`) and `onto check` reports it as information. Nothing blocks a commit and ontopunk never commits for you. See [docs/freshness.md](docs/freshness.md).

## Commands

| Piece | Command | Question it answers |
|---|---|---|
| Setup and overview | `onto init --domain NAME`, `onto init --gnosis --domain NAME`, `onto review`, `onto domain`, `onto domain show NAME` | How is a repository initialized with `memory/` and one domain, what does the gnosis first-run wizard create (keys, vocabulary, first justified claim), and what memory exists by domain and state, with reasons? |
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

A Tauri 2 + React + React Flow desktop app in `ui/`, driven entirely by the same `onto` CLI and versioned JSON envelopes. It opens on the inbox for the selected repository and its navigation starts with **Knowledge map** and **Knowledge**:

- **Knowledge map** (`#/knowledge-map`, first tab) — the graph of statements and links: premises on the left, derived statements on the right, state cards, proof handles, relation-toned edges and the animated red/yellow doubt propagation; legend rail, statement inspector, active cascades and quick **Sign a doubt** / **Resolve a doubt** actions.
- **Knowledge** (`#/knowledge`, second tab) — the separate knowledge inbox (`contested`, `refuted`, `affected`, `proposed`), computed state tiles and table, proof handles and split impact, plus the signed Doubt/Resolve forms. The local human key is selected automatically and fingerprints are never shown; Resolve is prefilled after a signed Doubt.
- **Inbox, Pages & domains, Review queue, Brief, Search, Memory map** — the anchor-page loop: one inbox count (proposals, needs-review/stale pages, new pages), **Certify**, **Edit and certify**, **Discard** on proposals only, and a read-only memory map. The header repository selector lists repositories registered with `onto init` (`repos.json`); the app writes only `settings.json` in the app config directory, never project files, and never commits.

**Install the desktop app (unsigned).** From [Releases](https://github.com/MardokHPC/ontopunk/releases): on Windows run the NSIS installer `ontopunk_2.3.1_x64-setup.exe`, which installs per user under `%LOCALAPPDATA%\ontopunk\ontopunk-desktop.exe`; on Linux install the `.deb` or run the `.AppImage`; on macOS (arm64) open the `.dmg`. Every build is unsigned (no code signing, notarization or auto-update) and needs the `onto` CLI plus Python 3.8+ (Python is not bundled). **First launch of an unsigned build:** on Windows, SmartScreen shows a "Windows protected your PC" warning: **More info → Run anyway**; on macOS, open the app with right-click → **Open**, or allow it in System Settings → Privacy & Security → **Open Anyway**; on Linux, `chmod +x` the `.AppImage` before running it (the `.deb` installs with the system package manager). The Linux and macOS bundles have no visual sign-off yet ([docs/ui.md](docs/ui.md)). Open a repository with `onto ui --repo .`: the launcher looks in `ONTOPUNK_UI_BIN`, then `ontopunk-desktop` on `PATH`, then the per-user install, then the repository build. The theme follows the system or can be set to Light/Dark from the header.

<details>
<summary>Build the desktop app from source (Node 26 and the pinned Rust toolchain are needed only to build)</summary>

```bash
cd ui
npm ci
npm run tauri build
```

This writes the unsigned NSIS installer under `ui/src-tauri/target/release/bundle/nsis/` (`ontopunk_2.3.1_x64-setup.exe` in the 2.3.1 build) and the executable `ui/src-tauri/target/release/ontopunk-desktop.exe`; `npm run tauri build -- --no-bundle` produces only the executable. As-built notes: [docs/ui.md](docs/ui.md).

</details>

Screenshots from the 2.2.2 build (dark theme, 2026-12-31):

<a href="showcase/screenshots/18-desktop-knowledge-map.png"><img src="showcase/screenshots/18-desktop-knowledge-map.png" width="880" alt="Knowledge map: a doubted premise and its only dependent are contested red, a dual statement and its downstream dependent are justified but affected yellow; the right side shows active cascades, the statement inspector and the Sign a doubt quick action."></a>
<a href="showcase/screenshots/18-desktop-knowledge.png"><img src="showcase/screenshots/18-desktop-knowledge.png" width="880" alt="Knowledge tab: the knowledge inbox lists contested, refuted, affected and proposed statements, with the Doubt and resolve forms signing as the local human key."></a>
<a href="showcase/screenshots/18-desktop-inbox-dark.png"><img src="showcase/screenshots/18-desktop-inbox-dark.png" width="880" alt="Inbox: Needs certification with one total count, Proposals, Needs review and New pages tabs, and the Knowledge map and Knowledge tabs first in the navigation."></a>

## Research foundations

The conflict semantics is not improvised. It takes **Dung's grounded semantics** — Dung, P. M. (1995), "On the acceptability of arguments and its fundamental role in nonmonotonic reasoning, logic programming and n-person games", *Artificial Intelligence* 77(2), 321–357, [doi:10.1016/0004-3702(94)00041-X](https://doi.org/10.1016/0004-3702(94)00041-X): valid proof objects are arguments, open doubts, refutations and contradictions add attacks, and the unique grounded labelling into `in` (accepted), `out` (rejected) and `undecided` decides which proof arguments are accepted, non-explosively and deterministically. Structured arguments follow an **ASPIC+-inspired subset** — Modgil, S. & Prakken, H. (2014), "The ASPIC+ framework for structured argumentation: a tutorial", *Argument & Computation* 5(1), 31–62, [doi:10.1080/19462166.2013.869766](https://doi.org/10.1080/19462166.2013.869766): strict and defeasible rules are declared in the signed vocabulary package, and `onto knowledge doubt <kp-id> --proof <proof-id>` undercuts one defeasible rule application.

Taken: grounded semantics only (the unique least-fixed-point labelling); proof objects as arguments; attacks from doubts, refutations and `contradicts` links; strict/defeasible vocabulary rules with defeasible undercut; a JTMS-inspired justification graph (Doyle 1979) for dependency-directed retraction. Not taken: ASPIC+ preference orderings and rule transposition, Datalog engines (Soufflé/Datomic), ATMS multi-context labels, and ABA (Bondarenko et al. 1997; Toni 2014 appears only as a theoretical reference in decision D6). There is no LLM, no embedding, no network and no MCP in the kernel: this is grounded semantics with an ASPIC+-inspired rule layer, not full ASPIC+.

## Status

`v2.3.1` (2027-01-01) is the current release: tag `v2.3.1` at `490dabd`, green CI on the tagged commit (run 53151064628) and on main (run 53151048922), the first PyPI release `ontopunk` 2.3.1 (`pip install ontopunk`, publish workflow run 53151064651), and the GitHub release "ontopunk v2.3.1" with four unsigned assets — Windows `ontopunk_2.3.1_x64-setup.exe` (1,340,181 bytes, sha256 `334273774324ce702cc9e356bf8301997eb54bb05737d13a65ded6f988b100f9`), Linux `ontopunk_2.3.1_amd64.deb` (1,803,616 bytes, sha256 `24ea1f13fb75649a43e03671e41299298e23511488debbd481ba2b5e5d3f1923`) and `ontopunk_2.3.1_amd64.AppImage` (80,349,688 bytes, sha256 `5775d5d5276de2763251f9fa46a465edbc904746fdfef10cb49f9902160536d4`), and macOS arm64 `ontopunk_2.3.1_aarch64.dmg` (1,558,602 bytes, sha256 `fca1f99c16b18d752576470edd3cab627c7adc6e1f278b830823a10604f4c7cb`); it adds the PyPI packaging (`docs/pypi.md`, complete `pyproject.toml` metadata, the `publish.yml` trusted-publishing workflow), the install block above the demo media, first-launch notes for the unsigned builds, the AGENTS.md/CLAUDE.md comparison table and the issue templates. No runtime code changed.

<details>
<summary>Release history (v1.0.0 to v2.3.1)</summary>

`v1.0.0` was released on 2026-12-21 (tag `v1.0.0`, GitHub release). `v2.0.0` was released on 2026-12-22 (tag `v2.0.0`, GitHub release; ordered memory: commit gate removed from the product, one inbox, human-only certification, `onto revise`, six chat slash commands, unsigned Windows NSIS installer). `v2.0.1` was released on 2026-12-22 (tag `v2.0.1`, GitHub release with the unsigned Windows installer asset `ontopunk_2.0.1_x64-setup.exe`, 1,328,105 bytes): it adds `onto install-chat` for pip/uv installs and keeps `python install_onto.py` for clones. `v2.1.0` was released on 2026-12-23 (tag `v2.1.0`, GitHub release with the unsigned Windows installer asset `ontopunk_2.1.0_x64-setup.exe`, 1,329,181 bytes): it adds `onto repos`, the user-level `repos.json` registry and the repository selector in the desktop app. `v2.1.1` was released on 2026-12-24 (tag `v2.1.1`, GitHub release with the unsigned Windows installer asset `ontopunk_2.1.1_x64-setup.exe`, 1,329,182 bytes): `onto ui` now finds the Windows installed app (`%LOCALAPPDATA%\ontopunk\ontopunk-desktop.exe`) before the repository build. Version 2.2.0 was released on 2026-12-30 (tag `v2.2.0`, GitHub release with the unsigned Windows installer asset `ontopunk_2.2.0_x64-setup.exe`, 1,339,865 bytes): it adds the optional gnosis v0.3 knowledge layer, the `onto knowledge state|inbox|graph|keys|doubt|resolve` commands, the desktop **Knowledge** view and **Knowledge map** with signed human Doubt/Resolve actions, and a 26-method bridge allowlist. Version 2.2.1 was released on 2026-12-31 (tag `v2.2.1` at `cf77ebc`, green CI on the tagged commit and on main, GitHub release with the unsigned Windows installer asset `ontopunk_2.2.1_x64-setup.exe`, 1,340,234 bytes, sha256 `b61b9df7fdcca02fbcdf6a19d8a1d07b0074d82968e57d7d8adb80b52bf51fba`): it fixes repeated gnosis Doubt after a resolution (a second Doubt reopens the statement). Version 2.2.2 was released on 2026-12-31 (tag `v2.2.2` at `65abfda`, green CI on the tagged commit and on main, GitHub release with the unsigned Windows installer asset `ontopunk_2.2.2_x64-setup.exe`, 1,341,011 bytes, sha256 `61abd136318653bf6ac095f33237a788b55f5bbefe867d88ba3cf5f5f4fd7a25`): it reorders the desktop tabs: Knowledge map first on the left and Knowledge second; the initial route stays the inbox. Version 2.3.0 was released on 2026-12-31 (tag `v2.3.0` at `1aeb45b`, green CI on the tagged commit and on main, GitHub release with unsigned assets `ontopunk_2.3.0_x64-setup.exe`, 1,339,661 bytes, sha256 `6628329cf406decfb5b2f9939cb0dc9372826d04b97e8e614dbc2ecb3b6cb525`; `ontopunk_2.3.0_amd64.deb`, 1,803,506 bytes; `ontopunk_2.3.0_amd64.AppImage`, 80,349,688 bytes; `ontopunk_2.3.0_aarch64.dmg`, 1,558,627 bytes): it adds the `onto init --gnosis` first-run wizard, the Linux and macOS bundles, and the 30-second demo. Version 2.3.1 was released on 2027-01-01 (tag `v2.3.1` at `490dabd`, green CI on the tagged commit and on main, the first PyPI release `ontopunk` 2.3.1, GitHub release with unsigned assets `ontopunk_2.3.1_x64-setup.exe`, 1,340,181 bytes, sha256 `334273774324ce702cc9e356bf8301997eb54bb05737d13a65ded6f988b100f9`; `ontopunk_2.3.1_amd64.deb`, 1,803,616 bytes; `ontopunk_2.3.1_amd64.AppImage`, 80,349,688 bytes; `ontopunk_2.3.1_aarch64.dmg`, 1,558,602 bytes): it publishes the package on PyPI (`pip install ontopunk`) with complete metadata and trusted publishing, moves the README install block above the demo media, and adds first-launch notes for the unsigned builds, the AGENTS.md/CLAUDE.md comparison and issue templates.

</details>

## Development showcase

The dated [development showcase](showcase/README.md) records the loop and implementation of QDev from Q-Protokol as it happened: contract versions, milestone entries 01-15 as history, [entry 16](showcase/16-v2-pivot.md) for the v2.0.0 pivot and its v2.0.1 follow-up, [entry 17](showcase/17-repo-selector.md) for the 2.1.0 repository selector and its 2.1.1 launcher follow-up, [entry 18](showcase/18-gnosis-v0-3.md) for the gnosis v0.3 knowledge layer and Knowledge map, [entry 19](showcase/19-first-run-wizard.md) for the `onto init --gnosis` first-run wizard, the Linux/macOS bundle jobs and the 30-second demo, and the desktop screenshots.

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
