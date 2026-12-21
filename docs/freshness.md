# ontopunk freshness

Freshness is content-hash based, not history based. A certified page stores
the hash of each anchor file and the hash of its own body; a check recomputes
them from a snapshot and reports one of four states. Freshness never reads git
history, so shallow clones, rebases and squashes cannot make a page
undecidable. The page format and anchors are in [docs/format.md](format.md);
payloads are in [docs/contracts.md](contracts.md).

## Hashing and LF normalization

```text
hash(bytes) = first 12 lowercase hex of sha256(bytes with CRLF replaced by LF)
```

- Only `\r\n` pairs are replaced by `\n`; a lone `\r` is left alone. A file
  checked out with CRLF and the same file with LF hash the same.
- **Anchor hash**: the bytes of the anchor file in the snapshot.
- **Body hash**: the page bytes after the closing `---` line, LF-normalized.
- Stamps live in the tracked page header: `certified_anchors` lists
  `<anchor>=<hash>` for every anchor in order, `certified_body` holds the body
  hash, and optional `certified_commit` holds 7 to 40 hex of `HEAD` at
  certification. `certified_commit` is informational only and never affects
  state.

## Symbol resolution

For an anchor with `#symbol`, resolution depends on the file:

- `.py` files (extension compared case-insensitively) are parsed with
  `ast.parse`. The first segment resolves against module-level `class`,
  `def`, `async def`, `Assign` and `AnnAssign` targets (tuple, list and starred
  targets included). A second segment resolves inside the body of a matched
  class, so `RefundLedger.apply` resolves a method and `Outer.Inner` a nested
  class. Other statements are not searched.
- If the Python file has a `SyntaxError` (or fails to decode), and for every
  non-Python file, the last dotted segment must match `\b<name>\b` in the
  UTF-8 decoded text. Non-UTF-8 binary files cannot resolve a symbol; file
  anchors still work.

The check proves that a name exists, not that its behaviour is unchanged.

## States and reasons

State is computed per page against a snapshot (working tree or git index):

| state | condition | reasons, in order |
|---|---|---|
| `draft` | `status` is not exactly `certified` | none |
| `stale` | certified and at least one anchor path or symbol is missing | `anchor-missing <path>` once per missing path, `symbol-missing <anchor>`, in anchor order |
| `needs-review` | certified, all anchors resolve, an anchor or body hash differs | `anchor-changed <anchor>` in anchor order, then `body-changed` |
| `fresh` | certified, all anchors resolve, all hashes match | none |

- `stale` wins over `needs-review`: when a path or symbol is missing, missing
  reasons are reported alone even if hashes also differ.
- A missing or malformed stamp entry counts as a differing hash
  (`anchor-changed` for that anchor, `body-changed` for the body).
- Malformed anchor syntax is ignored by freshness and reported by lint, which
  makes `onto check` fail regardless.
- A certified page must carry at least one usable anchor; lint reports
  `certified page requires at least one anchor` and `certify_candidate`
  refuses to create one without anchors. Draft pages may have no anchors.
- Unresolved anchors on a draft page are not a state: full `onto check` and
  `onto check --staged` report them as warnings with rule
  `unresolved-anchor` and do not fail.
- Deleting an anchor file makes the page `stale`; re-certifying while the
  anchor is missing fails with exit 1 until the anchor is restored or the
  `anchors` line is edited to existing code. Re-certifying a `needs-review`
  page with `onto certify <page>` regenerates fresh hashes.

## Index vs working tree

The same computation runs against two snapshots:

- **Working tree** (`onto check`, `onto review`, `onto page`, `onto brief`,
  `onto certify`): anchor files and page bytes are read from disk.
- **Git index** (`onto check --staged`): memory pages, `_domain.md` files and
  anchor files are read from the index (`git ls-files -z -- memory/`,
  `git show :<path>`), and the changed set comes from
  `git -c core.quotepath=false diff --cached --name-status -z -M`. A path absent
  from the index is a missing anchor (`stale`), not a git failure. The working
  tree must still contain `memory/`, and the project must be the git top-level
  directory.

Normal flow for a code change and its page:

1. Edit the code and the page, stage both.
2. Run `onto certify <page>` (reads the working tree; the staged files equal
   the working tree here).
3. Stage the stamped page and commit; `onto check --staged` passes because the
   page is fresh in the index.

If the working tree and the index differ for an anchor, `--staged` judges the
index: the page is `needs-review` (or `stale`) until the anchor or the page is
staged and re-certified. The gate rules, the pre-commit delegate and the
Q-PROTOKOL chain order are in [docs/gate.md](gate.md).

## Anchor view in page detail

`onto page <domain/slug>` (and `ontopunk.page/1`) shows per-anchor state and a
read-only view of the anchor file:

- `anchor_view.kind = "diff"` with `text` = stdout of
  `git diff --no-color HEAD -- <path>` (CRLF normalized to LF, trailing
  newlines trimmed) when the output is non-empty. It includes staged and
  unstaged changes against `HEAD`; a tracked file deleted from the worktree is
  still shown as a diff.
- else `"commit"` with `text` = the single line `<short-sha> <subject>` from
  `git log -1 --format=%h %s -- <path>` when the path has a commit.
- else `"none"` with `text: null`.

The git view is computed only when the project is the git top-level directory;
a non-git directory or a subdirectory of a parent repository yields `none`
without error. Untracked paths with no commit and git failures also yield
`none`.

Per-anchor `state` is `fresh` (certified, resolves, stamp matches), `changed`
(certified, resolves, stamp missing or mismatched), `missing` (path missing or
symbol unresolved) or `draft` (non-certified page, anchor resolves). `exists`
reports whether the anchor path is a regular file in the worktree.

## Candidate freshness

Candidates use the same idea without stamps:

- Note candidates (`.onto/notes.jsonl`) are always `fresh`.
- Snippet candidates (`.onto/learned/snippets.jsonl`) with
  `source_kind == "commit"` are always `fresh`.
- A `doc` or `comment` snippet is `fresh` while `source_path` exists in the
  working tree and the full lowercase sha256 hex of its LF-normalized bytes
  equals `source_sha256`; otherwise it is `stale` with reason
  `source-changed <path>` (hash mismatch or missing/invalid hash) or
  `source-missing <path>` (unsafe or absent file). A missing, empty or
  non-string `source_path` gives `source-missing <unknown>`.
- `onto learn` suppresses promoted and dismissed candidates; stale snippets
  never enter `onto brief`, while `onto search` can still return them with
  state `stale` and freshness 0.

## What freshness cannot know

- **Whether a page is correct.** Certification records owner, anchor bytes and
  body text; truth is a human judgement. The check only proves that the bytes
  are the ones a human certified.
- **Whether a change is relevant.** Any byte change to an anchor file makes
  the page `needs-review`, essential and cosmetic edits alike (conservative by
  design).
- **What the anchor looked like when certified.** Only hashes are stored, not
  snapshots; the anchor panel shows the current diff or last commit, not a
  diff against the certified bytes.
- **Whether a symbol keeps its meaning.** Resolution proves a name exists; a
  rename outside the anchor file is not seen, and a body change inside a
  function is seen only as a file hash change.
- **Whether a note or snippet is true.** Notes are free text and snippets are
  regex extraction; both stay unverified candidates until a human certifies
  them.
- **Working-tree state during a staged commit.** `--staged` judges the index
  only; `onto check` and the desktop app show the working tree.
