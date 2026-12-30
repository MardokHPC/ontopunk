"""gnosis Bundle/1 verification, proofs, doubts and computed states."""

from __future__ import annotations

import base64
import json
import re

from . import gnosis, ed25519, gnosis_grounded
from .gnosis import GnosisError, HANDLE, HEX64, HEX128, COMMIT, KP_ID

MEDIA = ("image/png", "image/jpeg", "text/plain", "application/json")
MOTIVATIONS = ("commenting", "highlighting", "questioning", "refuting", "corroborating")
MOTIVATION_SET = set(MOTIVATIONS)
ALLOWED_ROLES = ("recorder", "sealer", "witness", "vocab", "human")
KIND = re.compile(r"^[a-z][a-z0-9-]*$")
FILE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
RELATION_SET = set(gnosis.RELATIONS)
KIND_SET = set(gnosis.KINDS)
AXIOM_PREFIX = "kp:axiom:"
RULE_ID = re.compile(r"^kp:rule:[a-z][a-z0-9-]*:[a-z][a-z0-9-]*$")
BASELINE_RELATIONS = {
    "about": {"from": ["claim", "argument", "issue", "decision", "structure-note"], "to": ["concept"], "acyclic": False, "symmetric": False},
    "supports": {"from": ["claim", "argument"], "to": ["claim", "decision"], "acyclic": False, "symmetric": False},
    "objects_to": {"from": ["argument"], "to": ["claim", "argument"], "acyclic": False, "symmetric": False},
    "answers": {"from": ["claim", "decision"], "to": ["issue"], "acyclic": False, "symmetric": False},
    "contradicts": {"from": ["claim", "decision", "argument"], "to": ["claim", "decision", "argument"], "acyclic": False, "symmetric": True},
    "derived_from": {"from": ["*"], "to": ["*"], "acyclic": True, "symmetric": False},
    "quotes": {"from": ["*"], "to": ["*"], "acyclic": True, "symmetric": False},
    "broader": {"from": ["concept"], "to": ["concept"], "acyclic": True, "symmetric": False},
    "part_of": {"from": ["*"], "to": ["structure-note"], "acyclic": True, "symmetric": False},
    "supersedes": {"from": ["decision", "claim"], "to": ["decision", "claim"], "acyclic": True, "symmetric": False},
}


def _require(condition, message):
    if not condition:
        raise GnosisError(message)


def parse_canonical(data):
    """Parse bytes that must be canonical gnosis JSON."""
    if not isinstance(data, (bytes, bytearray)):
        raise GnosisError("canonical input must be bytes")
    raw = bytes(data)
    try:
        value = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise GnosisError("invalid JSON: %s" % exc)
    if gnosis.canonical_bytes(value) != raw:
        raise GnosisError("input is not canonical JSON")
    return value


def load_policy(raw):
    """Validate and normalize a gnosis verifier policy object."""
    _require(isinstance(raw, dict), "policy must be an object")
    _require(raw.get("format") == 1 and raw.get("spec") == "gnosis", "policy header")
    keys = {}
    for entry in raw.get("keys", []):
        _require(isinstance(entry, dict), "policy key entry")
        key = entry.get("key")
        pubhex = entry.get("public_key")
        _require(isinstance(key, str) and HANDLE.match(key), "bad policy key handle")
        _require(isinstance(pubhex, str) and HEX64.match(pubhex), "bad policy public key")
        pub = bytes.fromhex(pubhex)
        _require(gnosis.key_fingerprint(pub) == key, "policy fingerprint mismatch")
        _require(key not in keys, "duplicate policy key")
        roles = entry.get("roles")
        _require(isinstance(roles, list) and len(roles) == 1, "policy key must have exactly one role")
        role = roles[0]
        _require(isinstance(role, str) and role in ALLOWED_ROLES, "policy key role")
        keys[key] = {"public_key": pub, "roles": {role}}
    _require(bool(keys), "policy has no keys")
    vocab = []
    for entry in raw.get("vocab", []):
        _require(isinstance(entry, dict), "policy vocab entry")
        digest = entry.get("digest")
        name = entry.get("name")
        version = entry.get("version")
        _require(isinstance(digest, str) and HANDLE.match(digest), "bad policy vocab digest")
        _require(isinstance(name, str) and name, "bad policy vocab name")
        _require(isinstance(version, int) and not isinstance(version, bool), "bad policy vocab version")
        vocab.append({"name": name, "version": version, "digest": digest})
    return {"keys": keys, "vocab": vocab}


def _verify_envelope(env, domain, policy, role=None):
    _require(isinstance(env, dict), "envelope must be an object")
    _require(set(env.keys()) == {"payload", "signatures"}, "envelope keys")
    payload, signatures = env["payload"], env["signatures"]
    _require(isinstance(payload, dict), "payload must be an object")
    _require(isinstance(signatures, list), "signatures must be a list")
    _require(gnosis.payload_domain(payload) == domain, "payload domain mismatch")
    authorized = False
    message = gnosis.signature_message(domain, payload)
    for signature in signatures:
        _require(isinstance(signature, dict), "signature must be an object")
        _require(set(signature.keys()) == {"alg", "key", "sig"}, "signature keys")
        _require(signature["alg"] == "ed25519", "signature algorithm")
        sighex = signature["sig"]
        _require(isinstance(sighex, str) and HEX128.match(sighex), "signature hex")
        key = signature["key"]
        _require(key in policy["keys"], "signature key not in policy")
        key_entry = policy["keys"][key]
        _require(
            ed25519.verify(key_entry["public_key"], message, bytes.fromhex(sighex)),
            "bad Ed25519 signature",
        )
        if role is None or role in key_entry["roles"]:
            authorized = True
    if role is not None:
        _require(authorized, "no signature by authorized role " + role)
    return payload


