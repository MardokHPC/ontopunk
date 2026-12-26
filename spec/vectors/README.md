# Canon/1 test vectors (Atto 0)

Three self-contained Bundle/1 vectors with canonical bytes, hashes, signatures and expected
results. They are verifiable by hand with the formulas in [../canon-1.md](../canon-1.md) and by
the minimal stdlib verifier [verify.py](verify.py). No product code is needed.

Files:

| File | Content |
|---|---|
| [a.json](a.json) | Vector a: claim justified by a reproducible computation root. |
| [b.json](b.json) | Vector b: claim derived through a finite `derived_from` chain ending in a sealed artifact root. |
| [c.json](c.json) | Vector c: signed human doubt on a premise; contested subtree and sorted impact list. |
| [policy.json](policy.json) | Test trust policy: three public keys with roles and the trusted vocabulary package. |
| [expected.json](expected.json) | Expected computed states, proof handles and impact lists. |
| [verify.py](verify.py) | `canon-1-verifier-v0` reference verifier (Python 3.8+ stdlib only). |

Private keys are not included. The three test keys are throwaway deterministic test inputs used
only to produce fixed public keys and signatures; only public keys and signatures appear here.

## Run

```bash
python spec/vectors/verify.py
```

Expected output ends with `vectors: 3/3 ok`. It also prints each vector's computed states,
proof handles and the impact list of vector c.

## Canonical bytes

Every `.json` file in this directory is canonical JSON (`cj`): sorted keys, compact separators,
ASCII escapes, LF terminator, no floats. `verify.py` refuses any file whose bytes differ from
`cj(parsed)`.

Hand check for any file (Python 3.8+):

```bash
python -c "import json,pathlib; p=pathlib.Path('spec/vectors/a.json'); b=p.read_bytes(); print(b == (json.dumps(json.loads(b), sort_keys=True, separators=(',', ':'), ensure_ascii=True) + chr(10)).encode('ascii'))"
```

It prints `True` for every vector, policy and expected file.

## Hash and signature formulas

```
H(domain, bytes) = sha256(ASCII(domain) + 0x00 + bytes)          # lowercase hex
J(domain, value) = H(domain, cj(value))
handle(domain, value) = "sha256:" + J(domain, value)
payload_domain:  proof -> kp:proof, vocab -> kp:vocab,
                 root  -> kp:root:<artifact|computation|attestation|axiom>,
                 event -> kp:event:<doubt|resolution|seal>
signature message = ASCII("kp:sig") + 0x00 + ASCII(payload_domain) + 0x00 + cj(payload)
key fingerprint   = "sha256:" + H("kp:key", raw 32-byte Ed25519 public key)
```

Statement digest: `handle("kp:statement", statement_record)`.
Manifest digest: `handle("kp:manifest", manifest)`.
Blob digest: plain `sha256(raw bytes)` (64 lowercase hex), stored as `"sha256:<hex>"` map key.

## Test trust policy

`policy.json` (canonical bytes, sha256 file hash is in "Vector hashes" below) carries public
keys only:

| Role(s) | Key fingerprint | Public key (hex) |
|---|---|---|
| `recorder` | `sha256:f324d3a5419c969053ac8be79de80b4ba2bdb2077fbd06488b19f35c54209094` | `1704d1a1add2315318a5f3003c29f6edf1a3938c9c9d7fff702b475f80763e26` |
| `sealer`, `vocab` | `sha256:b73749c4ad3806687fca83d91fac9f5893aadb23bb308e297f5d048dd2621531` | `9b83f8d8a635f28dc16d8499f22f6a7940f1cbaab4406c5bf1202cf485b8563b` |
| `human` | `sha256:285a9c13f221772aed00cb523e49a88f85fc8583b26b8ca7553fa8e6875dc8af` | `0c8b3de4e9fa0493d2da7f6dc3c49bd42d7ae4b157c5091a7629ccbd0e2a1c33` |

Trusted vocabulary package: `ontopunk-core@1`, digest
`sha256:f60cf3fdf9c7c606e95acf4152b349e638f24b707c2d4a16042d1e4121ba0b79`.

## Vector a — justified by a reproducible computation root

Statement `kp:claim:vector-a:reproducible-build` (claim) has an evidence manifest with one
`text/plain` item `build-log`/`build-log.txt`; its blob raw bytes are `exit=0\nartifact=canon-demo\n`
(sha256 `be67ace6da78ae88c1373c00bbea11a29106a6d9e732dc34fecccac97f5db9e8`).
The computation root payload records `command = ["python", "-m", "unittest", "discover", "-s",
"tests"]`, `commit = 0123456789abcdef0123456789abcdef01234567`, environment
`{os: linux, runtime: python3.8}` and the output descriptor identical to the manifest item.
It is signed by the `recorder` key. The proof payload has `rule: "root"`, `root_kind:
"computation"`, subject and subject digest matching the statement.

