"""Write helpers for gnosis objects and the tracked event log (read-compatible)."""

from __future__ import annotations

import base64

from . import ed25519, format as document_format, gnosis, gnosis_verify, model, store

OBJECTS_REL = "memory/.gnosis/objects/sha256"
EVENTS_REL = "memory/.gnosis/events.jsonl"


def _require(condition, message):
    if not condition:
        raise gnosis.GnosisError(message)


def sign_envelope(payload, seed):
    """Return a signed envelope for a canonical payload (one Ed25519 signature)."""
    _require(isinstance(payload, dict), "payload must be an object")
    if not isinstance(seed, (bytes, bytearray)) or len(seed) != 32:
        raise gnosis.GnosisError("seed must be 32 bytes")
    seed_bytes = bytes(seed)
    domain = gnosis.payload_domain(payload)
    signature = ed25519.sign(seed_bytes, gnosis.signature_message(domain, payload))
    fingerprint = gnosis.key_fingerprint(ed25519.public_key(seed_bytes))
    return {
        "payload": payload,
        "signatures": [
            {"alg": "ed25519", "key": fingerprint, "sig": signature.hex()}
        ],
    }


def unsigned_envelope(payload):
    """Return the unsigned envelope used for proof objects."""
    _require(isinstance(payload, dict), "payload must be an object")
    return {"payload": payload, "signatures": []}


def _object_rel(digest):
    hexpart = digest.split(":", 1)[1]
    return "%s/%s/%s.json" % (OBJECTS_REL, hexpart[:2], hexpart)


def _signature_key(signature):
    return (
        signature.get("key", ""),
        signature.get("sig", ""),
        signature.get("alg", ""),
    )


def write_object(root, envelope):
    """Write a content-addressed object under memory/.gnosis; signatures are additive."""
    _require(
        isinstance(envelope, dict)
        and set(envelope.keys()) == {"payload", "signatures"},
        "object envelope keys",
    )
    payload = envelope["payload"]
    signatures = envelope["signatures"]
    _require(isinstance(payload, dict), "object payload")
    _require(isinstance(signatures, list), "object signatures")
    for signature in signatures:
        _require(
            isinstance(signature, dict)
            and set(signature.keys()) == {"alg", "key", "sig"},
            "signature keys",
        )
    domain = gnosis.payload_domain(payload)
    digest = gnosis.handle(domain, payload)
    root_path = store.require_project(root)
    rel = _object_rel(digest)
    path = root_path.joinpath(*rel.split("/"))
    canonical = gnosis.canonical_bytes(envelope)
    if path.is_file():
        try:
            existing = gnosis_verify.parse_canonical(path.read_bytes())
        except gnosis.GnosisError as exc:
            raise gnosis.GnosisError("%s: %s" % (rel, exc))
        _require(
            isinstance(existing, dict)
            and set(existing.keys()) == {"payload", "signatures"},
            "existing object envelope",
        )
        _require(
            gnosis.canonical_bytes(existing["payload"]) == gnosis.canonical_bytes(payload),
            "object digest collision",
        )
        merged = list(existing["signatures"])
        seen = {gnosis.canonical_bytes(signature) for signature in merged}
        for signature in signatures:
            key = gnosis.canonical_bytes(signature)
            if key not in seen:
                merged.append(signature)
                seen.add(key)
        merged.sort(key=_signature_key)
        merged_bytes = gnosis.canonical_bytes(
            {"payload": payload, "signatures": merged}
        )
        if merged_bytes == path.read_bytes():
            return {"object": digest, "created": False}
        store.write_atomic(path, merged_bytes, rel)
        return {"object": digest, "created": False}
    store.write_atomic(path, canonical, rel)
    return {"object": digest, "created": True}


def write_signed_object(root, payload, seed):
    """Sign a payload and write it as a content-addressed object."""
    return write_object(root, sign_envelope(payload, seed))


def write_unsigned_object(root, payload):
    """Write an unsigned proof object."""
    return write_object(root, unsigned_envelope(payload))