def _check_manifest(manifest, blobs):
    _require(isinstance(manifest, dict), "manifest must be an object")
    _require(set(manifest.keys()) == {"format", "items", "annotations"}, "manifest keys")
    _require(manifest["format"] == 1, "manifest format")
    items, annotations = manifest["items"], manifest["annotations"]
    _require(isinstance(items, list) and isinstance(annotations, list), "manifest lists")
    _require(len(items) <= 20, "too many evidence items")
    total = 0
    names = {}
    item_data = {}
    for item in items:
        _require(isinstance(item, dict), "manifest item")
        _require(
            set(item.keys()) == {"name", "file", "media", "bytes", "sha256"},
            "item keys",
        )
        name, file_name, media = item["name"], item["file"], item["media"]
        _require(isinstance(name, str) and name, "item name")
        _require(name not in names, "duplicate item name")
        _require(
            isinstance(file_name, str) and FILE.match(file_name) and ".." not in file_name,
            "unsafe file",
        )
        _require(media in MEDIA, "unsupported media")
        _require(
            isinstance(item["bytes"], int)
            and not isinstance(item["bytes"], bool)
            and 0 <= item["bytes"] <= 1024 * 1024,
            "item bytes",
        )
        _require(isinstance(item["sha256"], str) and HEX64.match(item["sha256"]), "item sha256")
        blob_key = "sha256:" + item["sha256"]
        _require(blob_key in blobs, "manifest blob missing")
        blob = blobs[blob_key]
        data = base64.b64decode(blob["data"], validate=True)
        _require(blob["media"] == media, "blob media mismatch")
        _require(blob["bytes"] == item["bytes"] == len(data), "blob size mismatch")
        _require(gnosis.raw_sha256(data) == item["sha256"], "blob sha256 mismatch")
        names[name] = item
        item_data[name] = data
        total += item["bytes"]
    _require(total <= 8 * 1024 * 1024, "page evidence exceeds 8 MiB")
    annotation_ids = set()
    for annotation in annotations:
        _require(isinstance(annotation, dict), "annotation")
        _require(
            set(annotation.keys()) >= {"id", "evidence", "motivation", "selector", "text"},
            "annotation keys",
        )
        annotation_id = annotation["id"]
        _require(
            isinstance(annotation_id, str)
            and annotation_id
            and annotation_id not in annotation_ids,
            "annotation id",
        )
        annotation_ids.add(annotation_id)
        _require(annotation["motivation"] in MOTIVATION_SET, "annotation motivation")
        _require(annotation["evidence"] in names, "annotation evidence")
        _require(isinstance(annotation["text"], str), "annotation text")
        selector = annotation["selector"]
        _require(isinstance(selector, dict), "selector")
        item = names[annotation["evidence"]]
        if selector.get("type") == "FragmentSelector":
            _require(set(selector.keys()) == {"type", "value"}, "fragment selector keys")
            match = re.match(
                r"^xywh=percent:(\d+),(\d+),(\d+),(\d+)$", selector.get("value", "")
            )
            _require(match is not None, "fragment selector value")
            x, y, w, h = (int(group) for group in match.groups())
            _require(
                x >= 0 and y >= 0 and w > 0 and h > 0 and x + w <= 100 and y + h <= 100,
                "fragment bounds",
            )
        elif selector.get("type") == "TextQuoteSelector":
            _require(item["media"] in ("text/plain", "application/json"), "text selector on non-text")
            _require(
                set(selector.keys()) <= {"type", "exact", "prefix", "suffix"}
                and "exact" in selector,
                "text selector keys",
            )
            exact = selector["exact"]
            _require(isinstance(exact, str) and 1 <= len(exact) <= 4096, "text selector exact")
            for key in ("prefix", "suffix"):
                if key in selector:
                    value = selector[key]
                    _require(
                        isinstance(value, str) and 1 <= len(value) <= 512,
                        "text selector %s" % key,
                    )
            try:
                text_value = item_data[annotation["evidence"]].decode("utf-8")
            except UnicodeDecodeError:
                raise GnosisError("text selector evidence is not UTF-8")
            found = False
            start = text_value.find(exact)
            while start != -1:
                prefix_ok = "prefix" not in selector or text_value[:start].endswith(selector["prefix"])
                suffix_ok = (
                    "suffix" not in selector
                    or text_value[start + len(exact):].startswith(selector["suffix"])
                )
                if prefix_ok and suffix_ok:
                    found = True
                    break
                start = text_value.find(exact, start + 1)
            _require(found, "text selector does not match evidence")
        else:
            raise GnosisError("unknown selector type")


