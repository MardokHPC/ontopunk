# gnosis — specification v0.3 (working draft)

**Date:** 2026-12-30 · **Status:** draft for v0.3 argumentation core; core verifier, CLI state/inbox/graph/keys/doubt/resolve and desktop Knowledge view/Knowledge map implemented in ontopunk 2.2.0 ·
**Names:** `gnosis`, `ontopunk-core` (vocabulary package version 1). Where this specification and
the earlier knowledge-ontology design diverge, this document follows the Atto 0 handoff.

Normative keywords: **MUST**, **MUST NOT**, **SHOULD**, **MAY**.

## 1. Model

Certification is not a human act. It is a **derivation**.

- A statement is **justified** iff a finite proof tree exists whose leaves are admitted roots of
  trust, whose edges follow permitted derivation relations, which is accepted by the grounded
  argumentation graph and which has no open doubt on the node and no active contradiction on it.
  The engine computes the state; no file may declare a justified state by hand.
- An agent may propose statements. The engine justifies them. A human may **doubt** any node,
  without proof, and a signed resolution node is the only way to close that doubt.
- Logic is non-explosive: contradictory premises make both sides contested; they never justify an
  arbitrary statement.
- The propagation semaforo (section 7.3) separates red (not accepted in the grounded graph),
  yellow (`justified` and `affected`: accepted proof but connected to the attacked cascade) and
  green (accepted outside the cascade).
- There is no deletion. Supersession is explicit (`supersedes`), history stays citable (A5).
- **Conflict semantics (v0.3):** valid proof objects are arguments; open doubts, refutations
  and contradictions add attacks; states use Dung's grounded semantics (Dung 1995): a unique
  deterministic labelling into accepted (`in`), rejected (`out`) and undecided. A statement is
  justified when at least one proof argument is accepted; contested when its proofs are not
  accepted. Evidence citations are anchored to sealed evidence blobs with selectors, never to
  prose in a page body. The justification graph is inspired by Doyle's JTMS (1979); no ATMS
  multi-context labels are used; no Datalog engine is required.

Two computed status families are orthogonal:

| Family | Values | Meaning |
|---|---|---|
| Certification state | `proposed`, `justified`, `contested`, `refuted`, `superseded` | Logical standing of a statement (section 8). |
| Qualifier | `affected` (boolean) | Yellow semaforo: accepted proof but in the attacked cascade. |
| Freshness | `draft`, `fresh`, `needs-review`, `stale` | Whether stored bytes still match stored stamps (section 9). |

## 2. Canonical bytes, digests, domains and signatures

### 2.1 Canonical JSON (`cj`)

`cj(value)` is UTF-8 bytes of one JSON value with these rules:

- Allowed values: object with string keys, array, string, integer, boolean, null. Floating-point
  numbers are forbidden. Integers MUST be in `[-(2^53-1), 2^53-1]`.
- Object keys are sorted by Unicode code point; duplicate keys are forbidden.
- No insignificant whitespace; separators are `,` and `:`.
- Output is ASCII (`ensure_ascii` semantics):
  - `"` becomes `\"`, `\` becomes `\\`;
  - U+0008 `\b`, U+0009 `\t`, U+000A `\n`, U+000C `\f`, U+000D `\r`;
  - other U+0000..U+001F become `\u00xx` with lowercase hex;
  - U+007F..U+FFFF become `\uxxxx` with lowercase hex; astral characters use lowercase UTF-16
    surrogate escapes `\ud8xx\udcxx`;
  - `/` is not escaped.
- Strings MUST be valid Unicode scalar values.
- `cj` ends with one LF byte (`0x0A`). The reference implementation is Python 3.8+:
  `json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n"`,
  with floats and out-of-range integers rejected before encoding.

Reference Python serializer used by the test vectors: `json.dumps(obj, sort_keys=True,
separators=(",", ":"), ensure_ascii=True) + "\n"` (UTF-8, LF).

### 2.2 Domain-separated hashes

Let `ASCII(s)` be ASCII encoding of a domain string.

```
H(domain, bytes) = lowercase hex of SHA-256(ASCII(domain) || 0x00 || bytes)
J(domain, value) = H(domain, cj(value))
handle(domain, value) = "sha256:" || J(domain, value)
```

A `sha256:<64 lowercase hex>` value is a digest handle. A 12-hex prefix may be displayed in logs
or legacy stamps, but it is never authoritative for gnosis objects.

Domains in v0.1:

