# ontopunk contracts (core, v2)

This file is the source of truth for the current Python service API and JSON
payloads (read/check, write loop, ranking, brief, search, feedback,
page/candidates/graph views, learn, the inbox, certify defaults, revise, the
gnosis knowledge commands and the user-level repository registry).
The desktop app consumes the same `--json` envelopes through the CLI; read
models and write commands share these shapes.

## Versioning

Every JSON document has a top-level `"schema": "ontopunk.<name>/1"` string
built by one function in `ontopunk/core/jsonfmt.py`. Within a major version
fields may be added; removing, renaming, retyping or changing the meaning of a
field requires a new major (`ontopunk.check/2` replaces `ontopunk.check/1`
because the gate payload fields were removed) and updated contract tests
(`tests/test_contracts.py`). Payloads are JSON objects serialized with
`ensure_ascii=True`, two-space indentation and a trailing newline.

Schemas defined so far: `ontopunk.review/1`, `ontopunk.domains/1`,
`ontopunk.domain/1`, `ontopunk.check/2`, `ontopunk.inbox/1`,
`ontopunk.init/1`, `ontopunk.revise/1`, `ontopunk.note/1`,
`ontopunk.certify/1`, `ontopunk.discard/1`, `ontopunk.page/1`,
`ontopunk.candidates/1`, `ontopunk.graph/1`, `ontopunk.brief/1`,
`ontopunk.search/1`, `ontopunk.feedback/1`, `ontopunk.usage/1`,
`ontopunk.learn/1`, `ontopunk.install_chat/1`, `ontopunk.repos/1`,
`ontopunk.repos_change/1`, `ontopunk.knowledge_state/1`,
`ontopunk.knowledge_inbox/1`, `ontopunk.knowledge_event/1`,
`ontopunk.knowledge_graph/1`, `ontopunk.knowledge_keys/1`,
`ontopunk.error/1`.

## Exit codes and streams (CLI)

| exit | meaning |
|---|---|
| 0 | success; `check` passed (no structural lint, even with informational rows in `info`); brief assembled; learn rebuilt `.onto/learned/snippets.jsonl`; `onto repos` listed the registry even with a warning |
| 1 | violation: `check` failed (structural lint findings), a write validation failure or existing page target, or `onto brief` on memory with structural lint errors (payload still printed) |
| 2 | cannot judge: usage error, unknown command or option, missing `memory/`, unknown domain/candidate/page/target, invalid input or unresolvable certify defaults, corrupt or unreadable local state on write (including `repos.json`), IO failure, `onto ui` launch failure (invalid `--repo`, missing binary, spawn error) |

- Data goes to stdout; diagnostics go to stderr. Every non-zero exit writes a
  reason line to stderr (`onto: <message>`, a check summary, or the brief lint
  summary).
- `--json` exists on every command except `ui` (`init`, `inbox`, `domain`,
  `review`, `check`, `note`, `certify`, `revise`, `discard`, `brief`, `search`,
  `learn`, `feedback`, `page`, `candidates`, `graph`, `install-chat`, `repos`,
  `knowledge`); passing it to `ui` is an unknown option, exit 2.
- With `--json`, stdout is exactly one JSON object plus newline. For exit 0,
  for `check` exit 1 (`ontopunk.check/2` with `"ok": false`) and for `brief`
  exit 1 (`ontopunk.brief/1` with `"lint_errors"` > 0) this is the command's
  payload. When a service function raises `OntoError`, stdout is an
  `ontopunk.error/1` envelope (category `"violation"` for exit 1,
  `"cannot-judge"` for exit 2) and stderr carries the message.