def _validate_root_payload(payload):
    _require(payload.get("format") == 1, "root format")
    kind = payload.get("root")
    if kind == "artifact":
        _require(
            set(payload.keys())
            == {"type", "format", "root", "name", "file", "media", "bytes", "sha256"},
            "artifact root keys",
        )
        _require(isinstance(payload["name"], str) and payload["name"], "root name")
        _require(
            isinstance(payload["file"], str)
            and FILE.match(payload["file"])
            and ".." not in payload["file"],
            "root file",
        )
        _require(payload["media"] in MEDIA, "root media")
        _require(
            isinstance(payload["bytes"], int)
            and not isinstance(payload["bytes"], bool)
            and 0 <= payload["bytes"] <= 1024 * 1024,
            "root bytes",
        )
        _require(
            isinstance(payload["sha256"], str) and HEX64.match(payload["sha256"]),
            "root sha256",
        )
    elif kind == "computation":
        _require(
            set(payload.keys())
            == {"type", "format", "root", "command", "commit", "environment", "output"},
            "computation root keys",
        )
        command = payload["command"]
        _require(
            isinstance(command, list)
            and bool(command)
            and all(isinstance(arg, str) and "\x00" not in arg for arg in command),
            "computation command",
        )
        _require(isinstance(command[0], str) and command[0].strip(), "computation argv[0]")
        _require(
            isinstance(payload["commit"], str) and COMMIT.match(payload["commit"]),
            "computation commit",
        )
        _require(isinstance(payload["environment"], dict) and payload["environment"], "computation environment")
        output = payload["output"]
        _require(isinstance(output, dict), "computation output")
        _require(
            set(output.keys()) == {"name", "file", "media", "bytes", "sha256"},
            "computation output keys",
        )
        _require(isinstance(output["name"], str) and output["name"], "output name")
        _require(
            isinstance(output["file"], str)
            and FILE.match(output["file"])
            and ".." not in output["file"],
            "output file",
        )
        _require(output["media"] in MEDIA, "output media")
        _require(
            isinstance(output["bytes"], int)
            and not isinstance(output["bytes"], bool)
            and 0 <= output["bytes"] <= 1024 * 1024,
            "output bytes",
        )
        _require(
            isinstance(output["sha256"], str) and HEX64.match(output["sha256"]),
            "output sha256",
        )
    elif kind == "attestation":
        _require(
            set(payload.keys())
            == {"type", "format", "root", "subject", "subject_digest", "observation", "observed_at"},
            "attestation root keys",
        )
        _require(isinstance(payload["subject"], str) and KP_ID.match(payload["subject"]), "attestation subject")
        _require(isinstance(payload["subject_digest"], str) and HANDLE.match(payload["subject_digest"]), "attestation digest")
        _require(isinstance(payload["observation"], str) and payload["observation"], "attestation observation")
        _require(isinstance(payload["observed_at"], str) and payload["observed_at"], "attestation observed_at")
    elif kind == "axiom":
        _require(
            set(payload.keys())
            == {"type", "format", "root", "package", "axiom", "subject", "subject_digest"},
            "axiom root keys",
        )
        _require(isinstance(payload["package"], str) and HANDLE.match(payload["package"]), "axiom package")
        _require(
            isinstance(payload["axiom"], str) and payload["axiom"].startswith(AXIOM_PREFIX),
            "axiom id",
        )
        _require(isinstance(payload["subject"], str) and KP_ID.match(payload["subject"]), "axiom subject")
        _require(isinstance(payload["subject_digest"], str) and HANDLE.match(payload["subject_digest"]), "axiom subject digest")
    else:
        raise GnosisError("unknown root kind")


def _descriptor_matches_item(descriptor, item):
    return all(
        descriptor.get(key) == item.get(key)
        for key in ("name", "file", "media", "bytes", "sha256")
    )


def _vocab_rules(vocab_payload):
    if vocab_payload is None:
        return {}
    rules = vocab_payload.get("rules", [])
    _require(isinstance(rules, list), "vocab rules")
    result = {}
    for rule in rules:
        _require(isinstance(rule, dict), "vocab rule")
        _require(
            set(rule.keys())
            == {"id", "kind", "premises", "requires_link", "citation", "description"},
            "vocab rule keys",
        )
        rule_id = rule["id"]
        _require(isinstance(rule_id, str) and RULE_ID.match(rule_id), "vocab rule id")
        _require(rule_id not in result, "duplicate vocab rule id")
        _require(rule["kind"] in ("strict", "defeasible"), "vocab rule kind")
        premises = rule["premises"]
        _require(
            isinstance(premises, list)
            and len(premises) == len(set(premises))
            and all(isinstance(role, str) and KIND.match(role) for role in premises),
            "vocab rule premises",
        )
        _require(
            rule["requires_link"] is None or rule["requires_link"] in RELATION_SET,
            "vocab rule requires_link",
        )
        _require(isinstance(rule["citation"], bool), "vocab rule citation")
        _require(isinstance(rule["description"], str) and rule["description"], "vocab rule description")
        if rule["citation"]:
            _require(not premises, "citation rule premises must be empty")
        result[rule_id] = rule
    return result


