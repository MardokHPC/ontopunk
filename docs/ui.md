# ontopunk desktop app — v2.2.0 gnosis Knowledge view and Knowledge map (after 2.0.0, 2.0.1, 2.1.0, 2.1.1)

**Status: v2.0.0 was released on 2026-12-22 (tag `v2.0.0`, GitHub release,
green CI on the tagged commit, owner go; version bumped, tests green, unsigned
Windows installer built). Version 2.0.1 was released on 2026-12-22 (tag
`v2.0.1` at `7e1cb37` with green CI and the GitHub release "ontopunk v2.0.1"
carrying the unsigned Windows NSIS installer `ontopunk_2.0.1_x64-setup.exe`,
1,328,105 bytes, as an asset); it adds `onto install-chat`. The app lives in
`ui/` (Tauri 2 + React + TypeScript + React Flow) and `onto ui [--repo PATH]`
launches it. Initial screen is the single inbox ("Needs certification"); the
v1.0.0 M8 app shipped on 2026-12-21 (owner visual sign-off, tag `v1.0.0`); the
11 v2 screenshots were refreshed on 2026-12-22 from the 2.0.1 build (same file
names, neutral checkout path) and the v2 inbox owner visual check was given on
2026-12-22 (the v1 screenshots in `showcase/screenshots/` remain v1
history). Version 2.1.0 was released on 2026-12-23 (tag `v2.1.0` at `25fee9e`
with green CI and the GitHub release "ontopunk v2.1.0" carrying the unsigned
Windows NSIS installer `ontopunk_2.1.0_x64-setup.exe`, 1,329,181 bytes, as an
asset); it adds the CLI-owned user-level repository registry and the
repository selector in the desktop app. Version 2.1.1 was released on 2026-12-24
(tag `v2.1.1` at `368b2c5` with green CI and the GitHub release
"ontopunk v2.1.1" carrying the unsigned Windows NSIS installer
`ontopunk_2.1.1_x64-setup.exe`, 1,329,182 bytes, as an asset): `onto ui` finds
the Windows installed app before the repository build, and the version
manifests and badge move to 2.1.1.** Version 2.2.0 was released on 2026-12-30
(tag `v2.2.0` at `35f6043`; its tagged CI run 52855998230 had every job green
except the macOS test leg, cancelled, and the GitHub release "ontopunk v2.2.0"
carries the unsigned Windows NSIS installer `ontopunk_2.2.0_x64-setup.exe`,
1,339,865 bytes, as an asset): it adds the optional gnosis v0.3 knowledge
layer, the `onto knowledge` commands and the desktop Knowledge view and
Knowledge map. Version 2.2.1 was released on 2026-12-31 (tag `v2.2.1` at `cf77ebc`, green CI on the tagged commit and on main, and the GitHub release
"ontopunk v2.2.1" carrying the unsigned Windows NSIS installer
`ontopunk_2.2.1_x64-setup.exe`, 1,340,234 bytes, as an asset): it fixes
repeated gnosis Doubt after a resolution. Version 2.2.2 was released on 2026-12-31 (tag `v2.2.2` at `65abfda`, green CI on the tagged commit and on main, and the GitHub release "ontopunk v2.2.2" carrying the unsigned Windows NSIS installer `ontopunk_2.2.2_x64-setup.exe`, 1,341,011 bytes, as an asset): it reorders the desktop tabs (Knowledge map first, Knowledge second; the default route stays the inbox). Version 2.3.0 was released on 2026-12-31 (tag `v2.3.0` at `1aeb45b`, green CI on the tagged commit and on main, and the GitHub release "ontopunk v2.3.0" carrying the unsigned assets `ontopunk_2.3.0_x64-setup.exe`, 1,339,661 bytes, `ontopunk_2.3.0_amd64.deb`, 1,803,506 bytes, `ontopunk_2.3.0_amd64.AppImage`, 80,349,688 bytes, and `ontopunk_2.3.0_aarch64.dmg`, 1,558,627 bytes): it adds the `onto init --gnosis` first-run wizard, the Linux and macOS bundles and the 30-second demo. Version 2.3.1 was released on 2027-01-01 (tag `v2.3.1` at `490dabd`, green CI on the tagged commit and on main, the first PyPI release `ontopunk` 2.3.1, and the GitHub release "ontopunk v2.3.1" carrying the unsigned assets `ontopunk_2.3.1_x64-setup.exe`, 1,340,181 bytes, `ontopunk_2.3.1_amd64.deb`, 1,803,616 bytes, `ontopunk_2.3.1_amd64.AppImage`, 80,349,688 bytes, and `ontopunk_2.3.1_aarch64.dmg`, 1,558,602 bytes): a packaging-only release with no runtime code change.

The gnosis v0.3 Knowledge map (first tab, `#/knowledge-map`) — a full-width
dedicated React Flow graph with reproducible doubt propagation, a collapsible
legend rail and Sign/Resolve quick actions — plus the Knowledge view (second
tab, `#/knowledge`) with read-only state/inbox, automatic gnosis-key selection
and signed human Doubt/Resolve forms. Anchor pages, the anchor-page inbox and
the six chat commands are unchanged.

The app is a local desktop window — Tauri 2 + React + TypeScript + React Flow
(`@xyflow/react`) — over the existing Python core. It is not a web server and
not a second implementation of any rule: the Rust bridge spawns the installed
`onto` CLI with `--json`, and the frontend renders the versioned envelopes
documented in [docs/contracts.md](contracts.md). The app never writes project
files itself; every mutation goes through the same CLI commands and service
functions described in [docs/format.md](format.md) and
[docs/freshness.md](freshness.md). The sections below record the design; the
"As built" section records what shipped in M8.

## As built (M8) — updated for v2.0.0

### Repository layout

```text
ui/
├── package.json  package-lock.json  tsconfig*.json  vite.config.ts  index.html  .gitignore
├── src/
│   ├── main.tsx  App.tsx  client.tsx  routes.tsx  routes.test.ts
│   ├── views/       Inbox (initial), InboxEditor, Dashboard, Pages, PageDetail, Review, Brief,
│   │                Search, Graph, Knowledge, KnowledgeMap, Setup (+ views.test.tsx, inbox.test.tsx, Knowledge.test.tsx, KnowledgeMap.test.tsx)
│   ├── components/  AnchorPanel, ConfirmDialog, CopyButton, EmptyState, ErrorPanel, GraphLegend,
│   │                Header, InboxCard, LintFindings, LoadingState, PageTable, RepoList, StateBadge, StateShape
│   ├── graph/       buildGraph.ts, layout.ts, knowledgeGraph.ts (+ buildGraph.test.ts, layout.test.ts, knowledgeGraph.test.ts)
│   ├── lib/         bridge.ts, envelopes.ts, filters.ts, format.ts, forms.ts, repos.ts, results.ts, shapes.ts (+ tests)
│   ├── styles/      tokens.css, app.css, tokens.test.ts (contrast ledger)
│   └── fixtures/    18 committed JSON envelopes (mini-*, bench-*, inbox, check/2, error-exit1/2)
└── src-tauri/
    ├── Cargo.toml  Cargo.lock  rust-toolchain.toml  tauri.conf.json  build.rs
    ├── capabilities/default.json        # core:default only, main window
    ├── src/main.rs  src/lib.rs  src/onto.rs
    ├── tests/onto_bridge.rs  tests/fixtures/onto_stub.py
    ├── icons/icon.ico  gen/schemas/
    └── target/ (ignored)
```

