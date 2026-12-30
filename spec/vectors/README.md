# gnosis test vectors

Six self-contained Bundle/1 vectors with canonical bytes, hashes, signatures and expected
results. They are verifiable by hand with the formulas in [../gnosis.md](../gnosis.md) and by
the minimal stdlib verifier [verify.py](verify.py). No product code is needed.

Files:

| File | Content |
|---|---|
| [a.json](a.json) | Vector a: claim justified by a reproducible computation root. |
| [b.json](b.json) | Vector b: claim derived through a finite `derived_from` chain ending in a sealed artifact root. |
| [c.json](c.json) | Vector c: signed human doubt on a premise; contested (red) subtree and split impact. |
| [d.json](d.json) | Vector d: doubt on a premise plus an independent proof path; yellow (`affected`) nodes and green separation. |
| [e.json](e.json) | Vector e: citation rule proof bound to an evidence annotation selector. |
| [f.json](f.json) | Vector f: undercut of a defeasible rule proof leaves an independent strict proof accepted (yellow). |
| [policy.json](policy.json) | Test trust policy: five public keys, one role each, and the trusted vocabulary package. |
| [expected.json](expected.json) | Expected states, `affected` list, proof handles and split impact. |
| [verify.py](verify.py) | `gnosis-verifier-v0` reference verifier (Python 3.8+ stdlib only). |

Private keys are not included. The five test keys are throwaway deterministic test inputs used
only to produce fixed public keys and signatures; only public keys and signatures appear here.

## Run

```bash
python spec/vectors/verify.py
```

Expected output ends with `vectors: 6/6 ok`. It also prints each vector's computed states,
affected (yellow) nodes, proof handles and impact lists.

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

v0.3 note: `quotes` is a reference relation, not a proof edge (derived proofs use
`derived_from` or vocabulary rules); vocabulary packages declare `rules` (`derived-from`,
`citation`, `defeasible-from`); rule proofs use `rule: "rule"` with role-checked premises,
citation proofs bind `{root, annotation}`, and a doubt with `proof` undercuts a defeasible rule
application; `TextQuoteSelector` annotations are validated against the decoded UTF-8 evidence
blob (`exact`, optional `prefix`/`suffix`, code-point exact, no normalization) and states use
Dung grounded argumentation labelling.

## Test trust policy

`policy.json` (canonical bytes; file sha256 in "Vector hashes" below) carries public keys only.
Each key holds exactly one role:

| Role | Key fingerprint | Public key (hex) |
|---|---|---|
| `recorder` | `sha256:a6c15f8d8ff6558f0a3af8269e39cdf762db918f456e180f25a6d0b7e10e1bb9` | `183078265bc1647ea5d6a4f220c4873eadd6e5b1df5f99303eb6fa4a897a4d26` |
| `sealer` | `sha256:9cd1d738a49c8b4cff7cc343d9ee0d8b7b5a17d36ab34545ea31a5f457163530` | `475f9889d577ba6e0d0aa285f52cb179e88fff85855606346af06d0d2831599e` |
| `vocab` | `sha256:ae1c25c2feaee75877b9ef7bb02921b0940a913b5191bcb3049ddca6a30b4254` | `fbc432aac8171a13448454919a3c62b467df027c311a0d05cd18f6fe90b6d501` |
| `witness` | `sha256:961d651f15f7f61098f07f36e9dd17f4b0f340bbdfefc73822c3bcc7d0236f48` | `fdc149bbe1f4f13bdd9803be6379b2c1fead3aa7e1f88c60fb84b357fd9a94bd` |
| `human` | `sha256:ec7f0acaa10cb266e79c4fd42a92d02a0ee8e557ae40f8d86c250436dc6b53de` | `8a02440dd21b1cd09431f3cbe0a7fa902e238c3e0f8ce4b0e45306e1e49cc6a9` |

Trusted vocabulary package: `ontopunk-core` version 1, digest
`sha256:ede828db8f1c79644a1b8c672df6b2447170b5c0f9296b2564ad43df6e1e326d`.
Its payload has `"spec": "gnosis"` and `"name": "ontopunk-core"`.

## Vector a — justified by a reproducible computation root