def _validate_vocab_ref(bundle, objects):
    vocab_ref = bundle["vocab"]
    if vocab_ref is None:
        return None
    _require(isinstance(vocab_ref, dict), "vocab ref")
    _require(set(vocab_ref.keys()) == {"name", "version", "digest"}, "vocab ref keys")
    _require(isinstance(vocab_ref["name"], str) and vocab_ref["name"], "vocab ref name")
    _require(
        isinstance(vocab_ref["version"], int) and not isinstance(vocab_ref["version"], bool),
        "vocab ref version",
    )
    _require(
        isinstance(vocab_ref["digest"], str) and HANDLE.match(vocab_ref["digest"]),
        "vocab ref digest",
    )
    _require(vocab_ref["digest"] in objects, "vocab package missing")
    return vocab_ref


def _resolve_vocab(vocab_ref, objects, policy):
    vocab_env, vocab_domain = objects[vocab_ref["digest"]]
    _require(vocab_domain == "kp:vocab", "vocab object type")
    payload = _verify_envelope(vocab_env, "kp:vocab", policy, role="vocab")
    _require(payload.get("format") == 1 and payload.get("spec") == "gnosis", "vocab header")
    _require(payload.get("name") == vocab_ref["name"], "vocab name")
    _require(payload.get("version") == vocab_ref["version"], "vocab version")
    _require(
        isinstance(payload.get("validation_version"), int)
        and not isinstance(payload.get("validation_version"), bool),
        "vocab validation_version",
    )
    kinds = payload.get("kinds")
    relations = payload.get("relations")
    _require(isinstance(kinds, list) and KIND_SET.issubset(set(kinds)), "vocab kinds")
    _require(
        isinstance(relations, dict) and RELATION_SET.issubset(set(relations.keys())),
        "vocab relations",
    )
    _require(isinstance(payload.get("axioms"), list), "vocab axioms")
    _require(isinstance(payload.get("migrations"), list), "vocab migrations")
    _vocab_rules(payload)
    _require(
        any(
            entry.get("digest") == vocab_ref["digest"]
            and entry.get("name") == vocab_ref["name"]
            and entry.get("version") == vocab_ref["version"]
            for entry in policy["vocab"]
        ),
        "vocab not trusted by policy",
    )
    return payload


def _validate_blobs(raw_blobs):
    _require(isinstance(raw_blobs, dict), "blobs must be a map")
    blobs = {}
    for key, blob in raw_blobs.items():
        _require(isinstance(key, str) and HANDLE.match(key), "blob handle")
        _require(isinstance(blob, dict), "blob must be an object")
        _require(set(blob.keys()) == {"media", "bytes", "data"}, "blob keys")
        _require(blob["media"] in MEDIA, "blob media")
        _require(isinstance(blob["data"], str), "blob data")
        try:
            data = base64.b64decode(blob["data"], validate=True)
        except ValueError:
            raise GnosisError("invalid blob base64")
        _require(
            isinstance(blob["bytes"], int)
            and not isinstance(blob["bytes"], bool)
            and blob["bytes"] == len(data),
            "blob bytes",
        )
        _require("sha256:" + gnosis.raw_sha256(data) == key, "blob digest")
        blobs[key] = blob
    return blobs


def _validate_manifests(raw_manifests, blobs):
    _require(isinstance(raw_manifests, dict), "manifests must be a map")
    manifests = {}
    for key, manifest in raw_manifests.items():
        _require(isinstance(key, str) and HANDLE.match(key), "manifest handle")
        _require(gnosis.handle(gnosis.DOMAIN_MANIFEST, manifest) == key, "manifest digest")
        _check_manifest(manifest, blobs)
        manifests[key] = manifest
    return manifests


def _validate_objects(raw_objects, policy):
    _require(isinstance(raw_objects, dict), "objects must be a map")
    objects = {}
    for key, env in raw_objects.items():
        _require(isinstance(key, str) and HANDLE.match(key), "object handle")
        _require(isinstance(env, dict) and set(env.keys()) == {"payload", "signatures"}, "object envelope")
        payload = env["payload"]
        _require(isinstance(payload, dict), "object payload")
        domain = gnosis.payload_domain(payload)
        _require(gnosis.handle(domain, payload) == key, "object digest mismatch")
        objects[key] = (env, domain)

    roots = {}
    proofs = {}
    for key, (env, domain) in objects.items():
        payload = env["payload"]
        kind = payload["type"]
        if kind == "vocab":
            _verify_envelope(env, domain, policy, role="vocab")
        elif kind == "root":
            _validate_root_payload(payload)
            role = {
                "artifact": "sealer",
                "computation": "recorder",
                "attestation": "witness",
                "axiom": "vocab",
            }[payload["root"]]
            _verify_envelope(env, domain, policy, role=role)
            _require(bool(env["signatures"]), "unsigned root")
            roots[key] = payload
        elif kind == "proof":
            _require(env["signatures"] == [], "proof payload must not carry signatures")
            _require(payload.get("format") == 1, "proof format")
            proofs[key] = payload
        else:
            raise GnosisError("unexpected object payload type")
    return objects, roots, proofs


