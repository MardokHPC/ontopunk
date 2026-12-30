#!/usr/bin/env python3
"""Stub onto CLI for the Rust bridge tests: point ONTO_BIN at this file.

Modes come from ONTO_STUB_MODE (default review_ok); ONTO_STUB_LOG appends one
JSON line per invocation with the received argv.
"""

import json
import os
import sys
import time

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", newline="\n")
    except (AttributeError, ValueError):
        pass

REVIEW = {
    "schema": "ontopunk.review/1",
    "counts": {"pages": 0, "fresh": 0, "needs_review": 0, "stale": 0, "draft": 0},
    "domains": [],
    "by_state": {"fresh": [], "needs_review": [], "stale": [], "draft": []},
    "pending_candidates": {"notes": 0, "snippets": 0, "total": 0},
    "lint": [],
}

PAGE = {
    "schema": "ontopunk.page/1",
    "id": "billing/refunds",
    "domain": "billing",
    "slug": "refunds",
    "path": "memory/billing/refunds.md",
    "state": "fresh",
    "reasons": [],
    "header": {
        "title": "Refund posting rules",
        "owner": "billing-team",
        "status": "certified",
        "anchors": [],
        "sources": [],
        "certified_anchors": [],
        "certified_body": "abc",
        "certified_commit": None,
    },
    "sections": [],
    "anchors": [],
    "lint": [],
}

CHECK_FAILED = {
    "schema": "ontopunk.check/2",
    "ok": False,
    "lint": [
        {
            "path": "memory/billing/refunds.md",
            "line": 1,
            "message": "missing title key",
        }
    ],
    "info": [
        {"page": "billing/refunds", "rule": "stale", "reasons": ["anchor-missing src/gone.py"]}
    ],
}

INBOX = {
    "schema": "ontopunk.inbox/1",
    "counts": {"proposals": 0, "needs_review": 0, "new_pages": 0, "total": 0},
    "sections": {"proposals": [], "needs_review": [], "new_pages": []},
    "lint": [],
}

REVISE = {
    "schema": "ontopunk.revise/1",
    "action": "revised",
    "target": "billing/refunds",
    "page": "billing/refunds",
    "path": "memory/billing/refunds.md",
    "status": "certified",
    "state": "fresh",
    "candidate_id": None,
    "certified_commit": "abc1234",
}

INIT = {
    "schema": "ontopunk.init/1",
    "created": ["memory/", "memory/README.md", ".onto/"],
    "existing": [],
    "gitignore": "created",
    "domain": None,
}

LEARN = {
    "schema": "ontopunk.learn/1",
    "history": 200,
    "include": [],
    "exclude": [],
    "path": ".onto/learned/snippets.jsonl",
    "counts": {"total": 0, "doc": 0, "comment": 0, "commit": 0, "suppressed": 0},
    "snippets": [],
}

REPOS = {
    "schema": "ontopunk.repos/1",
    "counts": {"total": 0, "ready": 0, "missing": 0, "uninitialized": 0},
    "repos": [],
    "warning": None,
}

KNOWLEDGE_STATE = {
    "schema": "ontopunk.knowledge_state/1",
    "states": {"kp:claim:demo:cited": "justified"},
    "affected": [],
    "proofs": {"kp:claim:demo:cited": "proof:sha256:" + "00" * 32},
    "impact": {},
}

KNOWLEDGE_INBOX = {
    "schema": "ontopunk.knowledge_inbox/1",
    "counts": {"contested": 0, "refuted": 0, "affected": 0, "proposed": 0, "total": 0},
    "sections": {"contested": [], "refuted": [], "affected": [], "proposed": []},
}

KNOWLEDGE_GRAPH = {
    "schema": "ontopunk.knowledge_graph/1",
    "nodes": [
        {
            "id": "kp:claim:demo:cited",
            "kind": "claim",
            "title": "Cited claim",
            "domain": "demo",
            "local": "cited",
            "state": "justified",
            "affected": False,
            "proof": "proof:sha256:" + "00" * 32,
            "evidence": None,
        }
    ],
    "edges": [],
    "impact": {},
}

