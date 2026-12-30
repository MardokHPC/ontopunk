# gnosis — decisions (Atto 0 and 2026-12-30 owner answers)

**Date:** 2026-12-30 · **Status:** draft v0.2. Working names are now fixed by the owner:
specification **`gnosis`**; vocabulary package **`ontopunk-core`** (version 1). Internal
domains `kp:`, id prefix `kp:`, `format: 1` and `validation_version: 1` stay unchanged.

## D1 — Signatures: Ed25519 in pure Python stdlib

**Choice.** Ed25519 (RFC 8032) sign/verify inside the Python 3.8+ standard-library core, pure
Python with no third-party package. Signatures are detached envelopes over canonical,
domain-separated payloads (`kp:sig`, payload domain, `cj(payload)`). Private keys live only in
user files outside the repository; no private key, seed or key file is ever tracked, bundled or
logged. No symmetric cryptography is part of gnosis.

**Why.** Small specified surface, deterministic signing, RFC 8032 test vectors and a stdlib-only
`gnosis-verifier-v0` across Python 3.8+ on Linux, Windows and macOS. Symmetric keys do not fit
an offline, portable, pseudonymous proof system.

## D2 — Events and sealed objects: content-addressed plus tracked signed log

**Choice.** Tracked locations under `memory/.gnosis/` (renamed from the previous `.canon`
working name at the same time as `gnosis`; no product code reads it yet):

- `memory/.gnosis/events.jsonl` — append-only event log; one canonical signed envelope per LF
  line, with `seal`, `doubt` and `resolution` events.
- `memory/.gnosis/objects/sha256/<first two hex>/<64 hex>.json` — content-addressed sealed
  objects (roots, proofs, vocabulary packages), payload-addressed; payload bytes immutable and
  signatures additive/audited by git.

Statements stay in `memory/<domain>/<slug>.md`; evidence manifests and blobs stay in the sibling
`memory/<domain>/<slug>.evidence/` directory. `.onto/` is local, ignored staging (proposals,
caches, rebuildable indexes) and is never authoritative. Git transports and audits tracked
files; no database server and no external ledger.

**Why.** It follows the handoff: content-addressed objects plus an explicit tracked event log of
signed records. Content addressing makes duplicate writes no-ops and references become digests;
the signed log makes seals, doubts and resolutions auditable in git history.

**Merge policy (owner answer 6a).** Events are set-evaluated; git merge is transport; the bundle
producer deduplicates by event digest and sorts events by digest. Two valid resolutions with
conflicting outcomes leave the doubt open (contested); no external sync tool and no timestamp
ordering.

## D3 — Key identity: pseudonymous, fingerprint is the key, one key per role

**Choice.** A key identity is the fingerprint
`"sha256:" + H("kp:key", raw 32-byte Ed25519 public key)`. No account registry, real name, email
or identity provider. A signed record is attributed to a key fingerprint and accepted only under
the verifier policy role of that key. Owner answer: **one key carries exactly one role**
(`recorder`, `sealer`, `witness`, `vocab`, `human`); separate roles use separate keys. A signed
attestation proves possession of the key and authorship of the signed claim, not legal identity.
Keys live in the user configuration directory outside the repository, with restrictive
permissions, manual backup, and rotation = new key/new fingerprint (old records stay attributed
to the old key; the policy is edited by the owner).

## D4 — Formats: canonical JSON, domain-separated digests, schemas

**Choice.**

- Canonical JSON: restricted JSON (no floats, 64-bit-safe integers), object keys sorted by
  Unicode code point, compact `,`/`:` separators, ASCII output with lowercase `\uXXXX`, final LF;
  reference serializer is Python `json.dumps(value, sort_keys=True, separators=(",", ":"),
  ensure_ascii=True) + "\n"`.
