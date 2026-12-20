# ontopunk contracts (M1–M2)

This file is the source of truth for the current Python service API and JSON
payloads (M1 read/check plus M2 write loop). The M9 desktop app consumes the
same `--json` envelopes through the CLI; read models and write commands share
these shapes.

## Versioning

Every JSON document has a top-level `"schema": "ontopunk.<name>/1"` string
built by one function in `ontopunk/core/jsonfmt.py`. Within major version `1`
fields may be added; removing, renaming, retyping or changing the meaning of a
field requires a new major (`ontopunk.<name>/2`) and updated contract tests
(`tests/test_contracts.py`). Payloads are JSON objects serialized with
`ensure_ascii=True`, two-space indentation and a trailing newline.

Schemas defined so far: `ontopunk.review/1`, `ontopunk.domains/1`,
`ontopunk.domain/1`, `ontopunk.check/1`, `ontopunk.note/1`,
`ontopunk.certify/1`, `ontopunk.discard/1`, `ontopunk.error/1`.

## Exit codes and streams (CLI)

| exit | meaning |
|---|---|
| 0 | success; check passed |
| 1 | violation: check failed (lint findings or certified page in `needs-review`/`stale`), or a write validation failure or existing page target |
| 2 | cannot judge: usage error, unknown command or option, missing `memory/`, unknown domain/candidate/page, invalid input, corrupt local state, IO failure, reserved `onto ui` |

- Data goes to stdout; diagnostics go to stderr. Every non-zero exit writes a
  reason line to stderr (`onto: <message>` or a check summary).
- `--json` exists on `domain`, `review`, `check`, `note`, `certify` and
  `discard` (not on `init` or `ui`; passing it there is an unknown option,
  exit 2).
- With `--json`, stdout is exactly one JSON object plus newline. For exit 0 and
  for `check` exit 1 this is the command's payload (`ontopunk.check/1` with
  `"ok": false` on exit 1). When a service function raises `OntoError`, stdout
  is an `ontopunk.error/1` envelope (category `"violation"` for exit 1,
  `"cannot-judge"` for exit 2) and stderr carries the message.
- Text mode prints the same data as human-readable lines to stdout; on errors
  stdout is empty and stderr carries the reason.
- Commands so far: `onto init [--domain NAME]`, `onto domain [list | show NAME]
  [--json]`, `onto review [--json]`, `onto check [--json]`, `onto note "<text>"
  [--domain D] [--page P] [--anchor A]... [--source S]... [--json]`, `onto
  certify <target> [--owner ROLE] [--domain D] [--page SLUG] [--title T]
  [--anchors A,...] [--draft] [--json]`, `onto discard <candidate-id>
  [--json]`, reserved `onto ui [--repo PATH]`. `onto domain` without a
  subcommand is `list`; `--json` may appear before or after `list`/`show`.
  Later-milestone commands (`brief`, `search`, `feedback`, `learn`, `page`,
  `candidates`, `graph`) are not defined yet and exit 2 as unknown commands.
  `onto check --staged` is M5: the flag is an unknown option and exits 2.
- `onto ui` always exits 2 with stderr `onto: ui is available from M9` until M9.

### `onto certify` target routing

A target containing `/` or ending in `.md` is a **page target**; anything else
is a **candidate id**.

- Page target: accepted forms are `<domain>/<slug>` and
  `memory/<domain>/<slug>.md` (leading/trailing whitespace trimmed). With
  `--draft` the command calls `demote_page`; otherwise it calls `certify_page`
  with optional `--owner`. Combining a page target with `--domain`, `--page`,
  `--title` or `--anchors` exits 2 with `--domain, --page, --title and
  --anchors apply to candidate targets only`; combining `--draft` with
  `--owner` exits 2 with `--owner cannot be combined with --draft on a page
  target`.
- Candidate id: calls `certify_candidate`. `--owner` is required; `--anchors`
  is a comma-separated list split on `,` and trimmed (empty items are invalid
  anchors, exit 2). Without `--anchors` the candidate's own anchors are used.
  `--draft` creates a draft page.

## Service functions

Public surface: `ontopunk.core` re-exports `OntoError` and the service
functions below; `ontopunk.core.jsonfmt` exposes one builder function per
envelope. All service code is in `ontopunk/core/`; it never prints, never
parses argv, never calls `sys.exit`, and it is the only write path. The CLI
(`ontopunk.cli`) only parses arguments, calls the service and renders. `root`
is the repository directory (any absolute or relative path).

