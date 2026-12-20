# 07 — M1: first code, first commits through the hook

Date: 2026-12-20. State: M1 closed.

The first lines of code exist. M1 built the core of ontopunk: `ontopunk/core/` (service layer: model, format, anchors, store, freshness, checks, jsonfmt, service), a thin `ontopunk/cli/` (argparse tree, text renderers), the strict page format, anchors (`path` and `path#symbol`) with LF-normalized sha256 and a Python AST symbol check, the four states fresh / needs-review / stale / draft, structural lint, and the commands `onto init`, `onto domain`, `onto review`, `onto check` plus the reserved `onto ui` (exit 2, "available from M9"). JSON envelopes live in `core/jsonfmt.py` with an `ontopunk.<name>/1` schema and are locked by contract tests.

## What the independent review caught

A reviewer subagent reviewed the code against the contract before any commit. Verdict: FAIL, one real blocker:

- `WorktreeSnapshot.read` misbehaved on Windows: an anchor pointing to a directory raised an OS error mapped to exit 2 (on POSIX the same anchor gives stale), a wildcard path could do the same, and Windows device names such as `con` or `nul.py` could hang the CLI or read as an empty file. Fixed with `os.stat` first (missing, not-a-directory or invalid argument -> missing; only regular files are read), with regression tests including a subprocess timeout for the device names.
- Should-fix fixed in the same round: the hygiene check treated a git failure as "no tracked files" (now exit 1); a certified page with zero anchors passed clean (now lint error `certified page requires at least one anchor`); two architecture tests would have tripped on later milestones (one pinned the exact module set, the other flagged a plain string `.replace()` in the CLI as a file write); a BOM in `.gitignore` caused a duplicate line; lint rules and ignored paths are now listed in `docs/contracts.md`.

## Verification

- `python -m unittest discover -s tests -p "test_*.py"`: 176 tests OK on Python 3.14.8 (16.6 s) and on 3.10.11 (12.5 s).
- `python -m compileall -q ontopunk tests`: OK; `python tests/check_repo.py`: ok (now scanning tracked files).
- `examples/mini`: `onto check` exits 0; `onto ui` exits 2 "available from M9".
- Four commits, each through the pre-commit chain (delegate, then the protocol check): `e7e84af` showcase 01-06, `dda88f9` M1 core, `81106c7` tests and mini example, `d4e1c1c` contracts doc and CI workflow. `git ls-files` lists no local-layer path.

![git log, test run, hygiene check and protocol verify after M1](screenshots/07-m1-first-commits.png)

Capture rendered from real command output; machine path replaced with `<repo>`.

## Limits

- The CI workflow exists (check job, test matrix on three OSes with Python 3.12 plus ubuntu-22.04 on 3.8, commented integration job) but has not run on GitHub: there is no remote. The equivalent commands pass locally.
- Python 3.8 is not installed locally: the 3.8 leg is guarded only by the static grammar check in `tests/check_repo.py`.
- Hours are still estimates; no measured number is quoted anywhere yet.
