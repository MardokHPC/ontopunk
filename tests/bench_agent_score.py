#!/usr/bin/env python3
"""Validate docs/bench/agent_ab.json against schema and the M7 kill rule.

Schema ``ontopunk.agent_ab/1`` (extra keys are allowed)::

    {
      "schema": "ontopunk.agent_ab/1",
      "tasks": [
        {
          "id": "T1",
          "category": "memory-only",
          "answer_key": "One ledger entry per refund id; ...",
          "arm_a": {"answer": "...", "correct": true},
          "arm_b": {"answer": "...", "correct": false}
        },
        ... T2 through T8 ...
      ],
      "summary": {
        "tasks_total": 8,
        "arm_a_correct": 8,
        "arm_b_correct": 0,
        "arm_a_at_least_7": true,
        "arm_a_strictly_better": true,
        "kill_rule_pass": true
      }
    }

Each arm stores the single raw answer for that task and the scored verdict
``correct`` as a boolean (two fresh sessions per task, one per arm: arm A
begins with ``onto brief``, arm B gets no brief). The summary counts are
derived from those booleans, and ``arm_a_at_least_7``,
``arm_a_strictly_better`` and ``kill_rule_pass`` must match the old threshold
(arm A >= 7/8 and arm A strictly greater than arm B). Per the owner decision
(contract v4.12 §3.14) the threshold is reported, not enforced: exit 0 when
the schema and consistency are valid, 1 only for read/JSON/schema/consistency
errors. Usage: ``python tests/bench_agent_score.py [PATH]``.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PATH = ROOT / "docs" / "bench" / "agent_ab.json"
SCHEMA = "ontopunk.agent_ab/1"
TASK_IDS = ["T%d" % index for index in range(1, 9)]
EXPECTED_CATEGORY_COUNTS = {
    "memory-only": 2,
    "doc-contradiction": 2,
    "stale-page": 2,
    "draft-unverified": 1,
    "needs-review": 1,
}
WINDOWS_DRIVE = re.compile(r"(?<![A-Za-z0-9+.-])[A-Za-z]:[/\\]")
UNIX_HOME = re.compile(r"/(?:Users|home)/")
UNC_SHARE = re.compile(r"\\\\[A-Za-z0-9]")

SUMMARY_INT_KEYS = ("tasks_total", "arm_a_correct", "arm_b_correct")
SUMMARY_BOOL_KEYS = (
    "arm_a_at_least_7",
    "arm_a_strictly_better",
    "kill_rule_pass",
)


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _iter_strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            for text in _iter_strings(item):
                yield text
    elif isinstance(value, list):
        for item in value:
            for text in _iter_strings(item):
                yield text


def validate_document(document):
    """Return a list of schema, consistency and threshold errors."""
    if not isinstance(document, dict):
        return ["agent_ab.json root must be a JSON object"]
    errors = []
    if document.get("schema") != SCHEMA:
        errors.append("schema must be %s" % SCHEMA)
    tasks = document.get("tasks")
    if not isinstance(tasks, list):
        errors.append("tasks must be a list")
        tasks = []
    elif len(tasks) != len(TASK_IDS):
        errors.append("tasks must have 8 entries (found %d)" % len(tasks))
    categories = {}
    arm_a_correct = 0
    arm_b_correct = 0
    for index, task in enumerate(tasks):
        prefix = "tasks[%d]" % index
        if not isinstance(task, dict):
            errors.append("%s must be an object" % prefix)
            continue
        task_id = task.get("id")
        if not isinstance(task_id, str) or task_id == "":
            errors.append("%s.id must be a non-empty string" % prefix)
        elif index < len(TASK_IDS) and task_id != TASK_IDS[index]:
            errors.append("%s.id must be %s" % (prefix, TASK_IDS[index]))
        category = task.get("category")
        if not isinstance(category, str) or category not in EXPECTED_CATEGORY_COUNTS:
            errors.append("%s.category is invalid: %r" % (prefix, category))
        else:
            categories[category] = categories.get(category, 0) + 1
        answer_key = task.get("answer_key")
        if not isinstance(answer_key, str) or answer_key.strip() == "":
            errors.append("%s.answer_key must be a non-empty string" % prefix)
        for arm_name in ("arm_a", "arm_b"):
            arm = task.get(arm_name)
            arm_prefix = "%s.%s" % (prefix, arm_name)
            if not isinstance(arm, dict):
                errors.append("%s must be an object" % arm_prefix)
                continue
            answer = arm.get("answer")
            if not isinstance(answer, str) or answer.strip() == "":
                errors.append("%s.answer must be a non-empty string" % arm_prefix)
            correct = arm.get("correct")
            if not isinstance(correct, bool):
                errors.append("%s.correct must be a boolean" % arm_prefix)
            elif arm_name == "arm_a" and correct:
                arm_a_correct += 1
            elif arm_name == "arm_b" and correct:
                arm_b_correct += 1
    for category, expected in EXPECTED_CATEGORY_COUNTS.items():
        actual = categories.get(category, 0)
        if actual != expected:
            errors.append(
                "category %s must appear %d times (found %d)"
                % (category, expected, actual)
            )
    summary = document.get("summary")
    if not isinstance(summary, dict):
        errors.append("summary must be an object")
    else:
        for key in SUMMARY_INT_KEYS:
            if not _is_int(summary.get(key)):
                errors.append("summary.%s must be an integer" % key)
        for key in SUMMARY_BOOL_KEYS:
            if not isinstance(summary.get(key), bool):
                errors.append("summary.%s must be a boolean" % key)
        tasks_total = len(tasks)
        at_least_7 = arm_a_correct >= 7
        strictly_better = arm_a_correct > arm_b_correct
        kill_rule_pass = at_least_7 and strictly_better
        if _is_int(summary.get("tasks_total")) and summary["tasks_total"] != tasks_total:
            errors.append(
                "summary.tasks_total must be %d (found %d)"
                % (tasks_total, summary["tasks_total"])
            )
        if _is_int(summary.get("arm_a_correct")) and summary["arm_a_correct"] != arm_a_correct:
            errors.append(
                "summary.arm_a_correct must be %d (found %d)"
                % (arm_a_correct, summary["arm_a_correct"])
            )
        if _is_int(summary.get("arm_b_correct")) and summary["arm_b_correct"] != arm_b_correct:
            errors.append(
                "summary.arm_b_correct must be %d (found %d)"
                % (arm_b_correct, summary["arm_b_correct"])
            )
        expected_bools = (
            ("arm_a_at_least_7", at_least_7),
            ("arm_a_strictly_better", strictly_better),
            ("kill_rule_pass", kill_rule_pass),
        )
        for key, expected_value in expected_bools:
            value = summary.get(key)
            if isinstance(value, bool) and value != expected_value:
                errors.append(
                    "summary.%s must be %s" % (key, "true" if expected_value else "false")
                )
    for text in _iter_strings(document):
        if (
            WINDOWS_DRIVE.search(text)
            or UNIX_HOME.search(text)
            or UNC_SHARE.search(text)
        ):
            errors.append("machine path is not allowed in agent_ab.json")
            break
    return errors


def load_document(path):
    """Read and parse one agent_ab.json file; return (document, errors)."""
    target = Path(path)
    try:
        raw = target.read_bytes().decode("utf-8")
    except OSError as exc:
        return None, ["cannot read %s: %s" % (target, exc)]
    except UnicodeDecodeError as exc:
        return None, ["%s is not UTF-8: %s" % (target, exc)]
    try:
        document = json.loads(raw)
    except ValueError as exc:
        return None, ["invalid JSON in %s: %s" % (target, exc)]
    return document, []


def computed_counts(document):
    """Return arm A/B task-correct counts from the task booleans, or None."""
    if not isinstance(document, dict):
        return None
    tasks = document.get("tasks")
    if not isinstance(tasks, list):
        return None
    arm_a_correct = 0
    arm_b_correct = 0
    for task in tasks:
        if not isinstance(task, dict):
            continue
        for arm_name in ("arm_a", "arm_b"):
            arm = task.get(arm_name)
            if isinstance(arm, dict) and arm.get("correct") is True:
                if arm_name == "arm_a":
                    arm_a_correct += 1
                else:
                    arm_b_correct += 1
    return {
        "tasks_total": len(tasks),
        "arm_a_correct": arm_a_correct,
        "arm_b_correct": arm_b_correct,
    }


def score_path(path):
    """Validate one file and return (ok, errors, counts)."""
    document, errors = load_document(path)
    if document is not None:
        errors = errors + validate_document(document)
    return (not errors), errors, computed_counts(document)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Validate docs/bench/agent_ab.json schema and M7 kill rule."
    )
    parser.add_argument(
        "path",
        nargs="?",
        help="path to agent_ab.json (default: docs/bench/agent_ab.json)",
    )
    args = parser.parse_args(argv)
    target = Path(args.path) if args.path else DEFAULT_PATH
    ok, errors, counts = score_path(target)
    if ok:
        arm_a = counts["arm_a_correct"]
        arm_b = counts["arm_b_correct"]
        threshold_met = arm_a >= 7 and arm_a > arm_b
        print(
            "bench_agent_score: PASS schema and consistency valid; "
            "arm A %d/8, arm B %d/8; old threshold (arm A >= 7/8 and arm A > arm B) %s "
            "(kill_rule_pass=%s)"
            % (
                arm_a,
                arm_b,
                "met" if threshold_met else "not met",
                "true" if threshold_met else "false",
            )
        )
        return 0
    for error in errors:
        print("FAIL " + error)
    print("bench_agent_score: FAIL (%d problem(s))" % len(errors))
    return 1


if __name__ == "__main__":
    sys.exit(main())
