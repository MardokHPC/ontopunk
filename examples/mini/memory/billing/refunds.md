---
title: Refund lifecycle
owner: billing-team
status: certified
anchors: src/refunds.py#RefundLedger.apply, src/refunds.py#retry_delay
sources: src/refunds.py
certified_anchors: src/refunds.py#RefundLedger.apply=a7b37baf02e5, src/refunds.py#retry_delay=a7b37baf02e5
certified_body: 08a36d2d3df2
---
## Facts
- Refunds are posted through `RefundLedger.apply`; the ledger is the source of truth.
- Retries wait through `retry_delay`, capped at 60 seconds per attempt.
## Decisions
- A refund is posted exactly once per refund id.
## Invariants and traps
- `RefundLedger.apply` must stay safe to call twice with the same refund id.
## Open questions
- Whether refunds older than 180 days need manual approval (owner: finance).