- Text mode prints the same data as human-readable lines to stdout (for `brief`
  the payload's `markdown`); on errors stdout is empty and stderr carries the
  reason. Usage warnings are one `onto: warning: <text>` line on stderr per
  distinct warning (`onto repos` with a corrupt or unreadable registry, and
  `onto init` when its best-effort registry write fails); they never change
  the exit code.
- Commands so far:
  - `onto init [--domain NAME] [--gnosis] [--json]`
  - `onto inbox [--json]`
  - `onto domain [list | show NAME] [--json]`
  - `onto review [--json]`
  - `onto check [--json]`
  - `onto note "<text>" --domain D --anchor A [--anchor A]... [--page P] [--source S]... [--json]`
  - `onto certify <target> [--owner ROLE] [--domain D] [--page SLUG] [--title T] [--anchors A,...] [--draft] [--json]`
  - `onto revise <target> [--owner ROLE] [--domain D] [--page SLUG] [--title T] [--anchors A,...] [--text TEXT | --body-file PATH] [--draft] [--json]`
  - `onto discard <candidate-id> [--json]`
  - `onto brief [--task T] [--domain D] [--max-chars N] [--json] [--no-usage]`
  - `onto search <query> [--domain D] [--status S] [--kind page|candidate] [--limit N] [--json]`
  - `onto learn [--history N] [--include GLOB]... [--exclude GLOB]... [--json]`
  - `onto feedback <target> helpful|unhelpful [--json]`
  - `onto page <domain/slug> [--json]`
  - `onto candidates [--status pending|promoted|dismissed] [--json]`
  - `onto graph [--domain D] [--json]`
  - `onto ui [--repo PATH]`
  - `onto install-chat [--home DIR] [--no-agent-rules] [--no-agent-commands] [--rules-only] [--json]`
  - `onto repos [list | add PATH | remove PATH] [--json]`
  - `onto knowledge state|inbox|graph|keys [--json]`, `onto knowledge doubt <kp-id> --actor F [--reason T] [--proof H] [--json]`, `onto knowledge resolve <doubt-id> --actor F --outcome withdrawn|cleared|refuted --basis withdrawal|decision|evidence [--evidence H] [--note T] [--json]`

  `onto domain` without a subcommand is `list`; `onto repos` without a
  subcommand is `list`. `--json` may appear before or after
  `list`/`show`/`add`/`remove`.
- `--max-chars`, `--limit` and `--history` are parsed by argparse as integers:
  a non-integer value is a usage error (exit 2, argparse message on stderr,
  empty stdout); in-range validation (positive integer) is a service
  `OntoError` (exit 2, error envelope with `--json`).

### `onto ui`

`onto ui [--repo PATH]` launches the desktop app detached (no shell) and exits
0 with no output on success. Binary resolution order:

1. `ONTOPUNK_UI_BIN` when it names an existing file;
2. `ontopunk-desktop` (`.exe` on Windows) on `PATH`;
3. on Windows only, the per-user NSIS install
   `%LOCALAPPDATA%\ontopunk\ontopunk-desktop.exe` when `LOCALAPPDATA` is set
   and the file exists (a missing or empty `LOCALAPPDATA` skips this step
   silently);
4. the repository build `ui/src-tauri/target/release/ontopunk-desktop(.exe)`
   relative to the ontopunk package root.

The installed-app step is Windows-only (the NSIS installer installs per user
and does not put the app on `PATH`); macOS and Linux have no verified install
path yet and keep the order env, `PATH`, repository build. With `--repo PATH`,
`PATH` must be an existing directory; it is resolved to an absolute path and
passed as `--repo <path>`. Without `--repo`, no repository argument is passed.
If the binary is not found, the command exits 2 with build instructions
(`npm ci` then `npm run tauri build -- --no-bundle`), the per-user Windows
install location, or `ONTOPUNK_UI_BIN`; an invalid `--repo` or spawn failure
also exits 2 with stderr `onto: <message>` and empty stdout. `--json` is not
accepted.

### `onto repos`

`onto repos [list] [--json]`, `onto repos add PATH [--json]` and
`onto repos remove PATH [--json]` manage the user-level repository registry
`repos.json`: the list of repositories where ontopunk is installed (scaffolded
by `onto init`), shown by the desktop app's repository selector. The registry
lives in the same application config directory as the app's `settings.json`
(Tauri identifier `dev.ontopunk.desktop`):

| OS | registry path |
|---|---|
| Windows | `%APPDATA%\dev.ontopunk.desktop\repos.json` |
| Linux | `${XDG_CONFIG_HOME:-~/.config}/dev.ontopunk.desktop/repos.json` |
| macOS | `~/Library/Application Support/dev.ontopunk.desktop/repos.json` |

`ONTOPUNK_CONFIG_DIR`, when non-blank, overrides that config directory on every
OS: the value is stripped, `~` is expanded and relative values are resolved to
an absolute path against the current working directory
(`os.path.abspath(os.path.expanduser(...))`); whitespace-only values are
ignored. The file format is UTF-8 LF JSON (`ensure_ascii=True`, two-space indent,
trailing newline):

```json
{
  "format": 1,
  "repos": [
    {"path": "/srv/alpha"}
  ]
}
```

- The registry is a list of repository paths only; no timestamps and no
  network. Paths are normalized with `os.path.realpath(os.path.abspath(raw))`,
  deduplicated by `os.path.normcase` (case-insensitive where the OS folds
  case) and written in canonical `normcase`-sorted order. Mutations
  (`add`/`remove`) serialize across processes with a `repos.json.lock` file
  created exclusively (`os.open` with `O_CREAT | O_EXCL`) in the config
  directory, retry for up to 5 seconds (0.02 s sleeps), treat a lock older than
  30 seconds as stale, re-read strictly inside the lock, write to a unique
  sibling temp file created with `tempfile.mkstemp`, `os.replace` it over
  `repos.json`, clean it up on failure and release the lock in `finally`. A
  lock timeout exits 2 with `cannot lock repos.json: timed out` (`onto init`
  turns it into a warning and keeps exit 0). The registry is user-level by
  default (never inside a repository); an explicit relative
  `ONTOPUNK_CONFIG_DIR` is resolved against the current working directory, so
  only an explicit override can point elsewhere.
- Writers are `onto init` (after a successful scaffold), `onto repos add PATH`
  and `onto repos remove PATH`. `onto repos list`, read-only commands and
  `onto ui --repo` never write the registry. The desktop app only reads it via
  `onto repos --json` (bridge method `repos`); it never registers a repository
  itself.
- `onto repos add PATH` requires `PATH` to be an existing project directory
  with `memory/` (`memory/ not found (run onto init)` or `project directory
  not found`, exit 2); empty or whitespace path exits 2 with `repository path
  is empty`, control characters with `repository path contains control
  characters`. Adding an already registered path is an idempotent no-op
  (`changed: false`, no write).
- `onto repos remove PATH` removes the matching normalized path
  (`changed: true`); an absent path is an idempotent no-op with
  `changed: false` and no write. It works for directories that no longer
  exist. Path validation matches `add`.
- States are computed on read and never pruned by reads: `ready` (directory
  exists and contains `memory/`), `missing` (directory absent) and
  `uninitialized` (directory exists, `memory/` absent).
- Reading (`onto repos`) is tolerant: a missing file is an empty list with no
  warning; a corrupt file returns an empty list with `warning: "corrupt
  repos.json: treated as empty"` and exit 0; an unreadable file returns an
  empty list with `warning: "cannot read repos.json: <reason>"` and exit 0.
  The warning is printed on stderr as `onto: warning: <warning>` (in addition
  to the `warning` payload field). The `warning` string is `"corrupt
  repos.json: treated as empty"` for any invalid content, including invalid
  JSON, non-object root, `format` not integer `1` (booleans rejected), `repos`
  not a list, an entry that is not an object, an entry without a non-empty
  string `path` free of control characters (`entry has no valid path`), or a
  relative path (`path is not absolute`).
- Writing (`add`/`remove`) is strict: a corrupt file exits 2 with `invalid
  repos.json: <detail>` (`not UTF-8`, `invalid JSON`, `not a JSON object`,
  `format is not 1`, `repos is not a list`, `entry is not an object`, `entry
  has no valid path`, `path is not absolute`), an unreadable file exits 2 with
  `cannot read repos.json: <reason>`, a write failure exits 2 with `cannot
  write repos.json: <reason>`, and a lock timeout exits 2 with `cannot lock
  repos.json: timed out`. Nothing is written on any failure.
- `onto init` registers the initialized directory after the scaffold succeeds
  as a best-effort CLI effect (`ontopunk.init/1` stdout is unchanged). If the
  registry cannot be read, locked (timeout) or written, `onto init` still exits
  0 and prints `onto: warning: <message>` on stderr.
- Exit codes: `onto repos` exits 0 whether the registry is empty, populated or
  carries a warning; `add`/`remove` exit 0 on success (including idempotent
  no-ops) and 2 cannot judge; argparse errors (unknown subcommand, missing
  `PATH`) exit 2. With `--json` and exit 2 stdout is `ontopunk.error/1`.

Text output:

- `onto repos` first line `repos: <total> (ready <n>, missing <n>, uninitialized
  <n>)`; when empty, `no repositories registered (run onto init in a
  repository, or onto repos add PATH)`; then one line per repository
  `  <state> | <name> | <path>` in registry order (`name` is the path
  basename).
- `onto repos add PATH` prints `added <path>` or `already registered <path>`;
  `onto repos remove PATH` prints `removed <path>` or `not registered <path>`.
- `--json` prints `ontopunk.repos/1` for the list and
  `ontopunk.repos_change/1` for `add`/`remove`.

### `onto install-chat`

`onto install-chat [--home DIR] [--no-agent-rules] [--no-agent-commands]
[--rules-only] [--json]` writes the six chat slash commands and the
auto-discovery rule to the user agent configs under `DIR` (default: current
user home); it never reads or writes repository files. It is offline,
deterministic and idempotent. The root `install_onto.py` wrapper runs the same
installer with the same four flags (no `--json`).

Exit 0 on success, including the `--rules-only --no-agent-rules` no-op whose
`message` is `--rules-only with --no-agent-rules does nothing`; exit 2 on
cannot-judge (read/write failure or usage error) with `onto: <message>` on
stderr, and `ontopunk.error/1` on stdout with `--json`. Text mode prints one
line per target (`auto-discovery <status>: <path> (<tool>)` or
`agent command <status>: <path> (<tool>)`; status is `wrote`, `up to date` or
`skipped (foreign file, missing onto marker)`), plus the bare no-op message
line. `--json` prints `ontopunk.install_chat/1`:

| field | type | meaning |
|---|---|---|
| `schema` | string, exactly `"ontopunk.install_chat/1"` | |
| `home` | string | home directory used |
| `entries` | array of objects | one per rule (5) or command (6 commands x 5 tools) target in visitation order: `{"kind": "rule"\|"command", "tool", "name", "path", "status"}`; `name` is null for rules and the slash command name for commands |
| `counts` | object | `{"wrote", "up_to_date", "skipped"}` entry counts |
| `message` | string or null | no-op message, else null |

### `onto learn`

`onto learn` calls `learn(root, history, include, exclude)`, which atomically
rebuilds `.onto/learned/snippets.jsonl`. It exits 0 on success and 2 on
cannot-judge (missing `memory/`, invalid `--history`/`--include`/`--exclude`,
argparse error, IO failure); it never exits 1 and never lints memory. Text
mode prints one summary line
`learned <total> snippets (doc <doc>, comment <comment>, commit <commit>) -> .onto/learned/snippets.jsonl`;
`--json` prints `ontopunk.learn/1`. The extractor patterns, file selection,
globs, limits, suppression and record format are specified verbatim in
`docs/learn.md` and summarized under `.onto/learned/snippets.jsonl` and the
`learn` service function below.

### `onto brief`

`onto brief` is the pure `brief(root, task, domain, max_chars)` call plus one
explicit write step. Text mode prints `markdown`; `--json` prints the payload.
Unless `--no-usage` is given, the CLI then calls `record_brief(root, ids)` with
the ids of `payload.items` (even when memory has lint errors); write failures
and corrupt usage reads become `onto: warning: ...` lines on stderr and keep
exit 0. Exit 1 means `payload.lint_errors > 0` (structural lint findings
anywhere in `memory/`): the payload or Markdown is still printed and stderr
gets `onto: brief: <N> lint error(s) in memory (run onto check)`. Exit 2 means
cannot judge (missing `memory/`, invalid `--task`/`--domain`/`--max-chars`).

### `onto search --status`

`--status` filters the result `status` field, not the freshness state. Allowed
values are `certified` and `draft` for pages (their header `status`) and
`pending` for candidates (promoted and dismissed candidates are never returned
by search). Any other value is invalid input, exit 2. A page whose raw header
status is neither `certified` nor `draft` (for example `pending`) never matches
a status filter; without `--status` it is still returned as a page. `--kind`
is `page` or `candidate`. `--domain D` keeps pages whose domain is `D` and
candidates whose
`domain` (note field/derived) is `D`; snippets have no domain and are excluded
by a domain filter. Filters with a valid but absent domain return empty
results (exit 0).

### `onto certify` and `onto revise` target routing

A target containing `/` or ending in `.md` is a **page target**; anything else
is a **candidate id**.

- Page target: accepted forms are `<domain>/<slug>` and
  `memory/<domain>/<slug>.md` (leading/trailing whitespace trimmed). With
  `--draft` the command calls `demote_page` (certify) or keeps a draft
  (revise); otherwise it calls `certify_page` (certify) or revises and
  certifies (`revise`). On `certify`, combining a page target with `--domain`,
  `--page`, `--title` or `--anchors` exits 2 with `--domain, --page, --title
  and --anchors apply to candidate targets only`; combining `--draft` with
  `--owner` exits 2 with `--owner cannot be combined with --draft on a page
  target`. On `revise`, page targets accept `--owner`, `--title`, `--anchors`
  and body overrides; `--domain` and `--page` apply to candidate targets only
  (`--domain and --page apply to candidate targets only`, exit 2).
- Candidate id: calls `certify_candidate` or `revise`. `--owner`, `--domain`,
  `--page`, `--title` and `--anchors` resolve the same defaults (below);
  `--anchors` is a comma-separated list split on `,` and trimmed (empty items
  are invalid anchors, exit 2). Without `--anchors` the candidate's own
  anchors are used. `--draft` creates a draft page.
- `revise` body overrides: `--text TEXT` and `--body-file PATH` (with `-` for
  stdin UTF-8) are mutually exclusive (exit 2). On a candidate target `--text`
  replaces the normalized candidate text used in the Facts bullet; on a page
  target it replaces the body as a single paragraph. `--body-file` supplies a
  full replacement body. An empty body is a validation failure (exit 1);
  unreadable or non-UTF-8 files exit 2.
- `onto check` has no `--staged` option: passing it is an unknown option
  (exit 2). Freshness states are informational; the gate is removed from the
  product.

## Service functions

Public surface: `ontopunk.core` re-exports `OntoError` and all service
functions below; `ontopunk.core.jsonfmt` exposes one builder function per
envelope. All service code is in `ontopunk/core/`; it never prints, never
parses argv, never calls `sys.exit`, and it is the only write path. The CLI
(`ontopunk.cli`) only parses arguments, calls the service and renders. `root`
is the repository directory (any absolute or relative path).

`OntoError(category, message, exit_code)` carries `category` `"violation"`
(exit 1) or `"cannot-judge"` (exit 2), a human-readable `message` and the
matching `exit_code`.

### `init(root, domain=None) -> dict` (schema `ontopunk.init/1`)

Writes: creates `memory/`, `memory/README.md` (only if absent), `.onto/`, and
with `domain` also `memory/<domain>/`. Appends `.onto/` to `<root>/.gitignore`
when missing (creating the file when absent); never touches `.git/info/exclude`
or any git metadata. Idempotent: existing directories and `memory/README.md`
are left unchanged; a `.gitignore` line equal to `.onto/`, `.onto`, `/.onto/`
or `/.onto` counts as already ignored (a leading UTF-8 BOM on `.gitignore` is
ignored when matching). Returns the `ontopunk.init/1` envelope:

| field | type | meaning |
|---|---|---|
| `schema` | string | `"ontopunk.init/1"` |
| `created` | array of string | paths created, relative POSIX, directories end with `/`, in order `memory/`, `memory/README.md`, `.onto/`, `memory/<domain>/` |
| `existing` | array of string | same path labels that already existed |
| `gitignore` | string | `"created"`, `"updated"` or `"unchanged"` |
| `domain` | string or null | the `domain` argument, or null |

Raises `OntoError("cannot-judge", ..., 2)` for an invalid domain name
(`^[a-z0-9][a-z0-9-]*$`), a missing root directory, or IO failure. It never
raises exit 1. `onto init --json` prints this envelope. `service.init` itself
does not touch `repos.json`; the CLI `onto init` registers the initialized
directory after the scaffold succeeds (best effort, warning on stderr; see
`onto repos`).

### `init_gnosis(root, domain=None, env=None) -> dict` (schema `ontopunk.init/1`)

Runs `init(root, domain)` and then the first-run gnosis wizard. `domain` is the
gnosis domain for the first statement and must match `^[a-z][a-z0-9-]*$`
(default `core` when omitted); invalid names raise exit 2 without writing.
Creates or reuses one local key per role `human`, `sealer` and `vocab` in the
user config dir `gnosis-keys/` (never inside the repository, seeds never
printed; an existing key per role is reused, deterministic pick = first sorted
fingerprint), signs and stores the `ontopunk-core` version 1 vocabulary package
in `memory/.gnosis/objects/sha256/`, then writes the knowledge page
`memory/<domain>/first-evidence.md` (`kp:claim:<domain>:first-evidence`) with
evidence `memory/<domain>/first-evidence.evidence/readme.txt` copied from
`README.md` at the repo root when present, else `memory/README.md`, plus the
signed `artifact` root (sealer key) and the unsigned `root` proof so the
statement computes to `justified`. Idempotent: a second run reuses keys,
vocabulary, page, root and proof (`created: false`), leaves existing tracked
bytes and computed states unchanged, and resumes partial state. Returns the
`ontopunk.init/1` envelope with an added `gnosis` object:

| field | type | meaning |
|---|---|---|
| `domain` | string | resolved gnosis domain (`core` by default) |
| `keys` | array of object | `{"role": string, "fingerprint": string, "created": bool}` for `human`, `sealer`, `vocab` in that order; never seeds |
| `vocab` | object | `{"name": "ontopunk-core", "version": 1, "digest": "sha256:...", "created": bool}` |
| `statement` | object | `{"id": "kp:claim:<domain>:first-evidence", "path": string, "evidence": "sha256:...", "state": string, "created": bool}` |
| `state` | object | computed `gnosis_service.state(root, env)` result: `states`, `affected`, `proofs`, `impact` |

Text output keeps the normal `init` lines and appends a compact `gnosis:` block
with keys by role, vocabulary name@version and digest, statement id and state,
and next-step commands (`onto knowledge state`, `onto ui --repo .`, the doubt
command for the human fingerprint, and the resolve shape).

### `list_repos(env=None) -> dict` (schema `ontopunk.repos/1`)

Read-only; never writes. `env` defaults to `os.environ`; `ONTOPUNK_CONFIG_DIR`
overrides the config directory (stripped, `~`-expanded and made absolute; see
`onto repos`). Reads `repos.json`
tolerantly: a missing file is an empty list with no warning; corrupt content
returns an empty list with `warning: "corrupt repos.json: treated as empty"`;
an unreadable file returns an empty list with `warning: "cannot read
repos.json: <reason>"`. Each entry is `{"path", "name", "state"}` with `state`
in `ready`, `missing` or `uninitialized` computed on read, sorted by
`os.path.normcase` path. Returns `{"schema": "ontopunk.repos/1", "counts":
{"total", "ready", "missing", "uninitialized"}, "repos": [...], "warning":
string or null}`.

### `register_repo(root, env=None) -> dict` (schema `ontopunk.repos_change/1`)

Write to the user-level registry only (never the repository); requires an
existing directory with `memory/` (`project directory not found` / `memory/
not found (run onto init)`, exit 2). `root` must be a non-empty string without
control characters (`repository path is empty` / `repository path contains
control characters`, exit 2). The path is normalized with
`os.path.realpath(os.path.abspath(...))` and deduplicated by `os.path.normcase`;
adding an existing entry is an idempotent no-op with `changed: false` and no
write. The mutation is serialized with `repos.json.lock` (see `repos.json`) and
reads the registry strictly inside the lock: corrupt `repos.json` exits 2 with
`invalid repos.json: <detail>` and a lock timeout exits 2 with `cannot lock
repos.json: timed out`. Returns `{"schema":
"ontopunk.repos_change/1", "action": "added", "path": ..., "changed": bool}`.

### `remove_repo(path, env=None) -> dict` (schema `ontopunk.repos_change/1`)

Write to the user-level registry only; `path` validation matches
`register_repo`, and the directory need not exist. Removes the matching
normalized entry (`changed: true`) or is a no-op when absent (`changed: false`,
no write); serialization, lock timeout and strict reads are as in
`register_repo`. Returns
`{"schema": "ontopunk.repos_change/1", "action": "removed", "path": ...,
"changed": bool}`.

### `inbox(root) -> dict` (schema `ontopunk.inbox/1`)

Read-only and pure; requires `memory/` (missing exits 2). The single producer
of the inbox and count N used by CLI `onto inbox`, UI bridge `inbox` and chat
`/onto-status`. `N = P + R + D` exactly:

- `P`: pending usable candidate views (notes + snippets) from
  `.onto/notes.jsonl` and `.onto/learned/snippets.jsonl` (notes win on
  duplicate ids; malformed/invalid records skipped; suppressed ids removed) —
  the same set as `candidates --status pending`.
- `R`: pages whose working-tree state is `needs-review` or `stale`.
- `D`: pages whose state is `draft` (status not exactly `certified`,
  including invalid/missing status; lint reports structure).

Payload: `{"schema": "ontopunk.inbox/1", "counts": {"proposals": P,
"needs_review": R, "new_pages": D, "total": N}, "sections": {"proposals":
[...], "needs_review": [...], "new_pages": [...]}, "lint": [...]}`.
Sections: `needs_review` sorted by `stale` before `needs-review`, then page id;
`proposals` and `new_pages` sorted by id; no fresh page appears. Every card
carries `text`, `anchors`, `files` and `diff`:

- Proposal card: `{id, kind: "note"|"snippet", text, title, source, sources,
  domain, page_hint, anchors: [anchor strings], files, diff: [], state,
  reasons, defaults: {domain, slug, title, owner, anchors, ready, missing}}`.
  `files` holds unique anchor paths and/or the snippet `source_path`. Defaults
  resolve domain from the candidate record, owner from the domain steward in
  `memory/<domain>/_domain.md`, slug from the candidate id, title from the
  first six words and anchors from the note's stored anchors; `missing` lists
  the unresolved reasons and `ready` is true iff `missing` is empty.
- Page card: `{id, kind: "page", path, title, owner, status, state, reasons,
  text (body), anchors: [{text, path, symbol, state, exists, reasons}], files,
  diff: [{path, kind, text}], defaults}`. `diff` comes from
  `gitscan.anchor_view(root, path)` per unique anchor path. Page defaults use
  `owner` = page owner or `_domain.md` steward, `anchors` = page anchors, and
  are not ready when an anchor does not resolve.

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

### `check(root) -> dict` (schema `ontopunk.check/2`)

Read-only, working tree only, structural lint only. No `--staged` option and
no git index reads. Payload:

```json
{
  "schema": "ontopunk.check/2",
  "ok": true,
  "lint": [],
  "info": [{"page": "deploy/runbook", "rule": "needs-review", "reasons": ["anchor-changed src/deploy.py#restart_service"]}]
}
```

- `ok` is true iff `lint` is empty; informational rows never change `ok` or
  the CLI exit code.
- `lint`: structural findings as in `lint_finding` (header grammar, keys,
  status, anchor syntax/duplicates, stamp keys/formats, certified required
  stamps and at least one anchor, draft non-empty body and no stamps, domain
  file header, path/name violations). The four page sections are recommended,
  not linted.
- `info` entries are sorted by page id then rule: `rule` is `needs-review` or
  `stale` for certified pages with those states, and `unresolved-anchor` for
  pages in state `draft` (any status other than `certified`, including
  invalid/missing status) with unresolved anchors.
- Exit codes: 0 when `ok` is true (even with `info`), 1 when structural lint
  exists (stderr `onto: check failed: <n> lint error(s)`), 2 cannot judge
  (missing `memory/`, usage error, IO failure). `--json` prints the envelope
  for exits 0 and 1; `OntoError` prints `ontopunk.error/1` on exit 2.

### `note(root, text, domain=None, page=None, anchors=(), sources=()) -> dict` (schema `ontopunk.note/1`)

Write; requires `memory/` (exit 2 when missing). Steps:

1. Normalize `text` by collapsing every whitespace run to one space and
   trimming (`" ".join(text.split())`); it must then be 1..1000 characters and
   contain no control characters (no code point below 0x20 or 0x7f left after
   collapsing), else `OntoError("cannot-judge", ..., 2)` with `note text must
   be 1..1000 characters after whitespace normalization` or `note text must
   not contain control characters`.
2. Validate inputs (all invalid input exits 2, nothing written):
   - `domain` is required and must match `^[a-z0-9][a-z0-9-]*$`; missing
     `domain` exits 2 with `domain is required (use --domain)`.
   - `page`: either `<domain>/<slug>` or a bare `<slug>` with `domain` given;
     the result is stored as `<domain>/<slug>`; the page domain must equal
     `domain`.
   - at least one anchor is required (after trimming, comma-free, valid anchor
     strings, duplicates dropped keeping the first occurrence); missing
     anchors exit 2 with `at least one anchor is required (use --anchor)`.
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

### `certify_candidate(root, candidate_id, owner=None, domain=None, page=None, title=None, anchors=(), draft=False) -> dict` (schema `ontopunk.certify/1`)

Write; requires `memory/`. Never modifies the candidate record. Steps and exit
codes:

1. Validate inputs (exit 2 on failure): `owner` when given must be 1..80
   characters matching `^[A-Za-z0-9][A-Za-z0-9 ._@/+-]*$` (a safe role
   token); `domain` when given must be a valid name; `page` when given must
   be a valid slug; `title` when given must be 1..200 characters, single-line
   (no control characters) and not start with `-`; `anchors` when non-empty
   (after trimming, no `,`, valid anchor strings, duplicates dropped)
   overrides the candidate's anchors. An empty `anchors` argument falls back
   to the candidate's own anchors.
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
4. Resolve defaults: `slug = page or candidate_id` (must be a valid name);
   `domain = --domain, else the candidate record's domain` (valid name; when
   neither exists → exit 2 `domain is required (use --domain)`); `owner =
   --owner, else the domain steward in memory/<domain>/_domain.md` (when
   neither exists → exit 2 `owner is required (use --owner)`); `title =
   --title, else the first six words`; `anchors = --anchors, else the
   candidate's stored anchors`; for a certified page an empty anchor list exits
   2 with `at least one anchor is required (use --anchors)` (draft pages may
   have no anchors). Stored notes without `domain`/`anchors` remain readable,
   listable and discardable; they fail these defaults until the human supplies
   the fields.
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
9. Certified (`draft=False`): anchors are required (missing anchors are
   rejected at default resolution with exit 2). Every anchor path must exist as
   a regular file and every symbol must resolve on the working tree; otherwise
   exit 1 `validation failed: <anchor-missing <path> / symbol-missing <anchor>
   ...>` (reasons in anchor order, joined by `; `). Nothing is written on any
   validation failure. Hashes are computed from working-tree bytes
   (LF-normalized anchors, body bytes as rendered). Header canonical order:
   `title`, `owner`, `status`, `anchors`, optional `sources`,
   `certified_anchors` (`<anchor>=<hash>` in anchor order), `certified_body`,
   optional `certified_commit`. The page is re-parsed and linted; any finding
   aborts with exit 1 `validation failed: <path:line: message ...>`.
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
or `certified_anchors` lines) are not input errors here: `certify_page`
regenerates all stamps and the rewritten page is lint-checked in full before
writing, so adding, removing or renaming an anchor in the header (for example
after code moved) and running `certify_page` re-stamps the page `fresh`. The
four body section headings are recommended and never lint errors.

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