| Domain | Applied to |
|---|---|
| `kp:key` | raw 32-byte Ed25519 public key (key fingerprint) |
| `kp:sig` | prefix inside the message signed by Ed25519 (section 2.3) |
| `kp:statement` | canonical statement record (section 3) |
| `kp:manifest` | evidence manifest payload (section 4) |
| `kp:proof` | proof payload |
| `kp:root:artifact`, `kp:root:computation`, `kp:root:attestation`, `kp:root:axiom` | root payload by root kind |
| `kp:vocab` | vocabulary package payload |
| `kp:event:doubt`, `kp:event:resolution`, `kp:event:seal` | event payloads |
| `kp:bundle` | reserved domain for an exported bundle hash |

Raw artifact bytes are hashed with plain SHA-256 (no domain prefix) because the evidence schema
stores raw `sha256` hex on raw bytes. All other hashes use `H`/`J` with the table above.

### 2.3 Signatures and key identity

- Signatures are **Ed25519 (RFC 8032)** only. Private keys live in user files outside the
  repository and MUST NOT appear in repository files, bundles, logs or test vectors.
- The core implementation target is pure Python 3.8+ standard library; test vectors use a
  throwaway test key whose public key and signatures are fixed data, never a shipped key.
- Public key: 32 raw bytes. **Key fingerprint**:
  `"sha256:" + H("kp:key", pubkey)`.
- A signature object is
  `{"alg":"ed25519","key":"sha256:<fingerprint>","sig":"<128 lowercase hex>"}`.
- For a signed payload `P` with payload domain `D`, the signed message is:

```
ASCII("kp:sig") || 0x00 || ASCII(D) || 0x00 || cj(P)
```

- A **signed envelope** is `{"payload": P, "signatures": [signature, ...]}`. The payload digest
  is `handle(D, P)`. Signatures are detached attestations of the payload; adding a valid
  signature does not change the payload digest. Proof payloads MUST have an empty signature list.
- Key identity is pseudonymous: the fingerprint identifies a key, not a person or legal entity.
  A signed attestation proves key possession and attributed authorship, not legal identity.
  The verifier policy maps each admitted fingerprint to its raw 32-byte public key and exactly
  one role (`recorder`, `sealer`, `witness`, `vocab`, `human`); separate keys for separate
  roles. The fingerprint MUST equal `"sha256:" + H("kp:key", pubkey)` for that policy entry.
  A bundle never supplies trusted keys by itself.

## 3. Statements, kinds, relations and identity

### 3.1 Kinds

The closed seed vocabulary `ontopunk-core` has six kinds:

`concept`, `claim`, `argument`, `issue`, `decision`, `structure-note`.

A page is one `memory/<domain>/<slug>.md` file with the existing strict header grammar and body.
A page **without** `kind` is an anchor page: the current anchor-page logic and keys stay intact
byte for byte. A page **with** `kind` is a knowledge page and adds the knowledge keys
`kind`, `id`, `vocab`. Knowledge keys are forbidden on anchor pages.

Identity is immutable in the header:

```
kp:<kind>:<domain>:<local>
```

Each of `<kind>`, `<domain>`, `<local>` matches `^[a-z][a-z0-9-]*$`. `kind` in the id MUST equal
the page `kind`. `<domain>` and `<local>` identify the statement; the path is a locator, not the
identity (a directory whose name differs from the id domain is a warning, not a rewrite). CLI
and UI continue to address pages as `<domain>/<slug>`; relation links use `kp:` ids; a `kp:` id
MUST NOT be accepted as a page target argument.

### 3.2 Relations

The reserved body section `## Links` is the only linted section:

```
- <relation> <target-id> [ | note]
```

Allowed relations and constraints:

| Relation | From → to | Constraint |
|---|---|---|
| `about` | claim, argument, issue, decision, structure-note → concept | — |
| `supports` | claim, argument → claim, decision | corroboration; never proof |
| `objects_to` | argument → claim, argument | — |
| `answers` | claim, decision → issue | — |
| `contradicts` | claim, decision, argument → claim, decision, argument | symmetric in reading; never auto-resolved |
| `derived_from` | any → any | acyclic; proof edge |
| `quotes` | any → any | acyclic; citation/reference only in v0.3, not a proof edge (evidence citations live in manifest selectors) |
| `broader` | concept → concept | acyclic |
| `part_of` | any → structure-note | acyclic |
| `supersedes` | decision → decision, claim → claim | acyclic, no self |

