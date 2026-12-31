"""First-run gnosis wizard: local keys, signed core vocabulary and first statement."""

from __future__ import annotations

import re

from . import (
    gnosis,
    gnosis_keys,
    gnosis_service,
    gnosis_workspace,
    gnosis_write,
    model,
    store,
)

DEFAULT_DOMAIN = "core"
KEY_ROLES = ("human", "sealer", "vocab")
VOCAB_NAME = "ontopunk-core"
VOCAB_VERSION = 1
FIRST_LOCAL = "first-evidence"
EVIDENCE_NAME = "readme"
EVIDENCE_FILE = "readme.txt"
EVIDENCE_MEDIA = "text/plain"
DOMAIN_SEGMENT = re.compile(r"^[a-z][a-z0-9-]*$")


def domain_name(domain=None):
    """Return the validated gnosis domain name (default core)."""
    value = DEFAULT_DOMAIN if domain is None else domain
    if not isinstance(value, str) or DOMAIN_SEGMENT.match(value) is None:
        raise model.OntoError(
            model.CATEGORY_CANNOT_JUDGE,
            "invalid domain name: %s" % value,
            model.EXIT_CANNOT_JUDGE,
        )
    return value


def _violation(message):
    return model.OntoError(
        model.CATEGORY_VIOLATION, message, model.EXIT_VIOLATION
    )


def _relations():
    return {
        "about": {
            "from": ["claim", "argument", "issue", "decision", "structure-note"],
            "to": ["concept"],
            "acyclic": False,
            "symmetric": False,
        },
        "supports": {
            "from": ["claim", "argument"],
            "to": ["claim", "decision"],
            "acyclic": False,
            "symmetric": False,
        },
        "objects_to": {
            "from": ["argument"],
            "to": ["claim", "argument"],
            "acyclic": False,
            "symmetric": False,
        },
        "answers": {
            "from": ["claim", "decision"],
            "to": ["issue"],
            "acyclic": False,
            "symmetric": False,
        },
        "contradicts": {
            "from": ["claim", "decision", "argument"],
            "to": ["claim", "decision", "argument"],
            "acyclic": False,
            "symmetric": True,
        },
        "derived_from": {
            "from": ["*"],
            "to": ["*"],
            "acyclic": True,
            "symmetric": False,
        },
        "quotes": {
            "from": ["*"],
            "to": ["*"],
            "acyclic": True,
            "symmetric": False,
        },
        "broader": {
            "from": ["concept"],
            "to": ["concept"],
            "acyclic": True,
            "symmetric": False,
        },
        "part_of": {
            "from": ["*"],
            "to": ["structure-note"],
            "acyclic": True,
            "symmetric": False,
        },
        "supersedes": {
            "from": ["decision", "claim"],
            "to": ["decision", "claim"],
            "acyclic": True,
            "symmetric": False,
        },
    }


def _rules():
    return [
        {
            "id": "kp:rule:ontopunk-core:derived-from",
            "kind": "strict",
            "premises": ["premise"],
            "requires_link": "derived_from",
            "citation": False,
            "description": "Strict derivation from a derived_from premise.",
        },
        {
            "id": "kp:rule:ontopunk-core:citation",
            "kind": "strict",
            "premises": [],
            "requires_link": None,
            "citation": True,
            "description": "Citation of a sealed evidence annotation.",
        },
        {
            "id": "kp:rule:ontopunk-core:defeasible-from",
            "kind": "defeasible",
            "premises": ["premise"],
            "requires_link": "derived_from",
            "citation": False,
            "description": "Defeasible derivation that can be undercut.",
        },
    ]


def _axioms():
    return [
        {
            "id": "kp:axiom:ontopunk-core:non-explosive",
            "text": "Contradictory premises contest both sides and justify nothing arbitrary.",
            "subject": None,
            "subject_digest": None,
        }
    ]


