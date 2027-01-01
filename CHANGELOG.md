# Changelog

All notable changes to ontopunk are documented in this file.

The format is based on Keep a Changelog, and this project adheres to Semantic
Versioning. Version `1.0.0` was released on 2026-12-21 (tag `v1.0.0` and the
GitHub release, with green CI on the tagged commit, owner go). Version `2.0.0`
was released on 2026-12-22 (tag `v2.0.0` and the GitHub release, with green CI
on the tagged commit, owner go). Version `2.0.1` was released on 2026-12-22
(tag `v2.0.1` on a commit with green CI, and the GitHub release "ontopunk
v2.0.1" with the unsigned Windows NSIS installer
`ontopunk_2.0.1_x64-setup.exe` as an asset). Version `2.1.0` was released on
2026-12-23 (tag `v2.1.0` on a commit with green CI, and the GitHub release
"ontopunk v2.1.0" with the unsigned Windows NSIS installer
`ontopunk_2.1.0_x64-setup.exe` as an asset). Version `2.1.1` was released on
2026-12-24 (tag `v2.1.1` on a commit with green CI, and the GitHub release
"ontopunk v2.1.1" with the unsigned Windows NSIS installer
`ontopunk_2.1.1_x64-setup.exe` as an asset). It fixes `onto ui` to prefer the
installed Windows desktop app over the repository build. Version `2.2.0` was
released on 2026-12-30 (tag `v2.2.0`; the tagged CI run had every job green
except the macOS test leg, which was cancelled, and the GitHub release
"ontopunk v2.2.0" with the unsigned Windows NSIS installer
`ontopunk_2.2.0_x64-setup.exe` as an asset). It adds the optional gnosis v0.3
knowledge layer, the `onto knowledge` commands and the desktop Knowledge view
and Knowledge map. Version `2.2.1` was released on 2026-12-31 (tag `v2.2.1`
at `cf77ebc` with green CI on the tagged commit and on main, and the GitHub
release "ontopunk v2.2.1" with the unsigned Windows NSIS installer
`ontopunk_2.2.1_x64-setup.exe` as an asset, 1,340,234 bytes); it fixes
repeated gnosis doubts after a resolution. Version `2.2.2` was released on
2026-12-31 (tag `v2.2.2` at `65abfda` with green CI on the tagged commit and on
main, and the GitHub release "ontopunk v2.2.2" with the unsigned Windows NSIS
installer `ontopunk_2.2.2_x64-setup.exe` as an asset, 1,341,011 bytes); it
reorders the desktop tabs: Knowledge map first on the left, Knowledge second,
and the initial route stays the inbox. Version `2.3.0` was released on
2026-12-31 (tag `v2.3.0` at `1aeb45b` with green CI on the tagged commit and on
main, and the GitHub release "ontopunk v2.3.0" with the unsigned Windows NSIS
installer `ontopunk_2.3.0_x64-setup.exe` plus the Linux `.deb`/`.AppImage` and
macOS `.dmg` builds as assets, 1,339,661, 1,803,506, 80,349,688 and 1,558,627
bytes); it adds the `onto init --gnosis` first-run wizard, the Linux and macOS
bundles and the 30-second demo. Version `2.3.1` was released on 2027-01-01 (tag `v2.3.1` at `490dabd` with green CI on the tagged commit and on main, and the GitHub release "ontopunk v2.3.1" with the unsigned Windows NSIS installer `ontopunk_2.3.1_x64-setup.exe` plus the Linux `.deb`/`.AppImage` and macOS `.dmg` builds as assets, 1,340,181, 1,803,616, 80,349,688 and 1,558,602 bytes, and the first PyPI release `ontopunk` 2.3.1); it publishes the package on PyPI (`pip install ontopunk`) with complete metadata and trusted publishing, moves the README install block above the demo media, and adds first-launch notes for the unsigned builds, the AGENTS.md/CLAUDE.md comparison and issue templates.

## [2.3.1] - 2027-01-01

Released on 2027-01-01: tag `v2.3.1` at `490dabd` with green CI on the tagged
commit (run 53151064628) and on main (run 53151048922), the publish workflow
(run 53151064651) uploading `ontopunk-2.3.1-py3-none-any.whl` (97,041 bytes,
sha256 `2c8035791a51617837726934deeb79275be7cab7f86df1aa0fa0aa0416e62cce`) and
`ontopunk-2.3.1.tar.gz` (220,128 bytes, sha256
`387b5c8efdc40a72b799dc6745bfc6abf2a1860e5d2509d06e551309f147e968`) to PyPI,
and the GitHub release carrying four unsigned assets:
`ontopunk_2.3.1_x64-setup.exe` (1,340,181 bytes, sha256
`334273774324ce702cc9e356bf8301997eb54bb05737d13a65ded6f988b100f9`),
`ontopunk_2.3.1_amd64.deb` (1,803,616 bytes, sha256
`24ea1f13fb75649a43e03671e41299298e23511488debbd481ba2b5e5d3f1923`),
`ontopunk_2.3.1_amd64.AppImage` (80,349,688 bytes, sha256
`5775d5d5276de2763251f9fa46a465edbc904746fdfef10cb49f9902160536d4`) and
`ontopunk_2.3.1_aarch64.dmg` (1,558,602 bytes, sha256
`fca1f99c16b18d752576470edd3cab627c7adc6e1f278b830823a10604f4c7cb`).