Forbidden: free page-to-page links and `related`. `supports` is corroboration only: it MUST NOT
be used as a proof edge and agreement among sources is never a root. `derived_from` forms the
dependency edge used for proof derivation and propagation. `quotes` is a citation/reference
relation: in v0.3 it is NOT a proof edge; quotes are anchored to sealed evidence through manifest
selectors (section 4). A `derived_from` chain is the only syntactic derivation edge in v0.3;
structured argument rules are the next v0.3 layer.

### 3.3 Canonical statement record

For digests and proofs, a statement is serialized as:

```json
{
  "id": "kp:claim:demo:reproducible-build",
  "kind": "claim",
  "title": "The demo build is reproducible",
  "body": "LF-normalized body text after the closing header delimiter",
  "links": [{"relation": "derived_from", "target": "kp:claim:demo:base", "note": "optional note"}],
  "evidence": null
}
```

Rules:

- `links` is the normalized `## Links` list sorted by `(relation, target, note)`; `note` is
  omitted when absent.
- `evidence` is the `sha256:<hex>` digest of the evidence manifest payload, or `null`.
- Body bytes are the page body after the closing header delimiter, CRLF-normalized to LF, with
  the reserved `## Links` section removed (its heading line through the line before the next
  `## ` heading or EOF); the links are parsed from that section. Content addressing uses these
  normalized bytes. A knowledge page header requires `title`, `kind`, `id` and `vocab: 1`; a
  page without `kind` is an anchor page and is ignored by the gnosis loader.
- `subject_digest = "sha256:" + J("kp:statement", record)`. The digest binds id, kind, title,
  body, links and evidence manifest digest. Changing any of them invalidates old proofs.
- Duplicate/near-duplicate proposals canonicalize to the same digest and are a no-op.
- A statement repeating a link, a test output or a vocabulary definition is not a new claim: it
  is evidence or a lint rejection.

## 4. Evidence manifests

A knowledge page MAY have a sibling tracked directory
`memory/<domain>/<slug>.evidence/` containing `manifest.json` and its files. Hidden directories
are not used; evidence files are visible and tracked. No `.md` lives inside `.evidence/`.

Manifest payload:

```json
{
  "format": 1,
  "items": [
    {"name": "build-log", "file": "build-log.txt", "media": "text/plain",
     "bytes": 24, "sha256": "<64 lowercase hex of raw bytes>"}
  ],
  "annotations": [
    {"id": "an-1", "evidence": "build-log", "motivation": "commenting",
     "selector": {"type": "TextQuoteSelector", "exact": "exit=0"},
     "text": "The command exited zero."}
  ]
}
```

Rules:

- Closed media set: `image/png`, `image/jpeg`, `text/plain`, `application/json`.
- Closed motivation set: `commenting`, `highlighting`, `questioning`, `refuting`,
  `corroborating`.
- Selectors: `FragmentSelector` with
  `{"type":"FragmentSelector","value":"xywh=percent:x,y,w,h"}` where `0 <= x,y`, `w,h > 0`,
  `x+w <= 100`, `y+h <= 100`; or `TextQuoteSelector` with `exact` (and optional `prefix`,
  `suffix`) only on textual evidence (`text/plain`, `application/json`). A text selector MUST
  match the decoded evidence blob (UTF-8, code-point exact, no normalization): `1 <= len(exact)
  <= 4096`, optional `prefix`/`suffix` non-empty and `<= 512`, and there must be an occurrence
  of `exact` with adjacent `prefix`/`suffix` when provided; otherwise the manifest is invalid.
  Text evidence that is not UTF-8 is invalid for a text selector.
- Hardening: `file` is a safe basename inside the evidence directory (no `/`, no `..`, no
  control characters, no dotfile); `sha256` is 64 lowercase hex over raw bytes; `bytes` matches
  raw size; caps: 1 MiB per file, 8 MiB per page, 20 items.
- Manifest digest: `evidence_manifest = "sha256:" + J("kp:manifest", manifest_payload)`.
  `certified_evidence` covers items **and** annotations: changing either changes the manifest
  hash and makes the page `needs-review`.
- Evidence is a hash-verified attachment, not a proof of the claim's meaning. A human judges
  whether an image or log actually supports a statement; the engine only verifies seals and
  derivation. A file uploaded by an agent is never a root merely because it has a hash.

## 5. Vocabulary package `ontopunk-core`

A vocabulary package is a signed payload with domain `kp:vocab`:

