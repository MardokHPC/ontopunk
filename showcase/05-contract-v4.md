# 05 — Contract v4: human interface becomes a Tauri + React + React Flow desktop app

Date: 2026-12-20. State: still no code, no commits.

The project owner answered all eight open questions. Seven confirmed the defaults; one replaced the M9 interface form: instead of the standard-library loopback web UI of v3, the human interface is a modern desktop app built with Tauri 2, React 19, TypeScript, Vite and React Flow (@xyflow/react). The contract was re-emitted as v4 (dated 2026-12-20, replacing v3 in the same local layer file, ignored and never tracked). The contract author wrote only that file; this entry records the change.

Note for the record: entry 04 describes the loopback web UI started by `onto ui`. That form is superseded by this entry; older entries are never edited.

## What v4 changes

- M9 stack: Tauri 2 desktop app under `ui/` (`ui/src/` React + TypeScript, `ui/src-tauri/` Rust), with React Flow for a read-only "memory map" view: domains to pages to anchors, shared anchors merged, state colours and shapes, deterministic layout, legend, filters, click opens the page.
- Dependency boundary: the Python core and CLI stay Python 3.8+ standard library only, no Python lockfile; the UI is a separate app with pinned, committed toolchains (Node 26 LTS + `package-lock.json`, exact Rust pin in `rust-toolchain.toml` + `Cargo.lock`, Tauri 2.13.x, React 19.3.1, `@xyflow/react` 13.1.0, Vite 8.4.4). The CLI works without building the app.
- Bridge: allowlisted Tauri commands (`onto_call`, `onto_ping`) validate fields and spawn `onto` or `python -m ontopunk --json` with no shell and no HTTP listener; standard-library-only 60 s watchdog; exit codes 0/1/2 and error envelopes map to UI states; one new envelope `ontopunk.graph/1` plus read models `review`, `page`, `candidates`.
- Verified answers now binding: certify stamps the page header, conservative freshness, local ignored agent notes, blocking gate with draft escape, 8-task A/B and kill rule, cuts, names and license holder MardokHPC, release order `v1.0.0` at M8 and `v1.1.0` at M9.
- Hours: M0–M7 44.25 h, M8 3 h, M9 56 h (was 30 h), total 103.25 h.

## Adversarial review

A real reviewer subagent (`reviewer`) reviewed the changed parts: it flagged the missing standard-library timeout on the Rust command, an impossible "pinned >= version" phrasing for Rust, two missing `@tauri-apps` packages, and inconsistent exit codes and milestone placement for `onto review`, `onto page` and `onto ui`. Fixed in one iteration: standard-library-only timeout via reader threads and `try_wait`, exact Rust pin, added packages, and aligned decisions, architecture and milestones sections.
