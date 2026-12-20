# 06 — One day, four contract versions, zero lines of code

Date: 2026-12-20. State: no code, no commits.

The contract went through four full re-emissions and one amendment in a single day, driven by the owner's answers and by four adversarial reviews. Each review was a real reviewer subagent asked the same three questions: which existing tool makes the pitch false, which technical statement is wrong or unverified, which section is decorative. Nothing was built while the contract moved: 0 commits, 0 lines of code, and `qp verify` stayed green through every step.

## The versions

| version | lines | what it is | what the review caught |
|---|---|---|---|
| v1 | 765 | glossary of terms + regex rule linter | 3 incumbents named (agents-vocabulary, InternalOntology, agent-lexicon); learned-learned conflict bug; git diff parser bug |
| v2 | 869 | memory pages per domain, content-hash freshness, agent notes, anchor gate | Swimm named as closest prior art; missing-anchor lint contradiction; claim narrowed to a five-part combination |
| v3 | 966 | + human interface as M9 (stdlib loopback web UI); repository interface-ready from M1 | bet relabelled packaging/workflow; `brief` made pure with `record_brief`; class-method anchors and CRLF wording fixed |
| v4 | 1145 | M9 = Tauri 2 + React 19 + TypeScript + Vite + React Flow desktop app; dependency boundary scoped; 103.25 h | standard-library timeout for the Rust bridge; exact Rust pin; missing `@tauri-apps` packages; exit codes aligned |

After v4 the owner confirmed the three remaining M9 defaults (all three OS build in CI, unsigned builds for v1.1.0, `onto ui` stays the app launcher); the contract records them as an amendment.

## The owner's answers (8 questions, all answered)

- certify writes the stamped hashes into the tracked page — confirmed
- conservative freshness: any anchor byte change or certified body edit becomes `needs-review` — confirmed
- agent notes stay in local ignored `.onto/notes.jsonl` — confirmed
- gate blocks commits touching anchors of certified pages, `--draft` escape — confirmed
- A/B benchmark on 8 tasks and the kill rule — accepted
- cuts for v1.0, names (`memory/`, `.onto/`, `onto`, `onto ui`), license holder `MardokHPC` — confirmed
- release order: `v1.0.0` at M8, `v1.1.0` at M9 — confirmed
- UI form: the stdlib web UI is replaced by Tauri + React + React Flow — chosen by the owner

## Hours

MVP M0–M7 44.25 h · M8 3 h · M9 56 h · total 103.25 h. Estimates, not measurements.

![Contract version history: v1 to v4.1, four adversarial reviews, zero commits](screenshots/06-contract-versions.png)

Capture rendered from the contract's own version history; no machine paths appear on it.
