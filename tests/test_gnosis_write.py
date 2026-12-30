"""gnosis write helper tests: signed objects, additive signatures and event log."""

from __future__ import annotations

import base64
import hashlib
import unittest
from pathlib import Path

import support

from ontopunk.core import (
    ed25519,
    gnosis,
    gnosis_verify,
    gnosis_workspace,
    gnosis_write,
    model,
    service,
)

SEED_A = bytes.fromhex(
    "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60"
)
SEED_B = bytes.fromhex(
    "4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb"
)


class WriteTests(unittest.TestCase):
    def make_repo(self):
        return support.make_temp_repo(
            self, {"memory/README.md": "# memory\n"}
        )

    def artifact_payload(self):
        return {
            "type": "root",
            "format": 1,
            "root": "artifact",
            "name": "input",
            "file": "input.txt",
            "media": "text/plain",
            "bytes": 1,
            "sha256": "00" * 32,
        }

    def test_signed_object_path_and_additive_signatures(self):
        root = self.make_repo()
        payload = self.artifact_payload()
        meta = gnosis_write.write_signed_object(root, payload, SEED_A)
        digest = gnosis.handle("kp:root:artifact", payload)
        self.assertEqual(meta["object"], digest)
        self.assertTrue(meta["created"])
        hexpart = digest.split(":", 1)[1]
        path = (
            Path(root)
            / "memory"
            / ".gnosis"
            / "objects"
            / "sha256"
            / hexpart[:2]
            / (hexpart + ".json")
        )
        self.assertTrue(path.is_file())
        raw = path.read_bytes()
        envelope = gnosis_verify.parse_canonical(raw)
        self.assertEqual(len(envelope["signatures"]), 1)
        signature = envelope["signatures"][0]
        self.assertEqual(signature["key"], gnosis.key_fingerprint(ed25519.public_key(SEED_A)))
        self.assertTrue(
            ed25519.verify(
                ed25519.public_key(SEED_A),
                gnosis.signature_message("kp:root:artifact", payload),
                bytes.fromhex(signature["sig"]),
            )
        )
        again = gnosis_write.write_signed_object(root, payload, SEED_A)
        self.assertFalse(again["created"])
        self.assertEqual(path.read_bytes(), raw)
        second = gnosis_write.write_signed_object(root, payload, SEED_B)
        self.assertFalse(second["created"])
        merged = gnosis_verify.parse_canonical(path.read_bytes())
        self.assertEqual(len(merged["signatures"]), 2)
        keys = [item["key"] for item in merged["signatures"]]
        self.assertEqual(keys, sorted(keys))
        bundle = gnosis_workspace.build_bundle(root)
        self.assertIn(digest, bundle["objects"])
        self.assertEqual(len(bundle["objects"][digest]["signatures"]), 2)

    def test_unsigned_proof_object(self):
        root = self.make_repo()
        payload = {
            "type": "proof",
            "format": 1,
            "subject": "kp:claim:demo:x",
            "subject_digest": "sha256:" + "00" * 32,
            "rule": "root",
            "root": "sha256:" + "11" * 32,
            "root_kind": "artifact",
        }
        result = gnosis_write.write_unsigned_object(root, payload)
        digest = gnosis.handle("kp:proof", payload)
        self.assertEqual(result["object"], digest)
        path = (
            Path(root)
            / "memory"
            / ".gnosis"
            / "objects"
            / "sha256"
            / digest.split(":", 1)[1][:2]
            / (digest.split(":", 1)[1] + ".json")
        )
        envelope = gnosis_verify.parse_canonical(path.read_bytes())
        self.assertEqual(envelope["payload"], payload)
        self.assertEqual(envelope["signatures"], [])

    def test_append_event_dedupes_and_preserves_order_on_load(self):
        root = self.make_repo()
        actor = gnosis.key_fingerprint(ed25519.public_key(SEED_A))
        first = {
            "type": "seal",
            "format": 1,
            "actor": actor,
            "object": "sha256:" + "11" * 32,
            "object_type": "proof",
        }
        second = dict(first)
        second["object"] = "sha256:" + "22" * 32
        result = gnosis_write.append_signed_event(root, first, SEED_A)
        self.assertTrue(result["created"])
        duplicate = gnosis_write.append_signed_event(root, first, SEED_A)
        self.assertFalse(duplicate["created"])
        result_two = gnosis_write.append_signed_event(root, second, SEED_A)
        self.assertTrue(result_two["created"])
        path = Path(root) / "memory" / ".gnosis" / "events.jsonl"
        lines = path.read_bytes().split(b"\n")
        self.assertEqual(lines[-1], b"")
        self.assertEqual(len(lines), 3)
        bundle = gnosis_workspace.build_bundle(root)
        ids = [
            gnosis.handle(gnosis.payload_domain(event["payload"]), event["payload"])
            for event in bundle["events"]
        ]
        self.assertEqual(ids, sorted(ids))
        self.assertEqual(len(ids), 2)

    def test_write_knowledge_page_with_evidence_roundtrip(self):
        root = self.make_repo()
        raw = b"exit=0\nartifact=gnosis-demo\n"
        sha = hashlib.sha256(raw).hexdigest()
        manifest = {
            "format": 1,
            "items": [
                {
                    "name": "build-log",
                    "file": "build-log.txt",
                    "media": "text/plain",
                    "bytes": len(raw),
                    "sha256": sha,
                }
            ],
            "annotations": [
                {
                    "id": "an-1",
                    "evidence": "build-log",
                    "motivation": "commenting",
                    "selector": {"type": "TextQuoteSelector", "exact": "exit=0"},
                    "text": "The command exited zero.",
                }
            ],
        }
        statement = {
            "id": "kp:claim:demo:cited",
            "kind": "claim",
            "title": "The cited log shows a zero exit",
            "body": "The annotation quotes exit=0.",
            "links": [],
            "evidence": None,
        }
        result = gnosis_write.write_knowledge_page(
            root, statement, manifest=manifest, files={"build-log.txt": raw}
        )
        self.assertEqual(result["manifest"], gnosis.handle("kp:manifest", manifest))
        self.assertEqual(result["statement"]["evidence"], result["manifest"])
        page_path = Path(root) / "memory" / "demo" / "cited.md"
        self.assertTrue(page_path.is_file())
        evidence_dir = Path(root) / "memory" / "demo" / "cited.evidence"
        self.assertTrue((evidence_dir / "manifest.json").is_file())
        self.assertEqual((evidence_dir / "build-log.txt").read_bytes(), raw)
        self.assertEqual(
            (evidence_dir / "manifest.json").read_bytes(),
            gnosis.canonical_bytes(manifest),
        )
        bundle = gnosis_workspace.build_bundle(root)
        self.assertEqual(
            sorted(bundle["statements"]), ["kp:claim:demo:cited"]
        )
        self.assertEqual(bundle["statements"]["kp:claim:demo:cited"], result["statement"])
        self.assertIn(result["manifest"], bundle["manifests"])
        self.assertIn("sha256:" + sha, bundle["blobs"])

    def test_write_page_links_roundtrip_and_anchor_untouched(self):
        root = self.make_repo()
        anchor = "---\ntitle: Anchor\nowner: team\nstatus: draft\nanchors:\n---\nbody\n"
        support.write_file(root, "memory/ops/anchor.md", anchor)
        base = {
            "id": "kp:claim:demo:base",
            "kind": "claim",
            "title": "Base",
            "body": "Base claim.",
            "links": [],
            "evidence": None,
        }
        gnosis_write.write_knowledge_page(root, base)
        linked = {
            "id": "kp:claim:demo:linked",
            "kind": "claim",
            "title": "Linked",
            "body": "Linked claim.",
            "links": [{"relation": "derived_from", "target": "kp:claim:demo:base"}],
            "evidence": None,
        }
        gnosis_write.write_knowledge_page(root, linked)
        self.assertEqual(
            (Path(root) / "memory" / "ops" / "anchor.md").read_text(encoding="utf-8"),
            anchor,
        )
        bundle = gnosis_workspace.build_bundle(root)
        self.assertEqual(bundle["statements"]["kp:claim:demo:base"], base)
        self.assertEqual(bundle["statements"]["kp:claim:demo:linked"], linked)

    def test_write_page_validation_and_replace(self):
        root = self.make_repo()
        statement = {
            "id": "kp:claim:demo:page",
            "kind": "claim",
            "title": "Page",
            "body": "Body.",
            "links": [],
            "evidence": None,
        }
        gnosis_write.write_knowledge_page(root, statement)
        with self.assertRaises(gnosis.GnosisError):
            gnosis_write.write_knowledge_page(root, statement)
        changed = dict(statement)
        changed["title"] = "Page two"
        result = gnosis_write.write_knowledge_page(root, changed, replace=True)
        self.assertEqual(result["statement"]["title"], "Page two")
        bad = dict(statement)
        bad["id"] = "not-a-kp-id"
        with self.assertRaises(gnosis.GnosisError):
            gnosis_write.write_knowledge_page(root, bad, replace=True)
        bad_body = dict(statement)
        bad_body["body"] = "Body.\n## Links\n- derived_from kp:claim:demo:x"
        with self.assertRaises(gnosis.GnosisError):
            gnosis_write.write_knowledge_page(root, bad_body, replace=True)
        manifest = {
            "format": 1,
            "items": [
                {
                    "name": "x",
                    "file": "x.md",
                    "media": "text/plain",
                    "bytes": 1,
                    "sha256": hashlib.sha256(b"x").hexdigest(),
                }
            ],
            "annotations": [],
        }
        with self.assertRaises(gnosis.GnosisError):
            gnosis_write.write_knowledge_page(
                root, statement, manifest=manifest, files={"x.md": b"x"}, replace=True
            )

    def test_knowledge_pages_stay_out_of_anchor_page_views(self):
        root = self.make_repo()
        statement = {
            "id": "kp:claim:demo:cited",
            "kind": "claim",
            "title": "Cited",
            "body": "Cited body.",
            "links": [],
            "evidence": None,
        }
        gnosis_write.write_knowledge_page(root, statement)
        checked = service.check(root)
        self.assertTrue(checked["ok"])
        self.assertEqual(checked["lint"], [])
        self.assertEqual(service.inbox(root)["counts"]["total"], 0)
        self.assertEqual(service.review(root)["counts"]["pages"], 0)
        with self.assertRaises(model.OntoError) as raised:
            service.page_detail(root, "demo/cited")
        self.assertEqual(raised.exception.message, "unknown page: demo/cited")
        self.assertEqual(raised.exception.exit_code, 2)

    def test_unknown_event_type_and_broken_log_rejected(self):
        root = self.make_repo()
        with self.assertRaises(gnosis.GnosisError):
            gnosis_write.append_signed_event(
                root, {"type": "nope", "format": 1}, SEED_A
            )
        path = Path(root) / "memory" / ".gnosis" / "events.jsonl"
        support.write_file(root, "memory/.gnosis/events.jsonl", "{}\n")
        with self.assertRaises(gnosis.GnosisError):
            gnosis_write.append_signed_event(
                root,
                {
                    "type": "seal",
                    "format": 1,
                    "actor": "sha256:" + "00" * 32,
                    "object": "sha256:" + "11" * 32,
                    "object_type": "proof",
                },
                SEED_A,
            )


if __name__ == "__main__":
    unittest.main()
