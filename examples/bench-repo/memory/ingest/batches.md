---
title: Batch parsing rules
owner: ingest-team
status: certified
anchors: src/ingest.py#parse_batch, src/config.py#load_config
certified_anchors: src/ingest.py#parse_batch=d7d926d55424, src/config.py#load_config=d1b2df3c3337
certified_body: 9796cf2b793f
---
## Facts
- A batch holds at most 50 rows; larger inputs are split into batches of at most 50 rows.
- Invalid rows are quarantined in input order after valid rows, each tagged with its original row index; a bad row never fails the batch.
- Default batch size is declared in `src/config.py`.
## Decisions
- Quarantined rows are reported after valid rows in input order.
## Invariants and traps
- A batch of 51 rows must be split instead of processed as one call.
## Open questions
- None.
