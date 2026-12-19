# Explicit captured-backend tokenizer contract v2

Status: a callable, opt-in research interface with a completed fourteen-method
functional control run. It does not replace the default runtime loader, the
old signed tokenizer contract, ordinary Hepta consumers, or any FinalUse gate.
The earlier Transformers 5.17 result remains **41 pass / 1 tokenizer-state
failure**; the original test and expected result were not edited.

## Authority and version selection

The complete captured `tokenizer.json` defines the backend algorithm. A declared
`GPT2Tokenizer` or `GPT2TokenizerFast` selects the already admitted fast wrapper;
it does not authorize rebuilding the captured model, pre-tokenizer or decoder
from a class-specific vocabulary conversion. This differs explicitly from the
legacy `AutoTokenizer.from_pretrained` path oracle that reconstructed BPE and
ByteLevel for the original WordLevel/WhitespaceSplit fixture in Transformers
5.17.0. The correct captured fixture IDs `[3,4,5,3]` are retained.

The new profile is `trnm-captured-backend-gpt2-wrapper-v2`. Its contract schema
is `trnm-tokenizer-material-and-semantics-contract-v2`; its state schema is
`trnm-tokenizer-backend-and-wrapper-state-v2`. State and contract hashes each
use `trnm-tokenizer-loaded-state-v2` and
`trnm-tokenizer-material-and-semantics-contract-v2`, respectively, each followed
by NUL and canonical JSON bytes. Canonical JSON sorts keys, uses compact
separators and ASCII escapes, rejects nonfinite numbers, and has no final newline.
These bytes cannot substitute for `pon-tokenizer-files-and-behavior-v1` in an
existing signed object. A future runtime migration needs its own explicit
contract and source-bound consumer execution.

This version admits Transformers **5.17.0** and Tokenizers **0.23.1** only.
Other versions fail the guard; they are not silently treated as equivalent.
No package was downgraded or installed for the recorded run. No global class,
method or tokenization behavior was monkeypatched.

## Two real entry points

The implementation is [llm_tokenizer_contract_v2.py](../../../../scripts/llm_tokenizer_contract_v2.py).

```python
from llm_tokenizer_contract_v2 import PROFILE, from_directory, from_material

loaded = from_directory(
    directory,
    profile=PROFILE,
    public_files=complete_pinned_roster,
    model=expected_model,
    revision=expected_revision,
    weight_sha=expected_weight_sha256,
)
ids = loaded.encode("alpha beta gamma alpha", add_special_tokens=False)
text = loaded.decode(ids, skip_special_tokens=False)
prompt = loaded.render_chat([{"role": "user", "content": "alpha beta"}])
receipt = loaded.contract()
```

`from_material` takes a complete immutable `BaseMaterial` plus the same keyword
arguments. It rechecks the exact roster, all member bytes/lengths/SHA256 values,
manifest, model, revision and weight pin. The dataclass is data, not an admission
capability. `from_directory` calls the unchanged descriptor-bound `base.capture`
on the entire roster, then uses the same semantic construction. It does not
reopen material files after capture or invoke `AutoTokenizer` discovery.

Pins select exact input bytes; caller-selected pins are not automatically an
authorized model root. Neither factory nor receipt grants execution rights.

## Admitted composition and checks

The loader independently composes the expected backend through the Tokenizers
API and compares its complete serialization to the actual wrapper result.
Declared added tokens must retain their exact IDs and properties; metadata
already present at an ID must agree. Named and extra special tokens and the
special-token map must agree with the declarations. When no post-processor was
authored, the profile adds an identity single/pair processor. An authored
post-processor is retained.

The profile rejects unlisted constructor/path options, other wrapper classes,
persistent backend padding/truncation, explicit add-BOS/EOS constructor flags,
and unsupported prefix-space, cleanup or split-special settings. Supporting
additional legitimate policies requires a separately reviewed extension; no
fallback conceals an unsupported policy.

The checked state contains the complete serialized backend and the admitted
wrapper class, named/extra special tokens and IDs, input names, maximum length,
padding/truncation sides, cleanup, split-special, add-BOS/EOS, prefix-space and
chat template. Every provided encode/decode/chat operation checks state before
and after use. Material identities, actual dependency versions and that loaded
state hash are included in the v2 receipt.

This is a single-owner local interface. The check does not enumerate arbitrary
Python hidden state, replaced methods, concurrent mutations or unsupported HF
APIs; it is not an in-process adversarial sandbox. It serializes the complete
backend on each check. Material validation includes the whole weight file.
These are real costs, not constant-time reads or measured production throughput.

## Recorded first execution

[The original new control source](../../../../scripts/test_llm_tokenizer_contract_v2.py)
uses the unchanged original `tiny_material` constructor and complete seven-file
material, including genuine tiny BF16 safetensors. A tiny untrained model is
constructed to produce that fixture; no forward pass, training, pretrained
model experiment, original 42/82 suite or full pilot was rerun.
The unchanged fixture uses the runtime's model/revision labels with its own tiny
weight hash; those labels do not attest that pretrained SmolLM weights loaded.

The first bounded execution completed **14 methods, 0 failures, 0 errors,
0 skips**. Unittest reported 16.022 s; the containing runner reported
17.641079888 s. These are functional-validation times, not token generation
latency or model throughput. The process exited 0, and source, lock,
installation, four dependency-source identities and repository state were
unchanged. The loaded WordLevel backend also matches the historically retained
correct captured backend exactly.

The controls include both entry points and an independent Tokenizers reference;
explicit WordLevel IDs; a nontrivial authored BPE normalizer/decoder/processor;
wrapper aliases; capture-versus-later-path changes; whole-roster validation;
invalid material/context/options/token metadata; and twelve components of
loaded-state drift. The original base loader and old test bytes were unchanged.

The run retained CPU 60 s, wall 120 s, AS 8 GiB, per-file 4 MiB, nofile 256 and
core 0 limits, each reduced against existing process limits. The public
[validation record](../../../../evidence/tokenizer-captured-backend-v2-20261219-8d0f/validation.json)
is an explicitly derived summary. The
[native unittest log](../../../../evidence/tokenizer-captured-backend-v2-20261219-8d0f/native.stderr)
and [observations](../../../../evidence/tokenizer-captured-backend-v2-20261219-8d0f/observations.json)
are original bytes. The private complete packet retains all original commands,
terminal records, the earlier TLS read-only failure, its recovery, and the
historical tokenizer failure. Account directory paths are not copied into this
public summary.

## Remaining integration boundary

Passing this profile does not turn the old test into 42/42 or migrate the default
runtime. The next consumer must load the complete fixed model, bind actual model
and tokenizer state under a new runtime namespace, and perform a constrained
real decode using those objects. It must not manufacture an issuer or a
FinalUse grant. Ordinary Hepta loading, deployment, model quality, post-quantum
qualification and overall system readiness remain separate unresolved gates.
