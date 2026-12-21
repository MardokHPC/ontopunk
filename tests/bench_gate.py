#!/usr/bin/env python3
"""Gate benchmark and brief benchmark for ontopunk; exit 0 iff all cases match.

Builds temporary git repositories from ``examples/bench-repo``, applies the
seeded staged operations in ``examples/bench-repo/bench/gate_cases.json``,
runs the real CLI ``python -m ontopunk check --staged --json`` and writes a
deterministic ``docs/bench/gate.json`` (schema ``ontopunk.bench_gate/1``).
With ``--brief`` it runs the real CLI ``brief --task=... --no-usage --json``
for the eight tasks in ``bench/tasks.md`` and writes ``docs/bench/brief.json``
(schema ``ontopunk.bench_brief/1``). ``--out PATH`` overrides either output.
Per task, ``rendered_chars`` is the Markdown length, ``memory_chars`` is the
sum of included item body lengths, and ``truncated_items``/``omitted_items``
count budget effects.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BENCH_REPO = ROOT / "examples" / "bench-repo"
TASKS_PATH = BENCH_REPO / "bench" / "tasks.md"
CASES_PATH = BENCH_REPO / "bench" / "gate_cases.json"
DEFAULT_GATE_OUT = ROOT / "docs" / "bench" / "gate.json"
DEFAULT_BRIEF_OUT = ROOT / "docs" / "bench" / "brief.json"

SCHEMA_CASES = "ontopunk.bench_gate_cases/1"
SCHEMA_GATE = "ontopunk.bench_gate/1"
SCHEMA_BRIEF = "ontopunk.bench_brief/1"
CATEGORIES = ("anchor-touch", "benign", "recertify")
EXPECTED_EXIT = {"anchor-touch": 1, "benign": 0, "recertify": 0}
MIN_COUNTS = {"anchor-touch": 12, "benign": 6, "recertify": 4}
BRIEF_MAX_CHARS = 6000

TASK_IDS = ["T%d" % index for index in range(1, 9)]
EXPECTED_CATEGORY_COUNTS = {
    "memory-only": 2,
    "doc-contradiction": 2,
    "stale-page": 2,
    "draft-unverified": 1,
    "needs-review": 1,
}
TASK_BLOCK_SPLIT = re.compile(r"^### ", re.MULTILINE)
TASK_HEADING = re.compile(r"^(T\d+) — (.+)$")
ANSWER_ROW = re.compile(
    r"^\| (T\d+) \| ([a-z-]+) \| ([^|]+) \| ([^|]+) \|$", re.MULTILINE
)
PAGE_ID = re.compile(r"^[a-z0-9][a-z0-9-]*/[a-z0-9][a-z0-9-]*$")

GIT_AUTHOR_NAME = "Mardok"
GIT_AUTHOR_EMAIL = "ontopunk@users.noreply.github.com"
GIT_DATE = "2026-01-02T03:04:05+0000"


class BenchError(Exception):
    """Raised when the benchmark cannot run or its input data is invalid."""


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _is_safe_rel(path):
    if not isinstance(path, str) or path == "":
        return False
    if "\\" in path or ":" in path or path.startswith("/"):
        return False
    parts = path.split("/")
    if any(part in ("", ".", "..") for part in parts):
        return False
    return parts[0] != ".git"


def validate_operation(operation, prefix):
    """Return validation errors for one seeded operation."""
    errors = []
    if not isinstance(operation, dict):
        return ["%s must be an object" % prefix]
    kind = operation.get("op")
    if kind == "write":
        if not _is_safe_rel(operation.get("path")):
            errors.append("%s has an unsafe path" % prefix)
        if not isinstance(operation.get("content"), str):
            errors.append("%s.content must be a string" % prefix)
    elif kind == "delete":
        if not _is_safe_rel(operation.get("path")):
            errors.append("%s has an unsafe path" % prefix)
    elif kind == "rename":
        source = operation.get("from")
        target = operation.get("to")
        if not _is_safe_rel(source) or not _is_safe_rel(target):
            errors.append("%s has an unsafe path" % prefix)
        elif source == target:
            errors.append("%s source and destination are equal" % prefix)
    elif kind == "replace":
        if not _is_safe_rel(operation.get("path")):
            errors.append("%s has an unsafe path" % prefix)
        old = operation.get("old")
        new = operation.get("new")
        if not isinstance(old, str) or old == "":
            errors.append("%s.old must be a non-empty string" % prefix)
        if not isinstance(new, str):
            errors.append("%s.new must be a string" % prefix)
        if isinstance(old, str) and isinstance(new, str) and old == new:
            errors.append("%s.old and new are equal" % prefix)
    elif kind == "certify":
        page = operation.get("page")
        if not isinstance(page, str) or PAGE_ID.match(page) is None:
            errors.append("%s.page must be <domain>/<slug>" % prefix)
    else:
        errors.append("%s has unknown op: %r" % (prefix, kind))
    return errors


def validate_cases(document):
    """Return validation errors for the gate cases document."""
    if not isinstance(document, dict):
        return ["gate cases root must be an object"]
    errors = []
    if document.get("schema") != SCHEMA_CASES:
        errors.append("schema must be %s" % SCHEMA_CASES)
    cases = document.get("cases")
    if not isinstance(cases, list):
        return errors + ["cases must be a list"]
    counts = {category: 0 for category in CATEGORIES}
    seen_ids = set()
    for index, case in enumerate(cases):
        prefix = "cases[%d]" % index
        if not isinstance(case, dict):
            errors.append("%s must be an object" % prefix)
            continue
        case_id = case.get("id")
        if not isinstance(case_id, str) or case_id == "":
            errors.append("%s.id must be a non-empty string" % prefix)
        elif case_id in seen_ids:
            errors.append("%s.id is duplicated: %s" % (prefix, case_id))
        else:
            seen_ids.add(case_id)
        description = case.get("description")
        if not isinstance(description, str) or description.strip() == "":
            errors.append("%s.description must be a non-empty string" % prefix)
        category = case.get("category")
        if category not in CATEGORIES:
            errors.append("%s.category is invalid: %r" % (prefix, category))
        else:
            counts[category] += 1
        expected = case.get("expected_exit")
        if not _is_int(expected) or expected not in (0, 1):
            errors.append("%s.expected_exit must be 0 or 1" % prefix)
        elif category in EXPECTED_EXIT and expected != EXPECTED_EXIT[category]:
            errors.append(
                "%s.expected_exit must be %d for category %s"
                % (prefix, EXPECTED_EXIT[category], category)
            )
        operations = case.get("operations")
        if not isinstance(operations, list) or not operations:
            errors.append("%s.operations must be a non-empty list" % prefix)
        else:
            for op_index, operation in enumerate(operations):
                errors.extend(
                    validate_operation(operation, "%s.operations[%d]" % (prefix, op_index))
                )
    for category in CATEGORIES:
        if counts[category] < MIN_COUNTS[category]:
            errors.append(
                "category %s has %d cases (minimum %d)"
                % (category, counts[category], MIN_COUNTS[category])
            )
    return errors


def load_cases(path=None):
    """Load and validate the seeded gate cases."""
    target = Path(path) if path is not None else CASES_PATH
    try:
        raw = target.read_bytes().decode("utf-8")
    except OSError as exc:
        raise BenchError("cannot read cases file %s: %s" % (target, exc))
    except UnicodeDecodeError as exc:
        raise BenchError("cases file is not UTF-8: %s" % exc)
    try:
        document = json.loads(raw)
    except ValueError as exc:
        raise BenchError("invalid JSON in cases file: %s" % exc)
    errors = validate_cases(document)
    if errors:
        raise BenchError("invalid gate cases: " + "; ".join(errors))
    return document["cases"]


def parse_tasks(text):
    """Parse the eight tasks and answer key from bench/tasks.md."""
    if "## Tasks" not in text or "## Answer key" not in text:
        raise BenchError("tasks.md must contain ## Tasks and ## Answer key")
    task_part = text.split("## Tasks", 1)[1].split("## Answer key", 1)[0]
    blocks = TASK_BLOCK_SPLIT.split(task_part)[1:]
    tasks = []
    for block in blocks:
        lines = block.split("\n")
        heading = lines[0].strip()
        match = TASK_HEADING.match(heading)
        if match is None:
            raise BenchError("invalid task heading: %s" % heading)
        task_id = match.group(1)
        title = match.group(2).strip()
        prompt = None
        expected_change = None
        for line in lines[1:]:
            if line.startswith("Prompt: "):
                if prompt is not None:
                    raise BenchError("duplicate Prompt line for %s" % task_id)
                prompt = line[len("Prompt: "):].strip()
            elif line.startswith("Expected change: "):
                if expected_change is not None:
                    raise BenchError("duplicate Expected change line for %s" % task_id)
                expected_change = line[len("Expected change: "):].strip()
        if not title or not prompt or not expected_change:
            raise BenchError("incomplete task definition for %s" % task_id)
        tasks.append(
            {
                "id": task_id,
                "title": title,
                "prompt": prompt,
                "expected_change": expected_change,
            }
        )
    if [task["id"] for task in tasks] != TASK_IDS:
        raise BenchError("tasks must be T1..T8 in order")
    answer_part = text.split("## Answer key", 1)[1]
    rows = ANSWER_ROW.findall(answer_part)
    if [row[0] for row in rows] != TASK_IDS:
        raise BenchError("answer key must have rows T1..T8 in order")
    by_id = {task["id"]: task for task in tasks}
    counts = {}
    for task_id, category, answer, authority in rows:
        answer = answer.strip()
        authority = authority.strip()
        if not answer or not authority:
            raise BenchError("empty answer key field for %s" % task_id)
        if category not in EXPECTED_CATEGORY_COUNTS:
            raise BenchError("unknown category for %s: %s" % (task_id, category))
        counts[category] = counts.get(category, 0) + 1
        by_id[task_id]["category"] = category
        by_id[task_id]["answer_key"] = answer
        by_id[task_id]["authority"] = authority
    for category, expected in EXPECTED_CATEGORY_COUNTS.items():
        actual = counts.get(category, 0)
        if actual != expected:
            raise BenchError(
                "category %s must appear %d times (found %d)"
                % (category, expected, actual)
            )
    return tasks


def summarize_brief_task(task, payload):
    """Reduce one brief payload to deterministic per-task benchmark numbers."""
    if not isinstance(payload, dict) or payload.get("schema") != "ontopunk.brief/1":
        raise BenchError("brief payload schema mismatch for %s" % task["id"])
    markdown = payload.get("markdown")
    items = payload.get("items")
    omitted = payload.get("omitted")
    if not isinstance(markdown, str) or not isinstance(items, list) or not isinstance(omitted, list):
        raise BenchError("brief payload is malformed for %s" % task["id"])
    if payload.get("lint_errors") != 0:
        raise BenchError("brief reported lint errors for %s" % task["id"])
    memory_chars = 0
    truncated_items = 0
    included_ids = []
    for item in items:
        if not isinstance(item, dict):
            raise BenchError("brief item is malformed for %s" % task["id"])
        body = item.get("body")
        item_id = item.get("id")
        truncated = item.get("truncated")
        if not isinstance(body, str) or not isinstance(item_id, str) or not isinstance(truncated, bool):
            raise BenchError("brief item fields are malformed for %s" % task["id"])
        memory_chars += len(body)
        if truncated:
            truncated_items += 1
        included_ids.append(item_id)
    return {
        "id": task["id"],
        "category": task["category"],
        "title": task["title"],
        "task": task["prompt"],
        "rendered_chars": len(markdown),
        "memory_chars": memory_chars,
        "included_items": len(items),
        "omitted_items": len(omitted),
        "truncated_items": truncated_items,
        "included_ids": included_ids,
    }


def write_json(path, document):
    """Write deterministic UTF-8 LF JSON bytes, creating parent directories."""
    target = Path(path)
    data = (json.dumps(document, indent=2, ensure_ascii=True) + "\n").encode("utf-8")
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
    except OSError as exc:
        raise BenchError("cannot write %s: %s" % (target, exc))


def _force_rmtree(path):
    if not os.path.exists(str(path)):
        return

    def on_error(func, failed_path, _exc_info):
        try:
            os.chmod(failed_path, stat.S_IWRITE)
            func(failed_path)
        except OSError:
            pass

    shutil.rmtree(str(path), onerror=on_error)


def _check_fixture():
    if not BENCH_REPO.is_dir():
        raise BenchError("bench fixture not found: examples/bench-repo")
    if (BENCH_REPO / ".git").exists() or (BENCH_REPO / ".onto").exists():
        raise BenchError("bench fixture must not contain .git or .onto")


def _onto_env():
    env = os.environ.copy()
    existing = env.get("PYTHONPATH")
    env["PYTHONPATH"] = str(ROOT) + (os.pathsep + existing if existing else "")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.pop("PYTHONIOENCODING", None)
    return env


def _run_onto(cwd, args, env):
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "ontopunk"] + list(args),
            cwd=str(cwd),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=120,
        )
    except OSError as exc:
        raise BenchError("cannot run ontopunk CLI: %s" % exc)
    except subprocess.SubprocessError as exc:
        raise BenchError("ontopunk CLI failed: %s" % exc)
    return (
        proc.returncode,
        proc.stdout.decode("utf-8", "replace"),
        proc.stderr.decode("utf-8", "replace"),
    )


def _make_git_env(config_dir):
    config_path = Path(config_dir) / "empty.gitconfig"
    config_path.write_bytes(b"")
    env = os.environ.copy()
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = str(config_path)
    env["GIT_AUTHOR_NAME"] = GIT_AUTHOR_NAME
    env["GIT_AUTHOR_EMAIL"] = GIT_AUTHOR_EMAIL
    env["GIT_COMMITTER_NAME"] = GIT_AUTHOR_NAME
    env["GIT_COMMITTER_EMAIL"] = GIT_AUTHOR_EMAIL
    env["GIT_AUTHOR_DATE"] = GIT_DATE
    env["GIT_COMMITTER_DATE"] = GIT_DATE
    env["GIT_TERMINAL_PROMPT"] = "0"
    return env


def _run_git(args, cwd, env):
    try:
        proc = subprocess.run(
            ["git"] + list(args),
            cwd=str(cwd),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=120,
        )
    except OSError as exc:
        raise BenchError("cannot run git: %s" % exc)
    except subprocess.SubprocessError as exc:
        raise BenchError("git failed: %s" % exc)
    if proc.returncode != 0:
        detail = proc.stderr.decode("utf-8", "replace").strip()
        raise BenchError(
            "git %s failed: %s"
            % (" ".join(args), detail or "exit code %d" % proc.returncode)
        )
    return proc.stdout


def build_base_repo(parent, git_env):
    """Copy the fixture into a deterministic temporary git repository."""
    if shutil.which("git") is None:
        raise BenchError("git is required for the gate benchmark")
    base = Path(parent) / "base"
    shutil.copytree(str(BENCH_REPO), str(base))
    (base / ".gitignore").write_bytes(b".onto/\n")
    _run_git(["init", "-q", "-b", "main"], base, git_env)
    _run_git(["add", "-A"], base, git_env)
    _run_git(["commit", "-q", "-m", "bench fixture"], base, git_env)
    return base


def apply_operations(repo_root, operations, onto_env):
    """Apply one case's seeded operations to a temporary fixture copy."""
    root = Path(repo_root)
    for operation in operations:
        kind = operation["op"]
        if kind == "write":
            target = root.joinpath(*operation["path"].split("/"))
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(operation["content"].encode("utf-8"))
        elif kind == "delete":
            target = root.joinpath(*operation["path"].split("/"))
            if not target.is_file():
                raise BenchError("delete target missing: %s" % operation["path"])
            target.unlink()
        elif kind == "rename":
            source = root.joinpath(*operation["from"].split("/"))
            target = root.joinpath(*operation["to"].split("/"))
            if not source.is_file():
                raise BenchError("rename source missing: %s" % operation["from"])
            if target.exists():
                raise BenchError("rename destination exists: %s" % operation["to"])
            target.parent.mkdir(parents=True, exist_ok=True)
            os.rename(str(source), str(target))
        elif kind == "replace":
            target = root.joinpath(*operation["path"].split("/"))
            try:
                text = target.read_bytes().decode("utf-8")
            except OSError as exc:
                raise BenchError("replace target unreadable: %s" % operation["path"])
            except UnicodeDecodeError:
                raise BenchError("replace target is not UTF-8: %s" % operation["path"])
            old = operation["old"]
            new = operation["new"]
            count = text.count(old)
            if count != 1:
                raise BenchError(
                    "replace in %s matched %d times (expected 1)"
                    % (operation["path"], count)
                )
            target.write_bytes(text.replace(old, new, 1).encode("utf-8"))
        elif kind == "certify":
            code, out, err = _run_onto(
                root, ["certify", operation["page"]], onto_env
            )
            if code != 0:
                raise BenchError(
                    "onto certify %s failed (exit %d): %s"
                    % (operation["page"], code, (err or out).strip())
                )
        else:
            raise BenchError("unknown operation: %s" % kind)