`ui/node_modules/`, `ui/dist/` and `ui/src-tauri/target/` are ignored.
`tests/export_ui_fixtures.py` regenerates the committed fixtures from
`examples/mini` and `examples/bench-repo`; `tests/test_ui_fixtures.py` fails if
they drift.

### Stack and toolchains (exact pins)

- Frontend: React `19.3.1`, React DOM `19.3.1`, TypeScript `5.9.3`, Vite
  `8.4.4`, `@xyflow/react` `13.1.0`, Vitest `5.1.2`,
  `@vitejs/plugin-react` `6.3.1`, `@tauri-apps/api` `2.13.0`,
  `@tauri-apps/cli` `2.13.1`. Node `26.x` LTS + npm
  (`engines.node` `>=26 <27`).
- Rust shell: Tauri `2.13.1`, `tauri-build` `2.8.1`, `serde` `1.0.230`,
  `serde_json` `1.0.157`; toolchain pinned to Rust `1.99.0` in
  `ui/src-tauri/rust-toolchain.toml` (never a floating `stable`).
- Lockfiles committed: `ui/package-lock.json`, `ui/src-tauri/Cargo.lock`.
- The window is titled `ontopunk` (1280x860, minimum 480x560); the bundle is
  active with the Windows `nsis` target (`bundle.active: true`,
  `bundle.targets: ["nsis"]`, icons `icons/icon.png` and `icons/icon.ico`), so
  `npm run tauri build` produces the unsigned NSIS installer under
  `ui/src-tauri/target/release/bundle/nsis/` plus the release executable;
  `npm run tauri build -- --no-bundle` produces only the executable.
- Platform requirements: Windows 10+ (MSVC Build Tools, WebView2), macOS
  10.15+ (Xcode CLI, WKWebView), Linux with `webkit2gtk-4.1` (`libsoup3`,
  glibc >= 2.35: Ubuntu 22.04+, Debian 12+). Only Windows has been exercised
  locally; the CI `ui` job targets `ubuntu-22.04`.

### Design system: "Brass Gate"

- One stylesheet system with CSS custom properties in
  `ui/src/styles/tokens.css` (color, spacing 4/8/12/16/24/32/48, radius
  4/8/10/999, type scale, shadows, focus width); `ui/src/styles/app.css` holds
  the component styles.
- The palette is aligned with the site at https://mardokhpc.github.io/. Dark
  tokens: `#0B0F14` background, `#141B23` panel, `#C8923A` brass, `#E8B25A`
  brass-hi, `#F5A524` amber, `#2F9E9A` patina, `#E8E2D4` bone, `#FF5A4E` red,
  `#7BD389` ok. A light companion palette is the default `:root`; the dark
  palette applies under `prefers-color-scheme: dark`.
- System fonts only: display serif stack (Bodoni 72 / Bodoni MT / Didot /
  Georgia / Times New Roman), `system-ui` sans stack, `ui-monospace` mono
  stack; no downloaded fonts.
- The header has a theme control (System / Light / Dark): the default follows
  `prefers-color-scheme`, and a manual override is persisted in webview-local
  storage.
- State is never colour alone: every state shows text and a shape
  (`StateShape.tsx`): `fresh` circle, `needs-review` diamond, `stale`
  triangle, `draft` hollow square, missing anchor cross, plus text labels.
- Contrast ledger: `ui/src/styles/tokens.test.ts` parses both themes and
  asserts foreground-on-panel ratios against a ledger, all >= 4.5:1 (for
  example bone 13.43 dark / 15.28 light, brass 6.3 / 5.36, amber 8.5 / 5.4,
  patina 5.35 / 5.94, red 5.64 / 6.16, ok 9.52 / 6.15). Light brass is below
  4.5:1 on the iron background, so brass-hi is used there; state fg/bg pairs,
  command and diff colors, and focus styles are checked too.
- Visible focus styles, keyboard-operable forms, single column under 720 px,
  explicit empty states and error panels, and a header naming the repository
  and the memory state.

### Bridge and security as implemented

- Exactly two Tauri commands in `ui/src-tauri/src/lib.rs`:
  `onto_call(method, params, repo)` and `onto_ping(options?)`; the webview can
  call nothing else (`capabilities/default.json` lists only `core:default`
  for the main window).
- `onto_call` maps a fixed 26-method allowlist to fixed argv templates (the gnosis read-only
  `knowledge_state`/`knowledge_inbox`/`knowledge_graph`/`knowledge_keys` methods and the signed
  human `knowledge_doubt`/`knowledge_resolve` methods):
  read `review`, `inbox`, `page`, `candidates`, `graph`, `domains`, `domain`,
  `brief_preview`, `search`, `check` (no `staged` parameter), `repos`,
  `knowledge_state`, `knowledge_inbox`, `knowledge_graph`, `knowledge_keys`; write `certify_candidate`,
  `certify_page`, `demote_page`, `revise`, `discard`, `feedback`,
  `brief_mark_used`, `init`, `learn`, `knowledge_doubt`, `knowledge_resolve`.
  Every field is validated server-side (ids and slugs `^[a-z0-9][a-z0-9-]*$`;
  owner 1..80 characters safe role token; title <= 200, task <= 2000, query <=
  500, revise text <= 1000, anchor <= 300; `max_chars` <= 1,000,000; search
  limit <= 200; gnosis `kp:` ids and `sha256:` handles validated, outcome and
  basis in their closed sets, reason/note <= 2000 characters; `repo` an
  existing directory for repository methods). `repos` (`onto repos --json`,
  expected schema `ontopunk.repos/1`) and `knowledge_keys` (`onto knowledge
  keys --json`, expected schema `ontopunk.knowledge_keys/1`) are repo-less:
  they ignore the `repo` argument, validate no repository directory, run
  without a `cwd`, and are parsed/validated before repository validation so
  `repo: ""` is accepted. No raw argv or shell string crosses the bridge.
  `revise` passes the replacement body through child stdin with
  `--body-file -`, so the app writes no temporary file into the repository.
- Spawn: `std::process::Command` (no shell), `cwd` = repository root; stdout
  and stderr are drained on two reader threads while the parent polls
  `try_wait()` and kills the child after 60 s (probe timeout 10 s); stdout
  must be one JSON object whose schema matches the method's expected envelope.
  Result: `{ok, exit_code, schema, payload, stderr}`.
- Exit mapping: exit 0 renders the payload; exit 1 shows structural lint or
  validation findings in place (never silently retried); exit 2, non-JSON
  output, missing envelope or spawn failure shows a blocking error panel with
  stderr and a "check CLI" hint; `ontopunk.error/1` messages are shown as
  text. `ontopunk.check/2` `info` rows (needs-review/stale/unresolved-anchor)
  are informational and never block.
- CLI resolution order: `onto_bin` setting -> `ONTO_BIN` environment variable
  -> `onto` on `PATH` -> `python -m ontopunk` (`python`, then `python3`). No
  Python is bundled. `onto_ping` runs `onto --version` and reports which
  candidate answered; if none does, the Setup view opens with install
  instructions and an `onto_bin` field. The only persisted settings are the
  last repository path and `onto_bin`, in `settings.json` in the OS app config
  directory (never in the repository). `saved_repo` reports the saved
  repository only while its directory still exists (`repo: null` otherwise),
  so a vanished repository makes the app open the Setup gate with the
  repository selector instead of an unusable inbox. The separate `repos.json`
  registry lives in the same config directory, is written only by the CLI and
  is read by the app through `onto repos --json` (bridge method `repos`).