```json
{
  "type": "vocab",
  "format": 1,
  "spec": "gnosis",
  "name": "ontopunk-core",
  "version": 1,
  "validation_version": 1,
  "kinds": ["concept", "claim", "argument", "issue", "decision", "structure-note"],
  "relations": {
    "about": {"from": ["claim", "argument", "issue", "decision", "structure-note"], "to": ["concept"], "acyclic": false},
    "derived_from": {"from": ["*"], "to": ["*"], "acyclic": true}
  },
  "rules": [
    {"id": "kp:rule:ontopunk-core:derived-from", "kind": "strict",
     "premises": ["premise"], "requires_link": "derived_from",
     "citation": false, "description": "Strict derivation from a derived_from premise."},
    {"id": "kp:rule:ontopunk-core:citation", "kind": "strict",
     "premises": [], "requires_link": null, "citation": true,
     "description": "Citation of a sealed evidence annotation."},
    {"id": "kp:rule:ontopunk-core:defeasible-from", "kind": "defeasible",
     "premises": ["premise"], "requires_link": "derived_from",
     "citation": false, "description": "Defeasible derivation that can be undercut."}
  ],
  "axioms": [
    {"id": "kp:axiom:ontopunk-core:non-explosive",
     "text": "Contradictory premises contest both sides and justify nothing arbitrary.",
     "subject": null, "subject_digest": null}
  ],
  "migrations": []
}
```

Rules:

- `relations` must declare the ten relations of section 3.2 with their from/to sets and
  acyclicity/symmetry flags; `"*"` means any kind. `contradicts` is symmetric; `broader`,
  `derived_from`, `quotes`, `part_of` and `supersedes` are acyclic.
- `validation_version` is an integer. Any change to validation data increments it and adds a
  migration entry `{"from": 1, "to": 2, "description": "..."}`; absence of a valid migration path
  is a configuration error.
- `axioms` are signed with the package. An axiom used as a proof root MUST carry non-null
  `subject` and `subject_digest`; the proof subject must match both. A package without an axiom
  does not justify anything by axiom root.
- `rules` declares argument rules (ASPIC+-inspired subset): each entry has exactly `id`
  (`kp:rule:<package>:<local>`), `kind` (`strict` | `defeasible`), `premises` (ordered unique
  role names), `requires_link` (a relation name or `null`), `citation` (boolean) and
  `description` (non-empty string). A citation rule MUST have empty `premises`. IDs are unique.
  Only rules declared in the admitted package may be used by proof objects.
- The package digest is `handle("kp:vocab", payload)`. Package signature uses payload domain
  `kp:vocab`; policy MUST authorize the signing key with role `vocab`. Unknown kinds/relations
  are validation violations unless declared by an admitted package.

## 6. Roots of trust and proof objects

### 6.1 Admitted roots

Only four root kinds are admitted. A root payload has `"type":"root"`, `"format":1` and
`"root": <kind>`; its digest domain is `kp:root:<kind>`. Each root is a signed envelope.

1. **`artifact` — sealed artifact with hash** (role `sealer`):

```json
{"type": "root", "format": 1, "root": "artifact", "name": "input", "file": "input.txt",
 "media": "text/plain", "bytes": 14, "sha256": "<64 hex>"}
```

Validity: signature by an admitted `sealer` key; raw bytes in the page evidence directory (or
bundle blob) match `bytes` and `sha256`; an item with the same name/media/bytes/sha256 exists in
the subject's manifest.

2. **`computation` — reproducible computation** (role `recorder`):

```json
{"type": "root", "format": 1, "root": "computation",
 "command": ["python", "-m", "unittest", "discover", "-s", "tests"],
 "commit": "<40 lowercase hex>",
 "environment": {"os": "linux", "runtime": "python3.8"},
 "output": {"name": "build-log", "file": "build-log.txt", "media": "text/plain",
            "bytes": 24, "sha256": "<64 hex>"}}
```

Validity: signature by an admitted `recorder` key; `command` is a non-empty argv array of
strings (no NUL); `commit` is 40 lowercase hex; `environment` is a non-empty canonical object;
`output` matches a manifest item and blob by name/media/bytes/sha256. Re-running the command is
optional verification, never required for offline verification of the seal.

3. **`attestation` — signed human attestation of an observed fact** (role `witness`):

```json
{"type": "root", "format": 1, "root": "attestation",
 "subject": "kp:claim:demo:observed", "subject_digest": "sha256:<hex>",
 "observation": "I observed the command print exit=0 on the recorded host.",
 "observed_at": "2026-12-26T00:00:00Z"}
```

