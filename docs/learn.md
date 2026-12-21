# ontopunk learn (M4)

`onto learn` rebuilds the local snippet cache `.onto/learned/snippets.jsonl`
from three deterministic sources: documentation files, source comments and
docstrings, and git commit messages. It never calls a model, never touches
`memory/` or tracked files, and writes only `.onto/learned/snippets.jsonl`
(atomically, through `store.write_atomic`: sibling `.tmp` then `os.replace`).
Snippets are candidates, never facts.

The patterns and rules below are mirrored verbatim in
`ontopunk/core/learn.py`.

## Cache record format

Each line of `.onto/learned/snippets.jsonl` is one JSON object (`ensure_ascii=True`),
one per line, sorted by `id` ascending, UTF-8 LF, trailing newline when
non-empty; zero snippets produce an empty file (0 bytes). Fields, in order:

| field | type | meaning |
|---|---|---|
| `id` | string | 12 hex of sha256 over `snippet\0<source_kind>\0<source_path>\0<source_ref>\0<normalized_text>` |
| `kind` | string | `"snippet"` |
| `source_kind` | string | `"doc"`, `"comment"` or `"commit"` |
| `source_path` | string | repo-relative POSIX path for `doc`/`comment`; `""` for `commit` |
| `source_ref` | string | `path:line` (1-based) for `doc`/`comment`; full 40-hex commit sha for `commit` |
| `source_sha256` | string | full lowercase sha256 hex of the LF-normalized file bytes for `doc`/`comment`; full 40-hex commit sha for `commit` |
| `source_time` | int | committer Unix time of the last commit touching `source_path`, `0` when untracked or not yet committed; commit's committer time for `commit` |
| `text` | string | whitespace-collapsed, trimmed extracted line |
| `term` | string | short label parsed from the line, or `""` |

`normalized_text` in the id formula is the final `text`. The `id` does not
include `term`; two records with the same kind, path, ref and text are the same
candidate.

Staleness is computed by the existing candidate view rule (M3), not by a second
rule in `learn`: a `commit` snippet is always `fresh`; a `doc`/`comment` snippet
is `fresh` while `source_path` exists in the worktree and the full sha256 of its
LF-normalized bytes equals `source_sha256`, otherwise `stale`
(`source-missing <path>` or `source-changed <path>`).

## File selection

Git is queried with argument lists only (`git -C <root>`):

- **tracked files**: `git ls-files -z` (repo-relative POSIX paths).
- **untracked, non-ignored files**: `git ls-files -z --others --exclude-standard`.
- **non-git project** (git missing or `root` is not the git top level — the
  same `_is_git_root` check used by `HEAD` stamps and `anchor_view`; a project
  nested inside a parent repository counts as non-git): there are no tracked
  files and no commits (parent repository history is never imported); every
  non-excluded `*.md` file found by walking the directory is treated as
  untracked.

Extractors:

- **`doc`**: tracked `*.md` and `*.txt` files, plus untracked non-ignored
  `*.md` files. Untracked `*.txt` files are never scanned. Extensions are
  compared case-insensitively.
- **`comment`**: tracked files with extension `.py`, `.js`, `.ts`, `.go`,
  `.rs`, `.java`, `.c`, `.cc`, `.cpp`, `.h` or `.hpp`. Untracked source files
  are never scanned.
- **`commit`**: non-merge commits from `git log --no-merges -n <history>
  --format=%H%x1f%ct%x1f%B%x1e` (`history` default 200, positive integer).

Mandatory exclusions apply before reading any file (and cannot be overridden
by `--include`):

- top-level directories `memory/`, `.onto/`, `ui/`, `showcase/`;
- any path segment starting with `.` (hidden directories and dotfiles,
  including `.git/`, `.venv/` and `.env*`);
- Q layer: any path segment equal to `Qbench`, any basename equal to
  `QVERSION`, and any basename matching `Q*.md` or `Q*.json` (case-sensitive
  uppercase `Q`);
- any basename starting with `.env`;
- paths whose lowercased repo-relative form contains `secret`, `credential`
  or `token`;