- Security: CSP exactly
  `default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'ipc: http://ipc.localhost'; frame-ancestors 'none'; base-uri 'none'`;
  no HTTP listener, port, remote URL, CDN, font, analytics or update endpoint;
  no network client crate, no `fetch`, `XMLHttpRequest`, `WebSocket`,
  `EventSource` or `sendBeacon`; no `dangerouslySetInnerHTML`; all display
  strings are text; release builds load bundled assets. `tests/check_repo.py`
  scans `ui/src/` and `ui/src-tauri/src/` for those forbidden patterns and
  requires both lockfiles and `rust-toolchain.toml`.
- Builds are unsigned: the Windows NSIS installer is the only bundle target,
  with no code signing, notarization, auto-update, accounts, multi-user or
  remote access. The GitHub release carries the unsigned Windows NSIS
  installer as a release asset (`ontopunk_2.0.1_x64-setup.exe` for 2.0.1;
  `ontopunk_2.1.0_x64-setup.exe` for 2.1.0, 1,329,181 bytes;
  `ontopunk_2.1.1_x64-setup.exe` for 2.1.1, 1,329,182 bytes;
  `ontopunk_2.2.0_x64-setup.exe` for 2.2.0, 1,339,865 bytes;
  `ontopunk_2.2.1_x64-setup.exe` for 2.2.1, 1,340,234 bytes;
  `ontopunk_2.2.2_x64-setup.exe` for 2.2.2, 1,341,011 bytes, from the CI
  `ui-bundle` artifact on the tagged commit); the CI `ontopunk-windows-nsis`
  artifact remains. The v2.0.0 installer asset was attached to the old release
  separately.

### Verification (measured)

- Core: 569 `unittest` tests OK (Python 3.14.8, 1 skipped: symlink
  creation without privilege on Windows; 513 at 2.1.1, 56 added for gnosis
  v0.3); `tests/test_ui_fixtures.py` proves the committed fixtures
  match regenerated core envelopes. The v2 core adds `ontopunk.inbox/1`,
  `ontopunk.revise/1`, `ontopunk.init/1` and `ontopunk.check/2` (F1/F2); 2.1.0
  adds `ontopunk.repos/1` and `ontopunk.repos_change/1`; 2.1.1 adds the
  Windows installed-app step to `onto ui` binary resolution; gnosis v0.3 adds
  `ontopunk.knowledge_state/1`, `ontopunk.knowledge_inbox/1`,
  `ontopunk.knowledge_graph/1`, `ontopunk.knowledge_keys/1` and
  `ontopunk.knowledge_event/1`.
- Frontend (gnosis v0.3 branch): `npm test` (Vitest) 204 tests in 16 files OK;
  `npm run typecheck` (`tsc -b`) OK; `npm run build` (Vite) OK, CSS 69.66 kB,
  JS 643.68 kB (195.77 kB gzip).
- Rust (gnosis v0.3 branch): `cargo test --manifest-path src-tauri/Cargo.toml`
  30 tests OK (9 unit + 21 integration, including the six gnosis bridge
  methods); `cargo check --manifest-path
  src-tauri/Cargo.toml` OK. No local 2.2.x bundle was built: the 2.2.2 NSIS
  installer comes from the CI `ui-bundle` job on the tagged commit
  (`ontopunk_2.2.2_x64-setup.exe`, 1,341,011 bytes / 1.28 MiB; the 2.2.1
  installer was `ontopunk_2.2.1_x64-setup.exe`, 1,340,234 bytes; the 2.2.0
  installer was `ontopunk_2.2.0_x64-setup.exe`, 1,339,865 bytes); the earlier
  2.1.1 installer was `ontopunk_2.1.1_x64-setup.exe` (1,329,182 bytes /
  1.27 MiB). The
  executable size is still the v2.0.0 build measurement: `npm run tauri build
  -- --no-bundle` writes the unsigned executable
  (`ui/src-tauri/target/release/ontopunk-desktop.exe`, 3,403,264 bytes / 3.40
  MB); `npm run tauri build` writes the unsigned NSIS installer under
  `ui/src-tauri/target/release/bundle/nsis/` (`ontopunk_2.0.0_x64-setup.exe`
  was the v2.0.0 build, 1.27 MiB / 1,327,379 bytes) on Windows; the v1.0.0
  build was an unsigned executable about 3.39 MB.
- CI: the `ui` job in `.github/workflows/ci.yml` (ubuntu-22.04, Node 26,
  pinned Rust, `webkit2gtk-4.1` and Tauri build packages) runs `npm ci`,
  `npm run typecheck`, `npm test`, `npm run build`, `cargo test`,
  `cargo check` and `npm run tauri build -- --no-bundle`. The `ui-bundle` job
  on `windows-latest` (Node 26, pinned Rust) runs `npm ci` and
  `npm run tauri build` and uploads the unsigned installer as the
  `ontopunk-windows-nsis` artifact; the workflow itself has no signing or
  release step (the release asset is attached separately). The workflow runs
  on GitHub; the first full run passed on 2026-12-21.
- Release asset: the GitHub release for 2.2.2 carries the unsigned NSIS
  installer `ontopunk_2.2.2_x64-setup.exe` (1,341,011 bytes; released
  2026-12-31, from the CI `ui-bundle` artifact of the tagged run); the 2.2.1
  release carries `ontopunk_2.2.1_x64-setup.exe` (1,340,234 bytes; released
  2026-12-31); the 2.2.0
  release carries `ontopunk_2.2.0_x64-setup.exe` (1,339,865 bytes; released
  2026-12-30); the 2.1.1
  release carries `ontopunk_2.1.1_x64-setup.exe` (1,329,182 bytes; released
  2026-12-24); the 2.1.0 release carries `ontopunk_2.1.0_x64-setup.exe`
  (1,329,181 bytes; released 2026-12-23); the 2.0.1 release carries
  `ontopunk_2.0.1_x64-setup.exe` (1,328,105 bytes; released 2026-12-22). The
  executable size above was measured on the v2.0.0 build.
- Owner visual sign-off: **v1.0.0 given** (2026-12-21); **v2.0.0 inbox
  given** (2026-12-22; the 11 v2 screenshots were refreshed 2026-12-22 from
  the 2.0.1 build). The 2.1.0 repository selector has **no visual sign-off and
  no new screenshots yet**: it is covered by SSR markup tests (`views.test.tsx`:
  states, `aria-disabled`, switch-error alert), pure helper and switch-plan
  tests (`repos.test.ts`) and `npm run typecheck`. The 2.1.1 launcher fix
  records **no new visual sign-off or screenshots** either. The gnosis v0.3
  Knowledge view and Knowledge map have **no visual sign-off yet**; their
  2.2.2 screenshots (`18-desktop-knowledge-map.png`, `18-desktop-knowledge.png`,
  `18-desktop-inbox-dark.png`, dark theme) were captured on 2026-12-31 from the
  installed 2.2.2 build, and the views are covered by SSR markup and guard
  tests (`Knowledge.test.tsx`, `KnowledgeMap.test.tsx`), pure graph tests
  (`knowledgeGraph.test.ts`), route and schema tests, typecheck and the Rust
  bridge tests.

### Screenshots

The 11 v2 screenshots were recaptured on 2026-12-22 from the 2.0.1 build with
the same file names and a neutral checkout path (no drive-letter path); the
owner visual sign-off was given on 2026-12-22. The v1.0.0 screenshots remain
in `showcase/screenshots/` as history.

