# Runtime527 V3 loader and V6 fixture: actual isolated CPU controls

Status: **32/32 controls passed; production qualification remains false.**
This record belongs to the
[sole development plan](../../docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md).
It publishes an explicitly selected Transformers 5.27 CPU adapter and the exact
source bytes used by one new, bounded AI395 execution on 2026-12-10 UTC. Existing
installation entry points, the original loader and pilot campaign are unchanged.

## What changed

The five additive paths are a
[hash-locked dependency candidate](../../scripts/ci/model-runtime-527-cpu-requirements.txt),
[eight API migration controls](../../scripts/test_model_runtime527_candidate.py),
the [V3 byte loader](../../scripts/llm_base_material_527_v3.py), its
[candidate profile](../../config/pon/model-runtime-transformers527-cpu-candidate-v3.json)
and [24 adapter/tokenizer controls](../../scripts/test_llm_base_material_527_v3b_torch.py).
The new namespace is `trnm-transformers527-cpu312-base-material-v3` and
`_trnm_base_material_527_v3`. The original loader cannot accept that binding.

The fixed source tokenizer uses BPE with Digits followed by ByteLevel. The
unadapted 5.27 automatic GPT2 conversion changes that backend. V3 explicitly
preserves the pinned source backend and compares its complete semantic state
against an independently file-loaded backend. It checks the exact constructor
empty postprocessor before restoring the original null processor. Unsupported
backend selectors refuse. This is a new compatibility contract; the original
automatic-path equivalence failure remains a failure.

V5's 24 adapter tests then failed in shared fixture setup because explicit
`continuing_subword_prefix=None` and `end_of_word_suffix=None` are rejected by
the pinned Python binding. V6 omits those two optional constructor arguments;
the Rust builder defaults remain `None`. The actual tests still require both
serialized values to be null. The [fixture-only difference](v5-to-v6-fixture-only.diff)
does not remove an assertion or change a test body. Independent AST comparison
retained all 32 test methods, the runner function bodies and `TEST_CODE`;
13 of 14 source members, including the V3 adapter and profile, are byte-identical
to V5. The test module has a new identity.

The model constructor is explicit in-memory `from_pretrained(None, ...)`, with
`local_files_only=True`, `trust_remote_code=False`, `use_safetensors=True`,
`use_kernels=False`, CPU FP32 accumulation and eager attention. There is no new
pickle or `torch.load` path. Runtime object and tokenizer checks provide local
consistency under the stated runtime assumptions; they do not sandbox arbitrary
Python or attest a compromised host.

## Actual execution and preserved failures

| Execution | Original durable job | Actual result | Interpretation |
| --- | --- | --- | --- |
| V4 | `1a25f3ed0b9-10ced-2840` | 28 started; 27 passed, 1 failure, 0 errors/skips; exit 1 | Full tokenizer-state equality failed. Later weight/forward assertions in that failed method were not reached. |
| V5 | `1a25f64ee9a-10ced-2cbe` | 32 started; 8 passed, 24 setup errors, 0 failures/skips; exit 1 | The 24 adapter bodies did not execute. This is not a 24-test semantic pass. |
| V6 | `1a2602c1ebb-10ced-4047` | 32 unique expected IDs started; 32 passed, 0 failures/errors/skips; exit 0 | Seven original snapshot obligations, thirteen adapter boundaries, four tokenizer semantic controls and eight API probes completed. |

V4 and V5's complete original evidence bundles, original terminal/start records
and original result notes are preserved under `previous/`. Compression is
lossless; the verifier checks the exact uncompressed bundle hashes and every
embedded member. Their old findings and timestamps have not been rewritten.
The earlier V3 transfer failure also remains in its
[original record](../system-audit-20261209-a04f/phase6/runtime527/acquisition/FAILED_RUNTIME527_V3_TRANSFER_ZH.md).

V6 used the original stable key
`chain-a04f-runtime527-v6-offline-ai395-01` once, with `reused=false`. The
HeptaRuntime terminal record reports succeeded, exit 0, complete durable output,
no truncation and no timeout. The runner's summary elapsed value is
33.552826314 seconds; this is a control run, not a throughput benchmark.
The observed cgroup had `cpu.max=100000 100000`,
`memory.max=2147483648` and affinity `[0]`, under the original 600-second
supervisor ceiling. Final private files plus the original shared archive and
evidence bundle totaled 1,647,465,698 bytes, within the 2 GiB final check.
The disk check is an end observation, not a filesystem quota.

The run independently verified the 47 original cached payloads, installed the
exact 46 model-runtime packages plus the pinned pip bootstrap through local
hash-checked wheel URIs, completed `pip check`, checked exact package versions,
then ran all 32 controls. No pretrained model was downloaded. The fixtures use
small deterministic untrained BF16 tensors, actual FP32 forwards and a small
LoRA update. Finite gradients and a successful local adapter round trip do not
establish useful learning.

