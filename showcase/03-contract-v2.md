# 03 — Contract v2: v1 rejected, the contract is re-emitted

Date: 2026-12-20. State: still no code, no commits.

After the first contract was written, the project owner rejected it: a glossary of terms plus a regex linter was not the vision. What the owner wants is a memory scaffold that coding agents actually use: memory pages organized by domain with anchors to real code, freshness that follows those anchors, unverified notes written by agents with human-only certification, a cited brief, and a commit gate that guards memory.

Because nothing had been built yet (0 commits, no code), the owner asked for a full re-emission instead of a patch: the contract was rewritten from scratch as v2, dated 2026-12-20, replacing v1 in the same local layer file (ignored, never tracked). The contract author wrote only that file; this entry records the reversal, as the showcase rules require: the mistake goes in the record too, not only the wins.

## What v2 changes

- Object: from term entries to domain memory pages `memory/<domain>/<page>.md` with owner, status `draft` or `certified`, anchors (`path` or `path#symbol`), facts, decisions, invariants and traps, open questions, cited sources.
- Freshness: `onto certify` stamps content hashes of every anchor and of the page body. An anchor byte change or a body edit makes the page `needs-review`; a missing anchor path or symbol makes it `stale`. No git history is needed for this.
- Write loop: `onto note` stores an unverified candidate in a local ignored cache; `onto learn` extracts regex snippets from docs, comments and commits; only a human `onto certify` creates or stamps a tracked page, `onto discard` rejects a candidate, `onto feedback` records helpfulness locally.
- Gate: `onto check --staged` blocks a commit whose staged diff touches an anchor of a certified page until the page is updated and re-certified fresh in the same staged set; demoting a page to draft is the documented escape hatch.
- Ranking: relevance, then authority (`certified` > `draft` > `learned`), then freshness, helpfulness, brief inclusions, id. Every brief item cites `path:line` and the brief fits a character budget.
- Cuts from v1: the vocabulary model, its conflict resolution and the regex vocabulary rules are gone. Still no server/MCP, no graph/RDF, no LLM or embeddings, standard library only.

## Incumbents, redone for agent memory

The contract re-ran the incumbent survey on coding-agent memory tools: AGENTS.md plus Cline Memory Bank, CLAUDE.md and Claude Code auto memory, Serena memories, Letta (MemGPT), Mem0, Zep/Graphiti, Basic Memory, Swimm, Databricks Unity Ontology, InternalOntology. Swimm is named as the closest prior art for the anchor gate; Letta, Claude auto memory and Basic Memory are the closest on agent-written memory. The bet is narrowed to a five-part combination, not the novelty of any single part.

## Adversarial review

A real reviewer subagent (`reviewer`) reviewed v2. It named Swimm as a tool that makes the anchor-gate claim false as stated, caught a contradiction (missing anchors listed as lint would have blocked every commit on a pre-existing stale page), and flagged a decorative section. Fixed in one iteration: Swimm added to the incumbents table, missing anchors moved from lint into the `stale` state, the claim narrowed to the combination, the section compressed.

## Cost and kill criterion

Minimum MVP M0–M7 = 44.25 h, release M8 = 3 h, total 47.25 h (v1 estimated 40.25 h). M7 is a kill milestone: the gate benchmark must show 100% expected decisions with zero wrong blocks or allows; the manual A/B on 8 tasks (with brief vs without) must reach at least 7/8 with the brief and be strictly better than without; and at least one real commit must be blocked by the gate and fixed. If any of those fails, no v1.0 is released.