def _event_id(envelope):
    _require(
        isinstance(envelope, dict)
        and set(envelope.keys()) == {"payload", "signatures"},
        "event envelope keys",
    )
    payload = envelope["payload"]
    _require(isinstance(payload, dict), "event payload")
    domain = gnosis.payload_domain(payload)
    return gnosis.handle(domain, payload)


def _existing_event_ids(path):
    if not path.is_file():
        return set()
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise model.OntoError(
            model.CATEGORY_CANNOT_JUDGE,
            "cannot read %s: %s" % (EVENTS_REL, exc.strerror or "I/O error"),
            model.EXIT_CANNOT_JUDGE,
        )
    if data and not data.endswith(b"\n"):
        raise gnosis.GnosisError("%s: missing final LF" % EVENTS_REL)
    lines = data.split(b"\n")[:-1] if data else []
    ids = set()
    for number, line in enumerate(lines, 1):
        if not line:
            raise gnosis.GnosisError("%s:%d: empty line" % (EVENTS_REL, number))
        try:
            envelope = gnosis_verify.parse_canonical(line + b"\n")
        except gnosis.GnosisError as exc:
            raise gnosis.GnosisError("%s:%d: %s" % (EVENTS_REL, number, exc))
        ids.add(_event_id(envelope))
    return ids


def append_event(root, envelope):
    """Append a signed event to memory/.gnosis/events.jsonl; duplicate id is a no-op."""
    event_id = _event_id(envelope)
    payload = envelope["payload"]
    _require(payload.get("type") in gnosis.EVENT_TYPES, "unknown event type")
    root_path = store.require_project(root)
    path = root_path.joinpath(*EVENTS_REL.split("/"))
    existing = _existing_event_ids(path)
    if event_id in existing:
        return {"event": event_id, "created": False}
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("ab") as handle:
            handle.write(gnosis.canonical_bytes(envelope))
    except OSError as exc:
        raise model.OntoError(
            model.CATEGORY_CANNOT_JUDGE,
            "cannot write %s: %s" % (EVENTS_REL, exc.strerror or "I/O error"),
            model.EXIT_CANNOT_JUDGE,
        )
    return {"event": event_id, "created": True}


def append_signed_event(root, payload, seed):
    """Sign an event payload and append it to the tracked event log."""
    return append_event(root, sign_envelope(payload, seed))


def _statement_body(record):
    body = record["body"]
    if any(line.rstrip() == "## Links" for line in body.split("\n")):
        raise gnosis.GnosisError("statement body must not contain reserved ## Links")
    if record["links"]:
        lines = []
        for link in record["links"]:
            line = "- %s %s" % (link["relation"], link["target"])
            if "note" in link:
                line += " | " + link["note"]
            lines.append(line)
        return body + "\n## Links\n" + "\n".join(lines) + "\n"
    return body


def _evidence_blobs(manifest, files):
    _require(isinstance(manifest, dict), "manifest must be an object")
    _require(
        set(manifest.keys()) == {"format", "items", "annotations"},
        "manifest keys",
    )
    _require(isinstance(manifest.get("items"), list), "manifest items")
    _require(isinstance(files, dict), "evidence files must be a map")
    blobs = {}
    for item in manifest["items"]:
        _require(isinstance(item, dict), "manifest item")
        file_name = item.get("file")
        _require(isinstance(file_name, str) and file_name, "manifest item file")
        _require(not file_name.endswith(".md"), "no .md evidence files")
        if file_name not in files:
            raise gnosis.GnosisError("missing evidence file: %s" % file_name)
        raw = files[file_name]
        if not isinstance(raw, (bytes, bytearray)):
            raise gnosis.GnosisError("evidence file must be bytes: %s" % file_name)
        raw_bytes = bytes(raw)
        sha = item.get("sha256")
        blobs["sha256:%s" % sha] = {
            "media": item.get("media", ""),
            "bytes": len(raw_bytes),
            "data": base64.b64encode(raw_bytes).decode("ascii"),
        }
    return blobs


