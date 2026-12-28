# Isolated Transformers 5.27 CPU research source

This is a dormant, explicit research adapter, not an active runtime migration,
a training/selection route, or a model, provider, settlement, adoption, or
FinalUse qualification. No current runner, installation entrance, CI opt-in,
consensus source, owner authority or existing dependency lock is changed.

## Original source identity and retained failure

The original research source is from public Chain commit
`c8cdaf300e5d690c890e6811e90ad783f03c8763`. The original static configuration
`config/pon/model-runtime-transformers527-cpu-candidate-v3.json`
and original isolated lock
`scripts/ci/model-runtime-527-cpu-requirements.txt` are retained byte-for-byte.
The configuration's `isolated-adapter-candidate-not-installed` status and
`model_tests_executed=false` describe the original snapshot, not a live
inventory or a claim of completed full-model execution. The scoped fresh
observation below does not alter them or the original model qualification.

The isolated lock SHA-256 is
`b268444fae314544ac776aca7b0c84aaa8bb3be559aa69fe6c9fb04d586b9e3a`.
The exact official x86_64 CPython 3.12 wheel closure was acquired and
hash-verified. Its first direct Torch download timed out
(`2fe0595e460b5aa7d672644588b4ffb12b46afbaee8fa36f8c2e2d4ee2753330`);
the same official wheel was subsequently obtained with SHA-256
`7417d8c565f219d3455654cb431c6d892a3eb40246055e14d645422de13b9ea1`.
Transport to a local file URI preserved the wheel identity and all original
version/hash constraints. The 46-wheel list SHA-256 is
`a800e83bc298041537eceae8b2cf44c16fe7325a3273f8b3fc3f93a0ce94fdaf`.
The isolated install output SHA-256 is
`e25c4f0e19ae1131260e00ee3f26d5b025fbe2d1b92bba005519d20920eb7059`;
the installed version list SHA-256 is
`3e772deeb2b0bb81cc86a0e7da854a8011fb85694e0895d997865ddb9afa8e5c`.
The installation passed dependency consistency checks. No private model,
parent, capture, material, or adapter data was used or republished.

The first eight original migration probes passed; the first 24-control
attempt had a sparse-source setup error (the original public wire oracle
was missing): raw SHA-256
`94a006d89784598bc57a5e8f003d3828aa2f777bce90805beb672b34a2a29217`.
The complete original 15-source manifest SHA-256 is
`1c074abeb4e488b2f6dfaa4e8e62b022c2ebe00c6d6bafd1051213d041e17145`.
With that exact source and exact wheels the original migration probes passed
8/8 (`c11e84c3dee1f5d06c6fcb86ff4bf2045d410bfdbd8955d78c112d3e4cd41662`),
but the original tensor suite passed 23/24, with one actual failed
wrong-shape negative control
(`d1f906cd51d295c9a3ae90efa76a98f5c64a8278180bf375559fb564f7946389`).
That failure is retained, not overwritten or reclassified.

The original fixture selected the first tensor returned by the unordered
Safetensors loader and flattened it. An independent real replay of the same
tiny source bytes found 9/24 first tensors were already one-dimensional:
flattening was a no-op. A deterministic matrix target really changes
`[32, 8]` to `[256]` in all 24 observations
(raw SHA-256 `80d7ff10eae31c302ad77cc9b9ccf06be09a77739a3fe7319b7b2a8203d5bf2d`).
The only change is a test-fixture correction to choose a matrix
deterministically and assert the mutated shape differs. All five original
negative inventory controls and the loader itself remain intact. The original
test blob is `d73c01a84ddf3cc48d0be50d6c27a57f6a93fdd7`;
the corrected test blob is `dda3326d6ea26a4f5d5ca0fb173d45f0acfc2a13`.

## Reproducing this bounded source profile

Use a new isolated CPython 3.12 Linux x86_64 environment, not the active
service or historical runtime environment. Install only the reviewed
`model-runtime-527-cpu-requirements.txt` hash-locked binary wheels.
Verify the exact source dependency graph and package inventory before any
test, then run both modules explicitly with the isolated Python:

```sh
export TRNM_TRANSFORMERS527_TENSOR_TESTS=1
export USE_HUB_KERNELS=0 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python -B scripts/test_model_runtime527_candidate.py -v
python -B scripts/test_llm_base_material_527_v3b_torch.py -v
```

An absent opt-in or dependency is not a pass. These tests create tiny local
deterministic Llama tensor/tokenizer fixtures using the exact candidate
libraries. They do not download model weights, execute remote model code,
load an original user's adapter, or confer authority. The x86_64 observation
does not establish the aarch64 path or any full public model result. Keep the
legacy automatic tokenizer mismatch and its original historical identity
distinct from this explicit backend-binding profile.

## Fresh isolated synthetic observation, 2026-12-26

On an independent physical Linux x86_64 CPython 3.12 environment, the exact
same installed version inventory was reused for the separate corrected
fixture source manifest (SHA-256
`cf7e5ac644f3e3a6e60cbbbfc805e49ad45c47bcb61d6f6cdf0390df1c3eee95`).
Fourteen original source files were unchanged (the original test before
the correction remains in the donor ancestry). The exact complete local
15-file source manifest was verified before and after both commands, and
the original failing source checkout was separately verified unchanged.

The actual native-library synthetic execution completed with both original
module processes exiting zero:

| Explicit original test module | Actual passed | Failed | Skipped | Raw output SHA-256 |
| --- | ---: | ---: | ---: | --- |
| Runtime migration controls | 8 | 0 | 0 | `b338d91aeef74243ffcd26c118655c078b88d75c51b7beb25d9b2b641775088b` |
| V3b real tensor/tokenizer/binding controls, corrected negative fixture only | 24 | 0 | 0 | `c925ea5eb5750e25e825b19e29d2d5f1710299c9a416591777985c415a2de18c` |

These controls exercise real BF16-to-FP32 loading, deterministic local forward
execution, tokenizer backend preservation, object and bytes mutation
refusals, hidden rotary/kernel boundary refusals, finite LoRA gradients and
local adapter round-trip. The original 23/24 negative-fixture failure remains
separate in the record above. All model efficacy, native service, activation,
production, admission, independent custody and FinalUse claims remain false.
