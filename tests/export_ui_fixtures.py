#!/usr/bin/env python3
"""Export committed UI fixtures from core service envelopes.

Reads ``examples/mini`` and ``examples/bench-repo`` through temporary copies
(stripping any local ``.onto``/``.git`` state), calls the ``ontopunk.core.service``
functions directly and writes deterministic UTF-8 LF JSON files to
``ui/src/fixtures/``. Usage: ``python tests/export_ui_fixtures.py``.
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ontopunk.core import jsonfmt, model, service  # noqa: E402

FIXTURES_DIR = ROOT / "ui" / "src" / "fixtures"
FIXTURE_NAMES = (
    "mini-review.json",
    "mini-inbox.json",
    "mini-page.json",
    "mini-candidates.json",
    "mini-graph.json",
    "mini-brief.json",
    "mini-search.json",
    "mini-check.json",
    "bench-review.json",
    "bench-inbox.json",
    "bench-page.json",
    "bench-candidates.json",
    "bench-graph.json",
    "bench-brief.json",
    "bench-search.json",
    "bench-check.json",
    "error-exit1.json",
    "error-exit2.json",
)
MINI_PAGE = "billing/refunds"
BENCH_PAGE = "deploy/runbook"
MINI_BRIEF_TASK = "refund retry delay"
BENCH_BRIEF_TASK = "refund posting idempotency"
SEARCH_QUERY = "refund"


def _strip_local_state(root):
    for name in (".onto", ".git"):
        path = Path(root) / name
        if path.is_dir():
            shutil.rmtree(str(path), ignore_errors=True)
        elif path.exists():
            try:
                path.unlink()
            except OSError:
                pass


def _copy_example(example_name, temp_root):
    source = ROOT / "examples" / example_name
    if not source.is_dir():
        raise RuntimeError("example not found: examples/%s" % example_name)
    target = Path(temp_root) / example_name
    shutil.copytree(str(source), str(target))
    _strip_local_state(target)
    return target


def _error_exit1(temp_root):
    root = _copy_example("mini", Path(temp_root) / "error-exit1")
    note = service.note(
        str(root),
        "needs missing anchor",
        domain="billing",
        anchors=("src/missing.py",),
    )
    try:
        service.certify_candidate(str(root), note["id"], owner="team")
    except model.OntoError as exc:
        return jsonfmt.error(exc.category, exc.message, exc.exit_code)
    raise RuntimeError("expected certify_candidate to raise OntoError")


def _error_exit2(temp_root):
    root = _copy_example("mini", Path(temp_root) / "error-exit2")
    try:
        service.page_detail(str(root), "billing/missing")
    except model.OntoError as exc:
        return jsonfmt.error(exc.category, exc.message, exc.exit_code)
    raise RuntimeError("expected page_detail to raise OntoError")


def build_fixtures():
    """Return the ordered mapping of fixture filename to service payload."""
    fixtures = {}
    with tempfile.TemporaryDirectory(prefix="ontopunk-ui-fixtures-") as temp_dir:
        mini = _copy_example("mini", temp_dir)
        fixtures["mini-review.json"] = service.review(str(mini))
        fixtures["mini-inbox.json"] = service.inbox(str(mini))
        fixtures["mini-page.json"] = service.page_detail(str(mini), MINI_PAGE)
        fixtures["mini-candidates.json"] = service.list_candidates(str(mini))
        fixtures["mini-graph.json"] = service.graph(str(mini))
        fixtures["mini-brief.json"] = service.brief(str(mini), task=MINI_BRIEF_TASK)
        fixtures["mini-search.json"] = service.search(str(mini), SEARCH_QUERY)
        fixtures["mini-check.json"] = service.check(str(mini))

        bench = _copy_example("bench-repo", temp_dir)
        fixtures["bench-review.json"] = service.review(str(bench))
        fixtures["bench-inbox.json"] = service.inbox(str(bench))
        fixtures["bench-page.json"] = service.page_detail(str(bench), BENCH_PAGE)
        fixtures["bench-candidates.json"] = service.list_candidates(str(bench))
        fixtures["bench-graph.json"] = service.graph(str(bench))
        fixtures["bench-brief.json"] = service.brief(
            str(bench), task=BENCH_BRIEF_TASK
        )
        fixtures["bench-search.json"] = service.search(str(bench), SEARCH_QUERY)
        fixtures["bench-check.json"] = service.check(str(bench))

        fixtures["error-exit1.json"] = _error_exit1(temp_dir)
        fixtures["error-exit2.json"] = _error_exit2(temp_dir)
    if tuple(fixtures.keys()) != FIXTURE_NAMES:
        raise RuntimeError("fixture names do not match the fixed list")
    return fixtures


def render_fixture(payload):
    """Serialize one envelope with the same JSON style as CLI --json."""
    return (json.dumps(payload, ensure_ascii=True, indent=2) + "\n").encode("utf-8")


def write_fixtures(target_dir):
    """Build and write all fixtures into target_dir; return the names written."""
    target = Path(target_dir)
    target.mkdir(parents=True, exist_ok=True)
    fixtures = build_fixtures()
    for name in FIXTURE_NAMES:
        (target / name).write_bytes(render_fixture(fixtures[name]))
    return list(FIXTURE_NAMES)


def main():
    names = write_fixtures(FIXTURES_DIR)
    for name in names:
        path = FIXTURES_DIR / name
        print("%s: %d bytes" % (name, path.stat().st_size))
    print("ui_fixtures: wrote %d files to ui/src/fixtures" % len(names))
    return 0


if __name__ == "__main__":
    sys.exit(main())