- Digests: `H(domain, bytes) = sha256(ASCII(domain) || 0x00 || bytes)`; `J(domain, value) =
  H(domain, cj(value))`; full handles `sha256:<64 lowercase hex>`. Domains are fixed in
  `gnosis.md` section 2.2; raw artifact bytes use plain SHA-256.
- Statement record: `{id, kind, title, body, links, evidence}` plus `subject_digest =
  sha256:<J("kp:statement", record)>`; evidence manifest digest covers items and annotations
  (`kp:manifest`).
- Proof object: canonical payload with `type: "proof"`, `format: 1`, subject and subject digest,
  `rule: "root" | "derived"`, root reference or derivation relation/premises, unsigned; handle
  `proof:sha256:<hex>`. Multiple proofs per subject are allowed; `affected` proof handles pick
  the lexicographically smallest clean proof id.
- Root objects: signed payloads for `artifact`, `computation`, `attestation`, `axiom` with
  domains `kp:root:<kind>`.
- Vocabulary package: signed payload with `name: "ontopunk-core"`, `version: 1`, `spec:
  "gnosis"`, `validation_version: 1`, `kinds`, `relations`, `axioms`, `migrations`, domain
  `kp:vocab`.
- Bundle/1: canonical object with `format`, `spec`, `vocab`, `statements`, `manifests`,
  `objects`, `events`, `blobs`; self-contained for offline verification, policy external. No
  hard bundle cap in v0.1/v0.2 (owner answer 8a) beyond the evidence caps (1 MiB/file, 8 MiB/page,
  20 items).

**Why.** Canonicalization failures and hash-domain collisions are expensive late bugs in a
portable proof system. Compact ASCII canonical JSON and explicit domain separation make hashes
reproducible across languages and by hand. Full 64-hex handles avoid ambiguity; 12-hex shorts
are display/legacy only.

## D5 — Conformance v0: one verifier class, no ontopunk implementation required

**Choice.** `gnosis-verifier-v0` is the v0 conformance class: a small stdlib-only verifier that
implements canonical JSON and domains, RFC 8032 Ed25519 verification, manifest/vocabulary/root/
proof/bundle validation, doubt state computation with the semaforo (`affected`, split impact),
and accepts all four Atto I test vectors plus rejects tampered ones. It needs no ontopunk CLI,
memory pages, graph, UI, database or network. Reference verifier: `spec/vectors/verify.py`;
product read-only core: `ontopunk/core/gnosis.py`, `ontopunk/core/ed25519.py`,
`ontopunk/core/gnosis_verify.py`.

## Owner answers (2026-12-30)

1. **Names:** spec `gnosis` (no version suffix in the name), package `ontopunk-core` with
   `version: 1`; `kp:` domains/ids unchanged.
2. **Resolution authority:** (a) for now any policy `human` key can close a doubt with
   `decision` or `evidence`; `withdrawal` only by the doubt author. `basis: "evidence"` requires
   the `evidence` handle and an existing admitted object.
3. **Root sealing authority:** separate roles; one key per role (`sealer`, `recorder`,
   `witness`, `vocab`, `human`).
4. **`quotes` proof edge:** (a) `quotes` stays a proof edge like `derived_from`; Atto I must
   define the exact quote binding (excerpt/selector) before product use.
5. **Propagation / semaforo:** green `justified`; yellow `justified` + `affected` when in the
   cascade of an open doubt/contradiction/refutation through `derived_from`/`quotes` but with an
   independent clean proof that avoids every attacked node; red `contested` when no clean proof
   in the cascade, or direct doubt/contradiction target. A direct doubt stays red even with an
   independent proof. Contradictions activate only between two `Clean0` endpoints (not relying on
   already attacked/refuted nodes); `supersedes` wins over `contradicts` on the same pair; yellow
   nodes do not activate `supersedes`.