def _normalize_findings(value):
    if not isinstance(value, list):
        return []
    result = []
    for item in value:
        if not isinstance(item, dict):
            continue
        page = item.get("page")
        rule = item.get("rule")
        reasons = item.get("reasons")
        result.append(
            {
                "page": page if isinstance(page, str) else "",
                "rule": rule if isinstance(rule, str) else "",
                "reasons": [
                    reason for reason in reasons if isinstance(reason, str)
                ]
                if isinstance(reasons, list)
                else [],
            }
        )
    return result


def evaluate_result(case, actual_exit, payload):
    """Compare one CLI result with the case expectation and return its record."""
    expected = case["expected_exit"]
    valid_payload = (
        isinstance(payload, dict)
        and payload.get("schema") == "ontopunk.check/1"
        and payload.get("snapshot") == "index"
        and payload.get("committed") is True
        and isinstance(payload.get("ok"), bool)
        and isinstance(payload.get("violations"), list)
        and isinstance(payload.get("warnings"), list)
        and isinstance(payload.get("lint"), list)
    )
    if not valid_payload:
        return {
            "id": case["id"],
            "category": case["category"],
            "description": case["description"],
            "expected_exit": expected,
            "actual_exit": actual_exit,
            "match": False,
            "ok": None,
            "violations": [],
            "warnings": [],
            "lint_errors": 0,
        }
    ok_value = payload["ok"]
    violations = _normalize_findings(payload["violations"])
    warnings = _normalize_findings(payload["warnings"])
    lint_errors = len(payload["lint"])
    exit_match = actual_exit == expected
    if expected == 0:
        match = exit_match and ok_value is True and not violations and lint_errors == 0
    elif expected == 1:
        match = (
            exit_match
            and ok_value is False
            and bool(violations)
            and lint_errors == 0
        )
    else:
        match = False
    return {
        "id": case["id"],
        "category": case["category"],
        "description": case["description"],
        "expected_exit": expected,
        "actual_exit": actual_exit,
        "match": bool(match),
        "ok": ok_value,
        "violations": violations,
        "warnings": warnings,
        "lint_errors": lint_errors,
    }


