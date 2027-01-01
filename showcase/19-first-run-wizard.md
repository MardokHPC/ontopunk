# First-run wizard, Linux/macOS bundles and the 30-second demo

Released in `v2.3.0` (2026-12-31): the first-run wizard `onto init --gnosis`,
CI bundle jobs for Linux and macOS next to the Windows installer, and a
30-second demo recording built from a real terminal session and real
desktop-app interaction frames.

## What landed

- **`onto init --gnosis`.** New core module `gnosis_init.py` and service
  `init_gnosis(root, domain=None, env=None)`; the CLI flag `--gnosis` on
  `onto init` creates or reuses the local `human`, `sealer` and `vocab` keys
  in `gnosis-keys/` (outside the repository, seeds never printed), signs the
  `ontopunk-core` version 1 vocabulary package (six kinds, ten relations, three
  rules, the non-explosive axiom), and writes the first knowledge page
  `memory/<domain>/first-evidence.md` (`kp:claim:<domain>:first-evidence`)
  with a sealed `artifact` root over `README.md` (or `memory/README.md`) and a
  `root` proof, so the statement computes to `justified`. The default domain is
  `core`. Idempotent: a second run reports `existing` for keys, vocabulary and
  statement, writes nothing new and leaves computed states unchanged. `--json`
  adds a `gnosis` object (`domain`, `keys`, `vocab`, `statement`, `state`) to
  the `ontopunk.init/1` envelope; the text output keeps the normal init lines
  and adds the `gnosis:` block with keys by role, vocabulary digest, statement
  and next commands (`onto knowledge state`, `onto ui --repo .`, the doubt and
  resolve shapes with the human fingerprint).
- **CI bundles for Linux and macOS.** `ui-bundle-linux` (`ubuntu-22.04`) runs
  `npm run tauri build -- --bundles deb,appimage`, installs `libfuse2` and
  `patchelf` for the AppImage tooling and uploads `ontopunk-linux-bundles`
  (`bundle/deb/*.deb`, `bundle/appimage/*.AppImage`); `ui-bundle-macos`
  (`macos-latest`, 60 minutes) runs `--bundles dmg` and uploads
  `ontopunk-macos-dmg` (`bundle/dmg/*.dmg`). Both stay unsigned, with no
  signing, no notarization and no release publishing, exactly like the Windows
  `ui-bundle` job they sit next to (`ontopunk-windows-nsis`).
- **30-second demo recording.** `assets/hero/demo.mp4` (1920x906, 30 s),
  `assets/hero/demo.gif` (880 px, for the README) and
  `assets/hero/demo-poster.png`. Built from: a real `onto init --gnosis
  --domain retry` run on a small demo repository (`retry.py`, a real run log),
  a stand-in agent script that proposes gnosis statements through the core
  API, real desktop-app frames captured over WebView2 CDP (dark theme) while
  the Knowledge map selects the wrong claim, types a Doubt reason, signs it and
  shows the red/yellow cascade, then reloads after the agent's next prompt
  supersedes the wrong claim with a justified one. The terminal pane is
  re-rendered from the real command output; the app pane is the real app.
- **Q layer.** The `qp-criteria` scope in `QDEVhandoff.md` now lists `.github/`
  so the CI workflow change passes `qp check --staged`; `gnosis_init` was added
  to the architecture test module whitelist; the `memory/cli` and
  `memory/ranking` dogfood stamps were recertified.

## Release (2026-12-31, v2.3.0)

Version 2.3.0 was released on 2026-12-31: tag `v2.3.0` at `1aeb45b` with green
CI on the tagged commit (run 53035964124) and on main (run 53035938025), and
the GitHub release "ontopunk v2.3.0" carrying four unsigned assets:
`ontopunk_2.3.0_x64-setup.exe` (1,339,661 bytes, sha256
`6628329cf406decfb5b2f9939cb0dc9372826d04b97e8e614dbc2ecb3b6cb525`),
`ontopunk_2.3.0_amd64.deb` (1,803,506 bytes, sha256
`4eabb362db4f418591d5f4f954ade5155801efe962551b544acd5a8093fbbb67`),
`ontopunk_2.3.0_amd64.AppImage` (80,349,688 bytes, sha256
`588b57e3f7982558b75965c82a03afbde3964f246cf0400160f7e90a204cf90a`) and
`ontopunk_2.3.0_aarch64.dmg` (1,558,627 bytes, sha256
`566424be08572d1756046c3112a0f1698e681aa34cf1ec83fd7f3bedbd41ff6e`).

