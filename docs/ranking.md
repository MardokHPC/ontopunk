# ontopunk ranking, brief and feedback

`onto search` and `onto brief` rank tracked pages and local candidates with a
deterministic, offline scorer: no embeddings, no model, no network. The same
ranking drives tie-breakers from local feedback. `brief(...)` is pure; only
`record_brief` writes the `included` counter. Full payload shapes are in
[docs/contracts.md](contracts.md); the learned layer is
[docs/learn.md](learn.md).

## Tokenizer

- Lowercase the text and split on runs of non-alphanumeric characters (Unicode
  letters and digits; `_` splits).
- Keep tokens of length 2 or more and drop a fixed English stopword list in
  `ontopunk/core/ranking.py` (`STOPWORDS`).
- No stemming (`refund` and `refunds` are different tokens) and no synonyms.
- The distinct query tokens are the sorted unique tokens of the task or query.
- The normalized query phrase is lowercase, whitespace collapsed, trimmed.
  Phrase matching is a case-insensitive substring match with alphanumeric token
  boundaries on both sides.

## Relevance

Every item carries six integer components `{"phrase", "title", "body",
"anchors", "tokens", "note_reference"}` (zeros where not applicable); `score`
is their sum.

### Pages

- `+20` (`phrase`) when the normalized query contains the page's normalized
  `title` (when non-empty) or its normalized `<domain>/<slug>` as a whole
  phrase.
- Per distinct query token: `+10` (`title`) when the token is in the tokens of
  title + domain + slug; `+4` (`body`) when it is in the tokens of the body;
  `+2` (`anchors`) when it is in the tokens of any anchor path (symbols are not
  scored). Bonuses add when a token matches several places.

### Candidates

- Per distinct query token: `+6` (`tokens`) when the token is in the tokens of
  the note text, or for a snippet in the tokens of `text`, `term` or
  `source_path`.
- `+10` (`note_reference`), once, for a **note** (never a snippet) when its
  `page` field equals a matched page id or its `domain` field equals the domain
  of a matched page. Matched pages are the pages with page relevance > 0 for
  the same query under the same filters (domain, and the search `--status`
  filter when given), computed from pages independent of `--kind`. No bonus is
  granted when the referenced page or domain does not exist or does not match,
  or when no page matched; without a task or query the matched set is empty.
  The note domain is its `domain` field, else the domain segment of `page`.

Because relevance sorts first, a note attached to a matched page can rank
above that page in `onto search`; in `onto brief` modeled pages still render
before candidates.

## Result key and tiers

- **Tier**: certified page 2; any other page (draft or invalid status) 1;
  candidate 0.
- **Freshness**: page `fresh` 2, page `draft`/`needs-review` 1, page `stale` 0;
  candidate fresh (a note, or a snippet with `source_kind == "commit"` or a
  matching `source_sha256`) 2, stale snippet 0.
- **Usage terms**: `helpful_net = helpful - unhelpful` and `included` from
  `.onto/usage.json` for the item's id (0 when absent).
- **Result key**: `(relevance desc, tier desc, freshness desc, helpful_net
  desc, included desc, id asc)`.

Feedback and usage only break ties inside the same relevance, tier and
freshness: they never lift a draft above a certified page or a candidate above
a page.

Relevance 0 is excluded when a task or query is given. Without a task, every
page in scope is eligible for `onto brief` with relevance 0, and candidates
with relevance 0 are eligible too. `onto search` always has a query.

### Search

`onto search <query> [--domain D] [--status S] [--kind page|candidate]
[--limit N] [--json]` ranks pages and pending candidates with relevance > 0 and
returns the top `limit` results (default 20); `counts` holds the pre-limit
match counts.

- `--domain D` keeps pages in domain `D` and candidates whose note domain is
  `D`; snippets have no domain and are excluded by a domain filter.
- `--status` filters the result `status` field, not the freshness state:
  `certified` and `draft` match pages by raw header status, `pending` matches
  pending candidates only. Promoted and dismissed candidates are never
  returned; stale snippets may appear with state `stale` and freshness 0.
- `--kind` is `page` or `candidate`.
- `ontopunk.search/1` results carry `score`, `components`, `tier`,
  `freshness`, `helpful_net`, `included`, `reasons` and `unverified`; the
  payload shape is in [docs/contracts.md](contracts.md).

## Brief assembly

`onto brief [--task T] [--domain D] [--max-chars N] [--json] [--no-usage]`

### Selection

- Scope: pages in domain `D` when a domain filter is given (else all domains);
  candidates are usable pending candidate views in that domain (snippets have
  no domain and are excluded by a domain filter).
- Pages: all in scope, except when a task is given only pages with relevance
  > 0; ranked by the result key. Certified pages render under
  `## Certified memory`; other pages under `## Draft memory (not certified)`;
  budget selection and the `items` array use the combined page rank order.
- Candidates: status `pending`, freshness 2 (stale snippets, promoted and
  dismissed candidates are excluded), relevance > 0 when a task is given, and
  text not equal (after whitespace collapse) to the text of any `- ` bullet
  line in any page in scope; ranked by the result key; at most 5 kept.
- `counts` describes the scope before relevance, duplicates or the candidate
  cap: `pages`, `certified` (fresh + needs-review + stale), `draft`,
  `needs_review`, `stale`, `candidates` (pending usable candidates).

### Markdown shape

UTF-8 LF with a trailing newline:

