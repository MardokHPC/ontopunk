"""Read-only gnosis workspace tests: pages, manifests, .gnosis objects and events."""

from __future__ import annotations

import base64
import unittest

import support

from ontopunk.core import gnosis, gnosis_verify, gnosis_workspace, model

VECTORS = support.ROOT / "spec" / "vectors"


def read_vector(name):
    return gnosis_verify.parse_canonical((VECTORS / name).read_bytes())


def page_bytes(statement):
    lines = [
        "---",
        "title: " + statement["title"],
        "kind: " + statement["kind"],
        "id: " + statement["id"],
        "vocab: 1",
        "---",
    ]
    body = statement["body"]
    if statement["links"]:
        body += "\n## Links\n"
        for link in statement["links"]:
            line = "- %s %s" % (link["relation"], link["target"])
            if "note" in link:
                line += " | " + link["note"]
            body += line + "\n"
    return ("\n".join(lines) + "\n" + body).encode("utf-8")


def materialize(case, bundle):
    root = support.make_temp_dir(case)
    for statement in bundle["statements"].values():
        parts = statement["id"].split(":")
        domain, local = parts[2], parts[3]
        rel = "memory/%s/%s.md" % (domain, local)
        support.write_file(root, rel, page_bytes(statement))
        if statement["evidence"]:
            manifest = bundle["manifests"][statement["evidence"]]
            evidence_rel = "memory/%s/%s.evidence" % (domain, local)
            support.write_file(
                root,
                evidence_rel + "/manifest.json",
                gnosis.canonical_bytes(manifest),
            )
            for item in manifest["items"]:
                blob = bundle["blobs"]["sha256:" + item["sha256"]]
                raw = base64.b64decode(blob["data"])
                support.write_file(root, evidence_rel + "/" + item["file"], raw)
    for key, envelope in bundle["objects"].items():
        hexpart = key.split(":", 1)[1]
        rel = "memory/.gnosis/objects/sha256/%s/%s.json" % (hexpart[:2], hexpart)
        support.write_file(root, rel, gnosis.canonical_bytes(envelope))
    if bundle["events"]:
        data = b"".join(gnosis.canonical_bytes(event) for event in bundle["events"])
        support.write_file(root, "memory/.gnosis/events.jsonl", data)
    return root


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.policy = read_vector("policy.json")
        self.expected = read_vector("expected.json")["vectors"]

    def test_vectors_materialized_match_bundle_verifier(self):
        for name in ("a", "b", "c", "d", "e", "f"):
            with self.subTest(vector=name):
                bundle = read_vector(name + ".json")
                root = materialize(self, bundle)
                result = gnosis_workspace.verify_workspace(root, self.policy)
                want = self.expected[name]
                self.assertEqual(result["states"], want["states"])
                self.assertEqual(result["affected"], want["affected"])
                self.assertEqual(result["proofs"], want["proofs"])
                self.assertEqual(result["impact"], want["impact"])

    def test_workspace_loader_is_read_only_and_ignores_anchor_pages(self):
        bundle = read_vector("a.json")
        root = materialize(self, bundle)
        support.write_file(
            root,
            "memory/billing/refunds.md",
            "---\ntitle: Refunds\nowner: billing-team\nstatus: draft\nanchors: src/refunds.py\n---\n"
            "## Facts\n- Fact.\n",
        )
        support.write_file(
            root,
            "memory/billing/broken-anchor.md",
            "---\ntitle: Broken\ntitle: Again\nowner: team\nstatus: draft\nanchors:\n---\nbody\n",
        )
        before = support.snapshot_tree(root)
        loaded = gnosis_workspace.build_bundle(root, gnosis_verify.load_policy(self.policy))
        self.assertEqual(
            sorted(loaded["statements"]),
            ["kp:claim:vector-a:reproducible-build"],
        )
        result = gnosis_workspace.verify_workspace(root, self.policy)
        self.assertEqual(result["states"], self.expected["a"]["states"])
        self.assertEqual(support.snapshot_tree(root), before)

    def test_events_deduplicate_and_sort_on_load(self):
        bundle = read_vector("d.json")
        root = materialize(self, bundle)
        event_line = gnosis.canonical_bytes(bundle["events"][0])
        support.write_file(
            root,
            "memory/.gnosis/events.jsonl",
            event_line + event_line,
        )
        result = gnosis_workspace.verify_workspace(root, self.policy)
        self.assertEqual(result["states"], self.expected["d"]["states"])
        self.assertEqual(result["affected"], self.expected["d"]["affected"])
        self.assertEqual(result["impact"], self.expected["d"]["impact"])

    def test_missing_memory_is_cannot_judge(self):
        root = support.make_temp_dir(self)
        with self.assertRaises(model.OntoError):
            gnosis_workspace.verify_workspace(root, self.policy)

    def test_invalid_knowledge_page_rejected(self):
        root = support.make_temp_dir(self)
        support.write_file(
            root,
            "memory/demo/bad.md",
            "---\ntitle: Bad\nkind: claim\nid: not-a-kp-id\nvocab: 1\n---\nbody\n",
        )
        with self.assertRaises(gnosis.GnosisError):
            gnosis_workspace.verify_workspace(root, self.policy)

    def test_missing_evidence_file_rejected(self):
        root = support.make_temp_dir(self)
        support.write_file(
            root,
            "memory/demo/page.md",
            "---\ntitle: Page\nkind: claim\nid: kp:claim:demo:page\nvocab: 1\n---\nbody\n",
        )
        support.write_file(
            root,
            "memory/demo/page.evidence/manifest.json",
            gnosis.canonical_bytes(
                {
                    "format": 1,
                    "items": [
                        {
                            "name": "log",
                            "file": "log.txt",
                            "media": "text/plain",
                            "bytes": 1,
                            "sha256": "00" * 32,
                        }
                    ],
                    "annotations": [],
                }
            ),
        )
        with self.assertRaises(gnosis.GnosisError):
            gnosis_workspace.verify_workspace(root, self.policy)

    def test_page_links_round_trip_with_bundle_statement(self):
        bundle = read_vector("b.json")
        root = materialize(self, bundle)
        loaded = gnosis_workspace.build_bundle(root, gnosis_verify.load_policy(self.policy))
        self.assertEqual(loaded["statements"], bundle["statements"])
        self.assertEqual(loaded["manifests"], bundle["manifests"])
        self.assertEqual(loaded["events"], bundle["events"])


if __name__ == "__main__":
    unittest.main()