Validity: signature by an admitted `witness` (human) key; `subject` and `subject_digest` match
the proof subject. The human is a witness, not a certifier; `observed_at` is informational and
never participates in freshness.

4. **`axiom` — signed vocabulary axiom** (role `vocab`):

```json
{"type": "root", "format": 1, "root": "axiom",
 "package": "sha256:<vocab package digest handle>",
 "axiom": "kp:axiom:ontopunk-core:example",
 "subject": "kp:concept:demo:example", "subject_digest": "sha256:<hex>"}
```

Validity: signature by an admitted `vocab` key; the referenced vocabulary package object exists
and verifies; the package contains the named axiom with matching `subject` and `subject_digest`.

**Never roots:** output of agents, files uploaded by an agent as "evidence", agreement between
multiple sources, consensus, popularity, timestamps, a page's own `certified` header value.

### 6.2 Proof object

A proof payload has domain `kp:proof` and MUST NOT carry signatures:

```json
{
  "type": "proof",
  "format": 1,
  "subject": "kp:claim:demo:reproducible-build",
  "subject_digest": "sha256:<statement digest>",
  "rule": "root",
  "root": "sha256:<root payload digest handle>",
  "root_kind": "computation"
}
```

For a derived statement:

```json
{
  "type": "proof",
  "format": 1,
  "subject": "kp:claim:demo:derived",
  "subject_digest": "sha256:<statement digest>",
  "rule": "derived",
  "relation": "derived_from",
  "premises": [
    {"subject": "kp:claim:demo:base", "subject_digest": "sha256:<hex>",
     "proof": "sha256:<premise proof digest>"}
  ]
}
```

Rules:

- Proof digest = `"sha256:" + J("kp:proof", payload)`.
- Proof handle in responses is `proof:` + digest, i.e. `proof:sha256:<64 hex>`.
- `rule: "root"`: `root_kind` is one of the four kinds; `root` names an existing root object whose
  validity and binding hold (section 6.1).
- `rule: "derived"`: `relation` is `derived_from`; `quotes` is not a proof edge in v0.3;
  `premises` is a non-empty list; every premise subject exists, matches its digests, has a valid
  proof, and the subject statement has a `derived_from` link from `subject` to
  `premise.subject`. All premises must be valid (conjunction). Cycles and self-derivation are
  invalid.
- `rule: "rule"`: an argument rule instance declared in the vocabulary package `rules`.
  Payload keys are exactly `{"type","format","subject","subject_digest","rule","rule_id",
  "premises"}` plus `"citation"` only when the rule has `citation: true`; the vocabulary rule is
  looked up by `rule_id`. For non-citation rules `premises` is a list of
  `{role, subject, subject_digest, proof}` with roles matching the declaration order; every
  premise subject/digest/proof is valid, and when `requires_link` is non-null the subject
  statement has that relation link to each premise subject. For citation rules `premises` is
  `[]` and `citation` is `{"root": "sha256:<root id>", "annotation": "<annotation id>"}`: the
  root is an admitted `artifact` or `computation` whose descriptor matches a manifest item of
  the subject, and the annotation id exists on that same item (its selector was validated
  against the evidence blob, section 4). Cycle checks and proof-tree node sets include rule
  premises.
- A statement is **justified** when at least one of its proof arguments is accepted (`in`), and
  contested when none is accepted; multiple proofs MAY exist. The deterministic proof handle
  picks the lexicographically smallest accepted proof id when one exists, else the smallest
  valid proof id (diagnostic suspended handle).
- A proof tree on request is bounded: default answer carries only the handle; `depth D` expands
  `premises` up to `D` levels (`0 <= D <= 32`, default `D = 0`).

## 7. Events, doubts and resolution

### 7.1 Storage layout

Exact tracked locations:

- Statements: `memory/<domain>/<slug>.md` (pages).
- Evidence manifests and blobs: `memory/<domain>/<slug>.evidence/manifest.json` and sibling files.
- Tracked event log: `memory/.gnosis/events.jsonl` — append-only, one canonical envelope JSON
  object per line, LF terminated.
- Tracked sealed objects: `memory/.gnosis/objects/sha256/<first two hex>/<64 hex>.json` — each
  file contains the canonical signed envelope (or unsigned proof envelope) whose payload digest
  is the file name hex. Payloads are immutable; signatures are additive and audited by git.
  Root objects, proof objects and vocabulary packages live here.