## Follow-up (2027-01-01, v2.3.1)

Version 2.3.1 was released on 2027-01-01: tag `v2.3.1` at `490dabd` with green
CI on the tagged commit (run 53151064628) and on main (run 53151048922), the
first PyPI release `ontopunk` 2.3.1 from the publish workflow (run 53151064651),
and the GitHub release "ontopunk v2.3.1" carrying four unsigned assets:
`ontopunk_2.3.1_x64-setup.exe` (1,340,181 bytes, sha256
`334273774324ce702cc9e356bf8301997eb54bb05737d13a65ded6f988b100f9`),
`ontopunk_2.3.1_amd64.deb` (1,803,616 bytes, sha256
`24ea1f13fb75649a43e03671e41299298e23511488debbd481ba2b5e5d3f1923`),
`ontopunk_2.3.1_amd64.AppImage` (80,349,688 bytes, sha256
`5775d5d5276de2763251f9fa46a465edbc904746fdfef10cb49f9902160536d4`) and
`ontopunk_2.3.1_aarch64.dmg` (1,558,602 bytes, sha256
`fca1f99c16b18d752576470edd3cab627c7adc6e1f278b830823a10604f4c7cb`).

Packaging-only patch: complete `pyproject.toml` metadata for PyPI (`readme =
"docs/pypi.md"`, SPDX `license = "MIT"`, `license-files`, keywords, classifiers,
`[project.urls]`, `setuptools>=77`), `.github/workflows/publish.yml` (trusted
publishing on `v*` tags, environment `pypi`, `id-token: write`), the README
install block above the demo media with `pip install ontopunk` and the git URL
as fallback, first-launch notes for the unsigned builds, the
"AGENTS.md and CLAUDE.md" comparison table, and issue templates
(`install-problem`, `bug`). No runtime code changed; the published PyPI files
were `ontopunk-2.3.1-py3-none-any.whl` (97,041 bytes, sha256
`2c8035791a51617837726934deeb79275be7cab7f86df1aa0fa0aa0416e62cce`) and
`ontopunk-2.3.1.tar.gz` (220,128 bytes, sha256
`387b5c8efdc40a72b799dc6745bfc6abf2a1860e5d2509d06e551309f147e968`).

## Verification

- 576 Python `unittest` tests OK (1 skipped: symlink creation without
  privilege on Windows; 7 added in `tests/test_gnosis_init.py`).
- 204 Vitest tests in 16 files OK; 30 Rust tests OK; `npm run typecheck` OK.
- `python tests/check_repo.py` ok; six gnosis vectors 6/6; `qp prove` 3/3
  green.
- CI run 53023849176 on `main` at `f3d3865`: all nine jobs green (`check`, the
  four test legs, `ui`, `ui-bundle`, `ui-bundle-linux`, `ui-bundle-macos`)
  with artifacts `ontopunk-windows-nsis` (1,321,036 bytes),
  `ontopunk-linux-bundles` (81,471,554 bytes, `.deb` + `.AppImage`) and
  `ontopunk-macos-dmg` (1,548,727 bytes). The macOS bundler built the dmg from
  the existing `icon.png` without an `.icns` in `bundle.icon`.

## Notes

- The wizard deliberately stops at keys, vocabulary and the first statement:
  authoring new statements, evidence pages and bundle export remain core
  functions without a CLI or UI.
- The demo's agent is a deterministic stand-in script (`agent.py` in the demo
  repository, outside ontopunk) calling the documented core API; the engine
  computation, the human doubt signature and the desktop app are real.
- The macOS `.dmg` is arm64 (runner architecture) and unsigned; the Linux
  bundles are unsigned `.deb` and `.AppImage`. They are attached to the
  v2.3.0 GitHub release next to the Windows NSIS installer.
