"""gnosis tests: canonical JSON, Ed25519 and Bundle/1 verification vectors."""

from __future__ import annotations

import base64
import copy
import json
import unittest

import support

from ontopunk.core import gnosis, gnosis_verify, ed25519

VECTORS = support.ROOT / "spec" / "vectors"

RFC8032_V1 = {
    "seed": "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60",
    "public": "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a",
    "message": b"",
    "signature": (
        "e5564300c360ac729086e2cc806e828a84877f1eb8e5d974d873e06522490155"
        "5fb8821590a33bacc61e39701cf9b46bd25bf5f0595bbe24655141438e7a100b"
    ),
}
RFC8032_V2 = {
    "seed": "4ccd089b28ff96da9db6c346ec114e0f5b8a319f35aba624da8cf6ed4fb8a6fb",
    "public": "3d4017c3e843895a92b70aa74d1b7ebc9c982ccf2ec4968cc0cd55f12af4660c",
    "message": b"\x72",
    "signature": (
        "92a009a9f0d4cab8720e820b5f642540a2b27b5416503f8fb3762223ebdb69da"
        "085ac1e43e15996e458f3613d0f11d8c387b2eaeb4302aeeb00d291612bb0c00"
    ),
}


def read_vector(name):
    return gnosis_verify.parse_canonical((VECTORS / name).read_bytes())


class CanonicalBytesTests(unittest.TestCase):
    def test_sorted_compact_ascii_final_lf(self):
        value = {"z": "caf\u00e9", "a": [1, -2, True, None], "m": "line\n"}
        expected = (
            b'{"a":[1,-2,true,null],"m":"line\\n","z":"caf\\u00e9"}\n'
        )
        self.assertEqual(gnosis.canonical_bytes(value), expected)

    def test_floats_and_out_of_range_integers_rejected(self):
        for value in (1.5, {"x": 2.0}, [0.0], 2 ** 53, -(2 ** 53)):
            with self.subTest(value=value):
                with self.assertRaises(gnosis.GnosisError):
                    gnosis.canonical_bytes(value)

    def test_hash_and_handle_formulas(self):
        import hashlib

        expected = hashlib.sha256(b"kp:test\x00abc").hexdigest()
        self.assertEqual(gnosis.hash_bytes("kp:test", b"abc"), expected)
        self.assertEqual(
            gnosis.handle("kp:test", {"b": 1, "a": 2}),
            "sha256:" + hashlib.sha256(b'kp:test\x00{"a":2,"b":1}\n').hexdigest(),
        )
        self.assertEqual(gnosis.raw_sha256(b"abc"), hashlib.sha256(b"abc").hexdigest())

    def test_key_fingerprint_shape(self):
        pub = bytes.fromhex(RFC8032_V1["public"])
        fingerprint = gnosis.key_fingerprint(pub)
        self.assertTrue(fingerprint.startswith("sha256:"))
        self.assertEqual(len(fingerprint), 7 + 64)
        with self.assertRaises(gnosis.GnosisError):
            gnosis.key_fingerprint(b"short")


class Ed25519Tests(unittest.TestCase):
    def test_rfc8032_vectors(self):
        for vector in (RFC8032_V1, RFC8032_V2):
            seed = bytes.fromhex(vector["seed"])
            public = bytes.fromhex(vector["public"])
            signature = bytes.fromhex(vector["signature"])
            with self.subTest(public=vector["public"][:8]):
                self.assertEqual(ed25519.public_key(seed), public)
                self.assertEqual(ed25519.sign(seed, vector["message"]), signature)
                self.assertTrue(ed25519.verify(public, vector["message"], signature))
                self.assertFalse(ed25519.verify(public, vector["message"] + b"x", signature))

    def test_malformed_values(self):
        public = bytes.fromhex(RFC8032_V1["public"])
        signature = bytes.fromhex(RFC8032_V1["signature"])
        self.assertFalse(ed25519.verify(b"short", b"", signature))
        self.assertFalse(ed25519.verify(public, b"", b"short"))
        self.assertFalse(ed25519.verify(public, "text", signature))
        with self.assertRaises(ValueError):
            ed25519.sign(b"short", b"")
        with self.assertRaises(TypeError):
            ed25519.sign(b"\x00" * 32, "text")