**v2.2.2 desktop (2026-12-31 capture, dark theme)**

| view | screenshot |
|---|---|
| Knowledge map (doubt cascade) | [18-desktop-knowledge-map.png](../showcase/screenshots/18-desktop-knowledge-map.png) |
| Knowledge inbox and actions | [18-desktop-knowledge.png](../showcase/screenshots/18-desktop-knowledge.png) |
| Inbox | [18-desktop-inbox-dark.png](../showcase/screenshots/18-desktop-inbox-dark.png) |

**v2 desktop (2026-12-22 capture, 2.0.1 build)**

| view | screenshot |
|---|---|
| Inbox / Needs certification (Proposals) | [16-desktop-inbox.png](../showcase/screenshots/16-desktop-inbox.png) |
| Inbox, Needs review tab | [16-desktop-inbox-needs-review.png](../showcase/screenshots/16-desktop-inbox-needs-review.png) |
| Inbox, New pages tab | [16-desktop-inbox-new-pages.png](../showcase/screenshots/16-desktop-inbox-new-pages.png) |
| Edit and certify | [16-desktop-edit-and-certify.png](../showcase/screenshots/16-desktop-edit-and-certify.png) |
| Discard confirmation | [16-desktop-discard-confirm.png](../showcase/screenshots/16-desktop-discard-confirm.png) |
| Inbox, dark theme | [16-desktop-inbox-dark.png](../showcase/screenshots/16-desktop-inbox-dark.png) |
| Pages & domains | [16-desktop-pages.png](../showcase/screenshots/16-desktop-pages.png) |
| Review queue | [16-desktop-review.png](../showcase/screenshots/16-desktop-review.png) |
| Brief builder | [16-desktop-brief.png](../showcase/screenshots/16-desktop-brief.png) |
| Search | [16-desktop-search.png](../showcase/screenshots/16-desktop-search.png) |
| Memory map | [16-desktop-graph.png](../showcase/screenshots/16-desktop-graph.png) |

**v1.0.0 (history)**

| view | screenshot |
|---|---|
| Dashboard | [15-desktop-dashboard.png](../showcase/screenshots/15-desktop-dashboard.png) |
| Pages & domains | [15-desktop-pages.png](../showcase/screenshots/15-desktop-pages.png) |
| Page detail | [15-desktop-page-detail.png](../showcase/screenshots/15-desktop-page-detail.png) |
| Review queue | [15-desktop-review.png](../showcase/screenshots/15-desktop-review.png) |
| Discard confirmation | [15-desktop-discard-confirm.png](../showcase/screenshots/15-desktop-discard-confirm.png) |
| Brief builder | [15-desktop-brief.png](../showcase/screenshots/15-desktop-brief.png) |
| Search | [15-desktop-search.png](../showcase/screenshots/15-desktop-search.png) |
| Memory map | [15-desktop-graph.png](../showcase/screenshots/15-desktop-graph.png) |
| Setup / Repository & CLI | [15-desktop-setup.png](../showcase/screenshots/15-desktop-setup.png) |
| Dashboard, dark theme | [15-desktop-dashboard-dark.png](../showcase/screenshots/15-desktop-dashboard-dark.png) |
| Memory map, dark theme | [15-desktop-graph-dark.png](../showcase/screenshots/15-desktop-graph-dark.png) |

## Views

The app is a single window with these views, all built. All data comes from
CLI `--json` envelopes; a refresh re-runs the commands on demand (there is no
file watcher).

| view | envelope / bridge method | what it shows and does |
|---|---|---|
| **Inbox (initial, `#/`)** | `inbox` (`ontopunk.inbox/1`), `learn`, `check` (`ontopunk.check/2`) | "Needs certification": total N and counts straight from the one inbox envelope (no recount in TypeScript). Tabs Proposals / Needs review / New pages; each card shows `text`, `anchors`, `files` and `diff` (collapsible long text). Actions Certify (one-click defaults; disabled with the reason when `defaults.ready` is false), Edit and certify (minimal editor), Discard on proposal cards only with confirmation. Refresh, Refresh snippets (`learn`) and Run check (lint findings plus informational freshness rows, never blocking). Shows inbox lint findings. |
| Minimal editor (inbox panel) | `revise` (`ontopunk.revise/1`) | Prefilled from card defaults; fields title, owner, domain, slug, anchors and body text (candidate text for proposals, full page body for pages), plus "Save as draft"; inline validation errors; submits one `revise` call (body via stdin `--body-file -`) and returns to the inbox refreshed |
| Pages / Domains | `domains`, `domain` (`ontopunk.domains/1`, `ontopunk.domain/1`) | Domains with steward, scope and counts; pages filtered by domain and state; state badges (`fresh`, `needs-review`, `stale`, `draft`) with text labels and shapes besides colour |
| Page detail | `page` (`ontopunk.page/1`) | Header metadata; the four sections with `path:line` citations; anchor panel with per-anchor state, reasons and `git diff HEAD -- <path>` (or the last-commit summary when clean); actions re-certify, demote to draft, feedback helpful/unhelpful |
| Dashboard (secondary, `#/dashboard`) | `review` (`ontopunk.review/1`) | Counts by state and domain; attention first; draft/fresh tables and domains. No gate wording |
| Review queue | `candidates` (`ontopunk.candidates/1`) | Pending notes and snippets with source ref; preview of the page a promotion would create; promote form (owner, domain, slug, title, anchors, certified-or-draft mode) calling the `certify_candidate` bridge method; discard button with confirmation; lists of needs-review and stale pages. Secondary to the inbox |
| Brief builder | `brief_preview`, `brief_mark_used` (`ontopunk.brief/1`) | Task, domain, max-chars inputs; preview calls `brief_preview` (`onto brief ... --no-usage --json`) and never writes usage; "mark used" calls `brief_mark_used` (`onto brief ... --json`); copy button; omitted list; lint errors shown as an error state |
| Search | `search` (`ontopunk.search/1`) | Query with domain, status, kind and limit filters; ranked results with score, state, tier and unverified label; click opens the page |
| Memory map | `graph` (`ontopunk.graph/1`) | The React Flow graph described below |
| Knowledge (`#/knowledge`) | `knowledge_state` (`ontopunk.knowledge_state/1`), `knowledge_inbox` (`ontopunk.knowledge_inbox/1`), `knowledge_keys` (`ontopunk.knowledge_keys/1`), `knowledge_doubt`/`knowledge_resolve` (`ontopunk.knowledge_event/1`) | Gnosis v0.3: attention sections (`contested`, `refuted`, `affected`, `proposed`), computed state tiles and table with affected flag and proof handle, split red/yellow doubt impact, gnosis-key selector (human keys, last choice remembered in webview storage) and signed human Doubt/Resolve forms |
| Knowledge map (`#/knowledge-map`) | `knowledge_graph` (`ontopunk.knowledge_graph/1`) | Dedicated React Flow map of gnosis statements and links: layered dependency layout, state cards (justified, affected, contested, refuted, proposed, superseded), proof handles, edge tones by relation and target cascade, active red/yellow doubt propagation with animated cascade links, inspector, active-cascade panel and legend |
| Setup / Repository & CLI | `onto_ping`, `init` (`ontopunk.init/1`), `repos` (`ontopunk.repos/1`) | **Installed repositories** panel (ready entries open via `onto_ping({repo})`, non-ready entries focusable with `aria-disabled` and a state label, Refresh list), repository path and `onto_bin` fields, CLI probe result (`onto --version`), Initialize repository action (`onto init --json`, reloads the list), install instructions when no CLI candidate answers; the app installs and downloads nothing |

