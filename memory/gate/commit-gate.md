---
title: Staged commit gate
owner: gate-team
status: certified
anchors: ontopunk/core/checks.py#check_index, ontopunk/core/gitscan.py#staged_changed_paths, ontopunk/core/store.py#IndexSnapshot
sources: docs/contracts.md, docs/gate.md
certified_anchors: ontopunk/core/checks.py#check_index=5aefcb028d11, ontopunk/core/gitscan.py#staged_changed_paths=979f8306bc0a, ontopunk/core/store.py#IndexSnapshot=2c9cb5bdace1
certified_body: cb400018fdc4
certified_commit: c33a3b2
---
## Facts
- `onto check --staged` judges the git index: `IndexSnapshot` reads pages, `_domain.md` and anchor files with `git show :<path>`, and changed paths come from `git -c core.quotepath=false diff --cached --name-status -z -M`.
- Gate rule 1 is state-aware: a certified page whose anchor paths intersect the changed set passes when fresh in the index, otherwise it is a violation with rule equal to the index state (`needs-review` or `stale`) and freshness reasons.
- Gate rule 2 requires a staged certified page whose own anchors did not change to be fresh in the index; a body edit without `onto certify` is a `needs-review` violation with reason `body-changed`.
- Gate rule 4 reports a certified page already stale or needs-review in the index, with anchors untouched and page not staged, as a warning; full `onto check` still exits 1 for it.
## Decisions
- Draft pages, `_domain.md`, candidates and non-anchor files outside `memory/` never gate; deleted certified pages do not gate.
- A non-repository, missing working-tree `memory/` directory or git failure is cannot-judge (exit 2).
## Invariants and traps
- Structural lint on the index exits 1; `ok` is false iff lint or violations are non-empty; warnings never fail.
- `onto check` and `onto check --staged` are read-only and never write project files.
## Open questions
- None.
