# ontopunk page format

Project memory is tracked plain text under `memory/`. A page is one
`memory/<domain>/<slug>.md` file: a strict `---` header of single-line
`key: value` entries, then a Markdown body. Optional `memory/<domain>/_domain.md`
files describe a domain. Structural lint covers the format; code anchors and
content hashes are checked by freshness ([docs/freshness.md](freshness.md)).
Exact lint messages and payload shapes are in
[docs/contracts.md](contracts.md).

A page whose header has no `kind` key is an anchor page and keeps this format.
A page whose header has `kind` is a gnosis knowledge page (v0.3) with its own
header keys, links and evidence manifest, described in
[Knowledge pages (gnosis v0.3)](#knowledge-pages-gnosis-v03). Anchor-page
commands (`onto check`, `onto inbox`, `onto review`, `onto page`, certify and
revise) ignore knowledge pages; the anchor-page inbox count N is unchanged.

## Files and names

```text
memory/
  README.md                 # ignored by the tool (created by onto init)
  billing/
    _domain.md              # optional domain file: steward, optional scope, prose
    refunds.md              # page: id billing/refunds
```

- Domain and page names match `^[a-z0-9][a-z0-9-]*$`; a page id is
  `<domain>/<slug>`. Domains are the directories directly under `memory/` whose
  name matches the pattern, including empty ones (`onto init --domain NAME`
  creates `memory/NAME/`).
- Only `memory/<domain>/<slug>.md` with a valid domain and slug is a page.
  `memory/README.md`, `_*.md` other than `memory/<valid-domain>/_domain.md`
  (including a top-level `memory/_domain.md` and `memory/d/sub/_domain.md`),
  hidden files and directories (leading `.`), non-regular files and names not
  ending in `.md` (including uppercase `*.MD`) are ignored silently.
- A `.md` file with an invalid domain or page name, or at another path
  (`memory/top.md`, `memory/d/sub/p.md`), produces lint findings only. In
  particular `memory/<invalid-domain>/_domain.md` is not ignored: it reports
  `invalid domain name: <name>` at line 1.

## Header

Line 1 is exactly `---`, followed by `key: value` lines, a closing `---` line,
and the body. A header line matches `^([a-z_]+):(?:[ \t]+(.*))?$`: lowercase
key, colon, then whitespace and a value (trailing whitespace trimmed), or
nothing after the colon. Anything else is `invalid header line`.

| key | presence | value |
|---|---|---|
| `title` | required | non-empty single line |
| `owner` | required | role or team handle, non-empty single line; never personal data |
| `status` | required | `draft` or `certified` |
| `anchors` | required | comma-separated anchors (see below); may be empty on a draft |
| `sources` | optional | comma-separated free citations (repo path, `commit:<sha>`, URL); cited, not fetched, never validated against the network |
| `certified_anchors` | certified only | `<anchor>=<hash>` entries, exactly the anchors in order |
| `certified_body` | certified only | 12 lowercase hex body hash |
| `certified_commit` | optional, certified only | 7 to 40 lowercase hex of `HEAD` at certification; informational, never used by freshness |

Rules:

- Keys outside the table are `unknown key: <key>`. Duplicate keys keep the
  first entry and report `duplicate key: <key>` at the duplicate line.
- Scalar keys (`title`, `owner`, `status`, `certified_body`,
  `certified_commit`) must not be empty (`empty value for key: <key>`). List
  keys (`anchors`, `sources`, `certified_anchors`) split on `,` and trim each
  item; an empty item is `empty item in <key>`.
- `status` other than `draft` or `certified` is `invalid status: <value>`; the
  page is then treated as `draft` by freshness and reported as `draft`.
- A certified page requires `certified_anchors`, `certified_body` and at least
  one usable anchor. A draft page must not carry any `certified_*` key
  (`draft page must not carry <key>`) and requires a non-empty body
  (`draft page requires a non-empty body`).
- The three `certified_*` keys are written only by `onto certify`; never
  hand-edit them.
- Canonical header order written by `onto certify`: `title`, `owner`,
  `status`, `anchors`, optional `sources`, `certified_anchors`,
  `certified_body`, optional `certified_commit`.

### Domain file (`_domain.md`)

`memory/<domain>/_domain.md` has the same header syntax with keys `steward`
(required role or team handle) and `scope` (optional). Any other key, including
`status`, is `unknown key: <key>`. The body is free prose.

## Knowledge pages (gnosis v0.3)

A page with `kind` in its header is a gnosis knowledge page, written by
`gnosis_write.write_knowledge_page` and verified by `onto knowledge state`.
The strict header grammar is shared; the keys are:

| key | presence | value |
|---|---|---|
| `title` | required | non-empty single line |
| `kind` | required | `concept`, `claim`, `argument`, `issue`, `decision` or `structure-note` |
| `id` | required | `kp:<kind>:<domain>:<local>`; each segment matches `^[a-z][a-z0-9-]*$` and the kind segment equals `kind` |
| `vocab` | required | `1` |

`kind`, `id` and `vocab` are forbidden on anchor pages (an anchor page with
`id` or `vocab` is a lint `unknown key`). A knowledge page has a non-empty
body and may carry the reserved `## Links` section with one link per line:

```markdown
## Links
- derived_from kp:claim:demo:base | optional note
```

The ten relations are `about`, `supports`, `objects_to`, `answers`,
`contradicts`, `derived_from`, `quotes`, `broader`, `part_of` and `supersedes`;
allowed source/target kinds and acyclicity rules are validated by the gnosis
verifier. `supports` is corroboration and `quotes` is a reference, never a
proof edge; `derived_from`, vocabulary `citation` and `defeasible-from` rules
form proof arguments (`spec/gnosis.md` section 3 and 6).

A knowledge page may have a sibling tracked directory
`memory/<domain>/<slug>.evidence/` containing `manifest.json` and its files.
The canonical manifest has `format: 1`, `items` (`name`, `file`, `media`,
`bytes`, `sha256`) and `annotations` (id, evidence name, motivation and a
W3C-style `TextQuoteSelector` or `FragmentSelector`). Sealed objects live under
`memory/.gnosis/objects/sha256/` and the append-only signed event log is
`memory/.gnosis/events.jsonl`; the full rules are in
[spec/gnosis.md](../spec/gnosis.md) and the JSON shapes in
[docs/contracts.md](contracts.md).

## Anchors

An anchor is a repo-relative POSIX path with an optional symbol:

```text
src/refunds.py
src/refunds.py#RefundLedger.apply
```

- Path: non-empty, no leading `/`, no `\`, no `:`, no control characters, no
  empty segment (`//` or trailing `/`), no `.` or `..` segment. `#` separates
  the symbol from the path; a second `#` is an invalid symbol.
- Symbol: `Name` or `Outer.inner` — an ASCII identifier, optionally one dot and
  a second identifier (`^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)?$`).
- Anchors are unique within a page (`duplicate anchor: <item>`). Invalid syntax
  is `invalid anchor: <item> (<reason>)` with `<reason>` one of `empty path`,
  `leading slash`, `backslash`, `colon in path`, `control character`,
  `empty path segment`, `dot segment`, `empty symbol`, `invalid symbol`.
- There are no line ranges, globs or automatic anchor extraction: a human
  writes the anchors line.

Anchor existence, symbol resolution and hash comparison are **freshness**, not
lint: a missing path or symbol makes a certified page `stale`, and an anchor
whose bytes changed makes it `needs-review`. Malformed anchor syntax is ignored
by freshness and reported by lint, which makes `onto check` fail regardless.

## Body and sections (recommended)

Certified pages are documented with the four `##` headings once each, in this
order:

```markdown
## Facts
## Decisions
## Invariants and traps
## Open questions
```

Heading lines are exactly `## <name>` (trailing whitespace ignored). A section
may be blank or contain `None.`. The four sections are **recommended, not
linted**: missing, duplicated or out-of-order headings produce no lint
findings. Draft pages need a non-empty body and have no heading requirements.

`onto page` and `ontopunk.page/1` split the body into sections: each canonical
heading starts a section with its `name` and `heading`; non-blank lines before
the first heading form a preamble section with `name` and `heading` null; blank
lines are skipped; every line keeps its absolute 1-based file line number and
is right-stripped. Citations in briefs and page detail use
`memory/<domain>/<slug>.md:<line>`.

## Lint (structure only)

Lint checks paths and names, header grammar, keys and status, anchor syntax,
stamp formats, draft and certified requirements and `_domain.md` headers. The
four body sections are not linted. The exact message list lives in
[docs/contracts.md](contracts.md); text output renders each finding as
`path:line: message` and findings are sorted by `(path, line, message)`. Lint
never checks anchor existence, symbol resolution or hashes.

## States and hashing

A page's state is computed against the working tree:

- `draft`: `status` is not exactly `certified`. No stamps are expected.
- `stale`: certified, and at least one anchor path or symbol is missing.
- `needs-review`: certified, every anchor resolves, and an anchor hash or the
  body hash differs from its stamp.
- `fresh`: certified, every anchor resolves and every hash matches.

Hashes are the first 12 lowercase hex of sha256 over bytes with every `\r\n`
replaced by `\n`: the anchor hash covers the anchor file bytes, the body hash
covers the page bytes after the closing `---` line. `stale` wins over
`needs-review`. Re-certifying regenerates every stamp from working-tree bytes;
editing the `anchors` line and running `onto certify <page>` also re-stamps the
page. `onto certify <page> --draft` removes the stamps and demotes the page.
Details and reasons: [docs/freshness.md](freshness.md).

## Certification flow

The human-gated loop:

```text
onto note --domain D --anchor A  ->  local candidate (unverified)
onto learn                       ->  snippet candidates (unverified)
onto inbox                       ->  proposals + needs-review/stale + draft pages, count N
onto certify <id>                ->  new tracked page, certified and stamped (or --draft)
onto certify <page>              ->  re-stamp an existing page after review
onto revise <target>             ->  edit fields/body and certify in one step
onto certify <page> --draft      ->  demote a page to draft (stamps removed)
onto discard <id>                ->  dismiss a candidate proposal permanently
```

### Candidate to new page

`onto certify <candidate-id> [--owner ROLE] [--domain D] [--page SLUG]
[--title T] [--anchors A,...] [--draft] [--json]`

- A target containing `/` or ending in `.md` is a page target; anything else is
  a candidate id.
- Defaults: the domain comes from `--domain`, else the candidate record, else
  exit 2; the owner comes from `--owner`, else the domain steward in
  `memory/<domain>/_domain.md`, else exit 2; the slug defaults to the candidate
  id; the title defaults to the first six whitespace-separated words of the
  normalized text, truncated to 60 characters; anchors come from `--anchors`
  else the candidate's stored anchors (missing anchors for a certified page
  exit 2; draft pages may have none).