`OntoError(category, message, exit_code)` carries `category` `"violation"`
(exit 1) or `"cannot-judge"` (exit 2), a human-readable `message` and the
matching `exit_code`.

### `init(root, domain=None) -> dict`

Writes: creates `memory/`, `memory/README.md` (only if absent), `.onto/`, and
with `domain` also `memory/<domain>/`. Appends `.onto/` to `<root>/.gitignore`
when missing (creating the file when absent); never touches `.git/info/exclude`
or any git metadata. Idempotent: existing directories and `memory/README.md`
are left unchanged; a `.gitignore` line equal to `.onto/`, `.onto`, `/.onto/`
or `/.onto` counts as already ignored (a leading UTF-8 BOM on `.gitignore` is
ignored when matching). Returns plain data (no envelope, because
`init` has no `--json`):

| field | type | meaning |
|---|---|---|
| `created` | array of string | paths created, relative POSIX, directories end with `/`, in order `memory/`, `memory/README.md`, `.onto/`, `memory/<domain>/` |
| `existing` | array of string | same path labels that already existed |
| `gitignore` | string | `"created"`, `"updated"` or `"unchanged"` |
| `domain` | string or null | the `domain` argument, or null |

Raises `OntoError("cannot-judge", ..., 2)` for an invalid domain name
(`^[a-z0-9][a-z0-9-]*$`), a missing root directory, or IO failure. It never
raises exit 1.

### `review(root) -> dict` (schema `ontopunk.review/1`)

Read-only; returns the dashboard payload. Raises `OntoError("cannot-judge",
..., 2)` when `root` or `memory/` is missing or unreadable. Lint findings and
stale pages do not make it fail: it still exits 0 at the CLI.

### `domain_list(root) -> dict` (schema `ontopunk.domains/1`)

Read-only; lists domains found as directories directly under `memory/` whose
name matches `^[a-z0-9][a-z0-9-]*$` (including empty directories such as the
one created by `onto init --domain NAME`). Raises `OntoError("cannot-judge",
..., 2)` when `root`/`memory/` is missing or unreadable.

### `domain_detail(root, name) -> dict` (schema `ontopunk.domain/1`)

Read-only; one domain and its pages. Unknown or invalid domain names raise
`OntoError("cannot-judge", "unknown domain: <name>", 2)`.

### `check(root, staged=False) -> dict` (schema `ontopunk.check/1`)

Read-only; full working-tree check. `staged` is accepted for forward
compatibility only: `staged=True` raises `OntoError("cannot-judge", "onto check
--staged is available from M5", 2)`. Missing `memory/` raises `OntoError(
"cannot-judge", "memory/ not found (run onto init)", 2)`. Lint findings or a
certified page in `needs-review`/`stale` are reported in the payload with
`"ok": false` (CLI exit 1), not raised as `OntoError`.

### `note(root, text, domain=None, page=None, anchors=(), sources=()) -> dict` (schema `ontopunk.note/1`)

Write; requires `memory/` (exit 2 when missing). Steps:

1. Normalize `text` by collapsing every whitespace run to one space and
   trimming (`" ".join(text.split())`); it must then be 1..1000 characters and
   contain no control characters (no code point below 0x20 or 0x7f left after
   collapsing), else `OntoError("cannot-judge", ..., 2)` with `note text must
   be 1..1000 characters after whitespace normalization` or `note text must
   not contain control characters`.
2. Validate inputs (all invalid input exits 2, nothing written):
   - `domain` must match `^[a-z0-9][a-z0-9-]*$`.
   - `page`: either `<domain>/<slug>` or a bare `<slug>` with `domain` given;
     the result is stored as `<domain>/<slug>`. When `domain` is omitted and
     `page` carries a domain, that domain becomes the note's `domain`; when
     both are given the page domain must equal `domain`.
   - each anchor (after trimming) must be a valid anchor string (see States and
     reasons) and must not contain `,`; duplicates are dropped keeping the
     first occurrence.
   - each source (after trimming) must be non-empty, contain no `,` and no
     control characters or newlines; duplicates are dropped keeping the first
     occurrence.
3. Read `HEAD` (read-only git via `ontopunk/core/gitscan.py`): the full 40-hex
   SHA only when `root` is itself the repository top level (`git rev-parse
   --show-toplevel` resolves to `root`); null when the folder is not a git
   repository, is a subdirectory of one, has no commits, or git is
   unavailable.
4. `id` = first 12 lowercase hex of
   `sha256("note\0" + (created_commit or "-") + "\0" + normalized_text)`.