def _vocab_payload():
    return {
        "type": "vocab",
        "format": 1,
        "spec": "gnosis",
        "name": VOCAB_NAME,
        "version": VOCAB_VERSION,
        "validation_version": 1,
        "kinds": list(gnosis.KINDS),
        "relations": _relations(),
        "rules": _rules(),
        "axioms": _axioms(),
        "migrations": [],
    }


def _ensure_key(role, env):
    for meta in gnosis_keys.list_keys(env):
        if meta["role"] == role:
            return {
                "role": role,
                "fingerprint": meta["fingerprint"],
                "created": False,
            }
    created = gnosis_keys.create_key(role, "ontopunk " + role, env=env)
    return {
        "role": role,
        "fingerprint": created["fingerprint"],
        "created": bool(created["created"]),
    }


def _read_source(root_path):
    readme = root_path / "README.md"
    if readme.is_file():
        rel = "README.md"
        path = readme
    else:
        rel = "memory/README.md"
        path = root_path / "memory" / "README.md"
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise model.OntoError(
            model.CATEGORY_CANNOT_JUDGE,
            "cannot read %s: %s" % (rel, exc.strerror or "I/O error"),
            model.EXIT_CANNOT_JUDGE,
        )
    return rel, data


def _statement_text(source_rel):
    if source_rel == "README.md":
        return (
            "The repository README is the first sealed artifact",
            "The repository README.md at the repository root is the first sealed "
            "artifact in this workspace; its bytes are stored as sealed evidence "
            "for this claim.",
        )
    return (
        "The memory README is the first sealed artifact",
        "The repository has no README.md, so memory/README.md is the first sealed "
        "artifact in this workspace; its bytes are stored as sealed evidence for "
        "this claim.",
    )


def _manifest_item(raw):
    return {
        "name": EVIDENCE_NAME,
        "file": EVIDENCE_FILE,
        "media": EVIDENCE_MEDIA,
        "bytes": len(raw),
        "sha256": gnosis.raw_sha256(raw),
    }


def _root_payload(item):
    return {
        "type": "root",
        "format": 1,
        "root": "artifact",
        "name": item["name"],
        "file": item["file"],
        "media": item["media"],
        "bytes": item["bytes"],
        "sha256": item["sha256"],
    }


def _proof_payload(sid, record, root_digest):
    return {
        "type": "proof",
        "format": 1,
        "subject": sid,
        "subject_digest": gnosis.handle(gnosis.DOMAIN_STATEMENT, record),
        "rule": "root",
        "root": root_digest,
        "root_kind": "artifact",
    }


def _first_ids(domain):
    sid = "kp:claim:%s:%s" % (domain, FIRST_LOCAL)
    page_rel = "memory/%s/%s.md" % (domain, FIRST_LOCAL)
    return sid, page_rel


def _write_first_statement(root_path, domain):
    sid, page_rel = _first_ids(domain)
    source_rel, raw = _read_source(root_path)
    item = _manifest_item(raw)
    manifest = {"format": 1, "items": [item], "annotations": []}
    title, body = _statement_text(source_rel)
    statement = {
        "id": sid,
        "kind": "claim",
        "title": title,
        "body": body,
        "links": [],
        "evidence": None,
    }
    evidence_dir = root_path / "memory" / domain / (FIRST_LOCAL + ".evidence")
    try:
        written = gnosis_write.write_knowledge_page(
            root_path,
            statement,
            manifest=manifest,
            files={EVIDENCE_FILE: raw},
            replace=evidence_dir.exists(),
        )
    except gnosis.GnosisError as exc:
        raise _violation(str(exc))
    return written["statement"], item, written["page"]


def _pick_item(manifest):
    items = manifest.get("items") or []
    if not items:
        raise _violation("first-evidence manifest has no items")
    for item in items:
        if item.get("name") == EVIDENCE_NAME:
            return item
    return items[0]


