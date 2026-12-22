#!/usr/bin/env python3
"""Brief benchmark for ontopunk; exit 0 when docs/bench/brief.json regenerates.

Runs the real CLI ``brief --task=... --no-usage --json`` for the eight tasks
in ``examples/bench-repo/bench/tasks.md`` and writes a deterministic
``docs/bench/brief.json`` (schema ``ontopunk.bench_brief/1``). ``--out PATH``
overrides the output path. Per task, ``rendered_chars`` is the Markdown length,
``memory_chars`` is the sum of included item body lengths, and
``truncated_items``/``omitted_items`` count budget effects.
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
DEFAULT_BRIEF_OUT = ROOT / "docs" / "bench" / "brief.json"

SCHEMA_BRIEF = "ontopunk.bench_brief/1"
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


class BenchError(Exception):
    """Raised when the benchmark cannot run or its input data is invalid."""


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
    parser = argparse.ArgumentParser(description="Run the ontopunk brief benchmark.")
    parser.add_argument(
        "--out",
        metavar="PATH",
        help="output JSON path (default: docs/bench/brief.json)",
    )
    args = parser.parse_args(argv)
    try:
        target = Path(args.out) if args.out else DEFAULT_BRIEF_OUT
        return run_brief(target)
    except (BenchError, OSError) as exc:
        sys.stderr.write("bench_brief: error: %s\n" % exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