5. Read `.onto/notes.jsonl` strictly (missing file means empty; malformed line
   or record exits 2 with nothing written). If a record with the same `id`
   already exists, the call is a no-op: no file is written and the payload is
   built from the stored record with `created: false`. Otherwise append the
   record, sort all records by `id`, and write the file atomically.

Record written to `.onto/notes.jsonl` (one JSON object per line, UTF-8, LF):

| field | type | presence |
|---|---|---|
| `id` | string (12 hex) | always |
| `kind` | string, `"note"` | always |
| `text` | string, normalized | always |
| `domain` | string | omitted when absent |
| `page` | string `<domain>/<slug>` | omitted when absent |
| `anchors` | array of string | omitted when empty |
| `sources` | array of string | omitted when empty |
| `created_commit` | string (40 hex) or null | always written (existing records may omit it; missing means null) |

Writes use a sibling `.tmp` file and `os.replace`; existing records are
preserved verbatim as JSON objects. `.onto/` is created when missing. Returns
the `ontopunk.note/1` envelope: the stored values, `created` true when this
call appended the record and false on the idempotent no-op. The stored `page`
is a hint only: `certify_candidate` never uses it for the slug (the slug
defaults to the candidate id unless `--page` is given).

### `certify_candidate(root, candidate_id, owner, domain=None, page=None, title=None, anchors=(), draft=False) -> dict` (schema `ontopunk.certify/1`)

Write; requires `memory/`. Never modifies the candidate record. Steps and exit
codes:

1. Validate inputs (exit 2 on failure): `owner` is required and must be a
   non-empty single-line value (`owner is required (use --owner)` when absent
   or empty); `domain` when given must be a valid name; `page` when given must
   be a valid slug; `title` when given must be a non-empty single-line value;
   `anchors` when non-empty (after trimming, no `,`, valid anchor strings,
   duplicates dropped) overrides the candidate's anchors. An empty `anchors`
   argument falls back to the candidate's own anchors.
2. Load `.onto/decisions.json` strictly (see Local state) and check decisions
   before candidate lookup: if `candidate_id` is in `promoted` → exit 2
   `candidate already promoted: <id> -> <page>`; if in `dismissed` → exit 2
   `candidate is dismissed: <id>`. A removed candidate record therefore still
   reports promoted/dismissed, not `unknown candidate`.
3. Look up `candidate_id` in `.onto/notes.jsonl` then
   `.onto/learned/snippets.jsonl` (a valid record has a non-empty string `id`;
   notes win on duplicate ids). Unknown id exits 2 with `unknown candidate:
   <id>`. The candidate record must be well formed, else exit 2 with `invalid
   candidate record: <id>`:
   - note: `text` (string, normalized non-empty and free of control
     characters: no code point below 0x20 or 0x7f after whitespace collapse),
     optional `anchors` (list of valid anchor strings), optional `sources`
     (list of valid source strings), optional `created_commit` (non-empty
     string or null).
   - snippet: `text` (string, normalized non-empty), `source_ref` (non-empty
     single-line string without `,` or control characters). Snippets have no
     stored anchors; only `--anchors` can supply anchors for them.
4. Resolve: `slug = page or candidate_id` (must be a valid name); `domain =
   domain argument, else candidate record's domain` (valid name); when neither
   exists → exit 2 `domain is required (use --domain)`.
5. Target `memory/<domain>/<slug>.md` (id `<domain>/<slug>`): if any file,
   directory or symlink already exists there → exit 1 `page already exists:
   memory/<domain>/<slug>.md` (nothing written).
6. `title = title argument, else default`: first six whitespace-separated
   words of the normalized candidate text joined by single spaces, then
   truncated to 60 characters and right-stripped.
7. Rendered body (LF, trailing newline), candidate text and source label:

```text
## Facts
- <normalized candidate text> (<source label>)
## Decisions
None.
## Invariants and traps
None.
## Open questions
None.
```

Source label and header `sources`:

| candidate | source label in the Facts bullet | header `sources` |
|---|---|---|
| note with `sources` | `", ".join(sources)` | the note's `sources` |
| note without `sources`, with `created_commit` | `commit <created_commit>` (full SHA) | omitted |
| note without `sources` and `created_commit` null | `uncommitted` | omitted |
| snippet | its `source_ref` | `[source_ref]` |

8. Draft (`draft=True`): header `title`, `owner`, `status: draft`, `anchors`
   (possibly empty), `sources` when non-empty; no `certified_*` keys. Anchors
   are optional and are not resolved.
