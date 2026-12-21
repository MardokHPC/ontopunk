# 12 — M6: dogfood, docs, packaging and the bench fixture

Date: 2026-12-21. State: M6 closed.

M6 makes ontopunk eat its own memory and show itself to a stranger.

- Own `memory/` at the repo root: domains `cli`, `format`, `gate`, `ranking` with `_domain.md` (steward, scope) and one certified page each (`exit-codes`, `page-format`, `commit-gate`, `relevance`), anchors to real code (`ontopunk/cli/main.py#main`, `ontopunk/core/format.py`, `ontopunk/core/checks.py#check_index`, `ontopunk/core/ranking.py#result_key`, ...), stamped with `onto certify`. `python -m ontopunk check` in the repo root exits 0; `review` shows 4 certified fresh pages, lint clean.
- `examples/bench-repo`: plain fixture repo (code, docs, memory with three domains and six pages in all four states — 2 fresh, 1 needs-review, 2 stale, 1 draft — shared anchors on `src/config.py#load_config` and `src/ledger.py#Ledger.post`), plus `bench/tasks.md` with 8 tasks and an answer key: 2 answers only in certified memory, 2 where a doc contradicts memory, 2 stale pages, 1 draft, 1 needs-review.
- Docs: `docs/format.md`, `docs/freshness.md`, `docs/ranking.md` subsystem references; `docs/ui.md` is the M9 design (Tauri + React + React Flow): views, memory map, bridge allowlist and validation, 60 s timeout and exit mapping, CLI location, security (capabilities `core:default` only, CSP, no network), design bar and cuts — marked design only; `docs/contracts.md` aligned.
- README in suite order (badges + one sentence, honesty table, `What it is` piece -> command -> question, quickstart, what it is not / when to use it, Limits, Quality, Repository structure, roadmap naming M9 / v1.1.0) with 5 local SVG badges in `assets/badges/` (no external badge service). LICENSE (MIT), CHANGELOG (Keep a Changelog, Unreleased), CONTRIBUTING.

## What the independent review caught

Verdict: PASS WITH FIXES, no blocker.

- Answer key T5 cited `parse_batch` for the 50-row limit, which the fixture code does not contain; the authority now points at `docs/legacy.md`, the fresh `ingest/batches` page and `src/config.py` (`batch_size: 50`); the T5 prompt now cites `docs/legacy.md`.
- `docs/format.md` and `docs/contracts.md` said a `_domain.md` under an invalid domain name was ignored silently; it produces the lint finding `invalid domain name: <name>`. Docs fixed and pinned by a test.
- README wording: `needs-review` is for LF-normalized byte changes (CRLF<->LF keeps the hash, a removed path or symbol is `stale`); `check_repo.py` checks tracked file names for the local layer and scans tracked text for drive-letter paths, emails and copyright.
- Two bench-repo fresh pages claimed config is read via `load_config` although the fixture modules never call it; reworded and re-certified (states unchanged). Nits: unused import, plus presence tests for the M6 deliverables (README sections, badges, docs, LICENSE, CHANGELOG, CONTRIBUTING). 447 -> 449 tests.

## Verification

- `python -m unittest discover -s tests -p "test_*.py"`: 449 tests OK on Python 3.14.8 (118.4 s) and 3.10.11 (97.4 s).
- `python -m compileall -q ontopunk tests`: OK; `python tests/check_repo.py`: ok; `qp verify`: 0; `python -m ontopunk check` at the repo root: exit 0 (`check ok (worktree)`, no violations, no warnings).
- Five commits, all through the pre-commit chain: `36f070e` own memory, `5c3d126` bench-repo fixture, `9873e22` subsystem docs + `docs/ui.md`, `ba39aa7` README/badges/packaging, `093b1ec` M6 tests.

![git log, test runs, onto check, hygiene check and protocol verify after M6](screenshots/12-m6-commits.png)

Capture rendered from real command output; machine path replaced with `<repo>`.

## Limits

- CI workflow still never executed (no remote); Python 3.8 only statically guarded locally.
- The pre-commit delegate from `docs/gate.md` is not installed in this repo's hooks; `onto ui` still exits 2 "available from M9".
- Benchmarks (`docs/bench/gate.json`, `brief.json`, agent A/B) are M7; no measured number is quoted yet.
