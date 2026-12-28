# Current CPU model runtime v2

This separate experimental entry point targets CPython 3.12 on Linux x86_64,
Transformers 5.10.2, Hugging Face Hub 1.5.0, and the complete 46-package closure
in `scripts/ci/model-runtime-current-cpu-v2-requirements.txt`. The profile is
`research-only-HOLD`. It does not replace the original CPU requirements,
seven-core strict-v1 profile, existing loader, historical source locks, or any
previous execution result.

The original loader rejects the actual Transformers 5 configuration because
it requires top-level `rope_theta` and `rope_scaling`. In the new version,
default RoPE is represented as `rope_parameters`. This entry point accepts one
explicit, fully specified, untrained tiny Llama configuration: one layer,
hidden size 8, intermediate size 16, two attention heads, one key/value head,
vocabulary 32, context 128, and default RoPE with theta 100000. Other fields,
dimensions, model families and RoPE policies refuse. This is not an adaptation
or qualification of the pretrained SmolLM model family.

The new tokenizer is the explicit generic fast tokenizer with a synthetic
WordLevel fixture. It does not claim that the historical GPT2 tokenizer or a
pretrained tokenizer has migrated. Configuration, generation configuration,
tokenizer bytes and dense BF16 tensors come from one immutable local snapshot
using the unchanged checked byte-capture helper. Loading uses eager CPU FP32
execution. The v2 binding records the new profile, dependency lock and source
identity, plus loaded configuration and tokenizer state; it is local readback,
not a remote proof of execution or code attestation.

The new ordinary controls exercise local loading against the official loader,
greedy decode, dense safetensors roundtrip, PEFT factor serialization/copy, and
a real gradient update with the backbone unchanged. Two additional small
configuration controls retain the original profile refusal and reject unknown
v2 configurations. These are newly named v2 controls, not reruns or repaired
results of the original five model cases. No pretrained download, advisory
input, GPU, public network test or production activation is needed.

## Run in a separate environment

```sh
python3.12 -m venv --without-pip .venv-current-cpu-v2
python3 -m pip --python .venv-current-cpu-v2 install --require-hashes --only-binary=:all: -r scripts/ci/model-runtime-current-cpu-v2-requirements.txt
TRNM_CURRENT_CPU_V2_TESTS=1 HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 .venv-current-cpu-v2/bin/python -m unittest discover -s scripts -p test_llm_current_cpu_v2.py -v
```

The external pip controller must support `--python`; it is not part of the
model environment. The runtime requires the exact declared package set and
versions. The hash-locked installation checks wheel bytes; the runtime version
check alone does not authenticate all installed package code. A vulnerability
metadata scan covers 45 registry pins and explicitly skips the Torch CPU
direct URL; it must not be described as a full 46-package security proof.

Passing these controls establishes only the exercised tiny CPU behavior. It
does not establish model quality, distributed training, deterministic
cross-platform consensus, full pretrained-model compatibility, or historical
authority acceptance. Expansion to another model or runtime needs a new
explicit configuration boundary and its own recorded validation.
