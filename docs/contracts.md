# ontopunk contracts (M1)

This file is the source of truth for the M1 Python service API and JSON
payloads. The M9 desktop app consumes the same `--json` envelopes through the
CLI; read models and write commands share these shapes.

## Versioning

Every JSON document has a top-level `"schema": "ontopunk.<name>/1"` string
built by one function in `ontopunk/core/jsonfmt.py`. Within major version `1`
fields may be added; removing, renaming, retyping or changing the meaning of a
field requires a new major (`ontopunk.<name>/2`) and updated contract tests
(`tests/test_contracts.py`). Payloads are JSON objects serialized with
`ensure_ascii=True`, two-space indentation and a trailing newline.

M1 defines these schemas: `ontopunk.review/1`, `ontopunk.domains/1`,
`ontopunk.domain/1`, `ontopunk.check/1`, `ontopunk.error/1`.

## Exit codes and streams (CLI)

| exit | meaning |
|---|---|
| 0 | success; check passed |
| 1 | check failed: lint findings or certified pages in `needs-review`/`stale` |
| 2 | cannot judge: usage error, unknown command or option, missing `memory/`, unknown domain, IO failure, reserved `onto ui` |

- Data goes to stdout; diagnostics go to stderr. Every non-zero exit writes a
  reason line to stderr (`onto: <message>` or a check summary).
- `--json` exists on `domain`, `review` and `check` (not on `init` or `ui`;
  passing it there is an unknown option, exit 2).
- With `--json`, stdout is exactly one JSON object plus newline. For exit 0 and
  for `check` exit 1 this is the command's payload (`ontopunk.check/1` with
  `"ok": false` on exit 1). When a service function raises `OntoError`, stdout
  is an `ontopunk.error/1` envelope and stderr carries the message.
- Text mode prints the same data as human-readable lines to stdout; on errors
  stdout is empty and stderr carries the reason.
- M1 commands: `onto init [--domain NAME]`, `onto domain [list | show NAME]
  [--json]`, `onto review [--json]`, `onto check [--json]`, reserved `onto ui
  [--repo PATH]`. `onto domain` without a subcommand is `list`; `--json` may
  appear before or after `list`/`show`. `onto ui` always exits 2 with stderr
  `onto: ui is available from M9` until M9. M2+ commands are not defined yet
  and exit 2 as unknown commands. `onto check --staged` is M5: the flag is an
  unknown option in M1 and exits 2.

## Service functions (M1)

Public surface: `ontopunk.core` re-exports `OntoError` and the five service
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
`"ok": false` (CLI exit 1), not raised as `OntoError`. No M1 service function
raises a `"violation"` (exit 1) `OntoError`; the error envelope builder supports
that category for later write commands and for the CLI error path, which maps
every `OntoError` identically.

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
in `decisions.dismissed` (array).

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
| `snapshot` | string | `"worktree"` in M1; `"index"` is reserved for M5 `--staged` |
| `committed` | bool | false for the working-tree snapshot in M1; true only when the judged snapshot is the git index a commit would record (M5) |
| `violations` | array of `violation` | certified pages with state `needs-review` or `stale`, sorted by page id |
| `warnings` | array of `warning` | draft pages with unresolved anchors (missing path or symbol), sorted by page id |
| `lint` | array of `lint_finding` | structural findings for pages and `_domain.md` files |

Exit 0 when `ok` is true (drafts pass unless lint fails; unresolved draft
anchors are warnings); exit 1 when `ok` is false; exit 2 when the check cannot
be judged (missing `memory/`, IO failure, usage error).

### `ontopunk.error/1`

| field | type | meaning |
|---|---|---|
| `schema` | string, exactly `"ontopunk.error/1"` | |
| `category` | string | `"violation"` (exit 1) or `"cannot-judge"` (exit 2) |
| `message` | string | human-readable reason, repeated on stderr by the CLI |
| `exit_code` | int | 1 for `"violation"`, 2 for `"cannot-judge"` |

## States and reasons

Computed against a snapshot of contents (M1: working tree). Hash = first 12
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
reports `certified page requires at least one anchor` (line 1). Draft pages may
have no anchors.

## Lint rules (M1)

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