### `revise(root, target, owner=None, domain=None, page=None, title=None, anchors=(), text=None, body=None, body_file=None, draft=False) -> dict` (schema `ontopunk.revise/1`)

Write; requires `memory/`. The Edit and certify service call: edits fields
and body then certifies (or creates/keeps a draft with `--draft`) in one
atomic service call. Target routing follows `certify`: a target containing `/`
or ending in `.md` is a page target, anything else is a candidate id.

- Candidate target: `--domain`, `--page`, `--title`, `--anchors`, `--owner`
  override the same defaults as `certify_candidate`; unresolvable domain,
  owner or certified anchors exit 2. `--text` replaces the normalized candidate
  text used in the Facts bullet (1..1000 chars after whitespace normalization,
  no control characters, must not start with `-`; exit 2 on invalid text) and
  the default title follows that text; `--body-file`
  supplies a full replacement body instead of the generated template. The page
  is created, the candidate is marked promoted, and the two-write rollback
  rule of `certify_candidate` applies. `--draft` creates a draft page.
- Page target: edits `--owner`, `--title`, `--anchors` and/or body
  (`--body-file`, or `--text` as a single normalized paragraph, 1..1000 chars,
  no control characters, must not start with `-`; invalid `--text` exits 2, an
  empty body exits 1) then validates, stamps `certified`, writes the
  canonical header and fresh hashes; `--draft` demotes the page. `--domain`
  and `--page` are rejected on a page target (exit 2). Structural validation
  failures, unresolved anchors and an empty body exit 1 and write nothing.
