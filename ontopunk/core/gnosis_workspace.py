"""Read-only gnosis workspace loader: pages, manifests and .gnosis objects into a bundle."""

from __future__ import annotations

import base64
import re
from pathlib import Path

from . import format, gnosis, gnosis_verify, model, store

SAFE_FILE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
HEX2 = re.compile(r"^[0-9a-f]{2}$")
EVENTS_DIR = (".gnosis", "events.jsonl")
OBJECTS_DIR = (".gnosis", "objects", "sha256")


def _read_bytes(path, rel):
    try:
        return path.read_bytes()
    except OSError as exc:
        raise model.OntoError(
            model.CATEGORY_CANNOT_JUDGE,
            "cannot read %s: %s" % (rel, exc.strerror or "I/O error"),
            model.EXIT_CANNOT_JUDGE,
        )


def _parse_links(rel, body):
    lines = body.split("\n")
    out = []
    links = []
    in_links = False
    for line in lines:
        if not in_links and line.rstrip() == "## Links":
            in_links = True
            continue
        if in_links:
            if line.startswith("## "):
                in_links = False
                out.append(line)
                continue
            if line.strip() == "":
                continue
            if not line.startswith("- "):
                raise gnosis.GnosisError("%s: invalid link line: %s" % (rel, line))
            content = line[2:]
            if " | " in content:
                target_part, note = content.split(" | ", 1)
            else:
                target_part, note = content, None
            relation, sep, target = target_part.partition(" ")
            if (
                not sep
                or relation not in gnosis.RELATIONS
                or not target
                or gnosis.KP_ID.match(target) is None
            ):
                raise gnosis.GnosisError("%s: invalid link line: %s" % (rel, line))
            link = {"relation": relation, "target": target}
            if note is not None:
                link["note"] = note
            links.append(link)
            continue
        out.append(line)
    links.sort(key=lambda item: (item["relation"], item["target"], item.get("note", "")))
    return "\n".join(out), links


def _read_manifest(evidence_dir, slug):
    manifest_path = evidence_dir / "manifest.json"
    rel_manifest = "memory/%s.evidence/manifest.json" % slug
    if not manifest_path.is_file():
        raise gnosis.GnosisError("%s: manifest.json missing" % rel_manifest)
    try:
        manifest = gnosis_verify.parse_canonical(_read_bytes(manifest_path, rel_manifest))
    except gnosis.GnosisError as exc:
        raise gnosis.GnosisError("%s: %s" % (rel_manifest, exc))
    if not isinstance(manifest, dict) or not isinstance(manifest.get("items"), list):
        raise gnosis.GnosisError("%s: manifest items missing" % rel_manifest)
    return manifest, rel_manifest


def _manifest_blobs(evidence_dir, manifest, rel_manifest):
    blobs = {}
    for item in manifest["items"]:
        if not isinstance(item, dict):
            raise gnosis.GnosisError("%s: invalid manifest item" % rel_manifest)
        file_name = item.get("file")
        if (
            not isinstance(file_name, str)
            or SAFE_FILE.match(file_name) is None
            or ".." in file_name
        ):
            raise gnosis.GnosisError("%s: unsafe evidence file" % rel_manifest)
        evidence_path = evidence_dir / file_name
        rel = "%s/%s" % (rel_manifest.rsplit("/", 1)[0], file_name)
        if not evidence_path.is_file():
            raise gnosis.GnosisError("%s: evidence file missing" % rel)
        data = _read_bytes(evidence_path, rel)
        sha = gnosis.raw_sha256(data)
        blobs["sha256:" + sha] = {
            "media": item.get("media", ""),
            "bytes": len(data),
            "data": base64.b64encode(data).decode("ascii"),
        }
    return blobs


def _load_page(root, rel, data):
    header = format.split_header(rel, data)
    raw = {key: value for key, value, _ in header["entries"]}
    if "kind" not in raw:
        return None
    if not header["ok"]:
        raise gnosis.GnosisError("%s: %s" % (rel, header["issues"][0].message))
    if header["issues"]:
        issue = header["issues"][0]
        raise gnosis.GnosisError("%s:%d: %s" % (rel, issue.line, issue.message))
    kind = raw["kind"]
    if kind not in gnosis.KINDS:
        raise gnosis.GnosisError("%s: invalid kind: %s" % (rel, kind))
    sid = raw.get("id", "")
    if gnosis.KP_ID.match(sid) is None:
        raise gnosis.GnosisError("%s: invalid id: %s" % (rel, sid))
    if sid.split(":")[1] != kind:
        raise gnosis.GnosisError("%s: id kind does not match header kind" % rel)
    if raw.get("vocab") != "1":
        raise gnosis.GnosisError("%s: knowledge page requires vocab: 1" % rel)
    title = raw.get("title", "")
    if not title:
        raise gnosis.GnosisError("%s: knowledge page requires title" % rel)
    try:
        body = header["body_bytes"].decode("utf-8")
    except UnicodeDecodeError:
        raise gnosis.GnosisError("%s: body is not UTF-8" % rel)
    body, links = _parse_links(rel, body)
    if not body:
        raise gnosis.GnosisError("%s: knowledge page body is empty" % rel)
    return {
        "id": sid,
        "kind": kind,
        "title": title,
        "body": body,
        "links": links,
        "evidence": None,
    }


