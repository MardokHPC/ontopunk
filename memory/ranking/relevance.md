---
title: Ranking and brief assembly
owner: ranking-team
status: certified
anchors: ontopunk/core/ranking.py#result_key, ontopunk/core/brief.py#build_brief, ontopunk/core/service.py#search
sources: docs/contracts.md
certified_anchors: ontopunk/core/ranking.py#result_key=d3fbff7be957, ontopunk/core/brief.py#build_brief=3b446e30d8c6, ontopunk/core/service.py#search=28133c5600b0
certified_body: 1567a8fc49d4
certified_commit: c33a3b2
---
## Facts
- The tokenizer lowercases text, splits on non-alphanumeric runs, keeps tokens of length 2 or more and drops fixed English stopwords; there is no stemming.
- Pages score +20 when the query contains the title or `<domain>/<slug>` phrase, +10 per title/domain/slug token, +4 per body token and +2 per anchor path token; notes get +6 per matching token and one +10 `note_reference` bonus when attached to a matched page or domain, while snippets never get the reference bonus.
- The result key is `(relevance desc, tier desc, freshness desc, helpful_net desc, included desc, id asc)`; brief processes ranked pages before candidates and enforces `max_chars` with `[truncated]` and omitted entries.
## Decisions
- Certified pages have tier 2, other pages tier 1 and candidates tier 0; brief caps learned candidates at five and excludes stale snippets, while search keeps stale snippets with freshness 0.
- Usage and feedback counters only break ties inside the same relevance, tier and freshness.
## Invariants and traps
- `brief(...)` is pure and never writes usage; `record_brief` is the only writer of the `included` counter.
- Without a task every modeled page and every fresh pending candidate is eligible at relevance 0; pages precede candidates by tier.
## Open questions
- None.
