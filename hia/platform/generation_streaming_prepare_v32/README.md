# Streaming generation prepare V32

V32 connects HIA to `NativeGenerationStoreV2::prepare` through the explicit
`hia-generation-prepare-native` Cargo feature, forwarded by the Node to M12.
HIA owns journal loading, decoding, generation decisions, SQL and transaction
order. The boundary borrows the existing SQLite connection and trusted owner.
The original Rust route remains the default while this consumer is qualified.

## Complete streaming state

The fold preserves 1–4,096 configured records, twelve events per configured
record, 8,192 possible provider/settlement operations and 16,384-byte events.
Each 5,800-byte record slot retains complete semantic state. Two sets of up to
23 banks contain 180 records per 1 MiB bank. Banks are allocated on demand;
the complete journal history is never held in one buffer.

At the invocation's expected sequence, HIA compares all records by ID, map
cardinalities, the complete optional anchor, count and root, then validates any
later rows. [layout.json](layout.json) specifies every retained field and the
lossless reconstruction of fields constrained by the original business rules.

The original write transaction and post-commit read use the same connection.
An independent successful COMMIT observation preserves this invocation's head
before the later read. M12 retains that recovery checkpoint even if the read
fails. A concurrent valid append does not replace the invocation's checkpoint.

## Errors and custody

[codec-contract.json](codec-contract.json) binds Borsh 1.8.1 structural decoding
and Rust 1.95.0 UTF-8 errors. Original schema, typed-column, sequence, size and
root checks precede decoding; business validation follows it.
[error-abi.json](error-abi.json) and [dispatch-errors.json](dispatch-errors.json)
preserve distinct Invalid reasons and actual owned callback/SQLite/I/O errors.
The provider creates the string-backed Borsh error selected by HIA once.

Statement allocations stay stable while cursors borrow them; cursors drop first.
Typed column access occurs once, followed by bounded copies without a new total
value or path-length limit. Cleanup keeps the primary error and the original
rollback attempt count. Emergency cleanup of an abandoned private invocation
cannot establish successful execution.

## Build and validation domains

[build_static.py](build_static.py) produces two verified objects with entries
`trnm_g32_fold_step` and `trnm_g32_prepare_step`, then archives them for static
linking. SQLite comes from the existing rusqlite instance. The boundary's
`native` feature is disabled by default; without it no native execution API or
HIA compilation is selected. Exact imports are registered by
[component-fragment.json](component-fragment.json) and
[prepare-component-fragment.json](prepare-component-fragment.json).

The auxiliary M12 package has a separately admitted 29-package producer graph
and input-receipt v2. The original 28-package graph retains v1. Genuine V31
commit `a78f1e44e1818fa0cf75662ff65e0abb5bbcfb3c` supplies the unchanged reference
graph; all 162 locked registry packages and checksums remain fixed.

The V32 producer uses its [separate input entry](../../../scripts/ci/hia_exact_ci_inputs_v32.py).
The [original v1 entry](../../../scripts/ci/hia_exact_ci_inputs.py) retains its
exact frozen 21,176-byte source for legacy consumers. The V32 runner and graph
controls select the separate entry; its independent a78 snapshot still imports
the original entry from the genuine reference checkout. The V32 graph, metadata,
registry and compiled-input checks retain their existing contracts.

This source separation does not migrate the older 28-member Worker or Release
contracts to the current 29-member graph. Fresh exact-source input receipts and
qualification remain required; no earlier receipt or result gains a new source
identity from this repair.

The [producer graph admission](../../../scripts/ci/hia_exact_ci_graph_v32.py)
checks the full default Cargo metadata, including 157 active registry packages,
their source paths, compilation targets, features and resolved dependencies.
The [public workflow](../../../.github/workflows/generation-streaming-prepare-v32.yml)
uses a separate genuine a78 checkout and four fresh build directories for the
reference, current default, Direct and Selfhost consumers.
The native PQ graph activates all 162 locked registry packages. Admission compares
their actual extracted files with the checked archive bytes before and after
each build context; a mutable Cargo checksum file is not the authority.

| Check | Scope |
| --- | --- |
| `qualify_fold.py` | Actual native capacity and complete retained statements |
| `qualify_state.py` | Actual state equality, altered-state rejection, equivalent map order and legal suffix |
| `qualify_codec.py` | Native codec, UTF-8 boundaries and input/output guards |
| `codec_original_observer.rs` | Unchanged original public loader and its real private Event |
| M12/Node generation tests | Real selected consumer, original cases, owner order, errors, CAS and recovery |
| Exact-source CI | Both backends, independent original, retained test rosters and source intervals |

Development observations include 77,617 native codec cases and a separate
12,081-case unchanged original Rust loader comparison. The full-capacity fold
has 20,480 events, 4,096 records and 8,192 operations: 8,761,344 event payload
bytes, or 9,744,384 bytes including row transport fields, plus a separate
188-byte initialization packet. Observer timing includes
the Python driver and is not a service benchmark. Thirty-one complete-state refusal
controls retain count/root while altering private expected state; no SHA
collision is simulated. Equivalent map order and a real second writer's legal
post-commit append are separate successful controls.

The repaired Direct and Selfhost consumers each passed 37 M12 tests, 38 active
Node tests and 21 provider tests in development. Default and both native
workspace profiles passed strict Clippy with warnings denied. Earlier
numeric-field error-priority and Node
fixture failures remain retained. Four original funded W1 tests stay explicitly
unqualified with their original names, ignore reasons and exact source body;
their registration does not count as execution. The public runner rejects any
additional ignore, missing active test or changed original ignore reason.

The complete workspace also compiles fixture inputs outside the original
worker source snapshot. Twenty-two such inputs, including the Q4 reference and
seven cell vectors, are bound separately to each checkout's actual Git blobs,
bytes and modes. The public gate checks the real Rust compiler dependency files
after every context and refuses any checkout dependency outside those admitted
source sets. This also covers the expanded paths of `concat!` and `env!` macros.
The initial missing-Q4 build failure and the earlier fifteen-input observation
remain separate retained results.

Final admission requires fresh execution on the exact published producer.
Default activation, remaining entries, complete fault/race/crash coverage,
portability, service performance and original Rust package retirement retain
separate gates in the [sole development plan](../../../docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md).