Statement `kp:claim:vector-a:reproducible-build` (claim) has an evidence manifest with one
`text/plain` item `build-log`/`build-log.txt`; its blob raw bytes are `exit=0\nartifact=gnosis-demo\n`
(sha256 `636349fd2c6c57d5fcdc83ae8f874ac2fe5022da13e2d3e0ce8514242e66c61d`).
The computation root payload records `command = ["python", "-m", "unittest", "discover", "-s",
"tests"]`, `commit = 0123456789abcdef0123456789abcdef01234567`, environment
`{os: linux, runtime: python3.8}` and the output descriptor identical to the manifest item.
It is signed by the `recorder` key. The proof payload has `rule: "root"`, `root_kind:
"computation"`, subject and subject digest matching the statement.

Expected: statement state `justified`, not affected; proof handle
`proof:sha256:1e6aa212b00f69a1d600367743a3c0316955a3cd76ee6ff3e16e3ffbbbf3685d`.

## Vector b — derived chain ending in a root

Statements `kp:claim:vector-b:input-sealed`, `kp:claim:vector-b:digest-checked`,
`kp:claim:vector-b:conclusion`. The root is a signed `artifact` root (role `sealer`) for the
manifest item `input`/`input.txt` (raw bytes `gnosis input\n`, sha256
`376b33b2dbaeb2331db64574e77cde4af96bd4f986f9c6f23bae7fe667bf14e9`). The derived proof payloads
carry `rule: "derived"`, `relation: "derived_from"`, and premises with subject, statement digest
and premise proof digest; the statement records carry matching sorted `derived_from` links.

Expected: all three statements `justified`, none affected; proofs:

- `input-sealed`: `proof:sha256:471e50b9fae2a72557e82375086b2aa9d48b5ea7a7cbc500ba12afb020c81616`
- `digest-checked`: `proof:sha256:42261ae932cac3624811da9eff2b0bd9ef150f365fc42b312c75080fc6afe12f`
- `conclusion`: `proof:sha256:e30d044b9a8aad636af5c63661821e18b255ad285aab9263076c13cae11823f2`

## Vector c — doubt on a premise, red subtree, split impact

Statements: `premise` (justified by a sealed artifact root), `derived-one` (`derived_from`
premise), `derived-two` (`derived_from` derived-one), and independent `unrelated` (justified by
its own sealed artifact root). One signed `doubt` event by the `human` key targets `premise` and
binds its current `target_digest`; reason: "The quoted artifact does not state the premise."
There is no resolution event, so the doubt is open. None of these nodes has an independent proof,
so the whole cascade is red (`contested`); `unrelated` stays green (`justified`).

Impact for the doubt:

```text
red:    derived-one, derived-two, premise
yellow: (empty)
```

Proof handles (suspended for red nodes; diagnostics only):

- `premise`: `proof:sha256:a1bf462a8b5feaec4ae6e7a1bd8a9c1e19f8a117f920cd6da5cf662769de83eb`
- `derived-one`: `proof:sha256:fabd30175f868e56baa3977225aa1945a9a0d65959f571c6022ff57dfd6652a5`
- `derived-two`: `proof:sha256:8368e82c1e9bcdcfe75194072e2667ca5dbed3b84f9d91640781119b12ccc603`
- `unrelated`: `proof:sha256:133e3c680f4fc915a127ccd728f739c91899a6f9615baf2abf444f02493667a4`

Doubt event digest: `sha256:10981efb513ccab80b1b9217269ae6e6015f7abb13b49180a52c70725a882b0a`.

## Vector d — doubt with an independent clean proof path (yellow semaforo)

Statements: `premise` (doubted, red), `only-chain` (`derived_from` premise, only contaminated
proof → red), `anchored` (independent sealed artifact root → green), `dual` (`derived_from`
anchored **and** premise, with two proof objects: one contaminated via premise, one clean via
anchored → yellow), `downstream` (`derived_from` dual, proof references the clean dual proof →
yellow). The contaminated proof id
`sha256:3fdff0e84d0faefe01f31471e6f642daf4c3255024dc917d79550947825e1e8a` is lexicographically
smaller than the clean dual proof id
`sha256:6ea82a99e0254dec3dca4f4ae0ab33f4a1a9ea393081567fb30e1de3da2dd281`; the yellow proof
handle MUST pick the clean one. A direct doubt on `dual` would make it red despite its clean
proof.

