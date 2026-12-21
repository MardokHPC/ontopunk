# Changelog

All notable changes to ontopunk are documented in this file.

The format is based on Keep a Changelog, and this project adheres to Semantic
Versioning. The package version is `0.1.0` (unreleased). The owner decisions
of 2026-12-21 (v4.12) amended the M7 kill criterion and swapped the milestone
order: M8 is the desktop app plus the `v1.0.0` release, and `v1.1.0` is no
longer planned. Release headings are added only when a milestone ships; no
release is claimed before its tag.

## [Unreleased]

### Added

- Project memory (M1): tracked `memory/<domain>/<slug>.md` pages and optional
  `memory/<domain>/_domain.md` domain files with a strict `---` header
  (`title`, `owner`, `status`, `anchors`, optional `sources`,
  `certified_anchors`, `certified_body`, `certified_commit`), four canonical
  body sections (`Facts`, `Decisions`, `Invariants and traps`, `Open
  questions`) and structural lint with `path:line` findings.
- Anchors and freshness (M1): `path` and `path#symbol` code anchors,
  LF-normalized sha256 content hashes, Python AST symbol resolution with
  identifier fallback, and the four states `fresh`, `needs-review`, `stale` and
  `draft` with reasons (`anchor-changed`, `body-changed`, `anchor-missing`,
  `symbol-missing`).
- Service layer and CLI (M1): `ontopunk/core/` as the only write path and JSON
  shape owner, a thin `ontopunk/cli/`, the `onto` command (also
  `python -m ontopunk`) with exit codes 0/1/2, text output and versioned
  `ontopunk.<name>/1` envelopes from `ontopunk/core/jsonfmt.py`; reserved
  `onto ui` (exit 2, "available from M9").
- Read commands (M1, M3): `onto review`, `onto domain [list | show]`,
  `onto check`, `onto page`, `onto candidates`, `onto graph` (domains -> pages
  -> anchors with shared anchor nodes merged).
- Candidates and the human-gated write loop (M2): `onto note`, `onto certify`
  (candidate promotion to a new page, page re-stamp, `--draft` demotion),
  `onto discard`; local `.onto/notes.jsonl` and `.onto/decisions.json` with
  atomic writes, idempotent notes and decision suppression.
- Ranking, search and brief (M3): tokenizer and weights, result key with
  tiers, freshness and usage tie-breakers, `onto search`, `onto brief` with
  Markdown and JSON output, `path:line` citations, `--max-chars` budget with
  line-boundary truncation (`[truncated]`) and `## Omitted (budget)`.
- Feedback and usage (M3): local `.onto/usage.json` counters (`included`,
  `helpful`, `unhelpful`), `onto feedback`, pure `brief(...)` with
  `record_brief` as the only writer of `included`, `--no-usage`.
- Learned layer (M4): `onto learn` rebuilds `.onto/learned/snippets.jsonl`
  atomically from docs, comments/docstrings and commit messages with regex
  extractors, exclusions (Q layer, `.onto/`, `ui/`, `showcase/`, binary,
  oversized, secret-like paths, private-key blocks), caps, suppression and
  byte-identical rebuilds.
- Commit gate (M5): `onto check --staged` reads the git index, lints it and
  blocks commits that touch anchors of certified pages unless the page is fresh
  in the index; state-aware gate rules 1–4; `ontopunk.check/1`; pre-commit
  delegate wiring and Q-PROTOKOL chain order documented in `docs/gate.md`.
- Documentation (M6): `docs/contracts.md`, `docs/format.md`,
  `docs/freshness.md`, `docs/ranking.md`, `docs/learn.md`, `docs/gate.md` and
  the desktop app design in `docs/ui.md`.
