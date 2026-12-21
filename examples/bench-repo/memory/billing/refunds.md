---
title: Refund posting rules
owner: billing-team
status: certified
anchors: src/ledger.py#Ledger.post, src/config.py#load_config
certified_anchors: src/ledger.py#Ledger.post=c177b39dc5c8, src/config.py#load_config=d1b2df3c3337
certified_body: dbd7fa4bcf95
---
## Facts
- A refund id is posted as one ledger entry; repeating the same refund id is a no-op.
- Refund retries wait with exponential backoff capped at 60 seconds.
- Default retry limits are declared in `src/config.py`.
## Decisions
- Retry delays double per attempt until the 60 second cap.
## Invariants and traps
- Posting the same refund id twice must never create a second ledger entry.
## Open questions
- None.