- Local staging: `.onto/` is ignored and non-authoritative. Proposals, local caches and a
  rebuildable derived index (for example SQLite from Python stdlib) MAY live there. A proposal
  without derivation never enters tracked history; deleting `.onto/` loses nothing authoritative.
- Keys: user config directory outside the repository, subdirectory `gnosis-keys/`. One canonical
  JSON file `<fingerprint hex>.json` per key with fields `format: 1`, `alg: "ed25519"`, `role`,
  `label`, `seed`, `public_key`, `fingerprint`; one key carries one role; POSIX mode 0600 for the
  file and 0700 for the directory (Windows best effort), written atomically. Seeds never appear
  in `memory/`, `.onto/`, bundles or git. Rotation creates a new key/fingerprint; revocation
  removes the fingerprint from the verifier policy while old records keep their old attribution.

Git is transport and audit. There is no database server and no external service.

### 7.2 Event payloads and admission

All events are signed envelopes; event digest is `"sha256:" + J("kp:event:<type>", payload)`.
`payload` always has `type`, `format: 1`, and `actor` = the signing key fingerprint; the signing
key MUST equal `actor`.

- **`seal`** — registers admission of an object/manifest/statement digest:
  `{"type":"seal","format":1,"actor":"sha256:...","object":"sha256:...","object_type":"root"|"proof"|"vocab"|"statement"|"manifest"|"blob"}`.
  Signed by a policy-admitted key. Objects/stamp references not sealed are staging only.
- **`doubt`** — human attack; requires no proof:
  `{"type":"doubt","format":1,"actor":"sha256:...","target":"kp:...","target_digest":"sha256:...","reason":"optional text","proof":"optional undercut proof id","nonce":2}`.
  Signed by a key with role `human`; `target` must exist and `target_digest` bind its current
  statement digest. Optional `nonce` (integer >= 2) distinguishes a repeated doubt after a prior
  doubt on the same target was closed by a resolution: identical open doubts remain a no-op, and
  `onto knowledge doubt` adds the next nonce automatically when the base event is already closed.
  A normal doubt attacks every proof argument whose tree contains `target`
  (undermining/rebutting the dependent argument). With optional `proof` (a `sha256:` handle in
  objects), the doubt is an **undercut** of that rule application: the target proof MUST be a
  `rule` proof whose rule is `defeasible`, and its `subject`/`subject_digest` must equal
  `target`/`target_digest`; it attacks only that proof argument. Any signed human doubt MUST be
  accepted; a machine or script CANNOT remove it.
- **`resolution`** — closes a doubt:
  `{"type":"resolution","format":1,"actor":"sha256:...","doubt":"sha256:<doubt event digest>","target":"kp:...","outcome":"withdrawn"|"cleared"|"refuted","basis":"withdrawal"|"decision"|"evidence","evidence":"required for evidence basis: sha256 handle in objects","note":"optional text"}`.
  Signed by a policy human key. `withdrawn`/`basis: "withdrawal"` MUST be signed by the same
  key as the doubt author. `cleared` or `refuted` require `basis` `decision` or `evidence`;
  `refuted` makes the target refuted while active. `basis: "evidence"` requires the `evidence`
  field, a valid `sha256:` handle that names an existing admitted object; otherwise it is a
  validation error. Multiple valid resolutions with conflicting outcomes leave the doubt open
  (contested), deterministically.

### 7.3 Argumentation graph, grounded semantics and impact

The conflict semantics is Dung's grounded semantics (Dung 1995), not an ad-hoc closure:

- **Arguments:** every structurally valid proof object `p` is an argument node; its conclusion is
  `subject(p)` and `nodes(p)` is the set of statement ids in its proof tree (subject plus
  premise subjects recursively). Each open doubt or active refutation event is an attack node:
  a normal doubt attacks every proof argument `p` whose `nodes(p)` contains its target; an
  undercut doubt (`proof` field, section 7.2) attacks only the named defeasible rule proof;
  an attack node has no attackers. A `contradicts` link between `a` and `b` (both with valid
  proofs; neither superseding the other) adds mutual attacks between every proof argument whose
  tree contains `a` and every proof argument whose tree contains `b`. The `supersedes` relation
  wins over `contradicts` on the same pair.
- **Grounded labelling:** compute the unique grounded extension of this finite attack graph
  (Dung 1995): `in` (accepted), `out` (rejected), `undecided`; the least fixed point is computed
  deterministically. A statement is **accepted** when at least one of its proof arguments is
  `in`. Contradictory cycles and mutual attacks stay non-explosive (`undecided`/`out`), never
  deriving arbitrary conclusions. The justification graph is inspired by Doyle 1979 (JTMS
  justifications/dependency-directed retraction); no ATMS environments are used.