- Envelope `ontopunk.revise/1`:

```json
{
  "schema": "ontopunk.revise/1",
  "action": "revised",
  "target": "<target argument>",
  "page": "<domain>/<slug>",
  "path": "memory/<domain>/<slug>.md",
  "status": "certified",
  "state": "fresh",
  "candidate_id": null,
  "certified_commit": null
}
```

  `status` is `"certified"` or `"draft"`, `state` is `"fresh"` or `"draft"`,
  `candidate_id` is the candidate id for a candidate target or null,
  `certified_commit` is the 7-hex HEAD or null. Body overrides are mutually
  exclusive: `--text` with `--body-file` exits 2. Validation of fields mirrors
  the CLI: names, owner 1..80 safe role token, title 1..200 single-line not
  starting with `-`, anchors as safe tokens, body non-empty and UTF-8.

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

### `page_detail(root, page_id) -> dict` (schema `ontopunk.page/1`)

Read-only; requires `memory/`. `page_id` accepts the same page target forms as
`certify_page`; an invalid target or missing page file exits 2 `unknown page:
<target>`. The payload carries the parsed header, body sections with absolute
1-based line numbers, per-anchor state with reasons and `anchor_view`, state
and state reasons, and the page's structural lint findings (a page with lint
findings is still returned; this command never exits 1). Unknown or malformed
anchors are ignored for the anchor panel and appear in `lint`.

### `list_candidates(root, status=None) -> dict` (schema `ontopunk.candidates/1`)

Read-only; requires `memory/`. Lists usable candidate records from
`.onto/notes.jsonl` and `.onto/learned/snippets.jsonl` (notes win on duplicate
ids), sorted by `id`, with per-candidate status from `.onto/decisions.json`
(promoted > dismissed > pending). `status` filters `pending`, `promoted` or
`dismissed`; any other value exits 2 `invalid candidate status: <status>`.
`counts` always describes all usable candidates regardless of the filter.

### `graph(root, domain=None) -> dict` (schema `ontopunk.graph/1`)

Read-only; requires `memory/`. Domain filter: when `domain` is given it must
be a valid name (else exit 2 `invalid domain name: <value>`) and only that
domain, its pages and their anchors are included; a valid name with no domain
directory yields empty `nodes`/`edges` and exit 0. Without a filter all domains
(including empty domain directories) and all pages are included.

### `learn(root, history=200, include=(), exclude=()) -> dict` (schema `ontopunk.learn/1`)

Write; requires `memory/`. Atomically rebuilds `.onto/learned/snippets.jsonl`
(only that file is written; missing `.onto/learned/` is created). `history`
must be a positive integer (booleans rejected, else exit 2 `history must be a
positive integer`). `include` and `exclude` must be sequences such as lists or
tuples (not strings, mappings or other iterables) of
non-empty, non-whitespace glob strings (else exit 2 `include must be a
sequence of glob patterns` / `exclude must be a sequence of glob patterns` /
`invalid include glob: <repr>` / `invalid exclude glob: <repr>`); empty
sequences mean no filter. Input validation happens before any write. Reads
`.onto/decisions.json` tolerantly (missing/corrupt means no suppression; no
warning) and drops extracted ids that are promoted or dismissed before caps.
The extractor patterns, file selection, mandatory exclusions, include/exclude
glob matching, per-commit/total caps, record fields, id formula and
determinism rules are specified verbatim in `docs/learn.md`. A write failure
raises `OntoError("cannot-judge", "cannot write .onto/learned/snippets.jsonl:
<reason>", 2)` and leaves the previous file intact.

### `brief(root, task=None, domain=None, max_chars=6000) -> dict` (schema `ontopunk.brief/1`)

Read-only and **pure**: never writes `memory/`, `.onto/` or `.onto/usage.json`.
Requires `memory/`. `task` (when not null) must be a string; it is normalized
(whitespace collapsed, trimmed); a blank task counts as no task. `domain` must
be a valid name or null; `max_chars` must be a positive integer (not bool).
Invalid input exits 2. Reads `.onto/usage.json` tolerantly; a corrupt or
unreadable file is treated as empty and reported in `warnings`. Structural lint
findings anywhere in `memory/` are counted in `lint_errors` but do not fail
the service call. Ranking, eligibility, Markdown shape and budget are specified
under Ranking and Brief.

### `record_brief(root, ids) -> dict` (schema `ontopunk.usage/1`)

Write; requires `memory/`. The only function that increments `included`.
`ids` is a sequence (not a string) of non-empty ids; duplicates collapse and
ids are sorted unique; invalid input exits 2 (`ids must be a sequence of ids`,
`invalid usage id: <repr>`). Empty `ids` performs no write and returns
`written: false`. Otherwise it loads `.onto/usage.json` tolerantly (corrupt or
unreadable file treated as empty with a warning), increments `included` by one
per id, writes the canonical file atomically, and reports warnings instead of
raising on read/write failures. See `ontopunk.usage/1` for fields and warning
composition.

### `search(root, query, domain=None, status=None, kind=None, limit=20) -> dict` (schema `ontopunk.search/1`)

Read-only; requires `memory/`. `query` must be a non-empty string (`search
query must not be empty`). `domain` must be a valid name or null; `status` must
be null or one of `certified`, `draft`, `pending` (`invalid status filter:
<value>`); `kind` must be null, `page` or `candidate` (`invalid kind: <value>`);
`limit` must be a positive integer (`limit must be a positive integer`). All
invalid input exits 2. Ranks pages and pending candidates with relevance > 0
and returns the top `limit` results; `counts` holds the pre-limit match counts.
Pages only match a `status` filter of `certified` or `draft` (their raw header
status); `status: "pending"` never matches pages (even malformed pages whose
raw status is `pending`) and matches pending candidates only. Promoted/dismissed
candidates are excluded; stale snippets may appear with state `stale` and
freshness 0. Reads usage tolerantly (warnings reported).

### `feedback(root, target, kind) -> dict` (schema `ontopunk.feedback/1`)

Write; requires `memory/`. `kind` must be `helpful` or `unhelpful` (else exit
2 `invalid feedback kind: <value>`). `target` must be an existing summarized
page id `<domain>/<slug>` or an existing candidate record id (notes or
snippets); otherwise exit 2 `unknown target: <target>`. Loads usage tolerantly,
increments the counter for the target and writes the canonical file
atomically. Read/write failures are reported as `warning` with `written:
false` (exit 0 at the CLI), never raised.

## Local state formats

### `.onto/notes.jsonl`

One JSON object per line, sorted by `id`; UTF-8 LF. Written atomically (sibling
`.tmp` then `os.replace`) by `note`; existing valid records are preserved
(unknown extra fields kept). Reading for writes is strict: a line that is not
a JSON object with a non-empty string `id` exits 2 (`invalid .onto/notes.jsonl:
line <n> ...`) and nothing is written. Read views (`review`, `certify_candidate`
lookup, `discard` lookup, candidate views, brief, search) skip malformed lines.

### `.onto/learned/snippets.jsonl`

Rebuilt atomically by `learn` (and only by `learn`): one JSON object per line,
sorted by `id` ascending, UTF-8 LF, `ensure_ascii=True`; zero snippets produce
an empty (0-byte) file. Each record has exactly these fields, in order:

| field | type | meaning |
|---|---|---|
| `id` | string | 12 hex of sha256 over `snippet\0<source_kind>\0<source_path>\0<source_ref>\0<normalized_text>` |
| `kind` | string | `"snippet"` |
| `source_kind` | string | `"doc"`, `"comment"` or `"commit"` |
| `source_path` | string | repo-relative POSIX path for `doc`/`comment`; `""` for `commit` |
| `source_ref` | string | `path:line` (1-based) for `doc`/`comment`; full 40-hex commit sha for `commit` |
| `source_sha256` | string | full lowercase sha256 hex of LF-normalized file bytes for `doc`/`comment`; full 40-hex commit sha for `commit` |
| `source_time` | int | committer Unix time of the last commit touching `source_path` (`0` when untracked or not committed); commit committer time for `commit` |
| `text` | string | whitespace-collapsed, trimmed extracted line |
| `term` | string | short label parsed from the line, or `""` |

Malformed lines are skipped by read views. Promoted and dismissed ids are
never written by `learn`. The full extraction rules are in `docs/learn.md`.

### Usable candidate views (brief, search, candidates)

A candidate record is **usable** when it has a non-empty string `id`, a string
`text` whose whitespace-collapsed, trimmed form is non-empty and contains no
control characters, and (snippets) a non-empty `source_ref` without control
characters. Unusable records are skipped by the read views; `review`'s
`pending_candidates` count remains the tolerant record count from M1.

- Status: `promoted` when the id is a key of `decisions.promoted`, else
  `dismissed` when in `decisions.dismissed`, else `pending`. Promoted wins if
  both.