- `--anchors` (comma-separated) overrides the candidate's stored anchors.
- The page body is `## Facts` with one bullet `- <text> (<source label>)`,
  followed by `## Decisions`, `## Invariants and traps` and
  `## Open questions` each containing `None.`. The source label is the note's
  `sources` joined by `, `, else `commit <created_commit>`, else `uncommitted`;
  for a snippet it is the snippet's `source_ref`.
- Certified by default: every anchor path and symbol must resolve on the
  working tree (exit 1, nothing written, otherwise). Draft (`--draft`): stamps
  are omitted and anchors are optional and unresolved.
- The target `memory/<domain>/<slug>.md` must not exist (exit 1 `page already
  exists: ...`). The page is written atomically, then the candidate is recorded
  in `.onto/decisions.json` as promoted; if that write fails the new page is
  removed best-effort.
- The candidate record itself is never modified.

### Edit and certify (`onto revise`)

`onto revise <candidate-id|page-target> [--owner ROLE] [--domain D]
[--page SLUG] [--title T] [--anchors A,...] [--text TEXT | --body-file PATH]
[--draft] [--json]` edits fields and body then certifies (or creates/keeps a
draft) in one atomic service call; `--body-file -` reads UTF-8 from stdin.
Candidate targets follow the same defaults as `certify`; page targets edit
`--owner`, `--title`, `--anchors` and/or body and re-certify. An empty body and
invalid structure/anchors exit 1 with nothing written; unresolvable candidate
defaults, unknown targets and unreadable/non-UTF-8 body files exit 2.
`ontopunk.revise/1` is documented in [docs/contracts.md](contracts.md).