6. **Event merge:** (a) git + canonical dedupe + open conflict on contradictory resolutions.
7. **Keys:** (a) user config dir outside repo, manual backup, rotation = new fingerprint.
8. **Bundle cap:** (a) no hard bundle cap in v0.1/v0.2.
9. **Wording:** `refuted` target only; dependents follow the semaforo (red contested if no clean
   proof, yellow affected if clean proof); public wording `justified`, `certified` only for
   legacy anchor pages; `answer/1` returns `proof: null` for red/refuted/proposed.
   Yellow nodes are warnings outside the fact budget in `brief`.

## D6 — v0.3 argumentation core (2026-12-30 owner approval)

**Choice.** Move from ad-hoc propagation to published semantics and structured provenance:

- **Grounded semantics (Dung 1995)** is the official conflict semantics. Valid proof objects are
  arguments; open doubts, refutations and contradictions add attacks; the unique grounded
  labelling (`in`/`out`/`undecided`) computes accepted proofs, `contested` and non-explosive
  cycles. `affected` (yellow) is a dependency-cascade overlay over accepted proofs, separate
  from logical acceptance.
- **JTMS/ATMS:** the justification graph and dependency-directed retraction are inspired by
  Doyle 1979 (JTMS); de Kleer 1986 (ATMS) multi-context assumption labels are not used because a
  single global tracked context suffices.
- **Structured arguments:** the next layer is an ASPIC+-inspired subset (Modgil & Prakken 2014;
  Prakken 2010): strict/defeasible rules declared in the signed vocabulary package, typed attacks
  (undermine/rebut/undercut), grounded evaluation. ABA (Bondarenko et al. 1997; Toni 2014) is
  kept as theoretical reference/reduction, not as primary data model.
- **Evidence citations (option B):** citations are selectors (`TextQuoteSelector`/`FragmentSelector`)
  anchored to sealed evidence blobs in manifests; exact text matching against decoded UTF-8
  evidence is enforced (1..4096 exact, prefix/suffix <=512, no normalization). `quotes` is no
  longer a proof edge; page-body grep is rejected.
- **No Datalog engine:** Soufflé (C++ compiled analysis engine) and Datomic (immutable database
  with Datalog queries) are rejected for the offline stdlib kernel; deterministic Python graph
  evaluation over proof arguments is sufficient. Datalog may return later only as an optional
  query adapter.

**Why.** The owner rejected the "hash + grep" direction: a citation must bind primary evidence
and conflict must have a published semantics, not an improvised closure. Dung grounded is
unique, deterministic and polynomial; ASPIC+ provides the rule/attack vocabulary; JTMS provides
the dependency-retraction model; Datalog engines add infrastructure without a current reasoning
need.

## Open implementation notes (not owner questions)

- **`quotes` binding/clarification:** v0.3 resolves the open point by removing `quotes` as a
  proof edge; citations are evidence-manifest selectors validated against the sealed blob
  (`TextQuoteSelector` exact/prefix/suffix, no normalization). The ASPIC+-like explicit
  `argument`/rule layer and citation rule are the next v0.3 slice.
- **Key file format (slice 3a, implemented):** user config dir `gnosis-keys/<fingerprint hex>.json`,
  canonical JSON with `format`, `alg`, `role`, `label`, `seed`, `public_key`, `fingerprint`; one
  key one role; atomic write, POSIX 0600/0700 (Windows best effort); `ONTOPUNK_CONFIG_DIR`
  overrides the app config dir; tests use deterministic seeds; rotation = new fingerprint,
  revocation = policy edit (old records keep attribution).
- **Write primitives (slice 3a, implemented):** `gnosis_write.py` signs envelopes, writes
  content-addressed objects with additive signatures under
  `memory/.gnosis/objects/sha256/<aa>/<hex>.json`, appends deduplicated events to
  `memory/.gnosis/events.jsonl`; page writer and CLI are described below.