- Snippet state: `source_kind == "commit"` is always `fresh` (freshness 2).
  Otherwise `source_path` must be a safe relative POSIX path (non-empty, no
  backslash, no leading `/`, no empty/`.`/`..` segments, no control
  characters); the file must exist in the working tree and the full lowercase
  sha256 hex of its LF-normalized bytes must equal the string `source_sha256`;
  then `fresh` (freshness 2), else `stale` (freshness 0) with reason
  `source-missing <source_path>` (a non-empty `source_path` string that is
  unsafe, trimmed), `source-missing <unknown>` (`source_path` missing, empty
  or not a string) or `source-changed <source_path>` (hash mismatch or
  missing/invalid `source_sha256`). Note candidates are always `fresh`,
  reasons empty.
- Note domain is `domain` if present/non-empty, else the domain segment of
  `page` when it contains `/`, else null. Snippet domain is null. `source` is
  `commit <created_commit>` when a non-empty note `created_commit` exists,
  else `uncommitted`; for snippets it is `source_ref`. `title` is the default
  candidate title (first six words of the text, max 60 chars). `sources` is
  the note's `sources` list, or `[source_ref]` for snippets. `anchors` is the
  note's `anchors` list (unvalidated hints), `[]` for snippets.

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
newline, atomically. Read views use a tolerant read: missing, unreadable,
malformed or wrongly typed parts are ignored (`review`'s `pending_candidates`,
candidate status, brief, search, learn).

### `.onto/usage.json`

```json
{"format": 1, "counts": {"<id>": {"included": 0, "helpful": 0, "unhelpful": 0}}}
```

- Counters are per page id or candidate id; `included` counts brief inclusions
  (`record_brief` is the only writer), `helpful`/`unhelpful` come from
  `feedback`. All three counters are non-negative integers; missing counter
  keys in a file read as 0.
- Tolerant read (`load_usage`): missing file is an empty usage with no warning.
  Any other read error returns an empty usage with warning `cannot read
  .onto/usage.json: <reason>`. A file that is not UTF-8 JSON, not an object,
  `format` not integer `1` (booleans rejected), `counts` not an object, an id
  not a non-empty string, an entry not an object, or a counter not a
  non-negative integer (booleans rejected) returns an empty usage with warning
  `corrupt .onto/usage.json: treated as empty`.
- Canonical write (`record_brief`, `feedback`): `{"format": 1, "counts": ...}`
  with ids sorted and each entry containing all three counters, one JSON line
  plus newline, UTF-8 LF, through `store.write_atomic` (sibling `.tmp` then
  `os.replace`, missing `.onto/` created). IO failures raise `OntoError(
  "cannot-judge", "cannot write .onto/usage.json: <reason>", 2)` inside the
  usage helpers; `record_brief` and `feedback` catch it and report it as a
  warning with `written: false` instead of failing the command.
- Warning composition in `ontopunk.usage/1` and `ontopunk.feedback/1`: a
  single `warning` string or null, made of the read warning (if any) and the
  write failure message joined by `; `. The CLI prints one `onto: warning:
  <warning>` line on stderr per distinct warning and keeps exit 0.

### `repos.json` (user-level repository registry)

Stored in the app config directory by default (never inside a repository); see
`onto repos` for the OS paths. `ONTOPUNK_CONFIG_DIR` is stripped, whitespace-only
values are ignored, `~` is expanded and relative values are resolved to an
absolute path against the current working directory. Canonical file (UTF-8 LF,
`ensure_ascii=True`, two-space indent, trailing newline):

```json
{
  "format": 1,
  "repos": [
    {"path": "/srv/alpha"}
  ]
}
```

- `format` must be integer `1` (booleans rejected); `repos` is a list of
  objects with a non-empty string `path` without control characters that is
  absolute (`os.path.isabs`).
- On write paths are normalized with `realpath(abspath(...))`, deduplicated by
  `os.path.normcase` and sorted by `os.path.normcase`; reads keep the first of
  duplicate `normcase` paths and return the sorted list. States are computed on
  read, never pruned: `ready` (directory and `memory/` exist), `missing`
  (directory absent), `uninitialized` (directory exists without `memory/`).
- Tolerant read (`list_repos`): missing file = empty list, no warning; invalid
  content (not UTF-8, invalid JSON, non-object root, `format` not 1, `repos`
  not a list, entry not an object, entry without a valid path, relative path) =
  empty list with warning `corrupt repos.json: treated as empty`; other OSError
  = empty list with warning `cannot read repos.json: <reason>`.
- Strict read (`register`/`unregister`): missing file = empty list; invalid
  content raises `OntoError("cannot-judge", "invalid repos.json: <detail>", 2)`
  (`not UTF-8`, `invalid JSON`, `not a JSON object`, `format is not 1`, `repos
  is not a list`, `entry is not an object`, `entry has no valid path`, `path
  is not absolute`); other OSError raises `cannot read repos.json: <reason>`.
- Mutations (`register`/`unregister`) acquire `repos.json.lock` with
  `os.open(..., O_CREAT | O_EXCL)` in the config directory (bounded 5 s retry
  with 0.02 s sleeps; locks older than 30 s are treated as stale and removed;
  the ownership token is checked on release; strict re-read happens inside the
  lock), then write a unique sibling temp file created with
  `tempfile.mkstemp(prefix="repos.json.", suffix=".tmp", dir=config_dir)`,
  replace `repos.json` with `os.replace`, remove the temp file on failure and
  release the lock in `finally`. Lock acquisition failures raise `cannot lock
  repos.json: <reason>` (`cannot lock repos.json: timed out` after 5 s, exit 2);
  write failures raise `cannot write repos.json: <reason>` (exit 2). `onto init`
  catches any `OntoError` from registration and prints `onto: warning:
  <message>` on stderr, keeping exit 0.

### Atomic writes

`note`, `certify_candidate`, `certify_page`, `demote_page`, `revise`,
`discard`, `record_brief`, `feedback` and `learn` write through
`ontopunk/core/store.py:write_atomic`: bytes go to a sibling `<name>.tmp` file
and are then moved over the target with `os.replace`. Missing parent
directories (`memory/<domain>/`, `.onto/`, `.onto/learned/`) are created. IO failures raise
`OntoError("cannot-judge", "cannot write <relative path>: <reason>", 2)` and
leave no `.tmp` file behind. Validation failures happen before any file is
touched. `register_repo` and `remove_repo` (`onto repos add/remove`) write only
the user-level `repos.json` in the app config directory, never a repository
file; they do not use `store.write_atomic`: each mutation takes `repos.json.lock`
and writes a unique `mkstemp` temp file in the same directory plus `os.replace`
(see `repos.json`). The CLI `onto init` calls
`register_repo` best-effort after the scaffold and turns failures (including a
lock timeout) into an `onto: warning:` line (exit 0). The one two-file write, `certify_candidate`
(and `revise` on a candidate target), removes the new page file best-effort if
the subsequent `.onto/decisions.json` write fails (an empty `memory/<domain>/`
directory may remain) before re-raising the same `OntoError`. `brief`,
`search`, `check`, `inbox`, `list_repos` and the page/candidates/graph views
never write. `learn` writes only `.onto/learned/snippets.jsonl`.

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
`memory/<valid-domain>/_domain.md` (including top-level `memory/_domain.md`
and `memory/d/sub/_domain.md`), hidden files and directories (leading `.`),
non-regular files, and names not ending in `.md` (including uppercase `*.MD`).
A `.md` file with an invalid domain or page name, or at a
non-`memory/<domain>/<slug>.md` path such as `memory/top.md` or
`memory/d/sub/p.md`, produces lint findings only; this includes
`memory/<invalid-domain>/_domain.md`, which reports `invalid domain name:
<name>` at line 1.

### `lint_finding`

| field | type | meaning |
|---|---|---|
| `path` | string | repo-relative POSIX path |
| `line` | int | 1-based line number: 1 for path/file-level and missing-key findings, the key line for header findings, the body start line (closing `---` line + 1) for draft empty-body findings |
| `message` | string | finding text |

Findings are sorted by `(path, line, message)` and never include anchor
existence, hash mismatches or body headings. Text lines render as
`path:line: message`.

### `info`

| field | type | meaning |
|---|---|---|
| `page` | string | page id `<domain>/<slug>` |
| `rule` | string | `"needs-review"` or `"stale"` for certified pages; `"unresolved-anchor"` for pages in state `draft` (any non-certified status) with unresolved anchors |
| `reasons` | array of string | state/freshness reason strings for that page (`anchor-changed <anchor>`, `body-changed`, `anchor-missing <path>`, `symbol-missing <anchor>`, unresolved-anchor reasons) |

Informational rows never change `ontopunk.check/2` `ok` or the CLI exit code.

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

## Ranking, brief and search

### Tokenizer and weights

- **Tokenization** (`ranking.tokenize`): lowercase, split on runs of
  non-alphanumeric characters (Unicode letters/digits; `_` splits), keep tokens
  of length 2+, drop the fixed English stopword list in `ranking.py`
  (`STOPWORDS`). No stemming (so `refund` and `refunds` are different tokens).
- **Distinct query tokens**: sorted unique tokens of the task/query. Normalized
  query phrase: lowercase, whitespace collapsed, trimmed. Phrase matching is
  case-insensitive substring match with alphanumeric token boundaries on both
  sides.
- **Page relevance** (`score` = relevance):
  - `+20` (component `phrase`) when the normalized query contains the page's
    normalized `title` (when non-empty) or normalized `<domain>/<slug>` as a
    whole phrase.
  - Per distinct query token: `+10` (`title`) if the token is in the tokens of
    title + domain + slug; `+4` (`body`) if in the tokens of the body; `+2`
    (`anchors`) if in the tokens of any anchor path (symbols are not scored).
    Bonuses add when a token matches several places.
- **Candidate relevance**:
  - Per distinct query token: `+6` (`tokens`) if the token is in the tokens of
    the note text, or for snippets in the tokens of `text`, `term` or
    `source_path`.
  - `+10` (`note_reference`, notes only, once) when the note references a
    **matched page**. Matched pages are the pages with page relevance > 0 for
    the same query under the same filters (domain filter, and the search
    `--status` filter when given); the set is computed from the pages
    independent of `--kind`. The bonus applies when the note's `page` field
    equals a matched page id, or its `domain` field equals the domain of a
    matched page (the candidate-view note domain: explicit field, else the
    domain segment of `page`). It is granted once per note even when both
    match, and never to snippets. No bonus is granted when the referenced page
    or domain does not exist or does not match, or when no page matched;
    without a task/query the matched set is empty. Because relevance sorts
    first, a note attached to a matched page can rank above that page in
    `search`; in `brief` modeled pages still render before candidates.