def _validate_statements(raw_statements, manifests, vocab_payload):
    _require(isinstance(raw_statements, dict), "statements must be a map")
    kinds = vocab_payload["kinds"] if vocab_payload else list(gnosis.KINDS)
    statements = {}
    for sid, statement in raw_statements.items():
        _require(isinstance(sid, str) and KP_ID.match(sid), "statement id")
        _require(isinstance(statement, dict), "statement must be an object")
        _require(
            set(statement.keys()) == {"id", "kind", "title", "body", "links", "evidence"},
            "statement keys",
        )
        _require(statement["id"] == sid, "statement map key")
        _require(statement["kind"] in KIND_SET and statement["kind"] in kinds, "statement kind")
        _require(sid.split(":")[1] == statement["kind"], "statement id kind")
        _require(isinstance(statement["title"], str) and bool(statement["title"]), "statement title")
        _require(isinstance(statement["body"], str) and bool(statement["body"]), "statement body")
        _require(isinstance(statement["links"], list), "statement links")
        normalized = []
        for link in statement["links"]:
            _require(isinstance(link, dict), "link must be an object")
            _require(set(link.keys()) in ({"relation", "target"}, {"relation", "target", "note"}), "link keys")
            _require(link["relation"] in RELATION_SET, "link relation")
            _require(isinstance(link["target"], str) and KP_ID.match(link["target"]), "link target")
            if "note" in link:
                _require(isinstance(link["note"], str), "link note")
            normalized.append((link["relation"], link["target"], link.get("note", "")))
        _require(normalized == sorted(normalized), "statement links must be sorted")
        if statement["evidence"] is not None:
            _require(
                isinstance(statement["evidence"], str)
                and HANDLE.match(statement["evidence"]),
                "statement evidence handle",
            )
            _require(statement["evidence"] in manifests, "statement manifest missing")
        statements[sid] = statement

    relation_specs = vocab_payload["relations"] if vocab_payload else BASELINE_RELATIONS
    for sid, statement in statements.items():
        for link in statement["links"]:
            target = statements.get(link["target"])
            _require(target is not None, "link target missing from bundle")
            spec = relation_specs[link["relation"]]
            _require(spec.get("from") == ["*"] or statement["kind"] in spec.get("from", []), "relation source kind")
            _require(spec.get("to") == ["*"] or target["kind"] in spec.get("to", []), "relation target kind")
            _require(not (link["relation"] == "supersedes" and sid == link["target"]), "self supersedes")
            _require(
                not (
                    link["relation"] in ("broader", "part_of", "derived_from", "quotes")
                    and sid == link["target"]
                ),
                "self link",
            )
    return statements


