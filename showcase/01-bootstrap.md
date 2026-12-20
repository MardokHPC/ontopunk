# 01 — Bootstrap

Date: 2026-12-20. Repository state: empty, no commits yet.

Before any code exists, the project folder becomes a git repository and the protocol working layer is installed locally.

## What happened

1. `git init -b main` creates the repository. The git identity is set for this repository only, with the public author identity (handle and GitHub noreply address).
2. `qp init qdev --name ontopunk` writes the local protocol layer and chains the pre-commit hook. The layer is excluded through the repository's git exclude file, so git cannot see it and no layer path is ever tracked.
3. `qp verify` checks the installation: layer present, every layer path ignored and untracked, hook active, declared state consistent. Exit code 0.

The part worth capturing: right after initialization, `git status --short --branch` prints one line (`## No commits yet on main`) and nothing else, while the local layer is on disk and the hook is armed. The working layer exists; git does not list it.

![Terminal capture: git init, qp init qdev --name ontopunk, qp verify, git status](screenshots/01-bootstrap.png)

Capture rendered from real terminal output; machine-specific paths are replaced with `<repo>`, blank lines and the two `git config` commands are laid out for readability.

## Commands

```bash
qp --version                          # 0.1.0
git init -b main
git config user.name "Mardok"
git config user.email "322588107+MardokHPC@users.noreply.github.com"
qp init qdev --name ontopunk
qp verify                             # exit code 0
git status --short --branch
```

Result: `qp verify` exits 0; `git ls-files` is empty; first commit not made yet — it will go through the pre-commit hook once there is something to commit.
