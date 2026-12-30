"""User-scoped Ed25519 key files for gnosis; keys never live in repositories."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from . import ed25519, gnosis, model, repos

KEYS_DIR_NAME = "gnosis-keys"
KEY_FORMAT = 1
KEY_ROLES = ("recorder", "sealer", "vocab", "witness", "human")
KEY_KEYS = ("format", "alg", "role", "label", "seed", "public_key", "fingerprint")
HEX64 = gnosis.HEX64
HANDLE = gnosis.HANDLE


def _fail(message):
    raise model.OntoError(
        model.CATEGORY_CANNOT_JUDGE, message, model.EXIT_CANNOT_JUDGE
    )


def keys_dir(env=None):
    """Return the user key directory outside repositories."""
    return repos.config_dir(env) / KEYS_DIR_NAME


def _fingerprint_hex(fingerprint):
    if not isinstance(fingerprint, str) or HANDLE.match(fingerprint) is None:
        _fail("invalid key fingerprint")
    return fingerprint.split(":", 1)[1]


def key_path(fingerprint, env=None):
    """Return the key file path for a fingerprint."""
    return keys_dir(env) / (_fingerprint_hex(fingerprint) + ".json")


def build_record(seed, role, label=""):
    """Build and validate a key record from a 32-byte seed and role."""
    if role not in KEY_ROLES:
        _fail("invalid key role: %s" % role)
    if not isinstance(label, str) or len(label) > 80:
        _fail("invalid key label")
    if any(ord(char) < 32 or ord(char) == 127 for char in label):
        _fail("invalid key label")
    if not isinstance(seed, (bytes, bytearray)) or len(seed) != 32:
        _fail("seed must be 32 bytes")
    seed_bytes = bytes(seed)
    public = ed25519.public_key(seed_bytes)
    fingerprint = gnosis.key_fingerprint(public)
    return {
        "format": KEY_FORMAT,
        "alg": "ed25519",
        "role": role,
        "label": label,
        "seed": seed_bytes.hex(),
        "public_key": public.hex(),
        "fingerprint": fingerprint,
    }


def validate_record(record):
    """Validate a key record and return normalized fields with seed bytes."""
    if not isinstance(record, dict) or set(record.keys()) != set(KEY_KEYS):
        _fail("invalid key file: wrong fields")
    if record.get("format") != KEY_FORMAT or record.get("alg") != "ed25519":
        _fail("invalid key file: unsupported format")
    role = record.get("role")
    if role not in KEY_ROLES:
        _fail("invalid key file: unknown role")
    label = record.get("label", "")
    if not isinstance(label, str) or len(label) > 80:
        _fail("invalid key file: invalid label")
    if any(ord(char) < 32 or ord(char) == 127 for char in label):
        _fail("invalid key file: invalid label")
    seed_hex = record.get("seed")
    public_hex = record.get("public_key")
    fingerprint = record.get("fingerprint")
    if not isinstance(seed_hex, str) or HEX64.match(seed_hex) is None:
        _fail("invalid key file: invalid seed")
    if not isinstance(public_hex, str) or HEX64.match(public_hex) is None:
        _fail("invalid key file: invalid public key")
    if not isinstance(fingerprint, str) or HANDLE.match(fingerprint) is None:
        _fail("invalid key file: invalid fingerprint")
    seed = bytes.fromhex(seed_hex)
    public = ed25519.public_key(seed)
    if public.hex() != public_hex:
        _fail("invalid key file: public key does not match seed")
    if gnosis.key_fingerprint(public) != fingerprint:
        _fail("invalid key file: fingerprint does not match public key")
    return {
        "role": role,
        "label": label,
        "seed": seed,
        "public_key": public_hex,
        "fingerprint": fingerprint,
    }


def _read_file(path):
    try:
        raw = path.read_bytes()
    except OSError as exc:
        _fail("cannot read key file: %s" % (exc.strerror or "I/O error"))
    try:
        record = _parse_canonical(raw)
    except ValueError as exc:
        _fail("invalid key file: %s" % exc)
    normalized = validate_record(record)
    if path.stem != _fingerprint_hex(normalized["fingerprint"]):
        _fail("invalid key file: file name does not match fingerprint")
    return normalized


def _parse_canonical(raw):
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise ValueError("not valid JSON: %s" % exc)
    if gnosis.canonical_bytes(value) != raw:
        raise ValueError("not canonical JSON")
    return value


def _write_atomic(path, data):
    parent = path.parent
    try:
        parent.mkdir(parents=True, exist_ok=True)
        if os.name != "nt":
            os.chmod(str(parent), 0o700)
        fd, temp_name = tempfile.mkstemp(dir=str(parent), prefix=".key-", suffix=".tmp")
        try:
            os.write(fd, data)
            os.close(fd)
            fd = None
            if os.name != "nt":
                os.chmod(temp_name, 0o600)
            os.replace(temp_name, str(path))
        except OSError:
            if fd is not None:
                os.close(fd)
            try:
                os.unlink(temp_name)
            except OSError:
                pass
            raise
    except OSError as exc:
        _fail("cannot write key file: %s" % (exc.strerror or "I/O error"))


def create_key(role, label="", seed=None, env=None):
    """Create (or return the existing) user key for a role; returns public metadata."""
    if role not in KEY_ROLES:
        _fail("invalid key role: %s" % role)
    if seed is None:
        seed = os.urandom(32)
    record = build_record(seed, role, label)
    path = key_path(record["fingerprint"], env)
    if path.exists():
        existing = _read_file(path)
        if existing["role"] != role or existing["seed"] != bytes.fromhex(record["seed"]):
            _fail("key file already exists with different material")
        return {
            "role": existing["role"],
            "label": existing["label"],
            "fingerprint": existing["fingerprint"],
            "public_key": existing["public_key"],
            "created": False,
        }
    _write_atomic(path, gnosis.canonical_bytes(record))
    return {
        "role": record["role"],
        "label": record["label"],
        "fingerprint": record["fingerprint"],
        "public_key": record["public_key"],
        "created": True,
    }


def load_key(fingerprint, env=None):
    """Read a private key record (with seed bytes) by fingerprint."""
    path = key_path(fingerprint, env)
    if not path.is_file():
        _fail("key not found: %s" % fingerprint)
    return _read_file(path)


def load_seed(fingerprint, role=None, env=None):
    """Return the private seed bytes for a fingerprint, optionally checking its role."""
    record = load_key(fingerprint, env)
    if role is not None and record["role"] != role:
        _fail("key role mismatch: expected %s, found %s" % (role, record["role"]))
    return record["seed"]


def list_keys(env=None):
    """List user key metadata (no seed), sorted by fingerprint."""
    directory = keys_dir(env)
    if not directory.is_dir():
        return []
    result = []
    for path in sorted(directory.glob("*.json")):
        if not path.is_file():
            continue
        record = _read_file(path)
        result.append(
            {
                "role": record["role"],
                "label": record["label"],
                "fingerprint": record["fingerprint"],
                "public_key": record["public_key"],
            }
        )
    result.sort(key=lambda item: item["fingerprint"])
    return result


def policy_entry(fingerprint, env=None):
    """Return one policy key entry for a stored key."""
    record = load_key(fingerprint, env)
    return {
        "key": record["fingerprint"],
        "public_key": record["public_key"],
        "roles": [record["role"]],
    }
