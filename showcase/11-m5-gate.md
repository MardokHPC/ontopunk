# 11 — M5: the commit gate (`onto check --staged`)

Date: 2026-12-21. State: M5 closed.

M5 closes the loop: a commit that touches an anchor of a certified page blocks until the page is re-certified in the same commit.

- `onto check [--staged] [--json]` (exit 0/1/2): without the flag the full working-tree check (structural lint; a certified page in `needs-review` or `stale` exits 1). With `--staged` the gate runs on the git index: memory pages, `_domain.md` and anchor files are read from the index (`git ls-files -z -- memory/`, `git show :<path>`), changed paths from `git -c core.quotepath=false diff --cached --name-status -z -M` (add/modify/delete/rename/copy; both paths of a rename count; spaces and non-ASCII preserved).
- Gate rules (contract §5.6, state-aware per v4.8): for every certified page in the index whose anchor paths intersect the changed set, a page that is `fresh` in the index passes (the staged anchor bytes already match the certified hashes); otherwise the violation carries `rule` = index state (`needs-review` or `stale`) and the §5.2 freshness reasons. A staged certified page whose anchors did not change must be fresh in the index (a body edit without `onto certify` is `needs-review` `body-changed`). Draft pages, `_domain.md`, candidates and files outside `memory/` never gate; a deleted certified page does not gate. A certified page already stale or needs-review in the index, anchors untouched and page not staged, is a warning with exit 0 while full `onto check` exits 1.
- `ontopunk.check/1` locked: `snapshot: "index"`, `committed: true`, `violations`/`warnings`/`lint`, `ok` false iff lint or violations. New `docs/gate.md` with the 4-line POSIX sh pre-commit delegate and the Q-PROTOKOL chain order (the wrapper runs the delegate first, then `qp check --staged`; ontopunk never writes `.git/hooks` or `.git/qprotocol`; `--no-verify` bypasses everything).

## What the independent review caught

Verdict: PASS WITH FIXES, no blocker; a focused re-review after the fixes and the v4.8 alignment closed with PASS.

- The contract owner clarified §5.6 (v4.8): rule 1 became state-aware. A certified page whose anchor intersects the changed set but is fresh in the index passes; violations use `rule` = index state and the freshness reasons; the fixed `anchor <path> changed; update the page and run onto certify` message and the `still needs re-certification` rule string were removed. Also confirmed: `--staged` requires `memory/` in the working tree; rule 2 reports `stale` when the page is stale.
- Test gaps on documented branches: draft warning in `--staged`, rule 2 with stale, violation ordering by page id, one reason per anchor path in header order.
- A `git` timeout leaked the command argv (with the absolute repo path) into the error message; now `git failed (<step>): timed out after 30 seconds`. Tests for git absent from PATH (exit 2) and CRLF blobs in the index (LF-normalized hashes) were added.
- Nits: unused import, circular doc reference (`docs/gate.md` = wiring summary, `docs/contracts.md` = full rules), module docstrings. 427 -> 437 tests.

## Verification

- `python -m unittest discover -s tests -p "test_*.py"`: 437 tests OK on Python 3.14.8 (120.7 s) and 3.10.11 (105.9 s).
- `python -m compileall -q ontopunk tests`: OK; `python tests/check_repo.py`: ok; `qp verify`: 0.
- Three commits, all through the pre-commit chain: `3cab839` M5 code, `2e06c3e` M5 tests, `7496ea3` contracts doc + `docs/gate.md`.

![git log, test runs, hygiene check and protocol verify after M5](screenshots/11-m5-commits.png)

Capture rendered from real command output; machine path replaced with `<repo>`.

## Limits

- CI workflow still never executed (no remote); Python 3.8 only statically guarded locally.
- The pre-commit delegate is not installed in this repo's hooks (installing it is a local human step); `onto ui` still exits 2 "available from M9".
- Hours remain estimates; no measured number quoted yet.