- Dogfooding and packaging (M6): ontopunk's own tracked memory under
  `memory/`, the `examples/mini` example project, the `examples/bench-repo`
  benchmark fixture with tasks and answer key, local SVG badges in
  `assets/badges/`, `README.md`, `LICENSE` (MIT), `CHANGELOG.md`,
  `CONTRIBUTING.md`, `pyproject.toml` (`requires-python >= 3.8`,
  `dependencies = []`, script `onto`) and `.github/workflows/ci.yml` (`check`
  and `test` jobs, test matrix on Linux, Windows, macOS with Python 3.12 and
  ubuntu-22.04 with Python 3.8).
- Repository hygiene check `tests/check_repo.py` (Python 3.8 grammar guard,
  tracked-file scan for layer paths, machine paths and personal emails,
  relative Markdown link check).
- Benchmarks (M7): `tests/bench_gate.py` builds temporary repositories from
  `examples/bench-repo`, applies the 23 seeded staged diffs in
  `examples/bench-repo/bench/gate_cases.json` (13 anchor-touch, 6 benign,
  4 re-certify), runs the real CLI `check --staged` and writes
  `docs/bench/gate.json`: 23/23 matched, 0 wrong blocks, 0 wrong allows.
  With `--brief` it writes `docs/bench/brief.json`: 8 tasks at `max_chars`
  6000, rendered 1250..3151 chars, memory 351..1212 chars, 0 truncated,
  0 omitted. `tests/bench_agent_score.py` validates the schema and consistency
  of `docs/bench/agent_ab.json`, reports the A/B outcome (including whether the
  old threshold is met) and exits 0 when the file is valid; since v4.12 there
  is no threshold gate. The CI `test` job runs both scripts.
- Agent A/B (M7): 8 tasks, one fresh session per arm per task (16 sessions,
  same agent `dev subagent` and model `opencode-go/deepseek-v4.1-flash`), arm A
  starting with `onto brief --task "<prompt>"`, arm B with the same task text
  and no brief, with full read access to the repository copy including
  `memory/`. Result: arm A 8/8, arm B 8/8; small N, one agent, one fixture, no
  statistical claims. Recorded in `docs/bench/agent_ab.json`.
- Dogfooding proof (M7): a real commit (`fcc93b6`, deduplicating git
  subprocess error handling in `ontopunk/core/gitscan.py`) was blocked by
  `onto check --staged` (`gate/commit-gate` needs-review, reason
  `anchor-changed ontopunk/core/gitscan.py#staged_changed_paths`), fixed by
  re-certifying `memory/gate/commit-gate.md` and staging it (`check --staged`
  exit 0), then committed; a brief used in the task named `gate/commit-gate`
  and its needs-review warning.

### Changed

- Kill criterion amended (owner decision v4.12, 2026-12-21): the agent A/B
  (leg (b): arm A >= 7/8 and strictly better than arm B) is not a release
  gate. The brief stays a product feature and the measured 8-task A/B result
  (arm A 8/8, arm B 8/8, `docs/bench/agent_ab.json`) stays recorded as
  measured data with its limits (small N, one agent, one fixture, one run per
  arm per task, no statistical claims). Legs (a) and (c) remain quality
  evidence and passed: gate benchmark 23/23 (0 wrong blocks, 0 wrong allows)
  and real commit `fcc93b6` blocked by `onto check --staged` on
  `gate/commit-gate` and fixed by re-certifying. `tests/bench_agent_score.py`
  now validates schema and consistency of `docs/bench/agent_ab.json` and exits
  0 when the file is valid, reporting the A/B outcome without failing a build
  on the threshold.
- Milestone swap (owner decision v4.12, 2026-12-21): the human-interface
  milestone (Tauri + React + React Flow desktop app, formerly M9) replaces M8
  and releases as `v1.0.0`; the former standalone release milestone is absorbed
  into it. `v1.1.0` is no longer planned unless a new decision.

### Planned

- M8: human interface — the Tauri + React + React Flow desktop app — plus the
  release of `v1.0.0` (absorbing the former release milestone); not started
  yet. `v1.1.0` is not planned.
