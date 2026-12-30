# gnosis — knowledge ontology specification (v0.3)

**Status:** working draft, v0.3 implemented on the `feat/knowledge-ontology` branch ahead of a
release. `gnosis` is the specification name; `ontopunk-core` (version 1) is the vocabulary package
name. Atto 0 delivered the charter, the specification and three test vectors; later slices added
the core verifier (vectors a-f), grounded semantics, structured rules, the workspace loader,
key/object/event/page writers, the `onto knowledge state|inbox|graph|keys|doubt|resolve` CLI and
the desktop Knowledge view plus Knowledge map. No key-management (creation/editing) or
knowledge-authoring CLI/UI and no bundle export CLI exist yet.

- Normative specification: [gnosis.md](gnosis.md)
- Decisions closed and open questions: [decisions.md](decisions.md)
- Test vectors and minimal verifier: [vectors/README.md](vectors/README.md)

## Manifesto

Knowledge in a repository is not certified by an act of authority. It is **derived**.

An agent may propose a statement. A deterministic engine computes whether the statement has a
finite proof tree whose leaves are admitted roots of trust and whose branches follow declared
relations. A human does not certify a page: a human may **doubt** any node, with a signature and
without having to prove anything, and a doubt propagates to everything derived from that node until
a signed resolution node answers it. Propagation has a limit: a node with an independent proof is
flagged yellow, not painted red.

The human keeps the last word through doubt; the engine keeps the chain inspectable. Nothing is
deleted: contradictions stay in the open, supersession is explicit and history remains citable.
The kernel is offline-first, deterministic and stdlib-only (Python 3.8+), with no LLM, embedding,
MCP server or network call.

## The seven axioms

1. **A1 — Sigillo (Seal).** Every object that enters the record is identified by a canonical
   byte representation and a cryptographic digest; a page id is immutable in its header, a seal
   binds exactly the bytes it hashes, and signatures are detached, attributable keys.
2. **A2 — Provenienza (Provenance).** Every admitted statement has a declared origin and a proof
   path to an admitted root of trust: sealed artifacts with hash, reproducible computations,
   signed human attestations of observed facts, or signed vocabulary axioms. Agent output,
   agent-uploaded "evidence" and agreement between sources are never roots; agreement is
   corroboration (`supports`), not proof.
3. **A3 — Falsificabilità (Falsifiability).** A human can doubt any node without a proof. A doubt
   is signed, attributed, never removable by a script or machine, and survives until a signed
   resolution node (new evidence, decision, or withdrawal by its author) closes it. A direct doubt
   keeps the node red even when an independent proof exists.
4. **A4 — Fondamento (Foundation).** Justified means exactly: there exists a finite proof tree
   rooted in admitted roots of trust that is accepted by the grounded argumentation graph
   (Dung 1995), with no open doubt on the node and no active contradiction on it. A direct doubt
   attacks every proof of its target, so it cannot be neutralized by an independent proof.
   Circular proofs, missing evidence and unsupported assertions are not justified.
5. **A5 — Revisione senza oblio (Revision without erasure).** Nothing is deleted. Pages are
   superseded by an explicit `supersedes` relation, proofs and doubts stay citable, and the
   tracked event log is append-only. Revision changes the active state, not the history.
6. **A6 — Conflitto in chiaro (Conflict in the open).** Logic is non-explosive: contradictory
   premises do not justify arbitrary conclusions. Both sides of an active contradiction become
   contested, remain visible, and are resolved only by an explicit signed resolution.
7. **A7 — Prova portabile (Portable proof).** A proof can be exported as a self-contained bundle
   of canonical objects, statements, events and blobs, and verified offline with a small stdlib
   verifier. A minimal answer carries a proof handle; the full proof tree is available on request
   at a bounded depth.

## What remains fixed

- **Human last word.** Doubt requires no proof, cannot be removed by machines or scripts, and is
  closed only by a resolution node: new evidence, a decision, or withdrawal by the author.
- **Kernel.** Deterministic and inspectable; offline-first; portable; Python 3.8+ standard
  library only; zero third-party dependencies; zero LLM, embeddings or MCP in the kernel.
- **No deletion.** Supersession and citable history replace deletion.
- **Coexistence.** A memory page without `kind` is an anchor page: its current logic stays intact
  byte for byte. `certify`, `revise` and `discard` remain; chat stays at six slash commands.
- **Local staging versus tracked record.** `.onto/` is local, ignored staging. The tracked event
  log and content-addressed objects live in the repository; git is transport and audit, not a
  database server.
- **Vocabulary is versioned and signed.** Six kinds (`concept`, `claim`, `argument`, `issue`,
  `decision`, `structure-note`) and ten relations (`about`, `supports`, `objects_to`, `answers`,
  `contradicts`, `derived_from`, `quotes`, `broader`, `part_of`, `supersedes`) form the signed
  seed package `ontopunk-core` (version 1), with validation data versioned and migrated
  explicitly.
- **Identity.** `kp:<kind>:<domain>:<local>` is immutable in the header; segments match
  `^[a-z][a-z0-9-]*$`. CLI and UI keep using `domain/slug`; links use `kp:`; a `kp:` argument is
  forbidden as a page argument.