def _validated_record(statement, manifest_digest):
    _require(isinstance(statement, dict), "statement must be an object")
    _require(
        set(statement.keys()) == {"id", "kind", "title", "body", "links", "evidence"},
        "statement keys",
    )
    sid = statement["id"]
    _require(isinstance(sid, str) and gnosis.KP_ID.match(sid), "statement id")
    kind = statement["kind"]
    _require(kind in gnosis.KINDS and sid.split(":")[1] == kind, "statement kind")
    title = statement["title"]
    _require(
        isinstance(title, str)
        and bool(title)
        and "\n" not in title
        and "\r" not in title,
        "statement title",
    )
    body = statement["body"]
    _require(isinstance(body, str) and bool(body), "statement body")
    body = body.replace("\r\n", "\n").replace("\r", "\n")
    links = statement["links"]
    _require(isinstance(links, list), "statement links")
    normalized = []
    for link in links:
        _require(isinstance(link, dict), "link must be an object")
        _require(
            set(link.keys()) in ({"relation", "target"}, {"relation", "target", "note"}),
            "link keys",
        )
        _require(link["relation"] in gnosis.RELATIONS, "link relation")
        _require(
            isinstance(link["target"], str) and gnosis.KP_ID.match(link["target"]),
            "link target",
        )
        if "note" in link:
            _require(isinstance(link["note"], str), "link note")
        normalized.append((link["relation"], link["target"], link.get("note", "")))
    _require(normalized == sorted(normalized), "statement links must be sorted")
    evidence = manifest_digest if manifest_digest is not None else statement["evidence"]
    _require(
        evidence is None
        or (isinstance(evidence, str) and gnosis.HANDLE.match(evidence)),
        "statement evidence handle",
    )
    return {
        "id": sid,
        "kind": kind,
        "title": title,
        "body": body,
        "links": links,
        "evidence": evidence,
    }


def write_knowledge_page(root, statement, manifest=None, files=None, replace=False):
    """Write a knowledge page and optional evidence manifest; anchor pages untouched."""
    root_path = store.require_project(root)
    _require(isinstance(statement, dict), "statement must be an object")
    sid = statement.get("id")
    _require(isinstance(sid, str) and gnosis.KP_ID.match(sid), "statement id")
    parts = sid.split(":")
    domain, local = parts[2], parts[3]
    rel_page = "memory/%s/%s.md" % (domain, local)
    page_path = root_path.joinpath(*rel_page.split("/"))
    evidence_rel_dir = "memory/%s/%s.evidence" % (domain, local)
    evidence_dir = root_path.joinpath(*evidence_rel_dir.split("/"))
    if page_path.exists() and not replace:
        raise gnosis.GnosisError("page already exists: %s" % rel_page)
    manifest_digest = None
    blobs = {}
    if manifest is not None:
        blobs = _evidence_blobs(manifest, files or {})
        gnosis_verify._check_manifest(manifest, blobs)
        manifest_digest = gnosis.handle(gnosis.DOMAIN_MANIFEST, manifest)
        if evidence_dir.exists() and not replace:
            raise gnosis.GnosisError("evidence directory already exists")
    record = _validated_record(statement, manifest_digest)
    body_text = _statement_body(record)
    entries = [
        ("title", record["title"]),
        ("kind", record["kind"]),
        ("id", record["id"]),
        ("vocab", "1"),
    ]
    page_bytes = document_format.render_page(entries, body_text.encode("utf-8"))
    if manifest is not None:
        for item in manifest["items"]:
            file_name = item["file"]
            store.write_atomic(
                evidence_dir / file_name,
                bytes(files[file_name]),
                "%s/%s" % (evidence_rel_dir, file_name),
            )
        store.write_atomic(
            evidence_dir / "manifest.json",
            gnosis.canonical_bytes(manifest),
            "%s/manifest.json" % evidence_rel_dir,
        )
    store.write_atomic(page_path, page_bytes, rel_page)
    return {
        "page": rel_page,
        "statement": record,
        "manifest": manifest_digest,
        "evidence_files": sorted(files) if manifest is not None else [],
    }
