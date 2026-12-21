# 13 — M7: benchmarks, the gate on a real commit, and the kill decision

Date: 2026-12-21. State: M7 closed — the kill criterion failed; no v1.0 release.

M7 was the gate for the whole project: run the benchmarks, prove the dogfood loop on a real commit, and apply the kill criterion that was fixed before the runs.

## What was measured

- Gate benchmark — `python tests/bench_gate.py` (offline, real CLI): 23 seeded staged diffs from `examples/bench-repo/bench/gate_cases.json` applied to fresh temp repos — 13 anchor-touch (modify/delete/rename; expected block), 6 benign (non-anchor code, docs only, draft page anchor change; expected pass), 4 correct re-certifications (edit + `onto certify`; expected pass). `docs/bench/gate.json`: 23/23 matched, wrong blocks 0, wrong allows 0.
- Brief sizes — `python tests/bench_gate.py --brief`: 8 tasks, rendered chars 1250..3151, memory chars 351..1212, 0 truncated and 0 omitted at the 6000-char budget (`docs/bench/brief.json`).
- Agent A/B — manual, 8 tasks x 2 fresh sessions (same agent and model; arm A starts with the `onto brief --task "<prompt>"` output, arm B gets the same task text without a brief; arm B has full read access to the repository copy including `memory/`): **arm A 8/8, arm B 8/8**. Raw answers and scores in `docs/bench/agent_ab.json`; `python tests/bench_agent_score.py` exits 1: the threshold (arm A >= 7/8 and strictly better than arm B) is not met.

## The gate blocked a real commit

Deduplicating the git subprocess error handling in `ontopunk/core/gitscan.py` (a cleanup noted in the M5 review) touched a file anchored by `memory/gate/commit-gate.md`. With only the code staged, the gate refused the commit:

```
$ git add ontopunk/core/gitscan.py
$ python -m ontopunk check --staged
check failed (index)
violations:
  gate/commit-gate needs-review
    - anchor-changed ontopunk/core/gitscan.py#staged_changed_paths
onto: check failed: 1 violation(s), 0 lint error(s)
```

A brief asked for the same task named the page and the warning (`gate/commit-gate [certified, needs-review]` with `Warning: anchor-changed ontopunk/core/gitscan.py#staged_changed_paths`). After `python -m ontopunk certify gate/commit-gate` and staging the page, `check --staged` returned `check ok (index)` and the commit landed as `fcc93b6` (code + re-certified page).

![The gate blocks a commit on an anchor change, then passes after re-certification](screenshots/13-m7-gate-block.png)

## The kill decision

The kill criterion (fixed in the contract before the runs): if (a) the gate benchmark has one wrong block or missed block, (b) arm A is below 7/8 or not strictly better than arm B, or (c) no real commit is blocked by the gate on an anchor change and fixed in M7, then no v1.0 is released.

- (a) passed: 23/23, zero wrong blocks or allows.
- (c) passed: see above.
- (b) failed: arm A 8/8, arm B 8/8. The agent without the brief read the same facts from the repository copy's `memory/` pages and flagged stale, draft and needs-review pages itself, so the brief did not change accuracy on this fixture.

Therefore **no v1.0 release**: the negative result is recorded in README Limits, §0/§13 of the contract and this entry; the repository stays as a Q-PROTOKOL showcase and research note. Releasing a reduced 0.x would take a new explicit decision; M8 has not started, and M9 starts only after M8. Limits of the evidence: 8 tasks, one agent (`dev subagent`, `opencode-go/deepseek-v4.1-flash`), one fixture, one run per arm per task, no statistical claims.

## Verification

- `python -m unittest discover -s tests -p "test_*.py"`: 461 tests OK on Python 3.14.8 (161.5 s) and 3.10.11 (124.4 s).
- `python -m compileall -q ontopunk tests`: OK; `python tests/check_repo.py`: ok; `qp verify`: 0.
- Commits: `fcc93b6` gitscan cleanup + re-certified gate page; `232c5a5` bench scripts + gate results; `989c401` agent A/B result; `0f135ba` README + CHANGELOG.

![bench runs, test run, hygiene check and protocol verify after M7](screenshots/13-m7-bench.png)

Capture rendered from real command output; machine path replaced with `<repo>`.

## Limits

- CI workflow still never executed (no remote); Python 3.8 only statically guarded locally.
- The `test` job includes `tests/bench_agent_score.py`, which exits 1 on the committed A/B result: the honest signal of the failed kill rule.
- A/B is small-N evidence: 8 tasks, one agent, one fixture.
