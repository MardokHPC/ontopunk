# Changelog

All notable changes to ontopunk are documented in this file.

The format is based on Keep a Changelog, and this project adheres to Semantic
Versioning. The package version is `0.1.0` (unreleased). Release headings for
`1.0.0` (planned at M8, agent-facing product) and `1.1.0` (planned at M9,
desktop app) are added when those milestones ship; no release is claimed
before its tag.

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
  the M9 desktop app design in `docs/ui.md`.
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

### Planned

- M7: benchmarks and dogfooding proof in `docs/bench/`, with the kill
  criterion applied to the committed results.
- M8: release `1.0.0`, agent-facing product.
- M9: Tauri + React + React Flow desktop app, release `1.1.0`.