- **Freshness is hash-only.** `draft`, `fresh`, `needs-review`, `stale`; never stale by time and
  no `review_after`.
- **Evidence.** `memory/<domain>/<slug>.evidence/manifest.json` carries items and W3C-style
  annotations; `certified_evidence` covers items and annotations.

## Computed states and the semaforo

Certification is a derived property. The five states are `proposed` (staging only), `justified`,
`contested`, `refuted` and `superseded`; `affected` is a separate qualifier for the yellow
semaforo, not a sixth state. The word "certified" is avoided in the new public vocabulary: the
engine justifies, the human doubts.

- **green:** `justified` and not `affected`;
- **yellow:** `justified` and `affected`: the node is in the cascade of an open doubt,
  contradiction or refutation through `derived_from`, but at least one proof argument is accepted
  by the grounded semantics;
- **red:** `contested` (no accepted proof argument) or `refuted` (a resolution rejects it).

Evidence citations are anchored to sealed evidence blobs with W3C-style selectors (validated
against the actual blob text/bytes); `quotes` is a reference relation, not a proof edge. The
justification graph is inspired by Doyle's JTMS (1979); conflict labels use Dung's grounded
semantics (Dung 1995); structured arguments follow ASPIC+ ideas (Modgil & Prakken 2014). No
ATMS and no Datalog engine are used in the kernel.

`.onto/` is staging: a proposal without a derivation does not enter the tracked record. Objects
are content-addressed and near-duplicates canonicalize to a no-op. A statement that merely repeats
a link, a test output or a vocabulary definition is evidence or a lint rejection, not a claim.
Environmental facts (all justified statements) are queryable; a curated **Codex** is promoted only
by reference from an issue, a decision or `brief`. Concepts (`concept`) are the curated spine made
by humans or by the vocabulary package; claims attach to existing concepts with `about`.

Agents do not "read the library". They query it through minimal answers carrying a proof handle
(`proof:sha256:...`), inspect a proof tree on demand at bounded depth, and ask for a deterministic
`brief <topic> --budget N`. Yellow nodes are reported as warnings outside the fact budget until
they become green. Rebuildable derived indexes belong in `.onto/`; nothing there is authoritative.

## Scope

Delivered: this charter, `gnosis.md` (v0.3), `decisions.md`, six test vectors (`a`-`f`) with a
minimal verifier, the core modules `ontopunk/core/gnosis*.py` (canonical JSON, Ed25519, verifier,
grounded semantics, workspace loader, keys, write helpers, service), the CLI commands
`onto knowledge state|inbox|graph|keys|doubt|resolve`, and the desktop Knowledge view (state/inbox,
key selector, signed doubt/resolve forms) plus the read-only Knowledge map React Flow graph.
Out of scope for v0.3: key-management CLI/UI (key creation/editing), knowledge page, evidence or
vocabulary authoring CLI/UI, bundle export CLI, graph store, Datalog engine, federation, Studio,
protocol plugins and any change to anchor-page logic, the anchor inbox N or the six chat commands.

## Glossary

| Term | Meaning |
|---|---|
| **Statement / node** | One of the six knowledge kinds; represented by a page and its canonical statement record. |
| **Seal** | Canonical bytes plus digest and optional signatures that bind an object's content. |
| **Root of trust** | Admitted leaf of a proof: sealed artifact, reproducible computation, signed human attestation, or signed vocabulary axiom. |
| **Proof object** | Canonical deterministic tree object whose leaves are roots and whose edges follow permitted derivation relations. |
| **Clean proof** | A proof tree accepted by the grounded argumentation graph; direct doubts attack every proof of their target. |
| **Proof handle** | Short reference `proof:sha256:<hex>` naming a proof object; silence of the tree is allowed, full tree on request. |
| **Doubt** | Signed human attack on a node; needs no proof, propagates to dependents, closed only by a resolution node. |
| **Resolution node** | Signed record that closes a doubt: new evidence, a decision, or withdrawal by the doubt's author. |
| **Contested (red)** | State of a node in the cascade with no clean proof, or directly attacked; proof is suspended, not erased. |
| **Affected (yellow)** | Qualifier of a still-justified node in the cascade that has at least one clean independent proof. |
| **Refuted** | State of a node whose doubt was closed by a resolution that rejects it; dependents follow the semaforo. |
| **Superseded** | State of a node targeted by an active explicit `supersedes` link from a green node. |
| **Justified** | State of a node with a finite clean proof tree to admitted roots, no direct open attack and no active contradiction. |
| **Proposed** | Staged statement in `.onto/` with no admission or proof yet. |
| **Freshness** | Hash-based page freshness: `draft`, `fresh`, `needs-review`, `stale`; orthogonal to certification state. |
| **Evidence manifest** | `manifest.json` with `items` and `annotations`; its canonical hash is `certified_evidence`. |
| **Vocabulary package** | Signed `ontopunk-core` (version 1) package declaring kinds, relations, axioms and versioned validation data. |
| **Bundle** | Portable gnosis Bundle/1 file carrying statements, manifests, objects, events and blobs for offline verification. |
| **Corroboration** | `supports` between sources; never a proof edge and never a root. |
| **Codex** | Curated view promoted by reference from issues, decisions and briefs; not the whole justified set. |
