# ontopunk development showcase — Q-PROTOKOL at work

ontopunk is built with [Q-PROTOKOL](https://github.com/MardokHPC/Q-PROTOKOL), a local work protocol for repositories maintained with coding agents: a written contract before code, a local working layer that stays outside git, and a commit gate that runs the protocol check on every commit.

This folder records the loop as it happens: dated notes from real sessions and captures of the moments where the protocol did something visible — a gate that passed, a commit that got blocked, a plan that got corrected, an owner decision recorded.

Rules for this folder:

- everything is in English and repository-safe: no machine paths, no personal data;
- machine paths in captures are replaced with `<repo>`;
- nothing is polished after the fact: when the protocol catches a mistake, the mistake goes in the entry too.

| # | Entry | What it shows |
|---|---|---|
| 01 | [Bootstrap](01-bootstrap.md) | Fresh repository, protocol layer initialized, `qp verify` green before any code |
| 02 | [Contract before code](02-contract.md) | Contract written by the QDev contract author, corrected by a real adversarial review |
| 03 | [Contract v2](03-contract-v2.md) | The owner rejects v1 (glossary + regex linter); the contract is re-emitted as a memory scaffold |
| 04 | [Contract v3](04-contract-v3.md) | Human interface added as M9; the repository is made interface-ready from M1 |
| 05 | [Contract v4](05-contract-v4.md) | Answers confirmed; M9 UI replaced by a Tauri + React + React Flow desktop app |
| 06 | [One day, four contract versions](06-contract-decisions.md) | Version history v1 to v4, owner answers, four adversarial reviews, zero code |
| 07 | [M1: first code, first commits](07-m1-core.md) | Core and CLI landed, review bug fixed, 176 tests, four commits through the hook |
| 08 | [M2: candidates and certification](08-m2-candidates.md) | note, certify, discard; write loop closed; review blocker fixed; 241 tests |
| 09 | [M3: brief, search and read models](09-m3-brief-search.md) | Cited budgeted brief, search, feedback, page/candidates/graph; 353 tests |
| 10 | [M4: learn](10-m4-learn.md) | doc/comment/commit extractors, deterministic snippets cache, PGP/binary/1 MiB limits; 400 tests |
| 11 | [M5: commit gate](11-m5-gate.md) | `check --staged` on the git index, state-aware rules 1–4, `ontopunk.check/1`, `docs/gate.md`; 437 tests |
| 12 | [M6: dogfood, docs and bench fixture](12-m6-dogfood.md) | Own certified `memory/`, README + badges + packaging, subsystem docs, `docs/ui.md`, bench-repo with 8 tasks; 449 tests |
| 13 | [M7: benchmarks and the kill decision](13-m7-kill-decision.md) | 23/23 gate cases, A/B 8/8 vs 8/8, the gate blocked a real commit; kill criterion failed, no v1.0 |
| 14 | [M7 follow-up: kill amended, desktop app is M8 / v1.0.0](14-kill-amended-m8-swap.md) | Owner decisions v4.12: brief stays a feature, A/B stays recorded data; M8 = desktop app + release v1.0.0 |
| 15 | [M8: the desktop app and the 1.0.0 release prep](15-m8-desktop-app.md) | Tauri + React + React Flow app, Rust bridge, Brass Gate design, `onto ui`, version 1.0.0; 154 Vitest + 27 Rust tests; 11 screenshots (9 light, 2 dark) |
| 16 | [v2.0.0 pivot: ordered memory](16-v2-pivot.md) | Gate removed, one inbox (exact N), human-only certify + `onto revise`, `check/2`, six chat commands, UI starts on inbox, unsigned Windows NSIS installer, version 2.0.0; QDev-1 layer unchanged |
| 17 | [v2.1.0: repository selector](17-repo-selector.md) | User-level `repos.json` registry, `onto repos [list\|add\|remove]`, repo-less `repos` bridge method, header switcher + Setup installed-repositories panel, version 2.1.0 released 2026-12-23 (tag `v2.1.0` at `25fee9e`, GitHub release "ontopunk v2.1.0" with installer asset `ontopunk_2.1.0_x64-setup.exe`, 1,329,181 bytes, green CI on the tagged commit and on main); follow-up version 2.1.1 released 2026-12-24 (tag `v2.1.1` at `368b2c5`, GitHub release "ontopunk v2.1.1" with installer asset `ontopunk_2.1.1_x64-setup.exe`, 1,329,182 bytes, green CI on the tagged commit and on main): `onto ui` prefers the Windows installed app at `%LOCALAPPDATA%\ontopunk\ontopunk-desktop.exe` over the repository build; 513 Python + 188 Vitest + 30 Rust tests |
| 18 | [v2.2.0: gnosis knowledge layer and Knowledge map](18-gnosis-v0-3.md) | gnosis v0.3 knowledge ontology (knowledge pages, evidence manifests, sealed objects/events, Ed25519, grounded Dung argumentation, structured rules, six vectors a-f), `onto knowledge state\|inbox\|graph\|keys\|doubt\|resolve`, Knowledge tab (hidden automatic key, Doubt/Resolve), full-width Knowledge map (React Flow, legend rail, quick actions, cascade), 26-method bridge; version 2.2.0 released 2026-12-30 (tag `v2.2.0` at `35f6043`, GitHub release "ontopunk v2.2.0" with installer asset `ontopunk_2.2.0_x64-setup.exe`, 1,339,865 bytes; tagged CI run 52855998230 had every job green except the macOS leg, cancelled); follow-up version 2.2.1 released 2026-12-31 (tag `v2.2.1` at `cf77ebc`, GitHub release "ontopunk v2.2.1" with installer asset `ontopunk_2.2.1_x64-setup.exe`, 1,340,234 bytes, green CI on the tagged commit and on main): repeated Doubt after a resolution reopens the statement via a new `nonce` round; follow-up version 2.2.2 released 2026-12-31 (tag `v2.2.2` at `65abfda`, GitHub release "ontopunk v2.2.2" with installer asset `ontopunk_2.2.2_x64-setup.exe`, 1,341,011 bytes, green CI on the tagged commit and on main): desktop tabs reordered with Knowledge map first and Knowledge second |
| 19 | [First-run wizard, Linux/macOS bundles and the 30-second demo](19-first-run-wizard.md) | `onto init --gnosis [--domain NAME]` (local `human`/`sealer`/`vocab` keys in `gnosis-keys/`, signed `ontopunk-core` vocabulary, first justified claim `kp:claim:<domain>:first-evidence`, idempotent), CI `ui-bundle-linux` (unsigned `.deb` + `.AppImage`) and `ui-bundle-macos` (unsigned `.dmg`) next to `ui-bundle`, 30-second real demo `assets/hero/demo.mp4` + `demo.gif` + `demo-poster.png`; 576 Python tests; version 2.3.0 released 2026-12-31 (tag `v2.3.0` at `1aeb45b`, green CI on the tagged commit and on main, GitHub release "ontopunk v2.3.0" with unsigned assets `ontopunk_2.3.0_x64-setup.exe`, 1,339,661 bytes, `ontopunk_2.3.0_amd64.deb`, 1,803,506 bytes, `ontopunk_2.3.0_amd64.AppImage`, 80,349,688 bytes, `ontopunk_2.3.0_aarch64.dmg`, 1,558,627 bytes) |