Patch release: PyPI packaging and the public first screen. No runtime code
changed.

### Added

- Complete `pyproject.toml` metadata for PyPI: `readme = "docs/pypi.md"`,
  `license = "MIT"` as an SPDX expression with `license-files = ["LICENSE"]`,
  `keywords`, `classifiers`, `[project.urls]` and `setuptools>=77` (replaces
  the deprecated `license = { text = "MIT" }` table).
- `docs/pypi.md`: the PyPI project description with the install line, what
  the package does, what it is not, and absolute links.
- `.github/workflows/publish.yml`: on `v*` tags, build the sdist and wheel
  with `python -m build` and publish to PyPI through trusted publishing
  (`environment: pypi`, `id-token: write`, `pypa/gh-action-pypi-publish`);
  no PyPI token is stored.
- `.github/ISSUE_TEMPLATE/install-problem.yml` and `bug.yml` issue forms; the
  install form asks for OS, `python --version`, `onto --version`, the command,
  its output and "Where did you hear about ontopunk?".
- README first-launch notes for the unsigned builds: Windows SmartScreen
  (More info → Run anyway), macOS Gatekeeper (right-click Open, or Open
  Anyway in Privacy & Security), Linux `chmod +x` for the `.AppImage`; the
  Linux and macOS bundles have no visual sign-off yet.

### Changed

- README first screen: the install block (`pip install ontopunk` /
  `uv tool install ontopunk`; the git URL stays as the fallback in the
  quickstart) now sits above the demo GIF and the schema GIF; the desktop
  line names the 2.3.1 assets. A "How it fits with AGENTS.md and CLAUDE.md"
  table was added under "What it is / What it is not".
- Version `2.3.1` across `pyproject.toml`, `ontopunk/__init__.py`,
  `ui/package.json` and its lockfile, `ui/src-tauri/Cargo.toml`, the
  `ontopunk-desktop` `Cargo.lock` entry, `ui/src-tauri/tauri.conf.json` and the
  version badge `assets/badges/version-2-3-1.svg` (replacing
  `version-2-3-0.svg`); tests updated.

## [2.3.0] - 2026-12-31

Released on 2026-12-31: tag `v2.3.0` at `1aeb45b` with green CI on the tagged
commit (run 53035964124) and on main (run 53035938025), and the GitHub release
carrying four unsigned assets: `ontopunk_2.3.0_x64-setup.exe` (1,339,661 bytes,
sha256 `6628329cf406decfb5b2f9939cb0dc9372826d04b97e8e614dbc2ecb3b6cb525`),
`ontopunk_2.3.0_amd64.deb` (1,803,506 bytes, sha256
`4eabb362db4f418591d5f4f954ade5155801efe962551b544acd5a8093fbbb67`),
`ontopunk_2.3.0_amd64.AppImage` (80,349,688 bytes, sha256
`588b57e3f7982558b75965c82a03afbde3964f246cf0400160f7e90a204cf90a`) and
`ontopunk_2.3.0_aarch64.dmg` (1,558,627 bytes, sha256
`566424be08572d1756046c3112a0f1698e681aa34cf1ec83fd7f3bedbd41ff6e`).

Minor release: the `onto init --gnosis` first-run wizard, unsigned Linux and
macOS bundle builds next to the Windows installer, and the 30-second demo.

### Added

- `onto init --gnosis [--domain NAME]`: first-run gnosis wizard. It creates or
  reuses the local `human`, `sealer` and `vocab` keys in `gnosis-keys/` outside
  the repository, signs the `ontopunk-core` version 1 vocabulary package and
  writes `kp:claim:<domain>:first-evidence`, justified by the sealed bytes of
  `README.md` (or `memory/README.md`). Idempotent; `--json` adds a `gnosis`
  object to the `ontopunk.init/1` envelope.
- CI bundle jobs `ui-bundle-linux` (unsigned `.deb` and `.AppImage`) and
  `ui-bundle-macos` (unsigned `.dmg`) next to `ui-bundle` (unsigned Windows
  NSIS); workflow artifacts only, no signing and no release publishing.
- 30-second demo recording under `assets/hero/` (mp4, GIF and poster) built
  from a real `onto init --gnosis` run, real desktop-app interaction frames
  and a stand-in agent script against the core API.

### Changed

- Version `2.3.0` across `pyproject.toml`, `ontopunk/__init__.py`,
  `ui/package.json` and its lockfile, `ui/src-tauri/Cargo.toml`, the
  `ontopunk-desktop` `Cargo.lock` entry, `ui/src-tauri/tauri.conf.json` and the
  version badge `assets/badges/version-2-3-0.svg` (replacing
  `version-2-2-2.svg`); README, docs, showcase entry 19 and tests updated.

## [2.2.2] - 2026-12-31

Released on 2026-12-31: tag `v2.2.2` at `65abfda` with green CI on the tagged
commit and on main, and the GitHub release carrying the unsigned Windows
installer asset `ontopunk_2.2.2_x64-setup.exe` (1,341,011 bytes, sha256
`61abd136318653bf6ac095f33237a788b55f5bbefe867d88ba3cf5f5f4fd7a25`).

Patch release: the desktop tabs are reordered with **Knowledge map** first and
**Knowledge** second; the app still opens on the inbox.

### Changed

