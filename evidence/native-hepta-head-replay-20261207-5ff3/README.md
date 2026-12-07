# Native Hepta dense-head numerical consumer — observed Linux execution

Status: **native numerical replay validated; UNSETTLED**. The exact source
preserved at checkpoint `662f1fc5fa1b28ed14007e3ea9eacbb4766282e6` passed all
eight Rust regressions on x86_64 Linux. The CLI then consumed the separately
retrieved, actually published Hepta candidate and matched all six original Q24
predictions. This closes a same-family byte/compute reader gap. It does not
qualify training utility, adoption, consent, FinalUse, settlement or consensus.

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

The independent producer publication is retained at Hepta commit
[`087a70aac5b91e2ccd0b03f44f90a06ce812be06`](https://github.com/TrillionniumFoundation/hepta-private-ci/commit/087a70aac5b91e2ccd0b03f44f90a06ce812be06).
The actual candidate was fetched from that immutable publication, verified as the
same 659 bytes, and supplied as a separate file to the Linux CLI. The actual
tested producer tree and subsequent formatting are distinguished in its source
record. See [retrieved source and bytes](linux/producer-published-source.json),
[CLI receipt](linux/native-cli-attempt-01.receipt.json) and
[all six numerical outputs](linux/native-cli-attempt-01.stdout.json).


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
# Resource settings used by the observed successful Linux build.
export CARGO_BUILD_JOBS=1 CARGO_INCREMENTAL=0 CARGO_PROFILE_TEST_DEBUG=0

cargo test --locked --manifest-path trillionnium/Cargo.toml \
  -p trnm-pon-node --example hepta_cell_head_replay

cargo run --locked --profile test --manifest-path trillionnium/Cargo.toml \
  -p trnm-pon-node --example hepta_cell_head_replay -- \
  trillionnium/crates/trnm-pon-node/tests/fixtures/hepta_dense_head_v1/replay-contract.json \
  b0320db9b7698002f833a8ea66b4a85bdd846836b77892b6848d8e777dc2f5be \
  trillionnium/crates/trnm-pon-node/tests/fixtures/hepta_dense_head_v1/parent-artifact.json \
  evidence/native-hepta-head-replay-20261207-5ff3/linux/native-producer-087a-actual-candidate.json
```

The API returns a numerical report only. Its type is not deserializable and has
no authorization, adoption, usefulness or payment field. A zero-gain consecutive
generation can legitimately replay successfully; that is covered by a regression
so successful replay cannot be mistaken for a useful-learning acceptance.

## Observed verification and retained failures

The source code and fixtures were not changed after checkpoint 662f. Repository
Rust is fixed at 1.95.0. The completed Linux run used one compiler job, disabled
incremental compiler caching and disabled debug symbols; the checked-in test
optimization overrides, debug assertions, integer checks, model limits and
Cargo lock remain unchanged. The ordinary build was attempted first and its
SIGKILL is retained, so this result does not claim a successful default-resource
build or full-workspace qualification.

| Observation | Result | Retained evidence |
| --- | --- | --- |
| Exact native regressions | 8 passed, 0 failed, 0 ignored, 0 filtered; 0.01 s tests | [run log](linux/native-tests-attempt-04.log), [receipt](linux/native-tests-attempt-04.receipt.json) |
| Direct original-candidate CLI | Six of six exact original Q24 outputs | [stdout](linux/native-cli-attempt-01.stdout.json), [receipt](linux/native-cli-attempt-01.receipt.json) |
| Source inventory and correspondence | PASS; 2,650 declared paths; HOLD; revision bound remains false | [inventory](linux/integrity-attempt-01-1.log), [correspondence](linux/integrity-attempt-01-2.log) |
| Negative source controls | 18 passed | [raw log](linux/integrity-attempt-01-3.log) |
| Locked Cargo graph | 26 workspace members, 135 resolved packages/nodes | [full metadata](linux/cargo-metadata-full.stdout.log), [resolved graph](linux/cargo-resolved-graph.json), [receipt](linux/cargo-resolved-graph.receipt.json) |
| Formatting and unchanged manifest/lock/toolchain | PASS | [receipt](linux/graph-format-attempt-01.receipt.json) |
| Strict scoped Clippy | PASS with `-D warnings` on exact checkpoint source, x86_64 Linux | [raw log](linux-ai395/clippy-attempt-02.log), [receipt](linux-ai395/clippy-attempt-02.receipt.json) |

The first Mac offline build refused a missing locked bitflags 2.11.0 dependency.
The second downloaded exact dependencies but stopped at the existing Darwin
`growth_reservation_io.rs` dev_t/mode_t compilation errors. Its SQLite boundary
also states macOS UNQUALIFIED. Neither run reached the new tests. The unchanged
original logs remain [attempt 01](native-tests-attempt-01.log) and
[attempt 02](native-tests-attempt-02.log).

The first Linux build stopped when its rustc process received SIGKILL, before
any test executed. Its [original log](linux/native-tests-attempt-03.log) and
[launcher receipt](linux/native-tests-attempt-03.receipt.json) remain intact.
That launcher's version probe was accidentally made outside the repository and
recorded the installed default 1.96.0. The actual command ran inside the
repository; the failure log records the 1.95.0 rustc path selected by the
unchanged rust-toolchain.toml. This distinction is explicitly corrected in
[repository toolchain observation](linux/actual-repository-toolchain-and-producer.json).
The next receipt correctly probes within the repository and records 1.95.0.

The scoped strict Clippy check was also SIGKILLed on the cloud host before
completion; its [original log](linux/clippy-attempt-01.log) is retained. The same
unchanged source then passed `-D warnings` on a separate x86_64 Linux host with
a disk-backed task target and the fixed 1.95.0 toolchain. The command scope is
the new example and package/dependency compilation, not all workspace targets.
The [post-check source observation](linux-ai395/source-after-clippy.stdout.json)
records a clean Git tree and exact source/fixture/manifest/lock blobs.
Only that remaining lint check was run on the fallback host; the passed native
tests were not repeated. The failed cloud build's own disposable compiler
target was removed before its successful retry; source, lock and all run logs
were retained.

The nine new source/data paths enter the distributed inventory. Only that
inventory's existing current-source pin and exact map/snapshot pins change.
Historical frozen pins, declared path rosters and qualification flags remain
unchanged. The earlier lost cloud logs are still identified as lost; the fresh
Linux observations above have their own actual raw logs.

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
