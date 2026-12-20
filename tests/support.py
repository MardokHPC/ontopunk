"""Shared helpers and deterministic fixtures for the ontopunk test suite."""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import tempfile
import shutil
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
ROOT = TESTS_DIR.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ontopunk.core import anchors  # noqa: E402

VALID_BODY = (
    "## Facts\n"
    "- Fact one.\n"
    "## Decisions\n"
    "- Decision one.\n"
    "## Invariants and traps\n"
    "- Invariant one.\n"
    "## Open questions\n"
    "- Question one.\n"
)


class CliResult:
    __slots__ = ("code", "out", "err")

    def __init__(self, code, out, err):
        self.code = code
        self.out = out
        self.err = err


def write_file(root, rel, content):
    path = Path(root).joinpath(*rel.split("/"))
    path.parent.mkdir(parents=True, exist_ok=True)
    data = content if isinstance(content, bytes) else content.encode("utf-8")
    path.write_bytes(data)
    return path


def make_temp_dir(testcase):
    path = tempfile.mkdtemp(prefix="ontopunk-test-")
    testcase.addCleanup(shutil.rmtree, path, ignore_errors=True)
    return path


def make_temp_repo(testcase, files=None):
    root = make_temp_dir(testcase)
    if files:
        for rel in sorted(files):
            write_file(root, rel, files[rel])
    return root


def snapshot_tree(root):
    root_path = Path(root)
    result = {}
    for dirpath, dirnames, filenames in os.walk(str(root_path)):
        dirnames.sort()
        filenames.sort()
        rel_dir = Path(dirpath).relative_to(root_path).as_posix()
        for name in dirnames:
            key = name if rel_dir == "." else rel_dir + "/" + name
            result[key + "/"] = "<dir>"
        for name in filenames:
            path = Path(dirpath) / name
            key = name if rel_dir == "." else rel_dir + "/" + name
            result[key] = hashlib.sha256(path.read_bytes()).hexdigest()
    return result


def run_cli(args, cwd):
    env = os.environ.copy()
    existing = env.get("PYTHONPATH")
    env["PYTHONPATH"] = str(ROOT) + (os.pathsep + existing if existing else "")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.pop("PYTHONIOENCODING", None)
    proc = subprocess.run(
        [sys.executable, "-m", "ontopunk"] + list(args),
        cwd=str(cwd),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=60,
    )
    return CliResult(
        proc.returncode,
        proc.stdout.decode("utf-8", "replace"),
        proc.stderr.decode("utf-8", "replace"),
    )


def anchor_hash(files, anchor_text):
    path = anchor_text.split("#", 1)[0]
    data = files.get(path)
    if data is None:
        return "0" * 12
    if not isinstance(data, bytes):
        data = data.encode("utf-8")
    return anchors.hash_bytes(data)


def page_from_pairs(pairs, body=""):
    lines = ["---"]
    for key, value in pairs:
        if value == "":
            lines.append("%s:" % key)
        else:
            lines.append("%s: %s" % (key, value))
    lines.append("---")
    text = "\n".join(lines) + "\n"
    if body:
        text += body
    return text


def draft_page(title="Draft page", owner="team", anchor_texts=(), body="Draft body.\n"):
    pairs = [
        ("title", title),
        ("owner", owner),
        ("status", "draft"),
        ("anchors", ", ".join(anchor_texts)),
    ]
    return page_from_pairs(pairs, body)


def certified_header(anchor_texts, files, body=VALID_BODY, title="Certified page", owner="team"):
    pairs = [
        ("title", title),
        ("owner", owner),
        ("status", "certified"),
        ("anchors", ", ".join(anchor_texts)),
    ]
    stamps = ["%s=%s" % (text, anchor_hash(files, text)) for text in anchor_texts]
    pairs.append(("certified_anchors", ", ".join(stamps)))
    pairs.append(("certified_body", anchors.hash_bytes(body.encode("utf-8"))))
    return pairs


def certified_page(anchor_texts, files, body=VALID_BODY, title="Certified page", owner="team"):
    return page_from_pairs(certified_header(anchor_texts, files, body, title, owner), body)


FRESH_CODE = "def green():\n    return 1\n"
CHANGED_OLD_CODE = "def changed():\n    return 1\n"
CHANGED_NEW_CODE = "def changed():\n    return 2\n"

