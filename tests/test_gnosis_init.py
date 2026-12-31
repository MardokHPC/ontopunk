"""gnosis init wizard tests: CLI end-to-end, idempotency, doubt and resolve."""

from __future__ import annotations

import hashlib
import json
import os
import unittest
from pathlib import Path

import support

from ontopunk.core import gnosis, gnosis_init, gnosis_keys, gnosis_service, gnosis_workspace


def seed(label):
    return hashlib.sha256(("gnosis init test: " + label).encode("ascii")).digest()


class GnosisInitTests(unittest.TestCase):
    def make_env(self):
        return {"ONTOPUNK_CONFIG_DIR": support.make_temp_dir(self)}

    def key_records(self, env):
        directory = gnosis_keys.keys_dir(env)
        records = []
        if directory.is_dir():
            for path in sorted(directory.glob("*.json")):
                records.append(json.loads(path.read_text(encoding="utf-8")))
        return records

    def assert_no_seed_in_tree(self, root, records):
        seed_hexes = [record["seed"].encode("ascii") for record in records]
        for dirpath, _dirnames, filenames in os.walk(str(root)):
            for name in filenames:
                data = Path(dirpath, name).read_bytes()
                for seed_hex in seed_hexes:
                    self.assertNotIn(seed_hex, data, name)

    def test_fresh_init_text_output_and_state(self):
        root = support.make_temp_repo(
            self, {"README.md": "# Sample repository\n\nFirst readme.\n"}
        )
        env = self.make_env()
        result = support.run_cli(["init", "--gnosis"], root, env=env)
        self.assertEqual(result.code, 0, msg=result.err)
        self.assertEqual(result.err, "")
        self.assertNotIn("\r", result.out)
        for line in (
            "created memory/\n",
            "created memory/README.md\n",
            "created .onto/\n",
            "created .gitignore\n",
        ):
            self.assertIn(line, result.out)
        records = self.key_records(env)
        self.assertEqual(
            sorted(record["role"] for record in records),
            ["human", "sealer", "vocab"],
        )
        self.assertFalse((Path(root) / "gnosis-keys").exists())
        human_fp = [r["fingerprint"] for r in records if r["role"] == "human"][0]
        for record in records:
            self.assertIn(record["fingerprint"], result.out)
            self.assertNotIn(record["seed"], result.out)
            self.assertIn("key %s %s created" % (record["role"], record["fingerprint"]), result.out)
        self.assertIn("vocab ontopunk-core@1 sha256:", result.out)
        self.assertIn("statement kp:claim:core:first-evidence justified created", result.out)
        self.assertIn("onto knowledge state", result.out)
        self.assertIn("onto ui --repo .", result.out)
        self.assertIn(
            'onto knowledge doubt kp:claim:core:first-evidence --actor %s --reason "..."'
            % human_fp,
            result.out,
        )
        self.assertIn(
            "onto knowledge resolve <doubt-id> --actor %s --outcome cleared --basis decision"
            % human_fp,
            result.out,
        )
        self.assert_no_seed_in_tree(root, records)

        state_out = support.run_cli(["knowledge", "state", "--json"], root, env=env)
        self.assertEqual(state_out.code, 0, msg=state_out.err)
        state_payload = json.loads(state_out.out)
        sid = "kp:claim:core:first-evidence"
        self.assertEqual(state_payload["states"], {sid: "justified"})
        self.assertEqual(state_payload["affected"], [])
        graph = json.loads(
            support.run_cli(["knowledge", "graph", "--json"], root, env=env).out
        )
        self.assertEqual(len(graph["nodes"]), 1)
        self.assertEqual(graph["nodes"][0]["id"], sid)
        self.assertEqual(graph["nodes"][0]["state"], "justified")
        self.assertEqual(graph["edges"], [])
        inbox = json.loads(
            support.run_cli(["knowledge", "inbox", "--json"], root, env=env).out
        )
        self.assertEqual(inbox["counts"]["total"], 0)

        evidence = (Path(root) / "memory" / "core" / "first-evidence.evidence" / "readme.txt")
        self.assertEqual(
            evidence.read_bytes(), (Path(root) / "README.md").read_bytes()
        )
        manifest = json.loads(
            (evidence.parent / "manifest.json").read_text(encoding="utf-8")
        )
        self.assertEqual(manifest["format"], 1)
        self.assertEqual(manifest["annotations"], [])
        self.assertEqual(len(manifest["items"]), 1)
        item = manifest["items"][0]
        self.assertEqual(item["sha256"], gnosis.raw_sha256(evidence.read_bytes()))

        objects = self.load_objects(root)
        vocab_envelope = [
            env_obj for env_obj in objects.values()
            if env_obj["payload"].get("type") == "vocab"
        ]
        self.assertEqual(len(vocab_envelope), 1)
        vocab_payload = vocab_envelope[0]["payload"]
        self.assertEqual(vocab_payload["name"], "ontopunk-core")
        self.assertEqual(vocab_payload["version"], 1)
        self.assertEqual(vocab_payload["kinds"], list(gnosis.KINDS))
        self.assertEqual(set(vocab_payload["relations"]), set(gnosis.RELATIONS))
        self.assertEqual(len(vocab_payload["relations"]), 10)
        self.assertEqual(
            [rule["id"] for rule in vocab_payload["rules"]],
            [
                "kp:rule:ontopunk-core:derived-from",
                "kp:rule:ontopunk-core:citation",
                "kp:rule:ontopunk-core:defeasible-from",
            ],
        )
        self.assertEqual(
            vocab_payload["axioms"][0]["id"],
            "kp:axiom:ontopunk-core:non-explosive",
        )
        self.assertEqual(vocab_payload["migrations"], [])
        vocab_record = [
            r for r in records if r["role"] == "vocab"
        ][0]
        self.assertEqual(
            vocab_envelope[0]["signatures"][0]["key"], vocab_record["fingerprint"]
        )
        direct = gnosis_service.state(root, env=env)
        self.assertEqual(direct["states"], {sid: "justified"})
        policy = gnosis_service._local_policy(Path(root).resolve(), env)
        bundle = gnosis_workspace.build_bundle(root, policy)
        vocab_digest = gnosis.handle(gnosis.DOMAIN_VOCAB, vocab_payload)
        self.assertEqual(bundle["vocab"]["digest"], vocab_digest)
        self.assertEqual(bundle["vocab"]["name"], "ontopunk-core")

    def load_objects(self, root):
        objects = {}
        base = Path(root) / "memory" / ".gnosis" / "objects" / "sha256"
        for path in sorted(base.rglob("*.json")):
            objects[path.stem] = json.loads(path.read_text(encoding="utf-8"))
        return objects

    def test_fresh_init_memory_readme_fallback_json(self):
        root = support.make_temp_dir(self)
        env = self.make_env()
        result = support.run_cli(
            ["init", "--gnosis", "--json"], root, env=env
        )
        self.assertEqual(result.code, 0, msg=result.err)
        self.assertEqual(result.err, "")
        payload = json.loads(result.out)
        self.assertEqual(payload["schema"], "ontopunk.init/1")
        self.assertEqual(payload["created"], ["memory/", "memory/README.md", ".onto/"])
        self.assertIsNone(payload["domain"])
        gnosis_part = payload["gnosis"]
        self.assertEqual(gnosis_part["domain"], "core")
        self.assertEqual(
            [entry["role"] for entry in gnosis_part["keys"]],
            ["human", "sealer", "vocab"],
        )
        for entry in gnosis_part["keys"]:
            self.assertTrue(entry["created"])
            self.assertNotIn("seed", entry)
        self.assertEqual(gnosis_part["vocab"]["name"], "ontopunk-core")
        self.assertEqual(gnosis_part["vocab"]["version"], 1)
        self.assertTrue(gnosis_part["vocab"]["created"])
        self.assertRegex(
            gnosis_part["vocab"]["digest"], r"^sha256:[0-9a-f]{64}$"
        )
        statement = gnosis_part["statement"]
        self.assertEqual(statement["id"], "kp:claim:core:first-evidence")
        self.assertEqual(statement["path"], "memory/core/first-evidence.md")
        self.assertEqual(statement["state"], "justified")
        self.assertTrue(statement["created"])
        self.assertEqual(
            gnosis_part["state"]["states"],
            {"kp:claim:core:first-evidence": "justified"},
        )
        page = Path(root, "memory", "core", "first-evidence.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("memory/README.md", page)
        evidence = Path(
            root, "memory", "core", "first-evidence.evidence", "readme.txt"
        )
        self.assertEqual(
            evidence.read_bytes(),
            Path(root, "memory", "README.md").read_bytes(),
        )
        self.assert_no_seed_in_tree(root, self.key_records(env))

    def test_second_run_is_idempotent(self):
        root = support.make_temp_dir(self)
        env = self.make_env()
        first = support.run_cli(["init", "--gnosis"], root, env=env)
        self.assertEqual(first.code, 0, msg=first.err)
        before_tree = support.snapshot_tree(root)
        state_before = support.run_cli(
            ["knowledge", "state", "--json"], root, env=env
        ).out
        second = support.run_cli(
            ["init", "--gnosis", "--json"], root, env=env
        )
        self.assertEqual(second.code, 0, msg=second.err)
        self.assertEqual(second.err, "")
        payload = json.loads(second.out)
        self.assertEqual(payload["schema"], "ontopunk.init/1")
        self.assertEqual(payload["created"], [])
        for entry in payload["gnosis"]["keys"]:
            self.assertFalse(entry["created"])
        self.assertFalse(payload["gnosis"]["vocab"]["created"])
        self.assertFalse(payload["gnosis"]["statement"]["created"])
        self.assertEqual(payload["gnosis"]["statement"]["state"], "justified")
        self.assertEqual(support.snapshot_tree(root), before_tree)
        state_after = support.run_cli(
            ["knowledge", "state", "--json"], root, env=env
        ).out
        self.assertEqual(state_after, state_before)
        third = support.run_cli(["init", "--gnosis"], root, env=env)
        self.assertEqual(third.code, 0, msg=third.err)
        self.assertIn("key human", third.out)
        self.assertIn("existing", third.out)
        self.assertEqual(support.snapshot_tree(root), before_tree)

    def test_existing_keys_custom_domain_and_partial_resume(self):
        env = self.make_env()
        created = {}
        for role in ("human", "sealer", "vocab"):
            created[role] = gnosis_keys.create_key(
                role, "pre " + role, seed=seed(role), env=env
            )
        root = support.make_temp_dir(self)
        result = support.run_cli(
            ["init", "--gnosis", "--domain", "billing", "--json"], root, env=env
        )
        self.assertEqual(result.code, 0, msg=result.err)
        payload = json.loads(result.out)
        self.assertIn("memory/billing/", payload["created"])
        self.assertEqual(payload["domain"], "billing")
        gnosis_part = payload["gnosis"]
        self.assertEqual(gnosis_part["domain"], "billing")
        for entry in gnosis_part["keys"]:
            self.assertFalse(entry["created"])
            self.assertEqual(
                entry["fingerprint"], created[entry["role"]]["fingerprint"]
            )
        self.assertTrue(gnosis_part["vocab"]["created"])
        self.assertEqual(
            gnosis_part["statement"]["id"], "kp:claim:billing:first-evidence"
        )
        self.assertTrue(gnosis_part["statement"]["created"])
        self.assertEqual(gnosis_part["statement"]["state"], "justified")
        objects = self.load_objects(root)
        self.assertEqual(len(objects), 3)
        removed = 0
        for path in sorted(
            (Path(root) / "memory" / ".gnosis" / "objects" / "sha256").rglob(
                "*.json"
            )
        ):
            data = json.loads(path.read_text(encoding="utf-8"))
            if data["payload"].get("type") in ("root", "proof"):
                path.unlink()
                removed += 1
        self.assertEqual(removed, 2)
        resumed = support.run_cli(
            ["init", "--gnosis", "--domain", "billing", "--json"], root, env=env
        )
        self.assertEqual(resumed.code, 0, msg=resumed.err)
        resumed_payload = json.loads(resumed.out)
        self.assertFalse(resumed_payload["gnosis"]["statement"]["created"])
        self.assertEqual(resumed_payload["gnosis"]["statement"]["state"], "justified")
        self.assertEqual(len(self.load_objects(root)), 3)
        state = json.loads(
            support.run_cli(["knowledge", "state", "--json"], root, env=env).out
        )
        self.assertEqual(
            state["states"], {"kp:claim:billing:first-evidence": "justified"}
        )

    def test_doubt_and_resolve_flow(self):
        root = support.make_temp_dir(self)
        env = self.make_env()
        init_result = support.run_cli(
            ["init", "--gnosis", "--json"], root, env=env
        )
        self.assertEqual(init_result.code, 0, msg=init_result.err)
        payload = json.loads(init_result.out)
        sid = payload["gnosis"]["statement"]["id"]
        human_fp = [
            entry["fingerprint"]
            for entry in payload["gnosis"]["keys"]
            if entry["role"] == "human"
        ][0]
        doubt = support.run_cli(
            [
                "knowledge",
                "doubt",
                sid,
                "--actor",
                human_fp,
                "--reason",
                "Check the README bytes.",
                "--json",
            ],
            root,
            env=env,
        )
        self.assertEqual(doubt.code, 0, msg=doubt.err)
        doubt_payload = json.loads(doubt.out)
        self.assertEqual(doubt_payload["type"], "doubt")
        self.assertTrue(doubt_payload["created"])
        contested = json.loads(
            support.run_cli(["knowledge", "state", "--json"], root, env=env).out
        )
        self.assertEqual(contested["states"][sid], "contested")
        resolve = support.run_cli(
            [
                "knowledge",
                "resolve",
                doubt_payload["event"],
                "--actor",
                human_fp,
                "--outcome",
                "cleared",
                "--basis",
                "decision",
                "--json",
            ],
            root,
            env=env,
        )
        self.assertEqual(resolve.code, 0, msg=resolve.err)
        resolved = json.loads(resolve.out)
        self.assertEqual(resolved["type"], "resolution")
        self.assertTrue(resolved["created"])
        justified = json.loads(
            support.run_cli(["knowledge", "state", "--json"], root, env=env).out
        )
        self.assertEqual(justified["states"][sid], "justified")

    def test_invalid_gnosis_domain_leaves_repo_untouched(self):
        for bad in ("Bad_Name", "9lives"):
            with self.subTest(domain=bad):
                root = support.make_temp_dir(self)
                env = self.make_env()
                result = support.run_cli(
                    ["init", "--gnosis", "--domain", bad], root, env=env
                )
                self.assertEqual(result.code, 2)
                self.assertEqual(result.out, "")
                self.assertEqual(
                    result.err, "onto: invalid domain name: %s\n" % bad
                )
                self.assertEqual(os.listdir(root), [])

    def test_domain_name_default(self):
        self.assertEqual(gnosis_init.domain_name(None), "core")
        self.assertEqual(gnosis_init.domain_name("billing"), "billing")


if __name__ == "__main__":
    unittest.main()
