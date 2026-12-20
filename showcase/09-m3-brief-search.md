# 09 — M3: brief, search, feedback and the read models

Date: 2026-12-20. State: M3 closed.

M3 adds the read side the agent and the M9 app will use.

- `onto brief [--task T] [--domain D] [--max-chars N] [--json] [--no-usage]`: a cited, character-budgeted context package (default 6000 chars). Certified memory, draft memory, learned candidates (max 5, labeled unverified), omitted list; every line cites `memory/<domain>/<slug>.md:<line>`; needs-review and stale items carry a warning line; an oversized item is truncated at a line boundary and marked `[truncated]`. `brief(...)` is pure: `record_brief(root, ids)` is the only writer of the `included` counter, and `--no-usage` skips it.
- `onto search <query>` with `--domain`, `--status`, `--kind`, `--limit`; `onto feedback <target> helpful|unhelpful` on `.onto/usage.json`; `onto page <domain/slug>` (sections with line numbers, anchors with state, anchor_view diff or last commit); `onto candidates` (pending, promoted, dismissed); `onto graph [--domain D]` (`ontopunk.graph/1`: domain -> page -> anchor nodes, shared anchors merged).
- Seven new envelopes locked in contract tests: `brief`, `search`, `page`, `candidates`, `graph`, `feedback`, `usage`.

## What the independent review caught

Verdict: PASS WITH FIXES, no blocker. Two should-fix:

- `anchor_view` did not normalize CRLF and a `.strip()` ate trailing spaces in diff lines; fixed with CRLF-to-LF normalization and `rstrip("\n")`, tests with a CRLF file and a line with trailing spaces.
- The +10 note bonus was implemented as "the query contains the note's page phrase" instead of the contract's literal "a note names the matched page or domain". The contract owner clarified §5.4 (v4.4): a note (never a snippet) gets +10 once when its `page` field equals a page in the results for the same query and filters with relevance > 0, or its `domain` field equals the domain of such a matched page; no bonus for dangling references; without a task candidates are eligible at relevance 0; `onto brief` exits 1 on structural lint errors. Implemented and locked in tests; a note attached to a matched page can now rank above that page in `search`, while `brief` always renders pages before candidates.

Nits fixed in the same round: `search --status pending` no longer matches malformed pages, `source-missing <unknown>` without a trailing space, docs wording, a dead parameter, test isolation from `examples/mini/.onto`, and tests for Unicode tokens, first-fit budget, staged-only anchor diff, spaces/non-ASCII anchor paths and `missing: true` graph nodes. 338 -> 353 tests.

## Verification

- `python -m unittest discover -s tests -p "test_*.py"`: 353 tests OK on Python 3.14.8 (68.1 s) and on 3.10.11 (57.5 s).
- `python -m compileall -q ontopunk tests`: OK; `python tests/check_repo.py`: ok; `qp verify`: 0.
- Three commits, all through the pre-commit chain: `62013a1` M3 code, `1d8baa8` M3 tests, `95b8f8c` contracts doc.

![git log, test run, hygiene check and protocol verify after M3](screenshots/09-m3-commits.png)

Capture rendered from real command output; machine path replaced with `<repo>`.

## Limits

- CI workflow still never executed (no remote); Python 3.8 only statically guarded locally.
- Hours remain estimates; no measured number quoted yet.
