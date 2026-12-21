# 10 — M4: learn (extractors and cache rebuild)

Date: 2026-12-21. State: M4 closed.

M4 adds the learned layer: `onto learn` extracts candidate snippets from repo docs, comments and commit messages and rebuilds a deterministic local cache.

- `onto learn [--history N] [--include GLOB]... [--exclude GLOB]... [--json]`: atomically rebuilds `.onto/learned/snippets.jsonl`, sorted by `id`, one JSON object per line; two runs on the same inputs are byte-identical.
- Extractors: `doc` (tracked `*.md`/`*.txt` plus untracked non-ignored `*.md`; colon term, bold term, keyword lines), `comment` (tracked sources; `#`, `//`, `/* */`, and for Python only the first docstring's first non-empty line, emitted only when it matches a pattern), `commit` (non-merge commits from `git log --history N`, default 200).
- Record fields per §5.3: `id` (12 hex of sha256 over kind/path/ref/normalized text), `source_kind`, `source_path`, `source_ref`, `source_sha256`, `source_time` (committer time of the last commit touching the source, 0 if untracked), `text`, `term`.
- Exclusions and limits: `memory/`, `.onto/`, `ui/`, `showcase/`, hidden dirs, the Q layer (`Q*.md`, `Q*.json`, `QVERSION`, `Qbench/`), files over 1 MiB, binary (NUL in first 8 KiB), `.env*`, paths containing secret/credential/token, private-key blocks (PEM and PGP); 50 snippets per commit and 2000 total (lowest ids kept), lines over 600 chars skipped; promoted and dismissed candidates suppressed.
- New envelope locked in contract tests: `ontopunk.learn/1`; new `docs/learn.md` with verbatim patterns; `service.learn(root, history=200, include=(), exclude=())`.

## What the independent review caught

Verdict: PASS WITH FIXES, no blocker.

- Should-fix: `learn` inside a project nested in a parent git repo (e.g. `examples/mini` in this repo) imported the parent's commits — `is_git_repo` used `--is-inside-work-tree` while the rest of the tool checked that the git top-level equals the project root. Now aligned: a nested project is non-git for `learn` (untracked rules, `source_time` 0, no commit scan).
- Performance: one `git log -1 --format=%ct` per scanned file even without snippets; now `source_time` is computed only for files that yield at least one record (output byte-identical). On this repo's 48 scanned files all produced records, so the probe's subprocess count stayed at 52; the zero-record case is covered by a spy test.
- Contract owner clarified §5.3 (v4.6): Python docstring = only the first docstring of the file, first non-empty line, emitted only when it matches a pattern (the first implementation emitted it unconditionally); colon term label narrowed to 1–6 word tokens, at most 60 characters; private-key blocks include PGP (`PRIVATE KEY BLOCK`); the 600-character limit applies to the raw source line, docstrings included.
- Nits fixed: PGP regex, `include`/`exclude` reject non-sequences (e.g. dict), C comments `/* ... */ code` inline and `///`, docstring 600 limit on the raw line, plus 11 coverage tests (1 MiB and 8 KiB boundaries, gitignored untracked, globs on untracked, private key in a commit message, suppressed duplicate ids, spaces/non-ASCII paths). 387 -> 398 -> 400 tests.
- After the commits, `check_repo` flagged `tests/test_learn.py:398: drive-letter path is not allowed`: a test fixture wrote a class header ending in letter C + colon immediately followed by the `\n` escape, which reads as a drive-letter path in the source. The class was renamed (`class Sample:`); a one-line fix commit followed. A first draft of this entry quoted the same fragment and was flagged again; the wording was fixed the same way.

## Verification

- `python -m unittest discover -s tests -p "test_*.py"`: 400 tests OK on Python 3.14.8 (84.0 s) and 3.10.11 (72.3 s).
- `python -m compileall -q ontopunk tests`: OK; `python tests/check_repo.py`: ok; `qp verify`: 0.
- Four commits, all through the pre-commit chain: `165fad1` M4 code, `4ee085d` M4 tests, `8ea374b` contracts doc + `docs/learn.md`, `7ec8d77` test fixture fix.

![git log, test runs, hygiene check and protocol verify after M4](screenshots/10-m4-commits.png)

Capture rendered from real command output; machine path replaced with `<repo>`.

## Limits

- CI workflow still never executed (no remote); Python 3.8 only statically guarded locally.
- Hours remain estimates; no measured number quoted yet.
