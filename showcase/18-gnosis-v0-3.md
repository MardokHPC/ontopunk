# v2.2.0 — gnosis knowledge layer and Knowledge map

Version 2.2.0 (2026-12-30) adds an optional deterministic knowledge layer,
**gnosis v0.3**, over the same tracked `memory/` pages and the desktop views
that make it usable without a terminal.

## What landed

- **Specification and vectors.** `spec/gnosis.md` (v0.3), `spec/decisions.md`,
  `spec/README.md` and six self-contained Bundle/1 vectors `a`-`f` with a
  minimal stdlib verifier: canonical JSON, domain-separated digests, Ed25519
  signatures, six kinds, ten relations, evidence manifests with W3C-style
  `TextQuoteSelector`/`FragmentSelector` annotations, Dung grounded semantics,
  JTMS-inspired justification graph, ASPIC+-inspired `derived-from`/`citation`/
  `defeasible-from` rules, undercut doubts and the red/yellow semaforo.
- **Core modules.** `gnosis.py`, `gnosis_verify.py`, `gnosis_grounded.py`,
  `gnosis_workspace.py`, `gnosis_keys.py`, `gnosis_write.py` and
  `gnosis_service.py`; local public/private key files live under
  `gnosis-keys/` in the app config directory and are never tracked. Knowledge
  pages (`kind` header) are excluded from anchor-page scans so `onto check`
  and the anchor inbox N stay unchanged.
- **CLI.** `onto knowledge state|inbox|graph|keys|doubt|resolve` with
  `ontopunk.knowledge_state/1`, `ontopunk.knowledge_inbox/1`,
  `ontopunk.knowledge_graph/1`, `ontopunk.knowledge_keys/1`,
  `ontopunk.knowledge_event/1`; Doubt/Resolve sign human events and are
  validated against a trial bundle before append; `keys` lists public metadata
  only; the gnosis inbox is separate from the anchor inbox.
- **Desktop Knowledge view (`#/knowledge`).** Separate gnosis inbox, state
  tiles, statement table with `affected` and proof handles, split impact,
  automatic signing-key selection (single human key shows only
  `Signing as <label>`, fingerprints are never rendered), signed Doubt and
  Resolve forms, Resolve prefilled from the last signed Doubt.
- **Desktop Knowledge map (`#/knowledge-map`).** Full-width React Flow graph:
  deterministic `derived_from` layered layout, state cards with shapes and
  flags, proof handles, relation-toned edges, animated red/yellow cascade
  links, active-cascade panel, inspector, collapsible left legend rail,
  **Sign a doubt**/**Resolve a doubt** quick actions on the right, minimap,
  zoom/pan and fit view. A doubt propagates to statements derived from the
  doubted node, not to its premises.
- **Rust bridge.** Six gnosis methods (`knowledge_state`, `knowledge_inbox`,
  `knowledge_graph`, `knowledge_keys`, `knowledge_doubt`,
  `knowledge_resolve`), allowlist 20 -> 26; `knowledge_keys` is repo-less.

## Release

Released on 2026-12-30: tag `v2.2.0` at `35f6043` and the GitHub release
"ontopunk v2.2.0" carrying the unsigned Windows NSIS installer asset
`ontopunk_2.2.0_x64-setup.exe` (1,339,865 bytes, sha256
`d1574c02480db7dabbd62322d40d8401213b6c979f0fe42717eea3588eaa2227`), built by
the CI `ui-bundle` job on the tagged commit. The tagged CI run 52855998230
had check, ubuntu, windows, ui and ui-bundle green, but the macOS test leg was
cancelled.

## Follow-up (2026-12-31, v2.2.1)

Version 2.2.1 was released on 2026-12-31: tag `v2.2.1` at `cf77ebc` with
green CI on the tagged commit (run 52860277628) and on main (run 52860272067),
and the GitHub release "ontopunk v2.2.1" carrying the unsigned Windows NSIS
installer asset `ontopunk_2.2.1_x64-setup.exe` (1,340,234 bytes, sha256
`b61b9df7fdcca02fbcdf6a19d8a1d07b0074d82968e57d7d8adb80b52bf51fba`), built by
the CI `ui-bundle` job on the tagged commit.

It fixes the repeated-doubt dead end: after a Doubt on a statement
was resolved, signing the same Doubt again produced the same deterministic
event id, so the closed event was deduplicated and the state stayed justified.
`gnosis_service.doubt` now detects a closed base event and signs the next round
with an optional `nonce` (integer >= 2); identical open doubts remain a no-op
and the verifier accepts `nonce` only as an integer >= 2. On the second Doubt
the Knowledge tab and the Knowledge map show `contested`/cascade again.

## Follow-up (2026-12-31, v2.2.2)

Version 2.2.2 was released on 2026-12-31: tag `v2.2.2` at `65abfda` with green
CI on the tagged commit (run 52989044629) and on main (run 52989040599), and
the GitHub release "ontopunk v2.2.2" carrying the unsigned Windows NSIS
installer asset `ontopunk_2.2.2_x64-setup.exe` (1,341,011 bytes, sha256
`61abd136318653bf6ac095f33237a788b55f5bbefe867d88ba3cf5f5f4fd7a25`), built by
the CI `ui-bundle` job on the tagged commit.

It reorders the desktop tabs: **Knowledge map** (`#/knowledge-map`)
is the first tab on the left and **Knowledge** (`#/knowledge`) the second,
followed by Inbox, Pages & domains, Review queue, Brief, Search and Memory
map; the default route stays the inbox and hrefs and views are unchanged.

## Verification

- 569 Python `unittest` tests OK (1 skipped: symlink creation without
  privilege on Windows; 56 added over 2.1.1).
- 204 Vitest tests in 16 files OK; `npm run typecheck` and Vite build OK
  (CSS 69.66 kB, JS 643.68 kB / 195.77 kB gzip).
- 30 Rust tests OK (9 unit + 21 integration), `cargo check` OK.
- `python tests/check_repo.py` ok; six vectors 6/6; `qp prove` 3/3 green.
- No visual sign-off for the gnosis views yet; the 2.2.2 dark-theme
  screenshots are `showcase/screenshots/18-desktop-knowledge-map.png`,
  `18-desktop-knowledge.png` and `18-desktop-inbox-dark.png` (captured
  2026-12-31), and the views are covered by SSR markup/guard tests, pure graph
  tests, route/schema tests and Rust bridge tests.