RICH_NOTES = (
    '{"id": "aaaaaaaaaaaa", "kind": "note", "text": "pending note"}\n'
    '{"id": "bbbbbbbbbbbb", "kind": "note", "text": "promoted note"}\n'
    '{"id": "cccccccccccc", "kind": "note", "text": "dismissed note"}\n'
)
RICH_SNIPPETS = (
    '{"id": "dddddddddddd", "kind": "snippet", "text": "pending snippet"}\n'
    '{"id": "eeeeeeeeeeee", "kind": "snippet", "text": "dismissed snippet"}\n'
)
RICH_DECISIONS = (
    '{"promoted": {"bbbbbbbbbbbb": "billing/promoted"}, '
    '"dismissed": ["cccccccccccc", "eeeeeeeeeeee"]}\n'
)


GIT_AUTHOR_NAME = "Mardok"
GIT_AUTHOR_EMAIL = "322588107+MardokHPC@users.noreply.github.com"
GIT_DATE = "2026-01-02T03:04:05+0000"


def git_env(testcase):
    config_dir = make_temp_dir(testcase)
    config_path = os.path.join(config_dir, "empty.gitconfig")
    write_file(config_dir, "empty.gitconfig", "")
    env = os.environ.copy()
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = config_path
    env["GIT_AUTHOR_NAME"] = GIT_AUTHOR_NAME
    env["GIT_AUTHOR_EMAIL"] = GIT_AUTHOR_EMAIL
    env["GIT_COMMITTER_NAME"] = GIT_AUTHOR_NAME
    env["GIT_COMMITTER_EMAIL"] = GIT_AUTHOR_EMAIL
    env["GIT_AUTHOR_DATE"] = GIT_DATE
    env["GIT_COMMITTER_DATE"] = GIT_DATE
    env["GIT_TERMINAL_PROMPT"] = "0"
    return env


def git_run(args, cwd, env):
    proc = subprocess.run(
        ["git"] + list(args),
        cwd=str(cwd),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=60,
    )
    if proc.returncode != 0:
        raise AssertionError(
            "git %s failed: %s"
            % (" ".join(args), proc.stderr.decode("utf-8", "replace"))
        )
    return proc.stdout.decode("utf-8", "replace").strip()


def git_commit(testcase, root, message, files=None):
    env = git_env(testcase)
    if files:
        for rel in sorted(files):
            write_file(root, rel, files[rel])
    git_run(["add", "-A"], root, env)
    git_run(["commit", "-q", "--allow-empty", "-m", message], root, env)
    return git_run(["rev-parse", "HEAD"], root, env)


def make_git_repo(testcase, files=None, commit=True, message="initial"):
    if shutil.which("git") is None:
        testcase.skipTest("git is not available")
    merged = {".gitignore": ".onto/\n"}
    if files:
        merged.update(files)
    root = make_temp_repo(testcase, merged)
    env = git_env(testcase)
    git_run(["init", "-q", "-b", "main"], root, env)
    if commit:
        git_commit(testcase, root, message)
    return root


def git_head(testcase, root):
    return git_run(["rev-parse", "HEAD"], root, git_env(testcase))


def make_rich_repo(testcase):
    """Fixture covering all four states, null/non-null domain fields, lint and candidates."""
    files = {
        "src/fresh.py": FRESH_CODE,
        "src/changed.py": CHANGED_NEW_CODE,
        "memory/billing/_domain.md": (
            "---\nsteward: billing-team\nscope: Billing rules.\n---\nSteward prose.\n"
        ),
        "memory/billing/fresh.md": certified_page(
            ["src/fresh.py#green"], {"src/fresh.py": FRESH_CODE}, title="Fresh page"
        ),
        "memory/billing/changed.md": certified_page(
            ["src/changed.py#changed"],
            {"src/changed.py": CHANGED_OLD_CODE},
            title="Changed page",
        ),
        "memory/billing/stale.md": certified_page(
            ["src/gone.py"], {}, title="Stale page"
        ),
        "memory/billing/draft.md": draft_page(
            title="Draft page", anchor_texts=["src/missing.py"]
        ),
        "memory/billing/Bad.md": "ignored because the slug is invalid\n",
        ".onto/notes.jsonl": RICH_NOTES,
        ".onto/learned/snippets.jsonl": RICH_SNIPPETS,
        ".onto/decisions.json": RICH_DECISIONS,
    }
    root = make_temp_repo(testcase, files)
    (Path(root) / "memory" / "empty").mkdir()
    return root