9. Certified (`draft=False`): anchors are required; if the resolved anchor list
   is empty → exit 1 `validation failed: certified page requires at least one
   anchor`. Every anchor path must exist as a regular file and every symbol
   must resolve on the working tree; otherwise exit 1 `validation failed:
   <anchor-missing <path> / symbol-missing <anchor> ...>` (reasons in anchor
   order, joined by `; `). Nothing is written on any validation failure.
   Hashes are computed from working-tree bytes (LF-normalized anchors, body
   bytes as rendered). Header canonical order: `title`, `owner`, `status`,
   `anchors`, optional `sources`, `certified_anchors` (`<anchor>=<hash>` in
   anchor order), `certified_body`, optional `certified_commit`. The page is
   re-parsed and linted; any finding aborts with exit 1 `validation failed:
   <path:line: message ...>`.
10. Write the page atomically, then add `promoted[candidate_id] =
    "<domain>/<slug>"` to `.onto/decisions.json` (canonical atomic write). If
    the decisions write fails, the new page file is removed best-effort and
    the same `OntoError` is re-raised. Returns `ontopunk.certify/1` with
    `action: "created"`, `candidate_id: <id>`, `status`/`state`
    `"certified"`/`"fresh"` or `"draft"`/`"draft"`.

`certified_commit` is the first 7 hex of `HEAD` when `root` is the repository
top level and has a commit (informational only, never used by freshness); the
key is omitted and the payload field is null when no HEAD is available.

### `certify_page(root, page_id, owner=None) -> dict` (schema `ontopunk.certify/1`)

Write; requires `memory/`. `page_id` is a page target: `<domain>/<slug>` or
`memory/<domain>/<slug>.md` (trimmed). Invalid target syntax or a missing page
file exits 2 `unknown page: <target>`. `owner` when given is validated like
above (exit 2 on invalid value).

Reads the working-tree page and validates its structure: header grammar
(format issues), required and unknown keys, `status` must be `draft` or
`certified`, and anchor syntax (invalid or duplicate anchors are rejected);
any such finding exits 1 `validation failed: <path:line: message ...>`
(nothing written).

Stamp findings from an earlier certification (`certified_anchors` mismatches
or entries/keys, missing, empty or invalid `certified_body`/`certified_commit`
or `certified_anchors` lines) and body heading findings are not input errors
here: `certify_page` regenerates all stamps and the rewritten page is
lint-checked in full before writing, so adding, removing or renaming an anchor
in the header (for example after code moved) and running `certify_page`
re-stamps the page `fresh`.

The page must have at least one usable anchor and every anchor path/symbol
must resolve on the working tree, else exit 1 `validation failed: ...`. It then
rewrites the page with the canonical header order (`title`, `owner` argument or
existing owner, `status: certified`, `anchors`, optional `sources`,
`certified_anchors`, `certified_body`, optional `certified_commit`), fresh
hashes computed from working-tree bytes, and `certified_commit` set to the
7-hex `HEAD` when `root` is the repository top level with a commit (otherwise
omitted). Body bytes are kept exactly as parsed after CRLF-to-LF
normalization; files are written as UTF-8 LF via temp file and `os.replace`.
The rewritten page is lint-checked before writing. Returns
`ontopunk.certify/1` with `action: "certified"`, `candidate_id` null,
`status: "certified"`, `state: "fresh"`.

### `demote_page(root, page_id) -> dict` (schema `ontopunk.certify/1`)

Write; requires `memory/`. Same page target forms and unknown-page exit 2 as
`certify_page`. Applies the same structural validation as `certify_page`:
header grammar, required and unknown keys, `status` in `draft`/`certified` and
valid unique anchor syntax; any finding exits 1 `validation failed: ...`
(nothing written). Stamp findings and unresolved anchors are not errors (draft
anchors are never resolved). Rewrites the page with `status: draft` and
without `certified_anchors`, `certified_body` or `certified_commit`, keeping
title, owner, anchors (raw item list), optional `sources` and body bytes
unchanged (LF-normalized), in canonical order. The resulting draft page is
lint-checked before writing and any finding aborts with exit 1 (for example an
empty body). Demoting an already-draft page is allowed and returns the same
payload. Returns `ontopunk.certify/1` with `action: "demoted"`,
`candidate_id` null, `status: "draft"`, `state: "draft"`, `certified_commit`
null.