Expected states: `premise` contested, `only-chain` contested, `dual` justified, `downstream`
justified, `anchored` justified. `affected` (yellow): `downstream`, `dual`.

Impact for the doubt on `premise`:

```text
red:    only-chain, premise
yellow: downstream, dual
```

Proof handles:

- `premise`: `proof:sha256:5bb9fdfa11b38cfdf10ce179901ec4ba2fa2ba020c6d53291c060b9136d50dcd`
- `only-chain`: `proof:sha256:12fd1f205848cc56e1ff00b91e311e232853b53eb2f0c90218e288d04ba421b0`
- `anchored`: `proof:sha256:0e1382fdf0ceaf112f061cc31e2f8eec8154cc72fb19bdfb71e273e474ea1d02`
- `dual` (clean): `proof:sha256:6ea82a99e0254dec3dca4f4ae0ab33f4a1a9ea393081567fb30e1de3da2dd281`
- `downstream`: `proof:sha256:9bc0d409f5eccb1370a6ef03fd19e2e17d3fd6dde2665a2f1ee0f9448a0aa9aa`

Doubt event digest: `sha256:030a08981b1a97df8383c29a899eb7f00da14baa9d673f586e7bfc468f662c24`.


## Vector e — citation rule with evidence annotation

Statement `kp:claim:vector-e:cited-log` cites the sealed build log `build-log.txt` through
manifest annotation `an-1` (`TextQuoteSelector` exact `exit=0`, verified against the decoded
blob). Its proof is a rule instance (`rule: "rule"`,
`rule_id: "kp:rule:ontopunk-core:citation"`, premises `[]`) with
`"citation": {"root": "sha256:248c417...", "annotation": "an-1"}`. The vocabulary package
declares rules (see below); citation proofs require the annotation item to match the sealed
artifact/computation root item.

Expected: state `justified`, not affected; proof handle
`proof:sha256:ba67d35b3af2a5f13eb398b2249034eefa6895c35397abce1a8374ad967fb245`.

## Vector f — undercut of a defeasible rule proof

Statements `kp:claim:vector-f:premise` (sealed artifact root) and
`kp:claim:vector-f:weak-claim` (`derived_from` premise) with two proofs: a defeasible rule
instance `kp:rule:ontopunk-core:defeasible-from` (undercut id
`sha256:709f27b8e45acf6842dcee87808ba0cf93e3868dfd64f53d81f77d52311d8d28`, lexicographically
smaller) and a strict rule instance `kp:rule:ontopunk-core:derived-from` (accepted id
`sha256:d5353fe53aae0d7f6057478d5b1b0fb911c4fddd11c45276a4e2f9a7137211ec`). The signed human
doubt targets `weak-claim` and carries `proof` = the defeasible proof id (undercut): undercut
attacks only that rule application; the strict proof stays accepted, so `weak-claim` is
`justified` but `affected` (yellow) because it is in the open-doubt target closure. `premise`
stays green. Impact: red empty, yellow `kp:claim:vector-f:weak-claim`.

Vocabulary rules declared in every v0.3 package: `derived-from` (strict, premise role
`premise`, `requires_link: derived_from`), `citation` (strict, `citation: true`, no premises),
`defeasible-from` (defeasible, premise role `premise`, `requires_link: derived_from`, can be
undercut by a doubt carrying `proof`).

## Vector hashes (file bytes, canonical)

| File | sha256 of file bytes |
|---|---|
| `a.json` | `d2dcd06c656186e8bd2f1abb7c29d1166c038b7f21b63d4dae72f83d671af9f9` |
| `b.json` | `b964aebfca7f6bbe7cb62dbbad311238950c0fbdf1f21742983d899ce55f2465` |
| `c.json` | `e39c3a04774bd2c42514c321270370a61c8b8d93ddb6415922070113d49eaa32` |
| `d.json` | `b9cc4559cc6e72e7cb2afa7a2a8608bdca31789701cb9e007adb46bd7d0a34e6` |
| `e.json` | `8cac6e0f78d3a241dc4efc644ca3c7aa9cff319de65b78238a32e41786692906` |
| `f.json` | `3ccdc4b60e04e58ec88f8db44f0fa8a5227630a7cff0428a2d85dba05a56410d` |
| `policy.json` | `f507906fe7bc7b0633ebe203f381849f51056496fb842d055224dd3c1c151ffd` |
| `expected.json` | `259d6c25198a3fae12e2e753c6878d13cdeed55e695e36cb662321e1315f90e1` |

