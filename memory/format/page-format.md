---
title: Memory page format and freshness
owner: format-team
status: certified
anchors: ontopunk/core/format.py, ontopunk/core/anchors.py#hash_bytes, ontopunk/core/checks.py#lint_memory
sources: docs/contracts.md
certified_anchors: ontopunk/core/format.py=f1146ca64ff8, ontopunk/core/anchors.py#hash_bytes=c98aab55d7e5, ontopunk/core/checks.py#lint_memory=5aefcb028d11
certified_body: e7966b411a17
certified_commit: c33a3b2
---
## Facts
- Pages live at `memory/<domain>/<slug>.md`; domain and slug names match `^[a-z0-9][a-z0-9-]*$` and the header is delimited by `---` with required `title`, `owner`, `status` and `anchors` keys.
- Certified bodies carry the four sections `## Facts`, `## Decisions`, `## Invariants and traps` and `## Open questions` once each, in that order.
- Anchor and body hashes are the first 12 lowercase hex characters of sha256 over LF-normalized bytes; freshness compares them with `certified_anchors` and `certified_body`.
## Decisions
- CRLF is normalized to LF before hashing and rendering; draft pages carry no stamps and may have no anchors.
- Lint is structural only; missing anchor paths or symbols are the `stale` freshness state, not lint findings.
## Invariants and traps
- Lint findings are sorted by `(path, line, message)` and rendered as `path:line: message`.
- `certify_page` regenerates every stamp from working-tree bytes and rewrites the canonical header order.
## Open questions
- Whether a future format version adds more required sections.
