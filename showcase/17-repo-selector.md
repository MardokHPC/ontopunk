# 17 — v2.1.0: repository selector and `onto repos`

Date: 2026-12-23. State: version `2.1.0` released on 2026-12-23 (tag `v2.1.0`
at `25fee9e`, green CI on the tagged commit and on main, GitHub release
"ontopunk v2.1.0" with the unsigned NSIS installer asset
`ontopunk_2.1.0_x64-setup.exe`, 1,329,181 bytes); four local commits through
the pre-commit hook (three for the 2.1.0 preparation plus one follow-up fix
commit). Follow-up version `2.1.1` released on 2026-12-24 (tag `v2.1.1` at
`368b2c5`, green CI on the tagged commit and on main, GitHub release
"ontopunk v2.1.1" with the unsigned NSIS installer asset
`ontopunk_2.1.1_x64-setup.exe`, 1,329,182 bytes).

The owner asked for an intuitive selector listing the repositories where
ontopunk is installed (scaffolded by `onto init`), so the desktop app can
choose which repository it is looking at.

## What changed

- **User-level registry `repos.json`.** New `ontopunk/core/repos.py` owns the
  CLI-side registry in the same app config directory as the desktop settings
  (`ONTOPUNK_CONFIG_DIR` overrides it; Windows `%APPDATA%`,
  `~/.config` on Linux, `~/Library/Application Support` on macOS, always under
  `dev.ontopunk.desktop`). Canonical JSON `{"format": 1, "repos": [{"path"}]}`,
  UTF-8 LF, `ensure_ascii=True`, two-space indent, trailing newline.
  Mutations serialize across processes with a `repos.json.lock` file
  (`O_CREAT | O_EXCL`, bounded retry, stale takeover after 30 s, strict
  re-read inside the lock) and write a unique `mkstemp` temp file in the same
  directory followed by `os.replace`; lock timeout is a clear exit 2 for
  `add`/`remove` and a warning with exit 0 for `onto init`.
  `ONTOPUNK_CONFIG_DIR` is stripped, `~`-expanded, whitespace-only ignored and
  made absolute against the current working directory. Paths are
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
  entries open on pick through `onto_ping({repo: path})` (the pure
  `planRepoOpen` helper in `ui/src/lib/repos.ts` maps success to the inbox
  route/hash and failure to an error message; `openRepo` stays the thin single
  switch point); `missing`/`uninitialized` entries stay focusable with
  `aria-disabled="true"` and labels `Folder missing` and `No memory/ (run onto
  init)`. The header `<details>` closes on entry pick, on the setup link, on
  outside pointerdown and on Escape, and shows a failed switch as a
  `role="alert"` line inside the menu. The typed path field stays as fallback,
  including when an old CLI rejects `onto repos --json`.
  `ui/src/lib/repos.ts` holds ordering, labels, `isOpenableRepo` and
  `sameRepoPath` (POSIX exact; Windows drive paths normalized for slashes,
  trailing separators and case).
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
  user config (the override is stripped, `~`-expanded and made absolute).
- Registry mutations are cross-process safe: a per-config lock file serializes
  read-modify-write, and each writer uses its own `mkstemp` temp file so two
  saves can never share a temp path; stale locks age out and the loser of a
  lock race times out with a clear error (`onto init` warns instead of
  failing). Eight parallel `onto init` and concurrent add/remove tests are in
  `tests/test_repos.py`.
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
  OK; `python -m unittest discover -s tests -p "test_*.py"` 510 tests OK
  (Python 3.14.8; one symlink test skipped on Windows without privilege;
  includes the 8-process concurrent `onto init` and concurrent `add`/`remove`
  registry tests); `python -m ontopunk check` -> `check ok`, `no lint
  findings, no info` (dogfood pages `cli/exit-codes` and `ranking/relevance`
  stay fresh after the fixes); `python tests/bench_brief.py` and
  `python tests/bench_agent_score.py` OK.
- UI/Rust: `npm run typecheck` OK; `npm test` 188 Vitest tests in 13 files OK
  (includes `planRepoOpen` success/failure and Windows path normalization);
  `npm run build` OK (CSS 58.44 kB, JS 601.45 kB / 186.16 kB gzip);
  `cargo test --manifest-path src-tauri/Cargo.toml` 30 tests OK (9 unit + 21
  integration); `cargo check --manifest-path src-tauri/Cargo.toml` OK.
