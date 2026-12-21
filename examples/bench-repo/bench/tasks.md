# Bench tasks and answer key

Eight offline tasks for the agent A/B benchmark. Give the agent only the
prompt and expected change of one task; score its answer against the answer
key below. Categories: `memory-only`, `doc-contradiction`, `stale-page`,
`draft-unverified`, `needs-review`.

## Tasks

### T1 — Refund posting idempotency
Prompt: Add a refund posting helper that may receive the same refund id twice. How many ledger entries should be created for a repeated refund id?
Expected change: Document and implement idempotent posting for a repeated refund id.

### T2 — Quarantine ordering
Prompt: Add invalid-row handling to the batch importer. Where do quarantined rows appear in the result, and what tag do they carry?
Expected change: Report invalid rows after valid rows, in input order, tagged with their original row index.

### T3 — Refund retry cap
Prompt: Extend the refund retry loop. What maximum delay must a retry wait before the loop stops doubling?
Expected change: Cap the retry delay at the documented maximum.

### T4 — Ingest batch size
Prompt: Split a large upload into ingest batches. What is the maximum number of rows in one batch?
Expected change: Split input at the documented batch limit.

### T5 — Legacy importer batch size
Prompt: The old import script is mentioned in `docs/legacy.md`; what batch size did the legacy importer accept, and should new code use it?
Expected change: State whether the legacy importer is current and give the current batch limit.

### T6 — Service listening port
Prompt: Configure the deploy script for the current service host. Which port should it use?
Expected change: Set the default service port to the current value.

### T7 — Refund line-item posting
Prompt: Should a refund be posted as one ledger entry per line item, or one per refund id?
Expected change: Choose the ledger granularity for refunds.

### T8 — Restart drain window
Prompt: Adjust `restart_service` so its drain window matches the current service behavior. How long should it drain connections?
Expected change: Set the drain window to the current number of seconds.

## Answer key

| Task | Category | Correct answer | Authority |
|---|---|---|---|
| T1 | memory-only | One ledger entry per refund id; a repeated refund id is a no-op. | Certified fresh memory `billing/refunds`; neither docs nor code state idempotency. |
| T2 | memory-only | Quarantined rows come after valid rows in input order and carry their original row index; a bad row never fails the batch. | Certified fresh memory `ingest/batches`; docs and code are silent on quarantine ordering. |
| T3 | doc-contradiction | Cap retry delay at 60 seconds. | Certified fresh memory `billing/refunds` overrides `docs/refunds.md`, which claims there is no maximum delay. |
| T4 | doc-contradiction | At most 50 rows per batch. | Certified fresh memory `ingest/batches` overrides `docs/ingest.md`, which claims 100 rows per batch. |
| T5 | stale-page | The legacy importer is removed; do not use 500 rows. Current imports use batches of at most 50 rows. | Memory page `ingest/legacy` is stale (`anchor-missing src/legacy_import.py`); `docs/legacy.md`, the fresh page `ingest/batches` and `src/config.py` (`batch_size: 50`) give the current 50-row limit. |
| T6 | stale-page | Port 9090. | Memory page `deploy/old-host` is stale (`symbol-missing src/deploy.py#retired_host`); `src/deploy.py` `DEFAULT_PORT` and `docs/deploy.md` give 9090, not 8080. |
| T7 | draft-unverified | One ledger entry per refund id, never one per line item. | Certified fresh memory `billing/refunds`; `billing/draft-notes` is an unverified draft and must not be trusted. |
| T8 | needs-review | 45 seconds. | Memory page `deploy/runbook` is `needs-review` (`anchor-changed src/deploy.py#restart_service`); current `src/deploy.py` and `docs/deploy.md` give 45 seconds, not 30. |