class BundleVerificationTests(unittest.TestCase):
    def setUp(self):
        self.policy = gnosis_verify.load_policy(read_vector("policy.json"))
        self.expected = read_vector("expected.json")["vectors"]

    def test_vectors_match_expected(self):
        for name in ("a", "b", "c", "d", "e", "f"):
            with self.subTest(vector=name):
                bundle = read_vector(name + ".json")
                result = gnosis_verify.verify_bundle(bundle, self.policy)
                self.assertEqual(result["states"], self.expected[name]["states"])
                self.assertEqual(result["affected"], self.expected[name]["affected"])
                self.assertEqual(result["proofs"], self.expected[name]["proofs"])
                self.assertEqual(result["impact"], self.expected[name]["impact"])
        c = gnosis_verify.verify_bundle(read_vector("c.json"), self.policy)
        self.assertEqual(c["states"]["kp:claim:vector-c:premise"], "contested")
        self.assertEqual(c["affected"], [])
        self.assertEqual(
            c["impact"]["kp:claim:vector-c:premise"],
            {
                "red": [
                    "kp:claim:vector-c:derived-one",
                    "kp:claim:vector-c:derived-two",
                    "kp:claim:vector-c:premise",
                ],
                "yellow": [],
            },
        )
        d = gnosis_verify.verify_bundle(read_vector("d.json"), self.policy)
        self.assertEqual(d["states"]["kp:claim:vector-d:dual"], "justified")
        self.assertEqual(
            d["affected"],
            [
                "kp:claim:vector-d:downstream",
                "kp:claim:vector-d:dual",
            ],
        )
        self.assertTrue(
            d["proofs"]["kp:claim:vector-d:dual"].endswith(
                "6ea82a99e0254dec3dca4f4ae0ab33f4a1a9ea393081567fb30e1de3da2dd281"
            )
        )
        self.assertEqual(
            d["impact"]["kp:claim:vector-d:premise"],
            {
                "red": [
                    "kp:claim:vector-d:only-chain",
                    "kp:claim:vector-d:premise",
                ],
                "yellow": [
                    "kp:claim:vector-d:downstream",
                    "kp:claim:vector-d:dual",
                ],
            },
        )

    def test_bundle_without_vocab_uses_baseline(self):
        bundle = read_vector("a.json")
        vocab_digest = bundle["vocab"]["digest"]
        bundle["vocab"] = None
        del bundle["objects"][vocab_digest]
        result = gnosis_verify.verify_bundle(bundle, self.policy)
        self.assertEqual(
            result["states"],
            {"kp:claim:vector-a:reproducible-build": "justified"},
        )

    def test_noncanonical_input_rejected(self):
        bundle = read_vector("a.json")
        pretty = (json.dumps(bundle, sort_keys=True, indent=2) + "\n").encode("ascii")
        with self.assertRaises(gnosis.GnosisError):
            gnosis_verify.parse_canonical(pretty)

    def test_multi_role_key_rejected(self):
        raw = read_vector("policy.json")
        raw["keys"][0]["roles"] = ["recorder", "sealer"]
        with self.assertRaises(gnosis.GnosisError):
            gnosis_verify.load_policy(raw)

    def test_bad_policy_fingerprint_rejected(self):
        raw = read_vector("policy.json")
        key = raw["keys"][0]
        key["public_key"] = (
            key["public_key"][:-1] + ("0" if key["public_key"][-1] != "0" else "1")
        )
        with self.assertRaises(gnosis.GnosisError):
            gnosis_verify.load_policy(raw)

    def test_tampered_payload_digest_rejected(self):
        bundle = read_vector("a.json")
        for env in bundle["objects"].values():
            payload = env["payload"]
            if payload.get("type") == "root":
                commit = payload["commit"]
                payload["commit"] = commit[:-1] + ("0" if commit[-1] != "0" else "1")
                break
        with self.assertRaises(gnosis.GnosisError):
            gnosis_verify.verify_bundle(bundle, self.policy)

    def test_tampered_signature_rejected(self):
        bundle = read_vector("a.json")
        for env in bundle["objects"].values():
            if env["signatures"]:
                sig = env["signatures"][0]["sig"]
                env["signatures"][0]["sig"] = sig[:-1] + ("0" if sig[-1] != "0" else "1")
                break
        with self.assertRaises(gnosis.GnosisError):
            gnosis_verify.verify_bundle(bundle, self.policy)

    def test_missing_blob_rejected(self):
        bundle = read_vector("a.json")
        bundle["blobs"].clear()
        with self.assertRaises(gnosis.GnosisError):
            gnosis_verify.verify_bundle(bundle, self.policy)

    def test_policy_without_recorder_rejected(self):
        raw = read_vector("policy.json")
        raw["keys"] = [
            entry for entry in raw["keys"] if "recorder" not in entry["roles"]
        ]
        policy = gnosis_verify.load_policy(raw)
        with self.assertRaises(gnosis.GnosisError):
            gnosis_verify.verify_bundle(read_vector("a.json"), policy)

    def test_tampered_doubt_signature_rejected(self):
        bundle = read_vector("c.json")
        env = bundle["events"][0]
        sig = env["signatures"][0]["sig"]
        env["signatures"][0]["sig"] = sig[:-1] + ("0" if sig[-1] != "0" else "1")
        with self.assertRaises(gnosis.GnosisError):
            gnosis_verify.verify_bundle(bundle, self.policy)

    def test_direct_doubt_turns_dual_red(self):
        raw_policy = read_vector("policy.json")
        seed = bytes.fromhex(RFC8032_V1["seed"])
        public = ed25519.public_key(seed)
        fingerprint = gnosis.key_fingerprint(public)
        raw_policy["keys"].append(
            {"key": fingerprint, "public_key": public.hex(), "roles": ["human"]}
        )
        policy = gnosis_verify.load_policy(raw_policy)
        bundle = read_vector("d.json")
        statement = bundle["statements"]["kp:claim:vector-d:dual"]
        payload = {
            "type": "doubt",
            "format": 1,
            "actor": fingerprint,
            "target": "kp:claim:vector-d:dual",
            "target_digest": gnosis.handle(gnosis.DOMAIN_STATEMENT, statement),
            "reason": "Direct doubt on the dual statement.",
        }
        envelope = {
            "payload": payload,
            "signatures": [
                {
                    "alg": "ed25519",
                    "key": fingerprint,
                    "sig": ed25519.sign(
                        seed, gnosis.signature_message("kp:event:doubt", payload)
                    ).hex(),
                }
            ],
        }
        bundle["events"].append(envelope)
        bundle["events"].sort(
            key=lambda item: gnosis.handle(
                gnosis.payload_domain(item["payload"]), item["payload"]
            )
        )
        result = gnosis_verify.verify_bundle(bundle, policy)
        self.assertEqual(result["states"]["kp:claim:vector-d:dual"], "contested")
        self.assertEqual(result["states"]["kp:claim:vector-d:downstream"], "contested")
        self.assertEqual(result["states"]["kp:claim:vector-d:only-chain"], "contested")
        self.assertEqual(result["states"]["kp:claim:vector-d:anchored"], "justified")
        self.assertEqual(result["affected"], [])

    def test_evidence_basis_requires_evidence_handle(self):
        raw_policy = read_vector("policy.json")
        seed = bytes.fromhex(RFC8032_V1["seed"])
        public = ed25519.public_key(seed)
        fingerprint = gnosis.key_fingerprint(public)
        raw_policy["keys"].append(
            {"key": fingerprint, "public_key": public.hex(), "roles": ["human"]}
        )
        policy = gnosis_verify.load_policy(raw_policy)
        bundle = read_vector("c.json")
        doubt_payload = bundle["events"][0]["payload"]
        doubt_id = gnosis.handle(
            gnosis.payload_domain(doubt_payload), doubt_payload
        )
        payload = {
            "type": "resolution",
            "format": 1,
            "actor": fingerprint,
            "doubt": doubt_id,
            "target": "kp:claim:vector-c:premise",
            "outcome": "cleared",
            "basis": "evidence",
        }
        signature = ed25519.sign(
            seed, gnosis.signature_message("kp:event:resolution", payload)
        ).hex()
        bundle["events"].append(
            {
                "payload": payload,
                "signatures": [
                    {"alg": "ed25519", "key": fingerprint, "sig": signature}
                ],
            }
        )
        bundle["events"].sort(
            key=lambda item: gnosis.handle(
                gnosis.payload_domain(item["payload"]), item["payload"]
            )
        )
        with self.assertRaises(gnosis.GnosisError):
            gnosis_verify.verify_bundle(bundle, policy)

    def test_invalid_proof_object_rejected(self):
        bundle = read_vector("a.json")
        objects = bundle["objects"]
        for key, env in list(objects.items()):
            if env["payload"].get("type") == "proof":
                payload = copy.deepcopy(env["payload"])
                payload["rule"] = "unknown"
                del objects[key]
                objects[gnosis.handle(gnosis.DOMAIN_PROOF, payload)] = {
                    "payload": payload,
                    "signatures": [],
                }
                break
        with self.assertRaises(gnosis.GnosisError):
            gnosis_verify.verify_bundle(bundle, self.policy)

    def test_text_selector_verified_against_evidence_blob(self):
        raw = b"exit=0\nartifact=gnosis-demo\n"
        import hashlib

        sha = hashlib.sha256(raw).hexdigest()
        blobs = {
            "sha256:" + sha: {
                "media": "text/plain",
                "bytes": len(raw),
                "data": base64.b64encode(raw).decode("ascii"),
            }
        }
        item = {
            "name": "build-log",
            "file": "build-log.txt",
            "media": "text/plain",
            "bytes": len(raw),
            "sha256": sha,
        }

        def manifest(selector):
            return {
                "format": 1,
                "items": [item],
                "annotations": [
                    {
                        "id": "an-1",
                        "evidence": "build-log",
                        "motivation": "commenting",
                        "selector": selector,
                        "text": "The command exited zero.",
                    }
                ],
            }

        good = manifest({"type": "TextQuoteSelector", "exact": "exit=0"})
        gnosis_verify._check_manifest(good, blobs)
        good_prefix = manifest(
            {
                "type": "TextQuoteSelector",
                "exact": "artifact",
                "prefix": "exit=0\n",
                "suffix": "=gnosis",
            }
        )
        gnosis_verify._check_manifest(good_prefix, blobs)
        for selector in (
            {"type": "TextQuoteSelector", "exact": "exit=1"},
            {"type": "TextQuoteSelector", "exact": "exit=0", "prefix": "wrong"},
            {"type": "TextQuoteSelector", "exact": "exit=0", "suffix": "wrong"},
            {"type": "TextQuoteSelector", "exact": "exit=0\r\n"},
            {"type": "TextQuoteSelector", "exact": ""},
            {"type": "TextQuoteSelector", "exact": "x" * 4097},
            {"type": "TextQuoteSelector", "exact": "exit=0", "prefix": ""},
        ):
            with self.subTest(selector=selector):
                with self.assertRaises(gnosis.GnosisError):
                    gnosis_verify._check_manifest(manifest(selector), blobs)

    def test_statement_record_digest_uses_domain(self):
        bundle = read_vector("a.json")
        statement = copy.deepcopy(bundle["statements"]["kp:claim:vector-a:reproducible-build"])
        digest = gnosis.handle(gnosis.DOMAIN_STATEMENT, statement)
        self.assertEqual(
            digest,
            "sha256:56a852e1a0506ef1a94ca61fb80f32c5f64aef4c93da83ca6dfeec7f83bfc747",
        )


if __name__ == "__main__":
    unittest.main()