### Re-certify or demote an existing page

`onto certify <domain>/<slug>` (or `memory/<domain>/<slug>.md`) validates the
page structure and anchors, computes fresh hashes from working-tree bytes, sets
`status: certified`, and rewrites the canonical header with
`certified_anchors`, `certified_body` and (when `HEAD` exists at the repository
top level) `certified_commit`. The body bytes are kept unchanged after CRLF to
LF normalization. `--owner` replaces the owner. Stamp findings from an earlier
certification are regenerated, so a page whose anchors line was edited can be
re-certified once the anchors resolve.

`onto certify <page> --draft` demotes the page: `status: draft`, no
`certified_*` keys, anchors and body kept, owner and title kept. A draft page
appears under "New pages" in the inbox and is never protected or blocked by
anything.

### Payloads and errors

`ontopunk.certify/1`, `ontopunk.note/1`, `ontopunk.discard/1`,
`ontopunk.inbox/1`, `ontopunk.revise/1` and the error mapping are documented in
[docs/contracts.md](contracts.md). Writes go through a sibling `.tmp` file and
`os.replace`; validation failures happen before any file is touched. Exit
codes: 0 success, 1 validation failure or existing page target, 2 cannot judge
(usage, unknown target, missing `memory/`, corrupt local state, IO failure).
Freshness is informational; ontopunk has no commit gate, hook or delegate.
