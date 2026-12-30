#!/usr/bin/env python3
"""gnosis Verifier v0 for the test vectors (stdlib only, Python 3.8+)."""
from __future__ import annotations

import base64
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VECTORS = ("a", "b", "c", "d", "e", "f")
MEDIA = {"image/png", "image/jpeg", "text/plain", "application/json"}
MOTIVATIONS = {"commenting", "highlighting", "questioning", "refuting", "corroborating"}
ALLOWED_ROLES = ("recorder", "sealer", "witness", "vocab", "human")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
HEX128 = re.compile(r"^[0-9a-f]{128}$")
HANDLE = re.compile(r"^sha256:[0-9a-f]{64}$")
COMMIT = re.compile(r"^[0-9a-f]{40}$")
KP_ID = re.compile(r"^kp:[a-z][a-z0-9-]*:[a-z][a-z0-9-]*:[a-z][a-z0-9-]*$")
KIND = re.compile(r"^[a-z][a-z0-9-]*$")
RULE_ID = re.compile(r"^kp:rule:[a-z][a-z0-9-]*:[a-z][a-z0-9-]*$")
FILE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
RELATIONS = {
    "about", "supports", "objects_to", "answers", "contradicts",
    "derived_from", "quotes", "broader", "part_of", "supersedes",
}
KINDS = {"concept", "claim", "argument", "issue", "decision", "structure-note"}


class Invalid(Exception):
    pass


