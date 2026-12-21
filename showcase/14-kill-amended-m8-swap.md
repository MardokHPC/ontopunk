# 14 — M7 follow-up: the kill criterion is amended; the desktop app becomes M8 and releases v1.0.0

Date: 2026-12-21. State: contract v4.12; the M7 negative result stands as measured data; the next milestone is M8 (desktop app + release v1.0.0).

After M7 closed with the kill criterion failed on the agent A/B (arm A 8/8, arm B 8/8; see entry 13), the owner made two explicit decisions recorded in the contract (§3.14, §3.15):

1. **Kill criterion amended.** The brief is a product feature; the 8-task A/B (8/8 vs 8/8) stays recorded as measured data with its limits (small N, one agent, one fixture, one run per arm per task; arm B had full read access to the repository copy including `memory/`) and is no longer a release gate. The owner's reading: the bulk of the project is the rest — tracked memory pages, anchors, content-hash freshness, the commit gate, the review loop; whether the brief helps on a larger sample is an open question the data does not settle. Legs (a) and (c) of the criterion stay as quality evidence and both passed: gate benchmark 23/23 with 0 wrong blocks and 0 wrong allows, and a real commit (`fcc93b6`) blocked by `onto check --staged` on `gate/commit-gate` and fixed by re-certifying.
   Consequence: `tests/bench_agent_score.py` validates the schema and consistency of `docs/bench/agent_ab.json` and reports the A/B outcome (including whether the old threshold is met); it exits 0 on a valid file and no longer fails a build on the threshold.

2. **Milestone swap.** The human-interface milestone (Tauri + React + React Flow desktop app, formerly called M9) replaces M8 and releases as **v1.0.0**; the former standalone release milestone is absorbed (QSTATE.md with measured numbers, CHANGELOG 1.0.0, tag v1.0.0 only with the owner's go and green CI on that commit); v1.1.0 is no longer planned.

Entry 13 is not rewritten: the kill decision as it happened stays recorded there. This entry records the owner's amendment. The raw numbers, the score script and the limits are unchanged and stay in `docs/bench/`.