- **Components**: every item/result carries six integer components
  `{"phrase", "title", "body", "anchors", "tokens", "note_reference"}` (zeros
  where not applicable); `score` is their sum.
- **Tier**: certified page 2; any other page (draft/invalid status) 1;
  candidate 0.
- **Freshness**: page `fresh` 2, page `draft`/`needs-review` 1, page `stale`
  0; candidate fresh (note, or snippet with `source_kind == "commit"` or
  matching `source_sha256`) 2, stale snippet 0.
- **Usage terms**: `helpful_net = helpful - unhelpful`, `included` from
  `.onto/usage.json` for the item's id (0 when absent). Feedback and usage only
  break ties inside the same relevance, tier and freshness: they never lift a
  draft above a certified page or a candidate above a page.
- **Result key**: `(relevance desc, tier desc, freshness desc, helpful_net
  desc, included desc, id asc)`.
- **Relevance zero**: excluded when a task or query is given; without a task
  all pages are eligible (brief) and candidates with relevance 0 are eligible
  in the brief too. Search always has a query.

### Brief assembly (`ontopunk.brief/1`)

- Scope: pages with `domain == domain` when a domain filter is given (else
  all); candidates are usable candidate views with `domain == domain` (snippets
  have null domain and are excluded under a domain filter).
- `counts`: `pages` = pages in scope; `certified` = fresh + needs-review +
  stale pages; `draft` = pages with state `draft`; `needs_review` and `stale`
  by state; `candidates` = number of pending usable candidates in scope
  (regardless of snippet freshness, relevance, duplicates or cap).
- Eligible pages: all in scope, except when a task is given only those with
  relevance > 0. Ranked by the result key. Certified pages render under
  `## Certified memory`, other pages under `## Draft memory (not certified)`;
  budget selection and the `items` array use the combined page rank order.
- Eligible candidates: status `pending`, freshness 2 (stale snippets and
  promoted/dismissed candidates excluded), relevance > 0 when a task is given,
  text not equal (after whitespace collapse) to the text of any `- ` bullet
  line in any page in scope; ranked by the result key; at most 5 kept. They
  render as `- [<id>] <text> (<source>)` under `## Learned candidates
  (unverified)` where `<source>` is `commit <sha>` or `uncommitted` for notes
  and `source_ref` for snippets.
- **Markdown shape** (UTF-8 LF, trailing newline):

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

- **Page block**:

```text
### <id> — <title> [<status or ->, <state>]
Owner: <owner or -> | Anchors: <comma-joined anchors or none>
Warning: <reasons joined by "; ">            (only needs-review/stale with reasons)
<each non-blank body line, right-stripped>
Source: memory/<domain>/<slug>.md:<line>
```

  The `Source:` line follows every non-blank body line (including `##` heading
  lines), using the absolute 1-based file line. `title` falls back to the page
  id when null.
- **Budget** (`max_chars`, default 6000): the header (title line, Task, Memory
  counts line) is always kept; every section heading is always emitted; empty
  sections show `(none)`. Processing order is ranked pages then ranked
  candidates. Every item starts in the document as its omitted line `- <id>
  [<state>]` under `## Omitted (budget)`, so the all-omitted document is the
  initial rendered state and omitted lines always count toward the budget.
  Each item is then visited once in rank order:
  - if replacing its omitted line with the full item block keeps the rendered
    document length <= `max_chars`, it is included in full;
  - otherwise, if the item's alone-document (header, all section headings,
    this item's full block, no omitted lines) already exceeds `max_chars`, the
    item is oversized: the largest prefix of its block lines such that
    replacing its omitted line with that prefix plus an extra `[truncated]`
    line keeps the document <= `max_chars` is included with `truncated: true`
    (at least one line; a candidate block is one line and therefore cannot be
    shortened, so an oversized candidate stays omitted);
  - otherwise the item stays omitted (a later, smaller item can still fit, in
    rank order first-fit).
  The final Markdown is the rendered state after the pass; it is <=
  `max_chars` whenever the baseline header + section headings + all omitted
  lines fit. If that fixed baseline alone exceeds `max_chars`, the header,
  counts line, section headings and omitted lines are still emitted. The
  header and counts line are never dropped.
- **`items`**: included items (pages in page rank order, then candidates in
  candidate rank order), including truncated ones with `truncated: true`;
  omitted-by-budget items are not in `items`. Items excluded for relevance 0,
  duplicate text, staleness, decision status or the 5-candidate cap appear in
  neither `items` nor `omitted`.
- **`omitted`**: `{"id": <id>, "reason": "budget"}` in item rank order.
- **Item fields**: page `body` is the body text with trailing newlines
  removed; `citations` lists one `memory/<domain>/<slug>.md:<line>` per
  non-blank body line in order. `body` and `citations` always describe the
  whole page, independent of budget truncation: for an item with `truncated:
  true` the Markdown block renders only a line-boundary prefix (plus
  `[truncated]`) while `body`/`citations` stay complete.
  Candidate `body` is the normalized text, `citations` empty, `unverified`
  true. `title` is string, `anchors` are page anchor texts (candidate `[]`),
  `reasons` are state reasons (candidate `[]`), `status` is the raw page
  header status or `"pending"` for candidates, `state` is the page state or
  `"fresh"` for candidates, `tier` 2/1/0.
- **`warnings`**: usage read warnings (corrupt/unreadable `.onto/usage.json`).
  `lint_errors` is the number of structural lint findings in `memory/` (all
  domains). The brief never writes usage; `record_brief` does.

## States and reasons

Computed against the working-tree snapshot. Hash = first 12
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
valid syntax); lint reports `certified page requires at least one anchor`
(line 1), and candidate default resolution requires anchors (exit 2). Draft
pages may have no anchors. Re-certifying a `needs-review` page with
`certify_page` regenerates fresh hashes (`fresh`). Editing the page's `anchors`
line (adding, removing or renaming anchors to point at existing code) and
running `certify_page` also regenerates every stamp and makes the page `fresh`;
stale or mismatched old stamp entries never block re-certification. Deleting an
anchor file makes the page `stale`, and re-certifying while that anchor is
still missing fails with exit 1 until the anchor is restored or the page's
`anchors` line is edited to existing code. Demoting with `onto certify <page>
--draft` removes the stamps and the page becomes a draft ("New pages" in the
inbox); freshness states are informational and never block a commit.

### `anchor_view` (page detail anchor panel)

For each valid anchor in `page_detail`:

- `anchor_view.kind = "diff"` with `text` = stdout of `git diff --no-color
  HEAD -- <path>` (CRLF normalized to LF, trailing newlines trimmed with
  `.rstrip("\n")`; other trailing whitespace such as spaces on a diff line is
  preserved) when the output is non-empty;
- else `"commit"` with `text` = the single line `<short-sha> <subject>` from
  `git log -1 --format=%h %s -- <path>` when the path has a commit;
- else `"none"` with `text: null`.

The git view is only computed when `root` is the repository top level (same
top-level check as `HEAD` stamps); non-git directories and subdirectories yield
`{"kind": "none", "text": null}` without error. Untracked paths with no commit
and git failures also yield `none`. The view is read-only; `git diff HEAD`
includes staged and unstaged changes against `HEAD`; the diff of a tracked file
deleted from the worktree is still shown as `diff`.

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

### `ontopunk.check/2`

| field | type | meaning |
|---|---|---|
| `schema` | string, exactly `"ontopunk.check/2"` | |
| `ok` | bool | true iff structural `lint` is empty; `info` never fails |
| `lint` | array of `lint_finding` | structural findings for pages and `_domain.md` files in the working tree |
| `info` | array of `info` | informational freshness/unresolved-anchor rows sorted by page id then rule |

Exit 0 when `ok` is true (even with `info`); exit 1 when `ok` is false; exit 2
when the check cannot be judged (missing `memory/`, IO failure, usage error).
Breaking change from `ontopunk.check/1`: `snapshot`, `committed`, `violations`
and `warnings` are removed.

### `ontopunk.init/1`

| field | type | meaning |
|---|---|---|
| `schema` | string, exactly `"ontopunk.init/1"` | |
| `created` | array of string | paths created in order |
| `existing` | array of string | paths that already existed |
| `gitignore` | string | `"created"`, `"updated"` or `"unchanged"` |
| `domain` | string or null | the requested domain or null |
| `gnosis` | object (optional) | present only for `onto init --gnosis` / `init_gnosis`: `domain`, `keys`, `vocab`, `statement`, `state` as documented under `init_gnosis` |

### `ontopunk.repos/1`

| field | type | meaning |
|---|---|---|
| `schema` | string, exactly `"ontopunk.repos/1"` | |
| `counts` | object | `{"total": int, "ready": int, "missing": int, "uninitialized": int}` over `repos` |
| `repos` | array of objects | `{"path": string, "name": string, "state": string}` sorted by `normcase` path; `state` is `"ready"`, `"missing"` or `"uninitialized"`; `name` is the path basename (or the path when empty) |
| `warning` | string or null | read warning (`corrupt repos.json: treated as empty` or `cannot read repos.json: <reason>`), else null |

### `ontopunk.repos_change/1`

| field | type | meaning |
|---|---|---|
| `schema` | string, exactly `"ontopunk.repos_change/1"` | |
| `action` | string | `"added"` for `register_repo`, `"removed"` for `remove_repo` |
| `path` | string | normalized registry path added, matched or looked up |
| `changed` | bool | true when the registry was written; false on idempotent no-op |

### `ontopunk.inbox/1`

| field | type | meaning |
|---|---|---|
| `schema` | string, exactly `"ontopunk.inbox/1"` | |
| `counts` | object | `{"proposals": int, "needs_review": int, "new_pages": int, "total": int}` with `total = proposals + needs_review + new_pages` |
| `sections` | object | `{"proposals": [proposal card], "needs_review": [page card], "new_pages": [page card]}` sorted as specified under `inbox(root)` |
| `lint` | array of `lint_finding` | structural findings in `memory/` |

### `ontopunk.revise/1`

| field | type | meaning |
|---|---|---|
| `schema` | string, exactly `"ontopunk.revise/1"` | |
| `action` | string | `"revised"` |
| `target` | string | target argument as passed |
| `page` | string | page id `<domain>/<slug>` |
| `path` | string | repo-relative POSIX `memory/<domain>/<slug>.md` |
| `status` | string | resulting page status: `"certified"` or `"draft"` |
| `state` | string | resulting state: `"fresh"` for certified, `"draft"` for draft |
| `candidate_id` | string or null | candidate id for a candidate target, null for a page target |
| `certified_commit` | string or null | 7-hex HEAD written into `certified_commit`, or null for drafts |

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

