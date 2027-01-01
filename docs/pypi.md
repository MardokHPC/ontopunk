**A local knowledge graph for repositories worked on by coding agents.**
Statements, proofs and signed human doubts live in plain text next to the
code; a deterministic offline engine computes what is justified, what is
contested and which statements a doubt affects.

> **Proposed by agents. Justified by the engine. Doubted by signed humans.**

## Install

```bash
pip install ontopunk
onto --version
onto install-chat
```

`uv tool install ontopunk` works too. Python 3.8+ standard library only, no
third-party dependencies, no network in checks, no LLM and no embeddings in
the kernel. MIT license.

## What you get

- **Statements, not notes.** A knowledge page in `memory/` carries a `kind`
  and an immutable `kp:<kind>:<domain>:<local>` id; six kinds and ten
  relations; evidence is sealed and cited with selectors.
- **Computed states.** The engine computes `proposed`, `justified`,
  `contested`, `refuted` and `superseded`, plus the yellow `affected`
  qualifier. No file declares a state by hand.
- **Humans sign Doubt and Resolve.** A policy human key can doubt any node
  without a proof; only a signed resolution closes the doubt. Keys live in
  `gnosis-keys/`, never in the repository.
- **Proofs, not assertions.** A statement is `justified` only when a finite
  proof tree exists from admitted roots, the grounded argumentation graph
  accepts it, and there is no open doubt and no active contradiction (Dung
  1995; ASPIC+-inspired rule subset, Modgil & Prakken 2014).

## Quickstart

```bash
onto init --gnosis --domain billing   # local keys, signed vocabulary, first justified claim
onto knowledge state --json           # computed states, affected list, proof handles
onto knowledge doubt <kp-id> --actor <fingerprint> --reason "..." --json
onto ui --repo .                      # desktop Knowledge map (separate download)
```

## What it is not

Not a hosted graph database, theorem prover, semantic search engine or LLM
reasoner; not a commit gate; not a guarantee that memory is true — hashes
prove bytes, signatures prove key possession, a human judges meaning. It
does not claim better agent accuracy: its own 8-task A/B was 8/8 with the
brief and 8/8 without it. Authoring new statements is a core-API call today;
the CLI covers `state`, `inbox`, `graph`, `keys`, `doubt` and `resolve`. The
desktop app is a separate unsigned download from the GitHub releases and
needs the `onto` CLI and Python 3.8+; it does not bundle Python.

## Links

- Repository, README and desktop downloads: https://github.com/MardokHPC/ontopunk
- gnosis specification: https://github.com/MardokHPC/ontopunk/blob/main/spec/gnosis.md
- CLI contracts: https://github.com/MardokHPC/ontopunk/blob/main/docs/contracts.md
- 30-second demo: https://github.com/MardokHPC/ontopunk/blob/main/assets/hero/demo.mp4
- Changelog: https://github.com/MardokHPC/ontopunk/blob/main/CHANGELOG.md
- Issues: https://github.com/MardokHPC/ontopunk/issues