Expected: statement state `justified`; proof handle
`proof:sha256:dee10f2b721cc7eb5f30389f7405f0f53c70ff54a802ea5119a24edff1a233c8`.

## Vector b — derived chain ending in a root

Statements `kp:claim:vector-b:input-sealed`, `kp:claim:vector-b:digest-checked`,
`kp:claim:vector-b:conclusion`. The root is a signed `artifact` root (role `sealer`) for the
manifest item `input`/`input.txt` (raw bytes `canon/1 input\n`, sha256
`3f3dd24f2ee4d794498ad10d4bfe66c576d460d9ec20a3ff4880d72d9184a9e9`). The derived proof payloads
carry `rule: "derived"`, `relation: "derived_from"`, and premises with subject, statement digest
and premise proof digest; the statement records carry matching sorted `derived_from` links.

Expected: all three statements `justified`; proofs:

- `input-sealed`: `proof:sha256:a881206285f22309e7468ff255d4ef0d769e1672908be37af533ff9806c9fa6c`
- `digest-checked`: `proof:sha256:f468c6e0a2c0f0e9748db01833aaa74c6d1f119abe05160ff5f3c452423d8ade`
- `conclusion`: `proof:sha256:ec807854c99f8e8683230a69e3c71e3cfee2b2e0a3f0229c2d0da53452858f2b`

## Vector c — doubt on a premise, contested subtree, impact list

Statements: `premise` (justified by a sealed artifact root), `derived-one` (`derived_from`
premise), `derived-two` (`derived_from` derived-one), and independent `unrelated` (justified by
its own sealed artifact root). One signed `doubt` event by the `human` key targets `premise` and
binds its current `target_digest`; reason: "The quoted artifact does not state the premise."
There is no resolution event, so the doubt is open.

Propagation follows `derived_from`/`quotes` dependents conservatively: `premise`,
`derived-one` and `derived-two` are `contested`, while `unrelated` stays `justified`. Impact list
for the doubt (sorted ids, target included):

```text
kp:claim:vector-c:derived-one
kp:claim:vector-c:derived-two
kp:claim:vector-c:premise
```

Proof handles (suspended, not erased):

- `premise`: `proof:sha256:a1bf462a8b5feaec4ae6e7a1bd8a9c1e19f8a117f920cd6da5cf662769de83eb`
- `derived-one`: `proof:sha256:fabd30175f868e56baa3977225aa1945a9a0d65959f571c6022ff57dfd6652a5`
- `derived-two`: `proof:sha256:8368e82c1e9bcdcfe75194072e2667ca5dbed3b84f9d91640781119b12ccc603`
- `unrelated`: `proof:sha256:133e3c680f4fc915a127ccd728f739c91899a6f9615baf2abf444f02493667a4`

Doubt event digest: `sha256:d078f8415bf652fd043b6ecc42a7fb2bae090bd1a5f139df58b89d9222172a2c`.

## Vector hashes (file bytes, canonical)

| File | sha256 of file bytes |
|---|---|
| `a.json` | `422dc3fc7a3948ee849d00e8f7adbc2aa5099955abc4924b82cfaffdecc9ea84` |
| `b.json` | `b7f4c0adbd6c4bdca5a1d6acfd35d837f8ff6148dc28318aab3aec53fcfab398` |
| `c.json` | `b7d0dfd2098572e878bae37c3634a8a236317b4dfde79e5296a74989851fc1ac` |
| `policy.json` | `907749e4005a32f71e826f9450754e86d594820399841c8b56d42fbf72c96f6c` |
| `expected.json` | `c895cc9c3ffca80d089ba3fed375d91d01448911e733ef4bf20f833f3974b339` |

Statement digests:

| Vector | Statement | Digest |
|---|---|---|
| a | `kp:claim:vector-a:reproducible-build` | `sha256:bf823f562deec548ec5c56f54e5d4a7a60c7afa694e688164756c7fdb753b2ab` |
| b | `kp:claim:vector-b:input-sealed` | `sha256:0fa5ef55744a5611a64351a825fa2c2ba1fe2c2e0d69b83ff3c742aaa4915fc7` |
| b | `kp:claim:vector-b:digest-checked` | `sha256:4ef26ceabb987cf0218fe418e2de01007eeaacfda90f7348019c4401e573c722` |
| b | `kp:claim:vector-b:conclusion` | `sha256:5f72734a082f846abf8290f29b6f1dd4a2de881049e5afd777090cd26e974bfa` |
| c | `kp:claim:vector-c:premise` | `sha256:c7172bb61e7abf9987e6d4e0f54d1ba275157e1c422051d9d3a734cdfb276072` |
| c | `kp:claim:vector-c:derived-one` | `sha256:0506bc68a4f5c16838aee0e6aeacfae6f75eccddf185f3bffeb27793cb16f06c` |
| c | `kp:claim:vector-c:derived-two` | `sha256:ec95a87818a2f4cc0b582d3d031fcd718a80a074a2e962a678e51c26882bea76` |
| c | `kp:claim:vector-c:unrelated` | `sha256:ccac4e07af3c54b540d05b39f08b2fc5d39cf19d1b995b70ad70be9d9ae3ead1` |

Manifests, roots and vocabulary:

| Item | Digest |
|---|---|
| a manifest | `sha256:e9d6253e50923c59e84f1dfe11ebea52067f0ecedb8482791ec038245001dd61` |
| a computation root | `sha256:8ed1106a4174b1e9b56fd4333baa910446ffc2704d40588f9c2e7b48d8071995` |
| b artifact root | `sha256:1801f3b6cd08c1a815a0052ffcfa7b11bb2e849755eea7e25241a5a82a1059b2` |
| b manifest | `sha256:18e900a3554770baadb691551c23faa5d5bdf719b23f9e6d49fbf7d0162a5492` |
| c premise manifest | `sha256:9ab059fe26353d2a3691c741b469f7f25725cffe3ec48d724dc5367329ee0c8a` |
| c premise artifact root | `sha256:0d2fde6b84988524b52040363a1b9bd88ee863d286906984a78e7e400a0f8834` |
| c unrelated manifest | `sha256:63a87940b66f4f840d10d23b1dc9dca7df4d80ccd29db0965fe3ae7015415648` |
| c unrelated artifact root | `sha256:a7df5edf070be3c9bd9f948af04b25823b5c9b93b41134e4a1f1fdbcb8da78da` |
| vocabulary `ontopunk-core@1` | `sha256:f60cf3fdf9c7c606e95acf4152b349e638f24b707c2d4a16042d1e4121ba0b79` |

## Step-by-step hand verification

1. **Canonical bytes.** For each JSON file, confirm the byte sequence equals `cj(parsed)`
   (pointer above) and no float appears. The three vector files and policy/expected files are
   already in canonical form.
2. **Blobs and manifests.** In `a.json`, base64-decode `blobs["sha256:be67...b9e8"]["data"]`,
   check its raw sha256 is `be67...b9e8` and length is 27; confirm the manifest item's `file` is
   a safe basename, `media` is `text/plain`, and `handle("kp:manifest", manifest)` equals the
   `manifests` key and statement `evidence`.
3. **Statement digest.** Build the six-key statement record, compute
   `handle("kp:statement", record)`, compare with `subject_digest` in the proof and with tables
   above.
4. **Vocabulary and roots.** Compute `handle("kp:vocab", vocab_payload)` and check it equals
   `vocab.digest` and `objects` key; verify its signature by the `sealer`/`vocab` public key over
   the domain-separated message. Check root payload digests with `kp:root:<kind>`, signatures by
   the role key (`recorder` for a; `sealer` for b/c), and output/item binding to the manifest
   item and blob.
5. **Proofs.** For vector a, `rule: "root"` references the computation root; the proof digest is
   `handle("kp:proof", proof_payload)`, and its handle is `proof:` + digest. For vector b, each
   derived proof has one premise whose statement exists, digest matches, `derived_from` link
   exists, premise proof digest exists and itself verifies; the chain terminates in the artifact
   root. Recompute each proof digest and compare the table.
6. **Doubt propagation.** In vector c, verify the single doubt event signature by the `human`
   key over `kp:event:doubt` and that `target_digest` equals the premise statement digest. Build
   the dependency closure starting at `premise` following `derived_from` links; it yields the
   three contested ids and leaves `unrelated` justified. Sort the ids for the impact list.
7. **Negative checks.** Change any byte in a canonical payload or number: its digest no longer
   matches the map key, so verification MUST fail. Flip a signature byte: Ed25519 verification
   fails. Change `root.output.sha256` without re-signing: root digest and signature check fail.
   Add an open doubt on any node in b: that node and all its `derived_from` dependents become
   contested while unrelated roots stay justified.