# ---- Ed25519 verification (RFC 8032) ----
_P = 2 ** 255 - 19
_L = 2 ** 252 + 27742317777372353535851937790883648493
_D = (-121665 * pow(121666, _P - 2, _P)) % _P
_I = pow(2, (_P - 1) // 4, _P)


def _xrecover(y):
    xx = (y * y - 1) * pow(_D * y * y + 1, _P - 2, _P) % _P
    x = pow(xx, (_P + 3) // 8, _P)
    if (x * x - xx) % _P != 0:
        x = x * _I % _P
    if x % 2 != 0:
        x = _P - x
    return x


_BY = 4 * pow(5, _P - 2, _P) % _P
_BX = _xrecover(_BY)
_B = (_BX % _P, _BY % _P, 1, (_BX * _BY) % _P)
_IDENT = (0, 1, 1, 0)


def _add(P, Q):
    x1, y1, z1, t1 = P
    x2, y2, z2, t2 = Q
    a = (y1 - x1) * (y2 - x2) % _P
    b = (y1 + x1) * (y2 + x2) % _P
    c = 2 * t1 * t2 * _D % _P
    d = 2 * z1 * z2 % _P
    e, f, g, h = (b - a) % _P, (d - c) % _P, (d + c) % _P, (b + a) % _P
    return (e * f % _P, g * h % _P, f * g % _P, e * h % _P)


def _mul(s, P):
    Q = _IDENT
    while s > 0:
        if s & 1:
            Q = _add(Q, P)
        P = _add(P, P)
        s >>= 1
    return Q


def _compress(P):
    x, y, z, _ = P
    zi = pow(z, _P - 2, _P)
    x = x * zi % _P
    y = y * zi % _P
    return (y | ((x & 1) << 255)).to_bytes(32, "little")


def _decompress(s):
    if len(s) != 32:
        return None
    y = int.from_bytes(s, "little")
    sign = y >> 255
    y &= (1 << 255) - 1
    if y >= _P:
        return None
    x = _xrecover(y)
    if x == 0 and sign:
        return None
    if (x & 1) != sign:
        x = _P - x
    return (x, y, 1, (x * y) % _P)


def _equal(P, Q):
    x1, y1, z1, _ = P
    x2, y2, z2, _ = Q
    return (x1 * z2 - x2 * z1) % _P == 0 and (y1 * z2 - y2 * z1) % _P == 0


def ed25519_verify(pub, msg, sig):
    if len(pub) != 32 or len(sig) != 64:
        return False
    A = _decompress(pub)
    R = _decompress(sig[:32])
    if A is None or R is None:
        return False
    S = int.from_bytes(sig[32:], "little")
    if S >= _L:
        return False
    k = int.from_bytes(hashlib.sha512(sig[:32] + pub + msg).digest(), "little") % _L
    return _equal(_mul(S, _B), _add(R, _mul(k, A)))


# ---- canonical JSON and hashes ----
def validate_value(value):
    if value is None or isinstance(value, bool):
        return
    if isinstance(value, int):
        if not (-(2 ** 53 - 1) <= value <= 2 ** 53 - 1):
            raise Invalid("integer out of canonical range")
        return
    if isinstance(value, float):
        raise Invalid("floats are not canonical")
    if isinstance(value, str):
        return
    if isinstance(value, list):
        for item in value:
            validate_value(item)
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise Invalid("object key is not a string")
            validate_value(item)
        return
    raise Invalid("unsupported JSON value")


def cj(value):
    validate_value(value)
    return (
        json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n"
    ).encode("ascii")


def H(domain, data):
    return hashlib.sha256(domain.encode("ascii") + b"\x00" + data).hexdigest()


def J(domain, value):
    return H(domain, cj(value))


def handle(domain, value):
    return "sha256:" + J(domain, value)


def raw_sha(data):
    return hashlib.sha256(data).hexdigest()


def payload_domain(payload):
    kind = payload.get("type")
    if kind == "root":
        root = payload.get("root")
        if root not in ("artifact", "computation", "attestation", "axiom"):
            raise Invalid("unknown root kind")
        return "kp:root:" + root
    if kind == "proof":
        return "kp:proof"
    if kind == "vocab":
        return "kp:vocab"
    if kind in ("doubt", "resolution", "seal"):
        return "kp:event:" + kind
    raise Invalid("unknown payload type")


def sig_message(domain, payload):
    return b"kp:sig\x00" + domain.encode("ascii") + b"\x00" + cj(payload)


def require(condition, message):
    if not condition:
        raise Invalid(message)


# ---- policy and signatures ----
def load_policy(raw):
    require(isinstance(raw, dict), "policy must be an object")
    require(raw.get("format") == 1 and raw.get("spec") == "gnosis", "policy header")
    keys = {}
    for entry in raw.get("keys", []):
        key = entry.get("key")
        pubhex = entry.get("public_key")
        require(isinstance(key, str) and HANDLE.match(key), "bad policy key handle")
        require(isinstance(pubhex, str) and HEX64.match(pubhex), "bad policy public key")
        pub = bytes.fromhex(pubhex)
        require("sha256:" + H("kp:key", pub) == key, "policy fingerprint mismatch")
        roles = entry.get("roles", [])
        require(isinstance(roles, list) and len(roles) == 1, "policy key must have exactly one role")
        role = roles[0]
        require(isinstance(role, str) and role in ALLOWED_ROLES, "policy key role")
        keys[key] = {"public_key": pub, "roles": {role}}
    vocab = []
    for entry in raw.get("vocab", []):
        require(entry.get("digest") and HANDLE.match(entry["digest"]), "bad policy vocab")
        vocab.append(entry)
    return {"keys": keys, "vocab": vocab}


def verify_envelope(env, domain, policy, role=None):
    require(isinstance(env, dict), "envelope must be an object")
    require(set(env.keys()) == {"payload", "signatures"}, "envelope keys")
    payload, sigs = env["payload"], env["signatures"]
    require(isinstance(payload, dict), "payload must be an object")
    require(isinstance(sigs, list), "signatures must be a list")
    require(payload_domain(payload) == domain, "payload domain mismatch")
    authorized = False
    for sig in sigs:
        require(isinstance(sig, dict), "signature must be an object")
        require(set(sig.keys()) == {"alg", "key", "sig"}, "signature keys")
        require(sig["alg"] == "ed25519", "signature algorithm")
        require(isinstance(sig["sig"], str) and HEX128.match(sig["sig"]), "signature hex")
        key = sig["key"]
        require(key in policy["keys"], "signature key not in policy")
        pub = policy["keys"][key]["public_key"]
        require(
            ed25519_verify(pub, sig_message(domain, payload), bytes.fromhex(sig["sig"])),
            "bad Ed25519 signature",
        )
        if role is None or role in policy["keys"][key]["roles"]:
            authorized = True
    if role is not None:
        require(authorized, "no signature by authorized role " + role)
    return payload


# ---- bundle validation ----
def check_item_and_manifest(manifest, blobs):
    require(isinstance(manifest, dict), "manifest must be an object")
    require(set(manifest.keys()) == {"format", "items", "annotations"}, "manifest keys")
    require(manifest["format"] == 1, "manifest format")
    items, annotations = manifest["items"], manifest["annotations"]
    require(isinstance(items, list) and isinstance(annotations, list), "manifest lists")
    require(len(items) <= 20, "too many evidence items")
    total = 0
    names = {}
    item_data = {}
    for item in items:
        require(isinstance(item, dict), "manifest item")
        require(set(item.keys()) == {"name", "file", "media", "bytes", "sha256"}, "item keys")
        name, file, media = item["name"], item["file"], item["media"]
        require(isinstance(name, str) and name, "item name")
        require(name not in names, "duplicate item name")
        require(isinstance(file, str) and FILE.match(file) and ".." not in file, "unsafe file")
        require(media in MEDIA, "unsupported media")
        require(isinstance(item["bytes"], int) and 0 <= item["bytes"] <= 1024 * 1024, "item bytes")
        require(isinstance(item["sha256"], str) and HEX64.match(item["sha256"]), "item sha256")
        blob_key = "sha256:" + item["sha256"]
        require(blob_key in blobs, "manifest blob missing")
        blob = blobs[blob_key]
        data = base64.b64decode(blob["data"], validate=True)
        require(blob["media"] == media, "blob media mismatch")
        require(blob["bytes"] == item["bytes"] == len(data), "blob size mismatch")
        require(raw_sha(data) == item["sha256"], "blob sha256 mismatch")
        names[name] = item
        item_data[name] = data
        total += item["bytes"]
    require(total <= 8 * 1024 * 1024, "page evidence exceeds 8 MiB")
    ann_ids = set()
    for ann in annotations:
        require(isinstance(ann, dict), "annotation")
        require(set(ann.keys()) >= {"id", "evidence", "motivation", "selector", "text"}, "annotation keys")
        require(isinstance(ann["id"], str) and ann["id"] and ann["id"] not in ann_ids, "annotation id")
        ann_ids.add(ann["id"])
        require(ann["motivation"] in MOTIVATIONS, "annotation motivation")
        require(ann["evidence"] in names, "annotation evidence")
        require(isinstance(ann["text"], str), "annotation text")
        sel = ann["selector"]
        require(isinstance(sel, dict), "selector")
        item = names[ann["evidence"]]
        if sel.get("type") == "FragmentSelector":
            require(set(sel.keys()) == {"type", "value"}, "fragment selector keys")
            m = re.match(r"^xywh=percent:(\d+),(\d+),(\d+),(\d+)$", sel.get("value", ""))
            require(m is not None, "fragment selector value")
            x, y, w, h = (int(g) for g in m.groups())
            require(x >= 0 and y >= 0 and w > 0 and h > 0 and x + w <= 100 and y + h <= 100, "fragment bounds")
        elif sel.get("type") == "TextQuoteSelector":
            require(item["media"] in ("text/plain", "application/json"), "text selector on non-text")
            require(set(sel.keys()) <= {"type", "exact", "prefix", "suffix"} and "exact" in sel, "text selector keys")
            exact = sel["exact"]
            require(isinstance(exact, str) and 1 <= len(exact) <= 4096, "text selector exact")
            for key in ("prefix", "suffix"):
                if key in sel:
                    require(isinstance(sel[key], str) and 1 <= len(sel[key]) <= 512, "text selector " + key)
            try:
                text_value = item_data[ann["evidence"]].decode("utf-8")
            except UnicodeDecodeError:
                raise Invalid("text selector evidence is not UTF-8")
            found = False
            start = text_value.find(exact)
            while start != -1:
                prefix_ok = "prefix" not in sel or text_value[:start].endswith(sel["prefix"])
                suffix_ok = "suffix" not in sel or text_value[start + len(exact):].startswith(sel["suffix"])
                if prefix_ok and suffix_ok:
                    found = True
                    break
                start = text_value.find(exact, start + 1)
            require(found, "text selector does not match evidence")
        else:
            raise Invalid("unknown selector type")


def validate_root_payload(p):
    require(p.get("format") == 1, "root format")
    kind = p.get("root")
    if kind == "artifact":
        require(set(p.keys()) == {"type", "format", "root", "name", "file", "media", "bytes", "sha256"}, "artifact root keys")
        require(isinstance(p["file"], str) and FILE.match(p["file"]) and ".." not in p["file"], "root file")
        require(p["media"] in MEDIA, "root media")
        require(isinstance(p["bytes"], int) and 0 <= p["bytes"] <= 1024 * 1024, "root bytes")
        require(isinstance(p["sha256"], str) and HEX64.match(p["sha256"]), "root sha256")
    elif kind == "computation":
        require(set(p.keys()) == {"type", "format", "root", "command", "commit", "environment", "output"}, "computation root keys")
        cmd = p["command"]
        require(isinstance(cmd, list) and cmd and all(isinstance(x, str) and "\x00" not in x for x in cmd), "computation command")
        require(isinstance(cmd[0], str) and cmd[0].strip(), "computation argv[0]")
        require(isinstance(p["commit"], str) and COMMIT.match(p["commit"]), "computation commit")
        require(isinstance(p["environment"], dict) and p["environment"], "computation environment")
        out = p["output"]
        require(isinstance(out, dict), "computation output")
        require(set(out.keys()) == {"name", "file", "media", "bytes", "sha256"}, "computation output keys")
        require(isinstance(out["name"], str) and out["name"], "output name")
        require(isinstance(out["file"], str) and FILE.match(out["file"]) and ".." not in out["file"], "output file")
        require(out["media"] in MEDIA, "output media")
        require(isinstance(out["bytes"], int) and 0 <= out["bytes"] <= 1024 * 1024, "output bytes")
        require(isinstance(out["sha256"], str) and HEX64.match(out["sha256"]), "output sha256")
    elif kind == "attestation":
        require(set(p.keys()) == {"type", "format", "root", "subject", "subject_digest", "observation", "observed_at"}, "attestation root keys")
        require(isinstance(p["subject"], str) and KP_ID.match(p["subject"]), "attestation subject")
        require(isinstance(p["subject_digest"], str) and HANDLE.match(p["subject_digest"]), "attestation digest")
        require(isinstance(p["observation"], str) and p["observation"], "attestation observation")
        require(isinstance(p["observed_at"], str) and p["observed_at"], "attestation observed_at")
    elif kind == "axiom":
        require(set(p.keys()) == {"type", "format", "root", "package", "axiom", "subject", "subject_digest"}, "axiom root keys")
        require(isinstance(p["package"], str) and HANDLE.match(p["package"]), "axiom package")
        require(isinstance(p["axiom"], str) and p["axiom"].startswith("kp:axiom:"), "axiom id")
        require(isinstance(p["subject"], str) and KP_ID.match(p["subject"]), "axiom subject")
        require(isinstance(p["subject_digest"], str) and HANDLE.match(p["subject_digest"]), "axiom subject digest")
    else:
        raise Invalid("unknown root kind")


def descriptor_matches_item(descriptor, item):
    return all(
        descriptor.get(k) == item.get(k) for k in ("name", "file", "media", "bytes", "sha256")
    )


def vocab_rules(payload):
    rules = payload.get("rules", [])
    require(isinstance(rules, list), "vocab rules")
    result = {}
    for rule in rules:
        require(isinstance(rule, dict), "vocab rule")
        require(
            set(rule.keys())
            == {"id", "kind", "premises", "requires_link", "citation", "description"},
            "vocab rule keys",
        )
        rule_id = rule["id"]
        require(isinstance(rule_id, str) and RULE_ID.match(rule_id), "vocab rule id")
        require(rule_id not in result, "duplicate vocab rule id")
        require(rule["kind"] in ("strict", "defeasible"), "vocab rule kind")
        premises = rule["premises"]
        require(
            isinstance(premises, list)
            and len(premises) == len(set(premises))
            and all(isinstance(role, str) and KIND.match(role) for role in premises),
            "vocab rule premises",
        )
        require(rule["requires_link"] is None or rule["requires_link"] in RELATIONS, "vocab rule requires_link")
        require(isinstance(rule["citation"], bool), "vocab rule citation")
        require(isinstance(rule["description"], str) and rule["description"], "vocab rule description")
        if rule["citation"]:
            require(not premises, "citation rule premises must be empty")
        result[rule_id] = rule
    return result


def verify_bundle(bundle, policy):
    require(isinstance(bundle, dict), "bundle must be an object")
    require(set(bundle.keys()) == {"format", "spec", "vocab", "statements", "manifests", "objects", "events", "blobs"}, "bundle keys")
    require(bundle["format"] == 1 and bundle["spec"] == "gnosis", "bundle header")

    # Blobs
    blobs = {}
    for key, blob in bundle["blobs"].items():
        require(isinstance(key, str) and HANDLE.match(key), "blob handle")
        require(isinstance(blob, dict), "blob must be an object")
        require(set(blob.keys()) == {"media", "bytes", "data"}, "blob keys")
        require(blob["media"] in MEDIA, "blob media")
        require(isinstance(blob["data"], str), "blob data")
        data = base64.b64decode(blob["data"], validate=True)
        require(isinstance(blob["bytes"], int) and blob["bytes"] == len(data), "blob bytes")
        require("sha256:" + raw_sha(data) == key, "blob digest")
        blobs[key] = blob

    # Manifests
    manifests = {}
    for key, manifest in bundle["manifests"].items():
        require(isinstance(key, str) and HANDLE.match(key), "manifest handle")
        require(handle("kp:manifest", manifest) == key, "manifest digest")
        check_item_and_manifest(manifest, blobs)
        manifests[key] = manifest

    # Objects map: recompute every digest and verify envelopes by type.
    raw_objects = bundle["objects"]
    require(isinstance(raw_objects, dict), "objects must be a map")
    objects = {}
    for key, env in raw_objects.items():
        require(isinstance(key, str) and HANDLE.match(key), "object handle")
        require(isinstance(env, dict) and set(env.keys()) == {"payload", "signatures"}, "object envelope")
        require(isinstance(env["payload"], dict), "object payload")
        domain = payload_domain(env["payload"])
        require(handle(domain, env["payload"]) == key, "object digest mismatch")
        objects[key] = (env, domain)

    # Vocabulary package verification.
    vocab_ref = bundle["vocab"]
    require(isinstance(vocab_ref, dict), "vocab ref")
    require(set(vocab_ref.keys()) == {"name", "version", "digest"}, "vocab ref keys")
    require(isinstance(vocab_ref["digest"], str) and HANDLE.match(vocab_ref["digest"]), "vocab ref digest")
    require(vocab_ref["digest"] in objects, "vocab package missing")
    vocab_env, vocab_domain = objects[vocab_ref["digest"]]
    require(vocab_domain == "kp:vocab", "vocab object type")
    vocab_payload = verify_envelope(vocab_env, "kp:vocab", policy, role="vocab")
    require(vocab_payload.get("format") == 1 and vocab_payload.get("spec") == "gnosis", "vocab header")
    require(vocab_payload.get("name") == vocab_ref["name"], "vocab name")
    require(vocab_payload.get("version") == vocab_ref["version"], "vocab version")
    require(isinstance(vocab_payload.get("validation_version"), int), "vocab validation_version")
    require(isinstance(vocab_payload.get("kinds"), list) and KINDS.issubset(set(vocab_payload["kinds"])), "vocab kinds")
    rels = vocab_payload.get("relations")
    require(isinstance(rels, dict) and RELATIONS.issubset(set(rels.keys())), "vocab relations")
    require(isinstance(vocab_payload.get("axioms"), list) and isinstance(vocab_payload.get("migrations"), list), "vocab lists")
    require(any(
        e.get("digest") == vocab_ref["digest"] and e.get("name") == vocab_ref["name"] and e.get("version") == vocab_ref["version"]
        for e in policy["vocab"]
    ), "vocab not trusted by policy")
    rules_map = vocab_rules(vocab_payload)

    # Roots and proofs objects.
    roots = {}
    proofs = {}
    for key, (env, domain) in objects.items():
        payload = env["payload"]
        if payload["type"] == "vocab":
            verify_envelope(env, domain, policy, role="vocab")
            continue
        if payload["type"] == "root":
            validate_root_payload(payload)
            role = {"artifact": "sealer", "computation": "recorder", "attestation": "witness", "axiom": "vocab"}[payload["root"]]
            verify_envelope(env, domain, policy, role=role)
            require(env["signatures"], "unsigned root")
            roots[key] = payload
            continue
        if payload["type"] == "proof":
            require(env["signatures"] == [], "proof payload must not carry signatures")
            require(payload.get("format") == 1, "proof format")
            proofs[key] = payload
            continue
        raise Invalid("unexpected object payload type")

    # Statements.
    raw_statements = bundle["statements"]
    require(isinstance(raw_statements, dict), "statements must be a map")
    statements = {}
    for sid, stmt in raw_statements.items():
        require(isinstance(sid, str) and KP_ID.match(sid), "statement id")
        require(isinstance(stmt, dict), "statement must be an object")
        require(set(stmt.keys()) == {"id", "kind", "title", "body", "links", "evidence"}, "statement keys")
        require(stmt["id"] == sid, "statement map key")
        require(stmt["kind"] in KINDS and stmt["kind"] in vocab_payload["kinds"], "statement kind")
        require(sid.split(":")[1] == stmt["kind"], "statement id kind")
        require(isinstance(stmt["title"], str) and stmt["title"], "statement title")
        require(isinstance(stmt["body"], str) and stmt["body"], "statement body")
        require(isinstance(stmt["links"], list), "statement links")
        norm = []
        for link in stmt["links"]:
            require(isinstance(link, dict), "link must be an object")
            require(set(link.keys()) in ({"relation", "target"}, {"relation", "target", "note"}), "link keys")
            require(link["relation"] in RELATIONS, "link relation")
            require(isinstance(link["target"], str) and KP_ID.match(link["target"]), "link target")
            if "note" in link:
                require(isinstance(link["note"], str), "link note")
            norm.append((link["relation"], link["target"], link.get("note", "")))
        require(norm == sorted(norm), "statement links must be sorted")
        if stmt["evidence"] is not None:
            require(isinstance(stmt["evidence"], str) and HANDLE.match(stmt["evidence"]), "statement evidence handle")
            require(stmt["evidence"] in manifests, "statement manifest missing")
        statements[sid] = stmt

    # Statement link domains/codomains (targets must exist in the self-contained bundle).
    for sid, stmt in statements.items():
        for link in stmt["links"]:
            target = statements.get(link["target"])
            require(target is not None, "link target missing from bundle")
            spec = vocab_payload["relations"][link["relation"]]
            require(spec["from"] == ["*"] or stmt["kind"] in spec["from"], "relation source kind")
            require(spec["to"] == ["*"] or target["kind"] in spec["to"], "relation target kind")
            require(not (link["relation"] == "supersedes" and sid == link["target"]), "self supersedes")
            require(not (link["relation"] in ("broader", "part_of", "derived_from", "quotes") and sid == link["target"]), "self link")

    statement_digests = {sid: handle("kp:statement", stmt) for sid, stmt in statements.items()}

    # Proof validation (recursive, cycle-safe, memoized).
    nodes_cache = {}

    def check_proof(pid, stack):
        if pid in nodes_cache:
            return nodes_cache[pid]
        require(pid in proofs, "proof missing")
        require(pid not in stack, "proof cycle")
        next_stack = stack | {pid}
        pr = proofs[pid]
        require(isinstance(pr.get("subject"), str) and pr["subject"] in statements, "proof subject")
        sid = pr["subject"]
        require(pr.get("subject_digest") == statement_digests[sid], "proof subject digest")
        rule = pr.get("rule")
        if rule == "root":
            require(set(pr.keys()) == {"type", "format", "subject", "subject_digest", "rule", "root", "root_kind"}, "root proof keys")
            require(pr["root_kind"] in ("artifact", "computation", "attestation", "axiom"), "proof root kind")
            require(pr["root"] in roots, "proof root object missing")
            root = roots[pr["root"]]
            require(root["root"] == pr["root_kind"], "proof root kind mismatch")
            kind = root["root"]
            if kind in ("artifact", "computation"):
                descriptor = root if kind == "artifact" else root["output"]
                require(statements[sid]["evidence"] is not None, "root proof subject has no manifest")
                manifest = manifests[statements[sid]["evidence"]]
                matches = [item for item in manifest["items"] if item["name"] == descriptor["name"]]
                require(len(matches) == 1 and descriptor_matches_item(descriptor, matches[0]), "root evidence binding")
            elif kind == "attestation":
                require(root["subject"] == sid and root["subject_digest"] == statement_digests[sid], "attestation binding")
            else:
                pkg_id = root["package"]
                require(pkg_id in objects, "axiom package missing")
                pkg_env, pkg_domain = objects[pkg_id]
                require(pkg_domain == "kp:vocab", "axiom package type")
                pkg = verify_envelope(pkg_env, "kp:vocab", policy, role="vocab")
                require(any(
                    a.get("id") == root["axiom"] and a.get("subject") == sid and a.get("subject_digest") == statement_digests[sid]
                    for a in pkg.get("axioms", [])
                ), "axiom binding")
                require(root["subject"] == sid and root["subject_digest"] == statement_digests[sid], "axiom subject binding")
            nodes_cache[pid] = frozenset([sid])
            return nodes_cache[pid]
        if rule == "rule":
            base_keys = {"type", "format", "subject", "subject_digest", "rule", "rule_id", "premises"}
            require(set(pr.keys()) >= base_keys, "rule proof keys")
            rule_id = pr.get("rule_id")
            require(isinstance(rule_id, str) and rule_id in rules_map, "proof rule not declared")
            definition = rules_map[rule_id]
            premises = pr.get("premises")
            require(isinstance(premises, list), "rule proof premises")
            nodes = {sid}
            if definition["citation"]:
                require(set(pr.keys()) == base_keys | {"citation"} and premises == [], "citation proof keys")
                citation = pr["citation"]
                require(isinstance(citation, dict) and set(citation.keys()) == {"root", "annotation"}, "citation keys")
                annotation_id = citation["annotation"]
                require(isinstance(annotation_id, str) and annotation_id, "citation annotation")
                require(citation["root"] in roots, "citation root object missing")
                root = roots[citation["root"]]
                require(root["root"] in ("artifact", "computation"), "citation root kind")
                descriptor = root if root["root"] == "artifact" else root["output"]
                require(statements[sid]["evidence"] is not None, "citation proof subject has no manifest")
                manifest = manifests[statements[sid]["evidence"]]
                matches = [item for item in manifest["items"] if item["name"] == descriptor["name"]]
                require(len(matches) == 1 and descriptor_matches_item(descriptor, matches[0]), "citation evidence binding")
                annotations = [a for a in manifest["annotations"] if a.get("id") == annotation_id]
                require(len(annotations) == 1 and annotations[0].get("evidence") == descriptor["name"], "citation annotation binding")
            else:
                require(set(pr.keys()) == base_keys, "rule proof keys")
                roles = definition["premises"]
                require(len(premises) == len(roles), "rule premise count")
                for index, premise in enumerate(premises):
                    require(
                        isinstance(premise, dict)
                        and set(premise.keys()) == {"role", "subject", "subject_digest", "proof"},
                        "rule premise keys",
                    )
                    require(premise["role"] == roles[index], "rule premise role")
                    psid = premise["subject"]
                    require(psid in statements, "premise subject missing")
                    require(premise["subject_digest"] == statement_digests[psid], "premise digest")
                    require(premise["proof"] in proofs, "premise proof missing")
                    ppayload = proofs[premise["proof"]]
                    require(ppayload.get("subject") == psid and ppayload.get("subject_digest") == statement_digests[psid], "premise proof subject")
                    if definition["requires_link"] is not None:
                        require(any(
                            link["relation"] == definition["requires_link"] and link["target"] == psid
                            for link in statements[sid]["links"]
                        ), "rule proof lacks link")
                    nodes.update(check_proof(premise["proof"], next_stack))
            nodes_cache[pid] = frozenset(nodes)
            return nodes_cache[pid]
        require(rule == "derived", "unknown proof rule")
        require(set(pr.keys()) == {"type", "format", "subject", "subject_digest", "rule", "relation", "premises"}, "derived proof keys")
        require(pr["relation"] == "derived_from", "proof relation")
        premises = pr.get("premises")
        require(isinstance(premises, list) and premises, "proof premises")
        nodes = {sid}
        for premise in premises:
            require(isinstance(premise, dict) and set(premise.keys()) == {"subject", "subject_digest", "proof"}, "premise keys")
            psid = premise["subject"]
            require(psid in statements, "premise subject missing")
            require(premise["subject_digest"] == statement_digests[psid], "premise digest")
            require(premise["proof"] in proofs, "premise proof missing")
            ppayload = proofs[premise["proof"]]
            require(ppayload.get("subject") == psid and ppayload.get("subject_digest") == statement_digests[psid], "premise proof subject")
            require(any(
                link["relation"] == pr["relation"] and link["target"] == psid
                for link in statements[sid]["links"]
            ), "derived proof lacks relation link")
            nodes.update(check_proof(premise["proof"], next_stack))
        nodes_cache[pid] = frozenset(nodes)
        return nodes_cache[pid]

    valid_proofs = {sid: [] for sid in statements}
    proof_nodes = {}
    for pid, payload in proofs.items():
        sid = payload.get("subject")
        if not isinstance(sid, str) or sid not in statements:
            raise Invalid("invalid proof %s: proof subject missing" % pid)
        try:
            nodes = check_proof(pid, set())
        except Invalid as exc:
            raise Invalid("invalid proof %s: %s" % (pid, exc))
        except RecursionError:
            raise Invalid("invalid proof %s: proof too deep" % pid)
        proof_nodes[pid] = nodes
        valid_proofs[sid].append(pid)
    for sid in statements:
        valid_proofs[sid] = sorted(valid_proofs[sid])

    # Events: doubts and resolutions (seal events accepted for audit only).
    raw_events = bundle["events"]
    require(isinstance(raw_events, list), "events must be a list")
    events = []
    event_ids = []
    for env in raw_events:
        require(isinstance(env, dict) and set(env.keys()) == {"payload", "signatures"}, "event envelope")
        payload = env["payload"]
        require(isinstance(payload, dict), "event payload")
        etype = payload.get("type")
        domain = payload_domain(payload)
        eid = handle(domain, payload)
        require(payload.get("format") == 1, "event format")
        actor = payload.get("actor")
        require(isinstance(actor, str) and HANDLE.match(actor), "event actor")
        verify_envelope(env, domain, policy, role="human" if etype in ("doubt", "resolution") else None)
        require(env["signatures"], "unsigned event")
        require(any(sig["key"] == actor for sig in env["signatures"]), "event actor does not sign")
        if etype == "doubt":
            require(set(payload.keys()) <= {"type", "format", "actor", "target", "target_digest", "reason", "proof"}, "doubt keys")
            require(set(payload.keys()) >= {"type", "format", "actor", "target", "target_digest"}, "doubt keys")
            require(payload["target"] in statements, "doubt target missing")
            require(payload["target_digest"] == statement_digests[payload["target"]], "doubt target digest")
            if "reason" in payload:
                require(isinstance(payload["reason"], str), "doubt reason")
            if "proof" in payload:
                proof_ref = payload["proof"]
                require(isinstance(proof_ref, str) and HANDLE.match(proof_ref), "undercut proof handle")
                require(proof_ref in objects, "undercut proof missing")
                target_env, _ = objects[proof_ref]
                target_payload = target_env.get("payload") if isinstance(target_env, dict) else None
                require(
                    isinstance(target_payload, dict)
                    and target_payload.get("type") == "proof"
                    and target_payload.get("rule") == "rule",
                    "undercut target must be a rule proof",
                )
                rule_id = target_payload.get("rule_id")
                require(rule_id in rules_map, "undercut rule not declared")
                require(rules_map[rule_id]["kind"] == "defeasible", "undercut requires defeasible rule")
                require(
                    target_payload.get("subject") == payload["target"]
                    and target_payload.get("subject_digest") == payload["target_digest"],
                    "undercut proof target mismatch",
                )
        elif etype == "resolution":
            require(set(payload.keys()) <= {"type", "format", "actor", "doubt", "target", "outcome", "basis", "evidence", "note"}, "resolution keys")
            require(set(payload.keys()) >= {"type", "format", "actor", "doubt", "target", "outcome", "basis"}, "resolution keys")
            require(payload["outcome"] in ("withdrawn", "cleared", "refuted"), "resolution outcome")
            require(payload["basis"] in ("withdrawal", "decision", "evidence"), "resolution basis")
            require(payload["target"] in statements, "resolution target missing")
            if payload["outcome"] == "withdrawn":
                require(payload["basis"] == "withdrawal", "withdrawn basis")
            else:
                require(payload["basis"] in ("decision", "evidence"), "resolution basis")
            if payload["basis"] == "evidence":
                require("evidence" in payload, "evidence basis requires evidence handle")
            if "evidence" in payload:
                require(isinstance(payload["evidence"], str) and HANDLE.match(payload["evidence"]), "resolution evidence handle")
                require(payload["evidence"] in objects, "resolution evidence object missing")
        elif etype == "seal":
            require(set(payload.keys()) >= {"type", "format", "actor", "object", "object_type"}, "seal keys")
        else:
            raise Invalid("unknown event type")
        events.append({"id": eid, "payload": payload, "env": env})
        event_ids.append(eid)
    require(event_ids == sorted(event_ids) and len(event_ids) == len(set(event_ids)), "events not sorted/unique")

    def grounded_labels(arguments, attacks):
        nodes = set(arguments)
        attackers = {node: set() for node in nodes}
        for attacker, target in attacks:
            require(attacker in nodes and target in nodes, "attack endpoint is not an argument")
            attackers[target].add(attacker)
        accepted = set()
        rejected = set()
        changed = True
        while changed:
            changed = False
            new_in = {node for node in nodes - accepted - rejected if attackers[node] <= rejected}
            new_out = {node for node in nodes - accepted - rejected if attackers[node] & accepted}
            if new_in or new_out:
                changed = True
                accepted |= new_in
                rejected |= new_out
        return {
            node: ("in" if node in accepted else "out" if node in rejected else "undecided")
            for node in nodes
        }

    doubts = {e["id"]: e for e in events if e["payload"]["type"] == "doubt"}
    resolutions_by_doubt = {}
    for e in events:
        if e["payload"]["type"] != "resolution":
            continue
        p = e["payload"]
        require(p["doubt"] in doubts, "resolution doubt missing")
        doubt = doubts[p["doubt"]]["payload"]
        require(p["target"] == doubt["target"], "resolution target mismatch")
        if p["basis"] == "withdrawal":
            require(p["actor"] == doubt["actor"], "withdrawal by non-author")
        resolutions_by_doubt.setdefault(p["doubt"], []).append(p)

    supersedes_links = {sid: set() for sid in statements}
    dependents = {sid: set() for sid in statements}
    for sid, stmt in statements.items():
        for link in stmt["links"]:
            if link["relation"] == "supersedes" and link["target"] in statements:
                supersedes_links[sid].add(link["target"])
            if link["relation"] in ("derived_from", "quotes") and link["target"] in statements:
                dependents[link["target"]].add(sid)

    def closure(seeds):
        seen = set(seeds)
        stack = list(seeds)
        while stack:
            node = stack.pop()
            for dep in dependents.get(node, ()):
                if dep not in seen:
                    seen.add(dep)
                    stack.append(dep)
        return seen

    open_targets = set()
    refuted_targets = set()
    open_doubts = []
    refuted_attacks = []
    for did, doubt in doubts.items():
        target = doubt["payload"]["target"]
        target_proof = doubt["payload"].get("proof")
        outcomes = {r["outcome"] for r in resolutions_by_doubt.get(did, [])}
        if not outcomes or len(outcomes) > 1:
            open_targets.add(target)
            open_doubts.append((did, target, target_proof))
        elif "refuted" in outcomes:
            refuted_targets.add(target)
            refuted_attacks.append((did, target, target_proof))

    proof_ids = sorted({pid for pids in valid_proofs.values() for pid in pids})
    arguments = set(proof_ids)
    attacks = set()
    for doubt_id, target, target_proof in open_doubts:
        node = "doubt:" + doubt_id
        arguments.add(node)
        if target_proof is not None:
            if target_proof in proof_ids:
                attacks.add((node, target_proof))
        else:
            for pid in proof_ids:
                if target in proof_nodes.get(pid, frozenset()):
                    attacks.add((node, pid))
    for doubt_id, target, target_proof in refuted_attacks:
        node = "refute:" + doubt_id
        arguments.add(node)
        if target_proof is not None:
            if target_proof in proof_ids:
                attacks.add((node, target_proof))
        else:
            for pid in proof_ids:
                if target in proof_nodes.get(pid, frozenset()):
                    attacks.add((node, pid))

    contradiction_nodes = set()
    for sid, stmt in statements.items():
        if not valid_proofs.get(sid):
            continue
        for link in stmt["links"]:
            if link["relation"] != "contradicts":
                continue
            other = link["target"]
            if other not in statements or other == sid or not valid_proofs.get(other):
                continue
            if other in supersedes_links[sid] or sid in supersedes_links[other]:
                continue
            contradiction_nodes.add(sid)
            contradiction_nodes.add(other)
            group_a = [pid for pid in proof_ids if sid in proof_nodes.get(pid, frozenset())]
            group_b = [pid for pid in proof_ids if other in proof_nodes.get(pid, frozenset())]
            for proof_a in group_a:
                for proof_b in group_b:
                    attacks.add((proof_a, proof_b))
                    attacks.add((proof_b, proof_a))

    labels = grounded_labels(arguments, attacks)
    seeds = open_targets | refuted_targets | contradiction_nodes
    closure_all = closure(seeds)
    accepted_by_statement = {}
    for sid in statements:
        accepted_by_statement[sid] = [
            pid for pid in valid_proofs.get(sid, []) if labels.get(pid) == "in"
        ]

    green_sources = [
        sid
        for sid in sorted(statements)
        if accepted_by_statement[sid]
        and sid not in closure_all
        and sid not in refuted_targets
    ]
    superseded = set()
    for sid in green_sources:
        for target in supersedes_links[sid]:
            superseded.add(target)

    states = {}
    affected = []
    for sid in sorted(statements):
        accepted = bool(accepted_by_statement[sid])
        if sid in refuted_targets:
            state = "refuted"
        elif not accepted and (valid_proofs.get(sid) or sid in closure_all):
            state = "contested"
        elif sid in superseded:
            state = "superseded"
        elif accepted:
            state = "justified"
        else:
            state = "proposed"
        states[sid] = state
        if state == "justified" and sid in closure_all:
            affected.append(sid)

    affected_set = set(affected)
    proof_handles = {}
    for sid in sorted(statements):
        accepted = accepted_by_statement[sid]
        if accepted:
            proof_handles[sid] = "proof:" + sorted(accepted)[0]
            continue
        pids = valid_proofs.get(sid, [])
        if pids:
            proof_handles[sid] = "proof:" + sorted(pids)[0]

    impact = {}
    for did, doubt in sorted(doubts.items()):
        if did in resolutions_by_doubt:
            outcomes = {r["outcome"] for r in resolutions_by_doubt[did]}
            if outcomes and len(outcomes) == 1:
                continue
        target = doubt["payload"]["target"]
        region = closure({target})
        impact[target] = {
            "red": sorted(
                node for node in region if states.get(node) in ("contested", "refuted")
            ),
            "yellow": sorted(region & affected_set),
        }

    return {
        "states": states,
        "affected": sorted(affected),
        "proofs": proof_handles,
        "impact": impact,
    }


def load_canonical(path):
    raw = path.read_bytes()
    obj = json.loads(raw.decode("utf-8"))
    require(cj(obj) == raw, "file is not canonical JSON: " + path.name)
    return obj


def main():
    try:
        policy = load_policy(load_canonical(ROOT / "policy.json"))
        expected = load_canonical(ROOT / "expected.json")["vectors"]
    except (OSError, ValueError, Invalid) as exc:
        print("load error: %s" % exc, file=sys.stderr)
        return 1
    failures = 0
    for name in VECTORS:
        try:
            bundle = load_canonical(ROOT / (name + ".json"))
            result = verify_bundle(bundle, policy)
            want = expected[name]
            if result["states"] != want["states"]:
                raise Invalid("states mismatch: %r" % (result["states"],))
            if result["affected"] != want["affected"]:
                raise Invalid("affected mismatch: %r" % (result["affected"],))
            if result["proofs"] != want["proofs"]:
                raise Invalid("proofs mismatch: %r" % (result["proofs"],))
            if result["impact"] != want["impact"]:
                raise Invalid("impact mismatch: %r" % (result["impact"],))
            print(
                "vector %s: ok states=%s affected=%s"
                % (
                    name,
                    ",".join("%s=%s" % (k, v) for k, v in sorted(result["states"].items())),
                    ",".join(result["affected"]) or "-",
                )
            )
            for target, groups in sorted(result["impact"].items()):
                print(
                    "vector %s: impact %s red=[%s] yellow=[%s]"
                    % (
                        name,
                        target,
                        ", ".join(groups["red"]),
                        ", ".join(groups["yellow"]),
                    )
                )
            for sid, handle_value in sorted(result["proofs"].items()):
                print("vector %s: proof %s = %s" % (name, sid, handle_value))
        except (OSError, ValueError, Invalid) as exc:
            failures += 1
            print("vector %s: FAIL %s" % (name, exc), file=sys.stderr)
    if failures:
        print("vectors: %d failure(s)" % failures, file=sys.stderr)
        return 1
    print("vectors: %d/%d ok" % (len(VECTORS), len(VECTORS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
