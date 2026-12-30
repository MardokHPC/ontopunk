"""gnosis write helper tests: signed objects, additive signatures and event log."""

from __future__ import annotations

import unittest
from pathlib import Path

import support

from ontopunk.core import ed25519, gnosis, gnosis_verify, gnosis_workspace, gnosis_write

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
