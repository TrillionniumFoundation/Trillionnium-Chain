# Native Hepta dense-head numerical consumer — candidate checkpoint

Status at this commit: **Linux execution not yet validated; UNSETTLED**. This
checkpoint preserves the exact proposed consumer and failed build observations
before continuing on a Linux host. The original Chain main and all activation,
independent-utility and reward gates remain unchanged.

## Concrete gap and candidate

Hepta's native producer emits `cell-head-affine-q24-v1` JSON bytes. Chain's
`cell_native_v1::VerifiedCell` replays a different stateful int257 model, while
`model_source_composition_v6` loads binary ILM2 integer models. Neither is a
decoder for the dense Hepta artifact. A schema rename, cast or Boolean field
cannot join these model families.

The candidate adds a standalone Rust example within the existing
`trnm-pon-node` package. Its private codec preserves the upstream artifact field
order, exact canonical JSON bytes, head-digest domain, identity-encoder digest,
ordered-action binding tuple and i128 Q24 arithmetic with division toward zero.
The library/Node intake has no new entry point. The example opens no Node, owner,
journal, checkpoint or payment store.

The four upstream fixture files are byte-identical to Hepta commit
`19abea1ce8eada2716361c87f8113f1af3b7c227`; all hashes and original Git blobs are in
[PROVENANCE.json](../../trillionnium/crates/trnm-pon-node/tests/fixtures/hepta_dense_head_v1/PROVENANCE.json).
The 659-byte candidate has SHA256
`10b17ffaa25088dbb610bd91d4e942af6755470c6fa2b743e5e1e16e06b91f50`.

Separately, the actual parent and published candidate from the current native
Hepta attempt were read through their original Artifact-owner payload paths.
Both match these fixtures exactly, and the candidate also equals that attempt's
`actual-candidate.json`. This is an observation of actual retained bytes.
The original Memory grant has expired and the test withdrew an ancestor dataset.
These bytes therefore establish historical material for numerical replay, with
no current source permission. The actual producer source was base 19abea1 plus
a recorded patch, with tested codex-rs tree
`f92c4da2b5b56b89f9792234228db60a2b1323c8`; it is not described as an unmodified
19abea1 execution. See [producer source](NATIVE_PRODUCER_SOURCE_AT_ATTEMPT_05.json).

## Minimal executable contract

The caller retains the exact SHA256 of `replay-contract.json` before dispatch.
The consumer checks that pin and the complete original parent/candidate byte
pins. The contract carries the original source-profile digest, ordered action
IDs, original Hepta parent/candidate binding digests, and the bounded input rows.
It carries no permission, correctness label, training-success score, final-use
or eligibility flag.

The mathematical pair must have the same Cell ID, encoder and dimensions;
candidate generation must equal parent generation plus one without overflow.
The value row, uncertainty row and abstention threshold must remain unchanged
for this action-only transition. The identity-coordinate ABI is recomputed from
the original source profile and width. Changing action order invalidates the
original binding even when model bytes remain identical.

The consumer validates every complete head before use and every complete input
row before arithmetic. Unknown/duplicate fields, floats where integers are
required, alternate canonical encodings, oversized bytes, shape/range errors,
bad head digests, wrong source coordinates and mismatched bindings fail.
Output-range errors and negative uncertainty fail; they never become zero
scores. The maximum pair execution is 64 rows, each at most 256 features and
16 actions plus the two frozen auxiliary rows.

Run from the Chain repository root on a supported Linux build:

```sh
cargo test --locked --manifest-path trillionnium/Cargo.toml \
  -p trnm-pon-node --example hepta_cell_head_replay

cargo run --locked --profile test --manifest-path trillionnium/Cargo.toml \
  -p trnm-pon-node --example hepta_cell_head_replay -- \
  trillionnium/crates/trnm-pon-node/tests/fixtures/hepta_dense_head_v1/replay-contract.json \
  b0320db9b7698002f833a8ea66b4a85bdd846836b77892b6848d8e777dc2f5be \
  trillionnium/crates/trnm-pon-node/tests/fixtures/hepta_dense_head_v1/parent-artifact.json \
  trillionnium/crates/trnm-pon-node/tests/fixtures/hepta_dense_head_v1/candidate-artifact.json
```

