"""Write helpers for gnosis objects and the tracked event log (read-compatible)."""

from __future__ import annotations

from pathlib import Path

from . import ed25519, gnosis, gnosis_verify, model, store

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
