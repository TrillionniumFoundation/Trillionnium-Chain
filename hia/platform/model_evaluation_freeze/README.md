# Native development evaluation freeze Value

This component implements the pure `public_evaluation::freeze` step reached by
the original tag24 handler in `pon_executor.rs`. It targets the original
`linear-model-evolution-dev-v5` model profile with
`native-public-evaluation-quorum-dev-v2`, a 128-block round, classic evaluation
storage revision 3, and no selected task-window owner. It returns the complete
original frozen evaluation Value as compact JSON bytes, including the complete
plan, generation context commitment and evaluation round commitment.

The HIA machine function performs roster normalization, author removal,
exclusion intersection, quorum calculation, field construction, decimal and hex
formatting, SHA-256, and publication. Python only authors source, supplies test
inputs and observes machine execution. The SHA-256 function bodies are copied
verbatim from the existing Core-admitted `sha256_stream.hepta`; source admission
regenerates and checks the entire component and that original dependency.

## Exact original sequence

The first semantic check is the candidate period: the height's round offset must
be at most 15. The author must then be a string. Original configuration
evaluators become a sorted, duplicate-free set with that author removed. The
outer freeze checks 2 through 16 remaining entries before `configure_plan`
validates roster identities. The quorum step then requires 3 through 16 entries
and at least `ceil(2 * count / 3)` nonexcluded entries. Only roster members enter
the disqualified set; repeated exclusions and unrelated strings have no effect.

The parent hash is checked while constructing the generation context, before
`validate_plan` checks the author identity. An invalid author string and a
non-string author therefore produce different original errors. The full corpus
also preserves the two-entry invalid-roster precedence, candidate-period
precedence, and exclusion/quorum precedence over parent/author failures.

The generation hash retains the original
`native-public-evaluation-generation-v2` domain and ordered network, parameters,
family, model/task contract, dataset, parent and generation values. The round
hash uses `native-public-evaluation-round-v2` over the complete compact JSON plan.
Both retain the original PON length framing. The HIA writer emits every key in
the same sorted order as the original `serde_json::Map`.

## Typed private input and output

`f0(readbuf, mutbuf, mutbuf) -> u32` receives three disjoint caller-owned spans.
The input header is `MEF00001` followed by eight little-endian u64 values:
height, maximum score, evaluator input count, exclusion input count, author
type, author byte length, parent type and parent byte length. Eight consecutive
32-byte fields follow: network, parameters, family, model/task contract,
dataset, candidate, artifact and components root. Then come 64 bytes for author
and 64 bytes for parent. Each evaluator and exclusion record is a little-endian
u64 byte length followed by a 64-byte padded string slot.

Input lists may each contain up to 32 entries; duplicate removal and author
filtering precede the original semantic roster bounds. String slots contain
0 through 64 ASCII bytes and zero padding. Type 0 means string. Types 1 through
9 carry the diagnostic Values null, false, true, unsigned zero, signed minus
one, float 1.0, empty array, empty object and absent field, respectively; their
length and bytes must be zero. These types retain original Value distinctions
when author or parent is invalid. Noncanonical framing is refused locally.

Successful caller values match the typed fields produced by model admission:
artifact and components root are lowercase hex strings from their 32-byte
fields, maximum score is u64, and author/parent are lowercase 64-byte identities.
This is not a generic replacement for every possible JSON artifact, score,
configuration, evaluation profile or task-window selection. Those broader
domains remain separate work.

Output capacity is at least 4,104 bytes and scratch at least 12,288 bytes.
Success publishes an eight-byte little-endian JSON length followed by exactly
those complete Value bytes. Spare output and scratch beyond the required extent
remain unchanged. Every local and original semantic refusal preserves the
entire input, output and scratch. Codes are:

| Code | Meaning |
| --- | --- |
| 0 | Complete original frozen Value produced |
| 1 | `PUBLIC_EVAL_CANDIDATE_PHASE` |
| 2 | `PUBLIC_EVAL_STATE` |
| 3 | `PUBLIC_EVAL_ROSTER` |
| 4 | `PUBLIC_EVAL_RECORD_KEY` |
| 100 | Private malformed frame |
| 102 | Private output/scratch capacity |
| 103 | Internal materialization/hash invariant |

## Authority and State integration remain open

Network, parameters, dataset, roster, exclusions and the other configuration
fields are explicit ordinary caller values. Producing internally consistent
commitments does not authenticate installed configuration, observed branch
state, external task ownership or independently administered evaluators.

This component has no State or View handle, no second process that claims to
share the model owner's heap, and no contribution insertion. The previously
qualified `model_state_owner` directory stays unchanged. Its existing ELF has
only 6,668 bytes of remaining capacity; this separate machine module does not
claim to fit into that image.

A future same-process integration must link this pure function behind an owner
phase transition, derive its inputs from the actual retained contribution and
installed configuration, retain the real exclusion reads, and insert the
returned Value using that same owner's private heap. That successor should use
a separately captured composition and deduplicate shared SHA/Value helpers;
the existing owner source fence and historical qualification stay intact.
Until that actual composition is implemented and compared, installed-config,
State integration and complete Node tag24 flags remain false.

## Source-bound qualification

The original adapter calls the complete unchanged public Rust `freeze`
function, its real `configure_plan`/`validate_plan` path, and original round
recomputation. It links the entire original `trnm-mvcc-fee` crate built from an
isolated exact copy with its locked offline Cargo graph and unchanged default
development profile. No production Rust body is extracted, replaced or copied
into an alternate implementation. The adapter merely reconstructs typed input
Values and serializes the function's actual result.

The 210 original cases cover author presence/absence, duplicates and unsorted
inputs, every roster size through 18, all admitted quorum thresholds, exclusion
overlap/duplicates/outsiders, round edges including u64 endpoints, original
string versus Value types, error ordering, u64 score endpoints, independent
context fields and 80 deterministic roster cases. Both stock native emitters
must match every original status and every byte of every successful Value.
Seventeen malformed-frame controls and four capacity/precedence controls run on
each native backend. This corpus alone is not a qualification pass.

The qualifier retains complete original build/runtime streams, exact native
worker request/response/error streams, independent native libraries, source
identities, compiler identities and final source/binary fences. Failures remain
in their original output directory. Successful original artifacts from other
components are not used as this component's result evidence.

```sh
python3 -B -m unittest hia.platform.model_evaluation_freeze.test_integrity
python3 -B -m hia.platform.model_evaluation_freeze.qualify \
  --output /absolute/fresh/model-freeze-evidence \
  --target-dir /absolute/exclusive/model-freeze-cargo-target
```

General `hia/tests` unittest discovery also runs the complete gate through
`test_model_evaluation_freeze.py`; it does not substitute the source-integrity
tests or a previous report. The wrapper asserts 210 actual original cases, 420
native comparisons, 21 local controls per backend and clean final source fences.
Its default temporary output has its own exclusive Cargo target. Setting
`HIA_MODEL_EVALUATION_FREEZE_EVIDENCE` to a fresh absolute directory retains the
complete gate output for CI artifacts. Without that setting, any failure still
preserves raw streams, reports and retained reference/native binaries in a
separate reported failure directory. Existing CI shard limits are unchanged.

Use the existing pinned HIA variables, `PYTHONDONTWRITEBYTECODE=1`, and the
toolchain on `PYTHONPATH`. Original compiler/profile environment overrides are
refused. Authoring output belongs in a new external directory:

```sh
python3 -B hia/platform/model_evaluation_freeze/authoring/generate.py \
  /absolute/fresh/model-freeze-authoring
```
