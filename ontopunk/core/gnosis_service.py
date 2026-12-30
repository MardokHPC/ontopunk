"""Read-only gnosis state and signed human event commands (doubt/resolve)."""

from __future__ import annotations

from . import gnosis, gnosis_keys, gnosis_verify, gnosis_workspace, gnosis_write, model, store


def _violation(exc):
    return model.OntoError(
        model.CATEGORY_VIOLATION, str(exc), model.EXIT_VIOLATION
    )


def _cannot_judge(message):
    return model.OntoError(
        model.CATEGORY_CANNOT_JUDGE, message, model.EXIT_CANNOT_JUDGE
    )


def _local_policy(root_path, env):
    entries = []
    for meta in gnosis_keys.list_keys(env):
        entries.append(
            {
                "key": meta["fingerprint"],
                "public_key": meta["public_key"],
                "roles": [meta["role"]],
            }
        )
    if not entries:
        raise _cannot_judge("no gnosis keys found")
    raw = {"format": 1, "spec": "gnosis", "keys": entries, "vocab": []}
    policy = gnosis_verify.load_policy(raw)
    objects = gnosis_workspace._load_objects(root_path)
    vocab = []
    for digest, envelope in sorted(objects.items()):
        payload = envelope.get("payload") if isinstance(envelope, dict) else None
        if not isinstance(payload, dict) or payload.get("type") != "vocab":
            continue
        try:
            gnosis_verify._verify_envelope(envelope, "kp:vocab", policy, role="vocab")
        except gnosis.GnosisError:
            continue
        name = payload.get("name")
        version = payload.get("version")
        if isinstance(name, str) and isinstance(version, int) and not isinstance(version, bool):
            vocab.append({"name": name, "version": version, "digest": digest})
    raw["vocab"] = vocab
    return gnosis_verify.load_policy(raw)


def _prepare(root, env):
    root_path = store.require_project(root)
    policy = _local_policy(root_path, env)
    try:
        bundle = gnosis_workspace.build_bundle(root_path, policy)
    except gnosis.GnosisError as exc:
        raise _violation(exc)
    return root_path, policy, bundle


def state(root, env=None):
    """Verify the workspace with the local key policy and return computed states."""
    root_path = store.require_project(root)
    policy = _local_policy(root_path, env)
    try:
        return gnosis_workspace.verify_workspace(root_path, policy)
    except gnosis.GnosisError as exc:
        raise _violation(exc)


def keys(env=None):
    """List public metadata for local gnosis keys (never seeds)."""
    return [
        {
            "role": meta["role"],
            "label": meta["label"],
            "fingerprint": meta["fingerprint"],
            "public_key": meta["public_key"],
        }
        for meta in gnosis_keys.list_keys(env)
    ]


def graph(root, env=None):
    """Return statement nodes, relation edges and doubt impact for the workspace."""
    root_path, policy, bundle = _prepare(root, env)
    try:
        result = gnosis_verify.verify_bundle(bundle, policy)
    except gnosis.GnosisError as exc:
        raise _violation(exc)
    states = result["states"]
    affected = set(result["affected"])
    proofs = result["proofs"]
    nodes = []
    for sid in sorted(bundle["statements"]):
        statement = bundle["statements"][sid]
        parts = sid.split(":")
        nodes.append(
            {
                "id": sid,
                "kind": statement["kind"],
                "title": statement["title"],
                "domain": parts[2],
                "local": parts[3],
                "state": states[sid],
                "affected": sid in affected,
                "proof": proofs.get(sid),
                "evidence": statement["evidence"],
            }
        )
    edges = []
    seen = set()
    for sid in sorted(bundle["statements"]):
        for link in bundle["statements"][sid]["links"]:
            note = link.get("note")
            key = (sid, link["relation"], link["target"], note or "")
            if key in seen:
                continue
            seen.add(key)
            edges.append(
                {
                    "id": "edge:%04d:%s:%s:%s"
                    % (len(edges), sid, link["relation"], link["target"]),
                    "source": sid,
                    "target": link["target"],
                    "relation": link["relation"],
                    "note": note,
                }
            )
    return {"nodes": nodes, "edges": edges, "impact": result["impact"]}


def inbox(root, env=None):
    """Return gnosis attention sections (contested/refuted/affected/proposed) and counts."""
    result = state(root, env=env)
    sections = {"contested": [], "refuted": [], "affected": [], "proposed": []}
    affected = set(result["affected"])
    for sid, value in sorted(result["states"].items()):
        if value in ("contested", "refuted", "proposed"):
            sections[value].append(sid)
        elif sid in affected:
            sections["affected"].append(sid)
    counts = {key: len(items) for key, items in sections.items()}
    counts["total"] = sum(counts.values())
    return {"counts": counts, "sections": sections}