def _validate_proofs(statements, statement_digests, roots, proofs, objects, manifests, policy, rules_map):
    nodes_cache = {}

    def check_proof(proof_id, stack):
        if proof_id in nodes_cache:
            return nodes_cache[proof_id]
        _require(proof_id in proofs, "proof missing")
        _require(proof_id not in stack, "proof cycle")
        next_stack = stack | {proof_id}
        proof = proofs[proof_id]
        _require(isinstance(proof.get("subject"), str) and proof["subject"] in statements, "proof subject")
        sid = proof["subject"]
        _require(proof.get("subject_digest") == statement_digests[sid], "proof subject digest")
        rule = proof.get("rule")
        if rule == "root":
            _require(
                set(proof.keys())
                == {"type", "format", "subject", "subject_digest", "rule", "root", "root_kind"},
                "root proof keys",
            )
            _require(proof["root_kind"] in gnosis.ROOT_KINDS, "proof root kind")
            _require(proof["root"] in roots, "proof root object missing")
            root = roots[proof["root"]]
            _require(root["root"] == proof["root_kind"], "proof root kind mismatch")
            kind = root["root"]
            if kind in ("artifact", "computation"):
                descriptor = root if kind == "artifact" else root["output"]
                statement = statements[sid]
                _require(statement["evidence"] is not None, "root proof subject has no manifest")
                manifest = manifests[statement["evidence"]]
                matches = [
                    item for item in manifest["items"] if item["name"] == descriptor["name"]
                ]
                _require(
                    len(matches) == 1 and _descriptor_matches_item(descriptor, matches[0]),
                    "root evidence binding",
                )
            elif kind == "attestation":
                _require(
                    root["subject"] == sid
                    and root["subject_digest"] == statement_digests[sid],
                    "attestation binding",
                )
            else:
                package_id = root["package"]
                _require(package_id in objects, "axiom package missing")
                package_env, package_domain = objects[package_id]
                _require(package_domain == "kp:vocab", "axiom package type")
                package = _verify_envelope(package_env, "kp:vocab", policy, role="vocab")
                _require(
                    any(
                        axiom.get("id") == root["axiom"]
                        and axiom.get("subject") == sid
                        and axiom.get("subject_digest") == statement_digests[sid]
                        for axiom in package.get("axioms", [])
                    ),
                    "axiom binding",
                )
                _require(
                    root["subject"] == sid
                    and root["subject_digest"] == statement_digests[sid],
                    "axiom subject binding",
                )
            nodes_cache[proof_id] = frozenset([sid])
            return nodes_cache[proof_id]
        if rule == "rule":
            base_keys = {"type", "format", "subject", "subject_digest", "rule", "rule_id", "premises"}
            _require(set(proof.keys()) >= base_keys, "rule proof keys")
            rule_id = proof.get("rule_id")
            _require(isinstance(rule_id, str) and rule_id in rules_map, "proof rule not declared")
            definition = rules_map[rule_id]
            premises = proof.get("premises")
            _require(isinstance(premises, list), "rule proof premises")
            nodes = {sid}
            if definition["citation"]:
                _require(
                    set(proof.keys()) == base_keys | {"citation"} and premises == [],
                    "citation proof keys",
                )
                citation = proof["citation"]
                _require(
                    isinstance(citation, dict)
                    and set(citation.keys()) == {"root", "annotation"},
                    "citation keys",
                )
                annotation_id = citation["annotation"]
                _require(isinstance(annotation_id, str) and annotation_id, "citation annotation")
                _require(citation["root"] in roots, "citation root object missing")
                root = roots[citation["root"]]
                _require(root["root"] in ("artifact", "computation"), "citation root kind")
                descriptor = root if root["root"] == "artifact" else root["output"]
                statement = statements[sid]
                _require(statement["evidence"] is not None, "citation proof subject has no manifest")
                manifest = manifests[statement["evidence"]]
                matches = [
                    item for item in manifest["items"] if item["name"] == descriptor["name"]
                ]
                _require(
                    len(matches) == 1 and _descriptor_matches_item(descriptor, matches[0]),
                    "citation evidence binding",
                )
                annotations = [
                    annotation
                    for annotation in manifest["annotations"]
                    if annotation.get("id") == annotation_id
                ]
                _require(
                    len(annotations) == 1
                    and annotations[0].get("evidence") == descriptor["name"],
                    "citation annotation binding",
                )
            else:
                _require(set(proof.keys()) == base_keys, "rule proof keys")
                expected_roles = definition["premises"]
                _require(len(premises) == len(expected_roles), "rule premise count")
                for index, premise in enumerate(premises):
                    _require(
                        isinstance(premise, dict)
                        and set(premise.keys()) == {"role", "subject", "subject_digest", "proof"},
                        "rule premise keys",
                    )
                    _require(premise["role"] == expected_roles[index], "rule premise role")
                    premise_sid = premise["subject"]
                    _require(premise_sid in statements, "premise subject missing")
                    _require(premise["subject_digest"] == statement_digests[premise_sid], "premise digest")
                    _require(premise["proof"] in proofs, "premise proof missing")
                    premise_proof = proofs[premise["proof"]]
                    _require(
                        premise_proof.get("subject") == premise_sid
                        and premise_proof.get("subject_digest") == statement_digests[premise_sid],
                        "premise proof subject",
                    )
                    if definition["requires_link"] is not None:
                        _require(
                            any(
                                link["relation"] == definition["requires_link"]
                                and link["target"] == premise_sid
                                for link in statements[sid]["links"]
                            ),
                            "rule proof lacks link",
                        )
                    nodes.update(check_proof(premise["proof"], next_stack))
            nodes_cache[proof_id] = frozenset(nodes)
            return nodes_cache[proof_id]
        _require(rule == "derived", "unknown proof rule")
        _require(
            set(proof.keys())
            == {"type", "format", "subject", "subject_digest", "rule", "relation", "premises"},
            "derived proof keys",
        )
        _require(proof["relation"] == "derived_from", "proof relation")
        premises = proof.get("premises")
        _require(isinstance(premises, list) and bool(premises), "proof premises")
        nodes = {sid}
        for premise in premises:
            _require(
                isinstance(premise, dict)
                and set(premise.keys()) == {"subject", "subject_digest", "proof"},
                "premise keys",
            )
            premise_sid = premise["subject"]
            _require(premise_sid in statements, "premise subject missing")
            _require(premise["subject_digest"] == statement_digests[premise_sid], "premise digest")
            _require(premise["proof"] in proofs, "premise proof missing")
            premise_proof = proofs[premise["proof"]]
            _require(
                premise_proof.get("subject") == premise_sid
                and premise_proof.get("subject_digest") == statement_digests[premise_sid],
                "premise proof subject",
            )
            _require(
                any(
                    link["relation"] == proof["relation"] and link["target"] == premise_sid
                    for link in statements[sid]["links"]
                ),
                "derived proof lacks relation link",
            )
            nodes.update(check_proof(premise["proof"], next_stack))
        nodes_cache[proof_id] = frozenset(nodes)
        return nodes_cache[proof_id]

    valid_proofs = {sid: [] for sid in statements}
    proof_nodes = {}
    for proof_id, payload in proofs.items():
        sid = payload.get("subject")
        if not isinstance(sid, str) or sid not in statements:
            raise GnosisError("invalid proof %s: proof subject missing" % proof_id)
        try:
            nodes = check_proof(proof_id, set())
        except GnosisError as exc:
            raise GnosisError("invalid proof %s: %s" % (proof_id, exc))
        except RecursionError:
            raise GnosisError("invalid proof %s: proof too deep" % proof_id)
        proof_nodes[proof_id] = nodes
        valid_proofs[sid].append(proof_id)
    for sid in statements:
        valid_proofs[sid] = sorted(valid_proofs[sid])
    return valid_proofs, proof_nodes