### `discard(root, candidate_id) -> dict` (schema `ontopunk.discard/1`)

Write; requires `memory/`. Loads `.onto/decisions.json` strictly first and
checks `promoted` before candidate lookup: a promoted id exits 2 `candidate
already promoted: <id> -> <page>` even when its record was removed. Then it
looks up the candidate in `.onto/notes.jsonl` then
`.onto/learned/snippets.jsonl`: unknown id exits 2 `unknown candidate: <id>`.
An id already in `dismissed` is an idempotent no-op (exit 0, `newly_dismissed:
false`, no write; the stored record is needed for `kind`). Otherwise the id is
appended to `dismissed`, the file is rewritten canonically and atomically, and
the payload has `newly_dismissed: true`. `kind` is the candidate's kind
(`"note"` or `"snippet"`).

## Local state formats

### `.onto/notes.jsonl`

One JSON object per line, sorted by `id`; UTF-8 LF. Written atomically (sibling
`.tmp` then `os.replace`) by `note`; existing valid records are preserved
(unknown extra fields kept). Reading for writes is strict: a line that is not
a JSON object with a non-empty string `id` exits 2 (`invalid .onto/notes.jsonl:
line <n> ...`) and nothing is written. Read views (`review`, `certify_candidate`
lookup, `discard` lookup) skip malformed lines.

### `.onto/learned/snippets.jsonl`

Read-only lookup in M2: candidate records keyed by `id` with `text` and
`source_ref` (full format arrives with M4). Malformed lines are skipped.

### `.onto/decisions.json`

```json
{"promoted": {"<candidate-id>": "<domain>/<slug>"}, "dismissed": ["<candidate-id>"]}
```

