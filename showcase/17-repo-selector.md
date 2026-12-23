# 17 — v2.1.0 preparation: repository selector and `onto repos`

Date: 2026-12-23. State: version `2.1.0` prepared on `main` (not tagged, not
pushed, no GitHub release); three local commits through the pre-commit hook.

The owner asked for an intuitive selector listing the repositories where
ontopunk is installed (scaffolded by `onto init`), so the desktop app can
choose which repository it is looking at.

## What changed

- **User-level registry `repos.json`.** New `ontopunk/core/repos.py` owns the
  CLI-side registry in the same app config directory as the desktop settings
  (`ONTOPUNK_CONFIG_DIR` overrides it; Windows `%APPDATA%`,
  `~/.config` on Linux, `~/Library/Application Support` on macOS, always under
  `dev.ontopunk.desktop`). Canonical JSON `{"format": 1, "repos": [{"path"}]}`,
  UTF-8 LF, `ensure_ascii=True`, two-space indent, trailing newline, atomic
  writes via a sibling `.tmp` file and `os.replace`. Paths are
  `realpath(abspath(...))`, deduplicated and sorted by `normcase`. States are
  computed on read and never pruned: `ready` (directory with `memory/`),
  `missing` (directory absent), `uninitialized` (directory without `memory/`).
- **CLI `onto repos [list | add PATH | remove PATH] [--json]`.** `list` is
  tolerant: a missing file is an empty list, a corrupt file exits 0 with
  `warning: "corrupt repos.json: treated as empty"`, an unreadable file exits 0
  with `warning: "cannot read repos.json: <reason>"`. `add` requires an
  initialized repository (existing directory with `memory/`); `remove` is
  idempotent and works for vanished directories. Writes are strict: corrupt
  `repos.json` exits 2 with `invalid repos.json: <detail>`, unreadable/write
  failures exit 2 with `cannot read/write repos.json: <reason>`. `onto init`
  registers the initialized directory best-effort after the scaffold succeeds:
  any registry failure prints `onto: warning: <message>` on stderr, keeps exit
  0 and leaves the `ontopunk.init/1` envelope unchanged. New envelopes:
  `ontopunk.repos/1` (`counts`, `repos`, `warning`) and
  `ontopunk.repos_change/1` (`action`, `path`, `changed`). Service functions
  `list_repos(env=None)`, `register_repo(root, env=None)` and
  `remove_repo(path, env=None)` are re-exported by `ontopunk.core`.
- **Desktop selector.** The header repository name is a
  `<details>/<summary>` opener; the menu shows "Installed repositories", the
  sorted `RepoList` (`ui/src/components/RepoList.tsx`), "Refresh list" and an
  "Open another folder…" link to setup. The Setup panel (also rendered by the
  no-repository gate) gets an "Installed repositories" panel with the same list
  and refresh action, plus loading, empty, warning and error states. Ready
  entries open on pick through `onto_ping({repo: path})` (the same switch point
  routes to the inbox); `missing`/`uninitialized` entries stay disabled with
  labels `Folder missing` and `No memory/ (run onto init)`. The typed path
  field stays as fallback, including when an old CLI rejects `onto repos
  --json`. `ui/src/lib/repos.ts` holds ordering, labels, `isOpenableRepo` and
  `sameRepoPath` (exact, case-insensitive only for Windows drive paths).
- **Rust bridge.** `Method::Repos` maps to fixed argv `["repos", "--json"]`,
  expects `ontopunk.repos/1`, is read-only, and is the only method with
  `needs_repo() == false`: validation order is parse method -> params -> argv
  -> stdin -> repository validation only for repository methods, and the child
  runs without a repository `cwd`. Allowlist is now 20 methods.
  `saved_repo(settings)` returns the saved repository only while its directory
  exists, so `probe_installed` reports `repo: null` for a vanished directory
  and the app opens the Setup gate with the selector. Still two Tauri commands,
  `core:default` capability, unchanged CSP, no plugins or new dependencies.
- **Docs and version.** Version `2.1.0` in `pyproject.toml`,
  `ontopunk/__init__.py`, `ui/package.json` and its lockfile, Cargo.toml and
  the `ontopunk-desktop` Cargo.lock entry, `tauri.conf.json`; badge
  `assets/badges/version-2-1-0.svg` replaces `version-2-0-1.svg`. README
  (layered on the owner's pending README draft), `docs/contracts.md`,
  `docs/ui.md` and `CHANGELOG.md` document the registry, envelopes, selector
  and limits. No 2.1.0 screenshots or visual sign-off are claimed.

## Design decisions

- Registry ownership stays in the Python CLI, not the app: the desktop app
  writes only `settings.json` (last repository path and `onto_bin`) and only
  reads `repos.json` through `onto repos --json`. Tests isolate the registry
  with a per-run `ONTOPUNK_CONFIG_DIR` under the temp directory, never the real
  user config.
- Tolerant read vs strict write: a damaged registry never breaks browsing or
  `onto init`, but `add`/`remove` refuse to overwrite it. The warning is
  carried both in the list envelope and on stderr.
- The selector is DOM-free-testable: native `<details>/<summary>` markup plus
  pure helpers, no positioning JavaScript or new UI dependencies. The typed
  path field remains because an old CLI does not know `onto repos`.
- `repos` is repo-less at the bridge and runs before repository validation, so
  the app can show the selector even when the saved repository is gone.

## Verification

- Python: `python -m compileall -q ontopunk tests`; `python tests/check_repo.py`
  OK; `python -m unittest discover -s tests -p "test_*.py"` 506 tests OK
  (Python 3.14.8; one symlink test skipped on Windows without privilege);
  `python -m ontopunk check` -> `check ok`, `no lint findings, no info`
  (dogfood pages `cli/exit-codes` and `ranking/relevance` re-certified for the
  new file hashes); `python tests/bench_brief.py` and
  `python tests/bench_agent_score.py` OK.
- UI/Rust: `npm run typecheck` OK; `npm test` 185 Vitest tests in 13 files OK;
  `npm run build` OK (CSS 58.42 kB, JS 600.34 kB / 185.84 kB gzip);
  `cargo test --manifest-path src-tauri/Cargo.toml` 30 tests OK (9 unit + 21
  integration); `cargo check --manifest-path src-tauri/Cargo.toml` OK.
- Scope: no tag, push or GitHub release; no 2.1.0 installer or `--no-bundle`
  executable was built (installer sizes in docs remain the v2.0.0 build); no
  visual sign-off for the selector (SSR markup tests only).

## Commits

- `9583966` `core: add the user-level repository registry and onto repos`
- `20a38a0` `ui: add the repository selector to the desktop app and bridge`
- release-prep commit: version 2.1.0, badge, docs, README, CHANGELOG, showcase
  entry 17 and `tests/test_repo_files.py`
