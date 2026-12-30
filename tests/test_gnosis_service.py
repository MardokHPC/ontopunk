"""gnosis service tests: local policy, state, doubt and resolution events."""

from __future__ import annotations

import hashlib
import unittest
from pathlib import Path

import support

from ontopunk.core import (
    gnosis,
    gnosis_keys,
    gnosis_service,
    gnosis_workspace,
    gnosis_write,
    model,
)


def seed(label):
    return hashlib.sha256(("gnosis service test: " + label).encode("ascii")).digest()


class ServiceTests(unittest.TestCase):
    def make_env(self):
        return {"ONTOPUNK_CONFIG_DIR": support.make_temp_dir(self)}

    def make_workspace(self, env):
        root = support.make_temp_repo(self, {"memory/README.md": "# memory\n"})
        sealer = gnosis_keys.create_key("sealer", "test sealer", seed=seed("sealer"), env=env)
        human = gnosis_keys.create_key("human", "test human", seed=seed("human"), env=env)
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
            "annotations": [],
        }
        statement = {
            "id": "kp:claim:demo:cited",
            "kind": "claim",
            "title": "Cited claim",
            "body": "The cited log supports the claim.",
            "links": [],
            "evidence": None,
        }
        written = gnosis_write.write_knowledge_page(
            root, statement, manifest=manifest, files={"build-log.txt": raw}
        )
        record = written["statement"]
        root_payload = {
            "type": "root",
            "format": 1,
            "root": "artifact",
            "name": "build-log",
            "file": "build-log.txt",
            "media": "text/plain",
            "bytes": len(raw),
            "sha256": sha,
        }
        root_id = gnosis_write.write_signed_object(
            root, root_payload, seed("sealer")
        )["object"]
        proof_payload = {
            "type": "proof",
            "format": 1,
            "subject": record["id"],
            "subject_digest": gnosis.handle(gnosis.DOMAIN_STATEMENT, record),
            "rule": "root",
            "root": root_id,
            "root_kind": "artifact",
        }
        gnosis_write.write_unsigned_object(root, proof_payload)
        return root, sealer, human

    def test_state_doubt_resolve(self):
        env = self.make_env()
        root, sealer, human = self.make_workspace(env)
        state = gnosis_service.state(root, env=env)
        self.assertEqual(state["states"], {"kp:claim:demo:cited": "justified"})
        self.assertEqual(state["affected"], [])
        event = gnosis_service.doubt(
            root,
            "kp:claim:demo:cited",
            human["fingerprint"],
            reason="Check the cited log.",
            env=env,
        )
        self.assertTrue(event["created"])
        duplicate = gnosis_service.doubt(
            root,
            "kp:claim:demo:cited",
            human["fingerprint"],
            reason="Check the cited log.",
            env=env,
        )
        self.assertFalse(duplicate["created"])
        state = gnosis_service.state(root, env=env)
        self.assertEqual(state["states"], {"kp:claim:demo:cited": "contested"})
        resolved = gnosis_service.resolve(
            root,
            event["event"],
            human["fingerprint"],
            "cleared",
            "decision",
            note="Reviewed.",
            env=env,
        )
        self.assertTrue(resolved["created"])
        state = gnosis_service.state(root, env=env)
        self.assertEqual(state["states"], {"kp:claim:demo:cited": "justified"})
        lines = (
            Path(root) / "memory" / ".gnosis" / "events.jsonl"
        ).read_bytes().splitlines()
        self.assertEqual(len(lines), 2)

    def test_doubt_again_after_resolution_reopens_the_node(self):
        env = self.make_env()
        root, _sealer, human = self.make_workspace(env)
        first = gnosis_service.doubt(
            root, "kp:claim:demo:cited", human["fingerprint"], env=env
        )
        self.assertTrue(first["created"])
        gnosis_service.resolve(
            root,
            first["event"],
            human["fingerprint"],
            "cleared",
            "decision",
            env=env,
        )
        self.assertEqual(
            gnosis_service.state(root, env=env)["states"]["kp:claim:demo:cited"],
            "justified",
        )
        again = gnosis_service.doubt(
            root, "kp:claim:demo:cited", human["fingerprint"], env=env
        )
        self.assertTrue(again["created"])
        self.assertNotEqual(again["event"], first["event"])
        self.assertEqual(
            gnosis_service.state(root, env=env)["states"]["kp:claim:demo:cited"],
            "contested",
        )
        duplicate = gnosis_service.doubt(
            root, "kp:claim:demo:cited", human["fingerprint"], env=env
        )
        self.assertFalse(duplicate["created"])
        self.assertEqual(duplicate["event"], again["event"])
        lines = (
            Path(root) / "memory" / ".gnosis" / "events.jsonl"
        ).read_bytes().splitlines()
        self.assertEqual(len(lines), 3)
        events = [
            __import__("json").loads(line)["payload"] for line in lines
        ]
        self.assertEqual(
            [event.get("nonce") for event in events if event["type"] == "doubt"],
            [None, 2],
        )

    def test_invalid_events_rejected_without_writes(self):
        env = self.make_env()
        root, sealer, human = self.make_workspace(env)
        other = gnosis_keys.create_key(
            "human", "other human", seed=seed("other"), env=env
        )
        events_path = Path(root) / "memory" / ".gnosis" / "events.jsonl"
        with self.assertRaises(model.OntoError) as ctx:
            gnosis_service.doubt(
                root, "kp:claim:demo:missing", human["fingerprint"], env=env
            )
        self.assertEqual(ctx.exception.exit_code, 2)
        with self.assertRaises(model.OntoError) as ctx:
            gnosis_service.doubt(
                root, "kp:claim:demo:cited", sealer["fingerprint"], env=env
            )
        self.assertEqual(ctx.exception.exit_code, 1)
        with self.assertRaises(model.OntoError) as ctx:
            gnosis_service.doubt(
                root,
                "kp:claim:demo:cited",
                human["fingerprint"],
                proof="sha256:" + "00" * 32,
                env=env,
            )
        self.assertEqual(ctx.exception.exit_code, 1)
        self.assertFalse(events_path.exists())
        first = gnosis_service.doubt(
            root, "kp:claim:demo:cited", human["fingerprint"], env=env
        )
        before = events_path.read_bytes()
        with self.assertRaises(model.OntoError) as ctx:
            gnosis_service.resolve(
                root,
                first["event"],
                other["fingerprint"],
                "withdrawn",
                "withdrawal",
                env=env,
            )
        self.assertEqual(ctx.exception.exit_code, 1)
        self.assertEqual(events_path.read_bytes(), before)
        with self.assertRaises(model.OntoError) as ctx:
            gnosis_service.resolve(
                root,
                "sha256:" + "11" * 32,
                human["fingerprint"],
                "cleared",
                "decision",
                env=env,
            )
        self.assertEqual(ctx.exception.exit_code, 2)

    def test_graph_nodes_edges_impact_and_keys(self):
        env = self.make_env()
        root, _sealer, human = self.make_workspace(env)
        bundle = gnosis_workspace.build_bundle(root)
        cited = bundle["statements"]["kp:claim:demo:cited"]
        cited_proof = gnosis_service.state(root, env=env)["proofs"]["kp:claim:demo:cited"]
        derived = {
            "id": "kp:claim:demo:derived",
            "kind": "claim",
            "title": "Derived claim",
            "body": "Derived from the cited claim.",
            "links": [{"relation": "derived_from", "target": "kp:claim:demo:cited"}],
            "evidence": None,
        }
        record = gnosis_write.write_knowledge_page(root, derived)["statement"]
        proof_payload = {
            "type": "proof",
            "format": 1,
            "subject": record["id"],
            "subject_digest": gnosis.handle(gnosis.DOMAIN_STATEMENT, record),
            "rule": "derived",
            "relation": "derived_from",
            "premises": [
                {
                    "subject": "kp:claim:demo:cited",
                    "subject_digest": gnosis.handle(gnosis.DOMAIN_STATEMENT, cited),
                    "proof": cited_proof[len("proof:"):],
                }
            ],
        }
        gnosis_write.write_unsigned_object(root, proof_payload)
        graph = gnosis_service.graph(root, env=env)
        self.assertEqual(
            [node["id"] for node in graph["nodes"]],
            ["kp:claim:demo:cited", "kp:claim:demo:derived"],
        )
        by_id = {node["id"]: node for node in graph["nodes"]}
        self.assertEqual(by_id["kp:claim:demo:derived"]["state"], "justified")
        self.assertFalse(by_id["kp:claim:demo:derived"]["affected"])
        self.assertTrue(by_id["kp:claim:demo:derived"]["proof"].startswith("proof:sha256:"))
        self.assertIsNone(by_id["kp:claim:demo:derived"]["evidence"])
        self.assertIsNotNone(by_id["kp:claim:demo:cited"]["evidence"])
        self.assertEqual(len(graph["edges"]), 1)
        edge = graph["edges"][0]
        self.assertEqual(edge["source"], "kp:claim:demo:derived")
        self.assertEqual(edge["target"], "kp:claim:demo:cited")
        self.assertEqual(edge["relation"], "derived_from")
        self.assertIsNone(edge["note"])
        self.assertEqual(graph["impact"], {})
        doubt = gnosis_service.doubt(
            root, "kp:claim:demo:cited", human["fingerprint"], env=env
        )
        after = gnosis_service.graph(root, env=env)
        after_by_id = {node["id"]: node for node in after["nodes"]}
        self.assertEqual(after_by_id["kp:claim:demo:cited"]["state"], "contested")
        self.assertEqual(after_by_id["kp:claim:demo:derived"]["state"], "contested")
        self.assertIn("kp:claim:demo:cited", after["impact"])
        self.assertEqual(
            after["impact"]["kp:claim:demo:cited"]["red"],
            ["kp:claim:demo:cited", "kp:claim:demo:derived"],
        )
        self.assertTrue(doubt["event"].startswith("sha256:"))
        keys = gnosis_service.keys(env=env)
        self.assertEqual(
            {(key["role"], key["label"]) for key in keys},
            {("sealer", "test sealer"), ("human", "test human")},
        )
        for key in keys:
            self.assertEqual(set(key), {"role", "label", "fingerprint", "public_key"})
            self.assertEqual(len(key["public_key"]), 64)

    def test_cli_knowledge_graph_and_keys(self):
        env = self.make_env()
        root, _sealer, human = self.make_workspace(env)
        cli_env = {"ONTOPUNK_CONFIG_DIR": env["ONTOPUNK_CONFIG_DIR"]}
        graph = support.run_cli(["knowledge", "graph", "--json"], root, env=cli_env)
        self.assertEqual(graph.code, 0, graph.err)
        payload = __import__("json").loads(graph.out)
        self.assertEqual(payload["schema"], "ontopunk.knowledge_graph/1")
        self.assertEqual(len(payload["nodes"]), 1)
        self.assertEqual(payload["nodes"][0]["state"], "justified")
        keys = support.run_cli(["knowledge", "keys", "--json"], root, env=cli_env)
        self.assertEqual(keys.code, 0, keys.err)
        key_payload = __import__("json").loads(keys.out)
        self.assertEqual(key_payload["schema"], "ontopunk.knowledge_keys/1")
        fingerprints = {key["fingerprint"] for key in key_payload["keys"]}
        self.assertIn(human["fingerprint"], fingerprints)
        for key in key_payload["keys"]:
            self.assertNotIn("seed", key)

    def test_cli_knowledge_state_doubt_resolve(self):
        env = self.make_env()
        root, _sealer, human = self.make_workspace(env)
        cli_env = {"ONTOPUNK_CONFIG_DIR": env["ONTOPUNK_CONFIG_DIR"]}
        result = support.run_cli(["knowledge", "state", "--json"], root, env=cli_env)
        self.assertEqual(result.code, 0, result.err)
        payload = __import__("json").loads(result.out)
        self.assertEqual(payload["schema"], "ontopunk.knowledge_state/1")
        self.assertEqual(payload["states"], {"kp:claim:demo:cited": "justified"})
        doubt = support.run_cli(
            [
                "knowledge",
                "doubt",
                "kp:claim:demo:cited",
                "--actor",
                human["fingerprint"],
                "--reason",
                "Check from CLI.",
                "--json",
            ],
            root,
            env=cli_env,
        )
        self.assertEqual(doubt.code, 0, doubt.err)
        event = __import__("json").loads(doubt.out)
        self.assertEqual(event["schema"], "ontopunk.knowledge_event/1")
        self.assertEqual(event["type"], "doubt")
        self.assertTrue(event["created"])
        contested = support.run_cli(["knowledge", "state", "--json"], root, env=cli_env)
        self.assertEqual(
            __import__("json").loads(contested.out)["states"]["kp:claim:demo:cited"],
            "contested",
        )
        resolved = support.run_cli(
            [
                "knowledge",
                "resolve",
                event["event"],
                "--actor",
                human["fingerprint"],
                "--outcome",
                "cleared",
                "--basis",
                "decision",
                "--json",
            ],
            root,
            env=cli_env,
        )
        self.assertEqual(resolved.code, 0, resolved.err)
        self.assertEqual(
            __import__("json").loads(resolved.out)["type"], "resolution"
        )

    def test_knowledge_inbox_separate_from_anchor_n(self):
        env = self.make_env()
        root, _sealer, human = self.make_workspace(env)
        empty = gnosis_service.inbox(root, env=env)
        self.assertEqual(empty["counts"]["total"], 0)
        doubt = gnosis_service.doubt(
            root, "kp:claim:demo:cited", human["fingerprint"], env=env
        )
        result = gnosis_service.inbox(root, env=env)
        self.assertEqual(
            result["counts"],
            {"contested": 1, "refuted": 0, "affected": 0, "proposed": 0, "total": 1},
        )
        self.assertEqual(
            result["sections"]["contested"], ["kp:claim:demo:cited"]
        )
        cli_env = {"ONTOPUNK_CONFIG_DIR": env["ONTOPUNK_CONFIG_DIR"]}
        cli = support.run_cli(
            ["knowledge", "inbox", "--json"], root, env=cli_env
        )
        self.assertEqual(cli.code, 0, cli.err)
        payload = __import__("json").loads(cli.out)
        self.assertEqual(payload["schema"], "ontopunk.knowledge_inbox/1")
        self.assertEqual(payload["counts"]["total"], 1)
        gnosis_service.resolve(
            root,
            doubt["event"],
            human["fingerprint"],
            "cleared",
            "decision",
            env=env,
        )
        self.assertEqual(
            gnosis_service.inbox(root, env=env)["counts"]["total"], 0
        )

    def test_missing_keys_or_memory(self):
        env = self.make_env()
        root = support.make_temp_repo(self, {"memory/README.md": "# memory\n"})
        with self.assertRaises(model.OntoError) as ctx:
            gnosis_service.state(root, env=env)
        self.assertEqual(ctx.exception.exit_code, 2)
        root2 = self.make_workspace(env)[0]
        empty = support.make_temp_dir(self)
        with self.assertRaises(model.OntoError) as ctx:
            gnosis_service.state(empty, env=env)
        self.assertEqual(ctx.exception.exit_code, 2)


if __name__ == "__main__":
    unittest.main()