The API returns a numerical report only. Its type is not deserializable and has
no authorization, adoption, usefulness or payment field. A zero-gain consecutive
generation can legitimately replay successfully; that is covered by a regression
so successful replay cannot be mistaken for a useful-learning acceptance.

## Verification at this checkpoint

- Project preflight passed on the allowed development branch with 26 packages.
- The new source was formatted with native Rust 1.95.0 on macOS.
- The first offline build refused a missing pinned bitflags 2.11.0 dependency.
- The subsequent locked build downloaded the exact dependencies, then failed in
  existing `growth_reservation_io.rs`: Darwin dev_t/mode_t differ from Linux
  metadata types. The new example did not execute. The existing SQLite boundary
  also reports macOS UNQUALIFIED. Both original logs are retained; no platform
  guard or unrelated filesystem logic was changed.
- The eight authored Rust regressions remain **unexecuted** at this checkpoint.
- Actual cloud source checks observed all 2,650 declared current-source paths
  with status HOLD and `source_revision_bound=false`; 18 existing negative
  source-integrity tests passed. Raw cloud logs are not available in this
  checkpoint following another execution-environment disconnect. Their observed
  results are distinguished from the preserved Mac logs in RESULT.json.
- The distributed source inventory is regenerated for the nine new source/data
  paths. Its existing current-source pin and the map/snapshot pins are refreshed
  exactly. Historical frozen pins, path rosters and all qualification flags stay
  unchanged. A stale inventory pin was observed to refuse before the refresh.

## Required acceptance beyond arithmetic

| Boundary | Present meaning | Remaining requirement |
| --- | --- | --- |
| Model parent | Full byte identity, same family, generation and frozen-row relation | Original authorized training journal and model-owner lineage; arithmetic alone does not prove the fit process |
| Chain parent | No Chain parent is created by this example | Native Node-verified network, parameters, state root, height and active-parent/reorg checks |
| Input/source | A frozen source-profile and exact numerical rows | Current Memory/source consent, correct target semantics and independent source administration |
| Checkpoint | Historical immutable model bytes | Original checkpoint/registry owner commits and current-generation checks |
| Utility | Exact bounded forward computation | A fresh prospective evaluation panel, independent labels, retained controls/costs and measured improvement |
| FinalUse | No FinalUse capability exists in the returned type | Original independent authorizer and consuming effect owner |
| Settlement | No reserve, begin, receipt or transfer occurs | Real NativeTaskOperationV2 reservation, one-time begin, target-side execution fence, measured costs, original provider receipt and native payment re-observation |
| Consensus credit | No work or quality qualification | The open Chain PoUW security, work-cost and consensus obligations |

The existing task-operation protocol can pay for an authorized service with a
NoGain outcome. Such a fee does not prove useful model improvement. Its
`target_scope` is an invocation commitment, not a target permission; its real
owner must retain one-use history across reorg and recovery.

## Source references

- [Hepta artifact codec](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19abea1ce8eada2716361c87f8113f1af3b7c227/codex-rs/hepta-neuron/src/cell_head_artifact.rs)
- [Hepta head digest and arithmetic](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19abea1ce8eada2716361c87f8113f1af3b7c227/codex-rs/hepta-neuron/src/cell_head.rs)
- [Hepta ordered action binding](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/19abea1ce8eada2716361c87f8113f1af3b7c227/codex-rs/hepta-neuron/src/cell_action_head.rs)
- [Chain int257 verifier](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/70cc862b073defb1e3e252f0c3420abe3ca11b81/trillionnium/crates/trnm-pon-node/src/cell_native_v1.rs)
- [Chain ILM2 source composition](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/70cc862b073defb1e3e252f0c3420abe3ca11b81/trillionnium/crates/trnm-mvcc-fee/src/model_source_composition_v6.rs)
- [Native one-use task settlement](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/70cc862b073defb1e3e252f0c3420abe3ca11b81/trillionnium/crates/trnm-service-settlement/src/native_budget/task_operation_v2.rs)
