# 08 — M2: candidates, certification and the write loop

Date: 2026-12-20. State: M2 closed.

M2 adds the write side of the loop. `onto note` appends a candidate to `.onto/notes.jsonl` (id = 12 hex of sha256 over `note\0<HEAD or ->\0<normalized text>`, file sorted by id, same note at the same commit is a no-op). `onto certify` turns a candidate into a tracked `memory/<domain>/<slug>.md` page — certified and stamped by default, `--draft` for a draft page — or re-stamps an existing page and rewrites its canonical header; `--draft` on a page demotes it and removes the three `certified_*` keys. `onto discard` adds an id to `.onto/decisions.json`, and promoted or dismissed candidates stop counting in `onto review`.

New envelopes `ontopunk.note/1`, `ontopunk.certify/1`, `ontopunk.discard/1` are locked in contract tests; two core modules join the tree (`candidates.py`, `gitscan.py`); `docs/contracts.md` gains the payloads, the `.onto/` formats and the exit-code table.

## What the independent review caught

The reviewer subagent returned FAIL with one blocker: `certify_page` refused to re-certify a page after its anchor list changed (anchor added, removed or renamed). The stamp lint ran on the old header before the regenerated stamps were written, so the very path `stale -> edit + onto certify <page> -> fresh` failed with exit 1. Fixed by sharing one structural validation between `certify_page` and `demote_page` and filtering the findings the operation regenerates, with a full lint on the new bytes; regression tests cover anchor add, remove and rename.

Improvements from the same review, all fixed: a promoted page is rolled back if writing `decisions.json` fails; control characters are rejected in note text (they could reach a tracked page); `demote` now requires a structurally valid page instead of repairing it; HEAD is read only when the git top-level is the project root; decision checks run before candidate lookup. 11 tests added (230 -> 241).

## Verification

- `python -m unittest discover -s tests -p "test_*.py"`: 241 tests OK on Python 3.14.8 (34.2 s) and on 3.10.11 (27.7 s).
- `python -m compileall -q ontopunk tests`: OK; `python tests/check_repo.py`: ok; `qp verify`: 0.
- Three commits, all through the pre-commit chain: `f8421f6` M2 code, `96f34cf` M2 tests, `7807074` contracts doc.

![git log, test run, hygiene check and protocol verify after M2](screenshots/08-m2-commits.png)

Capture rendered from real command output; machine path replaced with `<repo>`.

## Limits

- CI workflow still never executed (no remote); Python 3.8 only statically guarded locally.
- Hours remain estimates; no measured number quoted yet.
