# ontopunk commit gate (`onto check --staged`)

`onto check --staged` is the local pre-commit gate for memory. It reads the
git index (what the next commit would record), lints it, and blocks the commit
when a staged change touches an anchor of a certified page unless the page is
updated and fresh in the index. It never writes files, never creates commits
and never talks to the network.

## Gate rules (summary)

Full rules, messages and payload fields are in `docs/contracts.md`. In short:

1. For a certified page whose anchor paths intersect the staged changed set,
   the gate is state-aware: if the page is `fresh` in the index it passes (the
   staged anchor bytes already match the certified hashes); if it is not
   `fresh`, the violation uses `rule` = the page's index state
   (`needs-review` or `stale`) and the freshness reasons (a staged anchor
   deletion leaves `anchor-missing`, so the rule is `stale`).
2. A staged certified page whose own anchor paths did not change must be
   `fresh` in the index; otherwise the violation uses `rule` = the index state
   and freshness reasons (a body edit without `onto certify` is
   `needs-review` with `body-changed`; a stale staged page reports `stale`).
3. Draft pages, `_domain.md`, candidates and non-anchor files outside `memory/`
   never gate; deleted certified pages do not gate.
4. A certified page already `stale` or `needs-review` in the index, with its
   anchors untouched and the page not staged, only produces a warning
   (`rule` = index state, freshness reasons); full `onto check` still exits 1
   for it.

Exit codes: 0 pass, 1 lint error or gate violation, 2 cannot judge (not a git
repository, missing `memory/`, git failure, usage error). Structural lint on
the index is reported in the same `ontopunk.check/1` payload with
`"snapshot": "index"` and `"committed": true`.

## Installing the pre-commit delegate

Installing the delegate is a local human step. `ontopunk` never writes
`.git/hooks` or `.git/qprotocol`, never edits `.git/info/exclude` and never
imports or vendors `qp`.

Create the delegate at `.git/hooks/pre-commit` (executable). POSIX sh variant:

```sh
#!/bin/sh
# ontopunk pre-commit delegate
set -eu
exec onto check --staged
```

If `onto` is not on `PATH`, use the Python module variant (same four lines):

```sh
#!/bin/sh
# ontopunk pre-commit delegate
set -eu
exec python -m ontopunk check --staged
```

Any non-zero exit from the delegate blocks the commit; exit 0 lets the commit
continue. The delegate is read-only and deterministic; it judges the index, not
the working tree.

## Q-PROTOKOL chain order

When Q-PROTOKOL is initialized in a repository, its wrapper in
`.git/qprotocol/hooks` runs the recorded delegate (`.git/hooks/pre-commit`)
first, and only if that exits 0 runs `qp check --staged`. Any non-zero exit from
either step blocks the commit; the wrapper propagates the failure.

```text
git commit
  -> .git/qprotocol/hooks wrapper
       -> .git/hooks/pre-commit  (onto check --staged / python -m ontopunk check --staged)
       -> qp check --staged
  -> commit created only when both exit 0
```

`ontopunk` is only the first delegate; it does not invoke `qp`, does not read
Q-layer files and does not install or modify the wrapper. The wrapper and the
delegate are local configuration.

`git commit --no-verify` bypasses the whole chain (both the ontopunk delegate
and `qp check --staged`); the bypass is a human choice and is not logged by
ontopunk.
