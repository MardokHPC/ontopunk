# 04 — Contract v3: the human interface enters the plan (M9)

Date: 2026-12-20. State: still no code, no commits.

The owner accepted the agentic part of v2 and added one requirement: a human interface, and it must be a great one. It ships later as milestone M9, but the repository built now has to be interface-ready from day one. The contract was re-emitted in full as v3 (dated 2026-12-20, replacing v2 in the same local layer file, ignored and never tracked). The contract author wrote only that file; this entry records the change.

Note for the record: entry 03 says "Still no server/MCP". That sentence is superseded by this entry. Older showcase entries are never edited; v3 bounds the exception explicitly — the only process allowed is the on-demand, loopback-only interface server of M9: no daemon, no hosted backend, no MCP, no external network.

## What v3 changes

- Human interface as milestone M9, shipped in v1.1.0; the agent-facing product releases as v1.0.0 at M8 with the interface in the roadmap.
- Form: an ephemeral, loopback-only local web UI started by `onto ui` — standard-library `http.server` bound to 127.0.0.1 on an ephemeral port, a per-run token exchanged for an HTTP-only cookie, Origin/Host checks on every POST, a strict CSP with no external asset or font, stops on Ctrl-C. A Tkinter desktop GUI and a static HTML export are the recorded alternatives; the choice can still be swapped before M9.
- Interface-ready from M1: `ontopunk/core/` holds all logic, the single write path and versioned JSON envelopes (`"schema": "ontopunk.<name>/1"`); `ontopunk/cli/` is a thin front end; `ontopunk/ui/` is reserved for M9. Contract tests lock that CLI `--json` equals the service payload, and architecture tests forbid the core importing cli or ui.
- UI surface (M9 design): dashboard, domains and pages with state badges and reasons, anchor panel with the current diff or last commit, review queue with promote and discard forms, re-certify, demote and feedback, brief builder, search; no prose editor, no accounts, single user, local only. Design bar: design tokens, light and dark, contrast script, states labelled with text besides colour, keyboard-operable forms, empty and error states, narrow layout, visual sign-off by the owner.
- Cuts and prohibitions updated: "web UI" is no longer cut (M9); MCP, LLM, external services and hosted backends remain cut.
- Hours: MVP M0–M7 stays 44.25 h; M8 release 3 h; M9 interface 30 h; total 77.25 h. The M7 kill criterion is unchanged; a failed M9 does not block v1.0.

## Adversarial review

A real reviewer subagent (`reviewer`) reviewed the changed parts: the bet was re-labelled a packaging and workflow bet (Swimm plus a memory tool covers the same jobs; the evidence is vendor documentation, not tests); `brief` was made pure with a separate `record_brief` write path so a UI GET never records usage; the anchor symbol rule now resolves class methods and the CRLF wording contradiction was fixed; one required section was kept only because the checklist mandates it. Fixed in one iteration.
