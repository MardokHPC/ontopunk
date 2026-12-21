# Contributing to ontopunk

Short guide for changes to the repository. The architecture and the contracts
are the rules; this file says how to keep them green.

## Ground rules

- **Python 3.8+ standard library only.** `ontopunk/core/` and `ontopunk/cli/`
  must not add third-party dependencies; `pyproject.toml` keeps
  `dependencies = []` and there is no Python lockfile. Do not use syntax newer
  than Python 3.8.
- **One write path.** `ontopunk/core/` is the service layer: all logic, the
  only writer, the JSON shapes. It never prints, never parses argv and never
  calls `sys.exit`; errors are raised as `OntoError`. `ontopunk/cli/` only
  parses arguments, calls the service and renders. `core/` never imports
  `cli/` or UI code.
- **Deterministic and offline.** No wall-clock, no unseeded randomness, no
  network in commands, checks or tests; LF text; byte order on ids.
- **English everywhere.** Code, comments, docs, commits and tracked files.
- **Repository-safe text.** No machine paths, no personal names or emails, no
  secrets or tokens in tracked files; use roles or team handles and relative
  paths. The copyright holder is the public handle `MardokHPC`.
- **License.** MIT; contributions are made under the same license.
  Copyright (c) 2026 MardokHPC

## Memory and write-loop rules

- **Only a human certifies.** `onto certify` promotes a candidate or re-stamps
  a page; nothing certifies, promotes, repairs anchors, edits prose or deletes
  a page on its own.
- **Agents propose.** `onto note` appends an unverified candidate and
  `onto learn` extracts snippet candidates; both stay unverified until a human
  certifies or discards them.
- **Two homes.** `memory/` is tracked and owned by humans. `.onto/`
  (`notes.jsonl`, `learned/snippets.jsonl`, `decisions.json`, `usage.json`) is
  local state, gitignored, and never committed or staged.
- **Stamps are written by the tool.** Never hand-edit `certified_anchors`,
  `certified_body` or `certified_commit`; run `onto certify`.
- **Reads do not write.** `check`, `search`, `review`, `domain`, `page`,
  `candidates`, `graph` and `brief(...)` never write; `record_brief` is the
  only writer of the `included` counter.
- **Do not commit the local protocol layer** (`QAGENTS.md`, `QHANDOFF.md`,
  `QDEVhandoff.md`, `QPROJECT.json`, `QVERSION`, `QSTATE.md`).

## Before you commit

```bash
python -m compileall -q ontopunk tests
python tests/check_repo.py
python -m unittest discover -s tests -p "test_*.py"
```

All three must pass offline. Every fixed bug gets a regression test. When a
service function, CLI option or JSON payload changes, update
`docs/contracts.md` and the contract tests in the same change; a breaking
change to an `ontopunk.<name>/1` schema needs a new major version.

## Commits

- Imperative, specific, English, one logical unit per commit; no `wip`.
- Use the repository's local git identity, never a personal email.
- If the commit gate delegate is installed ([docs/gate.md](docs/gate.md)),
  `onto check --staged` runs before each commit and blocks a commit that
  touches anchors of a certified page unless the page is fresh in the index.

## Docs

- Subsystem docs live in `docs/`: [format.md](docs/format.md),
  [freshness.md](docs/freshness.md), [ranking.md](docs/ranking.md),
  [learn.md](docs/learn.md), [gate.md](docs/gate.md),
  [contracts.md](docs/contracts.md), [ui.md](docs/ui.md).
- One fact, one owner: do not copy the same rule or number into README and
  docs; state it in its subsystem doc and link to it.
- README and doc examples must run copy-pasted; relative links are checked by
  `python tests/check_repo.py`.
