# ontopunk desktop app — M9 design (not built yet)

**Status: design only.** This file is the M9 design for `v1.1.0`, written in
M6. Nothing under `ui/` exists yet; `onto ui` is a reserved command that exits
2 with `onto: ui is available from M9`. The app starts only after M8
(`v1.0.0`), and a failed M9 does not invalidate `v1.0.0`. Where this document
says "will", it is a binding plan for M9, not a description of current code.

The app is a local desktop window — Tauri 2 + React + TypeScript + React Flow
(`@xyflow/react`) — over the existing Python core. It is not a web server and
not a second implementation of any rule: the Rust bridge spawns the installed
`onto` CLI with `--json`, and the frontend renders the versioned envelopes
documented in [docs/contracts.md](contracts.md). The app never writes project
files itself; every mutation goes through the same CLI commands and service
functions described in [docs/format.md](format.md) and
[docs/freshness.md](freshness.md).

## Planned layout and toolchains

```text
ui/
├── package.json  package-lock.json  tsconfig*.json  vite.config.ts  index.html
├── src/
│   ├── main.tsx  App.tsx  routes.tsx
│   ├── views/       Dashboard, Pages, PageDetail, Review, Brief, Search, Graph
│   ├── components/  state badges, forms, anchor panel, graph legend
│   ├── graph/       buildGraph.ts (payload -> nodes/edges), layout.ts
│   ├── lib/         bridge.ts (Tauri invoke), envelope types/guards, formatters
│   ├── styles/      tokens.css, app.css (light/dark, contrast-checked palette)
│   └── fixtures/    JSON envelopes exported from core for tests
└── src-tauri/
    ├── Cargo.toml  Cargo.lock  rust-toolchain.toml  tauri.conf.json  build.rs
    ├── capabilities/default.json
    ├── src/main.rs  src/lib.rs  src/onto.rs
    └── tests/         allowlist, argv building, envelope and exit-code mapping
```

Planned versions (exact patches pinned at M9 install and committed):
Tauri `2.13.x` (Rust MSRV 1.92.0), `@tauri-apps/cli` and `@tauri-apps/api` 2.x
matching Tauri 2.13.x, React `19.3.x`, `@xyflow/react` `13.1.x`, Vite `8.4.x`,
Vitest `5.1.x`, TypeScript `5.9.x`. Toolchains: Node `26.x` LTS + npm, and one
exact Rust version `>= 1.92.0` in `rust-toolchain.toml` (never a floating
`stable`). Committed lockfiles: `ui/package-lock.json`,
`ui/src-tauri/Cargo.lock`. Platform requirements: Windows 10+ (MSVC Build
Tools, WebView2), macOS 10.15+ (Xcode CLI, WKWebView), Linux with
`webkit2gtk-4.1` (`libsoup3`, glibc >= 2.35: Ubuntu 22.04+, Debian 12+).
Builds are unsigned and require no installer; bundles are cut.

`onto ui [--repo PATH]` becomes the launcher for the installed app in M9 (or
exits 2 with instructions when the app is not installed).

## Views

The app is a single window with these views. All data comes from CLI `--json`
envelopes; a refresh re-runs the commands on demand (there is no file watcher).

| view | envelope / bridge method | what it shows and does |
|---|---|---|
| Dashboard | `review` (`ontopunk.review/1`) | Counts by state and domain; `stale` and `needs-review` pages first, with their reasons; pending candidate count; quick links to pages, review queue, brief and graph |
| Pages / Domains | `domains`, `domain` (`ontopunk.domains/1`, `ontopunk.domain/1`) | Domains with steward, scope and counts; pages filtered by domain and state; state badges (`fresh`, `needs-review`, `stale`, `draft`) with text labels and shapes besides colour |
| Page detail | `page` (`ontopunk.page/1`) | Header metadata; the four sections with `path:line` citations; anchor panel with per-anchor state, reasons and `git diff HEAD -- <path>` (or the last-commit summary when clean); actions re-certify, demote to draft, feedback helpful/unhelpful |
| Review queue | `candidates` (`ontopunk.candidates/1`) | Pending notes and snippets with source ref; preview of the page a promotion would create; promote form (owner, domain, slug, title, anchors, certified-or-draft mode) calling the `certify_candidate` bridge method (`onto certify <candidate-id> ...`); discard button; lists of needs-review and stale pages |
| Brief builder | `brief_preview`, `brief_mark_used` (`ontopunk.brief/1`) | Task, domain, max-chars inputs; preview calls `brief_preview` (`onto brief ... --no-usage --json`) and never writes usage; "mark used" calls `brief_mark_used` (`onto brief ... --json`); copy button; omitted list; lint errors shown as an error state |
| Search | `search` (`ontopunk.search/1`) | Query with domain, status, kind and limit filters; ranked results with score, state, tier and unverified label; click opens the page |
| Memory map | `graph` (`ontopunk.graph/1`) | The React Flow graph described below |
| Setup panel | `onto_ping` | Shown when no CLI candidate answers `onto --version`: exact install commands and an `onto_bin` path field; the app installs and downloads nothing |

