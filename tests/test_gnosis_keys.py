"""User-scoped gnosis key file tests."""

from __future__ import annotations

import json
import os
import unittest

import support

from ontopunk.core import gnosis, gnosis_keys, model

SEED = bytes.fromhex(
    "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60"
)
PUBLIC = bytes.fromhex(
    "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a"
)


class KeyStoreTests(unittest.TestCase):
    def make_env(self):
        return {"ONTOPUNK_CONFIG_DIR": support.make_temp_dir(self)}

    def test_create_load_list_and_permissions(self):
        env = self.make_env()
        meta = gnosis_keys.create_key("human", "test human", seed=SEED, env=env)
        expected_fp = gnosis.key_fingerprint(PUBLIC)
        self.assertEqual(meta["fingerprint"], expected_fp)
        self.assertEqual(meta["public_key"], PUBLIC.hex())
        self.assertEqual(meta["role"], "human")
        self.assertTrue(meta["created"])
        path = gnosis_keys.key_path(expected_fp, env)
        self.assertTrue(path.is_file())
        self.assertEqual(path.parent.name, "gnosis-keys")
        raw = path.read_bytes()
        self.assertEqual(gnosis.canonical_bytes(json.loads(raw.decode("utf-8"))), raw)
        record = json.loads(raw.decode("utf-8"))
        self.assertEqual(record["format"], 1)
        self.assertEqual(record["alg"], "ed25519")
        self.assertEqual(record["seed"], SEED.hex())
        if os.name != "nt":
            self.assertEqual(os.stat(path).st_mode & 0o777, 0o600)
        again = gnosis_keys.create_key("human", "test human", seed=SEED, env=env)
        self.assertFalse(again["created"])
        listed = gnosis_keys.list_keys(env)
        self.assertEqual(len(listed), 1)
        self.assertNotIn("seed", listed[0])
        self.assertEqual(listed[0]["fingerprint"], expected_fp)
        loaded = gnosis_keys.load_key(expected_fp, env)
        self.assertEqual(loaded["seed"], SEED)
        self.assertEqual(gnosis_keys.load_seed(expected_fp, role="human", env=env), SEED)
        with self.assertRaises(model.OntoError):
            gnosis_keys.load_seed(expected_fp, role="sealer", env=env)
        entry = gnosis_keys.policy_entry(expected_fp, env)
        self.assertEqual(
            entry,
            {"key": expected_fp, "public_key": PUBLIC.hex(), "roles": ["human"]},
        )

    def test_invalid_inputs_and_corrupt_file(self):
        env = self.make_env()
        with self.assertRaises(model.OntoError):
            gnosis_keys.create_key("wizard", seed=SEED, env=env)
        with self.assertRaises(model.OntoError):
            gnosis_keys.create_key("human", "bad\nlabel", seed=SEED, env=env)
        with self.assertRaises(model.OntoError):
            gnosis_keys.create_key("human", seed=b"short", env=env)
        meta = gnosis_keys.create_key("sealer", "s", seed=SEED, env=env)
        path = gnosis_keys.key_path(meta["fingerprint"], env)
        record = json.loads(path.read_text(encoding="utf-8"))
        record["seed"] = ("00" * 32)
        path.write_bytes(gnosis.canonical_bytes(record))
        with self.assertRaises(model.OntoError):
            gnosis_keys.load_key(meta["fingerprint"], env)
        with self.assertRaises(model.OntoError):
            gnosis_keys.create_key("recorder", "r", seed=SEED, env=env)

    def test_missing_key_rejected(self):
        env = self.make_env()
        with self.assertRaises(model.OntoError):
            gnosis_keys.load_key("sha256:" + "00" * 32, env=env)
        self.assertEqual(gnosis_keys.list_keys(env), [])


if __name__ == "__main__":
    unittest.main()