- **Semaforo:** **green** = accepted and outside the dependency cascade; **yellow** (`affected`)
  = accepted but inside `closure(S)` along declared `derived_from` links from attacked seeds
  `S` = open-doubt targets, refuted targets and contradiction endpoints; **red** = not accepted
  (`contested`) or explicitly `refuted`. A direct doubt attacks every proof argument of its
  target, so it stays red even with an independent proof (A3).
- **Impact:** for a doubt on target `t`, `{"red": sorted(closure({t}) ∩ red states), "yellow":
  sorted(closure({t}) ∩ affected)}`. A closed doubt has empty impact. Events are set-evaluated:
  order in `events.jsonl` is append order for audit, not a timing or priority rule.

## 8. Computed certification states

States and the `affected` qualifier are computed by a pure function of admitted statements,
objects, events and policy, in this precedence order:

1. **`refuted`** — a valid resolution with `outcome: "refuted"` closes a doubt on this node.
2. **`contested`** — no proof argument is accepted (`in`) while the statement has valid proofs or
   lies in the attacked closure (includes direct doubt targets and contradiction endpoints).
3. **`superseded`** — a green accepted statement `S` (justified, not affected) has an active
   `supersedes` link to this node. A yellow node does not activate `supersedes`; a superseded
   target does not participate as an endpoint of an active contradiction. `superseded_by` is
   derived in reading; nothing is deleted and history remains citable.
4. **`justified`** — at least one proof argument is accepted and no higher rule applies. Yellow
   nodes (accepted inside the attacked closure) carry `affected: true`; green nodes carry
   `affected: false`. Superseded nodes can still serve as premises for historical proof chains;
   state of the dependent is computed separately.
5. **`proposed`** — staging only: no admitted proof/tracked seal yet. A tracked statement
   without a valid proof is not admitted and is a validation error, not `justified`.

Contradiction between two justified statements is never auto-resolved and never a license to
derive anything arbitrary.

## 9. Freshness (hash only)

Freshness is computed from stored bytes and stamps; it is orthogonal to certification state.

- `draft`: page has no stamps / not admitted yet.
- `fresh`: every stamped hash matches the working tree and every evidence item/anchor exists.
- `needs-review`: a stamped hash differs:
  - `evidence-changed manifest` if manifest canonical hash differs from `certified_evidence`;
  - `evidence-changed <name>` if an item's raw `sha256`/bytes/media differs;
  - `body-changed` if body hash differs from `certified_body`;
  - `anchor-changed <anchor>` if anchored bytes differ from `certified_anchors`.
- `stale`: an evidence item or anchor is missing (`evidence-missing <name>`,
  `anchor-missing <anchor>`); `stale` wins over `needs-review`.
- Never stale by time. There is no `review_after` field in gnosis v0.3.
- `certified_evidence` stores the full `sha256:<hex>` manifest digest; existing anchor-page
  stamps keep their current 12-hex format. Knowledge freshness/derivation writes stamps only
  through the engine; a page file never declares a computed state.

## 10. Bundle/1 (portable proof package)

A Bundle/1 is a canonical JSON object sufficient to verify statements offline without ontopunk:

```json
{
  "format": 1,
  "spec": "gnosis",
  "vocab": {"name": "ontopunk-core", "version": 1, "digest": "sha256:<package digest>"},
  "statements": {"kp:claim:demo:x": {"id": "kp:claim:demo:x", "kind": "claim", "title": "...", "body": "...", "links": [], "evidence": null}},
  "manifests": {"sha256:<manifest digest>": {"format": 1, "items": [], "annotations": []}},
  "objects": {"sha256:<payload digest>": {"payload": {"type": "proof", "format": 1, "...": "..."}, "signatures": []}},
  "events": [{"payload": {"type": "doubt", "format": 1, "...": "..."}, "signatures": []}],
  "blobs": {"sha256:<raw hex>": {"media": "text/plain", "bytes": 14, "data": "<base64 of raw bytes>"}}
}
```

Rules:

- All maps/arrays are canonical JSON; statements and manifests keys are sorted; `events` is
  sorted by event digest; `blobs` maps `"sha256:" + raw hex` to base64 raw bytes.