```text
# ontopunk brief

Task: <normalized task or (none)>
Memory: <pages> pages (<certified> certified, <draft> draft, <needs-review> needs-review, <stale> stale), <candidates> pending candidates

## Certified memory
<page blocks separated by a blank line, or (none)>

## Draft memory (not certified)
<page blocks or (none)>

## Learned candidates (unverified)
<candidate lines or (none)>

## Omitted (budget)
<- <id> [<state>] lines or (none)>
```

A page block:

```text
### <id> — <title> [<status or -, <state>]
Owner: <owner or -> | Anchors: <comma-joined anchors or none>
Warning: <reasons joined by "; ">            (only needs-review/stale with reasons)
<each non-blank body line, right-stripped>
Source: memory/<domain>/<slug>.md:<line>
```

The `Source:` line follows every non-blank body line (including `##` heading
lines), using the absolute 1-based file line. `title` falls back to the page
id when null. A candidate line is `- [<id>] <text> (<source>)`, where
`<source>` is `commit <sha>` or `uncommitted` for notes and `source_ref` for
snippets.

### Budget and truncation

`max_chars` defaults to 6000. The header (title line, Task, Memory counts
line) and every section heading are always emitted; empty sections show
`(none)`.

1. Every item starts in the document as its omitted line
   `- <id> [<state>]` under `## Omitted (budget)`. The all-omitted document is
   the initial rendered state, and omitted lines always count toward the
   budget.
2. Items are visited once in rank order (pages, then candidates). If replacing
   the item's omitted line with its full block keeps the rendered document at
   or below `max_chars`, the item is included in full.
3. Otherwise, if the item's alone-document (header, section headings, this
   item's full block, no omitted lines) already exceeds `max_chars`, the item
   is oversized: the largest prefix of its block lines that keeps the document
   within budget when followed by a `[truncated]` line is included with
   `truncated: true` (at least one line). A candidate block is one line and
   cannot be shortened, so an oversized candidate stays omitted.
4. Otherwise the item stays omitted; a later, smaller item can still fit
   (first-fit in rank order).

The final Markdown is at most `max_chars` whenever the baseline header,
section headings and all omitted lines fit; if that fixed baseline alone
exceeds `max_chars`, the header, counts line, headings and omitted lines are
still emitted. The header and counts line are never dropped.

In `ontopunk.brief/1`, `items` holds the included items (pages in page rank
order, then candidates in candidate rank order), including truncated ones with
`truncated: true`; `omitted` is `{"id": <id>, "reason": "budget"}` in item rank
order. Items excluded for relevance 0, duplicate text, staleness, decision
status or the 5-candidate cap appear in neither list. `body` and `citations`
always describe the whole page, independent of budget truncation; `citations`
lists one `memory/<domain>/<slug>.md:<line>` per non-blank body line.

### CLI behaviour

- Text mode prints `markdown`; `--json` prints `ontopunk.brief/1`.
- Unless `--no-usage` is given, the CLI calls `record_brief(root, ids)` with
  the ids of `payload.items` (even when memory has lint errors). Write
  failures and corrupt usage reads become `onto: warning: ...` lines on stderr
  and keep exit 0.
- Exit 1 means `lint_errors > 0` (structural lint findings anywhere in
  `memory/`): the payload or Markdown is still printed and stderr gets
  `onto: brief: <N> lint error(s) in memory (run onto check)`.
- Exit 2 means cannot judge (missing `memory/`, invalid `--task`, `--domain`
  or `--max-chars`).
- `--domain D` restricts the brief to one domain.

## Feedback and usage

`.onto/usage.json` is local state (never tracked):

```json
{"format": 1, "counts": {"<id>": {"included": 0, "helpful": 0, "unhelpful": 0}}}
```

- Counters are per page id or candidate id: `included` counts brief inclusions,
  `helpful` and `unhelpful` come from `onto feedback`.
- `record_brief(root, ids)` is the only writer of `included`: ids are sorted
  and deduplicated, empty ids performs no write, and each id gets `included`
  +1. It is called by `onto brief` (unless `--no-usage`) and, from M9, only by
  the app's explicit "mark used" action.
- `onto feedback <target> helpful|unhelpful` increments `helpful` or
  `unhelpful` for an existing page id or candidate id; an unknown target exits
  2.
- Reads are tolerant: a missing file is empty with no warning; a corrupt or
  unreadable file is treated as empty with a warning (`corrupt
  .onto/usage.json: treated as empty` or `cannot read .onto/usage.json:
  <reason>`). Write failures are reported as a warning with `written: false`
  and keep exit 0, never raise.
- The canonical write sorts ids, writes all three counters per entry as one
  JSON line plus newline through the atomic writer.

Feedback and use are tie-breakers only (see Result key). `included` counts
what was printed in a brief and `feedback` what a human reported; nothing
observes whether an agent actually used a page.

## Agent ritual

At task start:

```bash
onto brief --task "what you are about to do"
```

Treat certified fresh lines as the project's memory; `needs-review` and
`stale` items stay visible with a warning line. At task end:

```bash
onto note "what you learned that the code does not say" --domain D --anchor path#symbol
onto feedback <page-id> helpful
```

`onto note` appends a candidate to `.onto/notes.jsonl`; `onto learn` extracts
snippet candidates; only a human `onto certify` turns either into a tracked
page ([docs/format.md](format.md)).
