---
title: Service restart runbook
owner: deploy-team
status: certified
anchors: src/deploy.py#restart_service, src/config.py#load_config
certified_anchors: src/deploy.py#restart_service=6b2685d39629, src/config.py#load_config=d1b2df3c3337
certified_body: 79fc73a4d41f
---
## Facts
- `restart_service` drains open connections for 30 seconds before stopping the service.
- Service configuration is read through `load_config` in `src/config.py`.
## Decisions
- Restarts drain connections before stopping the process.
## Invariants and traps
- Do not stop the service before the drain window finishes.
## Open questions
- None.