The editor is the minimal edit-and-certify form only: there is no full prose
editor and no page deletion. Discard applies to proposal cards only; pages are
never deleted in the app or CLI. Certifying, revising and discarding are
human actions in the app or CLI; no agent chat command certifies, and no tray
badge or popup exists. The app never commits and never writes repository
files itself.

## Repository selector (2.1.0)

The app reads the CLI-owned user-level registry through the repo-less `repos`
bridge method (`onto repos --json`, schema `ontopunk.repos/1`). The list
appears in two places:

- **Header switcher**: the repository name is a `<details>`/`<summary>`
  (`title="Switch repository"`); opening it shows "Installed repositories",
  the sorted `RepoList` (`ui/src/components/RepoList.tsx`), a "Refresh list"
  button and an "Open another folder…" link to `#/setup`. The details closes
  when an entry is picked, when the setup link is clicked, on an outside
  pointerdown and on Escape. A failed switch is shown inside the menu with
  `role="alert"` via the `switchError` prop from `App.tsx` (cleared on the next
  attempt).
- **Setup panel**: an "Installed repositories" panel after "CLI status" (also
  rendered by the no-repository gate), with the same list, "Refresh list", and
  the typed repository path / `onto_bin` form kept as the fallback.

Behavior:

- `ui/src/lib/repos.ts` sorts ready entries first, then lowercase name, then
  path; labels states `Ready`, `Folder missing` and `No memory/ (run onto
  init)`; only `ready` entries are openable; `sameRepoPath` compares POSIX
  paths exactly and normalizes Windows drive paths (`^[A-Za-z]:[\\/]`) by
  converting backslashes to slashes, stripping trailing separators (except the
  root) and lowercasing. `aria-current="true"` marks the current repository.
- Non-ready entries are focusable buttons with `aria-disabled="true"` (not the
  HTML `disabled` attribute), keep their state chip text, and their click
  handler is a no-op so keyboard and screen-reader users can read the state.
- `planRepoOpen(result)` in `ui/src/lib/repos.ts` is the pure transition used
  by `openRepo`: a successful `onto_ping({repo})` result maps to the inbox
  route (`#/`) and a failure maps to the error message (stderr or `Could not
  open repository`), with no navigation. `openRepo` in `App.tsx` stays the thin
  caller and single switch point for header, Setup and gate. `missing` and
  `uninitialized` entries stay non-openable with their state label.
- On load (once the CLI answers) and on Refresh / after `onto init`, the app
  calls `bridge.call('repos', {}, '')`; a warning payload (`corrupt repos.json:
  treated as empty` or `cannot read repos.json: <reason>`) is shown inline;
  an old CLI that rejects `onto repos --json` shows the error in the same panel
  while the typed path field keeps working.
- When the saved repository directory vanished, `onto_ping` reports
  `repo: null` (`saved_repo` in `src-tauri/src/lib.rs`), so the app opens the
  Setup gate with the selector instead of the inbox.
- The app never writes `repos.json` and never registers a repository itself:
  `onto init` (best effort) and `onto repos add`/`remove` are the only writers.
- Verification: pure helpers and the switch transition are unit-tested in
  `ui/src/lib/repos.test.ts` (`sortRepoEntries`, `sameRepoPath` including
  Windows separators/trailing separator/root, `planRepoOpen` success and
  failure) plus `envelopes.test.ts` and `results.test.ts`; markup is covered by
  SSR in `views.test.tsx` (SetupPanel states, header details/summary, link
  class, `aria-disabled` entries, switch error alert, error and old-CLI
  fallbacks). Closing the `<details>` on outside pointerdown/Escape and the
  actual `openRepo` integration in a live webview are not unit-tested (no DOM
  testing library dependency); they rely on the SSR markup, typecheck and
  manual browser checks. No 2.1.0 or 2.1.1 visual sign-off or screenshots yet.

## Memory map (React Flow)

Input: `ontopunk.graph/1` (`{schema, domain_filter, nodes, edges}` from
`onto graph --json`), with domain nodes, page nodes (state, reasons) and anchor
nodes (path, symbol, `missing`).

- `ui/src/graph/buildGraph.ts` maps the payload to React Flow nodes and edges:
  - **Domain nodes**: neutral pill.
  - **Page nodes**: rounded solid for `certified` + `fresh`; dashed for
    `draft`; amber for `needs-review`; red for `stale`. The label includes the
    title and the state text.
  - **Anchor nodes**: monospace file path and optional `#symbol`; missing
    anchors are drawn struck-through red with a cross.
  - **Edges**: domain -> page is membership (thin neutral); page -> anchor is
    solid grey when fresh, amber dashed when `needs-review`, red dashed when
    `stale` or the anchor is missing.
- **Shared anchors**: an anchor string used by several pages is one anchor
  node with several incoming edges (the core payload already deduplicates
  anchor nodes by full anchor text, e.g. one `src/refunds.py` node used by two
  pages).
- **States**: page state is shown by colour, shape and text; missing anchors
  by strike-through, cross and text; the legend repeats state text and shapes.
- **Deterministic layout**: `ui/src/graph/layout.ts` computes a left-to-right
  layered layout with three columns (domains, pages, anchors), ordered by id,
  stable across runs; no external layout library.
- **Controls**: legend with state text and shapes; filter by domain and state;
  zoom, pan and minimap from React Flow built-ins; click a page node opens its
  detail; click an anchor highlights incident pages.
- **Read-only**: no graph editing, no dragging that changes the model, no
  page-to-page semantic links. The graph draws only domain -> page and page ->
  anchor edges; semantic links are a declared cut.

## Knowledge view (gnosis v0.3)

`ui/src/views/Knowledge.tsx` renders the optional gnosis knowledge layer:

- `KnowledgeInboxView` shows the separate knowledge attention lists from
  `ontopunk.knowledge_inbox/1`: counts and sections `contested`, `refuted`,
  `affected`, `proposed` (each statement id rendered as text, `none` when
  empty).
- `KnowledgeView` shows state tiles for the five computed states
  (`proposed`, `justified`, `contested`, `refuted`, `superseded`), then a
  sorted table of statements with state, the yellow `affected` marker and the
  proof handle when present, then the split red/yellow impact per statement
  target from `ontopunk.knowledge_state/1`. An empty payload shows an explicit
  empty state.
- `KnowledgeActionsView` has two forms, both human-initiated and signed by the
  local human key: **Doubt** (statement `kp:` id, optional reason, optional
  undercut proof handle) and **Resolve** (doubt event id, outcome
  `withdrawn|cleared|refuted`, basis `withdrawal|decision|evidence`, optional
  evidence handle, optional note). The signing key is invisible: with one
  human key in `knowledge_keys` the panel shows only `Signing as <label>`;
  with several it shows a label-only dropdown; fingerprints are never rendered
  in the DOM, and there is no manual fingerprint field. Keys live in
  `gnosis-keys/`; the last choice is stored in webview-local storage
  (`ontopunk.gnosis.actor`) and actions are disabled when no human key exists.
  After a signed Doubt the success notice and the last-doubt storage
  (`ontopunk.gnosis.lastDoubt`) auto-fill **Doubt to resolve** (cleared on
  successful resolution; the validation message tells a manual user to paste
  the sha256 event id shown after Sign doubt). `buildDoubtParams`/
  `buildResolveParams` validate ids, `sha256:` handles, enums and text limits
  with the same limits as the Rust bridge; outcomes render a success notice
  with target, a violation banner or a blocked panel, and a successful signed
  event refreshes state, inbox and keys.