### `ontopunk.page/1`

| field | type | meaning |
|---|---|---|
| `schema` | string, exactly `"ontopunk.page/1"` | |
| `id` | string | `<domain>/<slug>` |
| `domain` | string | domain name |
| `slug` | string | page slug |
| `path` | string | `memory/<domain>/<slug>.md` |
| `state` | string | page state `fresh`/`needs-review`/`stale`/`draft` |
| `reasons` | array of string | state reasons |
| `header` | object | parsed header (see below) |
| `sections` | array of section objects | body sections with absolute line numbers (see below) |
| `anchors` | array of anchor objects | valid parsed anchors with per-anchor state and view (see below) |
| `lint` | array of `lint_finding` | structural lint findings for this page |

`header`:

| field | type | meaning |
|---|---|---|
| `title` | string or null | header `title` |
| `owner` | string or null | header `owner` |
| `status` | string or null | raw header `status` |
| `anchors` | array of string | raw anchor items as written |
| `sources` | array of string | source items |
| `certified_anchors` | array of string | raw stamp entries as written |
| `certified_body` | string or null | raw body hash |
| `certified_commit` | string or null | raw commit stamp |

Section object: `{"name": string or null, "heading": string or null, "line":
int, "lines": [{"line": int, "text": string}]}`. A canonical `## Facts`,
`## Decisions`, `## Invariants and traps` or `## Open questions` line starts a
section with its name and heading text; non-blank lines before the first
canonical heading form a preamble section with `name`/`heading` null. Blank
lines are skipped; `line` is absolute 1-based; `text` is right-stripped.

Anchor object:

| field | type | meaning |
|---|---|---|
| `anchor` | string | full anchor text |
| `path` | string | anchor path |
| `symbol` | string or null | symbol segment or null |
| `state` | string | `fresh` (certified, resolves, stamp matches), `changed` (certified, resolves, stamp missing/mismatched), `missing` (path missing or symbol unresolved), `draft` (non-certified page, anchor resolves) |
| `exists` | bool | anchor path exists as a regular file in the worktree |
| `reasons` | array of string | `anchor-missing <path>`, `symbol-missing <anchor>`, `anchor-changed <anchor>` or empty |
| `anchor_view` | object | `{"kind": "diff"|"commit"|"none", "text": string or null}` |

### `ontopunk.candidates/1`

| field | type | meaning |
|---|---|---|
| `schema` | string, exactly `"ontopunk.candidates/1"` | |
| `status_filter` | string or null | requested `pending`/`promoted`/`dismissed` filter or null |
| `counts` | object | `{"pending": int, "promoted": int, "dismissed": int, "total": int}` over all usable candidates |
| `candidates` | array of candidate objects | usable candidates sorted by `id`, filtered by status |

Candidate object:

| field | type | meaning |
|---|---|---|
| `id` | string | candidate id |
| `kind` | string | `"note"` or `"snippet"` |
| `status` | string | `"pending"`, `"promoted"` or `"dismissed"` |
| `state` | string | `"fresh"` or `"stale"` (snippet staleness) |
| `reasons` | array of string | stale reasons |
| `text` | string | normalized candidate text |
| `title` | string | default title (first six words, max 60 chars) |
| `source` | string | note `commit <sha>` or `uncommitted`; snippet `source_ref` |
| `sources` | array of string | note `sources` or `[source_ref]` for snippets |
| `domain` | string or null | note domain (field or page segment), null for snippets |
| `page` | string or null | note target page hint |
| `promoted_page` | string or null | `decisions.promoted[id]` when promoted, else null |
| `anchors` | array of string | note anchor hints, `[]` for snippets |
| `created_commit` | string or null | note `created_commit` |
| `term` | string or null | snippet `term` |
| `source_kind` | string or null | snippet `source_kind` |
| `source_path` | string or null | snippet `source_path` |
| `source_ref` | string or null | snippet `source_ref` |

### `ontopunk.graph/1`

| field | type | meaning |
|---|---|---|
| `schema` | string, exactly `"ontopunk.graph/1"` | |
| `domain_filter` | string or null | requested `--domain` filter or null |
| `nodes` | array of node objects | domains (name order), pages (id order), anchors (anchor text order) |
| `edges` | array of edge objects | sorted by edge `id` |

Node objects:

| `type` | fields |
|---|---|
| `domain` | `id` `"domain:<name>"`, `type` `"domain"`, `label` name, `name`, `steward` string or null, `scope` string or null |
| `page` | `id` `"page:<domain>/<slug>"`, `type` `"page"`, `label` (title or page id), `page`, `domain`, `slug`, `path`, `title` string or null, `status` string or null, `state`, `reasons` array of string |
| `anchor` | `id` `"anchor:<anchor>"`, `type` `"anchor"`, `label` anchor, `anchor`, `path`, `symbol` string or null, `missing` bool |

Edge object: `{"id": "edge:<source>-><target>", "source": string, "target":
string, "kind": "domain-page" | "page-anchor"}`. Every included page gets one
domain edge and one edge per valid anchor. Anchor nodes are deduplicated by
full anchor text, so a file (or symbol) anchor used by several pages is one
shared anchor node with several incoming edges. `missing` is true when the
anchor path is missing or its symbol does not resolve on the worktree.

### `ontopunk.brief/1`

| field | type | meaning |
|---|---|---|
| `schema` | string, exactly `"ontopunk.brief/1"` | |
| `task` | string or null | normalized task, null when absent/blank |
| `domain` | string or null | domain filter or null |
| `max_chars` | int | requested budget |
| `counts` | object | `{"pages", "certified", "draft", "needs_review", "stale", "candidates"}` ints as defined under Brief assembly |
| `markdown` | string | rendered brief, UTF-8 LF, trailing newline |
| `items` | array of brief item objects | included items in rank order (pages then candidates) |
| `omitted` | array of objects | `{"id": string, "reason": "budget"}` in rank order |
| `warnings` | array of string | usage read warnings |
| `lint_errors` | int | structural lint findings in `memory/` |

Brief item object:

| field | type | meaning |
|---|---|---|
| `id` | string | page id or candidate id |
| `kind` | string | `"page"` or `"candidate"` |
| `status` | string or null | raw page header status, or `"pending"` for candidates |
| `tier` | int | 2 certified page, 1 other page, 0 candidate |
| `state` | string | page state or `"fresh"` for candidates |
| `title` | string | page title or page id; candidate default title |
| `body` | string | page body without trailing newlines, or candidate text |
| `source` | string | page path; candidate source label (`commit <sha>` / `uncommitted` / `source_ref`) |
| `anchors` | array of string | page anchor texts; `[]` for candidates |
| `reasons` | array of string | page state reasons; `[]` for candidates |
| `score` | int | relevance (`sum(components)`) |
| `components` | object | six integer keys `phrase`, `title`, `body`, `anchors`, `tokens`, `note_reference` |
| `citations` | array of string | page body line citations `memory/<d>/<s>.md:<line>`; `[]` for candidates |
| `unverified` | bool | true for candidates, false for pages |
| `truncated` | bool | true when the Markdown item was truncated to fit the budget |

### `ontopunk.search/1`

| field | type | meaning |
|---|---|---|
| `schema` | string, exactly `"ontopunk.search/1"` | |
| `query` | string | query as passed |
| `tokens` | array of string | sorted distinct query tokens |
| `domain` | string or null | domain filter or null |
| `status` | string or null | status filter or null |
| `kind` | string or null | kind filter or null |
| `limit` | int | requested limit |
| `counts` | object | `{"pages": int, "candidates": int, "total": int}` matches before `limit` |
| `results` | array of search result objects | ranked by result key, at most `limit` |
| `warnings` | array of string | usage read warnings |

Search result object:

| field | type | meaning |
|---|---|---|
| `kind` | string | `"page"` or `"candidate"` |
| `id` | string | page id or candidate id |
| `title` | string | page title or page id; candidate default title |
| `status` | string or null | page raw header status; `"pending"` for candidates |
| `state` | string | page state; candidate `"fresh"` or `"stale"` |
| `domain` | string or null | page domain; note domain; null for snippets |
| `path` | string or null | page path; null for candidates |
| `source` | string | page path; candidate source label |
| `score` | int | relevance |
| `components` | object | six integer relevance components |
| `tier` | int | 2/1/0 |
| `freshness` | int | 2/1/0 |
| `helpful_net` | int | `helpful - unhelpful` |
| `included` | int | usage `included` |
| `reasons` | array of string | state or stale-snippet reasons |
| `unverified` | bool | false for pages, true for candidates |

### `ontopunk.feedback/1`

| field | type | meaning |
|---|---|---|
| `schema` | string, exactly `"ontopunk.feedback/1"` | |
| `target` | string | page id or candidate id |
| `target_kind` | string | `"page"` or `"candidate"` |
| `kind` | string | `"helpful"` or `"unhelpful"` |
| `written` | bool | true when `.onto/usage.json` was written |
| `warning` | string or null | combined read/write warning |
| `counters` | object | `{"included", "helpful", "unhelpful"}` for the target after the update when written, else the loaded pre-update counters |

### `ontopunk.usage/1`

| field | type | meaning |
|---|---|---|
| `schema` | string, exactly `"ontopunk.usage/1"` | |
| `ids` | array of string | sorted unique ids requested |
| `written` | bool | true when `.onto/usage.json` was written |
| `warning` | string or null | combined read/write warning |
| `counts` | object | full usage counts map `id -> {"included", "helpful", "unhelpful"}` (updated when written, else loaded) |

### `ontopunk.learn/1`

| field | type | meaning |
|---|---|---|
| `schema` | string, exactly `"ontopunk.learn/1"` | |
| `history` | int | requested commit history limit |
| `include` | array of string | requested include globs in order |
| `exclude` | array of string | requested exclude globs in order |
| `path` | string | exactly `".onto/learned/snippets.jsonl"` |
| `counts` | object | `{"total": int, "doc": int, "comment": int, "commit": int, "suppressed": int}`; `total = doc + comment + commit` (after caps), `suppressed` = extracted candidate lines skipped because their id was promoted/dismissed |
| `snippets` | array of snippet objects | the written records, sorted by `id`, same fields and values as the JSONL lines |

Snippet object: `{"id", "kind": "snippet", "source_kind": "doc"|"comment"|"commit",
"source_path", "source_ref", "source_sha256", "source_time", "text", "term"}`
(see `.onto/learned/snippets.jsonl` for field meanings and the id formula).

### `ontopunk.install_chat/1`

