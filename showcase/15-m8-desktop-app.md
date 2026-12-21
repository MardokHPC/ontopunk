# 15 — M8: the desktop app (Tauri + React + React Flow) and the 1.0.0 release prep

Date: 2026-12-21. State: M8 desktop app built, verified locally and in CI; tag `v1.0.0` and GitHub release published with green CI (owner go and visual sign-off, 2026-12-21).

M8 (formerly M9 before the v4.12 milestone swap) builds the human interface for the memory: a local desktop app that reads only the CLI's JSON envelopes.

## What was built

- `ui/` app: Tauri 2.13.1 shell + Rust bridge (`onto_call(method, params, repo)`, `onto_ping()`), React 19.3.1 + TypeScript 5.9.3 + Vite 8.4.4 frontend, React Flow (`@xyflow/react` 13.1.0) memory map, Vitest 5.1.2; Rust pinned to 1.99.0 in `ui/src-tauri/rust-toolchain.toml`; `package-lock.json` and `Cargo.lock` committed.
- Bridge: 15-method allowlist with fixed argv templates and validated fields, no shell, cwd = repository root, 60 s timeout (reader threads + `try_wait` + kill), one JSON envelope per call, exit 0/1/2 mapped to ok / violation / blocking error; CLI resolution `onto_bin` setting -> `ONTO_BIN` -> `onto` on PATH -> `python -m ontopunk`; settings hold only the repo path and `onto_bin` in the OS app config dir; the app accepts `--repo <path>` at start.
- Security: capabilities only `core:default`, CSP exactly as specified, no network client, no remote URL, no `dangerouslySetInnerHTML`; `tests/check_repo.py` now scans `ui/src` and `ui/src-tauri/src` for URLs and network code and requires the lockfiles.
- Views: Dashboard, Pages & domains, Page detail (sections with `path:line` citations, anchor panel with diff or last commit, re-certify, demote, feedback), Review queue (promote form + page preview, discard with confirmation), Brief builder (preview never records usage; mark used), Search, Memory map (shared anchors merged, state shapes and colours, legend, filters, zoom/pan/minimap, click opens page, anchor highlights incident pages, read-only), Setup.
- `onto ui [--repo PATH]` launcher implemented (binary lookup: `ONTOPUNK_UI_BIN`, then `ontopunk-desktop` on PATH, then the built target; exit 2 with instructions when missing).
- Design: a UX architecture and a visual system ("Brass Gate", aligned with mardokhpc.github.io: dark navy + brass/amber/patina palette, serif display titles, mono uppercase eyebrows, riveted brass-bordered panels, state badges with text + shape, light companion theme via `prefers-color-scheme`, contrast ledger tested >= 4.5:1, single column under 720 px) were produced by UX Architect and UI Designer subagents first and then implemented.

## How it was verified

- `cd ui && npm test`: 154 Vitest tests (11 files) OK; `npm run typecheck` (`tsc -b`) OK; `npm run build` OK (CSS 54.82 kB, JS 571.97 kB / 179.92 kB gzip).
- `cargo test --manifest-path ui/src-tauri/Cargo.toml`: 27 tests (8 unit + 19 integration, stub CLI via `ONTO_BIN`) OK; `cargo check` clean; `npm run tauri build -- --no-bundle` OK -> `ui/src-tauri/target/release/ontopunk-desktop.exe` (~3.39 MB).
- Core: 480 unittest tests OK on Python 3.14.8 (145.2 s) and 3.10.11 (127.9 s); compileall OK; check_repo ok; qp verify 0.
- Local walk on Windows against this repo: launched the built app with `--repo`, visited every view, ran a brief preview, a search ("gate": 2 matches), the promote-form preview on a real note (written with `onto note` and dismissed through the confirm dialog), and the memory map with all domains, pages and anchors.
- Independent review of `ui/`: PASS WITH FIXES (no blocker): comments translated to English, `minWidth` 760 -> 480 so the under-720 px layout is reachable, engines note, four build devDependencies confirmed in contract v4.13.

## Screenshots (Brass Gate, light theme)

![Dashboard](screenshots/15-desktop-dashboard.png)
![Pages and domains](screenshots/15-desktop-pages.png)
![Page detail](screenshots/15-desktop-page-detail.png)
![Review queue with promote form](screenshots/15-desktop-review.png)
![Discard confirmation](screenshots/15-desktop-discard-confirm.png)
![Brief preview](screenshots/15-desktop-brief.png)
![Search results](screenshots/15-desktop-search.png)
![Memory map](screenshots/15-desktop-graph.png)
![Setup panel](screenshots/15-desktop-setup.png)

Dark theme (the app follows `prefers-color-scheme`; captured with the Windows app theme set to dark):

![Dashboard, dark theme](screenshots/15-desktop-dashboard-dark.png)
![Memory map, dark theme](screenshots/15-desktop-graph-dark.png)

## Commits and release state

- Commits: `b8d9582` the desktop app (ui/); `c3b11ac` `onto ui`, UI hygiene checks, CI `ui` job, version 1.0.0 and docs.
- Version files (core, UI manifests, local layer) are at 1.0.0 and CHANGELOG has `[1.0.0] - 2026-12-21`. The tag `v1.0.0` and the GitHub release were published on 2026-12-21 after green CI on the tagged commit; the owner visual sign-off was given the same day. CI runs on GitHub (first full run passed on 2026-12-21).