def _human_seed(actor, env):
    record = gnosis_keys.load_key(actor, env)
    if record["role"] != "human":
        raise model.OntoError(
            model.CATEGORY_VIOLATION,
            "actor key is not a human key",
            model.EXIT_VIOLATION,
        )
    return record["seed"]


def _append_validated(root_path, bundle, policy, envelope):
    payload = envelope["payload"]
    domain = gnosis.payload_domain(payload)
    event_id = gnosis.handle(domain, payload)
    existing = {
        gnosis.handle(gnosis.payload_domain(event["payload"]), event["payload"])
        for event in bundle["events"]
    }
    if event_id in existing:
        return {"event": event_id, "created": False}
    trial = dict(bundle)
    events = list(bundle["events"]) + [envelope]
    events.sort(
        key=lambda item: gnosis.handle(
            gnosis.payload_domain(item["payload"]), item["payload"]
        )
    )
    trial["events"] = events
    try:
        gnosis_verify.verify_bundle(trial, policy)
    except gnosis.GnosisError as exc:
        raise _violation(exc)
    return gnosis_write.append_event(root_path, envelope)


def _event_id(payload):
    return gnosis.handle(gnosis.payload_domain(payload), payload)


def _doubt_closed(event_id, events):
    outcomes = {
        event["payload"]["outcome"]
        for event in events
        if event["payload"].get("type") == "resolution"
        and event["payload"].get("doubt") == event_id
    }
    return len(outcomes) == 1


def doubt(root, target, actor, reason=None, proof=None, env=None):
    """Append a signed human doubt (optionally an undercut of a defeasible proof)."""
    root_path, policy, bundle = _prepare(root, env)
    if target not in bundle["statements"]:
        raise _cannot_judge("unknown statement: %s" % target)
    seed = _human_seed(actor, env)
    base_payload = {
        "type": "doubt",
        "format": 1,
        "actor": actor,
        "target": target,
        "target_digest": gnosis.handle(
            gnosis.DOMAIN_STATEMENT, bundle["statements"][target]
        ),
    }
    if reason is not None:
        if not isinstance(reason, str):
            raise _violation("doubt reason must be a string")
        base_payload["reason"] = reason
    if proof is not None:
        if not isinstance(proof, str) or gnosis.HANDLE.match(proof) is None:
            raise _violation("undercut proof handle is invalid")
        base_payload["proof"] = proof
    existing = {_event_id(event["payload"]) for event in bundle["events"]}
    payload = dict(base_payload)
    nonce = 2
    while _event_id(payload) in existing and _doubt_closed(_event_id(payload), bundle["events"]):
        if nonce > 1000000:
            raise _violation("too many doubt rounds")
        payload = dict(base_payload)
        payload["nonce"] = nonce
        nonce += 1
    envelope = gnosis_write.sign_envelope(payload, seed)
    result = _append_validated(root_path, bundle, policy, envelope)
    return dict(result, type="doubt", target=target)


def resolve(
    root,
    doubt_id,
    actor,
    outcome,
    basis,
    evidence=None,
    note=None,
    env=None,
):
    """Append a signed human resolution node closing a doubt."""
    root_path, policy, bundle = _prepare(root, env)
    doubt_payload = None
    for event in bundle["events"]:
        payload = event["payload"]
        if (
            gnosis.handle(gnosis.payload_domain(payload), payload) == doubt_id
            and payload.get("type") == "doubt"
        ):
            doubt_payload = payload
            break
    if doubt_payload is None:
        raise _cannot_judge("unknown doubt: %s" % doubt_id)
    seed = _human_seed(actor, env)
    payload = {
        "type": "resolution",
        "format": 1,
        "actor": actor,
        "doubt": doubt_id,
        "target": doubt_payload["target"],
        "outcome": outcome,
        "basis": basis,
    }
    if evidence is not None:
        payload["evidence"] = evidence
    if note is not None:
        if not isinstance(note, str):
            raise _violation("resolution note must be a string")
        payload["note"] = note
    envelope = gnosis_write.sign_envelope(payload, seed)
    result = _append_validated(root_path, bundle, policy, envelope)
    return dict(result, type="resolution", target=doubt_payload["target"])