def build_gate_document(results):
    """Build the deterministic gate benchmark payload from case records."""
    category_counts = {category: 0 for category in CATEGORIES}
    for result in results:
        category = result.get("category")
        if category in category_counts:
            category_counts[category] += 1
    matched = sum(1 for result in results if result.get("match") is True)
    wrong_blocks = sum(
        1
        for result in results
        if result.get("expected_exit") == 0 and result.get("actual_exit") != 0
    )
    wrong_allows = sum(
        1
        for result in results
        if result.get("expected_exit") == 1 and result.get("actual_exit") == 0
    )
    return {
        "schema": SCHEMA_GATE,
        "fixture": "examples/bench-repo",
        "summary": {
            "total": len(results),
            "matched": matched,
            "wrong_blocks": wrong_blocks,
            "wrong_allows": wrong_allows,
            "category_counts": category_counts,
            "all_matched": bool(results) and matched == len(results),
        },
        "cases": results,
    }


def gate_exit_code(document):
    """Return 0 only when every seeded gate case matched."""
    summary = document.get("summary") if isinstance(document, dict) else None
    if isinstance(summary, dict) and summary.get("all_matched") is True:
        return 0
    return 1


def run_gate(out_path):
    """Run every seeded gate case, write the JSON payload and return exit code."""
    _check_fixture()
    cases = load_cases()
    temp_dir = Path(tempfile.mkdtemp(prefix="ontopunk-bench-gate-"))
    try:
        git_env = _make_git_env(temp_dir)
        onto_env = _onto_env()
        base = build_base_repo(temp_dir, git_env)
        results = []
        for case in cases:
            case_dir = temp_dir / ("case-" + case["id"])
            shutil.copytree(str(base), str(case_dir))
            apply_operations(case_dir, case["operations"], onto_env)
            _run_git(["add", "-A"], case_dir, git_env)
            code, out, _err = _run_onto(
                case_dir, ["check", "--staged", "--json"], onto_env
            )
            try:
                payload = json.loads(out)
            except ValueError:
                payload = None
            results.append(evaluate_result(case, code, payload))
        document = build_gate_document(results)
        write_json(out_path, document)
        summary = document["summary"]
        counts = summary["category_counts"]
        print(
            "bench_gate: %d/%d cases matched (anchor-touch=%d, benign=%d, recertify=%d)"
            % (
                summary["matched"],
                summary["total"],
                counts["anchor-touch"],
                counts["benign"],
                counts["recertify"],
            )
        )
        if not summary["all_matched"]:
            for result in results:
                if not result["match"]:
                    print(
                        "MISMATCH %s expected=%d actual=%d ok=%r violations=%d lint=%d"
                        % (
                            result["id"],
                            result["expected_exit"],
                            result["actual_exit"],
                            result["ok"],
                            len(result["violations"]),
                            result["lint_errors"],
                        )
                    )
        return gate_exit_code(document)
    finally:
        _force_rmtree(temp_dir)