def _validate_events(raw_events, statements, statement_digests, policy, objects, rules_map):
    _require(isinstance(raw_events, list), "events must be a list")
    events = []
    event_ids = []
    for env in raw_events:
        _require(isinstance(env, dict) and set(env.keys()) == {"payload", "signatures"}, "event envelope")
        payload = env["payload"]
        _require(isinstance(payload, dict), "event payload")
        event_type = payload.get("type")
        domain = gnosis.payload_domain(payload)
        event_id = gnosis.handle(domain, payload)
        _require(payload.get("format") == 1, "event format")
        actor = payload.get("actor")
        _require(isinstance(actor, str) and HANDLE.match(actor), "event actor")
        _verify_envelope(env, domain, policy, role="human" if event_type in ("doubt", "resolution") else None)
        _require(bool(env["signatures"]), "unsigned event")
        _require(any(signature["key"] == actor for signature in env["signatures"]), "event actor does not sign")
        if event_type == "doubt":
            _require(
                set(payload.keys()) <= {"type", "format", "actor", "target", "target_digest", "reason", "proof", "nonce"},
                "doubt keys",
            )
            _require(
                set(payload.keys()) >= {"type", "format", "actor", "target", "target_digest"},
                "doubt keys",
            )
            _require(payload["target"] in statements, "doubt target missing")
            _require(
                payload["target_digest"] == statement_digests[payload["target"]],
                "doubt target digest",
            )
            if "reason" in payload:
                _require(isinstance(payload["reason"], str), "doubt reason")
            if "nonce" in payload:
                _require(
                    isinstance(payload["nonce"], int)
                    and not isinstance(payload["nonce"], bool)
                    and payload["nonce"] >= 2,
                    "doubt nonce",
                )
            if "proof" in payload:
                proof_ref = payload["proof"]
                _require(isinstance(proof_ref, str) and HANDLE.match(proof_ref), "undercut proof handle")
                _require(proof_ref in objects, "undercut proof missing")
                target_env, _ = objects[proof_ref]
                target_payload = target_env.get("payload") if isinstance(target_env, dict) else None
                _require(
                    isinstance(target_payload, dict)
                    and target_payload.get("type") == "proof"
                    and target_payload.get("rule") == "rule",
                    "undercut target must be a rule proof",
                )
                rule_id = target_payload.get("rule_id")
                _require(rule_id in rules_map, "undercut rule not declared")
                _require(rules_map[rule_id]["kind"] == "defeasible", "undercut requires defeasible rule")
                _require(
                    target_payload.get("subject") == payload["target"]
                    and target_payload.get("subject_digest") == payload["target_digest"],
                    "undercut proof target mismatch",
                )
        elif event_type == "resolution":
            _require(
                set(payload.keys())
                <= {"type", "format", "actor", "doubt", "target", "outcome", "basis", "evidence", "note"},
                "resolution keys",
            )
            _require(
                set(payload.keys())
                >= {"type", "format", "actor", "doubt", "target", "outcome", "basis"},
                "resolution keys",
            )
            _require(payload["outcome"] in ("withdrawn", "cleared", "refuted"), "resolution outcome")
            _require(payload["basis"] in ("withdrawal", "decision", "evidence"), "resolution basis")
            _require(payload["target"] in statements, "resolution target missing")
            if payload["outcome"] == "withdrawn":
                _require(payload["basis"] == "withdrawal", "withdrawn basis")
            else:
                _require(payload["basis"] in ("decision", "evidence"), "resolution basis")
            if payload["basis"] == "evidence":
                _require("evidence" in payload, "evidence basis requires evidence handle")
            if "evidence" in payload:
                _require(
                    isinstance(payload["evidence"], str)
                    and HANDLE.match(payload["evidence"]),
                    "resolution evidence handle",
                )
                _require(payload["evidence"] in objects, "resolution evidence object missing")
        elif event_type == "seal":
            _require(
                set(payload.keys()) >= {"type", "format", "actor", "object", "object_type"},
                "seal keys",
            )
        else:
            raise GnosisError("unknown event type")
        events.append({"id": event_id, "payload": payload, "env": env})
        event_ids.append(event_id)
    _require(event_ids == sorted(event_ids) and len(event_ids) == len(set(event_ids)), "events not sorted/unique")
    return events