- Desktop tab order: `NAV_ROUTES` now lists **Knowledge map** (`#/knowledge-map`)
  as the first tab on the left, then **Knowledge** (`#/knowledge`), followed by
  Inbox, Pages & domains, Review queue, Brief, Search and Memory map. The
  default route stays the inbox; hrefs and views are unchanged.
- Version `2.2.2` across `pyproject.toml`, `ontopunk/__init__.py`,
  `ui/package.json` and its lockfile, `ui/src-tauri/Cargo.toml`, the
  `ontopunk-desktop` `Cargo.lock` entry, `ui/src-tauri/tauri.conf.json` and the
  version badge `assets/badges/version-2-2-2.svg` (replacing
  `version-2-2-1.svg`); README, docs, showcase entry 18 and tests updated.

## [2.2.1] - 2026-12-31

Released on 2026-12-31: tag `v2.2.1` at `cf77ebc` with green CI on the tagged
commit and on main, and the GitHub release carrying the unsigned Windows
installer asset `ontopunk_2.2.1_x64-setup.exe` (1,340,234 bytes, sha256
`b61b9df7fdcca02fbcdf6a19d8a1d07b0074d82968e57d7d8adb80b52bf51fba`).

Patch release: a Doubt signed again on the same statement after a resolution
reopens it instead of being deduplicated as an already-closed event.

### Fixed

- Repeated gnosis Doubt after a resolution: `gnosis_service.doubt` (and
  `onto knowledge doubt`) now signs the next round with an optional `nonce`
  (integer >= 2) when the base doubt event is already closed by a resolution;
  identical open doubts remain a no-op. The verifier accepts `nonce` only as
  an integer >= 2. `onto knowledge state`, the Knowledge tab and the Knowledge
  map now show `contested` again on the second Doubt.

### Changed

- Version `2.2.1` across `pyproject.toml`, `ontopunk/__init__.py`,
  `ui/package.json` and its lockfile, `ui/src-tauri/Cargo.toml`, the
  `ontopunk-desktop` `Cargo.lock` entry, `ui/src-tauri/tauri.conf.json` and the
  version badge `assets/badges/version-2-2-1.svg` (replacing
  `version-2-2-0.svg`); spec, docs, showcase entry 18 follow-up and tests
  updated.

## [2.2.0] - 2026-12-30

Released on 2026-12-30: tag `v2.2.0` at `35f6043` and the GitHub release
carrying the unsigned Windows installer asset `ontopunk_2.2.0_x64-setup.exe`
(1,339,865 bytes, sha256
`d1574c02480db7dabbd62322d40d8401213b6c979f0fe42717eea3588eaa2227`). The
tagged CI run 52855998230 had check, ubuntu, windows, ui and ui-bundle green
but the macOS test leg cancelled; the v2.2.1 runs 52860277628 (tag) and
52860272067 (main) were fully green.

The optional gnosis v0.3 knowledge layer and its desktop Knowledge view and Knowledge map.

### Added

