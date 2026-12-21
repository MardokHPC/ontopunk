---
title: Retired host configuration
owner: deploy-team
status: certified
anchors: src/deploy.py#retired_host
certified_anchors: src/deploy.py#retired_host=6b2685d39629
certified_body: 56e69f1ce38c
---
## Facts
- The retired host listens on port 8080.
## Decisions
- The retired host is kept for archive reference only.
## Invariants and traps
- Do not route production traffic to port 8080.
## Open questions
- None.
