"""Canon/1 canonical JSON, domain-separated digests and signature messages."""

from __future__ import annotations

import hashlib
import json
import re

DOMAIN_KEY = "kp:key"
DOMAIN_SIG = "kp:sig"
DOMAIN_STATEMENT = "kp:statement"
DOMAIN_MANIFEST = "kp:manifest"
DOMAIN_PROOF = "kp:proof"
DOMAIN_VOCAB = "kp:vocab"

ROOT_KINDS = ("artifact", "computation", "attestation", "axiom")
EVENT_TYPES = ("doubt", "resolution", "seal")
KINDS = (
    "concept",
    "claim",
    "argument",
    "issue",
    "decision",
    "structure-note",
)
RELATIONS = (
    "about",
    "supports",
    "objects_to",
    "answers",
    "contradicts",
    "derived_from",
    "quotes",
    "broader",
    "part_of",
    "supersedes",
)

HEX64 = re.compile(r"^[0-9a-f]{64}$")
HEX128 = re.compile(r"^[0-9a-f]{128}$")
HANDLE = re.compile(r"^sha256:[0-9a-f]{64}$")
COMMIT = re.compile(r"^[0-9a-f]{40}$")
KP_ID = re.compile(r"^kp:[a-z][a-z0-9-]*:[a-z][a-z0-9-]*:[a-z][a-z0-9-]*$")

MIN_INT = -(2 ** 53 - 1)
MAX_INT = 2 ** 53 - 1


class CanonError(ValueError):
    """Canon/1 malformed value, digest, signature, bundle or proof."""


def _validate_value(value):
    if value is None or isinstance(value, bool):
        return
    if isinstance(value, int):
        if not MIN_INT <= value <= MAX_INT:
            raise CanonError("canonical JSON integer out of range")
        return
    if isinstance(value, float):
        raise CanonError("canonical JSON forbids floats")
    if isinstance(value, str):
        return
    if isinstance(value, list):
        for item in value:
            _validate_value(item)
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise CanonError("canonical JSON object key must be a string")
            _validate_value(item)
        return
    raise CanonError("unsupported canonical JSON value")


def canonical_bytes(value):
    """Return Canon/1 canonical JSON: sorted keys, compact, ASCII, final LF."""
    _validate_value(value)
    text = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return (text + "\n").encode("ascii")


def hash_bytes(domain, data):
    """Lowercase hex SHA-256 over ASCII(domain) + NUL + raw bytes."""
    if not isinstance(domain, str) or not domain:
        raise CanonError("hash domain must be a non-empty string")
    if not isinstance(data, (bytes, bytearray)):
        raise CanonError("hash payload must be bytes")
    return hashlib.sha256(domain.encode("ascii") + b"\x00" + bytes(data)).hexdigest()


def digest_json(domain, value):
    """Hash a canonical JSON value with a domain prefix, returning lowercase hex."""
    return hash_bytes(domain, canonical_bytes(value))


def handle(domain, value):
    """Return the full Canon/1 digest handle ``sha256:<64 hex>``."""
    return "sha256:" + digest_json(domain, value)


def raw_sha256(data):
    """Plain SHA-256 of raw bytes (evidence blobs and manifest items)."""
    if not isinstance(data, (bytes, bytearray)):
        raise CanonError("raw hash payload must be bytes")
    return hashlib.sha256(bytes(data)).hexdigest()


def payload_domain(payload):
    """Return the Canon/1 domain for a bundle payload."""
    if not isinstance(payload, dict):
        raise CanonError("payload must be an object")
    kind = payload.get("type")
    if kind == "root":
        root = payload.get("root")
        if root not in ROOT_KINDS:
            raise CanonError("unknown root kind")
        return "kp:root:" + root
    if kind == "proof":
        return DOMAIN_PROOF
    if kind == "vocab":
        return DOMAIN_VOCAB
    if kind in EVENT_TYPES:
        return "kp:event:" + kind
    raise CanonError("unknown payload type")


def signature_message(domain, payload):
    """Message signed by Ed25519: kp:sig NUL domain NUL canonical(payload)."""
    if not isinstance(domain, str) or not domain:
        raise CanonError("signature domain must be a non-empty string")
    return (
        b"kp:sig\x00" + domain.encode("ascii") + b"\x00" + canonical_bytes(payload)
    )


def key_fingerprint(public_key):
    """Return ``sha256:<hex>`` fingerprint of a raw 32-byte Ed25519 public key."""
    if not isinstance(public_key, (bytes, bytearray)) or len(public_key) != 32:
        raise CanonError("Ed25519 public key must be 32 raw bytes")
    return "sha256:" + hash_bytes(DOMAIN_KEY, bytes(public_key))