- `objects` contains roots, proofs and vocabulary packages (payloads with domain from section
  2.2); signatures are verified under the verifier's policy. `vocab` is required when any axiom
  root is used; otherwise it MAY be `null`. If present, its digest must match an object in
  `objects` and a policy-authorized vocabulary entry.
- `events` contains all state-affecting events (`doubt`, `resolution`) for included statements;
  `seal` events MAY be included for audit and are not required because bundle membership is the
  seal snapshot.
- A bundle is valid only if every object digest, manifest digest, statement digest, event
  signature, blob size/hash and **every proof object present** is valid (an invalid proof
  rejects the bundle, it is never silently ignored); a statement may appear without a proof as
  `proposed` only if no proof object claims it. The policy (trusted key fingerprints and roles, trusted
  vocabulary packages) is supplied by the verifier outside the bundle; a bundle must never be
  trusted just because it names a key or vocabulary package. Policy entries carry the raw
  public key bytes and exactly one role per fingerprint, e.g.
  `{"key":"sha256:<fp>","public_key":"<64 hex>","roles":["human"]}`; allowed roles are
  `recorder`, `sealer`, `witness`, `vocab`, `human`; one key holds one role (separate keys for
  separate roles); the fingerprint is recomputed from the public key and must match.

## 11. Minimal response and deterministic brief

Agents query the library; they do not read the whole store.

- Minimal response object (`answer/1`):
  `{"format":1,"spec":"gnosis","id":"<kp id>","state":"justified","affected":false,"proof":"proof:sha256:<hex>"}`.
  `affected` is true for yellow nodes (`state: "justified"` with an accepted proof in the
  attacked cascade); `proof` is the accepted proof handle when justified (including yellow) and
  `null` when no proof is accepted (contested/refuted/proposed). `impact` on a doubt/attack
  query is an object with sorted `red` and `yellow` id lists (section 7.3); verifier diagnostics
  may still expose a suspended proof id for red/refuted nodes, but the minimal answer reports
  `null`.
- `proof <handle> --depth D` returns the proof payload with `premises` expanded to depth `D`
  (default 0, maximum 32); deeper nodes are referenced by handle.
- `brief <topic> --budget N` is deterministic: no wall clock, no randomness, stable total order
  with statement id as final tie-breaker; `N` is a UTF-8 byte budget for rendered output. Only
  green `justified` statements count as facts; yellow (`affected`) statements are warnings
  outside the fact budget until green; contested/refuted/superseded/proposed statements are
  excluded from facts and may only be reported as warnings outside the fact budget. The whole
  justified set is ambient fact space; the curated Codex is promoted by reference from issues,
  decisions and briefs. Concepts (`concept`) are the curated spine; claims attach with `about`
  to existing concepts and never mint concepts on their own.

## 12. Conformance classes (v0)

At least one class is required:

- **`gnosis-verifier-v0`** — offline stdlib verifier. MUST implement: canonical JSON and
  domain-separated digests; RFC 8032 Ed25519 verification; statement/manifest/vocabulary/root/
  proof/bundle validation; vocabulary rule declarations and argument rule proofs (citation
  and defeasible undercut); text selector matching against evidence blobs; grounded
  argumentation labelling (Dung 1995) from proofs, doubts, refutations and contradictions with
  `affected` and the split red/yellow impact; acceptance of the six vectors in `spec/vectors/`
  and rejection of tampered hashes/signatures/proofs. It does NOT need to implement ontopunk CLI, memory pages,
  graph, UI or any engine command.
- Future classes (`engine-v0`, `bundle-producer`) are out of scope for the verifier slice.

## 13. Limits (what gnosis cannot know)

- A seal proves bytes, not truth. A signature proves key possession, not legal identity.
- A computation root proves the recorded command/output pair and policy trust; offline
  verification does not prove the command tests the right property or is deterministic.
- Evidence is hash-verified attachment, not proof of a claim's meaning; a human must judge
  relevance and may doubt.
- Freshness is byte freshness only, not semantic correctness; no time-based staleness exists.
- The event log order is audit order; semantic state must not depend on clocks or machine local
  time. Conflicting concurrent histories require explicit resolution; git merge is transport.
- Grounded semantics verifies structure, rules, provenance and conflict labels; it does not
  understand the natural-language meaning of premises or implications. The argumentation layer
  is inspired by ASPIC+ (Modgil & Prakken 2014) with Dung 1995 semantics; no Datalog engine
  (Soufflé/Datomic) is part of the kernel.
- No LLM, embedding, MCP, network fetch or remote verification is part of the kernel.