def _load_objects(root):
    objects_root = root.joinpath("memory", *OBJECTS_DIR)
    objects = {}
    if not objects_root.is_dir():
        return objects
    for subdir in sorted(objects_root.iterdir()):
        if not subdir.is_dir() or HEX2.match(subdir.name) is None:
            continue
        for path in sorted(subdir.iterdir()):
            if not path.is_file() or not path.name.endswith(".json"):
                continue
            stem = path.name[:-5]
            if HEX64.match(stem) is None:
                continue
            rel = "memory/%s/%s/%s" % ("/".join(OBJECTS_DIR), subdir.name, path.name)
            try:
                envelope = gnosis_verify.parse_canonical(_read_bytes(path, rel))
            except gnosis.GnosisError as exc:
                raise gnosis.GnosisError("%s: %s" % (rel, exc))
            objects["sha256:" + stem] = envelope
    return objects


def _load_events(root):
    path = root.joinpath("memory", *EVENTS_DIR)
    if not path.is_file():
        return []
    data = _read_bytes(path, "memory/" + "/".join(EVENTS_DIR))
    if data and not data.endswith(b"\n"):
        raise gnosis.GnosisError("memory/.gnosis/events.jsonl: missing final LF")
    lines = data.split(b"\n")[:-1] if data else []
    seen = {}
    for number, line in enumerate(lines, 1):
        if not line:
            raise gnosis.GnosisError("memory/.gnosis/events.jsonl:%d: empty line" % number)
        try:
            envelope = gnosis_verify.parse_canonical(line + b"\n")
        except gnosis.GnosisError as exc:
            raise gnosis.GnosisError(
                "memory/.gnosis/events.jsonl:%d: %s" % (number, exc)
            )
        if not isinstance(envelope, dict) or not isinstance(envelope.get("payload"), dict):
            raise gnosis.GnosisError(
                "memory/.gnosis/events.jsonl:%d: invalid event envelope" % number
            )
        try:
            domain = gnosis.payload_domain(envelope["payload"])
        except gnosis.GnosisError as exc:
            raise gnosis.GnosisError(
                "memory/.gnosis/events.jsonl:%d: %s" % (number, exc)
            )
        digest = gnosis.handle(domain, envelope["payload"])
        if digest not in seen:
            seen[digest] = envelope
    return [seen[digest] for digest in sorted(seen)]


def _select_vocab(objects, policy):
    candidates = {}
    for key, envelope in objects.items():
        payload = envelope.get("payload") if isinstance(envelope, dict) else None
        if isinstance(payload, dict) and payload.get("type") == "vocab":
            candidates[key] = payload
    if policy is None:
        if not candidates:
            return None
        if len(candidates) != 1:
            raise gnosis.GnosisError("multiple vocabulary packages; pass a policy")
        digest, payload = next(iter(candidates.items()))
        if not isinstance(payload.get("name"), str) or not isinstance(payload.get("version"), int):
            raise gnosis.GnosisError("invalid vocabulary package")
        return {"name": payload["name"], "version": payload["version"], "digest": digest}
    trusted = policy.get("vocab", [])
    for entry in trusted:
        digest = entry["digest"]
        if digest in candidates:
            payload = candidates[digest]
            if payload.get("name") == entry["name"] and payload.get("version") == entry["version"]:
                return {"name": payload["name"], "version": payload["version"], "digest": digest}
    if trusted:
        raise gnosis.GnosisError("vocabulary package missing for policy")
    return None


def build_bundle(root, policy=None):
    """Read a workspace into a Canon/gnosis Bundle/1 dictionary (read-only)."""
    root_path = store.require_project(root)
    memory_dir = root_path / "memory"
    statements = {}
    manifests = {}
    blobs = {}
    try:
        domains = sorted(
            child
            for child in memory_dir.iterdir()
            if child.is_dir() and model.is_valid_name(child.name)
        )
    except OSError as exc:
        raise model.OntoError(
            model.CATEGORY_CANNOT_JUDGE,
            "cannot read memory/: %s" % (exc.strerror or "I/O error"),
            model.EXIT_CANNOT_JUDGE,
        )
    for domain_dir in domains:
        domain = domain_dir.name
        for path in sorted(domain_dir.iterdir()):
            if not path.is_file() or not path.name.endswith(".md"):
                continue
            slug = path.name[:-3]
            if slug.startswith("_") or model.is_valid_name(slug) is False:
                continue
            rel = "memory/%s/%s.md" % (domain, slug)
            statement = _load_page(root_path, rel, _read_bytes(path, rel))
            if statement is None:
                continue
            if statement["id"] in statements:
                raise gnosis.GnosisError("%s: duplicate statement id: %s" % (rel, statement["id"]))
            evidence_dir = domain_dir / (slug + ".evidence")
            if evidence_dir.is_dir():
                manifest, rel_manifest = _read_manifest(evidence_dir, domain + "/" + slug)
                manifest_digest = gnosis.handle(gnosis.DOMAIN_MANIFEST, manifest)
                manifests[manifest_digest] = manifest
                blobs.update(_manifest_blobs(evidence_dir, manifest, rel_manifest))
                statement["evidence"] = manifest_digest
            statements[statement["id"]] = statement
    objects = _load_objects(root_path)
    events = _load_events(root_path)
    vocab = _select_vocab(objects, policy)
    return {
        "format": 1,
        "spec": "gnosis",
        "vocab": vocab,
        "statements": statements,
        "manifests": manifests,
        "objects": objects,
        "events": events,
        "blobs": blobs,
    }


def verify_workspace(root, policy):
    """Build and verify a workspace bundle against a raw or normalized policy."""
    normalized = gnosis_verify.load_policy(policy) if "format" in policy else policy
    bundle = build_bundle(root, normalized)
    return gnosis_verify.verify_bundle(bundle, normalized)
