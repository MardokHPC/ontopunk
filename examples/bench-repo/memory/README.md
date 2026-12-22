# Project memory

Tracked memory pages live in `memory/<domain>/<slug>.md`; an optional
`memory/<domain>/_domain.md` names the domain `steward` and `scope`.

Each page opens with a strict `---` header of single-line `key: value` entries:
required `title`, `owner`, `status` (`draft` or `certified`) and `anchors`
(comma-separated repo-relative paths, optionally `#Symbol` or `#Class.method`);
optional `sources`, `certified_anchors`, `certified_body`, `certified_commit`.

Certified pages are documented with the four sections `## Facts`,
`## Decisions`, `## Invariants and traps`, `## Open questions` in that order
(recommended, not linted). Only `onto certify` and `onto revise` write the
certified stamps. Local agent state lives in `.onto/` and is never committed.