Statement digests:

| Vector | Statement | Digest |
|---|---|---|
| a | `kp:claim:vector-a:reproducible-build` | `sha256:56a852e1a0506ef1a94ca61fb80f32c5f64aef4c93da83ca6dfeec7f83bfc747` |
| b | `kp:claim:vector-b:input-sealed` | `sha256:ddd3879692c45e2c8fb1be9755efa01b9cf4925e346fae698cafe1a489717ade` |
| b | `kp:claim:vector-b:digest-checked` | `sha256:4ef26ceabb987cf0218fe418e2de01007eeaacfda90f7348019c4401e573c722` |
| b | `kp:claim:vector-b:conclusion` | `sha256:5f72734a082f846abf8290f29b6f1dd4a2de881049e5afd777090cd26e974bfa` |
| c | `kp:claim:vector-c:premise` | `sha256:c7172bb61e7abf9987e6d4e0f54d1ba275157e1c422051d9d3a734cdfb276072` |
| c | `kp:claim:vector-c:derived-one` | `sha256:0506bc68a4f5c16838aee0e6aeacfae6f75eccddf185f3bffeb27793cb16f06c` |
| c | `kp:claim:vector-c:derived-two` | `sha256:ec95a87818a2f4cc0b582d3d031fcd718a80a074a2e962a678e51c26882bea76` |
| c | `kp:claim:vector-c:unrelated` | `sha256:ccac4e07af3c54b540d05b39f08b2fc5d39cf19d1b995b70ad70be9d9ae3ead1` |
| d | `kp:claim:vector-d:premise` | `sha256:7bc3986d32846a8360f3ecf9d614f22c7a971d9c1a887949c5072af9a9b0ee8a` |
| d | `kp:claim:vector-d:anchored` | `sha256:4b674a5c7aec48106273681bb831becd79f33cac4211c07a3aca3e84d74445f0` |
| d | `kp:claim:vector-d:only-chain` | `sha256:62d700d0e6d16a81769cde30d4e7718097ea984b2518d57cb37df7cb0f767986` |
| d | `kp:claim:vector-d:dual` | `sha256:7155c7a9a2b188fade4ba5fe7644f271d2724fc21c10494f41bf26908606f597` |
| d | `kp:claim:vector-d:downstream` | `sha256:6291c01b6f8b9208f612949d01ffc9be3157e3469150906f505776e3542bb419` |
| e | `kp:claim:vector-e:cited-log` | `sha256:9768446bd251c9002381922e4bfb64c3bc025a7103f80cc33a2052fa52878b93` |
| f | `kp:claim:vector-f:premise` | `sha256:2e5607fc16780a95a67dec6e18e46153bccf8aaeee2d458b7e85dbf0823146b2` |
| f | `kp:claim:vector-f:weak-claim` | `sha256:c43c9594d23db944ef7b62ff162d6df012a64f659d3725c1cc6d30eb8d291a14` |

Manifests, roots and vocabulary:

| Item | Digest |
|---|---|
| a manifest | `sha256:d71c11fec22bfa192eeb96d70686ec705c90188907ed2c0496649edac9212475` |
| a computation root | `sha256:97dd09d0380155606d5b550d3afaac2bc757b4157e4da11e53208f22c32d7906` |
| b manifest | `sha256:b630d3fcdce3f79a4b0a7eb0625cee5ab01e6841944fa5da3b53a38de37f3265` |
| b artifact root | `sha256:28046a9ef0297963aae8c041d5c41cdb7b075431ab195c949d7547bc8db30add` |
| c premise manifest | `sha256:9ab059fe26353d2a3691c741b469f7f25725cffe3ec48d724dc5367329ee0c8a` |
| c premise artifact root | `sha256:0d2fde6b84988524b52040363a1b9bd88ee863d286906984a78e7e400a0f8834` |
| c unrelated manifest | `sha256:63a87940b66f4f840d10d23b1dc9dca7df4d80ccd29db0965fe3ae7015415648` |
| c unrelated artifact root | `sha256:a7df5edf070be3c9bd9f948af04b25823b5c9b93b41134e4a1f1fdbcb8da78da` |
| d premise manifest | `sha256:3e522789ead83c5d7e0e68ab24fc1eb32c4960b4471ed03addc1e62b65ba0bc0` |
| d premise artifact root | `sha256:cef99636438693643a968bd836f957e55baace9f7489481707b225483d8c2125` |
| d anchored manifest | `sha256:ad15e9ea24d22a5658d851fe60f046ed85807c248faab6cad99b0104b55248c5` |
| d anchored artifact root | `sha256:110445480d6784f556877376f38c747c220f013722704964d57f45a9ac01093a` |
| e manifest | `sha256:066c28d83bfdbd50bbf01e7106deb8dab43cfedf11a49280f4e3e8321ec2466d` |
| e artifact root | `sha256:248c4171bc6f3710108c733354e5a474146d4b0deb6920abeea6f651c9d50c3a` |
| f manifest | `sha256:1182f3efded27d214ee50b859fa6f99ad62205f7d9a4ae42980ad48a0bc9eb10` |
| f artifact root | `sha256:91b1e26131eebacbf0dde94e271da8dd3069d575c334303ab85ac07bb16ed87c` |
| vocabulary `ontopunk-core` | `sha256:ede828db8f1c79644a1b8c672df6b2447170b5c0f9296b2564ad43df6e1e326d` |

## Step-by-step hand verification

1. **Canonical bytes.** For each JSON file, confirm the byte sequence equals `cj(parsed)`
   (pointer above) and no float appears. All vector, policy and expected files are canonical.
2. **Blobs and manifests.** In `a.json`, base64-decode the blob, check its raw sha256 is
   `636349...c61d` and length is 28; confirm the manifest item's `file` is a safe basename,
   `media` is `text/plain`, and `handle("kp:manifest", manifest)` equals the `manifests` key and
   statement `evidence`.
3. **Statement digest.** Build the six-key statement record, compute
   `handle("kp:statement", record)`, compare with `subject_digest` in the proof and with tables
   above.
4. **Vocabulary and roots.** Compute `handle("kp:vocab", vocab_payload)` and check it equals
   `vocab.digest` and `objects` key; verify its signature by the `vocab` key over the
   domain-separated message. Check root payload digests with `kp:root:<kind>`, signatures by the
   role key (`recorder` for a; `sealer` for b/c/d), and output/item binding to the manifest item
   and blob. Policy keys each carry exactly one role.
5. **Proofs.** For vector a, `rule: "root"` references the computation root; the proof digest is
   `handle("kp:proof", proof_payload)`, and its handle is `proof:` + digest. For vector b, each
   derived proof has one premise whose statement exists, digest matches, `derived_from` link
   exists, premise proof digest exists and itself verifies; the chain terminates in the artifact
   root. Recompute each proof digest and compare the table.
6. **Doubt propagation.** In vector c, verify the single doubt event signature by the `human`
   key over `kp:event:doubt` and that `target_digest` equals the premise statement digest. Build
   the dependency closure starting at `premise` following `derived_from` links; no node has an
   independent proof, so the closure is red; `unrelated` is green.
7. **Yellow semaforo.** In vector d, the same closure contains `dual` and `downstream`, both with
   a clean proof tree that avoids the attacked `premise`. They are justified with
   `affected: true`; `dual`'s handle must be the clean proof, not the contaminated smaller id.
   A direct doubt on `dual` would put `dual` in the attacked set and make it red.
8. **Negative checks.** Change any byte in a canonical payload or number: its digest no longer
   matches the map key, so verification MUST fail. Flip a signature byte: Ed25519 verification
   fails. Change `root.output.sha256` without re-signing: root digest and signature check fail.
   Add an open doubt on any node in b: that node and its `derived_from` dependents become red
   unless they have a clean independent proof.