- gnosis v0.3 knowledge ontology (`spec/gnosis.md`, `spec/README.md`, `spec/decisions.md`): canonical JSON, domain-separated digests, Ed25519 signatures, six kinds and ten relations (`ontopunk-core` vocabulary version 1), reserved `## Links`, knowledge pages `kp:<kind>:<domain>:<local>`, evidence manifests with W3C-style `TextQuoteSelector`/`FragmentSelector` annotations, sealed objects and append-only signed events under `memory/.gnosis/`.
- Deterministic argumentation kernel in stdlib-only Python: Dung grounded semantics, JTMS-inspired justification graph, ASPIC+-inspired strict/defeasible rules (`derived-from`, `citation`, `defeasible-from`), undercut doubts, `affected` yellow semaforo, split red/yellow impact, strict rejection of invalid proof objects, six offline test vectors `a`-`f` under `spec/vectors/`.
- Core modules `gnosis.py`, `gnosis_verify.py`, `gnosis_grounded.py`, `gnosis_workspace.py`, `gnosis_keys.py`, `gnosis_write.py` and `gnosis_service.py`; user-scoped Ed25519 key files under `gnosis-keys/` in the app config directory (never tracked); knowledge page/manifest writer; local verifier policy from user keys plus signed workspace vocabulary objects.
- CLI `onto knowledge state|inbox|graph|keys|doubt|resolve` with envelopes `ontopunk.knowledge_state/1`, `ontopunk.knowledge_inbox/1`, `ontopunk.knowledge_graph/1`, `ontopunk.knowledge_keys/1` and `ontopunk.knowledge_event/1`; `doubt` and `resolve` sign human events and validate them against a trial bundle before append; `graph` returns statement nodes, relation edges and impact; `keys` lists public local key metadata (no seeds); the gnosis inbox is separate from the anchor-page `ontopunk.inbox/1` N.
- Desktop app Knowledge tab (`#/knowledge`): knowledge inbox attention sections (`contested`, `refuted`, `affected`, `proposed`), computed state tiles and table with `affected` flag and proof handles, split red/yellow impact, a gnosis-key selector listing human keys from `gnosis-keys/` with the last choice remembered in webview storage, and signed human Doubt/Resolve forms with client-side validation and refresh after success.
- UX: the gnosis signing key is auto-selected and its fingerprint is never rendered in the UI (single human key shows only "Signing as <label>", multiple human keys show a label-only dropdown); after a signed Doubt the Resolve form is prefilled from the last signed doubt so no sha256 event id needs to be pasted; the Knowledge map legend states doubt propagation direction (to derived statements, not premises).
- Dedicated Knowledge map tab (`#/knowledge-map`): full-width React Flow graph of gnosis statements and links with deterministic dependency layout, state cards (justified, affected, contested, refuted, proposed, superseded), proof handles, relation-toned edges, animated red/yellow doubt propagation, active-cascade panel, statement inspector and quick **Sign a doubt**/**Resolve a doubt** actions on the right; collapsible **Legend** rail on the left; graph refresh after signed events.
- Rust bridge methods `knowledge_state`, `knowledge_inbox`, `knowledge_graph`, `knowledge_keys` (read; `knowledge_keys` repo-less) and `knowledge_doubt`, `knowledge_resolve` (write, validated scalar params); allowlist grows from 20 to 26 methods.
- Docs: gnosis command/envelope contracts in `docs/contracts.md`, knowledge page/manifest format in `docs/format.md`, Knowledge view and bridge details in `docs/ui.md`, README section and docs map, `spec/README.md` status and scope.

### Changed

- Version `2.2.0` across `pyproject.toml`, `ontopunk/__init__.py`,
  `ui/package.json` and its lockfile, `ui/src-tauri/Cargo.toml`, the
  `ontopunk-desktop` `Cargo.lock` entry, `ui/src-tauri/tauri.conf.json` and the
  version badge `assets/badges/version-2-2-0.svg` (replacing
  `version-2-1-1.svg`); docs, README and tests updated.

### Fixed

- Knowledge pages (`kind` header) are excluded from anchor-page scans: `onto check`, the anchor inbox N, `review`/domains and anchor-page lookup ignore them instead of reporting anchor header lint errors; anchor pages are unchanged.
- Invalid proof objects in a bundle are rejected loudly (`invalid proof <id>: ...`) instead of being silently skipped; statements without proof objects stay `proposed`.

## [2.1.1] - 2026-12-24

Released on 2026-12-24: tag `v2.1.1` at `368b2c5` with green CI and the GitHub
release carrying the unsigned Windows installer asset
`ontopunk_2.1.1_x64-setup.exe` (1,329,182 bytes).

### Fixed

- `onto ui` now finds the installed Windows desktop app before the repository
  build: binary resolution tries `ONTOPUNK_UI_BIN`, then `ontopunk-desktop`
  on `PATH`, then on Windows the per-user NSIS install
  `%LOCALAPPDATA%\ontopunk\ontopunk-desktop.exe` when `LOCALAPPDATA` is set
  and the file exists, and only then the repository build
  `ui/src-tauri/target/release/ontopunk-desktop(.exe)`. Previously a stale
  development build in the repository target directory could shadow the
  installed 2.1.0 app because the NSIS installer does not add the app to
  `PATH`. The not-found message now also mentions the installed location.
  Other platforms keep the env, `PATH`, repository-build order (no verified
  install path yet).

### Changed

- Version `2.1.1` across `pyproject.toml`, `ontopunk/__init__.py`,
  `ui/package.json` and its lockfile, `ui/src-tauri/Cargo.toml`, the
  `ontopunk-desktop` `Cargo.lock` entry, `ui/src-tauri/tauri.conf.json`, the
  version badge `assets/badges/version-2-1-1.svg` (replacing
  `version-2-1-0.svg`) and tests.
- `docs/contracts.md`, `docs/ui.md`, README, `memory/cli/exit-codes.md`,
  `showcase/17-repo-selector.md` and `tests/test_repo_files.py` document and
  lock the 2.1.1 resolution order and measured test counts.

## [2.1.0] - 2026-12-23

Released on 2026-12-23: tag `v2.1.0` at `25fee9e` with green CI and the
GitHub release carrying the unsigned Windows installer asset
`ontopunk_2.1.0_x64-setup.exe` (1,329,181 bytes).

### Added

- `onto repos [list | add PATH | remove PATH] [--json]`: CLI management of the
  user-level repository registry `repos.json` (same app config directory as the
  desktop settings; `ONTOPUNK_CONFIG_DIR` override; OS paths in
  `docs/contracts.md`). `onto repos` lists normalized, normcase-deduplicated
  entries with states `ready`/`missing`/`uninitialized` computed on read;
  `add` requires an initialized repository (`memory/`); `remove` is idempotent
  and works for vanished directories. `onto init` registers the repository
  best-effort after success (a registry failure warns on stderr and keeps exit
  0). Tolerant read vs strict write: listing a corrupt registry exits 0 with
  `warning: "corrupt repos.json: treated as empty"`; `add`/`remove` exit 2 with
  `invalid repos.json: <detail>`.
- `ontopunk.repos/1` (`counts`, `repos`, `warning`) and
  `ontopunk.repos_change/1` (`action`, `path`, `changed`) JSON envelopes.
- `service.list_repos(env=None)`, `register_repo(root, env=None)` and
  `remove_repo(path, env=None)` exported by `ontopunk.core`; new
  `ontopunk/core/repos.py` module; contract and architecture tests.
- Desktop repository selector: the header repository name is a
  `<details>/<summary>` switcher listing installed repositories; the Setup
  panel (also used by the no-repository gate) shows the same "Installed
  repositories" panel with "Refresh list". Ready entries open the repository
  through `onto_ping({repo})`; `missing`/`uninitialized` entries stay disabled
  with state labels; the typed path field remains as fallback. Rust bridge
  method `repos` (`onto repos --json`, repo-less, allowlist 19 -> 20 methods)
  and `saved_repo` in `lib.rs` so a vanished saved repository opens the Setup
  gate with the selector.
- Development showcase entry 17 (`showcase/17-repo-selector.md`).

### Changed

- Version `2.1.0` across `pyproject.toml`, `ontopunk/__init__.py`,
  `ui/package.json` and its lockfile, `ui/src-tauri/Cargo.toml` and
  `Cargo.lock`, `ui/src-tauri/tauri.conf.json`, the version badge
  `assets/badges/version-2-1-0.svg` (replacing `version-2-0-1.svg`) and tests.
- `docs/contracts.md`, `docs/ui.md`, README and `tests/test_repo_files.py`
  document and lock `onto repos`, the registry format, the repo-less bridge
  method and the selector; measured numbers updated (510 Python tests, 188
  Vitest tests in 13 files, 30 Rust tests, Vite CSS 58.44 kB / JS 601.45 kB).
- Registry concurrency and selector polish: `onto repos add/remove` serialize
  mutations across processes with `repos.json.lock` (exclusive create, bounded
  5 s retry, stale takeover after 30 s, ownership check, strict re-read inside
  the lock) and write through a unique `mkstemp` temp file plus `os.replace`,
  so concurrent `onto init` or add/remove processes keep every entry (a lock
  timeout exits 2 for `add`/`remove` and warns with exit 0 for `onto init`).
  `ONTOPUNK_CONFIG_DIR` is stripped, `~`-expanded and resolved to an absolute
  path (whitespace-only ignored). The selector normalizes Windows drive paths
  (separators, trailing separator, case), uses focusable `aria-disabled`
  entries, closes the header `<details>` on pick/setup link/outside
  pointerdown/Escape, shows switch errors in the menu, and moves the open-repo
  transition into the unit-tested `planRepoOpen` helper.

## [2.0.1] - 2026-12-22

Released on 2026-12-22: tag `v2.0.1` at `7e1cb37` with green CI and the
GitHub release carrying the unsigned Windows installer asset
`ontopunk_2.0.1_x64-setup.exe` (1,328,105 bytes).

### Added

- `onto install-chat` CLI subcommand: writes the six chat slash commands
  (`/onto-note`, `/onto-status`, `/onto-page`, `/onto-search`, `/onto-brief`,
  `/onto-check`) and the auto-discovery rule for OpenCode, Claude Code,
  Cursor, Google Antigravity and Grok Build to user agent configs, with the
  same options as `install_onto.py` (`--home PATH`, `--no-agent-rules`,
  `--no-agent-commands`, `--rules-only`) plus `--json`, which prints the
  `ontopunk.install_chat/1` envelope. Offline, deterministic and idempotent;
  user scope only, no project files.
- `ontopunk.install_chat/1` JSON envelope (`home`, `entries`, `counts`,
  `message`) documented in `docs/contracts.md` and locked by contract tests.

### Changed

- The installer logic lives in `ontopunk/install_chat.py`; the root
  `install_onto.py` is a thin wrapper that calls the package function with the
  same flags and behavior for repository checkouts.
- The GitHub release for this version carries the unsigned Windows NSIS
  installer as a release asset (`ontopunk_2.0.1_x64-setup.exe`); the CI
  `ontopunk-windows-nsis` artifact remains. The `v2.0.0` installer asset was
  attached to the old release separately.
- Version `2.0.1` across `pyproject.toml`, `ontopunk/__init__.py`,
  `ui/package.json` and its lockfile, `ui/src-tauri/Cargo.toml` and
  `Cargo.lock`, `ui/src-tauri/tauri.conf.json`, the version badge
  `assets/badges/version-2-0-1.svg` and tests.

### Fixed

- Chat slash commands are reachable from a pip/uv install: `onto install-chat`
  works after `pip install`/`uv tool install` (the package ships only
  `ontopunk*`), and `python install_onto.py` stays for clones. README
  quickstart and `docs/chat.md` document both paths; previously only the
  repository script existed.
- README and `docs/ui.md` point at the unsigned Windows installer in the
  GitHub release assets as well as the CI `ontopunk-windows-nsis` artifact.

## [2.0.0] - 2026-12-22

### Added

- Unified inbox: `inbox(root)` and `ontopunk.inbox/1` are the single producer
  of the inbox and count N = pending proposals + certified needs-review/stale
  pages + draft pages; `onto inbox [--json]` exposes it. Cards carry `text`,
  `anchors`, `files` and `diff`, plus certify defaults. The desktop app opens
  on the inbox (Proposals / Needs review / New pages).
- Edit and certify: `onto revise <target>` and `ontopunk.revise/1` edit fields
  and body then certify (or create/keep a draft with `--draft`) in one atomic
  service call; `--body-file -` reads UTF-8 from stdin. The minimal editor in
  the app uses the same `revise` bridge method.
- `onto init --json` and `ontopunk.init/1`.
- Chat slash commands: `install_onto.py` writes six user-scope commands
  (`/onto-note`, `/onto-status`, `/onto-page`, `/onto-search`, `/onto-brief`,
  `/onto-check`) and an auto-discovery rule for OpenCode, Claude Code, Cursor,
  Google Antigravity and Grok Build; `docs/chat.md` documents the CLI `--json`
  mapping. No chat command certifies, revises or discards.
- Unsigned Windows installer: Tauri bundle is active with the `nsis` target
  (`ui/src-tauri/tauri.conf.json`); `npm run tauri build` from `ui/` writes the
  unsigned NSIS installer under `ui/src-tauri/target/release/bundle/nsis/`.
  The CI `ui-bundle` job on `windows-latest` builds it and uploads it as the
  `ontopunk-windows-nsis` artifact (no signing, no release, no auto-update).
- README rewritten for v2.0.0 (git quickstart with pip/uv, inbox and
  human-only certification, desktop app and unsigned installer, limits, docs
  links) and version badge `assets/badges/version-2-0-0.svg`.

### Changed

- Version `2.0.0` across `pyproject.toml`, `ontopunk/__init__.py`,
  `ui/package.json` and its lockfile, `ui/src-tauri/Cargo.toml` and
  `Cargo.lock`, `ui/src-tauri/tauri.conf.json`, the version badge and tests.
- Breaking: `ontopunk.check/2` replaces `ontopunk.check/1` (`snapshot`,
  `committed`, `violations`, `warnings` removed; `ok` true iff structural lint
  is empty; `info` holds informational freshness rows). `onto check` is
  structural lint only; `needs-review`, `stale` and draft unresolved anchors
  never make it exit 1.
- `onto note` now requires `--domain` and at least one `--anchor`; missing or
  invalid inputs exit 2 and write nothing. Existing stored notes without these
  fields remain readable, listable and discardable, and one-click certify
  stays disabled for them until the fields are supplied.
- Candidate certify defaults: domain from `--domain` or the candidate record,
  owner from `--owner` or the domain steward in `memory/<domain>/_domain.md`,
  anchors from `--anchors` or the candidate's stored anchors, slug from the
  candidate id; unresolvable defaults exit 2.
- The four page sections (`Facts`, `Decisions`, `Invariants and traps`,
  `Open questions`) are recommended, not linted; missing, duplicate or
  out-of-order headings are no longer lint findings.
- UI fixtures add `mini-inbox.json`/`bench-inbox.json` and move check fixtures
  to `ontopunk.check/2`; `tests/bench_gate.py` is replaced by
  `tests/bench_brief.py` (brief benchmark only).

### Removed

- The commit gate: the staged index check mode, the index snapshot loader,
  the staged gitscan helpers, gate rules 1–4, the pre-commit delegate
  documentation (`docs/gate.md`), `memory/gate/*`, the gate benchmark
  (`tests/bench_gate.py`, `docs/bench/gate.json`,
  `examples/bench-repo/bench/gate_cases.json`) and the CI gate step.
  Freshness states are informational and never block a commit; there is no
  `--no-verify` story and no index-versus-working-tree split.

### Migration from 1.0.0

- **No hook to remove.** ontopunk 1.0.0 never wrote `.git/hooks` or
  `.git/qprotocol`; it shipped no hook installer. If you wired a pre-commit
  delegate by hand following the old `docs/gate.md`, delete that entry from
  your hook (or run your hook framework's uninstall step); the only
  Q-PROTOKOL chain is independent and never calls `onto`.
- **`onto check --staged` is gone.** `--staged` is no longer an option (exit 2
  as an unknown option); scripts or CI jobs that called it should call
  `onto check` and treat `ok`/`lint` as structural lint only, with `info` rows
  informational and never blocking.
- **Consumer code reading `ontopunk.check/1`** must switch to
  `ontopunk.check/2`: `ok` (bool) and `lint` (structural findings) replace the
  removed `snapshot`, `committed`, `violations` and `warnings` keys; `info`
  carries `needs-review`, `stale` and `unresolved-anchor` rows.
- **Old notes** stored before 2.0.0 without `--domain` or `--anchor` remain
  readable and discardable; supply domain/anchors and owner in the app's
  "Edit and certify" (`onto revise`) or with `onto certify` flags.
- **Pages** need no rewrite: the four sections and `certified_anchors` /
  `certified_body` stamps stay valid; re-certify only pages you want to
  refresh after review.

## [1.0.0] - 2026-12-21

### Added

- Project memory (M1): tracked `memory/<domain>/<slug>.md` pages and optional
  `memory/<domain>/_domain.md` domain files with a strict `---` header
  (`title`, `owner`, `status`, `anchors`, optional `sources`,
  `certified_anchors`, `certified_body`, `certified_commit`), four canonical
  body sections (`Facts`, `Decisions`, `Invariants and traps`, `Open
  questions`) and structural lint with `path:line` findings.
- Anchors and freshness (M1): `path` and `path#symbol` code anchors,
  LF-normalized sha256 content hashes, Python AST symbol resolution with
  identifier fallback, and the four states `fresh`, `needs-review`, `stale` and
  `draft` with reasons (`anchor-changed`, `body-changed`, `anchor-missing`,
  `symbol-missing`).
- Service layer and CLI (M1): `ontopunk/core/` as the only write path and JSON
  shape owner, a thin `ontopunk/cli/`, the `onto` command (also
  `python -m ontopunk`) with exit codes 0/1/2, text output and versioned
  `ontopunk.<name>/1` envelopes from `ontopunk/core/jsonfmt.py`; reserved
  `onto ui` (exit 2, "available from M9").
- Read commands (M1, M3): `onto review`, `onto domain [list | show]`,
  `onto check`, `onto page`, `onto candidates`, `onto graph` (domains -> pages
  -> anchors with shared anchor nodes merged).
- Candidates and the human-gated write loop (M2): `onto note`, `onto certify`
  (candidate promotion to a new page, page re-stamp, `--draft` demotion),
  `onto discard`; local `.onto/notes.jsonl` and `.onto/decisions.json` with
  atomic writes, idempotent notes and decision suppression.
- Ranking, search and brief (M3): tokenizer and weights, result key with
  tiers, freshness and usage tie-breakers, `onto search`, `onto brief` with
  Markdown and JSON output, `path:line` citations, `--max-chars` budget with
  line-boundary truncation (`[truncated]`) and `## Omitted (budget)`.
- Feedback and usage (M3): local `.onto/usage.json` counters (`included`,
  `helpful`, `unhelpful`), `onto feedback`, pure `brief(...)` with
  `record_brief` as the only writer of `included`, `--no-usage`.
- Learned layer (M4): `onto learn` rebuilds `.onto/learned/snippets.jsonl`
  atomically from docs, comments/docstrings and commit messages with regex
  extractors, exclusions (Q layer, `.onto/`, `ui/`, `showcase/`, binary,
  oversized, secret-like paths, private-key blocks), caps, suppression and
  byte-identical rebuilds.
- Commit gate (M5): `onto check --staged` reads the git index, lints it and
  blocks commits that touch anchors of certified pages unless the page is fresh
  in the index; state-aware gate rules 1–4; `ontopunk.check/1`; pre-commit
  delegate wiring and Q-PROTOKOL chain order documented in `docs/gate.md`.
- Documentation (M6): `docs/contracts.md`, `docs/format.md`,
  `docs/freshness.md`, `docs/ranking.md`, `docs/learn.md`, `docs/gate.md` and
  the desktop app design in `docs/ui.md`.
- Dogfooding and packaging (M6): ontopunk's own tracked memory under
  `memory/`, the `examples/mini` example project, the `examples/bench-repo`
  benchmark fixture with tasks and answer key, local SVG badges in
  `assets/badges/`, `README.md`, `LICENSE` (MIT), `CHANGELOG.md`,
  `CONTRIBUTING.md`, `pyproject.toml` (`requires-python >= 3.8`,
  `dependencies = []`, script `onto`) and `.github/workflows/ci.yml` (`check`
  and `test` jobs, test matrix on Linux, Windows, macOS with Python 3.12 and
  ubuntu-22.04 with Python 3.8).
- Repository hygiene check `tests/check_repo.py` (Python 3.8 grammar guard,
  tracked-file scan for layer paths, machine paths and personal emails,
  relative Markdown link check; M8 adds the UI source scan and lockfile
  checks).
- Benchmarks (M7): `tests/bench_gate.py` builds temporary repositories from
  `examples/bench-repo`, applies the 23 seeded staged diffs in
  `examples/bench-repo/bench/gate_cases.json` (13 anchor-touch, 6 benign,
  4 re-certify), runs the real CLI `check --staged` and writes
  `docs/bench/gate.json`: 23/23 matched, 0 wrong blocks, 0 wrong allows.
  With `--brief` it writes `docs/bench/brief.json`: 8 tasks at `max_chars`
  6000, rendered 1250..3151 chars, memory 351..1212 chars, 0 truncated,
  0 omitted. `tests/bench_agent_score.py` validates the schema and consistency
  of `docs/bench/agent_ab.json`, reports the A/B outcome (including whether the
  old threshold is met) and exits 0 when the file is valid; since v4.12 there
  is no threshold gate. The CI `test` job runs both scripts.
- Agent A/B (M7): 8 tasks, one fresh session per arm per task (16 sessions,
  same agent `dev subagent` and model `opencode-go/deepseek-v4.1-flash`), arm A
  starting with `onto brief --task "<prompt>"`, arm B with the same task text
  and no brief, with full read access to the repository copy including
  `memory/`. Result: arm A 8/8, arm B 8/8; small N, one agent, one fixture, no
  statistical claims. Recorded in `docs/bench/agent_ab.json`.
- Dogfooding proof (M7): a real commit (`fcc93b6`, deduplicating git
  subprocess error handling in `ontopunk/core/gitscan.py`) was blocked by
  `onto check --staged` (`gate/commit-gate` needs-review, reason
  `anchor-changed ontopunk/core/gitscan.py#staged_changed_paths`), fixed by
  re-certifying `memory/gate/commit-gate.md` and staging it (`check --staged`
  exit 0), then committed; a brief used in the task named `gate/commit-gate`
  and its needs-review warning.
- Desktop app (M8): `ui/` — Tauri `2.13.1` + React `19.3.1` + TypeScript
  `5.9.3` + Vite `8.4.4` + `@xyflow/react` `13.1.0` + Vitest `5.1.2`; Rust
  pinned to `1.99.0` in `ui/src-tauri/rust-toolchain.toml`; committed
  `ui/package-lock.json` and `ui/src-tauri/Cargo.lock`; unsigned executable
  build with `npm run tauri build -- --no-bundle` (no installers or bundles).
- Views (M8): Dashboard; Pages & domains; Page detail (sections with
  `path:line` citations, anchor panel with diff or last commit, re-certify,
  demote to draft, feedback); Review queue (promote form with page preview,
  discard with confirmation); Brief builder (preview never records usage,
  "mark used" records it); Search; Memory map (React Flow: domains -> pages ->
  anchors, shared anchors merged, state colours and shapes, legend, filters,
  zoom/pan/minimap, click a page opens its detail, click an anchor highlights
  incident pages, read-only); Setup / Repository & CLI.
- Bridge and security (M8): `onto_call(method, params, repo)` and
  `onto_ping()` over a 15-method allowlist (read: `review`, `page`,
  `candidates`, `graph`, `domains`, `domain`, `brief_preview`, `search`,
  `check`; write: `certify_candidate`, `certify_page`, `demote_page`,
  `discard`, `feedback`, `brief_mark_used`), field validation,
  `std::process::Command` (no shell), `cwd` = repository root, 60 s timeout,
  envelope parsing and exit 0/1/2 mapping; capabilities only `core:default`;
  CSP self-only; no network client, remote URL, CDN, analytics or
  `dangerouslySetInnerHTML`; CLI resolution `onto_bin` -> `ONTO_BIN` -> `onto`
  on `PATH` -> `python -m ontopunk`; only the repository path and `onto_bin`
  persisted in the OS app config directory; `--repo <path>` startup argument.
- Launcher (M8): `onto ui [--repo PATH]` launches the desktop binary detached
  (`ONTOPUNK_UI_BIN` -> `ontopunk-desktop` on `PATH` -> built
  `ui/src-tauri/target/release/ontopunk-desktop(.exe)`); exit 0 on success,
  exit 2 with build instructions when missing or on invalid `--repo`; `--json`
  is not accepted.
- Design system "Brass Gate" (M8): dark and light palettes (default via
  `prefers-color-scheme`), CSS custom properties, system fonts only, state
  shapes plus text, contrast ledger tested in `ui/src/styles/tokens.test.ts`
  (>= 4.5:1), single column under 720 px.
- Theme control (M8): the header shows `THEME: SYSTEM -> LIGHT -> DARK`; the
  choice forces the palette through `data-theme` on the root element and
  persists in webview-local storage; `SYSTEM` follows `prefers-color-scheme`.
- UI fixtures and tests (M8): 16 committed envelopes in `ui/src/fixtures/`
  checked by `tests/test_ui_fixtures.py`; 154 Vitest tests in 11 files; 27 Rust
  tests (8 unit + 19 integration); `tsc -b`, Vite build (CSS 54.82 kB, JS
  571.97 kB / 179.92 kB gzip), `cargo check` and
  `npm run tauri build -- --no-bundle` (unsigned executable about 3.39 MB)
  pass locally.
- CI `ui` job (M8): `ubuntu-22.04` with Node 26, pinned Rust and
  `webkit2gtk-4.1` build packages running `npm ci`, `npm run typecheck`,
  `npm test`, `npm run build`, `cargo test`, `cargo check` and
  `npm run tauri build -- --no-bundle`; commented `ui-bundle` job for unsigned
  bundles cut from `v1.0.0`. The workflow runs on GitHub: the first full run
  (including the `ui` job) passed on 2026-12-21.
- Screenshots (M8): 11 files in `showcase/screenshots/15-desktop-*.png` — 9
  light (dashboard, pages, page detail, review, discard confirmation, brief,
  search, memory map, setup) and 2 dark (dashboard, memory map), captured
  against a neutral repository path with version 1.0.0; owner visual sign-off
  given on 2026-12-21.

### Changed

- Version `1.0.0` (M8): core, CLI, UI package and Tauri versions set to
  `1.0.0`; `docs/ui.md` updated from the M6 design to the as-built app; README
  updated with the desktop build/run steps, screenshots, measured UI numbers
  and limits; local version badge updated to `1.0.0`.
- `onto ui` implemented (M8): the reserved command now launches the desktop
  app (`--repo PATH` opens a repository) instead of exiting 2 with "available
  from M9".
- Kill criterion amended (owner decision v4.12, 2026-12-21): the agent A/B
  (leg (b): arm A >= 7/8 and strictly better than arm B) is not a release
  gate. The brief stays a product feature and the measured 8-task A/B result
  (arm A 8/8, arm B 8/8, `docs/bench/agent_ab.json`) stays recorded as
  measured data with its limits (small N, one agent, one fixture, one run per
  arm per task, no statistical claims). Legs (a) and (c) remain quality
  evidence and passed: gate benchmark 23/23 (0 wrong blocks, 0 wrong allows)
  and real commit `fcc93b6` blocked by `onto check --staged` on
  `gate/commit-gate` and fixed by re-certifying. `tests/bench_agent_score.py`
  validates schema and consistency of `docs/bench/agent_ab.json` and exits 0
  when the file is valid, reporting the A/B outcome without failing a build on
  the threshold.
- Milestone swap (owner decision v4.12, 2026-12-21): the human-interface
  milestone (Tauri + React + React Flow desktop app, formerly M9) replaces M8
  and releases as `v1.0.0`; the former standalone release milestone is absorbed
  into it. `v1.1.0` is no longer planned unless a new decision.

### Fixed

- M7 dogfooding fix: `fcc93b6` deduplicated git subprocess error handling in
  `ontopunk/core/gitscan.py`; the commit was blocked by `onto check --staged`
  on `gate/commit-gate` and fixed by re-certifying the page (also recorded
  under Added).

### Planned

- No next milestone is planned; `v1.1.0` is not planned. Tag `v1.0.0` and the
  GitHub release were published on 2026-12-21 with green CI on the tagged
  commit.