- `KnowledgeScreen` calls `knowledge_state`, `knowledge_inbox` and
  `knowledge_keys` through the bridge (loading, blocked, violation and
  unexpected-payload states use the existing panels). There is no key
  generation or key editing in the UI; keys stay in the user config directory
  `gnosis-keys/`.
- The Knowledge tab is additive: anchor pages, the anchor inbox N, the six
  chat commands and all unrelated views are unchanged.
- Tests: `ui/src/views/Knowledge.test.tsx` covers envelope guards and SSR
  markup for both views, the key selector and the action forms; `routes.test.ts`
  locks the eight navigation tabs; `results.test.ts` locks the 26 method
  schemas. There is no visual sign-off for the Knowledge view yet; the 2.2.2
  dark-theme screenshot is `18-desktop-knowledge.png`.

## Knowledge map (gnosis v0.3)

`ui/src/views/KnowledgeMap.tsx` is the dedicated graph tab (`#/knowledge-map`),
separate from the Knowledge list/actions tab. Input is `ontopunk.knowledge_graph/1`
from `onto knowledge graph --json` with `nodes`, `edges` and `impact`.

- `ui/src/graph/knowledgeGraph.ts` builds the deterministic layout and model:
  - **Layered layout**: `derived_from` premises are ranked left; the longest
    dependency chain moves derived statements right (columns 300 px wide,
    shorter columns vertically centred, ordered by statement id); acyclic
    fallback handles unexpected cycles.
  - **Node cards** (`KnowledgeFlowNode`): kind pill, state text + SVG shape,
    `affected` and `doubted` flags, proof badge when a handle exists, title and
    local id. State classes: justified patina, affected amber glow (diamond),
    contested red (triangle), refuted red (cross), proposed dashed grey
    (square), superseded muted dashed (hollow diamond); asserted impact
    targets carry a dashed red outline. The selected node gets an amber
    outline.
  - **Edges**: `derived_from` (2 px, `green`/`yellow`/`red` from the premise
    target's state and affected flag, dashed grey when proposed/superseded),
    `contradicts` red dotted, `supersedes` brass dashed, `supports` patina
    dotted, `quotes` muted dotted, other relations (`about`, `answers`,
    `objects_to`, `broader`, `part_of`) neutral thin. Edge labels print the
    relation name (`derived_from` as "derived from"). Active cascade links are
    animated and 3 px wide; clean independent proof branches stay green even
    when their conclusion is yellow.
- `KnowledgeMapBoard` wires React Flow (read-only: no drag/connect, zoom, pan,
  fit view, minimap with state colours) and the side panels:
  - **Doubt propagation**: lists every entry of `impact` with red/yellow
    counts and ids; clicking a target selects that node.
  - **Statement details**: a statement selector plus title, id, kind, state,
    affected chip, proof handle, evidence manifest handle and links in/out
    with clickable neighbour ids; links to `#/knowledge` for signing.
  - **Sign a doubt**: quick-action panel on the selected node; uses the same
    hidden label-only key selection and last-actor storage as the Knowledge
    tab, has optional reason and undercut proof handle, validates with
    `buildDoubtParams`, calls `knowledge_doubt`, stores the signed doubt for
    prefilled Resolve, shows the target and reloads `knowledge_graph` so the
    cascade lights up without leaving the map.
  - **Resolve a doubt**: quick-action panel on the right for the last signed
    doubt (target shown, no sha ids): outcome, basis, optional evidence handle
    and note; validates with `buildResolveParams`, calls `knowledge_resolve`,
    clears the pending doubt and reloads the graph.
  - **Collapsible legend**: the left rail (`Legend` vertical toggle) opens the
    detailed state/edge legend over its own 320 px sidebar; collapsed it is a
    slim 46 px rail so the map stays large.
  - **Layout**: the map route uses a full-width `app-main--knowledge-map`
    (no 1280 px cap), grid `legend rail | graph | quick actions side`, canvas
    height `calc(100vh - 270px)`; graph toolbar and state chips stay above the
    canvas.
  - **Legend** content: state swatches, edge styles and the propagation
    direction hint (a doubt propagates to statements derived from the doubted
    node, not to its premises; doubt a premise to see the cascade).
- The header shows `N statements · N links · N affected · N active doubts`,
  per-state count chips, Fit view and a Knowledge actions link. After a
  Doubt/Resolve in the Knowledge tab, `client.refresh()` reloads
  `knowledge_graph` and the cascade recolours in place.
- Tests: `ui/src/graph/knowledgeGraph.test.ts` (layout ranks, deterministic
  model, node classes/shapes, edge tones/animations, labels);
  `ui/src/views/KnowledgeMap.test.tsx` (graph/keys guards, impact panel,
  inspector, sign-doubt panel, resolve quick action, legend SSR);
  `routes.test.ts`; `results.test.ts`. No visual sign-off for the Knowledge
  map yet; the 2.2.2 dark-theme screenshot is `18-desktop-knowledge-map.png`.

## CLI bridge (`ui/src-tauri/src/onto.rs`)

The Rust layer exposes exactly two Tauri commands:

- `onto_call(method, params, repo)` — run one allowlisted CLI method against a
  repository.
- `onto_ping()` — runs `onto --version` to confirm the CLI and Python are
  available (and saves an optional `repo`/`onto_bin` settings update).

`method` is one of a fixed allowlist, each mapped to a fixed argv template with
validated scalar fields:

- ids and slugs: `^[a-z0-9][a-z0-9-]*$`;
- roles, titles and anchors: lists of safe tokens (validated server-side, not
  passed as free-form flags);
- task and query text: passed as a single argument after `--task` / as the
  query positional;
- `repo`: an existing directory; no free-form extra flags.

Read methods: `review`, `inbox`, `page`, `candidates`, `graph`, `domains`,
`domain`, `brief_preview` (`onto brief ... --no-usage --json`), `search`,
`check` (`onto check --json`, no `staged` parameter). Write methods:
`certify_candidate`, `certify_page`, `demote_page`, `revise` (body via stdin
with `--body-file -`), `discard`, `feedback`, `brief_mark_used`
(`onto brief ... --json`), `init` (`onto init --json`), `learn`
(`onto learn --json`). The gnosis methods are `knowledge_state` (`onto
knowledge state --json`), `knowledge_inbox` (`onto knowledge inbox --json`),
`knowledge_graph` (`onto knowledge graph --json`), `knowledge_keys` (`onto
knowledge keys --json`), `knowledge_doubt` (`onto knowledge doubt <kp-id>
--actor ... [--reason ...] [--proof ...] --json`) and `knowledge_resolve`
(`onto knowledge resolve <doubt-id> --actor ... --outcome ... --basis ...
[--evidence ...] [--note ...] --json`); the six fixed argv templates accept no
raw flags. The frontend never passes raw argv or a shell string.

Expected schemas: `check` expects `ontopunk.check/2`; `inbox` expects
`ontopunk.inbox/1`; `revise` expects `ontopunk.revise/1`; `init` expects
`ontopunk.init/1`; `learn` expects `ontopunk.learn/1`; `knowledge_state`
expects `ontopunk.knowledge_state/1`; `knowledge_inbox` expects
`ontopunk.knowledge_inbox/1`; `knowledge_graph` expects
`ontopunk.knowledge_graph/1`; `knowledge_keys` expects
`ontopunk.knowledge_keys/1`; `knowledge_doubt`/`knowledge_resolve` expect
`ontopunk.knowledge_event/1`.

Spawn and parsing:

- `std::process::Command` (no shell), `cwd` = repository root.
- stdout and stderr are read on two reader threads while the parent polls
  `try_wait()` and kills the child after 60 s (std only, no extra crate).
- stdout must be exactly one JSON object whose `schema` matches the expected
  envelope; otherwise the call is an error.
- The result returned to the webview is
  `{ok, exit_code, schema, payload, stderr}`.

Mapping to UI states:

- **exit 0** -> render `payload`.
- **exit 1** -> validation state: the payload's `lint` is shown in place;
  never silently retried. `check` exit 1 is structural lint only; the
  `ontopunk.check/2` `info` rows (needs-review/stale/unresolved-anchor) are
  informational and never fail.
- **exit 2**, non-JSON stdout, missing envelope or spawn failure -> blocking
  error panel with the `stderr` text and a "check CLI" hint.
- `ontopunk.error/1` envelopes (`category` `violation` or `cannot-judge`,
  `message`, `exit_code`) are read from stdout when present; the message is
  shown as text.

## CLI location

Resolution order:

1. the repository setting `onto_bin` (stored in the app config directory);
2. the `ONTO_BIN` environment variable;
3. `onto` on `PATH`;
4. `python -m ontopunk` (the same interpreter as the user's Python 3.8+).

No Python is bundled in the app. If no candidate answers `onto --version`, the
app opens the setup panel with the exact install commands and a path field;
nothing is installed or downloaded by the app. The last repository path and
`onto_bin` are the only values persisted, in `settings.json` in the OS app
config directory, never in the repository. The app also accepts
`--repo <path>` (or `--repo=<path>`) as a startup argument; a valid path is
persisted like a Save from Setup.

## Launcher (`onto ui`)

`onto ui [--repo PATH]` launches the desktop app detached (no shell, stdio
detached; Windows `DETACHED_PROCESS` + `CREATE_NEW_PROCESS_GROUP`, POSIX
`start_new_session`) and exits 0 with no output on success. Binary resolution
order:

1. `ONTOPUNK_UI_BIN` when it names an existing file;
2. `ontopunk-desktop` (`.exe` on Windows) on `PATH`;
3. on Windows only, the per-user NSIS install
   `%LOCALAPPDATA%\ontopunk\ontopunk-desktop.exe` when `LOCALAPPDATA` is set
   and the file exists (a missing or empty `LOCALAPPDATA` skips this step);
4. the repository build
   `ui/src-tauri/target/release/ontopunk-desktop(.exe)` relative to the
   ontopunk package root.

The installed-app step is Windows-only (the NSIS installer installs per user
and does not put the app on `PATH`); macOS and Linux have no verified install
path yet and keep env, `PATH`, repository build. With `--repo PATH`, `PATH`
must be an existing directory; it is resolved to an absolute path and passed
as `--repo <path>`. Without `--repo`, no repository argument is passed. If the
binary is not found, the command exits 2 with build instructions (`npm ci`
then `npm run tauri build -- --no-bundle` from `ui/`), the per-user Windows
install location, or `ONTOPUNK_UI_BIN`; an invalid `--repo` or spawn failure
also exits 2 with stderr `onto: <message>` and empty stdout. `--json` is not
accepted. The full contract is in [docs/contracts.md](contracts.md) under
`onto ui`.

## App security

- No HTTP listener, no port, no remote origin.
- Tauri capabilities (`ui/src-tauri/capabilities/default.json`) list only
  `core:default` (window/app basics) for the main window; no shell,
  filesystem, HTTP, dialog, process or updater plugin is installed. The webview
  can call only the registered `onto_call` and `onto_ping` commands.
- CSP in `tauri.conf.json`:
  `default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'ipc: http://ipc.localhost'; frame-ancestors 'none'; base-uri 'none'`.
- No remote URL, CDN, font, analytics or update endpoint in HTML, CSS,
  TypeScript or Rust; no network client crate and no `fetch` call.
- React escapes untrusted text by default and no `dangerouslySetInnerHTML` is
  allowed; every display string from payloads is rendered as text.
- Tauri devtools and the dev server exist only in development mode; release
  builds load bundled assets.
- Builds are unsigned, with no auto-update, no accounts, no multi-user and no
  remote access.

## Design bar

The M8 acceptance bar (implemented; signed off by the owner on 2026-12-21)
still applies to the v2 inbox and editor; the v2 visual sign-off was given on
2026-12-22:

- One stylesheet system with CSS custom properties (color, spacing, radius,
  type scale); light and dark themes via `prefers-color-scheme`, with a header
  theme control (System / Light / Dark; a manual override is persisted in
  webview-local storage); system font stack.
- Semantic state palette checked by a contrast script: body text contrast
  >= 4.5:1.
- Every state is shown with text and a shape or icon besides colour
  (`fresh`, `needs-review`, `stale`, `draft`, unverified candidate, missing
  anchor).
- Visible focus styles and keyboard-operable forms.
- Single column under 720 px.
- Explicit empty states and error panels (never a blank view, never a silently
  swallowed error).
- A header naming the repository and the memory state.

Owner visual sign-off for v1.0.0 was given on 2026-12-21; the 11 v2
screenshots were refreshed on 2026-12-22 from the 2.0.1 build and the v2
inbox visual sign-off was given on 2026-12-22. The v1 screenshots remain in
`showcase/screenshots/` as history.

## Declared cuts (v2.0.0)

- No full prose editor beyond the minimal edit-and-certify body editor; the
  app never composes certify/revise/discard itself, every write is one CLI
  call.
- No page deletion; Discard applies to proposal candidates only.
- No tray badge, popup or notification surface.
- No commit gate, pre-commit delegate, hook installer or auto-commit.
- No app settings beyond `onto_bin` and the repository path in `settings.json`;
  the installed-repositories list is a CLI-owned user-level registry
  (`repos.json`) read via `onto repos --json` and never written by the app.
- Read-only memory map; no graph editing and no page-to-page semantic links.
- No accounts, multi-user, remote access, file watcher, plugins, HTTP server,
  bundled Python or telemetry.
- Unsigned builds; the Windows NSIS installer is the only bundle target
  (`bundle.active: true`, `bundle.targets: ["nsis"]`); no code signing,
  notarization or auto-update.
- No diff against certified bytes: only hashes are stored, so the anchor panel
  shows the current git diff or last commit ([docs/freshness.md](freshness.md)).
- No ESLint in `v1.0.0`; TypeScript strict via `tsc -b` keeps the UI
  dependencies minimal.
- Gnosis v0.3 Knowledge view and map: the key selector lists local human keys
  from `gnosis-keys/` and remembers the last choice in webview storage, but
  there is no key generation or editing; no knowledge page, evidence or
  vocabulary authoring, no bundle export, no proof-tree drill-down, no graph
  editing/dragging/connecting. The UI reads state/inbox/graph/keys and signs
  Doubt/Resolve events.

## Verification

Measured on the Windows development machine:

- Core: `unittest` suite 569 tests OK (Python 3.14.8, 1 skipped:
  symlink creation without privilege on Windows; 513 at 2.1.1, 56 added for
  gnosis v0.3); `tests/test_ui_fixtures.py` regenerates the
  committed fixtures and fails on drift.
- Frontend (gnosis v0.3 branch): `npm test` (Vitest) 204 tests in 16 files OK;
  `npm run typecheck` (`tsc -b`) OK; `npm run build` (Vite) OK (CSS 69.66 kB,
  JS 643.68 kB / 195.77 kB gzip).
- Rust (gnosis v0.3 branch): `cargo test --manifest-path src-tauri/Cargo.toml`
  30 tests OK (9 unit + 21 integration, including the six gnosis bridge
  methods); `cargo check --manifest-path
  src-tauri/Cargo.toml` OK. No local 2.2.x bundle was built: the 2.2.2 NSIS
  installer comes from the CI `ui-bundle` job on the tagged commit
  (`ontopunk_2.2.2_x64-setup.exe`, 1,341,011 bytes / 1.28 MiB; the 2.2.1
  installer was `ontopunk_2.2.1_x64-setup.exe`, 1,340,234 bytes; the 2.2.0
  installer was `ontopunk_2.2.0_x64-setup.exe`, 1,339,865 bytes); the earlier
  2.1.1 installer was `ontopunk_2.1.1_x64-setup.exe` (1,329,182 bytes /
  1.27 MiB). The
  executable size is still the v2.0.0 build measurement: `npm run tauri build
  -- --no-bundle` writes the unsigned executable (3,403,264 bytes / 3.40 MB);
  `npm run tauri build` writes the unsigned NSIS installer under
  `ui/src-tauri/target/release/bundle/nsis/` (`ontopunk_2.0.0_x64-setup.exe`
  was the v2.0.0 build, 1.27 MiB / 1,327,379 bytes) on Windows.
- CI: the `ui` job in `.github/workflows/ci.yml` runs `npm ci`,
  `npm run typecheck`, `npm test`, `npm run build`, `cargo test`,
  `cargo check` and `npm run tauri build -- --no-bundle` on `ubuntu-22.04`
  with Node 26, the pinned Rust toolchain and `webkit2gtk-4.1` build
  packages. The `ui-bundle` job on `windows-latest` runs `npm ci` and
  `npm run tauri build` and uploads the unsigned installer as the
  `ontopunk-windows-nsis` artifact; the workflow itself has no signing or
  release step (the release asset is attached separately). The workflow runs
  on GitHub; the first full run passed on 2026-12-21.
- Release: version `2.0.0` was released on 2026-12-22 (tag `v2.0.0` and the
  GitHub release, green CI on the tagged commit, owner go; v1.0.0 was tagged
  and released on 2026-12-21). Version `2.0.1` was released on 2026-12-22:
  tag `v2.0.1` at `7e1cb37` with green CI and the GitHub release "ontopunk
  v2.0.1" whose assets carry the unsigned NSIS installer
  `ontopunk_2.0.1_x64-setup.exe` (1,328,105 bytes); the CLI adds `onto
  install-chat`. Version `2.1.0` was released on 2026-12-23: tag `v2.1.0` at
  `25fee9e` with green CI on the tagged commit and on main, and the GitHub
  release "ontopunk v2.1.0" whose assets carry the unsigned NSIS installer
  `ontopunk_2.1.0_x64-setup.exe` (1,329,181 bytes, from the CI `ui-bundle`
  artifact of the tagged run); it adds the repository selector, `onto repos`
  and the user-level `repos.json` registry. Version `2.1.1` was released on
  2026-12-24: tag `v2.1.1` at `368b2c5` with green CI on the tagged commit
  and on main, and the GitHub release "ontopunk v2.1.1" whose assets carry
  the unsigned NSIS installer `ontopunk_2.1.1_x64-setup.exe` (1,329,182 bytes,
  from the CI `ui-bundle` artifact of the tagged run); `onto ui` finds the
  Windows installed app before the repository build. Version `2.2.0` was
  released on 2026-12-30: tag `v2.2.0` at `35f6043` (its tagged CI run
  52855998230 had every job green except the macOS test leg, cancelled), and
  the GitHub release "ontopunk v2.2.0" whose assets carry the unsigned NSIS
  installer `ontopunk_2.2.0_x64-setup.exe` (1,339,865 bytes, from the CI
  `ui-bundle` artifact of the tagged run); it adds the gnosis v0.3 knowledge
  layer, the `onto knowledge` commands and the desktop Knowledge view and
  Knowledge map. Version `2.2.1` was released on 2026-12-31: tag `v2.2.1` at
  `cf77ebc` with green CI on the tagged commit (run 52860277628) and on main
  (run 52860272067), and the GitHub release "ontopunk v2.2.1" whose assets
  carry the unsigned NSIS installer `ontopunk_2.2.1_x64-setup.exe` (1,340,234
  bytes, sha256
  `b61b9df7fdcca02fbcdf6a19d8a1d07b0074d82968e57d7d8adb80b52bf51fba`, from
  the CI `ui-bundle` artifact of the tagged run); it fixes repeated gnosis
  Doubt after a resolution (a new `nonce` round reopens the statement).
  Version `2.2.2` was released on 2026-12-31: tag `v2.2.2` at `65abfda` with
  green CI on the tagged commit (run 52989044629) and on main (run 52989040599),
  and the GitHub release "ontopunk v2.2.2" whose assets carry the unsigned NSIS
  installer `ontopunk_2.2.2_x64-setup.exe` (1,341,011 bytes, sha256
  `61abd136318653bf6ac095f33237a788b55f5bbefe867d88ba3cf5f5f4fd7a25`, from
  the CI `ui-bundle` artifact of the tagged run); it reorders the desktop tabs
  (Knowledge map first, Knowledge second; the default route stays the inbox).
  Version `2.3.0` was released on 2026-12-31: tag `v2.3.0` at `1aeb45b` with
  green CI on the tagged commit (run 53035964124) and on main (run 53035938025),
  and the GitHub release "ontopunk v2.3.0" whose assets carry the unsigned
  Windows NSIS installer `ontopunk_2.3.0_x64-setup.exe` (1,339,661 bytes, sha256
  `6628329cf406decfb5b2f9939cb0dc9372826d04b97e8e614dbc2ecb3b6cb525`), the
  Linux bundles `ontopunk_2.3.0_amd64.deb` (1,803,506 bytes) and
  `ontopunk_2.3.0_amd64.AppImage` (80,349,688 bytes) and the macOS dmg
  `ontopunk_2.3.0_aarch64.dmg` (1,558,627 bytes, arm64), all from the tagged
  CI run; it adds the `onto init --gnosis` first-run wizard, the Linux and
  macOS bundle jobs and the 30-second demo.
  Version `2.3.1` was released on 2027-01-01: tag `v2.3.1` at `490dabd` with
  green CI on the tagged commit (run 53151064628) and on main (run 53151048922),
  the publish workflow run 53151064651 uploading `ontopunk-2.3.1-py3-none-any.whl`
  (97,041 bytes) and `ontopunk-2.3.1.tar.gz` (220,128 bytes) to PyPI, and the
  GitHub release "ontopunk v2.3.1" whose assets carry the unsigned Windows NSIS
  installer `ontopunk_2.3.1_x64-setup.exe` (1,340,181 bytes, sha256
  `334273774324ce702cc9e356bf8301997eb54bb05737d13a65ded6f988b100f9`), the
  Linux bundles `ontopunk_2.3.1_amd64.deb` (1,803,616 bytes) and
  `ontopunk_2.3.1_amd64.AppImage` (80,349,688 bytes) and the macOS dmg
  `ontopunk_2.3.1_aarch64.dmg` (1,558,602 bytes, arm64), all from the tagged
  CI run; no runtime code changed.