KNOWLEDGE_KEYS = {
    "schema": "ontopunk.knowledge_keys/1",
    "keys": [
        {
            "role": "human",
            "label": "demo human",
            "fingerprint": "sha256:" + "11" * 32,
            "public_key": "22" * 32,
        }
    ],
}

KNOWLEDGE_EVENT = {
    "schema": "ontopunk.knowledge_event/1",
    "type": "doubt",
    "event": "sha256:" + "00" * 32,
    "created": True,
    "target": "kp:claim:demo:cited",
}

ERROR1 = {
    "schema": "ontopunk.error/1",
    "category": "violation",
    "message": "validation failed: anchor-missing src/missing.py",
    "exit_code": 1,
}

ERROR2 = {
    "schema": "ontopunk.error/1",
    "category": "cannot-judge",
    "message": "unknown page: billing/missing",
    "exit_code": 2,
}


def emit(payload, code=0, stderr=""):
    sys.stdout.write(json.dumps(payload) + "\n")
    if stderr:
        sys.stderr.write(stderr)
    return code


def main():
    args = sys.argv[1:]
    log = os.environ.get("ONTO_STUB_LOG")
    if log:
        with open(log, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(args) + "\n")
    if args == ["--version"]:
        sys.stdout.write("onto 0.0.0-stub\n")
        return 0
    mode = os.environ.get("ONTO_STUB_MODE", "review_ok")
    if mode == "sleep":
        time.sleep(30)
        return 0
    if mode == "review_ok":
        return emit(REVIEW, 0, "onto: warning: stub warning\n")
    if mode == "inbox_ok":
        return emit(INBOX, 0)
    if mode == "page_ok":
        return emit(PAGE, 0)
    if mode == "revise_ok":
        if "--body-file" in args:
            data = sys.stdin.read()
            if not data.strip():
                sys.stderr.write("onto: body must not be empty\n")
                return 2
        payload = dict(REVISE)
        if len(args) > 1:
            payload["target"] = args[1]
        return emit(payload, 0)
    if mode == "init_ok":
        return emit(INIT, 0)
    if mode == "learn_ok":
        return emit(LEARN, 0)
    if mode == "repos_ok":
        return emit(REPOS, 0)
    if mode == "knowledge_state_ok":
        return emit(KNOWLEDGE_STATE, 0)
    if mode == "knowledge_inbox_ok":
        return emit(KNOWLEDGE_INBOX, 0)
    if mode == "knowledge_graph_ok":
        return emit(KNOWLEDGE_GRAPH, 0)
    if mode == "knowledge_keys_ok":
        return emit(KNOWLEDGE_KEYS, 0)
    if mode == "knowledge_doubt_ok" or mode == "knowledge_resolve_ok":
        return emit(KNOWLEDGE_EVENT, 0)
    if mode == "check_exit1":
        return emit(CHECK_FAILED, 1, "onto: check failed: 1 lint error(s)\n")
    if mode == "error_exit1":
        return emit(ERROR1, 1, "onto: validation failed: anchor-missing src/missing.py\n")
    if mode == "error_exit2":
        return emit(ERROR2, 2, "onto: unknown page: billing/missing\n")
    if mode == "exit2_no_stdout":
        sys.stderr.write("onto: usage error\n")
        return 2
    if mode == "nonjson":
        sys.stdout.write("this is not json\n")
        sys.stderr.write("stub noisy stderr\n")
        return 0
    if mode == "badschema":
        return emit({"schema": "ontopunk.other/1", "value": 1}, 0)
    if mode == "noschema":
        return emit({"value": 1}, 0)
    if mode == "empty":
        return 0
    sys.stderr.write("unknown stub mode: %s\n" % mode)
    return 3


if __name__ == "__main__":
    sys.exit(main())