Missing file means `{"promoted": {}, "dismissed": []}`. On write
(`certify_candidate`, `discard`) the file is read strictly: invalid JSON, a
non-object, a `promoted` value that is not an object of non-empty
strings-to-non-empty-strings, or a `dismissed` value that is not an array of
non-empty strings raises `OntoError("cannot-judge", "invalid
.onto/decisions.json: <detail>", 2)` with nothing written. The canonical write
sorts `promoted` keys and sorts/deduplicates `dismissed`, as one JSON line plus
newline, atomically. Read views (`review`'s `pending_candidates`) keep the M1
tolerant behavior: a corrupt file is treated as empty.

### Atomic writes

`note`, `certify_candidate`, `certify_page`, `demote_page` and `discard` write
through `ontopunk/core/store.py:write_atomic`: bytes go to a sibling
`<name>.tmp` file and are then moved over the target with `os.replace`. Missing
parent directories (`memory/<domain>/`, `.onto/`) are created. IO failures
raise `OntoError("cannot-judge", "cannot write <relative path>: <reason>", 2)`
and leave no `.tmp` file behind. Validation failures happen before any file is
touched. The one two-file write, `certify_candidate`, removes the new page
file best-effort if the subsequent `.onto/decisions.json` write fails (an
empty `memory/<domain>/` directory may remain) before re-raising the same
`OntoError`.

## Shared shapes

### `counts`

| field | type | meaning |
|---|---|---|
| `pages` | int | number of page summaries; equals the sum of the four state counts |
| `fresh` | int | certified pages with state `fresh` |
| `needs_review` | int | certified pages with state `needs-review` |
| `stale` | int | certified pages with state `stale` |
| `draft` | int | pages with state `draft` |

### `domain_summary`

| field | type | meaning |
|---|---|---|
| `name` | string | domain directory name |
| `steward` | string or null | `steward` from `_domain.md`, null when the file or key is absent/empty |
| `scope` | string or null | `scope` from `_domain.md`, null when absent/empty |
| `counts` | `counts` | page counts for this domain |

### `page_summary`

Every file at `memory/<valid-domain>/<valid-slug>.md` is summarized, even when
its header is malformed (fields then become null and lint carries the parse
error). Files with invalid names or at invalid paths appear only in `lint`.

| field | type | meaning |
|---|---|---|
| `id` | string | `<domain>/<slug>` |
| `domain` | string | domain name |
| `slug` | string | page slug |
| `path` | string | repo-relative POSIX `memory/<domain>/<slug>.md` |
| `title` | string or null | header `title`, null when missing or empty |
| `owner` | string or null | header `owner`, null when missing or empty |
| `status` | string or null | raw header `status` value; `"draft"`, `"certified"`, another raw string (lint flags it) or null |
| `state` | string | `"fresh"`, `"needs-review"`, `"stale"` or `"draft"` |
| `reasons` | array of string | state reasons (empty for `fresh` and `draft`) |

State rule: a page is certified only when `status` is exactly `"certified"`.
Any other page (draft, missing status, invalid status, missing header) has
state `"draft"` and no reasons; lint reports the structural problem. Page lists
are sorted by `id` (same as path order).

Files that do not match the page pattern are ignored silently (no lint, no
summary): `memory/README.md`, any `_*.md` file except
`memory/<valid-domain>/_domain.md` (including top-level `memory/_domain.md`),
hidden files and directories (leading `.`), non-regular files, and names not
ending in `.md` (including uppercase `*.MD`). A `.md` file with an invalid
domain or page name, or at a non-`memory/<domain>/<slug>.md` path such as
`memory/top.md` or `memory/d/sub/p.md`, produces lint findings only.

### `lint_finding`

| field | type | meaning |
|---|---|---|
| `path` | string | repo-relative POSIX path |
| `line` | int | 1-based line number: 1 for path/file-level and missing-key findings, the key line for header findings, the body start line (closing `---` line + 1) for body findings |
| `message` | string | finding text |

Findings are sorted by `(path, line, message)` and never include anchor
existence or hash mismatches. Text lines render as `path:line: message`.

### `violation` and `warning`

| field | type | meaning |
|---|---|---|
| `page` | string | page id `<domain>/<slug>` |
| `rule` | string | `"needs-review"` or `"stale"` for violations; `"unresolved-anchor"` for warnings |
| `reasons` | array of string | state/reason strings for that page |

### `pending_candidates`

| field | type | meaning |
|---|---|---|
| `notes` | int | valid records in `.onto/notes.jsonl` whose `id` is not promoted/dismissed |
| `snippets` | int | valid records in `.onto/learned/snippets.jsonl` whose `id` is not promoted/dismissed |
| `total` | int | `notes + snippets` |

Absent or unreadable files count 0; malformed lines, records without a
non-empty string `id`, and a corrupt `.onto/decisions.json` are ignored.
Suppressed ids are the keys of `decisions.promoted` (object) plus the strings
in `decisions.dismissed` (array). A successful `certify_candidate` or
`discard` therefore removes the candidate from these counts immediately.

## Payload schemas

### `ontopunk.review/1`

| field | type |
|---|---|
| `schema` | string, exactly `"ontopunk.review/1"` |
| `counts` | `counts` (all summarized pages) |
| `domains` | array of `domain_summary`, sorted by name |
| `by_state` | object with fixed keys `fresh`, `needs_review`, `stale`, `draft`, each an array of `page_summary` sorted by `id` |
| `pending_candidates` | `pending_candidates` |
| `lint` | array of `lint_finding` (all findings) |

### `ontopunk.domains/1`

| field | type |
|---|---|
| `schema` | string, exactly `"ontopunk.domains/1"` |
| `counts` | `counts` (all summarized pages) |
| `domains` | array of `domain_summary`, sorted by name |
| `lint` | array of `lint_finding` (all findings) |

### `ontopunk.domain/1`

| field | type |
|---|---|
| `schema` | string, exactly `"ontopunk.domain/1"` |
| `domain` | `domain_summary` |
| `pages` | array of `page_summary` for this domain, sorted by `id` |
| `lint` | array of `lint_finding` whose `path` starts with `memory/<name>/` |

### `ontopunk.check/1`

| field | type | meaning |
|---|---|---|
| `schema` | string, exactly `"ontopunk.check/1"` | |
| `ok` | bool | true iff `violations` and `lint` are both empty; warnings do not fail |
| `snapshot` | string | `"worktree"` in M1/M2; `"index"` is reserved for M5 `--staged` |
| `committed` | bool | false for the working-tree snapshot; true only when the judged snapshot is the git index a commit would record (M5) |
| `violations` | array of `violation` | certified pages with state `needs-review` or `stale`, sorted by page id |
| `warnings` | array of `warning` | draft pages with unresolved anchors (missing path or symbol), sorted by page id |
| `lint` | array of `lint_finding` | structural findings for pages and `_domain.md` files |

Exit 0 when `ok` is true (drafts pass unless lint fails; unresolved draft
anchors are warnings); exit 1 when `ok` is false; exit 2 when the check cannot
be judged (missing `memory/`, IO failure, usage error).

### `ontopunk.note/1`

| field | type | meaning |
|---|---|---|
| `schema` | string, exactly `"ontopunk.note/1"` | |
| `id` | string | 12-hex note id |
| `kind` | string, `"note"` | |
| `text` | string | normalized note text |
| `domain` | string or null | note domain (explicit or derived from `page`) |
| `page` | string or null | target page `<domain>/<slug>` |
| `anchors` | array of string | validated anchor strings in given order |
| `sources` | array of string | validated source strings in given order |
| `created_commit` | string or null | full 40-hex HEAD at note time, or null |
| `created` | bool | true when the record was appended; false when the same id already existed (payload fields then come from the stored record) |

### `ontopunk.certify/1`

| field | type | meaning |
|---|---|---|
| `schema` | string, exactly `"ontopunk.certify/1"` | |
| `action` | string | `"created"` (candidate to new page), `"certified"` (existing page re-stamped), `"demoted"` (page to draft) |
| `page` | string | page id `<domain>/<slug>` |
| `path` | string | repo-relative POSIX `memory/<domain>/<slug>.md` |
| `status` | string | resulting page status: `"certified"` or `"draft"` |
| `state` | string | resulting state: `"fresh"` for certified, `"draft"` for draft |
| `candidate_id` | string or null | candidate id for `action: "created"`, otherwise null |
| `certified_commit` | string or null | 7-hex HEAD written into `certified_commit`, or null for drafts |

### `ontopunk.discard/1`

| field | type | meaning |
|---|---|---|
| `schema` | string, exactly `"ontopunk.discard/1"` | |
| `id` | string | dismissed candidate id |
| `kind` | string | `"note"` or `"snippet"` |
| `newly_dismissed` | bool | true when this call added the id; false when it was already dismissed |

### `ontopunk.error/1`

| field | type | meaning |
|---|---|---|
| `schema` | string, exactly `"ontopunk.error/1"` | |
| `category` | string | `"violation"` (exit 1) or `"cannot-judge"` (exit 2) |
| `message` | string | human-readable reason, repeated on stderr by the CLI |
| `exit_code` | int | 1 for `"violation"`, 2 for `"cannot-judge"` |

## Write error mapping (M2)

| situation | category | exit | message |
|---|---|---|---|
| missing `memory/` / IO failure | cannot-judge | 2 | `memory/ not found (run onto init)` / `cannot read <path>: ...` / `cannot write <path>: ...` |
| invalid note text length | cannot-judge | 2 | `note text must be 1..1000 characters after whitespace normalization` |
| note text with control characters | cannot-judge | 2 | `note text must not contain control characters` |
| invalid domain / slug | cannot-judge | 2 | `invalid domain name: <value>` / `invalid page name: <value>` |
| invalid note `--page` target | cannot-judge | 2 | `invalid page target: <value>` / `page requires a domain: <value>` / `page domain does not match domain: <value>` |
| invalid anchor input | cannot-judge | 2 | `invalid anchor: <item>` or `invalid anchor: <item> (<reason>)` |
| invalid source input | cannot-judge | 2 | `invalid source: <item>` |
| missing/empty owner for candidate | cannot-judge | 2 | `owner is required (use --owner)` |
| invalid owner / title | cannot-judge | 2 | `invalid owner: <value>` / `invalid title: <value>` |
| unknown candidate | cannot-judge | 2 | `unknown candidate: <id>` |
| unknown page target or missing page file | cannot-judge | 2 | `unknown page: <target>` |
| missing domain for candidate | cannot-judge | 2 | `domain is required (use --domain)` |
| candidate already promoted | cannot-judge | 2 | `candidate already promoted: <id> -> <page>` |
| candidate dismissed and certifying it | cannot-judge | 2 | `candidate is dismissed: <id>` |
| malformed candidate record | cannot-judge | 2 | `invalid candidate record: <id>` |
| corrupt `decisions.json` / `notes.jsonl` on write | cannot-judge | 2 | `invalid .onto/decisions.json: <detail>` / `invalid .onto/notes.jsonl: ...` |
| page target already exists (candidate promotion) | violation | 1 | `page already exists: memory/<domain>/<slug>.md` |
| validation failure (anchors, symbols, lint, headings) | violation | 1 | `validation failed: <reason(s)>` |
| unsupported option combination on page target | cannot-judge | 2 | see `onto certify` target routing |

Validation details use the same reason strings as freshness
(`anchor-missing <path>`, `symbol-missing <anchor>`), the lint rule message
(`certified page requires at least one anchor`), or `path:line: message` lint
findings, joined by `; `.

## States and reasons

Computed against a snapshot of contents (M1/M2: working tree). Hash = first 12
lowercase hex of sha256 over bytes with CRLF replaced by LF; anchor hash covers
the anchor file, body hash covers the page bytes after the closing `---` line.
Python anchors resolve symbols through the AST (module-level `class`, `def`,
`async def`, `Assign`/`AnnAssign` targets, then class bodies for dotted paths);
`SyntaxError` or other languages fall back to `\b<name>\b` on UTF-8 decoded
text; non-UTF-8 binary files allow file anchors only.

| state | condition | reasons (in order) |
|---|---|---|
| `draft` | `status` is not exactly `"certified"` | none |
| `stale` | certified and at least one anchor path or symbol is missing | in anchor order: `anchor-missing <path>` (once per missing path), `symbol-missing <anchor>` |
| `needs-review` | certified, all anchors resolve, and an anchor or body hash differs | `anchor-changed <anchor>` in anchor order, then `body-changed` |
| `fresh` | certified, all anchors resolve, all hashes match | none |

`stale` wins over `needs-review`: missing reasons are reported alone even when
hashes also differ. A missing or malformed stamp entry counts as a differing
hash (`anchor-changed` / `body-changed`); malformed anchor syntax is ignored by
freshness and reported by lint, which makes `check` fail regardless.

A certified page must carry at least one usable anchor (an `anchors` item of
valid syntax); without one it could never become `stale` or be gated, so lint
reports `certified page requires at least one anchor` (line 1), and
`certify_candidate` refuses to create one (exit 1). Draft pages may have no
anchors. Re-certifying a `needs-review` page with `certify_page` regenerates
fresh hashes (`fresh`). Editing the page's `anchors` line (adding, removing or
renaming anchors to point at existing code) and running `certify_page` also
regenerates every stamp and makes the page `fresh`; stale or mismatched old
stamp entries never block re-certification. Deleting an anchor file makes the
page `stale`, and re-certifying while that anchor is still missing fails with
exit 1 until the anchor is restored or the page's `anchors` line is edited to
existing code. Demoting with `onto certify <page> --draft` removes the stamps
and the gate no longer protects the page (state `draft`).

