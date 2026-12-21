---
title: Legacy importer limits
owner: ingest-team
status: certified
anchors: src/legacy_import.py#run
certified_anchors: src/legacy_import.py#run=8b96575a2039
certified_body: 90bfd837c65d
---
## Facts
- The legacy importer accepted files of up to 500 rows per file.
## Decisions
- Legacy files were processed one file at a time.
## Invariants and traps
- Legacy imports were not split into batches.
## Open questions
- None.
