# Canon/1 — decisions closed in Atto 0

**Date:** 2026-12-26 · **Status:** draft v0.1, working titles. Choices below close the five
decisions requested by the Atto 0 handoff; anything not covered by the handoff is listed under
open questions for the owner.

## D1 — Signatures: Ed25519 in pure Python stdlib

**Choice.** Ed25519 (RFC 8032) verifying and signing inside the Python 3.8+ standard-library
core, implemented in pure Python with no third-party package. Signatures are detached envelopes
over canonical, domain-separated payloads (`kp:sig`, payload domain, `cj(payload)`). Private keys
live only in user files outside the repository; no private key, seed or key file is ever tracked,
bundled or logged. Authentication and integrity use Ed25519 signatures only; no symmetric
cryptography is part of Canon/1.

**Why.** The handoff default is kept. Ed25519 has a small, well-specified surface, deterministic
signing, compact 64-byte signatures, and RFC 8032 test vectors that make a stdlib-only verifier
testable across Python 3.8+ on Linux, Windows and macOS. Pure-Python verification keeps the
`canon-1-verifier-v0` class free of compiled dependencies and matches the kernel's stdlib-only
rule. Symmetric keys would require shared secrets and key distribution; they do not fit an
offline, portable, pseudonymous proof system.

**Consequence.** Hash-only verification remains usable without signatures, but signed roots,
attestations, vocabulary packages, doubts and resolutions require Ed25519 verification. Key
management is local and user-scoped, never repository-scoped.

## D2 — Events and sealed objects: content-addressed plus tracked signed log

**Choice.** Two tracked locations under `memory/.canon/`:

- `memory/.canon/events.jsonl` — append-only explicit event log; one canonical signed envelope
  per LF line, with `seal`, `doubt` and `resolution` events.
- `memory/.canon/objects/sha256/<first two hex>/<64 hex>.json` — content-addressed sealed
  objects (roots, proofs, vocabulary packages), payload-addressed; payload bytes immutable and
  signatures additive/audited by git.

Statements stay in `memory/<domain>/<slug>.md`; evidence manifests and blobs stay in the sibling
`memory/<domain>/<slug>.evidence/` directory. `.onto/` is local, ignored staging (proposals,
caches, rebuildable derived indexes) and is never authoritative. Git transports and audits the
tracked files; there is no database server, no external ledger and no service process.

**Why.** The handoff replaces the earlier design-v1 choice of a JSONL ledger with only git and
stamps: it asks for content-addressed objects plus an explicit tracked event log of signed
records. Keeping objects content-addressed makes duplicate writes no-ops and makes every
reference a digest; keeping the event log explicit and signed makes seals, doubts and
resolutions auditable in git history. Repository-local files remain portable and offline-first.

**Consequence.** Deleting `.onto/` loses nothing authoritative. Removing a tracked event or
object is visible in git history and violates A5; consumers must not rewrite or compact
`events.jsonl`. Semantics are evaluated as a set of events and objects, not by wall-clock order.

## D3 — Key identity: pseudonymous, fingerprint is the key

**Choice.** A key identity is the fingerprint
`"sha256:" + H("kp:key", raw 32-byte Ed25519 public key)`. There is no account registry, no real
name, no email and no identity provider. A signed record is attributed to a key fingerprint and
is accepted only under the verifier's policy roles (`recorder`, `sealer`, `witness`, `vocab`,
`human`). A signed attestation proves possession of that key and authorship of the signed claim;
it does not imply legal identity, authority of a company or person, or truth of the observation.

**Why.** Directly matches the handoff default and keeps the kernel offline and free of accounts.
Key-derived fingerprints avoid naming collisions and make verification self-contained. The role
policy stays outside the bundle so a bundle cannot promote its own keys.

**Consequence.** Trust is policy-driven: adding a person or CI recorder means adding a public key
fingerprint to a verifier policy, never editing statements. Lost or rotated keys are new
fingerprints; rotation records are attestations/doubts like any other signed event.

## D4 — Formats: canonical JSON, domain-separated digests, schemas

**Choice.**

- Canonical JSON: restricted JSON (no floats, 64-bit-safe integers), object keys sorted by
  Unicode code point, compact `,`/`:` separators, ASCII output with lowercase `\uXXXX`, final LF;
  reference serializer is Python `json.dumps(value, sort_keys=True, separators=(",", ":"),
  ensure_ascii=True) + "\n"`.
- Digests: `H(domain, bytes) = sha256(ASCII(domain) || 0x00 || bytes)`; `J(domain, value) =
  H(domain, cj(value))`; full handles `sha256:<64 lowercase hex>`. Separation domains are fixed
  in `canon-1.md` section 2.2; raw artifact bytes use plain SHA-256.