- symlinks, directories and other non-regular files;
- files larger than 1 MiB (`1048576` bytes, strict `>`);
- binary content: a NUL byte (`0x00`) in the first 8 KiB (`8192` bytes);
- files whose decoded text matches `-----BEGIN [A-Z0-9 ]*PRIVATE KEY( BLOCK)?-----`
  (private-key blocks: PGP's `PRIVATE KEY BLOCK` armor and other algorithms'
  `PRIVATE KEY` armor);
- source lines longer than 600 characters (excluding the line terminator) are
  skipped individually.

No absolute path is ever stored; `source_path` and `source_ref` are
repo-relative POSIX paths.

## Line preparation and patterns

For `doc`, `comment` and `commit` lines (after comment syntax is removed where
applicable):

1. Trim leading/trailing whitespace.
2. Repeatedly strip one leading list/quote marker matching the regex
   `^(?:>\s*|[-*+]\s+|\d+[.)]\s+)` and trim again. Examples: `> - `, `* `,
   `1. `, `>`.
3. Collapse all whitespace runs to single spaces and trim. Empty lines are
   skipped.

The resulting string is `text`. Patterns are case-sensitive and are tested on
`text`:

- **Term colon**: `^([A-Za-z0-9][A-Za-z0-9_-]*(?: [A-Za-z0-9][A-Za-z0-9_-]*){0,5}):\s+(\S.*)$`
  and the label (group 1) is at most 60 characters: 1 to 6 space-separated
  words of ASCII letters, digits, `_` or `-` (no backticks, quotes, braces or
  other punctuation). Both the regex and the 60-character limit must hold;
  `term` is the label; `text` keeps the whole line, including `Term: `. A line
  whose prefix fails the colon pattern can still be extracted by the bold or
  keyword patterns.
- **Bold term**: `^\*\*([^*]{1,60})\*\*\s*-\s*(\S.*)$` (written
  `**Term** - sentence` in the contract) — `term` is the trimmed text between
  `**` and `**`; `text` keeps the whole line.
- **Keyword substrings**: any of `" must "`, `" never "`, `" invariant"`,
  `" trap"`, `" decision"`, `" because "`, `" -> "` appearing verbatim in
  `text`.

`term` is the bold-term label when that pattern matches, else the colon label,
else `""`. A line is extracted when any of the three pattern groups matches; a
line matching several patterns still produces one snippet.

### `doc`

Every line of a selected `*.md`/`*.txt` file is prepared and tested with the
patterns above. `source_ref` is `<path>:<line>` using the 1-based file line.

### `comment`

- **Python (`*.py`)**:
  - For Python, only the first docstring of the file (the module docstring
    when present, otherwise the earliest class or function docstring in
    source order) is read, and only its first non-empty line. That line is
    prepared and emitted only when it matches the same patterns as other
    comment lines (colon term, bold term, or one of the keywords); if it does
    not match, nothing is emitted for that docstring (no fallback to later
    lines). `source_ref` uses the file line of that docstring line. Other
    docstrings are ignored and lines inside docstrings are never rescanned as
    `#` comments. The 600-character line limit is measured on the raw source
    line of that docstring line, like every other line.
  - A line whose first non-whitespace character is `#` is a comment line: all
    leading `#` markers are stripped, then the content is prepared and tested
    with the patterns above.
- **Other comment extensions** (`.js`, `.ts`, `.go`, `.rs`, `.java`, `.c`,
  `.cc`, `.cpp`, `.h`, `.hpp`):
  - Lines whose first non-whitespace characters are `//` are line comments:
    all leading `/` characters are stripped (`/// text` yields `text`).
  - `/* ... */` block comments are supported; a line starting with `/*` opens
    the block unless it contains `*/`, in which case the block closes at the
    first `*/` and any code after `*/` on that line is ignored. Lines inside
    the block have leading `*` decoration stripped; a line containing `*/`
    closes the block at the first `*/` and ignores text after it.
  - The comment content is prepared and tested with the patterns above.

### `commit`