def run_brief(out_path):
    """Run the brief benchmark for all eight tasks and write the JSON payload."""
    _check_fixture()
    try:
        text = TASKS_PATH.read_bytes().decode("utf-8")
    except OSError as exc:
        raise BenchError("cannot read bench/tasks.md: %s" % exc)
    tasks = parse_tasks(text)
    temp_dir = Path(tempfile.mkdtemp(prefix="ontopunk-bench-brief-"))
    try:
        repo = temp_dir / "bench-repo"
        shutil.copytree(str(BENCH_REPO), str(repo))
        onto_env = _onto_env()
        summaries = []
        for task in tasks:
            code, out, err = _run_onto(
                repo,
                [
                    "brief",
                    "--task=" + task["prompt"],
                    "--max-chars=%d" % BRIEF_MAX_CHARS,
                    "--no-usage",
                    "--json",
                ],
                onto_env,
            )
            if code != 0:
                raise BenchError(
                    "onto brief failed for %s (exit %d): %s"
                    % (task["id"], code, (err or out).strip())
                )
            try:
                payload = json.loads(out)
            except ValueError as exc:
                raise BenchError("invalid brief JSON for %s: %s" % (task["id"], exc))
            summary = summarize_brief_task(task, payload)
            if summary["rendered_chars"] > BRIEF_MAX_CHARS:
                raise BenchError(
                    "brief exceeded max_chars for %s: %d"
                    % (task["id"], summary["rendered_chars"])
                )
            summaries.append(summary)
        document = {
            "schema": SCHEMA_BRIEF,
            "fixture": "examples/bench-repo",
            "max_chars": BRIEF_MAX_CHARS,
            "tasks": summaries,
        }
        write_json(out_path, document)
        max_rendered = max(summary["rendered_chars"] for summary in summaries)
        print(
            "bench_brief: %d tasks, max rendered chars %d"
            % (len(summaries), max_rendered)
        )
        return 0
    finally:
        _force_rmtree(temp_dir)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Run the ontopunk gate benchmark or the brief benchmark."
    )
    parser.add_argument(
        "--brief",
        action="store_true",
        help="write the brief benchmark JSON instead of the gate benchmark JSON",
    )
    parser.add_argument(
        "--out",
        metavar="PATH",
        help="output JSON path (default: docs/bench/gate.json or docs/bench/brief.json)",
    )
    args = parser.parse_args(argv)
    try:
        if args.brief:
            target = Path(args.out) if args.out else DEFAULT_BRIEF_OUT
            return run_brief(target)
        target = Path(args.out) if args.out else DEFAULT_GATE_OUT
        return run_gate(target)
    except (BenchError, OSError) as exc:
        sys.stderr.write("bench_gate: error: %s\n" % exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