## Lint rules (M1–M2)

Lint is structural only: anchor existence, symbol resolution and hash
mismatches belong to freshness and never appear in `lint`. Every finding uses
one of these exact messages (`<...>` are substituted values) at `path:line`:

- Paths and names: `page must live at memory/<domain>/<slug>.md`,
  `invalid domain name: <name>`, `invalid page name: <slug>`.
- Header grammar: `missing opening ---`, `missing closing ---`,
  `invalid header line`, `duplicate key: <key>`, `empty value for key: <key>`,
  `empty item in <key>` (list keys `anchors`, `sources`, `certified_anchors`).
- Page keys and status: `unknown key: <key>`, `missing key: <key>` (`title`,
  `owner`, `status`, `anchors`), `invalid status: <value>`.
- Anchors: `invalid anchor: <item> (<reason>)` where `<reason>` is one of
  `empty path`, `leading slash`, `backslash`, `colon in path`,
  `control character`, `empty path segment`, `dot segment`, `empty symbol`,
  `invalid symbol`; and `duplicate anchor: <item>`.
- Draft pages: `draft page must not carry <key>` (`certified_anchors`,
  `certified_body`, `certified_commit`); `draft page requires a non-empty body`.
- Certified pages: `certified page requires certified_anchors`,
  `certified page requires certified_body`,
  `certified page requires at least one anchor`,
  `invalid certified_anchors entry: <item>`,
  `certified_anchors key is not an anchor: <anchor>`,
  `duplicate certified_anchors entry: <anchor>`,
  `certified_anchors must match anchors in order`,
  `invalid certified_body hash`, `invalid certified_commit: <value>`,
  `missing heading: ## <name>`, `duplicate heading: ## <name>`,
  `heading out of order: ## <name>` (headings: `Facts`, `Decisions`,
  `Invariants and traps`, `Open questions`).
- Domain files (`_domain.md`): `unknown key: <key>` (including `status`),
  `missing key: steward`, plus the shared header grammar messages.

A page whose status is missing or invalid still gets stamp format validation
(`invalid certified_anchors entry`, `certified_anchors key is not an anchor`,
`duplicate certified_anchors entry`, `invalid certified_body hash`,
`invalid certified_commit`) but not the certified-only findings. Text mode
renders every finding as `path:line: message`; `lint` lists them sorted by
`(path, line, message)`.
