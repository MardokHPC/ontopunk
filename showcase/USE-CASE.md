# ontopunk launch use-case for Q-PROTOKOL

Fact-only notes for Q-PROTOKOL launch posts that use ontopunk as the case study.
Everything here is recorded in the numbered entries; no claims beyond them.

## Quote

> A real project built with Q-PROTOKOL: contract before code, a commit blocked by the gate on a changed anchor and fixed, the kill criterion recorded when it failed.

## Three moments to use

1. **Bootstrap before code** — [01-bootstrap.md](01-bootstrap.md): a fresh repository,
   the local protocol layer initialized with `qp init qdev --name ontopunk`, and
   `qp verify` green (exit 0) before any code exists; `git status` shows no layer files.
2. **The gate blocked a real commit** — [13-m7-kill-decision.md](13-m7-kill-decision.md):
   commit `fcc93b6` (deduplicating git subprocess error handling in
   `ontopunk/core/gitscan.py`) was blocked by `onto check --staged` on the certified page
   `gate/commit-gate` (`needs-review`, `anchor-changed
   ontopunk/core/gitscan.py#staged_changed_paths`); the page was re-certified with
   `onto certify gate/commit-gate`, staged, and the commit landed. The same entry records
   the kill criterion as failed on the agent A/B (arm A 8/8, arm B 8/8); the owner later
   amended it in entry 14.
3. **Owner amendment and the desktop app** —
   [14-kill-amended-m8-swap.md](14-kill-amended-m8-swap.md) and
   [15-m8-desktop-app.md](15-m8-desktop-app.md): the contract records the owner's
   amendment (v4.12: the brief stays a feature, the A/B stays recorded data; the
   desktop-app milestone becomes M8 and releases as v1.0.0), and M8 delivers the Tauri +
   React + React Flow desktop app with version 1.0.0 prepared (tag and release pending
   the owner's go and green CI).

## Do not use in launch texts

- Entries [02-contract.md](02-contract.md), [03-contract-v2.md](03-contract-v2.md),
  [04-contract-v3.md](04-contract-v3.md) and
  [06-contract-decisions.md](06-contract-decisions.md): they name other tools and prior
  art.
- Test counts.