| field | type | meaning |
|---|---|---|
| `schema` | string, exactly `"ontopunk.install_chat/1"` | |
| `home` | string | home directory passed with `--home` or the current user home |
| `entries` | array of objects | `{"kind": "rule"\|"command", "tool", "name", "path", "status"}` in visitation order (5 rules then 6 commands x 5 tools by default); `name` is null for rules and the slash command name for commands |
| `counts` | object | `{"wrote": int, "up_to_date": int, "skipped": int}` derived from entry statuses |
| `message` | string or null | `--rules-only with --no-agent-rules does nothing` for the no-op, else null |

### `ontopunk.error/1`

| field | type | meaning |
|---|---|---|
| `schema` | string, exactly `"ontopunk.error/1"` | |
| `category` | string | `"violation"` (exit 1) or `"cannot-judge"` (exit 2) |
| `message` | string | human-readable reason, repeated on stderr by the CLI |
| `exit_code` | int | 1 for `"violation"`, 2 for `"cannot-judge"` |

## Write error mapping (M2–M4)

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
| missing anchors for certified candidate | cannot-judge | 2 | `at least one anchor is required (use --anchors)` |
| missing `--domain` on note | cannot-judge | 2 | `domain is required (use --domain)` |
| missing `--anchor` on note | cannot-judge | 2 | `at least one anchor is required (use --anchor)` |
| `--text` and `--body-file` together | cannot-judge | 2 | `--text and --body-file are mutually exclusive` |
| unreadable or non-UTF-8 body file | cannot-judge | 2 | `cannot read body file <path>: <reason>` / `body file is not UTF-8: <path>` |
| invalid owner / title | cannot-judge | 2 | `invalid owner: <value>` / `invalid title: <value>` |
| unknown candidate | cannot-judge | 2 | `unknown candidate: <id>` |
| unknown page target or missing page file | cannot-judge | 2 | `unknown page: <target>` |
| missing domain for candidate | cannot-judge | 2 | `domain is required (use --domain)` |
| candidate already promoted | cannot-judge | 2 | `candidate already promoted: <id> -> <page>` |
| candidate dismissed and certifying it | cannot-judge | 2 | `candidate is dismissed: <id>` |
| malformed candidate record | cannot-judge | 2 | `invalid candidate record: <id>` |
| corrupt `decisions.json` / `notes.jsonl` on write | cannot-judge | 2 | `invalid .onto/decisions.json: <detail>` / `invalid .onto/notes.jsonl: ...` |
| page target already exists (candidate promotion) | violation | 1 | `page already exists: memory/<domain>/<slug>.md` |
| validation failure (anchors, symbols, lint, empty body) | violation | 1 | `validation failed: <reason(s)>` |
| unsupported option combination on page target | cannot-judge | 2 | see `onto certify` target routing |
| invalid task / max_chars for brief | cannot-judge | 2 | `task must be a string` / `max_chars must be a positive integer` |
| invalid record_brief ids | cannot-judge | 2 | `ids must be a sequence of ids` / `invalid usage id: <repr>` |
| empty search query | cannot-judge | 2 | `search query must not be empty` |
| invalid search filters | cannot-judge | 2 | `invalid status filter: <value>` / `invalid kind: <value>` / `limit must be a positive integer` |
| invalid feedback kind / unknown target | cannot-judge | 2 | `invalid feedback kind: <value>` / `unknown target: <value>` |
| invalid candidate status filter | cannot-judge | 2 | `invalid candidate status: <value>` |
| invalid domain filter for brief/search/graph | cannot-judge | 2 | `invalid domain name: <value>` |
| invalid learn `history` | cannot-judge | 2 | `history must be a positive integer` |
| invalid learn include/exclude | cannot-judge | 2 | `include must be a sequence of glob patterns` / `exclude must be a sequence of glob patterns` / `invalid include glob: <repr>` / `invalid exclude glob: <repr>` |
| learn write failure | cannot-judge | 2 | `cannot write .onto/learned/snippets.jsonl: <reason>` |
| empty or whitespace repository path for repos add/remove | cannot-judge | 2 | `repository path is empty` |
| repository path with control characters | cannot-judge | 2 | `repository path contains control characters` |
| `onto repos add` on a missing directory or directory without `memory/` | cannot-judge | 2 | `project directory not found` / `memory/ not found (run onto init)` |
| corrupt `repos.json` on repos add/remove | cannot-judge | 2 | `invalid repos.json: <detail>` |
| unreadable or unwritable `repos.json` | cannot-judge | 2 | `cannot read repos.json: <reason>` / `cannot write repos.json: <reason>` |
| `repos.json` lock timeout | cannot-judge | 2 | `cannot lock repos.json: timed out` |
| registry failure during `onto init` | (warning only) | 0 | `onto: warning: <message>` on stderr; init envelope unchanged |

The commit gate (staged index checks, index reads, gate rules) is removed:
there is no staged check error category.

Validation details use the same reason strings as freshness
(`anchor-missing <path>`, `symbol-missing <anchor>`), the lint rule message
(`certified page requires at least one anchor`), or `path:line: message` lint
findings, joined by `; `. Usage read/write failures are warnings, never
exceptions: `cannot read .onto/usage.json: <reason>`, `corrupt .onto/usage.json:
treated as empty`, `cannot write .onto/usage.json: <reason>`.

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
  `invalid certified_body hash`, `invalid certified_commit: <value>`.
  The four body section headings are recommended and never linted.
- Domain files (`_domain.md`): `unknown key: <key>` (including `status`),
  `missing key: steward`, plus the shared header grammar messages.

A page whose status is missing or invalid still gets stamp format validation
(`invalid certified_anchors entry`, `certified_anchors key is not an anchor`,
`duplicate certified_anchors entry`, `invalid certified_body hash`,
`invalid certified_commit`) but not the certified-only findings. Text mode
renders every finding as `path:line: message`; `lint` lists them sorted by
`(path, line, message)`.

## gnosis knowledge commands (v0.3)

Read-only state and signed human events over `memory/<domain>/<slug>.md`
knowledge pages, `.evidence/` manifests and `memory/.gnosis/` objects/events.
Anchor pages (`kind` absent) and the existing inbox N are unchanged; chat stays
at its six commands. The local verifier policy is built from `gnosis-keys`
plus workspace vocabulary packages signed by a local `vocab` key.

| Command | Envelope | Behaviour |
|---|---|---|
| `onto knowledge state [--json]` | `ontopunk.knowledge_state/1` | Verify the workspace and return `states`, `affected`, `proofs`, `impact` (read-only). |
| `onto knowledge inbox [--json]` | `ontopunk.knowledge_inbox/1` | Separate gnosis attention lists: `contested`, `refuted`, `affected`, `proposed`, with counts and `total`; it does not change `ontopunk.inbox/1` or its N. |
| `onto knowledge graph [--json]` | `ontopunk.knowledge_graph/1` | Read-only graph model for the Knowledge map: `nodes` (id, kind, title, domain, local, state, affected, proof, evidence), `edges` (id, source, target, relation, note) and `impact` (same split red/yellow map as `state`). |
| `onto knowledge keys [--json]` | `ontopunk.knowledge_keys/1` | List local public key metadata (`keys`: role, label, fingerprint, public_key); never seeds/seeds paths; repo-less and read-only. |
| `onto knowledge doubt <kp-id> --actor <fingerprint> [--reason TEXT] [--proof PROOF_ID] [--json]` | `ontopunk.knowledge_event/1` | Sign a human doubt (human role key) and append it; `--proof` undercuts a defeasible rule proof. |
| `onto knowledge resolve <doubt-id> --actor <fingerprint> --outcome withdrawn\|cleared\|refuted --basis withdrawal\|decision\|evidence [--evidence HANDLE] [--note TEXT] [--json]` | `ontopunk.knowledge_event/1` | Sign a resolution node and append it; `withdrawal` must match the doubt author; `evidence` basis requires an existing object handle. |

```json
{"schema": "ontopunk.knowledge_state/1",
 "states": {"kp:claim:demo:cited": "justified"},
 "affected": [],
 "proofs": {"kp:claim:demo:cited": "proof:sha256:..."},
 "impact": {}}
```

```json
{"schema": "ontopunk.knowledge_inbox/1",
 "counts": {"contested": 0, "refuted": 0, "affected": 0, "proposed": 0, "total": 0},
 "sections": {"contested": [], "refuted": [], "affected": [], "proposed": []}}
```

```json
{"schema": "ontopunk.knowledge_event/1",
 "type": "doubt", "event": "sha256:...", "created": true,
 "target": "kp:claim:demo:cited"}
```

```json
{"schema": "ontopunk.knowledge_graph/1",
 "nodes": [{"id": "kp:claim:demo:cited", "kind": "claim", "title": "Cited claim",
   "domain": "demo", "local": "cited", "state": "justified", "affected": false,
   "proof": "proof:sha256:...", "evidence": "sha256:..."}],
 "edges": [{"id": "edge:0000:kp:claim:demo:derived:derived_from:kp:claim:demo:cited",
   "source": "kp:claim:demo:derived", "target": "kp:claim:demo:cited",
   "relation": "derived_from", "note": null}],
 "impact": {}}
```

```json
{"schema": "ontopunk.knowledge_keys/1",
 "keys": [{"role": "human", "label": "demo human",
   "fingerprint": "sha256:...", "public_key": "..."}]}
```

First-run wizard: `onto init --gnosis [--domain NAME] [--json]` (service
`init_gnosis(root, domain=None, env=None)`) creates or reuses the local
`human`, `sealer` and `vocab` keys, signs the `ontopunk-core` vocabulary
package and writes a first justified statement `kp:claim:<domain>:first-evidence`
anchored to `README.md` (or `memory/README.md`). It is idempotent and adds a
`gnosis` object to the `ontopunk.init/1` envelope.

Service functions: `knowledge_state(root, env=None)`,
`knowledge_inbox(root, env=None)`,
`knowledge_graph(root, env=None)`,
`knowledge_keys(env=None)`,
`knowledge_doubt(root, target, actor, reason=None, proof=None, env=None)`,
`knowledge_resolve(root, doubt_id, actor, outcome, basis, evidence=None, note=None, env=None)`.
Repeated doubt after a closed doubt: an identical open doubt is a no-op; when
the base doubt event is already closed by a resolution, `onto knowledge doubt`
signs the next round with an optional `nonce` (integer >= 2) so the same target
can be doubted again. Every new event is validated against a trial bundle before it is appended; invalid
events raise exit 1 and write nothing; missing keys/memory raise exit 2. Provenance
states and argumentation semantics are documented in `spec/gnosis.md` (v0.3).