All 14 source members, 47 cached payloads, the archive, and the pinned interpreter
executable and shared library were rechecked at completion. These are bounded
point-in-time checks, not continuous host attestation or hashing of the entire
interpreter distribution. [Publication source matching](publication-source-match.json)
checks that all 14 applied repository files match the executed capsule exactly;
the nine preexisting source members remain unchanged.

## Exact identities and command

| Input or output | Bytes | SHA-256 |
| --- | ---: | --- |
| Executed runner | 29,995 | `bc727a15e5374257b3561f93a76a6025beff956ec333e0bb3463014fda254133` |
| Source capsule | 388,077 | `a9c1c161cf7c398bebe968992cbdabcaec637aa06e54190b06c2515018cd4feb` |
| Original offline cache ZIP | 254,280,682 | `0f7bcbef04178a197465ccd2d9cfade5d9d7e1e9a6e162187ad30c017d4c1c33` |
| Complete outer stdout | 77,884 | `544b624281ead02c75bf597bbe363bd5e20e65ac109d9264508f78ada5ab2deb` |
| Original V6 evidence bundle | 1,251,659 | `7ee6dd377912481b808335a9229c253ee65eb242e0ebcc9f019cda20414b8299` |
| Original V4 evidence bundle | 1,244,853 | `083a205b01cb941c841d09b90e08291f94dbf50c6668968b5fed28b3d4d1832b` |
| Original V5 evidence bundle | 1,398,588 | `df3da01b20f90c7873c8a5718770df00c31a6c0113bd09ea87d3b24df8450bc9` |

The actual HeptaRuntime call used host `ai395` and executable
`/home/qq/.local/share/uv/python/cpython-3.12.16-linux-x86_64-gnu/bin/python3.12`:

```text
argv = [
  "-I",
  "/home/qq/chain-a04f-runtime527-offline-source-06/run_runtime527_cpu312_offline_v6_once.py",
  "0f7bcbef04178a197465ccd2d9cfade5d9d7e1e9a6e162187ad30c017d4c1c33",
  "254280682"
]
stdin = exact decompressed source-capsule.json.gz bytes
cpu_quota_percent = 100
memory_max_bytes = 2147483648
nice = 10
timeout_seconds = 600
idempotency_key = chain-a04f-runtime527-v6-offline-ai395-01
```

The runner and source capsule retain their original internal names and task
identities. The already-used identity must not be replayed as new work. The
original artifact remains on AI395 under
`/home/qq/chain-a04f-runtime527-offline-cpu312-06/`; wheel/cache bytes are not
duplicated in this publication. Outer stderr is empty; the full child test
stdout/stderr and all 29 retained members are inside the V6 bundle.

## Cloud priority and scope

Before V6, a new short tomas Colab inventory actually executed through
HeptaRuntime. It found default CPython 3.13.18 **and** an installed CPython
3.12.3 x86_64 interpreter with glibc 2.39. It did not install packages or run
model controls. The new request
`trnm-6e512ffe-runtime527-cloud-cpu312-inventory-tomas-01` was collected and
its task-owned runtime release was confirmed. No old unknown request was replayed.

That cloud interpreter is not the exact frozen 3.12.16 executable/shared-library
identity or the V6 supervisor contract. The deployed router also explicitly
rejects Colab private-input manifests, so the existing complete offline archive
cannot be mounted through that contract. The [cloud records](cloud/router-receipt.json)
and [source-based boundary](cloud/original-contract-observation.json) preserve
these facts. Cloud CPython 3.12 availability is not declared blocked. A separate
cloud execution would need its own input/resource/interpreter contract; no
second cloud model run is attributed to this result.

## Independent readback and remaining gates

Run the read-only verifier from this repository:

```text
python3 evidence/runtime527-v6-20261210/verify_evidence.py
```

It validates retained file hashes, all bundle members, original failure counts,
V6 expected/started test identities, publication source bytes and immutable
profile boundaries without importing Torch or rerunning a model. The
[independent validation receipt](independent-validation.json) records the
separate full readback already completed during collection.

The frozen profile and lock still contain their pre-execution preparation
labels and zero executed counters. Those input bytes were intentionally kept
identical to the executed capsule; this evidence supplies the later observation.
`qualification=false` and `active_installation_entrances_migrated=false` remain
current boundaries. There is no full pretrained-model qualification, automatic
GPT2-path equivalence, aarch64/GPU validation, P2P-to-loader integration, ordinary
Hepta CURRENT/resource/FinalUse trace, useful learning, independent WAN custody
or production activation established here.
