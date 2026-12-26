# Fixed public SmolLM current CPU v3

This opt-in research entry point addresses the exact public SmolLM2-135M material
already pinned by the repository. It uses the separate, hash-locked Transformers
5.10.2 / Hugging Face Hub 1.5.0 CPU package closure. It does not replace the old
strict-v1 CLI, change its dependency profile or reassign any historical result.

The parent tiny current-v2 profile remains tiny-only. V3 reuses its exact
46-package environment check, not its model configuration, load function or
test qualification. The profile is `research-only-HOLD` and grants no consensus,
reward, production, remote-execution or model-quality authority.

## Material and configuration

`config/pon/model-runtime-smollm-current-cpu-v3.json` binds the original seven
public files, original Hugging Face revision, exact helper sources and package
profile. The 269,060,552-byte public BF16 safetensors file must match its existing
SHA256 pin. The loader does not download files or accept substitute weights.
The original bounded byte capture supplies every parser input once.

Only the exact pinned original configuration is accepted. The explicit mapping
preserves its execution fields, selects default RoPE theta 100000, requires no
scaling or interleaving, and maps storage metadata to the 5.10.2 representation.
The architecture/class hint, legacy marker, JavaScript cache metadata and old
producer-version string are not forwarded as execution options. The full mapped
configuration has a fixed canonical hash. Unknown fields and other model
families refuse. A named adapter passes the derived configuration to the
unchanged byte loader; the original manifest is never rewritten to claim that
it contained the derived bytes.

## Limited tokenizer contract

The fixed backend includes the complete Sequence(Digits, ByteLevel) pre-tokenizer,
BPE fields, 17 added-token IDs and all flags, decoder and null post-processor.
The retained tokenizers 0.22.2 serializer represents the original 48,900
space-delimited BPE merge strings as two-element arrays. V3 checks every pair,
its rank and an exact reverse join, then fixes the canonical hash of the entire
expected parsed backend. No other source field is normalized or excluded.
The v3 wrapper constructs directly from its serialized bytes, without automatic
class selection or vocab/merges reconstruction. In exactly 5.10.2 the generic
constructor adds an identity TemplateProcessing post-processor. V3 accepts only
that exact constructor difference, restores the original null value using the
public backend API, and compares the entire resulting serialized backend.
It also binds the JSON-external `encode_special_tokens` and
`split_special_tokens` flags to false, plus BOS/EOS defaults, named and extra
special tokens, exact template bytes, cleanup, prefix and side settings.

Supported calls are the fixed original caller's scalar interfaces:

- `encode(str, add_special_tokens=False)` returns a list of integer IDs.
- `decode(list[int], skip_special_tokens=True, clean_up_tokenization_spaces=False)`
  returns text.
- `apply_chat_template` accepts exactly one user message and requires
  `tokenize=False, add_generation_prompt=True`.
- `len`, BOS/EOS/pad IDs, template and backend readback are available.

There is no generic forwarding, batch API, tensor return, padding, truncation,
arbitrary chat-role API or whole GPT2Tokenizer-class compatibility claim.
Unexpected keywords and unsupported options refuse. Readback checks the full
state before and after supported calls. It is a local consistency observation,
not a tamper-proof object or a remote attestation.

## Explicit caller wiring

The new entry point is `scripts/llm_smollm_current_cpu_v3.py`. Its `load` and
`make_contract` are new, named functions with a distinct binding. It does not
fabricate the historical `_trnm_base_material` binding, patch global functions,
relax old architecture guards or silently select a new environment.

The unchanged `llm_runtime_pilot.contract_from_inventory` validates the original
material-derived architecture and FP32 backbone root. The new plan uses the v3
profile and caller-source hashes, so its research contract has a new identity.
The family file supplies material constants and retains all its original HOLD
flags; its historical execution qualification is not inherited.

`decode_existing_caller` explicitly routes the newly loaded objects through the
unchanged `llm_runtime_pilot.prompt_tokens`, `decode` and `decode_tokens` for a
bounded public fixture. The separate opt-in controls also exercise unchanged
`insert_lora`, one ordinary `train` step, and `copy_tensor_material`. This does
not migrate all nine original tokenizer call sites, default worker entry points,
parent-step plans, admissions or release/quality protocols.

```sh
python scripts/llm_smollm_current_cpu_v3.py \
  --materials /absolute/path/to/verified-public-snapshot \
  --output /absolute/path/to/new-current-v3-observation.json
```

The output is create-only. One fixed training fixture is decoded for two tokens;
there is no default training or activation. For the separately named controls:

```sh
TRNM_ACTUAL_SMOLLM_CURRENT_V3_TESTS=1 \
TRNM_SMOLLM_CURRENT_V3_MATERIALS=/absolute/path/to/verified-public-snapshot \
PYTHONPATH=scripts:formal/pon-nakamoto-v1 \
python -m unittest -v test_llm_smollm_current_cpu_v3.ActualSmolLMCurrentV3Tests
```

These cases must be reported as new v3 observations. They are not re-executions
of the historical five cases, the tiny seven controls or the untrained 135M
shape experiment. A matching dependency feed, finite forward result or one
gradient step is not a model-quality or decentralized-evolution qualification.