For each non-merge commit returned by `git log --no-merges -n <history>` (most
recent first), the commit message (`%B`: subject, blank line, body) is split
into lines. Each non-empty line is prepared and tested with the `doc` patterns.
Every snippet from that commit has:

- `source_kind`: `"commit"`
- `source_path`: `""`
- `source_ref`: the full 40-hex commit sha
- `source_sha256`: the full 40-hex commit sha
- `source_time`: the commit's committer Unix time (`%ct`)

A commit whose message matches the private-key marker regex is skipped
entirely. Lines over 600 characters are skipped.

## Include and exclude globs

`--include GLOB` and `--exclude GLOB` are repeatable. Patterns are matched
against repo-relative POSIX paths (forward slashes, no leading `./` or `/`):

- Split the path and the pattern on `/`.
- A pattern segment exactly `**` matches zero or more path segments.
- Any other pattern segment uses `fnmatchcase` semantics (`*` and `?` do not
  cross `/`, `[seq]` / `[!seq]` character classes work); matching is
  case-sensitive.

Rules:

- If `include` is non-empty, a file is scanned only when its path matches at
  least one include pattern.
- A file matching any exclude pattern is skipped; exclude wins over include.
- Include/exclude filter only the file scans (`doc` and `comment`). Mandatory
  exclusions, extractor extension rules and file limits still apply first;
  `--include` cannot bring back `memory/`, `ui/`, `Q*`, hidden, secret, binary
  or oversized files.
- `commit` snippets have no file path and are not filtered by include/exclude;
  only `--history` limits them.
- Examples: `--include "docs/*.md"` scans only Markdown files directly under
  `docs/`; `--include "docs/**"` scans everything under `docs/`;
  `--exclude "tests/**"` skips `tests/` for doc and comment extraction.

## Suppression, caps and determinism

- `.onto/decisions.json` is read tolerantly like the other read views (missing,
  unreadable, malformed or wrongly typed content means no suppression; no
  warning, exit 0). Any candidate id that is a key of `promoted` or listed in
  `dismissed` is dropped before caps and is not offered again.
- Candidates are deduplicated by `id`.
- At most 50 snippets are kept per commit: after suppression and dedupe, the
  commit's candidate ids are sorted ascending and the lowest 50 are kept.
- At most 2000 snippets are kept in total: all remaining candidates are sorted
  by `id` ascending and the lowest 2000 are kept.
- The output file is written with the surviving records sorted by `id`, so
  rebuilding twice on unchanged inputs (even after touching file mtimes) is
  byte-identical. `source_time` comes from git committer times, never from
  filesystem mtimes.
- Suppression is counted in the payload `counts.suppressed` as the number of
  extracted candidate lines skipped because their id was suppressed (before
  dedupe and caps).

## Service and CLI

`service.learn(root, history=200, include=(), exclude=())` requires `memory/`
(else exit 2 `memory/ not found (run onto init)`), validates inputs before any
write, rebuilds the file and returns `ontopunk.learn/1`:

- `history` must be an integer >= 1 (booleans rejected):
  `history must be a positive integer`.
- `include` and `exclude` must be sequences such as lists or tuples (not a
  single string, mapping or other iterable) of non-empty, non-whitespace glob
  strings:
  `include must be a sequence of glob patterns` / `exclude must be a sequence
  of glob patterns`, `invalid include glob: <repr>` / `invalid exclude glob:
  <repr>`.
- IO failures on the atomic write raise
  `OntoError("cannot-judge", "cannot write .onto/learned/snippets.jsonl:
  <reason>", 2)`; the previous file is left in place.

CLI: `onto learn [--history N] [--include GLOB]... [--exclude GLOB]...
[--json]`. It exits only 0 (success) or 2 (usage/validation/missing memory/IO;
never 1). Text mode prints one summary line:

```text
learned <total> snippets (doc <doc>, comment <comment>, commit <commit>) -> .onto/learned/snippets.jsonl
```

`--json` prints the `ontopunk.learn/1` envelope documented in
`docs/contracts.md`.