- **Structured rules (slice 3b, implemented):** vocabulary `rules` (`derived-from`, `citation`,
  `defeasible-from`); proof `rule: "rule"` with `rule_id`, role-checked premises, `requires_link`,
  or citation `{root, annotation}`; doubts can carry `proof` for a defeasible undercut; vectors
  e/f cover citation and undercut, standalone and product verifiers updated.
- **Page/manifest writer (v0.3c, implemented):** `gnosis_write.write_knowledge_page` validates the statement record, writes evidence files atomically then canonical `manifest.json`, renders the knowledge page (`title`,`kind`,`id`,`vocab: 1` header, body, reserved `## Links`), accepts `TextQuoteSelector` annotations validated against evidence blobs, refuses existing targets unless `replace=True`, and leaves anchor pages untouched.
- **CLI integration (v0.3d, implemented):** `onto knowledge state|inbox|doubt|resolve`; envelopes `ontopunk.knowledge_state/1`, `ontopunk.knowledge_inbox/1`, `ontopunk.knowledge_event/1`; local policy built from `gnosis-keys` plus workspace vocabulary packages signed by a local `vocab` key; new events are validated against a trial bundle before append; existing `onto` commands, `ontopunk.inbox/1` N and six chat commands unchanged.
- **UI knowledge view and map (v0.3f/h, implemented):** `Knowledge` route/tab (`#/knowledge`) with `KnowledgeInboxView`, `KnowledgeView`, `KnowledgeActionsView`, `KnowledgeScreen`: knowledge inbox attention sections, computed states, affected yellow flag, proof handles, split impact, gnosis-key selector from `onto knowledge keys` (human keys, last actor stored in webview localStorage, manual fallback) and signed Doubt/Resolve forms; dedicated `Knowledge map` route/tab (`#/knowledge-map`) with a read-only React Flow graph (`knowledgeGraph.ts`: derived_from dependency layout, state cards, relation-toned edges, animated red/yellow cascade from `impact`, inspector, active-cascade panel, quick Sign a doubt on the selected node via the shared key selector); bridge methods `knowledge_state`/`knowledge_inbox`/`knowledge_graph`/`knowledge_keys` (read; keys repo-less) and `knowledge_doubt`/`knowledge_resolve` (write), allowlist 26 methods; envelope guards/types and Vitest/Rust tests. No key generation/editing in UI.
- **Knowledge graph and keys CLI (v0.3h, implemented):** `onto knowledge graph --json` (`ontopunk.knowledge_graph/1`: nodes with id/kind/title/domain/local/state/affected/proof/evidence, edges with id/source/target/relation/note, impact) and `onto knowledge keys --json` (`ontopunk.knowledge_keys/1`: role/label/fingerprint/public_key from user config, no seeds); service `knowledge_graph(root, env=None)` and `knowledge_keys(env=None)`.
- **Malformed proofs (strict):** every proof object present in `objects` must validate; an invalid proof rejects the bundle (`invalid proof <id>: ...`) and is never silently ignored. Statements without proof objects remain `proposed`.
- **Coexistence (v0.3, implemented):** knowledge pages (`kind` header) are excluded from anchor-page scans (`onto check`, anchor inbox N, review/domains, anchor-page target lookup); anchor pages without `kind` keep the existing logic and lint. Knowledge states come only from `onto knowledge state` and the Knowledge view.
- **Repeated doubts after resolution (v2.2.1, implemented):** an identical open doubt is still a no-op, but when the base doubt event is already closed by a resolution, `gnosis_service.doubt` (and `onto knowledge doubt`) signs the next round with an optional `nonce` (integer >= 2) so a second Doubt on the same target reopens it and the map/table update; the verifier allows `nonce` only as an integer >= 2.
- **`supersedes`/`contradicts` edge:** `supersedes` wins over `contradicts` on the same pair;
  edge cases with chains of green superseders should get a dedicated test when the write engine
  lands.
- **No bundle cap:** accepted for now; a policy/CLI limit may be added later if needed.