def _compute_states(statements, valid_proofs, proof_nodes, events):
    doubts = {event["id"]: event for event in events if event["payload"]["type"] == "doubt"}
    resolutions_by_doubt = {}
    for event in events:
        if event["payload"]["type"] != "resolution":
            continue
        payload = event["payload"]
        _require(payload["doubt"] in doubts, "resolution doubt missing")
        doubt = doubts[payload["doubt"]]["payload"]
        _require(payload["target"] == doubt["target"], "resolution target mismatch")
        if payload["basis"] == "withdrawal":
            _require(payload["actor"] == doubt["actor"], "withdrawal by non-author")
        resolutions_by_doubt.setdefault(payload["doubt"], []).append(payload)

    supersedes_links = {sid: set() for sid in statements}
    dependents = {sid: set() for sid in statements}
    for sid, statement in statements.items():
        for link in statement["links"]:
            if link["relation"] == "supersedes" and link["target"] in statements:
                supersedes_links[sid].add(link["target"])
            if link["relation"] in ("derived_from", "quotes") and link["target"] in statements:
                dependents[link["target"]].add(sid)

    def closure(seeds):
        seen = set(seeds)
        stack = list(seeds)
        while stack:
            node = stack.pop()
            for dependent in dependents.get(node, ()):
                if dependent not in seen:
                    seen.add(dependent)
                    stack.append(dependent)
        return seen

    open_targets = set()
    refuted_targets = set()
    open_doubts = []
    refuted_attacks = []
    for doubt_id, doubt in doubts.items():
        target = doubt["payload"]["target"]
        target_proof = doubt["payload"].get("proof")
        outcomes = {item["outcome"] for item in resolutions_by_doubt.get(doubt_id, [])}
        if not outcomes or len(outcomes) > 1:
            open_targets.add(target)
            open_doubts.append((doubt_id, target, target_proof))
        elif "refuted" in outcomes:
            refuted_targets.add(target)
            refuted_attacks.append((doubt_id, target, target_proof))

    proof_ids = sorted(
        {pid for pids in valid_proofs.values() for pid in pids}
    )
    arguments = set(proof_ids)
    attacks = set()
    for doubt_id, target, target_proof in open_doubts:
        node = "doubt:" + doubt_id
        arguments.add(node)
        if target_proof is not None:
            if target_proof in proof_ids:
                attacks.add((node, target_proof))
        else:
            for proof_id in proof_ids:
                if target in proof_nodes.get(proof_id, frozenset()):
                    attacks.add((node, proof_id))
    for doubt_id, target, target_proof in refuted_attacks:
        node = "refute:" + doubt_id
        arguments.add(node)
        if target_proof is not None:
            if target_proof in proof_ids:
                attacks.add((node, target_proof))
        else:
            for proof_id in proof_ids:
                if target in proof_nodes.get(proof_id, frozenset()):
                    attacks.add((node, proof_id))

    contradiction_nodes = set()
    for sid, statement in statements.items():
        if not valid_proofs.get(sid):
            continue
        for link in statement["links"]:
            if link["relation"] != "contradicts":
                continue
            other = link["target"]
            if other not in statements or other == sid or not valid_proofs.get(other):
                continue
            if other in supersedes_links[sid] or sid in supersedes_links[other]:
                continue
            contradiction_nodes.add(sid)
            contradiction_nodes.add(other)
            group_a = [
                proof_id
                for proof_id in proof_ids
                if sid in proof_nodes.get(proof_id, frozenset())
            ]
            group_b = [
                proof_id
                for proof_id in proof_ids
                if other in proof_nodes.get(proof_id, frozenset())
            ]
            for proof_a in group_a:
                for proof_b in group_b:
                    attacks.add((proof_a, proof_b))
                    attacks.add((proof_b, proof_a))

    labels = gnosis_grounded.grounded_labelling(arguments, attacks)
    seeds = open_targets | refuted_targets | contradiction_nodes
    closure_all = closure(seeds)
    accepted_by_statement = {}
    for sid in statements:
        accepted_by_statement[sid] = [
            proof_id
            for proof_id in valid_proofs.get(sid, [])
            if labels.get(proof_id) == "in"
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
        valid = valid_proofs.get(sid, [])
        if valid:
            proof_handles[sid] = "proof:" + sorted(valid)[0]

    impact = {}
    for doubt_id, doubt in sorted(doubts.items()):
        if doubt_id in resolutions_by_doubt:
            outcomes = {item["outcome"] for item in resolutions_by_doubt[doubt_id]}
            if outcomes and len(outcomes) == 1:
                continue
        target = doubt["payload"]["target"]
        region = closure({target})
        impact[target] = {
            "red": sorted(
                node
                for node in region
                if states.get(node) in ("contested", "refuted")
            ),
            "yellow": sorted(region & affected_set),
        }
    return states, sorted(affected), proof_handles, impact


def verify_bundle(bundle, policy):
    """Verify a Bundle/1 object against a normalized policy and compute states."""
    _require(isinstance(bundle, dict), "bundle must be an object")
    _require(
        set(bundle.keys())
        == {"format", "spec", "vocab", "statements", "manifests", "objects", "events", "blobs"},
        "bundle keys",
    )
    _require(bundle["format"] == 1 and bundle["spec"] == "gnosis", "bundle header")
    blobs = _validate_blobs(bundle["blobs"])
    manifests = _validate_manifests(bundle["manifests"], blobs)
    objects, roots, proofs = _validate_objects(bundle["objects"], policy)
    vocab_ref = _validate_vocab_ref(bundle, objects)
    vocab_payload = None
    if vocab_ref is not None:
        vocab_payload = _resolve_vocab(vocab_ref, objects, policy)
    statements = _validate_statements(bundle["statements"], manifests, vocab_payload)
    statement_digests = {
        sid: gnosis.handle(gnosis.DOMAIN_STATEMENT, statement)
        for sid, statement in statements.items()
    }
    rules_map = _vocab_rules(vocab_payload)
    valid_proofs, proof_nodes = _validate_proofs(
        statements, statement_digests, roots, proofs, objects, manifests, policy, rules_map
    )
    events = _validate_events(
        bundle["events"], statements, statement_digests, policy, objects, rules_map
    )
    states, affected, proof_handles, impact = _compute_states(
        statements, valid_proofs, proof_nodes, events
    )
    return {
        "states": states,
        "affected": affected,
        "proofs": proof_handles,
        "impact": impact,
    }