- Statement record: `{id, kind, title, body, links, evidence}` plus `subject_digest =
  sha256:<J("kp:statement", record)>`; evidence manifest digest covers items and annotations
  (`kp:manifest`).
- Certificate / proof object: canonical payload with `type: "proof"`, `format: 1`, subject and
  subject digest, `rule: "root" | "derived"`, root reference or derivation relation/premises,
  unsigned; handle `proof:sha256:<hex>`.
- Root objects: signed payloads for `artifact`, `computation`, `attestation`, `axiom` with
  domains `kp:root:<kind>`.
- Vocabulary package: signed payload with `name`, `version`, `spec`, `validation_version`,
  `kinds`, `relations`, `axioms`, `migrations`, domain `kp:vocab`; seed package working name
  `ontopunk-core@1`.
- Bundle/1: canonical object with `format`, `spec`, `vocab`, `statements`, `manifests`,
  `objects`, `events`, `blobs`; self-contained for offline verification, policy external.

**Why.** Canonicalization failures and hash-domain collisions are the most expensive late bugs in
a portable proof system. Fixing compact ASCII canonical JSON and explicit domain separation makes
hashes reproducible by hand and across languages, while the reference Python expression makes the
Atto 0 vectors exact. Full 64-hex handles avoid ambiguity; 12-hex shorts are display/legacy only.

**Consequence.** Any non-canonical serialization is a validation error. Adding a new hash context
requires a new domain name and spec revision; changing canonical rules would require Canon/2.

## D5 — Conformance v0: one verifier class, no ontopunk implementation required

**Choice.** `canon-1-verifier-v0` is the v0 conformance class: a small stdlib-only verifier that
implements canonical JSON and domains, RFC 8032 Ed25519 verification, manifest/vocabulary/root/
proof/bundle validation, doubt state computation with impact list, and accepts all three Atto 0
vectors plus rejects tampered ones. It needs no ontopunk CLI, memory pages, graph, UI, database or
network. The reference verifier for the vectors lives in `spec/vectors/verify.py`.

**Why.** The handoff asks for at least one verifier and everything needed to verify the three
vectors without implementing ontopunk. Defining a single verifier class now keeps the protocol
testable by third parties and prevents the specification from being only a product-command
description.

**Consequence.** Atto I can add engine classes (`engine-v0`, `bundle-producer`) later without
changing the v0 verifier contract. Every future format change must keep the vectors verifiable or
bump the spec version.

## Open questions for Simone

These are not decided by Atto 0 and are recorded for the owner (no public naming decision is
taken):

1. **Public names.** `Canon/1` and `ontopunk-core@1` are working titles only; the public spec and
   package names need the owner's explicit decision.
2. **Resolution authorization.** Canon/1 v0.1 lets any policy-admitted `human` key close a doubt
   with `decision`/`evidence`, except `withdrawal` which must match the doubt author. Should a
   refuting resolution require a domain steward or a quorum, or is one human key enough for v1?
3. **Root sealing authority.** Policy roles currently distinguish `recorder`, `sealer`,
   `witness`, `vocab`, `human`. Should ordinary humans be allowed to seal artifacts/computations,
   or only CI/system keys? Default in v0.1: role-specific keys only.
4. **`quotes` as proof edge.** v0.1 treats `quotes` as a derivation edge like `derived_from`
   (with exact quote binding refined in Atto I). Confirm that quoting a justified statement can
   ground a derived claim, or require explicit `derived_from` only.
5. **Contradiction propagation.** v0.1 marks both endpoints and their `derived_from`/`quotes`
   dependents contested conservatively. Confirm no exception is wanted for dependents that have
   an independent proof path.
6. **Event-log merge policy.** Events are set-evaluated and git is transport; merging two branches
   can duplicate events or produce conflicting resolutions. Confirm that git merge + canonical
   dedupe (and open conflict on contradictory resolutions) is the v1 policy, with no extra sync
   tool.
7. **Key storage defaults and rotation UX.** Keys live outside the repository; exact OS paths,
   backup and rotation workflow are implementation decisions for Atto I (must never enter git or
   bundles).
8. **Proof/bundle limits.** v0.1 bounds proof-tree query depth at 32 and leaves bundle size limits
   to the producer/UI. Confirm whether v1 needs a hard bundle size cap (comparable to the 1 MiB/
   file evidence cap).
9. **`refuted` versus `contested` presentation.** v0.1 makes `refuted` a target-only state and
   turns its dependents `contested`. Confirm that public UI wording should use "justified" and
   avoid "certified" everywhere new, while existing anchor-page `certified` keys remain for
   legacy compatibility.