- Scope at preparation: no tag, push or GitHub release yet; no local 2.1.0
  installer or `--no-bundle` executable was built (the 2.1.0 installer comes
  from the CI `ui-bundle` artifact of the tagged run: `ontopunk_2.1.0_x64-setup.exe`,
  1,329,181 bytes; the executable size in docs remains the v2.0.0 build); no
  visual sign-off for the selector (SSR markup tests plus pure helper tests;
  outside-click/Escape closing and live `openRepo` wiring remain manual).

## Commits

- `9583966` `core: add the user-level repository registry and onto repos`
- `20a38a0` `ui: add the repository selector to the desktop app and bridge`
- `54413c9` release-prep commit: version 2.1.0, badge, docs, README, CHANGELOG,
  showcase entry 17 and `tests/test_repo_files.py`
- `25fee9e` follow-up fix commit on top of `54413c9`: serialized registry
  writes with lock + unique temp files, absolute `ONTOPUNK_CONFIG_DIR`,
  selector path normalization, `aria-disabled` entries, header error/close
  behaviour and the pure `planRepoOpen` helper; tagged `v2.1.0` and released
  on 2026-12-23

## Follow-up (2026-12-24, v2.1.1 released)

After the v2.1.0 release the owner reported that `onto ui` on Windows opened
the old Setup screen without the 2.1.0 repository selector. The launcher
resolved `ONTOPUNK_UI_BIN`, then `ontopunk-desktop` on `PATH`, then the
repository build `ui/src-tauri/target/release/ontopunk-desktop.exe`; a stale
development build there shadowed the app installed per user by the NSIS
installer at `%LOCALAPPDATA%\ontopunk\ontopunk-desktop.exe`, because the
installer does not put the app on `PATH`.

Version 2.1.1 was released on 2026-12-24 (tag `v2.1.1` at `368b2c5`, green
CI on the tagged commit and on main, GitHub release "ontopunk v2.1.1" with the
unsigned NSIS installer asset `ontopunk_2.1.1_x64-setup.exe`, 1,329,182
bytes): `resolve_ui_binary` now tries `ONTOPUNK_UI_BIN`, then `ontopunk-desktop` on
`PATH`, then on Windows the per-user NSIS install
`%LOCALAPPDATA%\ontopunk\ontopunk-desktop.exe` when `LOCALAPPDATA` is set and
the file exists (missing or empty `LOCALAPPDATA` skips the step silently), and
only then the repository build; macOS and Linux have no verified install path
yet and keep the env, `PATH`, repository-build order. The not-found message
now also mentions the installed location, and the version manifests and badge
move to 2.1.1 (`assets/badges/version-2-1-1.svg` replaces
`version-2-1-0.svg`). New unit tests isolate `LOCALAPPDATA`, the package root
and `PATH` so the machine's real installed app and repository build never
affect the result: env override wins, `PATH` wins over the installed app, the
installed app wins over the repository build, missing/empty `LOCALAPPDATA`
falls through, and the installed step is Windows-only.

Verification on 2026-12-24: `python -m compileall -q ontopunk tests` OK;
`python tests/check_repo.py` OK; `python -m unittest discover -s tests -p
"test_*.py"` 513 tests OK (Python 3.14.8, one symlink test skipped); `python
-m ontopunk check` -> `check ok`, `no lint findings, no info` (dogfood pages
`ranking/relevance` and `cli/exit-codes` re-certified); `python
tests/bench_brief.py` and `python tests/bench_agent_score.py` OK; UI `npm run
typecheck`, `npm test` (188 Vitest tests in 13 files), `npm run build` OK;
`cargo test --manifest-path src-tauri/Cargo.toml` 30 tests OK and `cargo
check` OK. Commit `3e64005` carries the fix, tests and dogfood
re-certification; the release-prep commit `368b2c5` carries version 2.1.1, the
badge, docs, CHANGELOG and this follow-up, and was tagged `v2.1.1` and released
on 2026-12-24. CI is green on the tagged commit (run 51468135702) and on main
at `368b2c5` (run 51468131090). No local 2.1.1 bundle was built: the release
carries the unsigned Windows NSIS installer `ontopunk_2.1.1_x64-setup.exe`
(1,329,182 bytes) from the CI `ui-bundle` artifact of the tagged run. The lead
handled the release separately.