There is no prose editor and no page deletion: pages are edited in the user's
editor and re-certified from the page detail or with the CLI. The review queue
creates a new page only through `certify`; the human clicks the action that
runs the command.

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
    anchors are drawn struck-through red.
  - **Edges**: domain -> page is membership (thin neutral); page -> anchor is
    solid grey when fresh, amber dashed when `needs-review`, red dashed when
    `stale` or the anchor is missing.
- **Shared anchors**: an anchor string used by several pages is one anchor
  node with several incoming edges (the core payload already deduplicates
  anchor nodes by full anchor text, e.g. one `src/refunds.py` node used by two
  pages).
- **States**: page state is shown by colour, shape and text; missing anchors
  by strike-through and text; the legend repeats state text and shapes.
- **Deterministic layout**: `ui/src/graph/layout.ts` computes a left-to-right
  layered layout with three columns (domains, pages, anchors), sorted by id,
  stable across runs; no external layout library.
- **Controls**: legend with state text and shapes; filter by domain and state;
  zoom, pan and minimap from React Flow built-ins; click a page node opens its
  detail; click an anchor highlights incident pages.
- **Read-only**: no graph editing, no dragging that changes the model, no
  page-to-page semantic links. The graph draws only domain -> page and page ->
  anchor edges; semantic links are a declared cut.

## CLI bridge (`ui/src-tauri/src/onto.rs`)

The Rust layer exposes exactly two Tauri commands:

- `onto_call(method, params, repo)` — run one allowlisted CLI method against a
  repository.
- `onto_ping()` — runs `onto --version` to confirm the CLI and Python are
  available.

`method` is one of a fixed allowlist, each mapped to a fixed argv template with
validated scalar fields:

- ids and slugs: `^[a-z0-9][a-z0-9-]*$`;
- roles, titles and anchors: lists of safe tokens (validated server-side, not
  passed as free-form flags);
- task and query text: passed as a single argument after `--task` / as the
  query positional;
- `repo`: an existing directory; no free-form extra flags.

Read methods: `review`, `page`, `candidates`, `graph`, `domains`, `domain`,
`brief_preview` (`onto brief ... --no-usage --json`), `search`, `check`.
Write methods: `certify_candidate`, `certify_page`, `demote_page`, `discard`,
`feedback`, `brief_mark_used` (`onto brief ... --json`). The frontend never
passes raw argv or a shell string.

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
- **exit 1** -> validation or gate state: the payload's `lint` / `violations`
  are shown as errors in place; never silently retried.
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
`onto_bin` are the only values persisted, in the OS app config directory,
never in the repository.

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

The M9 acceptance bar (checked in the real window by the user):

- One stylesheet system with CSS custom properties (color, spacing, radius,
  type scale); light and dark themes via `prefers-color-scheme`; system font
  stack.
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

M9 is accepted visually by the user in a real window; screenshots go to
`showcase/` and are added to this document when the app exists.

## Declared cuts (M9)

- No prose editor in the app; pages are edited in the user's editor.
- No page deletion.
- No settings beyond `onto_bin` and the repository path.
- Read-only memory map; no graph editing and no page-to-page semantic links.
- No accounts, multi-user, remote access, file watcher, plugins, HTTP server,
  bundled Python or telemetry.
- Unsigned builds; no installers, code signing, notarization or auto-update
  required.
- No diff against certified bytes: only hashes are stored, so the anchor panel
  shows the current git diff or last commit ([docs/freshness.md](freshness.md)).
- No ESLint in `v1.1.0`; TypeScript strict via `tsc -b` keeps the UI
  dependencies minimal.

## Verification plan (M9)

- `npm test` (Vitest), `npm run typecheck` (`tsc -b`), `npm run build` (Vite),
  `cargo test`, `cargo check` and `tauri build --no-bundle` green in a CI `ui`
  job on `ubuntu-22.04` with Node 26, pinned Rust and `webkit2gtk-4.1` dev
  packages.
- `tests/test_ui_fixtures.py` regenerates the committed `ui/src/fixtures/`
  envelopes from core and fails if they drift.
- A Windows development-machine build runs every view; the user signs off
  visually.
- `docs/ui.md` is updated with screenshots, README gains screenshots,
  `CHANGELOG.md` gains `1.1.0`, and tag `v1.1.0` is created only with the
  user's go after green CI on that commit.