def _load_existing_statement(root_path, domain):
    sid, page_rel = _first_ids(domain)
    page_path = root_path.joinpath(*page_rel.split("/"))
    try:
        data = page_path.read_bytes()
    except OSError as exc:
        raise model.OntoError(
            model.CATEGORY_CANNOT_JUDGE,
            "cannot read %s: %s" % (page_rel, exc.strerror or "I/O error"),
            model.EXIT_CANNOT_JUDGE,
        )
    try:
        record = gnosis_workspace._load_page(root_path, page_rel, data)
    except gnosis.GnosisError as exc:
        raise _violation("%s: %s" % (page_rel, exc))
    if record is None:
        raise _violation("existing page is not a knowledge page: %s" % page_rel)
    if record["id"] != sid:
        raise _violation("existing page id mismatch: %s" % record["id"])
    evidence_dir = root_path / "memory" / domain / (FIRST_LOCAL + ".evidence")
    try:
        manifest, rel_manifest = gnosis_workspace._read_manifest(
            evidence_dir, "%s/%s" % (domain, FIRST_LOCAL)
        )
    except gnosis.GnosisError as exc:
        raise _violation(str(exc))
    record["evidence"] = gnosis.handle(gnosis.DOMAIN_MANIFEST, manifest)
    try:
        item = _pick_item(manifest)
    except model.OntoError as exc:
        raise _violation("%s: %s" % (rel_manifest, exc.message))
    return record, item, page_rel


def _ensure_proof(root_path, sid, record, item, sealer_seed):
    try:
        root_result = gnosis_write.write_signed_object(
            root_path, _root_payload(item), sealer_seed
        )
        proof_result = gnosis_write.write_unsigned_object(
            root_path, _proof_payload(sid, record, root_result["object"])
        )
    except gnosis.GnosisError as exc:
        raise _violation(str(exc))
    return root_result, proof_result


def init_gnosis(root, domain=None, env=None):
    """Create local keys, sign the core vocabulary and write the first statement."""
    domain_value = domain_name(domain)
    root_path = store.require_project(root)
    keys = [_ensure_key(role, env) for role in KEY_ROLES]
    by_role = {entry["role"]: entry for entry in keys}
    vocab_seed = gnosis_keys.load_seed(
        by_role["vocab"]["fingerprint"], role="vocab", env=env
    )
    try:
        vocab_result = gnosis_write.write_signed_object(
            root_path, _vocab_payload(), vocab_seed
        )
    except gnosis.GnosisError as exc:
        raise _violation(str(exc))
    vocab_digest = vocab_result["object"]
    sid, page_rel = _first_ids(domain_value)
    page_path = root_path.joinpath(*page_rel.split("/"))
    if page_path.is_file():
        record, item, _page = _load_existing_statement(root_path, domain_value)
        statement_created = False
    else:
        record, item, _page = _write_first_statement(root_path, domain_value)
        statement_created = True
    sealer_seed = gnosis_keys.load_seed(
        by_role["sealer"]["fingerprint"], role="sealer", env=env
    )
    _ensure_proof(root_path, sid, record, item, sealer_seed)
    policy = gnosis_service._local_policy(root_path, env)
    picked = [
        entry for entry in policy["vocab"] if entry["digest"] == vocab_digest
    ]
    if not picked:
        raise _violation("signed vocabulary package is not picked up by the local policy")
    state_result = gnosis_service.state(root_path, env=env)
    statement_state = state_result["states"].get(sid)
    if statement_state is None:
        raise _violation("first statement missing from computed state")
    if statement_created and statement_state != "justified":
        raise _violation(
            "first statement computed to %s instead of justified" % statement_state
        )
    return {
        "domain": domain_value,
        "keys": keys,
        "vocab": {
            "name": VOCAB_NAME,
            "version": VOCAB_VERSION,
            "digest": vocab_digest,
            "created": bool(vocab_result["created"]),
        },
        "statement": {
            "id": sid,
            "path": page_rel,
            "evidence": record["evidence"],
            "state": statement_state,
            "created": bool(statement_created),
        },
        "state": state_result,
    }
