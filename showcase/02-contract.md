# 02 — Contract before code

Date: 2026-12-20. State: no code yet, no commits yet.

The QDev contract author wrote the project contract for ontopunk after reading the Q-PROTOKOL QDev spec and checking Q-PROTOKOL's real state with git. The contract is a local working document: it lives in the local layer, ignored by git and never tracked, and no tracked file cites it.

## What the contract corrected in the initial idea

1. One name only: `ontopunk`. The working name from the brief is dropped.
2. The concept is not new. Databricks Unity Ontology, AWS Context Ontology Accelerator and Snowflake Business Ontology cover modeled/learned knowledge with certification; repo-native terminology guards exist (InternalOntology, agent-lexicon, glossabet, agents-vocabulary). The contract puts them in the incumbents table and bets on the combination plus a rule guard on staged code lines, not on novelty.
3. Two homes for the two layers: modeled knowledge is tracked plain text in `ontology/`; learned snippets are a derived local cache in `.onto/`, gitignored and rebuilt by `onto learn`.
4. Authority order is defined for every case: `certified` > `draft` > `learned`; same-tier conflicts between modeled entries are errors; learned-learned collisions are not conflicts.
5. "Learned" means deterministic regex extraction from docs, comments and commit messages — no LLM, no embeddings — and snippets are labeled unverified.
6. The gate is narrowed: `onto check --staged` matches certified rules (`scope` globs + `forbids` regex) against staged added lines. The only contact with Q-PROTOKOL is the pre-commit delegate chain: no import, no runtime dependency.
7. Two suite conventions are departed from on purpose, for the zero-dependency rule: no lockfile (there are no dependencies) and no third-party linter, formatter or type checker in v1.0.

Milestones: M0–M7 add up to 37.25 h for the publishable MVP, M8 release 3 h, total 40.25 h. M7 is a gate: if the committed fixture set shows a missed seeded contradiction, a false positive on a benign diff, or the repository cannot show the gate firing at least once on a real change, the guard gate is cut from v1.0 and the project ships as a knowledge-pack CLI.

## The adversarial review

A real reviewer subagent (`reviewer`) reviewed the contract with three questions: which existing tool makes the pitch false, which technical statement is wrong or unverified, which section is decorative. Verdict recorded in the contract:

- incumbents named by the reviewer (`agents-vocabulary`, InternalOntology, agent-lexicon/glossabet) were verified and added to the incumbents table;
- two technical errors were found and fixed: learned-learned snippets counted as an unresolvable conflict (contradicting the brief rules), and a git diff parser that broke on hunk headers without counts and on `diff.noprefix=true`;
- a decorative section was cut down to its verified facts.

Open points left for the user at contract time: license holder (default `MardokHPC`), the cut list, and the M7 gate thresholds.
